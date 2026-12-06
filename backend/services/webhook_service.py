import json
import logging
import time
import hmac
import hashlib
import uuid
import requests
from datetime import datetime, timezone
from backend.database import SessionLocal
from backend.external_call_pool import run_isolated
from backend.models import Webhook, WebhookDeliveryLog
from backend.security import assert_public_webhook_url, decrypt_secret

logger = logging.getLogger(__name__)


async def send_webhook_event(
    user_id: str,
    event_type: str,
    data: dict
):
    """Point d'entrée : confine la livraison dans le pool de threads
    DÉDIÉ aux appels externes (backend/external_call_pool.py).

    `async def` volontairement : les appelants passent cette fonction à
    `background_tasks.add_task(...)`, et Starlette await une coroutine
    directement sur la boucle d'événements - sans consommer de place
    dans le pool par défaut de 40, partagé avec toutes les routes
    synchrones. L'attente réelle (jusqu'à ~19s par endpoint : 3
    tentatives, 5s de timeout, 2s de backoff) a lieu dans le pool dédié.

    Un appelant DÉJÀ dans ce pool appelle send_webhook_event_blocking
    directement (voir process_checkout_session_payment).
    """
    await run_isolated(send_webhook_event_blocking, user_id, event_type, data)


def send_webhook_event_blocking(
    user_id: str,
    event_type: str,
    data: dict
):
    """
    Envoie un événement webhook aux endpoints actifs
    abonnés à cet événement.
    Ouvre et ferme sa propre session DB : destinée à être
    exécutée hors du cycle de vie de la requête (BackgroundTasks).
    """
    db = SessionLocal()
    try:
        webhooks = db.query(Webhook).filter(Webhook.user_id == user_id, Webhook.is_active == True).all()
        for webhook in webhooks:
            if event_type not in webhook.events.split(","):
                continue
            try:
                # webhook.secret est CHIFFRÉ (encrypt_secret, voir POST
                # /webhooks-api) - jamais utilisé en clair pour signer.
                decrypted_secret = decrypt_secret(webhook.secret)
            except Exception:
                # Un secret créé avant ce chiffrement (en clair, jamais
                # migré - choix explicite) lève ici plutôt que de signer
                # avec le texte brut : ne doit jamais faire échouer la
                # livraison des AUTRES webhooks de ce même marchand.
                logger.exception(
                    "Secret illisible pour le webhook %s (user_id=%s) - livraison ignorée",
                    webhook.id, user_id,
                )
                log = WebhookDeliveryLog(
                    user_id=user_id, webhook_id=webhook.id, url=webhook.url,
                    event=event_type, status_code=0, success=False,
                    created_at=datetime.now(timezone.utc),
                )
                db.add(log)
                webhook.status = "error"
                continue
            payload = {
                "id": f"evt_{uuid.uuid4().hex}",
                "timestamp": int(time.time()),
                "event": event_type,
                "data": data
            }
            raw_body = json.dumps(
                payload,
                separators=(",", ":"),
                ensure_ascii=False
            ).encode("utf-8")
            signature = hmac.new(
                decrypted_secret.encode("utf-8"),
                raw_body,
                hashlib.sha256
            ).hexdigest()
            success = False
            final_status_code = 0
            try:
                assert_public_webhook_url(webhook.url)
            except ValueError:
                pass
            else:
                for attempt in range(3):
                    try:
                        response = requests.post(
                            webhook.url,
                            content=raw_body,
                            headers={
                                "Content-Type": "application/json",
                                # Sans préfixe "X-" (RFC 6648, qui déconseille
                                # ce préfixe depuis 2012 - même choix que
                                # Stripe-Signature chez Stripe) et avec des
                                # TIRETS, jamais des underscores : plusieurs
                                # reverse proxies (Nginx par défaut) retirent
                                # silencieusement les en-têtes contenant un
                                # underscore (underscores_in_headers off).
                                "Xepay-Signature": signature,
                                "Xepay-Event": event_type,
                                "Xepay-Timestamp": str(
                                    payload["timestamp"]
                                )
                            },
                            timeout=5
                        )
                        final_status_code = response.status_code
                        if 200 <= response.status_code < 300:
                            success = True
                            break
                    except requests.RequestException:
                        final_status_code = 0
                    if attempt < 2:
                        time.sleep(2)
            log = WebhookDeliveryLog(
                user_id=user_id,
                webhook_id=webhook.id,
                url=webhook.url,
                event=event_type,
                status_code=final_status_code,
                success=success,
                created_at=datetime.now(timezone.utc)
            )
            db.add(log)
            webhook.last_triggered = datetime.now(timezone.utc)
            webhook.status = "active" if success else "error"
            webhook.last_status_code = final_status_code
        db.commit()
    finally:
        db.close()
