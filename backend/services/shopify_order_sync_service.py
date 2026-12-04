"""Synchronisation du statut payé vers Shopify, une fois qu'un Link Xepay
créé pour une commande Shopify (voir routes/webhook/shopify.py,
models.ShopifyOrderPayment) est réellement payé - appelée depuis
process_checkout_session_payment (routes/webhook/paiement.py), juste
après que le paiement Xepay lui-même soit déjà committé.

sync_order_paid_with_shopify() est volontairement SYNCHRONE (comme son
appelant, qui tourne dans un thread pool - voir le docstring de
process_checkout_session_payment) et ne lève JAMAIS : un problème côté
Shopify (token révoqué, commande déjà marquée payée manuellement par le
marchand, panne réseau...) ne doit jamais remettre en cause le paiement
Xepay déjà crédité au wallet du marchand - best-effort, même logique que
l'envoi de facture PDF/email dans process_checkout_session_payment.

RETRY avec backoff (ajouté le 2026-11-28, même pattern que
SETTLEMENT_RETRY_DELAYS_SECONDS dans webhook/paiement.py) : un échec
TRANSITOIRE (rate limit, panne réseau/5xx) laissait jusqu'ici la
commande définitivement désynchronisée côté Shopify après une seule
tentative, sans aucun moyen de la rattraper - voir
_run_shopify_call_with_retries. Ne retente JAMAIS un refus Shopify
DÉFINITIF (scope manquant, userError métier - ex. commande déjà
annulée) : aucun nombre de tentatives ne changerait ce résultat.

REMBOURSEMENT (ajouté le 2026-11-28, demande explicite : la
fonctionnalité de remboursement Xepay existante - routes/payout.py -
ne touchait jusqu'ici jamais Shopify) - sync_order_refund_with_shopify/
sync_draft_order_refund_with_shopify répercutent un remboursement
Xepay vers Shopify (refundCreate), en référençant la transaction
d'origine capturée au moment du paiement (shopify_transaction_id/
_gateway, voir mark_order_as_paid/complete_draft_order,
shopify_service.py).

SENS INVERSE (ajouté le 2026-11-28, même demande) -
sync_shopify_initiated_refund traite le cas où le marchand rembourse
DIRECTEMENT dans l'admin Shopify (webhook REFUNDS_CREATE, routes/
webhook/shopify.py) : déclenche le VRAI remboursement Stripe (sans ça,
le client ne serait jamais remboursé pour de vrai, seul l'affichage
Shopify changerait) - reprend les mêmes primitives Stripe que
routes/payout.py::refund_payment (direct vs destination charge,
jamais refund_application_fee) mais reste volontairement SÉPARÉE de
cette route plutôt que de la refactorer : routes/payout.py n'a aucun
harness de test existant, une extraction aurait risqué d'introduire
une régression sur du code qui déplace de l'argent réel, sans filet
pour la détecter."""

import asyncio
import logging
import time
from datetime import datetime, timezone
from decimal import Decimal

import stripe
from sqlalchemy.orm import Session

from backend.models import Link, Payment, Profile, ShopifyDraftOrderPayment, ShopifyOrderPayment, ShopifyShop, Wallet, WalletTransaction
from backend.security import decrypt_secret
from backend.services.notification_service import create_notification
from backend.services.shopify_service import (
    ShopifyAPIError,
    ShopifyRateLimitError,
    complete_draft_order,
    order_gid,
    mark_order_as_paid,
    refund_order_payment,
)

logger = logging.getLogger(__name__)

# Backoff croissant, même esprit que SETTLEMENT_RETRY_DELAYS_SECONDS
# (webhook/paiement.py) - 5 tentatives supplémentaires, ~70s de patience
# cumulée : largement suffisant pour une panne réseau/un rate limit
# ponctuel, jamais pensé pour une panne Shopify de plusieurs minutes ni
# pour un token révoqué au moment du paiement - voir
# reconcile_unsynced_shopify_payments plus bas pour ces 2 cas (panne
# prolongée, reconnexion après révocation), ajoutée le 2026-11-28.
SHOPIFY_SYNC_RETRY_DELAYS_SECONDS = [2, 5, 10, 20, 30]
MAX_SHOPIFY_SYNC_ATTEMPTS = len(SHOPIFY_SYNC_RETRY_DELAYS_SECONDS) + 1


def _run_shopify_call_with_retries(call, *, log_context: str):
    """Exécute call() (une coroutine déjà fermée sur ses arguments, ex.
    `lambda: mark_order_as_paid(shop, token, order_id)`) via asyncio.run,
    en retentant UNIQUEMENT sur une erreur transitoire :
    ShopifyRateLimitError (throttling, toujours transitoire par
    définition), ou ShopifyAPIError dont status_code est None (panne
    réseau/timeout, voir _admin_graphql) ou >= 500 (panne Shopify).
    Toute autre ShopifyAPIError (ShopifyScopeError incluse - son
    status_code vaut 200, ACCESS_DENIED - ou une vraie userError
    métier) est relevée IMMÉDIATEMENT sans retenter : un refus
    DÉFINITIF de Shopify ne devient jamais un succès en réessayant."""
    last_error = None
    for attempt in range(MAX_SHOPIFY_SYNC_ATTEMPTS):
        try:
            return asyncio.run(call())
        except ShopifyRateLimitError as e:
            last_error = e
        except ShopifyAPIError as e:
            if e.status_code is not None and e.status_code < 500:
                raise
            last_error = e
        if attempt < len(SHOPIFY_SYNC_RETRY_DELAYS_SECONDS):
            logger.warning(
                "%s : échec transitoire (tentative %d/%d) - nouvelle tentative dans %ss",
                log_context, attempt + 1, MAX_SHOPIFY_SYNC_ATTEMPTS, SHOPIFY_SYNC_RETRY_DELAYS_SECONDS[attempt],
            )
            time.sleep(SHOPIFY_SYNC_RETRY_DELAYS_SECONDS[attempt])
    raise last_error


def _pick_relevant_transaction(transactions: list[dict] | None) -> dict | None:
    """Choisit, parmi les transactions renvoyées par orderMarkAsPaid/
    draftOrderComplete (ajouté le 2026-11-28), celle à retenir comme
    "transaction d'origine" pour un remboursement futur via
    refundCreate - kind SALE ou CAPTURE (les 2 seuls types qu'un
    refundCreate peut référencer comme parentId, confirmé contre le
    schéma Shopify), et status SUCCESS (jamais une transaction en
    échec/en attente). La plus RÉCENTE en cas de plusieurs candidates
    (shopify.dev ne garantit aucun ordre précis)."""
    candidates = [t for t in (transactions or []) if t.get("kind") in ("SALE", "CAPTURE") and t.get("status") == "SUCCESS"]
    return candidates[-1] if candidates else None


def sync_order_paid_with_shopify(db: Session, link, xepay_reference: str) -> None:
    order_payment = (
        db.query(ShopifyOrderPayment)
        .filter(ShopifyOrderPayment.link_id == link.id)
        .first()
    )
    if not order_payment or order_payment.marked_paid_at:
        return

    shop_row = (
        db.query(ShopifyShop)
        .filter(ShopifyShop.shop_domain == order_payment.shop_domain)
        .first()
    )
    if not shop_row or not shop_row.access_token:
        logger.warning(
            "Commande Shopify %s (%s) payée côté Xepay mais boutique introuvable/sans token",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return

    try:
        access_token = decrypt_secret(shop_row.access_token)
        # asyncio.run() (dans _run_shopify_call_with_retries) : sûr ici
        # car process_checkout_session_payment tourne dans un thread du
        # pool (BackgroundTasks sur une fonction def, pas async def) -
        # jamais appelé depuis l'event loop principal, donc aucune
        # boucle asyncio déjà en cours dans CE thread (asyncio.run
        # lèverait sinon RuntimeError).
        order = _run_shopify_call_with_retries(
            lambda: mark_order_as_paid(order_payment.shop_domain, access_token, order_payment.shopify_order_id),
            log_context=f"orderMarkAsPaid pour la commande Shopify {order_payment.shopify_order_id} ({order_payment.shop_domain})",
        )
    except ShopifyAPIError:
        logger.exception(
            "Échec orderMarkAsPaid pour la commande Shopify %s (%s)",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return
    except Exception:
        logger.exception(
            "Erreur inattendue lors du marquage payé de la commande Shopify %s (%s)",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return

    order_payment.marked_paid_at = datetime.now(timezone.utc)
    order_payment.xepay_reference = xepay_reference
    # Capture de la transaction d'origine (ajoutée le 2026-11-28) - SEULE
    # référence utilisable plus tard pour rembourser cette commande via
    # refundCreate (voir sync_order_refund_with_shopify) ; absente si
    # Shopify n'en renvoie aucune de kind/status attendu (rare, dégrade
    # juste en "remboursement non synchronisable pour cette commande",
    # jamais une erreur bloquante ici).
    transaction = _pick_relevant_transaction((order or {}).get("transactions"))
    if transaction:
        order_payment.shopify_transaction_id = transaction.get("id")
        order_payment.shopify_transaction_gateway = transaction.get("gateway")
    db.commit()

    # Notification (ajoutée le 2026-11-28) - CORRIGE une asymétrie avec
    # sync_draft_order_paid_with_shopify ci-dessous, qui notifiait déjà
    # le paiement d'une commande créée depuis Xepay mais pas celui
    # d'une commande créée SUR la boutique et payée via le gateway
    # manuel "Xepay" (ce cas-ci) - le marchand ne doit pas comprendre
    # "payée via Xepay" uniquement pour une moitié des commandes
    # possibles. Volontairement APRÈS le commit : un échec de
    # notification ne doit jamais faire perdre le marquage déjà
    # committé (create_notification ne lève jamais de toute façon, mais
    # même précaution que sync_draft_order_paid_with_shopify).
    try:
        create_notification(
            db, order_payment.merchant_id, "shopify_order_paid",
            "Commande Shopify payée via Xepay",
            f"La commande {order_payment.shopify_order_id} vient d'être payée par le client via un lien Xepay.",
        )
    except Exception:
        logger.exception(
            "Échec notification de paiement pour la commande Shopify %s (%s)",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )


def sync_draft_order_paid_with_shopify(db: Session, link, xepay_reference: str) -> None:
    """Pendant de sync_order_paid_with_shopify ci-dessus pour une commande
    créée DEPUIS le dashboard Xepay (voir models.ShopifyDraftOrderPayment,
    POST /shopify/draft-orders) - complete_draft_order (draftOrderComplete)
    marque la commande payée côté Shopify, inventaire décompté. Même
    garantie "ne lève jamais" que sync_order_paid_with_shopify : un souci
    Shopify ne doit jamais remettre en cause le paiement Xepay déjà
    crédité.

    create_notification en plus (demande explicite du 2026-11-28: "le
    marchand doit comprendre que cette commande... est payée via un
    lien xepay") - le marchand voit cette commande apparaître payée
    dans son admin Shopify SANS que paymentGatewayNames ne mentionne
    Xepay (complete_draft_order est appelée sans paymentGatewayId) ;
    cette notification est le seul canal qui le lui confirme sans
    ambiguïté. Volontairement APRÈS le commit du paiement ci-dessous,
    dans son propre try/except : un échec de notification ne doit
    jamais faire perdre le marquage déjà committé."""
    draft_order_payment = (
        db.query(ShopifyDraftOrderPayment)
        .filter(ShopifyDraftOrderPayment.link_id == link.id)
        .first()
    )
    if not draft_order_payment or draft_order_payment.completed_at:
        return

    shop_row = (
        db.query(ShopifyShop)
        .filter(ShopifyShop.shop_domain == draft_order_payment.shop_domain)
        .first()
    )
    if not shop_row or not shop_row.access_token:
        logger.warning(
            "Commande Shopify (draft %s, %s) payée côté Xepay mais boutique introuvable/sans token",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return

    try:
        access_token = decrypt_secret(shop_row.access_token)
        draft_order = _run_shopify_call_with_retries(
            lambda: complete_draft_order(draft_order_payment.shop_domain, access_token, draft_order_payment.draft_order_gid),
            log_context=f"draftOrderComplete pour la commande Shopify (draft {draft_order_payment.draft_order_gid}, {draft_order_payment.shop_domain})",
        )
    except ShopifyAPIError:
        logger.exception(
            "Échec draftOrderComplete pour la commande Shopify (draft %s, %s)",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return
    except Exception:
        logger.exception(
            "Erreur inattendue lors de la complétion de la commande Shopify (draft %s, %s)",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return

    draft_order_payment.completed_at = datetime.now(timezone.utc)
    draft_order_payment.xepay_reference = xepay_reference
    # order.id/transactions (ajoutés le 2026-11-28) - draft_order_gid
    # devient obsolète une fois complété (voir le docstring de
    # complete_draft_order) ; sans shopify_order_gid, impossible de
    # retrouver cette commande plus tard pour un remboursement.
    resulting_order = (draft_order or {}).get("order") or {}
    draft_order_payment.shopify_order_gid = resulting_order.get("id")
    transaction = _pick_relevant_transaction(resulting_order.get("transactions"))
    if transaction:
        draft_order_payment.shopify_transaction_id = transaction.get("id")
        draft_order_payment.shopify_transaction_gateway = transaction.get("gateway")
    db.commit()

    try:
        create_notification(
            db, draft_order_payment.merchant_id, "shopify_draft_order_paid",
            "Commande Shopify payée via Xepay",
            "Cette commande, créée depuis votre dashboard Xepay, vient d'être payée par le client via un lien Xepay.",
        )
    except Exception:
        logger.exception(
            "Échec notification de paiement pour la commande Shopify (draft %s, %s)",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )


def sync_order_refund_with_shopify(db: Session, link, refund_amount: float) -> None:
    """Répercute un remboursement Xepay vers Shopify (ajouté le
    2026-11-28, demande explicite - la fonctionnalité de remboursement
    Xepay ne touchait jusqu'ici jamais Shopify) pour une commande créée
    SUR la boutique - pendant de sync_order_paid_with_shopify ci-dessus.
    Appelée depuis routes/payout.py::refund_payment ET le filet de
    rattrapage charge.refunded (webhook/paiement.py), UNIQUEMENT une
    fois le remboursement Stripe réellement confirmé. Ne lève JAMAIS,
    même garantie que le reste de ce fichier - un souci Shopify ne doit
    jamais remettre en cause le remboursement Xepay déjà effectué côté
    Stripe."""
    order_payment = (
        db.query(ShopifyOrderPayment)
        .filter(ShopifyOrderPayment.link_id == link.id)
        .first()
    )
    if not order_payment or not order_payment.marked_paid_at or order_payment.refunded_at:
        return
    if not order_payment.shopify_transaction_id or not order_payment.shopify_transaction_gateway:
        logger.warning(
            "Remboursement commande Shopify %s (%s) : transaction d'origine inconnue, synchronisation Shopify impossible",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return

    shop_row = (
        db.query(ShopifyShop)
        .filter(ShopifyShop.shop_domain == order_payment.shop_domain)
        .first()
    )
    if not shop_row or not shop_row.access_token:
        logger.warning(
            "Commande Shopify %s (%s) remboursée côté Xepay mais boutique introuvable/sans token",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return

    try:
        access_token = decrypt_secret(shop_row.access_token)
        _run_shopify_call_with_retries(
            lambda: refund_order_payment(
                order_payment.shop_domain, access_token, order_payment.shopify_order_gid,
                order_payment.shopify_transaction_id, order_payment.shopify_transaction_gateway, refund_amount,
            ),
            log_context=f"refundCreate pour la commande Shopify {order_payment.shopify_order_id} ({order_payment.shop_domain})",
        )
    except ShopifyAPIError:
        logger.exception(
            "Échec refundCreate pour la commande Shopify %s (%s)",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return
    except Exception:
        logger.exception(
            "Erreur inattendue lors du remboursement de la commande Shopify %s (%s)",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )
        return

    order_payment.refunded_at = datetime.now(timezone.utc)
    db.commit()

    try:
        create_notification(
            db, order_payment.merchant_id, "shopify_order_refunded",
            "Commande Shopify remboursée via Xepay",
            f"La commande {order_payment.shopify_order_id} a été remboursée et la synchronisation avec Shopify a réussi.",
        )
    except Exception:
        logger.exception(
            "Échec notification de remboursement pour la commande Shopify %s (%s)",
            order_payment.shopify_order_id, order_payment.shop_domain,
        )


def sync_draft_order_refund_with_shopify(db: Session, link, refund_amount: float) -> None:
    """Pendant de sync_order_refund_with_shopify ci-dessus pour une
    commande créée DEPUIS le dashboard Xepay (ShopifyDraftOrderPayment) -
    mêmes garanties (ne lève jamais, best-effort)."""
    draft_order_payment = (
        db.query(ShopifyDraftOrderPayment)
        .filter(ShopifyDraftOrderPayment.link_id == link.id)
        .first()
    )
    if not draft_order_payment or not draft_order_payment.completed_at or draft_order_payment.refunded_at:
        return
    if not draft_order_payment.shopify_order_gid or not draft_order_payment.shopify_transaction_id or not draft_order_payment.shopify_transaction_gateway:
        logger.warning(
            "Remboursement commande Shopify (draft %s, %s) : référence de commande/transaction inconnue, synchronisation Shopify impossible",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return

    shop_row = (
        db.query(ShopifyShop)
        .filter(ShopifyShop.shop_domain == draft_order_payment.shop_domain)
        .first()
    )
    if not shop_row or not shop_row.access_token:
        logger.warning(
            "Commande Shopify (draft %s, %s) remboursée côté Xepay mais boutique introuvable/sans token",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return

    try:
        access_token = decrypt_secret(shop_row.access_token)
        _run_shopify_call_with_retries(
            lambda: refund_order_payment(
                draft_order_payment.shop_domain, access_token, draft_order_payment.shopify_order_gid,
                draft_order_payment.shopify_transaction_id, draft_order_payment.shopify_transaction_gateway, refund_amount,
            ),
            log_context=f"refundCreate pour la commande Shopify (draft {draft_order_payment.draft_order_gid}, {draft_order_payment.shop_domain})",
        )
    except ShopifyAPIError:
        logger.exception(
            "Échec refundCreate pour la commande Shopify (draft %s, %s)",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return
    except Exception:
        logger.exception(
            "Erreur inattendue lors du remboursement de la commande Shopify (draft %s, %s)",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )
        return

    draft_order_payment.refunded_at = datetime.now(timezone.utc)
    db.commit()

    try:
        create_notification(
            db, draft_order_payment.merchant_id, "shopify_draft_order_refunded",
            "Commande Shopify remboursée via Xepay",
            "Cette commande, créée depuis votre dashboard Xepay, a été remboursée et la synchronisation avec Shopify a réussi.",
        )
    except Exception:
        logger.exception(
            "Échec notification de remboursement pour la commande Shopify (draft %s, %s)",
            draft_order_payment.draft_order_gid, draft_order_payment.shop_domain,
        )


def _resolve_xepay_reference_for_link(db: Session, link) -> str | None:
    """Retrouve le "xepay_reference" tel qu'il aurait été passé à
    sync_order_paid_with_shopify/sync_draft_order_paid_with_shopify au
    moment réel du paiement (voir process_checkout_session_payment,
    webhook/paiement.py : reference_key = pi_id ou, à défaut, l'id de
    la session Stripe) - pour une reconciliation, on ne dispose plus de
    cette valeur en mémoire, seulement du Payment déjà committé.
    stripe_payment_intent_id couvre l'immense majorité des cas (pi_id
    quasi toujours présent) ; Payment.id en repli plutôt qu'un None qui
    empêcherait toute reconciliation pour une ligne par ailleurs bien
    payée."""
    payment = (
        db.query(Payment)
        .filter(Payment.link_id == link.id, Payment.status == "paid")
        .order_by(Payment.created_at.desc())
        .first()
    )
    if not payment:
        return None
    return payment.stripe_payment_intent_id or payment.id


def count_unsynced_paid_orders(db: Session, shop_domain: str) -> dict:
    """Combien de commandes sont RÉELLEMENT désynchronisées : payées côté
    Xepay mais restées impayées côté Shopify.

    Le critère doit rester IDENTIQUE à celui de
    reconcile_unsynced_shopify_payments ci-dessous (marked_paid_at/
    completed_at vide ET un Payment "paid" rattaché au Link) : compter
    les seules lignes sans date de synchro ferait remonter toutes les
    commandes dont le client n'a simplement pas encore payé - une
    fausse alerte permanente, pire que pas d'indicateur du tout.

    Sert à prévenir le marchand qu'un clic sur "Réessayer la
    synchronisation" est nécessaire : le bouton existait déjà mais rien
    n'indiquait jamais qu'il fallait l'utiliser (voir
    frontend/pages/spa/views/commerce.js)."""
    orders = (
        db.query(ShopifyOrderPayment.id)
        .join(Payment, Payment.link_id == ShopifyOrderPayment.link_id)
        .filter(
            ShopifyOrderPayment.shop_domain == shop_domain,
            ShopifyOrderPayment.marked_paid_at.is_(None),
            Payment.status == "paid",
        )
        .distinct()
        .count()
    )
    draft_orders = (
        db.query(ShopifyDraftOrderPayment.id)
        .join(Payment, Payment.link_id == ShopifyDraftOrderPayment.link_id)
        .filter(
            ShopifyDraftOrderPayment.shop_domain == shop_domain,
            ShopifyDraftOrderPayment.completed_at.is_(None),
            Payment.status == "paid",
        )
        .distinct()
        .count()
    )
    return {
        "orders": orders,
        "draft_orders": draft_orders,
        "total": orders + draft_orders,
    }


def reconcile_unsynced_shopify_payments(db: Session, shop_domain: str) -> dict:
    """Rattrape les commandes Shopify restées désynchronisées après un
    échec DÉFINITIF de sync_order_paid_with_shopify/sync_draft_order_
    paid_with_shopify (ajoutée le 2026-11-28, après constat que ni le
    retry avec backoff ci-dessus ni rien d'autre ne couvraient : un
    token révoqué au moment du paiement, ou une panne Shopify plus
    longue que les ~70s de patience du retry).

    Appelée (1) best-effort juste après une connexion/reconnexion OAuth
    réussie (shopify_callback, routes/shopify.py - le nouveau token
    peut réussir là où l'ancien a échoué) et (2) à la demande via
    POST /shopify/resync (bouton "Réessayer la synchronisation",
    Commerce > Shopify) - même fonction dans les 2 cas, jamais dupliquée.

    Ne lève JAMAIS : chaque ligne non synchronisée est traitée
    indépendamment (sync_order_paid_with_shopify/sync_draft_order_paid_
    with_shopify elles-mêmes ne lèvent déjà jamais, mais une ligne sans
    Payment "paid" associé - donc pas encore réellement payée côté
    Xepay - est simplement ignorée, ce n'est pas une erreur) - un échec
    sur une commande ne doit jamais empêcher de traiter les suivantes.
    Retourne un petit résumé (jamais exposé tel quel au client - voir
    routes/shopify.py) pour logguer/afficher combien de lignes ont
    réellement été rattrapées."""
    result = {"orders_synced": 0, "orders_still_failing": 0, "draft_orders_synced": 0, "draft_orders_still_failing": 0}

    unsynced_orders = (
        db.query(ShopifyOrderPayment)
        .filter(ShopifyOrderPayment.shop_domain == shop_domain, ShopifyOrderPayment.marked_paid_at.is_(None))
        .all()
    )
    for order_payment in unsynced_orders:
        link = db.query(Link).filter(Link.id == order_payment.link_id).first()
        reference = _resolve_xepay_reference_for_link(db, link) if link else None
        if not link or not reference:
            continue
        sync_order_paid_with_shopify(db, link, reference)
        db.refresh(order_payment)
        if order_payment.marked_paid_at:
            result["orders_synced"] += 1
        else:
            result["orders_still_failing"] += 1

    unsynced_draft_orders = (
        db.query(ShopifyDraftOrderPayment)
        .filter(ShopifyDraftOrderPayment.shop_domain == shop_domain, ShopifyDraftOrderPayment.completed_at.is_(None))
        .all()
    )
    for draft_order_payment in unsynced_draft_orders:
        link = db.query(Link).filter(Link.id == draft_order_payment.link_id).first()
        reference = _resolve_xepay_reference_for_link(db, link) if link else None
        if not link or not reference:
            continue
        sync_draft_order_paid_with_shopify(db, link, reference)
        db.refresh(draft_order_payment)
        if draft_order_payment.completed_at:
            result["draft_orders_synced"] += 1
        else:
            result["draft_orders_still_failing"] += 1

    return result


def _resolve_shopify_tracked_order(db: Session, shop_domain: str, order_id) -> ShopifyOrderPayment | ShopifyDraftOrderPayment | None:
    """Retrouve l'enregistrement Xepay (ShopifyOrderPayment ou
    ShopifyDraftOrderPayment) correspondant à order_id (numérique, forme
    REST du webhook REFUNDS_CREATE - voir sync_shopify_initiated_refund)
    - shopify_order_id (ShopifyOrderPayment) est déjà sous cette forme ;
    shopify_order_gid (ShopifyDraftOrderPayment, posé une fois le
    brouillon complété) est un gid, reconstruit ici via order_gid()
    pour comparer. None si cette commande n'a jamais été rattachée à un
    paiement Xepay (ex. payée via Shopify Payments) - jamais une
    erreur, juste rien à synchroniser."""
    order_payment = (
        db.query(ShopifyOrderPayment)
        .filter(ShopifyOrderPayment.shop_domain == shop_domain, ShopifyOrderPayment.shopify_order_id == str(order_id))
        .first()
    )
    if order_payment:
        return order_payment
    return (
        db.query(ShopifyDraftOrderPayment)
        .filter(ShopifyDraftOrderPayment.shop_domain == shop_domain, ShopifyDraftOrderPayment.shopify_order_gid == order_gid(order_id))
        .first()
    )


def _mark_payment_refunded(db: Session, payment, charge, refund_id: str | None) -> None:
    """Répercute un remboursement Stripe CONFIRMÉ (charge déjà relue)
    sur Payment/WalletTransaction/Wallet - factorisé le 2026-11-28
    après un bug réel observé en prod : le cas "déjà remboursé côté
    Stripe" dans sync_shopify_initiated_refund ne posait QUE
    record.refunded_at (onglet Commandes à jour), sans jamais appeler
    ce bloc - la sous-vue Paiements restait bloquée sur "paid" malgré
    un vrai remboursement Stripe confirmé. N'appelle jamais db.commit()
    elle-même - à l'appelant, qui committe aussi refunded_at dans la
    même transaction."""
    payment.status = "refunded" if charge.refunded else "partially_refunded"
    tx = db.query(WalletTransaction).filter(WalletTransaction.reference == payment.stripe_payment_intent_id).first()
    if tx and tx.status != "refunded":
        tx.status = "refunded"
        if refund_id:
            tx.refund_id = refund_id
        wallet = db.query(Wallet).filter(Wallet.id == tx.wallet_id).first()
        if wallet:
            wallet.balance = Decimal(str(wallet.balance or 0)) - Decimal(str(tx.amount))


def sync_shopify_initiated_refund(db: Session, shop_domain: str, payload: dict) -> None:
    """Remboursement initié DIRECTEMENT dans l'admin Shopify (webhook
    REFUNDS_CREATE, voir le docstring en tête de fichier) - déclenche le
    VRAI remboursement Stripe, sans quoi le client ne serait jamais
    remboursé pour de vrai malgré ce que Shopify affiche. Ne lève
    JAMAIS - appelée depuis un webhook qui doit toujours répondre 200 à
    Shopify, un échec ici doit rester best-effort.

    Payload REST-style (format="JSON", même convention que orders-
    create) : order_id (numérique, PAS un gid), transactions[].amount
    (string décimale), transactions[].kind == "refund" (minuscule) -
    confirmé contre la doc officielle Shopify le 2026-11-28."""
    order_id = payload.get("order_id")
    if not order_id:
        return
    refund_amount = sum(
        float(t.get("amount") or 0)
        for t in (payload.get("transactions") or [])
        if str(t.get("kind", "")).lower() == "refund"
    )
    if refund_amount <= 0:
        return

    record = _resolve_shopify_tracked_order(db, shop_domain, order_id)
    if not record:
        # Commande jamais rattachée à un paiement Xepay (ex. payée via
        # Shopify Payments) - ce remboursement ne nous concerne jamais.
        return
    is_order_payment = isinstance(record, ShopifyOrderPayment)
    already_paid = record.marked_paid_at if is_order_payment else record.completed_at
    if not already_paid or record.refunded_at:
        # Pas encore payée via Xepay (ne devrait pas arriver ici), OU
        # déjà remboursée - couvre notamment le cas où CE webhook n'est
        # que l'ÉCHO du refundCreate que NOUS avons nous-mêmes déclenché
        # (sync_order_refund_with_shopify/sync_draft_order_refund_with_
        # shopify) : refunded_at est alors déjà posé, jamais de double
        # remboursement Stripe pour la même commande.
        return

    link = db.query(Link).filter(Link.id == record.link_id).first()
    payment = (
        db.query(Payment)
        .filter(Payment.link_id == link.id, Payment.status == "paid")
        .order_by(Payment.created_at.desc())
        .first()
    ) if link else None
    if not payment or not payment.stripe_payment_intent_id:
        logger.warning(
            "Remboursement Shopify (order_id=%s, %s) : aucun Payment Xepay payé associé, remboursement Stripe impossible",
            order_id, shop_domain,
        )
        return

    profile = db.query(Profile).filter(Profile.user_id == payment.user_id).first()
    if not profile or not profile.stripe_account_id:
        logger.warning(
            "Remboursement Shopify (order_id=%s, %s) : compte Stripe Connect introuvable pour payment_id=%s",
            order_id, shop_domain, payment.id,
        )
        return

    # Mêmes primitives Stripe que routes/payout.py::refund_payment
    # (direct vs destination charge, jamais refund_application_fee -
    # même politique du 2026-11-12, la commission Xepay n'est jamais
    # remboursée). idempotency_key STABLE (pas un uuid4 à chaque appel,
    # contrairement à la route authentifiée) : ce webhook peut être
    # redélivré par Shopify, la clé doit rester identique pour ne
    # jamais rembourser deux fois la même commande via Stripe.
    is_direct_charge = payment.charge_type == "direct"
    stripe_kwargs = {"stripe_account": profile.stripe_account_id} if is_direct_charge else {}
    try:
        intent = stripe.PaymentIntent.retrieve(payment.stripe_payment_intent_id, **stripe_kwargs)
        charge_id = intent.latest_charge
        if not charge_id:
            logger.warning("Remboursement Shopify (order_id=%s, %s) : Charge Stripe introuvable pour payment_id=%s", order_id, shop_domain, payment.id)
            return
        charge = stripe.Charge.retrieve(charge_id, **stripe_kwargs)
        if charge.refunded:
            # Déjà intégralement remboursé côté Stripe (ex. webhook
            # redélivré après coup) - aucun 2e appel Refund.create,
            # mais payment.status/wallet DOIVENT quand même être mis à
            # jour ici (bug réel corrigé le 2026-11-28 : cette branche
            # ne posait QUE refunded_at, laissant la sous-vue Paiements
            # bloquée sur "paid" malgré un vrai remboursement Stripe).
            _mark_payment_refunded(db, payment, charge, None)
            record.refunded_at = datetime.now(timezone.utc)
            db.commit()
            try:
                create_notification(
                    db, record.merchant_id, "shopify_initiated_refund_synced",
                    "Remboursement Shopify synchronisé avec Stripe",
                    f"La commande Shopify {order_id}, remboursée directement dans votre admin Shopify, a bien été remboursée via Stripe.",
                )
            except Exception:
                logger.exception("Échec notification de remboursement (order_id=%s, %s)", order_id, shop_domain)
            return

        refund_params = {
            "payment_intent": payment.stripe_payment_intent_id,
            "amount": round(refund_amount * 100),
            "reason": "requested_by_customer",
        }
        if not is_direct_charge:
            refund_params["reverse_transfer"] = True
        refund = stripe.Refund.create(
            **refund_params,
            idempotency_key=f"xepay-shopify-initiated-refund-{payment.id}",
            **stripe_kwargs,
        )
    except stripe.error.StripeError:
        logger.exception(
            "Échec du remboursement Stripe déclenché par Shopify (order_id=%s, %s, payment_id=%s)",
            order_id, shop_domain, payment.id,
        )
        _notify_shopify_initiated_refund_failure(db, record, order_id)
        return
    except Exception:
        logger.exception(
            "Erreur inattendue lors du remboursement Stripe déclenché par Shopify (order_id=%s, %s, payment_id=%s)",
            order_id, shop_domain, payment.id,
        )
        _notify_shopify_initiated_refund_failure(db, record, order_id)
        return

    if refund.status in ("failed", "canceled"):
        logger.warning(
            "Remboursement Stripe rejeté (status=%s) pour la commande Shopify (order_id=%s, %s, payment_id=%s)",
            refund.status, order_id, shop_domain, payment.id,
        )
        _notify_shopify_initiated_refund_failure(db, record, order_id)
        return

    charge = stripe.Charge.retrieve(charge_id, **stripe_kwargs)
    _mark_payment_refunded(db, payment, charge, refund.id)
    record.refunded_at = datetime.now(timezone.utc)
    db.commit()

    try:
        create_notification(
            db, record.merchant_id, "shopify_initiated_refund_synced",
            "Remboursement Shopify synchronisé avec Stripe",
            f"La commande Shopify {order_id}, remboursée directement dans votre admin Shopify, a bien été remboursée via Stripe.",
        )
    except Exception:
        logger.exception("Échec notification de remboursement (order_id=%s, %s)", order_id, shop_domain)


def _notify_shopify_initiated_refund_failure(db: Session, record, order_id) -> None:
    """Un remboursement fait dans l'admin Shopify mais dont le
    remboursement Stripe a ÉCHOUÉ est un cas particulièrement sensible
    (le marchand pourrait croire le client remboursé alors qu'il ne
    l'est pas réellement) - notifié explicitement plutôt que de
    dépendre uniquement des logs."""
    try:
        create_notification(
            db, record.merchant_id, "shopify_initiated_refund_failed",
            "Remboursement Shopify détecté, mais le remboursement Stripe a échoué",
            f"La commande Shopify {order_id} a été remboursée dans votre admin Shopify, mais Xepay n'a pas pu rembourser le client via Stripe - vérifiez manuellement.",
        )
    except Exception:
        logger.exception("Échec notification d'échec de remboursement Stripe (order_id=%s)", order_id)
