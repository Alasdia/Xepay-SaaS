from fastapi import APIRouter, Request, Header, HTTPException, BackgroundTasks
import requests
import stripe
from sqlalchemy import text
from backend.database import SessionLocal
from backend.models import UserDB, Wallet
from backend.models import Payment, WalletTransaction, Link, Profile
from backend.models import Webhook, WebhookDeliveryLog
from backend.services.email_service import (
    send_merchant_notification,
    send_payment_failed_email,
    send_payment_refunded_email,
    send_payment_link_invoice_email,
    send_merchant_invoice_email,
    is_notification_enabled
)
from backend.external_call_pool import run_isolated
from backend.services.webhook_service import send_webhook_event, send_webhook_event_blocking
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


def _fetch_settled_charge_data(charge_id, stripe_account=None):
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
    balance_transaction_net dès que les deux valeurs sont connues."""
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
    return charge_dict, balance_tx


def _download_invoice_pdf(url):
    """Télécharge le PDF d'une Invoice Stripe pour le joindre aux emails.
    `invoice_pdf` est une URL pré-signée par Stripe : aucune clé API à
    passer ici, un GET simple suffit. Renvoie None (jamais d'exception)
    si le téléchargement échoue - c'est à l'appelant de décider quoi en
    faire."""
    if not url:
        return None
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        return response.content
    except requests.RequestException as e:
        print(f"⚠️ Téléchargement du PDF de facture impossible ({url}): {e}")
        return None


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


def _stripe_fee_from_balance_tx(balance_tx):
    """Frais de traitement Stripe RÉELLEMENT prélevés sur le compte qui
    porte cette BalanceTransaction, en USD, ou None s'il n'y en a pas.

    Depuis le passage des comptes connectés à fees_collector="stripe"
    (voir stripe_service.create_merchant_account), Stripe prélève ses
    frais directement sur le compte connecté : ils apparaissent dans
    balance_tx.fee_details avec type="stripe_fee", à côté de l'entrée
    "application_fee" qui est la commission Xepay. L'ABSENCE de cette
    entrée signifie donc que Stripe n'a rien prélevé sur ce compte (cas
    d'un compte resté en fees_collector="application", où la plateforme
    est facturée à la place) - information décisive pour le crédit du
    wallet, voir process_checkout_session_payment."""
    for detail in (getattr(balance_tx, "fee_details", None) or []):
        detail_type = detail.get("type") if isinstance(detail, dict) else getattr(detail, "type", None)
        if detail_type != "stripe_fee":
            continue
        amount = detail.get("amount") if isinstance(detail, dict) else getattr(detail, "amount", None)
        if amount is not None:
            return amount / 100
    return None


def _issue_credit_note_pdf(payment, tx, charge, connected_account_id):
    """Émet la NOTE DE CRÉDIT Stripe du remboursement qui vient d'avoir lieu
    et renvoie son PDF (bytes), ou None s'il n'y a rien à émettre.

    Une note de crédit est le document comptable officiel d'un
    remboursement de facture (numéro de séquence propre, non supprimable -
    seulement annulable) : on n'en émet donc JAMAIS deux pour le même
    remboursement. L'appelant garantit l'unicité en n'appelant cette
    fonction que dans la branche `just_refunded` du handler
    charge.refunded, franchie une seule fois par remboursement.

    `refunds=[...]` LIE le Refund déjà créé par POST /payments/{id}/refund
    (payout.py) - surtout pas `refund_amount`, qui créerait un SECOND
    remboursement réel en plus du premier.

    email_type="none" : Stripe enverrait sinon sa propre notification au
    client (comportement par défaut de l'API), ce qui changerait le
    parcours client sans que ce soit demandé - à basculer sur
    "credit_note" le jour où on veut prévenir le client."""
    # L'ID de facture vit à deux endroits selon le flux : Payment.
    # stripe_invoice_id pour un lien de paiement (Invoice auto-générée par
    # invoice_creation), WalletTransaction.reference pour une Facture
    # Connect ou un cycle d'abonnement (voir process_invoice_paid_event).
    invoice_id = getattr(payment, "stripe_invoice_id", None)
    if not invoice_id and tx is not None and tx.source in ("invoice", "subscription"):
        invoice_id = tx.reference
    if not invoice_id:
        # Paiement sans facture adossée : aucun document à créditer.
        return None

    refunds_data = getattr(getattr(charge, "refunds", None), "data", None) or []
    if not refunds_data:
        return None
    last_refund = max(refunds_data, key=lambda r: r.created)
    # Montant de CE remboursement, dans la devise de la charge et en plus
    # petite unité - jamais tx.amount, qui peut être converti en XOF.
    amount = getattr(last_refund, "amount", None)
    if not amount:
        return None

    stripe_kwargs = {"stripe_account": connected_account_id} if connected_account_id else {}
    credit_note = stripe.CreditNote.create(
        invoice=invoice_id,
        amount=amount,
        refunds=[{"refund": last_refund.id, "amount": amount}],
        email_type="none",
        **stripe_kwargs,
    )
    return _download_invoice_pdf(getattr(credit_note, "pdf", None))


def _compute_balance_transaction_net(gross_usd, application_fee_requested, stripe_fee_amount, stripe_fee_is_estimated):
    """Net réellement réglé au compte connecté, en USD.

    application_fee_requested (la "commission globale" affichée) n'inclut
    le frais Stripe QUE quand Stripe l'a prélevé SUR ELLE - le cas d'un
    compte resté en fees_collector="application", où aucune source fiable
    par transaction n'existe et stripe_fee_amount n'est alors qu'une
    ESTIMATION d'affichage (voir _resolve_stripe_fee_amount) : le frais
    ne doit pas être soustrait une seconde fois ici.

    Depuis fees_collector="stripe" (voir stripe_service.create_merchant_
    account), Stripe prélève son frais directement sur le compte
    connecté, EN PLUS de la commission - un frais RÉEL et non estimé
    (stripe_fee_is_estimated=False) signale justement ce cas, et doit
    être soustrait ici en plus de la commission, sous peine d'afficher un
    net supérieur à ce que Stripe règle réellement (voir merchant_amount
    dans process_checkout_session_payment, qui fait déjà cette même
    distinction pour le crédit du wallet)."""
    net = gross_usd - application_fee_requested
    if stripe_fee_amount is not None and stripe_fee_is_estimated is False:
        net -= stripe_fee_amount
    return round(net, 2)


def _resolve_stripe_fee_amount(connected_account_id, balance_tx, amount_usd, card_country):
    """Frais Stripe de CETTE charge, en USD, et si c'est une estimation.
    Retourne (montant, est_une_estimation).

    Source réelle, privilégiée dans tous les cas : l'entrée "stripe_fee"
    de balance_tx.fee_details (voir _stripe_fee_from_balance_tx). Elle
    existe dès lors que Stripe prélève ses frais sur le compte qui porte
    la charge - ce qui est désormais le cas des comptes connectés
    (fees_collector="stripe"), et l'a toujours été pour un destination
    charge côté plateforme.

    Repli sur une ESTIMATION (_estimate_stripe_fee_amount) uniquement
    pour un direct charge sans cette entrée : compte créé avant la
    bascule, resté en fees_collector="application", où Stripe facture la
    plateforme et où aucune source fiable par transaction n'existe (seul
    le Platform Earnings Report, mensuel, donne le chiffre exact). Cette
    estimation ne sert qu'à l'AFFICHAGE : elle n'entre jamais dans le
    calcul du montant crédité au wallet."""
    if not balance_tx:
        return None, False
    real_fee = _stripe_fee_from_balance_tx(balance_tx)
    if real_fee is not None:
        return real_fee, False
    if not connected_account_id:
        return balance_tx.fee / 100, False
    return _estimate_stripe_fee_amount(amount_usd, card_country), True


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
            charge_dict, balance_tx = _fetch_settled_charge_data(intent.latest_charge, stripe_account=connected_account_id)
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
                # - net marchand : voir _compute_balance_transaction_net -
                #   brut - commission globale, et EN PLUS - frais Stripe
                #   réel si Stripe l'a prélevé directement sur CE compte
                #   (fees_collector="stripe"), jamais sur une simple
                #   estimation (fees_collector="application", frais déjà
                #   inclus dans la commission globale dans ce cas).
                stripe_fee_amount, stripe_fee_is_estimated = _resolve_stripe_fee_amount(
                    connected_account_id, balance_tx, amount_usd, card_country
                )
                if application_fee_requested is not None:
                    balance_transaction_net = _compute_balance_transaction_net(
                        amount_usd, application_fee_requested, stripe_fee_amount, stripe_fee_is_estimated
                    )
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
        raw_commission_rate = intent.metadata.commission_rate_applied if intent and intent.metadata else None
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
            # Le montant exact pose a la creation du PaymentIntent, s'il y
            # est. Depuis le bareme PAR TRANCHES (commission_service,
            # 2026-12-24), "montant x taux" ne decrit plus un paiement a
            # cheval sur deux paliers : le recomposer surestimerait la
            # commission, donc sous-estimerait le net marchand affiche.
            # getattr et non un acces direct : les PaymentIntents crees avant
            # le 2026-12-24 n'ont pas cette cle, et metadata leve sur un
            # attribut absent.
            raw_fee_cents = (
                getattr(intent.metadata, "application_fee_cents_applied", None)
                if intent and intent.metadata
                else None
            )
            if isinstance(raw_fee_cents, str) and raw_fee_cents:
                try:
                    application_fee_requested = round(int(raw_fee_cents) / 100, 2)
                except (TypeError, ValueError):
                    application_fee_requested = None
            if application_fee_requested is None:
                # Repli pour les intents crees avant ce champ : on rejoue le
                # bareme par tranches depuis le volume du mois, plutot que
                # la vieille formule a taux unique.
                volume_before = commission_service.workspace_volume_this_month(db, user_id)
                application_fee_requested = round(
                    commission_service.commission_by_tranches_cents(
                        volume_before, int(round(amount_usd * 100))
                    )
                    / 100,
                    2,
                )
        if balance_transaction_net is None:
            balance_transaction_net = _compute_balance_transaction_net(
                amount_usd, application_fee_requested, stripe_fee_amount, stripe_fee_is_estimated
            )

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
        # Frais Stripe RÉELLEMENT retenus sur le compte connecté pour ce
        # paiement (None si Stripe ne les a pas prélevés là). Depuis
        # fees_collector="stripe" (voir stripe_service.create_merchant_
        # account), Stripe se sert directement sur le marchand : son solde
        # réel vaut montant - frais Stripe - commission, et créditer
        # seulement montant - commission le ferait retirer plus que ce
        # qu'il possède. On relit la valeur à la source plutôt que de
        # réutiliser stripe_fee_amount, qui peut être une ESTIMATION
        # d'affichage - jamais de l'argent crédité sur une estimation.
        stripe_fee_charged_to_merchant = _stripe_fee_from_balance_tx(balance_tx)
        if stripe_fee_charged_to_merchant:
            total_fee += stripe_fee_charged_to_merchant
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
            stripe_account_id=profile.stripe_account_id,
            stripe_payment_intent_id=pi_id,
            stripe_invoice_id=session_dict.get("invoice"),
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
        try:
            if is_notification_enabled(user, "paiements.payment_received"):
                send_merchant_notification(user.email, payment)
        except Exception as e:
            print(f"⚠️ Erreur notification marchand: {e}")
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
        db.commit()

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

        # ..._blocking : on tourne DÉJÀ dans le pool dédié aux appels
        # externes (cette fonction y est dispatchée par
        # stripe_payment_webhook) - la variante async redemanderait une
        # 2e place du même pool pour le même travail.
        send_webhook_event_blocking(user_id, "payment.success", {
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


def process_payment_link_invoice_paid(invoice_data: dict, db) -> dict:
    """L'Invoice auto-générée par invoice_creation (voir
    stripe_service.create_checkout_session) n'est qu'un document a
    posteriori d'un paiement déjà crédité via checkout.session.completed
    (process_checkout_session_payment ci-dessus, identifié par
    Payment.stripe_invoice_id) - NE JAMAIS créditer le wallet ici
    (incident du 2026-11-29 : double crédit par invoice.paid sur ce même
    type de facture, voir PR #196/#197, depuis reverté). Appelée par
    routes/webhook/stripe.py uniquement quand invoice.metadata.payment_type
    == "payment_link", jamais pour une vraie Facture Connect/abonnement
    (qui reste sur process_invoice_paid_event).

    Constaté en prod le 2026-11-30 : invoice.paid peut arriver AVANT que
    process_checkout_session_payment (tâche de fond avec sa propre boucle
    de retry d'attente de propagation Stripe, jusqu'à MAX_SETTLEMENT_ATTEMPTS)
    n'ait fini de créer le Payment - jusqu'à ~49s d'écart observés. Lever
    plutôt que renvoyer un no-op silencieux (même principe que
    process_invoice_paid_event) : l'exception remonte au handler webhook,
    qui répond 500 à Stripe, qui retentera la livraison - le Payment
    existera alors forcément."""
    invoice_id = invoice_data["id"]
    payment = db.query(Payment).filter(
        Payment.stripe_invoice_id == invoice_id
    ).first()
    if not payment:
        raise ValueError(f"Payment introuvable pour l'Invoice {invoice_id} (payment_link)")

    invoice_pdf = invoice_data.get("invoice_pdf")
    # Le PDF est joint aux emails, pas envoyé sous forme de lien : il est
    # donc téléchargé ici UNE fois (le même fichier part au client et au
    # marchand). Si ce téléchargement échoue, on lève plutôt que d'envoyer
    # un email sans sa pièce jointe - Stripe retentera la livraison du
    # webhook, comme pour le Payment introuvable ci-dessus.
    pdf_bytes = _download_invoice_pdf(invoice_pdf)
    if not pdf_bytes:
        raise ValueError(f"PDF de l'Invoice {invoice_id} non téléchargeable")

    if payment.client_email:
        try:
            send_payment_link_invoice_email(
                payment.client_email, payment.amount, payment.currency,
                pdf_bytes,
            )
        except Exception as e:
            print(f"⚠️ Erreur email facture client: {e}")

    user = db.query(UserDB).filter(UserDB.id == payment.user_id).first()
    if user and is_notification_enabled(user, "paiements.payment_received"):
        try:
            send_merchant_invoice_email(
                user.email, payment, pdf_bytes,
            )
        except Exception as e:
            print(f"⚠️ Erreur email facture marchand: {e}")

    return {"status": "sent", "invoice_id": invoice_id, "payment_id": payment.id}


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

            just_refunded = bool(tx and tx.status != "refunded")
            if just_refunded:
                tx.status = "refunded"
                # object_data (le Charge) porte la liste des Refund qui lui
                # sont attachés ; on garde le plus récent (il peut y en
                # avoir plusieurs sur des remboursements partiels successifs).
                refunds_list = getattr(object_data, "refunds", None)
                refunds_data = getattr(refunds_list, "data", None) or []
                if refunds_data:
                    tx.refund_id = max(refunds_data, key=lambda r: r.created).id
                wallet = db.query(Wallet).filter(Wallet.id == tx.wallet_id).first()
                if wallet:
                    wallet.balance -= tx.amount

            # Commit inconditionnel : avant, imbriqué dans le bloc
            # just_refunded ci-dessus, payment.status se perdait
            # silencieusement dès que tx n'était pas trouvé — systématique
            # pour facture/abonnement, reference valant invoice_id et non
            # payment_intent_id. Stripe marquait le paiement remboursé,
            # notre base restait bloquée sur "paid".
            db.commit()

            if just_refunded:
                db.refresh(tx)
                # Note de crédit : best-effort, et surtout JAMAIS bloquant -
                # le wallet est déjà débité et commité, donc lever ici ferait
                # retenter tout l'événement, que `just_refunded` (déjà faux)
                # court-circuiterait aussitôt. Une note de crédit étant un
                # document comptable non supprimable, mieux vaut en manquer
                # une que risquer d'en émettre deux.
                credit_note_pdf = None
                try:
                    credit_note_pdf = _issue_credit_note_pdf(
                        payment, tx, object_data, connected_account_id
                    )
                except Exception as e:
                    print(f"⚠️ Note de crédit non émise (reference={reference}): {e}")
                user = db.query(UserDB).filter(UserDB.id == tx.user_id).first()
                if user and user.email and is_notification_enabled(user, "paiements.payment_refunded"):
                    send_payment_refunded_email(user.email, tx.amount, credit_note_pdf)
                if user:
                    background_tasks.add_task(send_webhook_event, user.id, "refund.issued", {
                        "reference": reference,
                        "amount": tx.amount,
                        "status": "refunded"
                    })

                # Synchronisation Shopify (ajoutée le 2026-11-28, filet
                # de rattrapage pour un remboursement initié DIRECTEMENT
                # dans le dashboard Stripe, hors de POST /payments/{id}/
                # refund - payout.py, qui appelle déjà l'équivalent).
                # amount_refunded (Stripe, en cents) : cumulé sur la
                # charge, correct ici puisque just_refunded ne vaut True
                # qu'UNE fois (même simplification "pas de prorata" que
                # le reste de ce bloc - voir le commentaire plus haut).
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
            payment_method_details = object_data.get("payment_method_details") or {}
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
            # Voir _compute_balance_transaction_net : la commission globale
            # n'inclut le frais Stripe que si Stripe l'a prélevé sur ELLE
            # (fees_collector="application") - sinon (fees_collector=
            # "stripe", frais réel non estimé) il faut le soustraire en plus.
            if payment.application_fee_requested is not None:
                payment.balance_transaction_net = _compute_balance_transaction_net(
                    amount_usd, payment.application_fee_requested, stripe_fee_amount, stripe_fee_is_estimated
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
            # Voir _compute_balance_transaction_net - stripe_fee_amount/
            # stripe_fee_is_estimated déjà posés sur ce Payment (par
            # process_checkout_session_payment ou charge.updated, qui
            # arrivent toujours avant cet event dans le cycle de règlement).
            payment.application_fee_requested = fee_balance_tx.amount / 100
            payment.balance_transaction_net = _compute_balance_transaction_net(
                payment.amount, payment.application_fee_requested,
                payment.stripe_fee_amount, payment.stripe_fee_is_estimated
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
            # run_isolated : confine cette tâche dans le pool de threads
            # dédié aux appels externes (backend/external_call_pool.py)
            # plutôt que dans le pool par défaut de 40 partagé avec
            # toutes les routes synchrones - elle attend Stripe (retries
            # de settlement) puis Shopify (jusqu'à ~70s de backoff), et
            # saturait ce pool commun sous plusieurs paiements
            # simultanés pendant une panne Shopify.
            background_tasks.add_task(
                run_isolated,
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
