from fastapi import APIRouter, Request, Header, HTTPException, BackgroundTasks
import stripe
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from backend.database import SessionLocal
from backend.models import UserDB, Wallet
from backend.models import Payment, WalletTransaction, Link, Profile
from backend.models import Webhook, WebhookDeliveryLog
from backend.services.email_service import (
    send_merchant_notification,
    send_client_invoice_email,
    send_client_refund_email,
    send_payment_failed_email,
    send_payment_refunded_email,
    is_notification_enabled
)
from backend.services.webhook_service import send_webhook_event
from backend.services import commission_service
from backend.services.shopify_order_sync_service import (
    sync_draft_order_paid_with_shopify,
    sync_draft_order_refund_with_shopify,
    sync_order_paid_with_shopify,
    sync_order_refund_with_shopify,
)
import traceback
import hmac
import hashlib
import uuid
import json
import time
import requests
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_DOWN
import os

router = APIRouter()

WEBHOOK_SECRET_PAYMENT = os.getenv("WEBHOOK_SECRET_PAYMENT")

# Délai de propagation Stripe observé en prod (confirmé par mesure directe,
# IDs réels) : balance_transaction et application_fee ne sont pas garantis
# disponibles sur le Charge au moment où checkout.session.completed arrive
# — pas seulement sur Stripe Link (observé aussi sur carte classique), et
# pour application_fee spécifiquement sur Link, mesuré au-delà de 18s dans
# au moins un cas réel. Un instantané unique sans nouvelle tentative
# perd alors le paiement (ou ses montants de frais) de façon définitive (la
# route a déjà répondu "ok" à Stripe, qui ne retente jamais). SETTLEMENT_
# RETRY_DELAYS_SECONDS absorbe ce délai dans la tâche de fond elle-même
# (thread pool, ne bloque jamais l'event loop) avec un backoff croissant
# jusqu'à ~3 minutes de patience cumulée — pas de nouvelle table, pas de
# cron, pas de nouvelle architecture.
SETTLEMENT_RETRY_DELAYS_SECONDS = [2, 3, 5, 8, 10, 15, 20, 20, 20, 20, 20, 20, 20]
MAX_SETTLEMENT_ATTEMPTS = len(SETTLEMENT_RETRY_DELAYS_SECONDS) + 1


def _fetch_settled_charge_data(charge_id, stripe_account=None, reference_key=None, pi_id=None):
    """Relit le Charge et sa BalanceTransaction jusqu'à ce que les deux
    soient disponibles (balance_transaction est strictement requis, le
    calcul du montant/commission/frais Stripe en dépend tous les trois -
    voir process_checkout_session_payment).

    stripe_account : compte connecté sur lequel vit CE Charge pour un
    paiement par lien en direct charge (voir Payment.charge_type) - None
    pour un destination charge, où Charge/BalanceTransaction vivent côté
    plateforme, exactement comme avant ce champ.

    Ne bloque plus en plus sur application_fee une fois balance_tx trouvée
    (la commission Xepay venant de ApplicationFee.
    balance_transaction.amount - voir le bloc "if fee_id" dans
    process_checkout_session_payment). S'ils sont déjà là, tant mieux ;
    sinon le paiement est créé sans eux plutôt que d'attendre inutilement -
    les handlers charge.updated et application_fee.created (voir
    stripe_payment_webhook) corrigent de toute façon respectivement
    stripe_fee_amount/available_at et application_fee_requested dès que
    Stripe a fini de les régler, sans sondage, et recalculent
    balance_transaction_net dès que les deux valeurs sont connues.

    LIMITE CONNUE (architecturale, pas de correctif immédiat) : si
    balance_transaction n'est toujours pas disponible après
    MAX_SETTLEMENT_ATTEMPTS (~3 min cumulées de patience), cette fonction
    retourne balance_tx=None - l'appelant (process_checkout_session_payment)
    lève alors une exception, le paiement n'est jamais créé, et Stripe ne
    retentera jamais (la route a déjà répondu "ok" avant de lancer cette
    tâche de fond) : le paiement est définitivement perdu côté Xepay tant
    que personne ne le retrouve manuellement. reference_key/pi_id
    permettent seulement de retrouver ces cas en prod (log ci-dessous) -
    aucune reprise automatique n'existe à ce jour."""
    stripe_kwargs = {"stripe_account": stripe_account} if stripe_account else {}
    charge_dict = None
    balance_tx = None
    for attempt in range(MAX_SETTLEMENT_ATTEMPTS):
        charge = stripe.Charge.retrieve(charge_id, **stripe_kwargs)
        charge_dict = charge.to_dict()
        balance_txs = stripe.BalanceTransaction.list(source=charge_id, limit=1, **stripe_kwargs)
        if balance_txs.data:
            balance_tx = balance_txs.data[0]
            break
        if attempt < len(SETTLEMENT_RETRY_DELAYS_SECONDS):
            time.sleep(SETTLEMENT_RETRY_DELAYS_SECONDS[attempt])
    if balance_tx is None:
        import logging
        logging.getLogger(__name__).error(
            "balance_transaction indisponible après %s tentatives (~3 min) - "
            "paiement perdu côté Xepay (Stripe ne retentera pas) : "
            "charge_id=%s reference_key=%s pi_id=%s stripe_account=%s",
            MAX_SETTLEMENT_ATTEMPTS, charge_id, reference_key, pi_id, stripe_account,
        )
    return charge_dict, balance_tx


def _estimate_stripe_fee_amount(amount_usd, card_country):
    """Estimation du frais Stripe (USD), d'après les taux publiés
    stripe.com/pricing : 2,9% + 0,30 $ pour une carte domestique (US, le
    pays de nos comptes connectés), +1,5% pour une carte internationale.
    N'inclut PAS le +1% de conversion de devise publié par Stripe (pas
    déterminable de façon fiable ici - Payment.currency est toujours USD,
    voir models.py).

    Formule domestique (2,9% + 0,30 $, sans surcharge) vérifiée exacte au
    centime sur 3 paiements carte réels (Visa, Mastercard) confirmés par
    Stripe sous l'ancien modèle destination charge, où balance_tx.fee
    portait encore le vrai montant - voir conversation du 2026-11-18.
    N'est PAS le montant exact que Stripe facture réellement en direct
    charge (voir stripe_fee_is_estimated, models.py)."""
    if amount_usd is None:
        return None
    rate = 0.029
    if card_country and card_country.upper() != "US":
        rate += 0.015
    return round(amount_usd * rate + 0.30, 2)


def _resolve_stripe_fee_amount(connected_account_id, destination_balance_tx, amount_usd, card_country):
    """Frais Stripe de CETTE charge, en USD, et si c'est une estimation.
    Retourne (montant, est_une_estimation).

    Destination charge (connected_account_id=None, paiement par lien à
    l'ancien modèle) : balance_tx.fee de la charge EST le frais Stripe réel
    - inchangé, comportement historique de ce webhook.

    Direct charge (connected_account_id posé) : CORRIGÉ le 2026-11-18 -
    l'ancienne version cherchait une BalanceTransaction séparée de type
    "stripe_fee" (enum balance_transaction.type) sur le solde de la
    PLATEFORME. Erreur de compréhension de l'API Stripe, confirmée avec le
    support Stripe et par de vrais paiements test : ce type ne représente
    PAS les frais de traitement carte (réservé aux produits Stripe -
    Radar/Connect/Billing/Identity), et aucune transaction de ce type
    n'existe jamais pour un paiement carte - stripe_fee_amount était donc
    systématiquement None. Pire : passer en fees_collector="stripe" pour
    obtenir le vrai montant par transaction a été testé et rejeté par
    Stripe ("This account configuration is not supported") tant que
    dashboard="express" (voir routes/users.py) - changer ça impliquerait de
    passer en dashboard="full"/"none", un chantier à part. Faute de source
    fiable par transaction dans ce modèle (seul le Platform Earnings
    Report, mensuel et live uniquement, donne le chiffre exact), on
    affiche une ESTIMATION plutôt qu'un tiret muet - voir
    _estimate_stripe_fee_amount."""
    if not connected_account_id:
        if not destination_balance_tx:
            return None, False
        return destination_balance_tx.fee / 100, False
    return _estimate_stripe_fee_amount(amount_usd, card_country), True


def _download_pdf_link(url):
    """url : lien public pré-signé par Stripe (invoice_pdf, credit note pdf)
    - jamais un fichier files.stripe.com, qui lui exige une authentification
    Basic (voir routes/reports.py) - aucune authentification nécessaire
    ici."""
    if not url:
        return None
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.content


def fetch_stripe_invoice_pdf(invoice_id, stripe_account_id):
    """Relit l'Invoice Stripe générée par invoice_creation sur la Checkout
    Session (voir create_checkout_session, stripe_service.py) et télécharge
    son invoice_pdf - brandé au nom du compte connecté (ou du branding par
    défaut Xepay, voir stripe_branding_service.apply_default_branding),
    envoyé ensuite au marchand (send_merchant_notification) à la place de
    l'ancien PDF maison (pdf_service.py, supprimé). None si invoice_id est
    vide (paiement sans invoice associée) ou si l'Invoice/le PDF n'est pas
    encore disponible."""
    if not invoice_id:
        return None
    stripe_kwargs = {"stripe_account": stripe_account_id} if stripe_account_id else {}
    invoice = stripe.Invoice.retrieve(invoice_id, **stripe_kwargs)
    return _download_pdf_link(invoice.invoice_pdf)


def create_refund_credit_note_pdf(invoice_id, refund_id, refund_amount, stripe_account_id):
    """Émet une Credit Note Stripe pour CE remboursement (voir
    charge.refunded ci-dessous) et télécharge son PDF - une Credit Note est
    toujours rattachée à une Invoice (jamais directement à un
    Charge/PaymentIntent), d'où Payment.stripe_invoice_id. `amount` posé au
    montant du remboursement (le seul champ réellement requis par l'API
    avec `invoice`, voir docs Stripe) - amount_refunded de `refunds[0]` est
    laissé par défaut (= tout le refund), les deux coïncident ici
    puisqu'une seule Credit Note est émise par remboursement. None si
    invoice_id/refund_id est vide (paiement sans Invoice associée - créé
    avant ce champ - ou remboursement sans refund identifiable)."""
    if not invoice_id or not refund_id:
        return None
    stripe_kwargs = {"stripe_account": stripe_account_id} if stripe_account_id else {}
    credit_note = stripe.CreditNote.create(
        invoice=invoice_id,
        amount=refund_amount,
        refunds=[{"refund": refund_id}],
        **stripe_kwargs,
    )
    return _download_pdf_link(credit_note.pdf)


def _compute_partial_refund_update(tx_amount, tx_refund_id, latest_refund, charge_fully_refunded, rate_used):
    """Calcule la mise à jour à appliquer à un WalletTransaction pour CE
    remboursement précis (latest_refund) - fonction pure (aucun accès DB/
    Stripe), testable isolément.

    BUG CRITIQUE corrigé ici (voir conversation du 2026-11-29) : le code
    précédent débitait tx.amount EN ENTIER à chaque remboursement (même
    partiel) et passait tx.status à "refunded" dès le premier, ce qui
    bloquait tout remboursement partiel suivant (la garde étant
    `tx.status != "refunded"`). L'idempotence se fait maintenant sur
    refund.id (tx_refund_id), pas sur tx.status : un 2e remboursement
    partiel, avec un refund.id différent du précédent, est donc toujours
    traité, même si le 1er a déjà fait passer le statut à
    "partially_refunded".

    rate_used : MÊME taux de change que celui appliqué au crédit initial
    (Payment.rate_used) - jamais recalculé à l'instant T (le taux a pu
    bouger entre-temps, même principe que commission_rate_applied dans
    process_checkout_session_payment). La commission Xepay n'étant jamais
    remboursée (voir le commentaire de politique dans le handler
    charge.refunded), le montant à débiter est la conversion directe du
    remboursement Stripe, sans recalcul de commission.

    Retourne None si ce refund a déjà été appliqué (tx_refund_id ==
    latest_refund.id) ou s'il n'y a aucun refund exploitable - le handler
    ne doit alors rien modifier (aucun nouveau crédit/débit)."""
    if latest_refund is None:
        return None
    if tx_refund_id == latest_refund.id:
        return None
    refund_amount_local = int((latest_refund.amount / 100) * float(rate_used))
    new_tx_amount = round(tx_amount - refund_amount_local, 2)
    # "refunded" seulement si Stripe confirme le remboursement complet de la
    # charge (charge_fully_refunded) OU si le solde restant dû au marchand
    # est tombé à 0/en dessous - jamais sur la simple existence d'UN refund,
    # qui peut n'être que partiel.
    new_status = "refunded" if (charge_fully_refunded or new_tx_amount <= 0) else "partially_refunded"
    return {
        "refund_amount_local": refund_amount_local,
        "new_tx_amount": new_tx_amount,
        "new_status": new_status,
        "refund_id": latest_refund.id,
    }


def process_checkout_session_payment(session_dict, user_id, link_id, reference_key, pi_id, event_type, connected_account_id=None):
    """Traite, après que la réponse HTTP ait déjà été renvoyée à Stripe, la
    part de checkout.session.completed qui dépend du règlement Stripe.
    Exécutée comme tâche de fond (thread pool, pas l'event loop).

    connected_account_id : event.account du webhook Stripe - posé quand ce
    paiement par lien est un direct charge (voir stripe_service.py,
    create_checkout_session), None pour un destination charge (ancien
    modèle, PaymentIntent/Charge côté plateforme). Détermine Payment.
    charge_type et si les relectures Stripe ci-dessous ont besoin de
    stripe_account=.

    La BalanceTransaction du Charge est retrouvée via
    stripe.BalanceTransaction.list(source=charge.id) plutôt que via le champ
    charge.balance_transaction : ce champ a un délai de propagation non
    borné (observé en prod sur Stripe Link, >30s), alors que la
    BalanceTransaction elle-même existe dès la création du Charge — source=
    la retrouve indépendamment de ce champ. Voir _fetch_settled_charge_data
    pour la tentative bornée qui absorbe ce même type de délai sur
    application_fee, et sur balance_transaction lui-même si jamais observé
    (constat confirmé aussi sur carte classique)."""
    db = SessionLocal()
    try:
        existing_tx = db.query(WalletTransaction).filter(
            WalletTransaction.reference == reference_key
        ).first()
        if existing_tx:
            return

        stripe_kwargs = {"stripe_account": connected_account_id} if connected_account_id else {}
        intent = stripe.PaymentIntent.retrieve(pi_id, **stripe_kwargs) if pi_id else None
        if intent and not intent.latest_charge:
            raise Exception("payment_intent_without_charge_yet")

        balance_tx = None
        available_at = None
        card_brand = card_last4 = card_exp_month = card_exp_year = card_country = None
        fee_id = payment_method_id = payment_method_type = None
        fee_amount = stripe_fee_amount = None
        stripe_fee_is_estimated = None
        application_fee_requested = None
        balance_transaction_net = None
        amount_usd = None
        charge_id = None

        if intent and intent.latest_charge:
            charge_id = intent.latest_charge
            charge_dict, balance_tx = _fetch_settled_charge_data(
                intent.latest_charge, stripe_account=connected_account_id,
                reference_key=reference_key, pi_id=pi_id,
            )
            payment_method_details = charge_dict.get("payment_method_details", {})
            card_info = payment_method_details.get("card", {})
            card_brand = card_info.get("brand")
            card_last4 = card_info.get("last4")
            card_exp_month = card_info.get("exp_month")
            card_exp_year = card_info.get("exp_year")
            # Pays d'émission de la carte - uniquement pour
            # _estimate_stripe_fee_amount (surcharge carte internationale),
            # jamais affiché tel quel.
            card_country = card_info.get("country")
            # Apple Pay/Google Pay/Link payés par carte arrivent avec
            # payment_method_details.type == "card" (le wallet est un
            # sous-champ, card.wallet.type) — sans ça, payment_method_type
            # vaut toujours "card" et l'UI affiche le logo Visa/Mastercard
            # au lieu du logo du wallet.
            wallet_type = (card_info.get("wallet") or {}).get("type")
            payment_method_type = wallet_type or payment_method_details.get("type")
            fee_id = charge_dict.get("application_fee")
            payment_method_id = charge_dict.get("payment_method")
            if fee_id:
                fee_obj = stripe.ApplicationFee.retrieve(fee_id)
                fee_amount = fee_obj.amount / 100
                # La commission Xepay réelle = balance_transaction.amount de
                # l'ApplicationFee elle-même (montant effectivement réglé sur
                # le solde de la plateforme, peut différer de charge.
                # application_fee_amount en cas de conversion de devise) -
                # remplace charge.application_fee_amount comme source de
                # application_fee_requested. Peut ne pas encore être
                # disponible ici (même délai de propagation asynchrone que
                # balance_transaction côté Charge) : l'event dédié
                # application_fee.created (voir stripe_payment_webhook)
                # corrige alors application_fee_requested sans sondage dès
                # qu'elle devient disponible.
                if fee_obj.balance_transaction:
                    fee_balance_tx = stripe.BalanceTransaction.retrieve(fee_obj.balance_transaction)
                    application_fee_requested = fee_balance_tx.amount / 100
            if balance_tx:
                amount_usd = balance_tx.amount / 100
                # Champs Stripe confirmés sur de vrais paiements (EUR et
                # USD) - plus aucune dérivation/hypothèse de taux fixe :
                # - application_fee_requested = ApplicationFee.
                #   balance_transaction.amount (voir le bloc "if fee_id"
                #   ci-dessus) est la commission GLOBALE (6%), pas la part
                #   Xepay seule : elle contient déjà le frais Stripe dedans
                #   (confirmé par Stripe : "The application fee amount minus
                #   the Stripe fees remains in your platform account's
                #   balance" - la part Xepay réelle = application_fee_
                #   requested - stripe_fee_amount). Peut encore être None
                #   ici si pas disponible à temps, application_fee.created
                #   la corrigera alors.
                # - frais Stripe : balance_tx.fee de la charge pour un
                #   destination charge (comportement historique) ; pour un
                #   direct charge, voir _resolve_stripe_fee_amount - lu sur
                #   balance_tx.fee (destination charge, réel) ou estimé
                #   (direct charge, voir stripe_fee_is_estimated).
                # - net marchand = brut - commission globale (déjà réglé
                #   par Stripe au Connect : amount - application_fee_amount)
                #   - PAS brut - commission globale - frais Stripe, qui
                #   soustrairait le frais Stripe deux fois puisqu'il est
                #   déjà inclus dans la commission globale.
                stripe_fee_amount, stripe_fee_is_estimated = _resolve_stripe_fee_amount(
                    connected_account_id, balance_tx, amount_usd, card_country
                )
                if application_fee_requested is not None:
                    balance_transaction_net = round(amount_usd - application_fee_requested, 2)
                available_on = balance_tx.available_on
                available_at = datetime.fromtimestamp(available_on, tz=timezone.utc)

        if not balance_tx:
            raise Exception("balance_transaction_not_available_yet")

        # Taux de commission réellement appliqué à CETTE transaction - lu
        # depuis la metadata posée à la création du PaymentIntent
        # (commission_rate_applied, voir create_checkout_session dans
        # stripe_service.py), jamais recalculé ici : le volume mensuel du
        # marchand a pu bouger entre temps (autres paiements en cours de
        # règlement), ce qui donnerait un taux différent de celui
        # réellement facturé par Stripe sur CE PaymentIntent. Repli sur
        # resolve_commission_rate uniquement pour les intents créés avant
        # le déploiement de ce champ (metadata absente).
        commission_rate = None
        # intent.metadata est un StripeObject, pas un dict : .get() lève
        # AttributeError dessus ("'get' is a dict method, but a
        # StripeObject is not a dict", vérifié sur stripe-python 15.6.1) et
        # un accès attribut direct (.commission_rate_applied) lève
        # AttributeError si la clé est absente (intent créé avant ce champ,
        # ou nouvelle version de l'API Stripe) - jamais None silencieusement
        # comme un vrai dict.get(). .to_dict() convertit d'abord en dict réel,
        # sur lequel .get() est alors sûr.
        intent_metadata = intent.metadata.to_dict() if intent and intent.metadata else {}
        raw_commission_rate = intent_metadata.get("commission_rate_applied")
        if raw_commission_rate:
            try:
                commission_rate = Decimal(raw_commission_rate)
            except Exception:
                commission_rate = None
        if commission_rate is None:
            commission_rate = commission_service.resolve_commission_rate(db, user_id)

        # application_fee_amount est déterministe (fixé par Xepay à la
        # création du PaymentIntent, pas une estimation) - inutile d'
        # attendre la confirmation asynchrone de Stripe (ApplicationFee/
        # BalanceTransaction, voir _fetch_settled_charge_data) pour calculer
        # le net marchand : si elle n'est pas encore disponible ici, on la
        # déduit directement du taux ci-dessus, en USD comme amount_usd.
        # application_fee.created corrigera ces deux champs avec la valeur
        # Stripe confirmée dès qu'elle arrive (voir stripe_payment_webhook),
        # sans jamais recréditer/débiter le wallet - déjà crédité ci-dessous
        # sur la base de ce même calcul déterministe.
        if application_fee_requested is None:
            application_fee_requested = round(amount_usd * float(commission_rate), 2)
        if balance_transaction_net is None:
            balance_transaction_net = round(amount_usd - application_fee_requested, 2)

        # merchant_amount = net de commission, dans la MÊME devise que
        # amount_usd (USD) - calculé une seule fois, puis converti en XOF
        # selon la branche. Les deux branches doivent soustraire la même
        # commission : un lien directement libellé en XOF n'est pas un
        # cas "sans commission", juste un cas "sans taux de change à
        # appliquer" (voir _convert_merchant_amount_to_xof dans
        # webhook/stripe.py pour le même principe sur les factures/
        # abonnements) - avant ce correctif, cette branche créditait le
        # montant BRUT, faisant disparaître la commission du wallet
        # marchand sur ce cas (en pratique inatteignable aujourd'hui :
        # create_checkout_session n'accepte que usd/eur - gardé correct
        # par cohérence si une devise XOF directe est réintroduite).
        total_fee = amount_usd * float(commission_rate)
        merchant_amount = amount_usd - total_fee

        currency = session_dict.get("currency", "USD").upper()
        if currency == "XOF":
            amount_local = int(merchant_amount)
            rate_used = 1
            payment_currency = "XOF"
        else:
            row = db.execute(text("""
                SELECT rate FROM exchange_rates
                WHERE from_currency = 'USD' AND to_currency = 'XOF'
            """)).fetchone()
            rate_used = row.rate if row else 600
            amount_local = int(float(merchant_amount) * float(rate_used))
            # Un lien en EUR (ou toute devise non-XOF) est converti par
            # Stripe en USD au règlement : amount_usd est donc déjà en USD,
            # jamais dans la devise d'origine du lien (currency ci-dessus).
            # L'étiquetait avec "currency" (EUR par ex.) faisait mentir
            # Payment.currency sur ce que Payment.amount représente
            # vraiment.
            payment_currency = "USD"
        customer_details = session_dict.get("customer_details")
        email_client = customer_details.get("email") if customer_details else None
        user = db.query(UserDB).filter(UserDB.id == user_id).first()
        if not user or not user.wallet:
            raise Exception("user_or_wallet_not_found")
        wallet = user.wallet
        profile = db.query(Profile).filter(Profile.user_id == user.id).first()
        if not profile or not profile.stripe_account_id:
            raise Exception("Stripe account not found")
        payment = Payment(
            user_id=user_id,
            client_email=email_client,
            amount=amount_usd,
            currency=payment_currency,
            amount_local=amount_local,
            currency_local="XOF",
            rate_used=rate_used,
            status="paid",
            link_id=link_id,
            source="link",
            charge_type="direct" if connected_account_id else "destination",
            stripe_metadata=intent.metadata.to_dict() if intent and intent.metadata else None,
            stripe_session_id=session_dict.get("id"),
            stripe_invoice_id=session_dict.get("invoice"),
            stripe_account_id=profile.stripe_account_id,
            stripe_payment_intent_id=pi_id,
            charge_id=charge_id,
            payment_method_id=payment_method_id,
            payment_method_type=payment_method_type,
            fee_id=fee_id,
            fee_amount=fee_amount,
            application_fee_requested=application_fee_requested,
            stripe_fee_amount=stripe_fee_amount,
            stripe_fee_is_estimated=stripe_fee_is_estimated,
            balance_transaction_net=balance_transaction_net,
            available_at=available_at,
            card_brand=card_brand,
            card_last4=card_last4,
            card_exp_month=card_exp_month,
            card_exp_year=card_exp_year
        )
        db.add(payment)
        db.flush()
        print("💰 AVANT CREDIT WALLET")
        print("user_id:", user_id)
        print("wallet_id:", wallet.id)
        print("ancien balance:", wallet.balance)
        print("montant à créditer:", amount_local)
        wallet.balance += amount_local
        print("💰 APRÈS CREDIT WALLET")
        print("nouveau balance:", wallet.balance)
        stripe_event_id = session_dict.get("id")
        stripe_status = session_dict.get("payment_status") or session_dict.get("status")
        if event_type == "checkout.session.completed":
            tx_status = "success"
            tx_type = "deposit"
            tx_direction = "in"
            tx_description = f"Paiement Stripe réussi (Session: {stripe_event_id})"
        elif event_type in ["payment_intent.payment_failed", "payment_intent.canceled"]:
            tx_status = "failed"
            tx_type = "deposit"
            tx_direction = "in"
            tx_description = f"Échec du paiement Stripe (Statut: {stripe_status})"
        elif event_type == "charge.refunded":
            tx_status = "refunded"
            tx_type = "refund"
            tx_direction = "out"
            tx_description = f"Remboursement de la charge Stripe {stripe_event_id}"
        else:
            tx_status = "pending"
            tx_type = "deposit"
            tx_direction = "in"
            tx_description = f"Événement Stripe brut: {event_type} - Statut: {stripe_status}"
        tx = WalletTransaction(
            user_id=user_id,
            wallet_id=wallet.id,
            type=tx_type,
            direction=tx_direction,
            source="payment_link",
            amount=amount_local,
            status=tx_status,
            available_at=available_at,
            reference=reference_key,
            description=tx_description,
            fee_id=fee_id,
            fee_amount=fee_amount,
            payment_method_id=payment_method_id,
            card_brand=card_brand,
            card_last4=card_last4,
            card_exp_month=card_exp_month,
            card_exp_year=card_exp_year
        )
        db.add(tx)
        # Filet de sécurité anti-double-crédit (voir incident 2026-11-29) :
        # existing_tx (tout en haut de cette fonction, et dans la route
        # avant même de lancer cette tâche de fond) n'est qu'une
        # optimisation de chemin rapide, jamais une garantie - deux tâches
        # de fond peuvent toutes les deux le passer avant que l'une d'elles
        # n'ait committé (la fenêtre entre les deux est large : plusieurs
        # relectures Stripe, dont _fetch_settled_charge_data qui peut
        # patienter jusqu'à ~3 min). La vraie garantie est la contrainte
        # UNIQUE sur WalletTransaction.reference (voir migration dédiée) :
        # si une autre tâche a gagné la course, ce commit lève IntegrityError
        # - on rollback et on s'arrête SANS re-créditer wallet.balance (déjà
        # modifié en mémoire ci-dessus, jamais persisté).
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            print(f"⚠️ Doublon détecté sur reference={reference_key} (contrainte UNIQUE) - traitement déjà effectué par une autre tâche, abandon sans recréditer")
            return

        # Facture Stripe (Invoice PDF) + emails client/marchand - best-effort,
        # DOIT rester après le commit ci-dessus (même principe que la
        # synchro Shopify juste en dessous) : le paiement Xepay est déjà
        # acquis (wallet crédité) avant même de tenter ce bloc. Avant ce
        # correctif, ces appels réseau (Stripe + Resend, potentiellement
        # plusieurs secondes) vivaient AVANT le crédit du wallet et son
        # commit - élargissant la fenêtre entre la vérification anti-doublon
        # (existing_tx, tout en haut de cette fonction) et son verrou réel
        # (ce commit), au point de laisser passer un double crédit sur un
        # même événement (reference_key) en prod lors d'un envoi dupliqué du
        # webhook par Stripe.
        try:
            invoice_pdf_bytes = fetch_stripe_invoice_pdf(session_dict.get("invoice"), connected_account_id)
        except Exception as e:
            invoice_pdf_bytes = None
            print(f"⚠️ Erreur récupération facture Stripe: {e}")
        if email_client:
            try:
                send_client_invoice_email(email_client, pdf_bytes=invoice_pdf_bytes)
            except Exception as e:
                print(f"⚠️ Erreur email facture client: {e}")
        if is_notification_enabled(user, "paiements.payment_received"):
            try:
                send_merchant_notification(user.email, payment, pdf_bytes=invoice_pdf_bytes)
            except Exception as e:
                print(f"⚠️ Erreur email facture marchand: {e}")

        # Lien créé pour une commande Shopify (voir routes/webhook/
        # shopify.py, Link.link_metadata.xepay_type) : fait suivre le
        # statut payé vers Shopify (orderMarkAsPaid) - best-effort,
        # DOIT rester après le commit ci-dessus : le paiement Xepay est
        # déjà acquis (wallet crédité) avant même de tenter ce bloc,
        # jamais l'inverse (voir sync_order_paid_with_shopify, qui ne
        # lève jamais, mais un try/except ici aussi par défense en
        # profondeur plutôt que de lui faire confiance aveuglément).
        try:
            link = db.query(Link).filter(Link.id == link_id).first()
            xepay_type = (link.link_metadata or {}).get("xepay_type") if link else None
            if xepay_type == "shopify_order_payment":
                sync_order_paid_with_shopify(db, link, reference_key)
            # Commande créée DEPUIS le dashboard Xepay (POST /shopify/
            # draft-orders, routes/shopify.py) - voir
            # sync_draft_order_paid_with_shopify pour la notification
            # "payée via Xepay" qui accompagne ce marquage.
            elif xepay_type == "shopify_draft_order_payment":
                sync_draft_order_paid_with_shopify(db, link, reference_key)
        except Exception:
            traceback.print_exc()
            print(f"⚠️ Échec synchronisation Shopify (link_id={link_id}, reference={reference_key})")

        send_webhook_event(user_id, "payment.success", {
            "reference": reference_key,
            "amount": amount_local,
            "currency": "XOF",
            "status": "paid",
            "stripe_session_id": session_dict.get("id")
        })
    except Exception as e:
        db.rollback()
        traceback.print_exc()
        print(f"⚠️ Échec différé checkout.session.completed (reference={reference_key}): {e}")
    finally:
        db.close()

@router.post("/webhook/payment")
async def stripe_payment_webhook(request: Request, background_tasks: BackgroundTasks, stripe_signature: str = Header(None, alias="stripe-signature")):
    payload = await request.body()
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Missing Stripe signature")
    try:
        event = stripe.Webhook.construct_event(
            payload,
            stripe_signature,
            WEBHOOK_SECRET_PAYMENT  
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    event_type = event["type"]
    object_data = event["data"]["object"]
    db = SessionLocal()
    try:
        if event_type in ["payment_intent.payment_failed", "payment_intent.canceled"]:
            pi_id = object_data["id"]
            reference = f"pi_{pi_id}"
            tx = db.query(WalletTransaction).filter(WalletTransaction.reference == reference).first()
            if tx and tx.status != "failed":
                tx.status = "failed"
                db.commit()
                if tx:
                    user = db.query(UserDB).filter(UserDB.id == tx.user_id).first()
                    if user and user.email and is_notification_enabled(user, "paiements.payment_failed"):
                        send_payment_failed_email(user.email)
                    if user:
                        background_tasks.add_task(send_webhook_event, user.id, "payment.failed", {
                            "reference": reference,
                            "amount": tx.amount,
                            "status": "failed"
                        })
            return {"status": "ok"}
        elif event_type == "charge.refunded":
            pi_id = object_data.payment_intent
            connected_account_id = event.account

            # Politique (2026-11-12) : la commission Xepay (ApplicationFee)
            # n'est jamais remboursée, sur aucun flux (lien, facture,
            # abonnement) ni aucun type de charge (direct ou destination) -
            # alignée sur Stripe, qui ne rend jamais son propre stripe_fee
            # (confirmé : aucune transaction ne l'annule jamais). Ancien
            # comportement retiré : ce bloc rattrapait un remboursement de
            # commission resté partiel (ou absent) après coup - devenu sans
            # objet puisqu'il ne doit justement plus jamais y en avoir. Voir
            # payout.py (POST /payments/{id}/refund, même politique) et la
            # section "Remboursements" des conditions d'utilisation.

            payment = (
                db.query(Payment)
                .filter(Payment.stripe_payment_intent_id == pi_id)
                .first()
            )
            if payment:
                payment.status = (
                    "refunded"
                    if object_data.refunded
                    else "partially_refunded"
                )

            reference = pi_id
            tx = db.query(WalletTransaction).filter(WalletTransaction.reference == reference).first()
            if not tx and connected_account_id:
                # Facture/abonnement (direct charge sur le compte connecté) :
                # WalletTransaction.reference vaut invoice_id, jamais
                # payment_intent_id (voir process_invoice_paid_event dans
                # stripe.py). charge.invoice n'existe plus depuis l'API
                # basil, donc on retrouve la facture via InvoicePayment.list.
                try:
                    invoice_payments = stripe.InvoicePayment.list(
                        payment={"type": "payment_intent", "payment_intent": pi_id},
                        stripe_account=connected_account_id,
                    )
                    if invoice_payments.data:
                        tx = db.query(WalletTransaction).filter(
                            WalletTransaction.reference == invoice_payments.data[0].invoice
                        ).first()
                except stripe.error.StripeError as e:
                    print(f"⚠️ InvoicePayment.list a échoué pour payment_intent={pi_id}: {e}")

            # object_data (le Charge) porte la liste des Refund qui lui sont
            # attachés ; on garde le plus récent (il peut y en avoir
            # plusieurs sur des remboursements partiels successifs) - extrait
            # AVANT de décider just_refunded, voir _compute_partial_refund_
            # update (idempotence par refund.id, pas par tx.status).
            refunds_list = getattr(object_data, "refunds", None)
            refunds_data = getattr(refunds_list, "data", None) or []
            latest_refund = max(refunds_data, key=lambda r: r.created) if refunds_data else None

            refund_update = None
            if tx:
                # Même taux que le crédit initial (Payment.rate_used) -
                # repli sur le taux de change courant uniquement pour un tx
                # sans Payment associé (facture/abonnement, voir ci-dessus),
                # même filet que dans process_checkout_session_payment.
                if payment and payment.rate_used:
                    rate_used = payment.rate_used
                else:
                    row = db.execute(text("""
                        SELECT rate FROM exchange_rates
                        WHERE from_currency = 'USD' AND to_currency = 'XOF'
                    """)).fetchone()
                    rate_used = row.rate if row else 600
                refund_update = _compute_partial_refund_update(
                    tx.amount, tx.refund_id, latest_refund, bool(object_data.refunded), rate_used
                )

            just_refunded = bool(refund_update)
            refund_amount_local = None
            if just_refunded:
                refund_amount_local = refund_update["refund_amount_local"]
                tx.amount = refund_update["new_tx_amount"]
                tx.status = refund_update["new_status"]
                tx.refund_id = refund_update["refund_id"]
                wallet = db.query(Wallet).filter(Wallet.id == tx.wallet_id).first()
                if wallet:
                    wallet.balance -= refund_amount_local

            # Commit inconditionnel : avant, imbriqué dans le bloc
            # just_refunded ci-dessus, payment.status se perdait
            # silencieusement dès que tx n'était pas trouvé — systématique
            # pour facture/abonnement, reference valant invoice_id et non
            # payment_intent_id. Stripe marquait le paiement remboursé,
            # notre base restait bloquée sur "paid".
            db.commit()

            if just_refunded:
                db.refresh(tx)
                user = db.query(UserDB).filter(UserDB.id == tx.user_id).first()
                credit_note_pdf_bytes = None
                if payment and latest_refund:
                    try:
                        credit_note_pdf_bytes = create_refund_credit_note_pdf(
                            payment.stripe_invoice_id,
                            latest_refund.id,
                            latest_refund.amount,
                            connected_account_id,
                        )
                    except Exception as e:
                        print(f"⚠️ Erreur création Credit Note Stripe: {e}")
                if payment and payment.client_email:
                    try:
                        send_client_refund_email(payment.client_email, refund_amount_local, pdf_bytes=credit_note_pdf_bytes)
                    except Exception as e:
                        print(f"⚠️ Erreur email remboursement client: {e}")
                if user and user.email and is_notification_enabled(user, "paiements.payment_refunded"):
                    try:
                        send_payment_refunded_email(user.email, refund_amount_local, pdf_bytes=credit_note_pdf_bytes)
                    except Exception as e:
                        print(f"⚠️ Erreur email remboursement marchand: {e}")
                if user:
                    background_tasks.add_task(send_webhook_event, user.id, "refund.issued", {
                        "reference": reference,
                        "amount": refund_amount_local,
                        "status": tx.status
                    })

                # Synchronisation Shopify (ajoutée le 2026-11-28, filet
                # de rattrapage pour un remboursement initié DIRECTEMENT
                # dans le dashboard Stripe, hors de POST /payments/{id}/
                # refund - payout.py, qui appelle déjà l'équivalent).
                # amount_refunded (Stripe, en cents) : cumulé sur la charge -
                # just_refunded peut désormais valoir True plusieurs fois
                # (une fois par remboursement partiel distinct, voir
                # _compute_partial_refund_update), mais sync_order_refund_
                # with_shopify / sync_draft_order_refund_with_shopify
                # restent par ailleurs déjà idempotentes de leur côté
                # (no-op si refunded_at déjà posé, voir shopify_order_sync_
                # service.py) - rien à changer ici.
                # Best-effort : un échec ici ne doit jamais faire
                # échouer ce webhook, déjà répondu 200 à Stripe de toute
                # façon.
                try:
                    refund_link = db.query(Link).filter(Link.id == payment.link_id).first() if payment and payment.link_id else None
                    refund_xepay_type = (refund_link.link_metadata or {}).get("xepay_type") if refund_link else None
                    refunded_amount = (getattr(object_data, "amount_refunded", 0) or 0) / 100
                    if refund_xepay_type == "shopify_order_payment":
                        sync_order_refund_with_shopify(db, refund_link, refunded_amount)
                    elif refund_xepay_type == "shopify_draft_order_payment":
                        sync_draft_order_refund_with_shopify(db, refund_link, refunded_amount)
                except Exception:
                    traceback.print_exc()
                    print(f"⚠️ Échec synchronisation Shopify (remboursement, reference={reference})")
            return {"status": "ok"}
        elif event_type == "charge.updated":
            # Stripe crée la balance_transaction de façon asynchrone après
            # le succès du paiement (automatic_async) : charge.updated est
            # l'événement dédié qui signale qu'elle est enfin prête - un
            # seul appel direct ici, jamais de sondage (contrairement à
            # _fetch_settled_charge_data, nécessaire uniquement à
            # checkout.session.completed, qui arrive souvent avant que la
            # balance_transaction existe). Corrige/complète un Payment déjà
            # créé plutôt que d'en créer un nouveau - traité en synchrone
            # (un seul appel Stripe rapide, pas besoin de tâche de fond).
            balance_transaction_id = object_data.balance_transaction
            if not balance_transaction_id:
                return {"status": "ignored"}
            pi_id = object_data.payment_intent
            connected_account_id = event.account
            payment = (
                db.query(Payment)
                .filter(Payment.stripe_payment_intent_id == pi_id)
                .first()
            )
            if not payment:
                return {"status": "ignored"}
            stripe_kwargs = {"stripe_account": connected_account_id} if connected_account_id else {}
            try:
                balance_tx = stripe.BalanceTransaction.retrieve(balance_transaction_id, **stripe_kwargs)
            except stripe.error.StripeError as e:
                print(f"⚠️ BalanceTransaction.retrieve a échoué pour {balance_transaction_id} (pi={pi_id}): {e}")
                return {"status": "ok"}
            amount_usd = balance_tx.amount / 100
            # Pays d'émission de la carte, pour _estimate_stripe_fee_amount
            # (même rôle que card_country dans process_checkout_session_
            # payment) - lu directement sur l'event, pas de nouvel appel.
            # object_data est le Charge StripeObject brut (pas .to_dict()),
            # même piège que Bug #3 (intent.metadata) : .get() dessus lève
            # AttributeError ("'get' is a dict method, but a Charge is not a
            # dict"), confirmé en prod (journalctl, 2026-11-29 02:13:25 -
            # 500 systématique sur ce handler, Stripe retentait charge.
            # updated en boucle). payment_method_details, une fois récupéré
            # via getattr, est lui-même un StripeObject imbriqué - même
            # conversion .to_dict() nécessaire avant d'y faire .get("card").
            payment_method_details_obj = getattr(object_data, "payment_method_details", None)
            payment_method_details = payment_method_details_obj.to_dict() if payment_method_details_obj else {}
            card_country = (payment_method_details.get("card") or {}).get("country")
            # Voir _resolve_stripe_fee_amount - réel (destination charge) ou
            # estimé (direct charge, voir stripe_fee_is_estimated).
            stripe_fee_amount, stripe_fee_is_estimated = _resolve_stripe_fee_amount(
                connected_account_id, balance_tx, amount_usd, card_country
            )
            payment.stripe_fee_amount = stripe_fee_amount
            payment.stripe_fee_is_estimated = stripe_fee_is_estimated
            # application_fee_requested vient désormais de l'event dédié
            # application_fee.created (ApplicationFee.balance_transaction.
            # amount, voir ci-dessous) - jamais de charge.
            # application_fee_amount ici. Ne recalcule le net que si cette
            # valeur est déjà connue (sinon application_fee.created le fera).
            # application_fee_requested est la commission GLOBALE (6%,
            # inclut déjà stripe_fee_amount dedans) - net marchand = brut
            # moins cette seule valeur, jamais moins stripe_fee_amount en
            # plus (sinon double déduction du même frais).
            if payment.application_fee_requested is not None:
                payment.balance_transaction_net = round(
                    amount_usd - payment.application_fee_requested, 2
                )
            payment.available_at = datetime.fromtimestamp(balance_tx.available_on, tz=timezone.utc)
            db.commit()
            return {"status": "ok"}
        elif event_type == "application_fee.created":
            fee_balance_transaction_id = getattr(object_data, "balance_transaction", None)
            if not fee_balance_transaction_id:
                return {"status": "ignored"}
            originating_transaction = getattr(object_data, "originating_transaction", None)
            if not originating_transaction:
                return {"status": "ignored"}
            payment = (db.query(Payment).filter(Payment.charge_id == originating_transaction).first())
            if not payment:
                return {"status": "ignored"}
            try:
                fee_balance_tx = stripe.BalanceTransaction.retrieve(fee_balance_transaction_id)
            except stripe.error.StripeError as e:
                print(f"⚠️ BalanceTransaction.retrieve (application_fee) a échoué pour {fee_balance_transaction_id} (charge={originating_transaction}): {e}")
                return {"status": "ok"}
            payment.fee_id = object_data.id
            # application_fee_requested = commission GLOBALE (6%, voir
            # process_checkout_session_payment) - net marchand = brut moins
            # cette seule valeur, jamais moins stripe_fee_amount en plus
            # (déjà inclus dedans).
            payment.application_fee_requested = fee_balance_tx.amount / 100
            payment.balance_transaction_net = round(
                payment.amount - payment.application_fee_requested, 2
            )
            db.commit()
            return {"status": "ok"}
        if event_type == "checkout.session.completed":
            print("STRIPE EVENT:", event_type)
            print("STRIPE EVENT ID:", event["id"])
            session = object_data
            if session.mode != "payment":
                return {"status": "ignored"}
            session_dict = session.to_dict() if hasattr(session, "to_dict") else dict(session)
            metadata = session_dict.get("metadata", {})
            user_id = metadata.get("user_id")
            link_id = metadata.get("link_id")
            if not user_id or not link_id:
                return {"status": "ignored"}
            pi_id = session_dict.get("payment_intent")
            reference_key = pi_id if pi_id else session_dict.get('id')
            existing_tx = db.query(WalletTransaction).filter(
                WalletTransaction.reference == reference_key
            ).first()
            if existing_tx:
                return {"status": "ignored"}
            # La disponibilité de charge.balance_transaction chez Stripe peut
            # arriver après cet événement (course observée en prod, ~2s) :
            # toute la suite dépendante en est différée en tâche de fond
            # (process_checkout_session_payment) pour ne plus bloquer l'event
            # loop pendant l'attente, et on répond déjà "ok" à Stripe.
            # event.account : posé quand cette session est un direct charge
            # (voir stripe_service.py) - None pour un destination charge
            # (ancien modèle). Déterminant pour Payment.charge_type et
            # toutes les relectures Stripe dans process_checkout_session_
            # payment (PaymentIntent/Charge/BalanceTransaction ont alors
            # besoin de stripe_account=).
            background_tasks.add_task(
                process_checkout_session_payment,
                session_dict, user_id, link_id, reference_key, pi_id, event_type, event.account
            )
            return {"status": "ok"}
    except Exception as e:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()
