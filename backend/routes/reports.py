import time
import stripe
import requests
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.external_call_pool import run_isolated
from backend.models import Profile, WorkspaceUser
from backend.middleware.authorization import require_capability
from backend.auth import get_current_user
from backend.services import rate_limit as rate_limit_service
import os

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

router = APIRouter()

# Liste blanche des rapports Stripe exposés aux marchands, PAS tous les
# report_type que Stripe expose (voir la discussion du 2026-12-21) :
# - les 21 rapports de la catégorie "Connect platforms" sont conçus pour
#   être lancés depuis la clé de LA PLATEFORME, avec le compte connecté en
#   paramètre de FILTRE optionnel - jamais vérifié qu'ils acceptent aussi
#   stripe_account= pour s'exécuter EN TANT QUE ce compte, et je ne veux
#   pas deviner sur un point qui touche à l'isolation entre marchands.
# - plusieurs d'entre eux ont des paramètres obligatoires en plus des
#   dates (payout, connected_account), qui demanderaient une UI de
#   sélection à part.
# Les deux ci-dessous ont un schéma confirmé (docs.stripe.com) et ne
# demandent que interval_start/interval_end - aucune ambiguïté sur leur
# usage scopé via stripe_account=, comme balance.summary.1 l'est déjà
# depuis l'origine de ce fichier.
#
# La clé "financial" (pas "balance") est volontairement conservée telle
# quelle : c'est l'URL déjà utilisée par downloadFinancialReport() côté
# frontend (transactions.js), même si cette fonction n'est actuellement
# câblée à aucun bouton - renommer la clé aurait cassé cet appel sans
# aucun bénéfice.
ALLOWED_REPORTS = {
    "financial": {
        "stripe_report_type": "balance.summary.1",
        "label": "Solde Stripe",
        "filename_prefix": "rapport_financier",
    },
    # Détail par TRANSACTION, avec les frais de chacune (colonnes fee,
    # gross, net, application_fee, reporting_category,
    # fee_net_of_withheld_tax). Catégorie "Balance", donc même famille que
    # balance.summary.1 ci-dessus - et surtout DISPONIBLE EN SANDBOX
    # (report_test_61SucuXLznFThA3WE5 dans la table officielle), là où
    # all_fees.* ne l'est pas.
    #
    # C'est ce rapport-ci qui sert le bouton "Frais détaillés" : il
    # fonctionne dans les deux modes. Ce qu'il ne donne PAS, c'est la
    # ventilation par PRODUIT Stripe (Billing vs Radar vs traitement
    # carte) - seul all_fees.* expose product/suite, voir ci-dessous.
    "fees": {
        "stripe_report_type": "balance_change_from_activity.itemized.7",
        "label": "Détail des transactions et de leurs frais",
        "filename_prefix": "frais_stripe",
    },
    # Ventilation par produit Stripe (product/suite : Billing, Invoicing,
    # Radar, Connect...). INDISPONIBLE EN SANDBOX : la table officielle
    # affiche "Not applicable" en colonne "Sandbox report ID" pour les
    # trois variantes all_fees.*, là où balance.summary et
    # balance_change_from_activity ont bien un report_test_*. Constaté en
    # test le 2026-12-21, puis confirmé sur la doc.
    #
    # Conservé dans la liste blanche plutôt que retiré : c'est le SEUL
    # rapport qui répond à la question "combien Stripe m'a-t-il prélevé
    # pour Billing ce mois-ci", et il deviendra utilisable tel quel dès le
    # passage en clé live - sans aucun code à écrire.
    "fees_by_product": {
        "stripe_report_type": "all_fees.incurred_at.itemized.2",
        "label": "Frais par produit Stripe (Billing, Invoicing, Radar...)",
        "filename_prefix": "frais_par_produit",
        "live_mode_only": True,
    },
}


@router.get("/reports")
def list_reports(
    _membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user),
):
    """Métadonnées statiques (aucun appel Stripe) pour qu'un frontend
    construise sa liste de rapports sans dupliquer ALLOWED_REPORTS en dur."""
    return [
        {
            "key": key,
            "label": meta["label"],
            "live_mode_only": meta.get("live_mode_only", False),
        }
        for key, meta in ALLOWED_REPORTS.items()
    ]


def _is_test_mode_key() -> bool:
    """True si la clé Stripe configurée est une clé de test (sk_test_ ou
    rk_test_). Lue sur stripe.api_key plutôt que sur l'environnement :
    c'est cette valeur-là que les appels utiliseront réellement."""
    return "_test_" in (stripe.api_key or "")


def _download_report_blocking(report_key: str, start_date: str, end_date: str, db: Session, owner_id: str):
    report_meta = ALLOWED_REPORTS.get(report_key)
    if not report_meta:
        raise HTTPException(404, "Rapport inconnu")

    # AVANT la limite de débit, et avant tout appel Stripe : un rapport
    # live-mode-only sur une clé de test ne peut JAMAIS aboutir. Le
    # rejeter ici évite trois gâchis constatés le 2026-12-21 - un appel
    # Stripe voué à l'échec, un essai consommé sur la fenêtre glissante,
    # et un marchand bloqué 15 minutes pour une fonctionnalité
    # structurellement indisponible dans son environnement.
    if report_meta.get("live_mode_only") and _is_test_mode_key():
        raise HTTPException(
            400,
            "Ce rapport n'est disponible qu'en mode réel : Stripe ne le génère pas sur des données de test.",
        )

    # Limite de débit PAR marchand ET par rapport (fenêtre glissante
    # partagée avec le reste du projet - voir services/rate_limit.py) :
    # Stripe lie son allocation de lectures au volume de TRANSACTIONS du
    # compte, pas au nombre de clics (voir la discussion du 2026-12-20 sur
    # les limites de lecture Connect) - un marchand qui régénère son
    # rapport en boucle consommerait ce budget partagé sans aucune
    # transaction en face. Fail-closed si Redis est injoignable (comme
    # partout où allow_attempt est déjà utilisé) : mieux vaut refuser que
    # laisser passer sans limite.
    if not rate_limit_service.allow_attempt(f"reports:{owner_id}:{report_key}"):
        raise HTTPException(429, "Trop de générations de ce rapport récemment, réessaie dans quelques minutes.")

    profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(400, "Compte Stripe non connecté")

    requested_start = int(datetime.fromisoformat(start_date).timestamp())
    requested_end = int(datetime.fromisoformat(end_date).timestamp())
    try:
        # Fenêtre réellement disponible pour CE rapport sur CE compte, lue
        # chez Stripe plutôt que devinée. data_available_start vaut la date
        # de création du compte connecté (un compte créé le 02/12 n'a
        # aucune donnée avant), et data_available_end la dernière journée
        # finalisée. Sortir de cette fenêtre fait échouer le ReportRun avec
        # un message technique que le marchand ne peut pas interpréter
        # ("Data for the report type ... is only available starting at...",
        # constaté le 2026-12-21).
        #
        # Remplace un clamp "hier minuit" codé en dur, qui était une
        # approximation fausse : les deux rapports de la liste blanche ont
        # des data_available_end DIFFÉRENTS (20:00 et 00:00 le même jour),
        # qu'aucune heuristique locale ne pouvait deviner.
        report_type_obj = stripe.reporting.ReportType.retrieve(
            report_meta["stripe_report_type"],
            stripe_account=profile.stripe_account_id,
        )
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

        covered_start = datetime.fromtimestamp(interval_start, timezone.utc).strftime("%Y-%m-%d")
        covered_end = datetime.fromtimestamp(interval_end, timezone.utc).strftime("%Y-%m-%d")
        report_run = stripe.reporting.ReportRun.create(
            report_type=report_meta["stripe_report_type"],
            parameters={
                "interval_start": interval_start,
                "interval_end": interval_end,
            },
            stripe_account=profile.stripe_account_id,
        )
    except stripe.error.StripeError as e:
        msg = e.user_message or str(e)
        if "is only available through" in msg:
            raise HTTPException(400, "Les données du jour même ne sont pas encore finalisées. Choisis une date de fin antérieure à aujourd'hui.")
        # Renvoyer le texte Stripe brut ("requires a live mode key") laisse
        # le marchand face à un message technique qui ne lui dit pas quoi
        # faire - et le "quoi faire" est : rien, tant que la plateforme
        # tourne sur une clé de test (voir live_mode_only ci-dessus).
        if report_meta.get("live_mode_only") and "live mode" in msg.lower():
            raise HTTPException(
                400,
                "Ce rapport n'est disponible qu'en mode réel : Stripe ne le génère pas sur des données de test.",
            )
        raise HTTPException(400, f"Erreur Stripe : {msg}")
    for _ in range(30):
        run = stripe.reporting.ReportRun.retrieve(
            report_run.id,
            stripe_account=profile.stripe_account_id
        )
        if run.status == "succeeded":
            break
        if run.status == "failed":
            raise HTTPException(500, "La génération du rapport a échoué côté Stripe")
        time.sleep(2)
    else:
        raise HTTPException(504, "Le rapport prend trop de temps à se générer, réessaie dans un instant")
    file_id = run.result.id
    file_url = f"https://files.stripe.com/v1/files/{file_id}/contents"
    resp = requests.get(file_url, auth=(stripe.api_key, ""), headers={"Stripe-Account": profile.stripe_account_id})
    if resp.status_code != 200:
        raise HTTPException(500, "Impossible de récupérer le fichier du rapport")
    return StreamingResponse(
        iter([resp.content]),
        media_type="text/csv",
        # Dates EFFECTIVES, pas celles demandées : le clamp sur la fenêtre
        # disponible est silencieux, un nom reprenant des dates absentes du
        # fichier induirait en erreur.
        headers={"Content-Disposition": f"attachment; filename={report_meta['filename_prefix']}_{covered_start}_{covered_end}.csv"}
    )


@router.get("/reports/{report_key}")
async def download_report(
    report_key: str,
    start_date: str,
    end_date: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user)
):
    """`async def` + run_isolated plutôt qu'une route `def` : la
    génération d'un rapport Stripe est asynchrone CHEZ STRIPE, on la
    sonde jusqu'à 30 fois avec 2s d'attente (voir la boucle ci-dessus),
    soit jusqu'à ~60s. Déclarée `def`, cette route occuperait tout ce
    temps une place du pool par défaut de 40 partagé avec les ~160 autres
    routes synchrones - quelques marchands téléchargeant un rapport en
    même temps suffiraient à ralentir des requêtes qui, elles, ne
    dépendent d'aucun service externe.

    report_key validé dans la liste blanche ALLOWED_REPORTS avant tout
    appel Stripe (voir _download_report_blocking) - jamais un report_type
    Stripe passé tel quel par le frontend, qui pourrait sinon cibler un
    rapport non prévu pour ce flux (paramètres obligatoires manquants,
    portée platform-wide plutôt que compte unique)."""
    return await run_isolated(
        _download_report_blocking, report_key, start_date, end_date, db, membership.workspace_id
    )


@router.post("/reports/connect-session")
def create_connect_session(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user)
):
    owner_id = membership.workspace_id
    profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(400, "Compte Stripe non connecté")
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
