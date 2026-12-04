from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import UserDB, Webhook, WebhookDeliveryLog, Payment
from backend.auth import get_current_user
from backend.security import assert_public_webhook_url, encrypt_secret, decrypt_secret
from pydantic import BaseModel
from typing import List
import httpx
from datetime import datetime, timezone
import secrets
import uuid
import hmac
import hashlib
import json

router = APIRouter()

class WebhookCreate(BaseModel):
    url: str
    events: List[str]

@router.get("/webhooks-api")
def get_webhooks(
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    webhooks = db.query(Webhook).filter(Webhook.user_id == current_user.id).all()
    return [
        {
            "id": w.id,
            "url": w.url,
            "events": w.events.split(","),
            "is_active": w.is_active,
            "last_triggered": w.last_triggered.isoformat() if w.last_triggered else None
        }
        for w in webhooks
    ]

@router.post("/webhooks-api")
def create_webhook(
    data: WebhookCreate,
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        assert_public_webhook_url(data.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # raw_secret : montré UNE SEULE FOIS au marchand dans cette réponse,
    # jamais recalculable ensuite (même principe que sk_live_, routes/
    # api_keys.py) - c'est lui qui sert à vérifier le HMAC envoyé dans
    # X-Xepay-Signature, donc sa compromission permettrait de forger des
    # événements. webhook.secret stocke sa version CHIFFRÉE
    # (encrypt_secret, même mécanisme que ShopifyShop.access_token) :
    # send_webhook_event (services/webhook_service.py) le déchiffre à
    # l'envoi, jamais de secret en clair en base.
    raw_secret = "xepay_whsec_" + secrets.token_hex(32)
    webhook = Webhook(
        user_id=current_user.id,
        url=data.url,
        events=",".join(data.events),
        is_active=True,
        secret=encrypt_secret(raw_secret)
    )
    db.add(webhook)
    db.commit()
    db.refresh(webhook)
    return {
        "message": "Webhook créé",
        "id": webhook.id,
        "secret": raw_secret
    }

@router.delete("/webhooks-api/{webhook_id}")
def delete_webhook(
    webhook_id: str,
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    
    webhook = db.query(Webhook).filter(
        Webhook.id == webhook_id,
        Webhook.user_id == current_user.id
    ).first()

    if not webhook:
        raise HTTPException(status_code=404, detail="Webhook introuvable")
    db.delete(webhook)
    db.commit()
    return {"message": "Webhook supprimé"}

@router.post("/webhooks-api/{webhook_id}/test")
async def test_webhook(
    webhook_id: str,
    current_user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    webhook = db.query(Webhook).filter(
        Webhook.id == webhook_id,
        Webhook.user_id == current_user.id
    ).first()

    if not webhook:
        raise HTTPException(
            status_code=404,
            detail="Webhook introuvable"
        )

    # Récupérer un paiement réel de l'utilisateur
    payment = db.query(Payment).filter(
        Payment.user_id == current_user.id,
        Payment.status == "paid"
    ).order_by(Payment.created_at.desc()).first()

    if not payment:
        raise HTTPException(
            status_code=400,
            detail="Aucun paiement réussi disponible pour effectuer le test"
        )

    now = datetime.now(timezone.utc)

    payload = {
        "id": f"evt_{uuid.uuid4().hex}",
        "timestamp": int(now.timestamp()),
        "event": "payment.success",
        "data": {
            "amount": payment.amount_local,
            "currency": payment.currency_local,
            "user_id": str(payment.user_id),
            "link_id": str(payment.link_id)
        }
    }

    status_code = 0
    success = False
    error_message = None

    try:
        assert_public_webhook_url(webhook.url)
        raw_body = json.dumps(
            payload,
            separators=(",", ":"),
            ensure_ascii=False
        ).encode("utf-8")
        # webhook.secret est CHIFFRÉ (encrypt_secret, voir POST
        # /webhooks-api ci-dessus) - jamais utilisé en clair pour signer.
        signature = hmac.new(
            decrypt_secret(webhook.secret).encode("utf-8"),
            raw_body,
            hashlib.sha256
        ).hexdigest()
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                webhook.url,
                content=raw_body,
                headers={
                    "Content-Type": "application/json",
                    # Sans préfixe "X-" (RFC 6648) et avec des tirets,
                    # jamais des underscores - voir le même choix dans
                    # send_webhook_event, services/webhook_service.py.
                    "Xepay-Signature": signature,
                    "Xepay-Event": payload["event"],
                    "Xepay-Timestamp": str(payload["timestamp"])
                }
            )
        status_code = response.status_code
        success = 200 <= status_code < 300
        if not success:
            error_message = f"HTTP {status_code}"
    except httpx.TimeoutException:
        error_message = "Timeout lors de l'envoi du webhook"
    except httpx.RequestError as e:
        error_message = str(e)
    except ValueError as e:
        error_message = str(e)
    except Exception as e:
        # Secret illisible (créé avant ce chiffrement, en clair, jamais
        # migré - choix explicite) : ne doit jamais lever un 500 nu sur
        # un test manuel déclenché depuis le dashboard.
        error_message = f"Secret webhook illisible : {e}"
    webhook.last_triggered = now
    log = WebhookDeliveryLog(
        user_id=current_user.id,
        webhook_id=webhook.id,
        url=webhook.url,
        event=payload["event"],
        status_code=status_code,
        success=success,
        created_at=now
    )
    db.add(log)
    db.commit()
    return {
        "success": success,
        "status_code": status_code,
        "error": error_message,
        "event_id": payload["id"]
    }