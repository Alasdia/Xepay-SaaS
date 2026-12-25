import csv
import io
import os
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import requests
import stripe
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.external_call_pool import run_isolated
from backend.middleware.authorization import require_capability
from backend.models import Payment, Profile, WorkspaceUser
from backend.services import rate_limit as rate_limit_service
from backend.services.rapport_activite import _bornes as _bornes_activite
from backend.services.rapport_activite import collecter as collecter_activite
from backend.services.rapport_pdf import rendre as rendre_activite

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

router = APIRouter()

# Repensé le 2026-12-22, en repartant de zéro (plus de liste blanche
# multi-rapports - voir l'historique des PR #259 à #264 pour ce qui a été
# essayé puis abandonné). Deux sorties seulement :
#
# - CSV : construit à partir de la base Xepay (client, montant XOF,
#   statut - ce que Stripe n'a pas, voir la discussion du 2026-12-21 sur
#   pourquoi stocker les paiements). Mais avant de le servir, ses totaux
#   agrégés sur la période (brut/frais/net) doivent correspondre à ceux
#   de Stripe pour la MÊME période - sinon c'est le CSV Stripe brut qui
#   est servi à la place, silencieusement. C'est un filet de sécurité
#   direct sur ce qu'on a découvert ce même jour : un compte resté en
#   fees_collector="application" (acct_1Ud9Pg...) ou un solde qui dérive
#   du vrai livre Stripe (frais Billing/Invoicing jamais captés) rendent
#   la base peu fiable sans un point de contrôle.
#
# - PDF : reconstruit à partir de balance.summary.1, le même rapport qui
#   alimente le composant Stripe intégré "balance_report" (bouton
#   "Rapport financier Stripe", /reports/connect-session ci-dessous).
#   Mise en page propre à Xepay, pas une copie du composant - on ne peut
#   de toute façon pas en extraire le contenu, c'est un iframe isolé.
#
# Les deux rapports utilisés (balance_change_from_activity.itemized.7
# pour la réconciliation/le repli, balance.summary.1 pour le PDF) sont
# TOUS LES DEUX disponibles en sandbox (report_test_* confirmé sur
# docs.stripe.com/reports/v2-api-supported-reports) - contrairement à
# all_fees.* (abandonné avec la ventilation par produit Billing/
# Invoicing, qui n'était utilisable qu'en clé live).
RECONCILE_REPORT_TYPE = "balance_change_from_activity.itemized.7"
SUMMARY_REPORT_TYPE = "balance.summary.1"

# Tolérance de réconciliation, en unité de la devise (1 cent). Une
# comparaison stricte échouerait systématiquement sur de l'arrondi de
# conversion/agrégation entre deux systèmes qui ne calculent pas dans le
# même ordre.
RECONCILE_TOLERANCE = Decimal("0.01")


def _get_connected_profile(db: Session, owner_id: str) -> Profile:
    profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(400, "Compte Stripe non connecté")
    return profile


def _clamp_to_available_window(report_type: str, stripe_account_id: str, start_date: str, end_date: str):
    """Borne (start, end) sur la fenêtre que CE rapport peut réellement
    couvrir pour CE compte, lue chez Stripe (ReportType.data_available_*)
    plutôt que devinée - voir PR #264 : un compte créé en cours de mois
    n'a aucune donnée avant sa création, et deux rapports différents n'ont
    pas la même heure de fin de disponibilité le même jour."""
    requested_start = int(datetime.fromisoformat(start_date).timestamp())
    requested_end = int(datetime.fromisoformat(end_date).timestamp())
    report_type_obj = stripe.reporting.ReportType.retrieve(report_type, stripe_account=stripe_account_id)
    available_start = report_type_obj.data_available_start
    available_end = report_type_obj.data_available_end
    interval_start = max(requested_start, available_start)
    interval_end = min(requested_end, available_end)
    if interval_start >= interval_end:
        couvre_du = datetime.fromtimestamp(available_start, timezone.utc).strftime("%d/%m/%Y")
        couvre_au = datetime.fromtimestamp(available_end, timezone.utc).strftime("%d/%m/%Y")
        raise HTTPException(
            400,
            f"Aucune donnée sur cette période. Ce rapport couvre du {couvre_du} au {couvre_au}.",
        )
    return interval_start, interval_end


def _clamp_activite_window(report_type: str, stripe_account_id: str, debut, fin):
    """Fenêtre Stripe pour la réconciliation du rapport d'activité -
    DÉLIBÉRÉMENT SÉPARÉE de _clamp_to_available_window ci-dessus.

    Deux bugs que cette dernière introduirait ici si réutilisée telle
    quelle :

    1. Elle reparse `fin.isoformat()` (une date nue, "2026-11-30") via
       `datetime.fromisoformat(...).timestamp()` : minuit, en heure
       LOCALE du serveur - alors que rapport_activite.collecter (donc la
       base qu'on compare) compte la période jusqu'à 23:59:59.999999 UTC
       du même jour INCLUS (voir _bornes). Toute la DERNIÈRE JOURNÉE de
       la période était donc exclue côté Stripe, incluse côté base - un
       écart garanti dès qu'il y a eu ne serait-ce qu'un paiement ce
       jour-là, ce qui est le cas de la quasi-totalité des périodes
       demandées ("ce mois-ci", "les 30 derniers jours"...).

    2. Elle clampe SILENCIEUSEMENT sur ce que Stripe a déjà consolidé
       (ReportType.data_available_end), sans distinguer "rien sur cette
       période" de "une PARTIE de la période n'est pas encore prête" -
       dans ce second cas, on comparerait un total Stripe TRONQUÉ à un
       total base COMPLET, ce qui diverge à coup sûr sans que ce soit un
       vrai écart de données. Ici, cette situation lève une erreur
       DISTINCTE et actionnable plutôt que de se faire passer pour une
       divergence réelle.
    """
    d0, d1 = _bornes_activite(debut, fin)
    requested_start = int(d0.timestamp())
    requested_end = int(d1.timestamp()) + 1   # d1 = 23:59:59.999999 ; +1s pour ne pas perdre la dernière seconde en tronquant
    report_type_obj = stripe.reporting.ReportType.retrieve(report_type, stripe_account=stripe_account_id)
    available_start = report_type_obj.data_available_start
    available_end = report_type_obj.data_available_end
    if requested_start >= available_end:
        couvre_du = datetime.fromtimestamp(available_start, timezone.utc).strftime("%d/%m/%Y")
        couvre_au = datetime.fromtimestamp(available_end, timezone.utc).strftime("%d/%m/%Y")
        raise HTTPException(
            400,
            f"Aucune donnée Stripe sur cette période. Stripe couvre du {couvre_du} au {couvre_au}.",
        )
    if requested_end > available_end:
        pret_jusqua = datetime.fromtimestamp(available_end, timezone.utc).strftime("%d/%m/%Y")
        raise HTTPException(
            400,
            f"Stripe n'a pas encore fini de consolider cette période (prêt jusqu'au {pret_jusqua}). "
            "Choisis une date de fin plus ancienne, ou réessaie un peu plus tard.",
        )
    return max(requested_start, available_start), requested_end


def _run_stripe_report(report_type: str, stripe_account_id: str, interval_start: int, interval_end: int, currency: str = None) -> bytes:
    """Crée un ReportRun, sonde jusqu'à 30 fois (2s d'intervalle, ~60s
    max) puis télécharge le CSV résultat. Même mécanisme que les PR
    précédentes (#259-#264) : la génération est asynchrone CHEZ STRIPE,
    rien à paralléliser ici."""
    parameters = {"interval_start": interval_start, "interval_end": interval_end}
    if currency:
        parameters["currency"] = currency
    report_run = stripe.reporting.ReportRun.create(
        report_type=report_type,
        parameters=parameters,
        stripe_account=stripe_account_id,
    )
    for _ in range(30):
        run = stripe.reporting.ReportRun.retrieve(report_run.id, stripe_account=stripe_account_id)
        if run.status == "succeeded":
            break
        if run.status == "failed":
            raise HTTPException(500, "La génération du rapport a échoué côté Stripe")
        time.sleep(2)
    else:
        raise HTTPException(504, "Le rapport prend trop de temps à se générer, réessaie dans un instant")
    file_id = run.result.id
    resp = requests.get(
        f"https://files.stripe.com/v1/files/{file_id}/contents",
        auth=(stripe.api_key, ""),
        headers={"Stripe-Account": stripe_account_id},
    )
    if resp.status_code != 200:
        raise HTTPException(500, "Impossible de récupérer le fichier du rapport")
    return resp.content


def _sum_csv_columns(csv_bytes: bytes, columns: list) -> dict:
    """Somme des colonnes numériques d'un CSV Stripe. Decimal plutôt que
    float : on additionne potentiellement des centaines de lignes, une
    dérive d'arrondi flottant romprait la tolérance de réconciliation
    pour une raison qui n'a rien à voir avec un vrai écart de données."""
    totals = {c: Decimal("0") for c in columns}
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8")))
    for row in reader:
        for c in columns:
            raw = row.get(c)
            if not raw:
                continue
            try:
                totals[c] += Decimal(raw)
            except InvalidOperation:
                continue
    return totals


def _sum_by_reporting_category(csv_bytes: bytes, column: str = "gross") -> dict:
    """Somme `column` groupée par reporting_category - colonne RENVOYÉE
    par balance_change_from_activity.itemized.7 (pas seulement un filtre
    de requête, voir docs.stripe.com/reports/reporting-categories), donc
    un seul ReportRun suffit pour séparer charge/platform_earning/fee.

    Mapping utile ici (même doc) :
        balance_transaction.type   reporting_category
        charge                  -> charge
        application_fee          -> platform_earning  (commission Xepay)
        stripe_fee                -> fee              (frais Stripe)
    """
    totals = {}
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8")))
    for row in reader:
        cat = row.get("reporting_category") or "autre"
        raw = row.get(column)
        if not raw:
            continue
        try:
            totals[cat] = totals.get(cat, Decimal("0")) + Decimal(raw)
        except InvalidOperation:
            continue
    return totals


def _reconcile_activite(db: Session, profile: Profile, workspace_id: str, debut, fin, devise: str, donnees: dict) -> bool:
    """Vérifie le rapport d'activité contre Stripe, sur la MÊME période
    EXACTE (voir _clamp_activite_window - PAS _clamp_to_available_window,
    qui tronquerait silencieusement la dernière journée), composante par
    composante PLUS un total indépendant :

    - brut/commission/frais/remboursé comparés chacun à SA catégorie
      Stripe (charge/platform_earning/fee/refund - voir
      docs.stripe.com/reports/reporting-categories). Les remboursements
      PARTIELS, dont le montant n'est stocké nulle part côté Xepay (voir
      rapport_activite.collecter), font naturellement diverger ce
      composant si il y en a sur la période - c'est le comportement
      voulu, pas un faux positif : le document doit se déclarer non
      réconcilié plutôt que taire l'écart.
    - net comparé au total Stripe TOUTES catégories confondues (pas
      seulement les quatre ci-dessus) : si Stripe impute autre chose sur
      la période (litige, conversion de devise, ajustement...) que nos
      quatre composantes ne modélisent pas, brut/commission/frais/
      remboursé peuvent coller individuellement alors que net diverge -
      ce total attrape ce cas sans qu'on ait à énumérer les catégories
      imprévues.

    True seulement si tout colle sous RECONCILE_TOLERANCE. Deux issues
    distinctes en cas d'échec :
    - _clamp_activite_window détecte que la période demandée dépasse ce
      que Stripe a déjà consolidé : son HTTPException(400, ...), précise
      et actionnable ("choisis une date de fin plus ancienne"), remonte
      TELLE QUELLE jusqu'au client - jamais absorbée en un False
      générique, qui laisserait croire à un vrai écart de données.
    - Toute autre erreur Stripe (compte non éligible, ReportRun qui
      échoue ou prend trop de temps, panne) retombe sur False : le PDF
      n'est alors PAS servi (voir l'appelant), mais avec le message
      générique de blocage plutôt qu'un diagnostic erroné."""
    try:
        interval_start, interval_end = _clamp_activite_window(
            RECONCILE_REPORT_TYPE, profile.stripe_account_id, debut, fin,
        )
    except stripe.error.StripeError:
        return False
    try:
        csv_bytes = _run_stripe_report(
            RECONCILE_REPORT_TYPE, profile.stripe_account_id, interval_start, interval_end, currency=devise
        )
    except stripe.error.StripeError:
        return False
    # abs() : fee/platform_earning/refund sont des DÉBITS du solde (négatifs
    # côté Stripe), nos propres colonnes stockent des magnitudes positives -
    # le signe diffère, pas le montant. "net" reste en l'état : il doit
    # correspondre EXACTEMENT à notre propre signe (brut - tout le reste).
    par_categorie = _sum_by_reporting_category(csv_bytes, "gross")
    stripe_brut = abs(par_categorie.get("charge", Decimal("0")))
    stripe_commission = abs(par_categorie.get("platform_earning", Decimal("0")))
    stripe_frais = abs(par_categorie.get("fee", Decimal("0")))
    stripe_rembourse = abs(par_categorie.get("refund", Decimal("0")))
    stripe_net_total = _sum_csv_columns(csv_bytes, ["net"])["net"]
    ecarts = (
        abs(donnees["brut"] - stripe_brut),
        abs(donnees["commission"] - stripe_commission),
        abs(donnees["frais"] - stripe_frais),
        abs(donnees["rembourse"] - stripe_rembourse),
        abs(donnees["net"] - stripe_net_total),
    )
    return all(e <= RECONCILE_TOLERANCE for e in ecarts)


def _compute_db_aggregates(db: Session, workspace_id: str, start_date: str, end_date: str, status: str, currency: str) -> dict:
    """Brut/frais/net agrégés sur la base Xepay, dans LA MÊME devise que
    ce qu'on va comparer côté Stripe (Payment.amount, pas amount_local/
    XOF - Stripe n'a aucune notion de cette conversion, voir la
    discussion du 2026-12-21 sur pourquoi stocker les paiements).

    Seuls les paiements RÉGLÉS comptent (status="paid" par défaut, voir
    l'appelant) : un paiement en attente/échoué n'a jamais affecté le
    solde Stripe, l'inclure fausserait la comparaison, pas seulement
    l'affichage.

    fee = application_fee_requested, avec repli sur fee_amount (même
    convention que routes/payments.py:commission_xepay) : ce dernier est
    la seule valeur disponible sur d'anciens paiements créés avant
    l'ajout du champ."""
    query = db.query(Payment).filter(
        Payment.user_id == workspace_id,
        Payment.currency == currency,
        Payment.created_at >= datetime.fromisoformat(start_date),
        Payment.created_at <= datetime.fromisoformat(end_date),
    )
    if status:
        query = query.filter(Payment.status == status)
    else:
        query = query.filter(Payment.status == "paid")

    gross = Decimal("0")
    fee = Decimal("0")
    for p in query.all():
        if p.amount is None:
            continue
        gross += Decimal(str(p.amount))
        f = p.application_fee_requested if p.application_fee_requested is not None else p.fee_amount
        if f is not None:
            fee += Decimal(str(f))
    return {"gross": gross, "fee": fee, "net": gross - fee}


def _reconciles(db_totals: dict, stripe_totals: dict) -> bool:
    for key in ("gross", "fee", "net"):
        if abs(db_totals[key] - stripe_totals.get(key, Decimal("0"))) > RECONCILE_TOLERANCE:
            return False
    return True


def _build_db_csv(db: Session, workspace_id: str, start_date: str, end_date: str, status: str) -> bytes:
    """Reprend le CSV historique (ex routes/export.py, retiré dans ce
    même changement) : client, montant XOF, statut - ce que Stripe n'a
    pas. Corrige au passage une faille d'isolation jamais relevée avant
    cette réécriture : l'ancien code filtrait par Payment.user_id ==
    l'utilisateur CONNECTÉ (get_current_user), pas par le workspace
    ACTIF (membership.workspace_id) - un membre invité dans le workspace
    d'un autre marchand exportait ses propres paiements à lui, jamais
    ceux du workspace qu'il consultait."""
    query = db.query(Payment).filter(
        Payment.user_id == workspace_id,
        Payment.created_at >= datetime.fromisoformat(start_date),
        Payment.created_at <= datetime.fromisoformat(end_date),
    )
    if status:
        query = query.filter(Payment.status == status)

    output = io.StringIO()
    output.write("sep=;\n")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["date", "heure", "mois", "client", "montant", "status"])
    for t in query.order_by(Payment.created_at).all():
        writer.writerow([
            t.created_at.strftime("%Y-%m-%d"),
            t.created_at.strftime("%H:%M"),
            t.created_at.strftime("%Y-%m"),
            t.client_email,
            f"{(t.amount_local or 0):.2f} XOF",
            t.status,
        ])
    return output.getvalue().encode("utf-8")


def _download_csv_blocking(start_date: str, end_date: str, status: str, db: Session, owner_id: str):
    if not rate_limit_service.allow_attempt(f"reports:{owner_id}:csv"):
        raise HTTPException(429, "Trop de générations de ce rapport récemment, réessaie dans quelques minutes.")

    profile = _get_connected_profile(db, owner_id)

    # Devises réellement présentes dans la période demandée côté base :
    # une par une, car le rapport Stripe de réconciliation se lance avec
    # un paramètre currency optionnel (vide = toutes devises confondues,
    # ce qui empêcherait de comparer un brut/frais/net par devise).
    currencies = [
        row[0]
        for row in db.query(Payment.currency).filter(
            Payment.user_id == owner_id,
            Payment.status == "paid",
            Payment.created_at >= datetime.fromisoformat(start_date),
            Payment.created_at <= datetime.fromisoformat(end_date),
        ).distinct().all()
        if row[0]
    ]

    fallback_csv = None
    reconciled = bool(currencies)  # aucune transaction réglée : rien à contredire, mais rien à confirmer non plus
    try:
        interval_start, interval_end = _clamp_to_available_window(
            RECONCILE_REPORT_TYPE, profile.stripe_account_id, start_date, end_date
        )
        for currency in currencies:
            csv_bytes = _run_stripe_report(
                RECONCILE_REPORT_TYPE, profile.stripe_account_id, interval_start, interval_end, currency=currency
            )
            if fallback_csv is None:
                fallback_csv = csv_bytes  # premier flux Stripe obtenu : repli si plusieurs devises
            stripe_totals = _sum_csv_columns(csv_bytes, ["gross", "fee", "net"])
            db_totals = _compute_db_aggregates(db, owner_id, start_date, end_date, status, currency)
            if not _reconciles(db_totals, stripe_totals):
                reconciled = False
                break
    except stripe.error.StripeError as e:
        msg = e.user_message or str(e)
        if "is only available through" in msg:
            raise HTTPException(400, "Les données du jour même ne sont pas encore finalisées. Choisis une date de fin antérieure à aujourd'hui.")
        # Stripe est injoignable ou en erreur : impossible de VALIDER la
        # base, donc on ne peut pas non plus affirmer qu'elle est fiable.
        reconciled = False

    if reconciled:
        content = _build_db_csv(db, owner_id, start_date, end_date, status)
        filename = f"rapport_paiements_{start_date}_{end_date}.csv"
    else:
        # Repli silencieux (décision du 2026-12-22) : le marchand reçoit
        # un fichier, jamais une erreur ni un avertissement visible pour
        # cette divergence - seul le CSV change de source.
        if fallback_csv is None:
            # Aucune transaction réglée sur la période : rien à réconcilier,
            # mais aucun CSV Stripe n'a été demandé non plus - le CSV base
            # (vide ou filtré sur un autre statut) reste le seul pertinent.
            content = _build_db_csv(db, owner_id, start_date, end_date, status)
        else:
            content = fallback_csv
        filename = f"rapport_paiements_stripe_{start_date}_{end_date}.csv"

    return StreamingResponse(
        iter([content]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/reports/csv")
async def download_csv(
    start_date: str,
    end_date: str,
    status: str = None,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user),
):
    """`async def` + run_isolated : ce CSV lance maintenant TOUJOURS un
    ReportRun Stripe pour se valider lui-même (jusqu'à ~60s de sondage),
    même quand c'est finalement la base qui est servie - changement de
    comportement par rapport à l'ancien /export/csv, qui ne touchait
    jamais Stripe. Voir _download_csv_blocking pour le mécanisme complet
    de réconciliation/repli."""
    return await run_isolated(_download_csv_blocking, start_date, end_date, status, db, membership.workspace_id)


def _build_summary_pdf(rows: list, start_date: str, end_date: str) -> bytes:
    """PDF minimal reconstruit à partir de balance.summary.1 (4 lignes
    fixes : solde de départ, activité, virements, solde de fin - voir
    docs.stripe.com/reports/report-types/balance). Pas une capture du
    composant Stripe intégré "balance_report" : c'est un iframe isolé,
    son contenu n'est pas accessible en JS pour en extraire quoi que ce
    soit - seule option, revenir à la même donnée brute et la mettre en
    page nous-mêmes."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 60, "Rapport financier Stripe")
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 80, f"Période : {start_date} -> {end_date}")

    y = height - 130
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Catégorie")
    c.drawString(280, y, "Devise")
    c.drawString(360, y, "Montant net")
    c.line(50, y - 5, width - 50, y - 5)

    c.setFont("Helvetica", 10)
    for row in rows:
        y -= 25
        c.drawString(50, y, row.get("description", row.get("category", "")))
        c.drawString(280, y, (row.get("currency") or "").upper())
        amount = row.get("net_amount", "")
        c.drawRightString(width - 50, y, amount)

    c.showPage()
    c.save()
    return buf.getvalue()


def _download_pdf_blocking(start_date: str, end_date: str, db: Session, owner_id: str):
    if not rate_limit_service.allow_attempt(f"reports:{owner_id}:pdf"):
        raise HTTPException(429, "Trop de générations de ce rapport récemment, réessaie dans quelques minutes.")

    profile = _get_connected_profile(db, owner_id)
    try:
        interval_start, interval_end = _clamp_to_available_window(
            SUMMARY_REPORT_TYPE, profile.stripe_account_id, start_date, end_date
        )
        csv_bytes = _run_stripe_report(SUMMARY_REPORT_TYPE, profile.stripe_account_id, interval_start, interval_end)
    except stripe.error.StripeError as e:
        msg = e.user_message or str(e)
        if "is only available through" in msg:
            raise HTTPException(400, "Les données du jour même ne sont pas encore finalisées. Choisis une date de fin antérieure à aujourd'hui.")
        raise HTTPException(400, f"Erreur Stripe : {msg}")

    rows = list(csv.DictReader(io.StringIO(csv_bytes.decode("utf-8"))))
    pdf_bytes = _build_summary_pdf(rows, start_date, end_date)
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=rapport_financier_{start_date}_{end_date}.pdf"},
    )


@router.get("/reports/pdf")
async def download_pdf(
    start_date: str,
    end_date: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user),
):
    return await run_isolated(_download_pdf_blocking, start_date, end_date, db, membership.workspace_id)


def _download_activite_pdf_blocking(start_date: str, end_date: str, db: Session, owner_id: str):
    if not rate_limit_service.allow_attempt(f"reports:{owner_id}:activite"):
        raise HTTPException(429, "Trop de générations de ce rapport récemment, réessaie dans quelques minutes.")
    try:
        debut = datetime.fromisoformat(start_date).date()
        fin = datetime.fromisoformat(end_date).date()
    except ValueError:
        raise HTTPException(400, "Dates invalides.")
    if fin < debut:
        raise HTTPException(400, "La date de fin précède la date de début.")
    donnees = collecter_activite(db, owner_id, debut, fin)
    # Vérifié CONTRE STRIPE (brut/commission/frais/remboursé/net, même
    # période) AVANT de servir le document, et BLOQUANT : si un seul
    # montant diverge, ou si Stripe ne répond pas (compte non éligible,
    # ReportRun qui échoue ou prend trop de temps), aucun PDF n'est rendu -
    # un document financier ne doit jamais affirmer ce qu'il n'a pas pu
    # vérifier. Coût assumé : jusqu'à ~60s (un seul ReportRun), là où ce
    # PDF serait instantané sans cette vérification.
    # Période sans paiement : rien à vérifier, donc rien à bloquer.
    if donnees["nb_paiements"] > 0:
        profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
        reconcilie = bool(profile and profile.stripe_account_id) and _reconcile_activite(
            db, profile, owner_id, debut, fin, donnees["devise"], donnees
        )
        if not reconcilie:
            raise HTTPException(
                409,
                "Les chiffres de ce rapport ne correspondent pas (encore) à ceux de Stripe sur "
                "cette période, ou Stripe n'a pas pu être interrogé. Réessaie dans quelques "
                "instants ; si l'écart persiste, utilise en attendant le « Rapport de solde "
                "Stripe » ou contacte le support.",
            )
    pdf = rendre_activite(donnees)
    nom = f"rapport_activite_{start_date}_{end_date}.pdf"
    return StreamingResponse(
        iter([pdf]),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={nom}"},
    )


@router.get("/reports/activite/pdf")
async def download_activite_pdf(
    start_date: str,
    end_date: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user),
):
    """Rapport d'activité : le document mis en page (services/rapport_pdf.py),
    construit UNIQUEMENT à partir de la base Xepay - aucun appel Stripe,
    donc aucune attente de ReportRun, contrairement à /reports/pdf.

    /reports/pdf reste le récap de SOLDE Stripe (balance.summary.1), servi
    depuis le modal « Rapport de solde Stripe » : les deux documents ne
    répondent pas à la même question, l'un raconte l'activité commerciale,
    l'autre réconcilie le solde."""
    return await run_isolated(_download_activite_pdf_blocking, start_date, end_date, db, membership.workspace_id)


@router.post("/reports/connect-session")
def create_connect_session(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user)
):
    owner_id = membership.workspace_id
    profile = _get_connected_profile(db, owner_id)
    try:
        account_session = stripe.AccountSession.create(
            account=profile.stripe_account_id,
            components={
                "balance_report": {"enabled": True}
            },
        )
    except stripe.error.StripeError as e:
        raise HTTPException(400, f"Erreur Stripe : {e.user_message or str(e)}")
    return {"client_secret": account_session.client_secret}
