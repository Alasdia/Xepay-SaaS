import time
import stripe
import requests
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.external_call_pool import run_isolated
from backend.models import Profile, WorkspaceUser
from backend.middleware.authorization import require_capability
from backend.auth import get_current_user
import os

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

router = APIRouter()

def _download_financial_report_blocking(start_date: str, end_date: str, db: Session, owner_id: str):
    profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(400, "Compte Stripe non connecté")
    end_dt = datetime.fromisoformat(end_date)
    yesterday_end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    if end_dt.replace(tzinfo=timezone.utc) >= yesterday_end:
        end_dt = yesterday_end - timedelta(seconds=1)
    try:
        report_run = stripe.reporting.ReportRun.create(
            report_type="balance.summary.1",
            parameters={
                "interval_start": int(datetime.fromisoformat(start_date).timestamp()),
                "interval_end": int(datetime.fromisoformat(end_date).timestamp()),
            },
            stripe_account=profile.stripe_account_id,
        )
    except stripe.error.StripeError as e:
        msg = e.user_message or str(e)
        if "is only available through" in msg:
            raise HTTPException(400, "Les données du jour même ne sont pas encore finalisées. Choisis une date de fin antérieure à aujourd'hui.")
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
        headers={"Content-Disposition": f"attachment; filename=rapport_financier_{start_date}_{end_date}.csv"}
    )


@router.get("/reports/financial")
async def download_financial_report(
    start_date: str,
    end_date: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("export_reports")),
    _=Depends(get_current_user)
):
    """`async def` + run_isolated plutôt qu'une route `def` : la
    génération d'un rapport Stripe est asynchrone CHEZ STRIPE, on la
    sonde jusqu'à 30 fois avec 2s d'attente (voir la boucle ci-dessus),
    soit jusqu'à ~60s. Déclarée `def`, cette route occupait tout ce temps
    une place du pool par défaut de 40 partagé avec les ~160 autres
    routes synchrones - quelques marchands téléchargeant leur rapport en
    même temps suffisaient à ralentir des requêtes qui, elles, ne
    dépendent d'aucun service externe."""
    return await run_isolated(
        _download_financial_report_blocking, start_date, end_date, db, membership.workspace_id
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