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


# Types de BalanceTransaction qui ne sont PAS de l'activité commerciale :
# un virement vers la banque ne change pas ce que le marchand a encaissé,
# il déplace seulement un solde déjà gagné. Les exclure du total "net"
# tout en gardant TOUS les autres types (litige, ajustement, conversion de
# devise...) préserve le rôle de garde-fou de ce total : il attrape ce que
# les quatre composantes ne modélisent pas.
MOUVEMENTS_DE_SOLDE = (
    "payout", "payout_cancel", "payout_failure",
    "transfer", "transfer_cancel", "transfer_failure", "transfer_refund",
    "topup", "topup_reversal",
)
ENCAISSEMENTS = ("charge", "payment")
REMBOURSEMENTS = ("refund", "payment_refund")

# Pagination : 100 transactions par page. Au-delà de ces plafonds on ne
# peut plus garantir d'avoir tout lu dans un délai acceptable, donc on
# refuse le document plutôt que de le servir à moitié vérifié.
RECONCILE_MAX_PAGES = 200
RECONCILE_BUDGET_SECONDS = 60


class _TropDeTransactions(Exception):
    """La période dépasse ce qu'on sait lire dans le budget imparti."""


def _totaux_stripe_activite(stripe_account_id: str, debut, fin, devise: str) -> dict:
    """Totaux Stripe de la période, lus sur les BalanceTransaction du
    compte connecté plutôt que sur un ReportRun.

    DEUX raisons, l'une et l'autre mesurées sur un compte réel :

    1. C'est le SEUL endroit où la commission Xepay et le frais Stripe
       sont séparés. Sur une charge directe en fees_collector="stripe"
       (notre configuration, voir stripe_service.create_merchant_account)
       les deux sont prélevés ENSEMBLE sur la transaction de la charge.
       balance_change_from_activity n'expose qu'une colonne "fee"
       agrégée, et n'émet AUCUNE ligne platform_earning/fee sur le compte
       connecté - celles-ci vivent sur le compte PLATEFORME. Vérifié sur
       acct_1UiCht1BNrgAuQCJ : le rapport ne rend que 3 lignes "charge",
       d'où des totaux commission et frais systématiquement à 0 et une
       réconciliation vouée à l'échec. Seul fee_details donne le détail :
           [("stripe_fee", 2.04), ("application_fee", 1.80)]
       et il est présent SANS expand sur la liste.

    2. C'est beaucoup plus rapide. Un ReportRun est une file asynchrone :
       13,3 s mesurées pour 4 transactions (dont 11,4 s de simple
       attente), contre 0,25 s pour la liste. Et surtout il n'y a plus de
       fenêtre de consolidation à attendre - les BalanceTransaction sont
       lisibles tout de suite, là où le rapport pouvait n'être prêt que
       le lendemain.

    Les montants Stripe sont en centimes (entiers) : convertis en Decimal
    ici, une seule fois, pour ne jamais faire d'arithmétique en flottant.
    """
    d0, d1 = _bornes_activite(debut, fin)
    params = {
        "created": {"gte": int(d0.timestamp()), "lt": int(d1.timestamp()) + 1},
        "limit": 100,
        "stripe_account": stripe_account_id,
    }
    brut = commission = frais = rembourse = net = Decimal("0")
    debut_lecture = time.time()
    pages = 0
    while True:
        pages += 1
        if pages > RECONCILE_MAX_PAGES or time.time() - debut_lecture > RECONCILE_BUDGET_SECONDS:
            raise _TropDeTransactions()
        lot = stripe.BalanceTransaction.list(**params)
        for bt in lot.data:
            if bt.currency != devise.lower():
                continue
            montant = Decimal(bt.amount) / 100
            if bt.type not in MOUVEMENTS_DE_SOLDE:
                net += Decimal(bt.net) / 100
            if bt.type in ENCAISSEMENTS:
                brut += montant
                for detail in (bt.fee_details or []):
                    part = Decimal(detail.amount) / 100
                    if detail.type == "application_fee":
                        commission += part
                    elif detail.type == "stripe_fee":
                        frais += part
            elif bt.type in REMBOURSEMENTS:
                rembourse += abs(montant)
        if not lot.has_more:
            break
        params["starting_after"] = lot.data[-1].id
    return {"brut": brut, "commission": commission, "frais": frais,
            "rembourse": rembourse, "net": net}


def _reconcile_activite(db: Session, profile: Profile, workspace_id: str, debut, fin, devise: str, donnees: dict) -> bool:
    """Vérifie le rapport d'activité contre Stripe, sur la MÊME période
    EXACTE (les bornes de _bornes_activite, donc la dernière journée est
    incluse en entier), composante par composante PLUS un total
    indépendant :

    - brut/commission/frais/remboursé comparés chacun à sa contrepartie
      Stripe, reconstruite depuis les BalanceTransaction et leurs
      fee_details (voir _totaux_stripe_activite). Les remboursements
      PARTIELS, dont le montant n'est stocké nulle part côté Xepay (voir
      rapport_activite.collecter), font naturellement diverger ce
      composant s'il y en a sur la période - c'est le comportement voulu,
      pas un faux positif : le document doit se refuser plutôt que taire
      l'écart.
    - net comparé au total Stripe de TOUTE l'activité de la période, pas
      seulement des quatre composantes : si Stripe impute autre chose
      (litige, conversion de devise, ajustement...) que nous ne
      modélisons pas, les quatre peuvent coller individuellement alors
      que net diverge - ce total attrape ce cas sans qu'on ait à
      énumérer les imprévus. Seuls les virements vers la banque en sont
      exclus (MOUVEMENTS_DE_SOLDE), parce qu'ils déplacent un solde déjà
      gagné au lieu de le créer.

    True seulement si tout colle sous RECONCILE_TOLERANCE. Toute erreur
    Stripe (compte non éligible, panne) ou une période trop volumineuse
    pour être lue dans le budget retombent sur False : le PDF n'est alors
    PAS servi (voir l'appelant)."""
    try:
        stripe_totaux = _totaux_stripe_activite(profile.stripe_account_id, debut, fin, devise)
    except (stripe.error.StripeError, _TropDeTransactions):
        return False
    ecarts = (
        abs(donnees["brut"] - stripe_totaux["brut"]),
        abs(donnees["commission"] - stripe_totaux["commission"]),
        abs(donnees["frais"] - stripe_totaux["frais"]),
        abs(donnees["rembourse"] - stripe_totaux["rembourse"]),
        abs(donnees["net"] - stripe_totaux["net"]),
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
    # montant diverge, ou si Stripe ne répond pas, aucun PDF n'est rendu -
    # un document financier ne doit jamais affirmer ce qu'il n'a pas pu
    # vérifier. La vérification lit les BalanceTransaction du compte
    # (voir _totaux_stripe_activite) : pas de ReportRun, donc pas de
    # fenêtre de consolidation à attendre et un coût de l'ordre de la
    # seconde, pas de la minute.
    # Période sans paiement : rien à vérifier, donc rien à bloquer.
    if donnees["nb_paiements"] > 0:
        profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
        reconcilie = bool(profile and profile.stripe_account_id) and _reconcile_activite(
            db, profile, owner_id, debut, fin, donnees["devise"], donnees
        )
        if not reconcilie:
            raise HTTPException(
                409,
                "Les chiffres de ce rapport ne correspondent pas à ceux de Stripe sur cette "
                "période, ou Stripe n'a pas pu être interrogé. Si des paiements sont très "
                "récents, laisse-leur quelques instants puis réessaie ; si l'écart persiste, "
                "utilise en attendant le « Rapport de solde Stripe » ou contacte le support.",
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
