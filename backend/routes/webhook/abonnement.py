from fastapi import APIRouter, Request, Header, HTTPException, Depends, Query
from sqlalchemy.orm import Session
import stripe
import os
from datetime import datetime, timezone, timedelta
from backend.database import SessionLocal
from backend.models import UserDB, WorkspaceUser, Profile
from backend.middleware.authorization import require_manager
from backend.routes.webhook.stripe import get_authorized_connect_profile
from backend.database import get_db
from backend.routes.webhook.paiement import _download_invoice_pdf
from backend.services.email_service import (
    send_subscription_email,
    send_subscription_updated_email,
    send_subscription_canceled_email,
    send_payment_failed_subscription_email,
    is_notification_enabled
)

router = APIRouter()

STRIPE_WEBHOOK_SECRET_SUBSCRIPTION = os.getenv("STRIPE_WEBHOOK_SECRET_SUBSCRIPTION")


def _resolve_subscription_user(db: Session, invoice: dict):
    """Retrouve le marchand abonné à partir d'une facture d'abonnement SaaS
    Xepay, par ordre de fiabilité décroissante - partagé par invoice.paid
    et invoice.payment_failed, qui ont exactement le même besoin."""
    # 1) user_id directement (metadata de l'abonnement, snapshotée sur la
    # facture via subscription_details) - indépendant de la version d'API
    # négociée par ce point de terminaison webhook, contrairement à
    # customer_account ci-dessous (champ preview, pas garanti présent sur
    # CE webhook selon sa version configurée côté Dashboard Stripe).
    sub_details_meta = (invoice.get("subscription_details") or {}).get("metadata") or {}
    user_id = sub_details_meta.get("user_id")
    if user_id:
        user = db.query(UserDB).filter(UserDB.id == user_id).first()
        if user:
            return user
    # 2) customer_account (compte v2, voir account_configuration dans
    # /signup) - cas normal pour tout nouvel abonnement.
    customer_account_id = invoice.get("customer_account")
    if customer_account_id:
        profile = db.query(Profile).filter(Profile.stripe_account_id == customer_account_id).first()
        if profile:
            user = db.query(UserDB).filter(UserDB.id == profile.user_id).first()
            if user:
                return user
    # 3) customer_id (Customer v1, stripe_customer_id) - utile uniquement
    # pour un éventuel abonnement créé avant ce changement.
    customer_id = invoice.get("customer")
    if customer_id:
        return db.query(UserDB).filter(UserDB.stripe_customer_id == customer_id).first()
    return None

@router.post("/webhook")
async def stripe_webhook(request: Request, stripe_signature: str = Header(None, alias="stripe-signature")):
    payload = await request.body()
    try:
        event = stripe.Webhook.construct_event(
            payload,
            stripe_signature,
            STRIPE_WEBHOOK_SECRET_SUBSCRIPTION
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    event_type = event["type"]
    db = SessionLocal()
    try:
        if event_type == "checkout.session.completed":
            session = event["data"]["object"].to_dict()
            if session.get("mode") == "subscription":
                subscription_id = session.get("subscription")
                if not subscription_id:
                    return {"status": "error", "message": "Missing subscription ID"}
                subscription_obj = stripe.Subscription.retrieve(subscription_id)
                subscription = subscription_obj.to_dict()
                invoice_id = subscription.get("latest_invoice")
                invoice_pdf = None
                if invoice_id:
                    invoice_obj = stripe.Invoice.retrieve(invoice_id)
                    invoice = invoice_obj.to_dict()
                    invoice_pdf = invoice.get("invoice_pdf")
                session_meta = session.get("metadata") or {}
                sub_meta = subscription.get("metadata") or {}
                user_id = session_meta.get("user_id") or sub_meta.get("user_id")
                plan = session_meta.get("plan") or sub_meta.get("plan", "pro")
                if not user_id:
                    return {"status": "error", "message": "Missing user_id"}

                user = db.query(UserDB).filter(UserDB.id == user_id).first()
                if user:
                    period_end_timestamp = subscription.get("current_period_end")
                    if period_end_timestamp:
                        current_period_end = datetime.fromtimestamp(
                            period_end_timestamp, 
                            tz=timezone.utc
                        )
                    else:
                        current_period_end = datetime.now(timezone.utc) + timedelta(days=30)
                    user.plan = plan
                    user.plan_started_at = datetime.now(timezone.utc)
                    user.plan_expires_at = current_period_end
                    # stripe_customer_id n'est plus renseigné : la session
                    # est désormais facturée via customer_account (le MÊME
                    # compte v2 que Profile.stripe_account_id, voir
                    # account_configuration dans /signup) - session.get
                    # ("customer") reste None sur ce flux, le dupliquer ici
                    # n'apporterait rien.
                    user.stripe_subscription_id = subscription_id
                    user.subscription_status = subscription.get("status", "active")
                    user.cancel_at_period_end = subscription.get("cancel_at_period_end", False)
                    db.commit()
                    if user.email and is_notification_enabled(user, "produits.subscription_created"):
                        # PDF joint, jamais un lien (voir
                        # send_subscription_email) - best-effort : une
                        # facture non envoyée ne doit pas faire échouer
                        # l'activation de l'abonnement, déjà commitée.
                        try:
                            pdf_bytes = _download_invoice_pdf(invoice_pdf)
                            if pdf_bytes:
                                send_subscription_email(user.email, plan, pdf_bytes)
                            else:
                                print(f"⚠️ Abonnement {subscription_id} : PDF de facture non téléchargeable")
                        except Exception as e:
                            print(f"⚠️ Abonnement {subscription_id} : échec envoi facture : {e}")
        elif event_type == "customer.subscription.updated":
            subscription = event["data"]["object"].to_dict()
            sub_meta = subscription.get("metadata") or {}
            user_id = sub_meta.get("user_id")
            stripe_sub_id = subscription.get("id")
            user = None
            if user_id:
                user = db.query(UserDB).filter(UserDB.id == user_id).first()
            if not user and stripe_sub_id:
                user = db.query(UserDB).filter(UserDB.stripe_subscription_id == stripe_sub_id).first()
            if user:
                plan = sub_meta.get("plan", user.plan)
                status = subscription.get("status")
                user.plan = plan
                user.subscription_status = status
                user.cancel_at_period_end = subscription.get("cancel_at_period_end", False)
                if subscription.get("status") == "active":
                    raw_period_end = subscription.get("current_period_end")
                    if raw_period_end:
                        current_period_end = datetime.fromtimestamp(
                            raw_period_end,
                            tz=timezone.utc
                        )
                        user.plan_expires_at = current_period_end
                db.commit()
                if user and user.email and is_notification_enabled(user, "produits.subscription_updated"):
                    send_subscription_updated_email(user.email, plan, status)
        elif event_type == "customer.subscription.deleted":
            subscription = event["data"]["object"].to_dict()
            sub_meta = subscription.get("metadata") or {}
            user_id = sub_meta.get("user_id")
            user = db.query(UserDB).filter(UserDB.id == user_id).first() if user_id else None
            if user:
                user.plan = "free"
                user.subscription_status = "canceled"
                user.stripe_subscription_id = None
                db.commit()
                print("⚠️ ABONNEMENT RÉSILIÉ -> RETOUR AU PLAN FREE")
                if user and user.email and is_notification_enabled(user, "produits.subscription_canceled"):
                    send_subscription_canceled_email(user.email)
        elif event_type == "invoice.paid":
            # Facture d'ÉCHÉANCE de l'abonnement SaaS Xepay. La toute
            # première facture est volontairement ignorée ici : elle est
            # déjà envoyée par checkout.session.completed ci-dessus, et la
            # traiter aussi enverrait deux emails à la souscription.
            invoice = event["data"]["object"].to_dict()
            if invoice.get("billing_reason") == "subscription_create":
                return {"status": "ignored"}
            user = _resolve_subscription_user(db, invoice)
            if user and user.email and is_notification_enabled(user, "produits.invoice_paid"):
                # Best-effort : aucun état n'est modifié ici (le plan et sa
                # date d'expiration sont tenus à jour par
                # customer.subscription.updated), donc un échec d'envoi ne
                # doit surtout pas faire retenter l'événement.
                try:
                    pdf_bytes = _download_invoice_pdf(invoice.get("invoice_pdf"))
                    if pdf_bytes:
                        send_subscription_email(
                            user.email, user.plan, pdf_bytes, is_renewal=True
                        )
                    else:
                        print(f"⚠️ Échéance {invoice.get('id')} : PDF de facture non téléchargeable")
                except Exception as e:
                    print(f"⚠️ Échéance {invoice.get('id')} : échec envoi facture : {e}")
        elif event_type == "invoice.payment_failed":
            invoice = event["data"]["object"].to_dict()
            customer_email = invoice.get("customer_email")
            user = _resolve_subscription_user(db, invoice)
            if user:
                user.subscription_status = "past_due"
                db.commit()
                target_email = customer_email or user.email
                if target_email and is_notification_enabled(user, "produits.subscription_payment_failed"):
                    send_payment_failed_subscription_email(target_email)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Erreur interne webhook")
    finally:
        db.close()
    return {"status": "ok"}
