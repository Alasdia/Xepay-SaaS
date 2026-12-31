import io
import logging
import re

from fastapi import APIRouter, BackgroundTasks, Request, Depends, HTTPException, File, UploadFile, Form
from sqlalchemy.orm import Session
from PIL import Image
import stripe

from backend.database import get_db
from backend.models import Profile, Wallet, WalletTransaction, Withdrawal, UserDB, WorkspaceUser, ConnectInvoiceCreateRequest, ConnectSubscriptionCreateRequest, ConnectSubscriptionQuantityUpdateRequest, ConnectProductCreateRequest, ConnectCustomerCreateRequest, ConnectInvoiceUpdateRequest, ConnectPaymentMethodUpdateRequest, Payment
from backend.middleware.authorization import require_capability
from backend.services.stripe_service import (create_connect_invoice, create_connect_product, create_connect_customer, update_connect_customer, ensure_merchant_stripe_account)
from backend.services import commission_service, stripe_branding_service
from backend.services import rate_limit as rate_limit_service
from backend.services.email_service import send_account_updated_email, send_payout_success_email, send_payout_failed_email, send_connect_invoice_email, send_merchant_invoice_email, is_notification_enabled
from backend.routes.webhook.paiement import _compute_balance_transaction_net, _download_invoice_pdf, _resolve_stripe_fee_amount, process_payment_link_invoice_paid
from backend.services.webhook_service import send_webhook_event
import stripe
import os

STRIPE_WEBHOOK_SECRET_CONNECT = os.getenv("STRIPE_WEBHOOK_SECRET_CONNECT")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")

router = APIRouter()

# Les montants Stripe sont exprimés dans l'unité minimale de la devise.
# XOF est une devise sans sous-unité (partagé entre PaymentIntent et facture).
ZERO_DECIMAL_CURRENCIES = {
    "BIF", "CLP", "DJF", "GNF", "ISK",
    "JPY", "KMF", "KRW", "PYG", "RWF",
    "UGX", "VND", "VUV", "XAF", "XOF",
    "XPF",
}


def _convert_merchant_amount_to_xof(db, merchant_amount, currency):
    """merchant_amount : Decimal, net de commission, dans `currency`.
    Retourne (montant arrondi ROUND_DOWN en XOF, taux utilisé) — le taux est
    renvoyé pour être enregistré tel quel sur Payment.rate_used, comme le
    fait déjà process_checkout_session_payment (paiement.py) pour le
    paiement par lien."""
    from decimal import Decimal, ROUND_DOWN
    from sqlalchemy import text

    if currency == "XOF":
        return merchant_amount.quantize(Decimal("1"), rounding=ROUND_DOWN), Decimal("1")

    rate_row = db.execute(
        text("""
            SELECT rate
            FROM exchange_rates
            WHERE from_currency = :currency
              AND to_currency = 'XOF'
        """),
        {"currency": currency},
    ).fetchone()

    if not rate_row:
        raise ValueError(f"Taux {currency}/XOF introuvable")

    rate = Decimal(str(rate_row.rate))
    return (merchant_amount * rate).quantize(Decimal("1"), rounding=ROUND_DOWN), rate



def _apply_fixed_fee_to_subscription_invoice(invoice_data: dict, connected_account_id: str, db: Session) -> None:
    """Pose application_fee_amount = montant x taux + part fixe sur une
    facture d'ABONNEMENT encore en brouillon.

    Pourquoi ici et pas sur l'abonnement : Stripe n'accepte qu'un
    application_fee_percent sur une subscription, et un pourcentage ne peut
    pas porter de montant fixe. Seule la facture, tant qu'elle est en
    "draft", accepte un application_fee_amount explicite - lequel prime sur
    la valeur dérivée du pourcentage.

    Ne touche QUE les factures d'abonnement : les factures Connect ponctuelles
    reçoivent déjà leur application_fee_amount à la création (voir
    stripe_service.create_connect_invoice), et le re-poser ici le
    doublerait.

    Silencieux (retour sans action) dans tous les cas où il n'y a rien à
    faire, car invoice.created est émis pour TOUTE facture - y compris
    celles qui ne nous concernent pas."""
    logger = logging.getLogger(__name__)

    if not invoice_data.get("subscription"):
        return  # facture ponctuelle : déjà traitée à la création
    if invoice_data.get("status") != "draft":
        return  # finalisée trop vite : le pourcentage de l'abonnement s'applique

    invoice_id = invoice_data.get("id")
    total = invoice_data.get("total")
    if not invoice_id or not total or total <= 0:
        return

    profile = db.query(Profile).filter(
        Profile.stripe_account_id == connected_account_id
    ).first()
    if not profile:
        return

    fee = commission_service.compute_application_fee_cents(db, profile.user_id, int(total))
    stripe.Invoice.modify(
        invoice_id,
        application_fee_amount=fee,
        stripe_account=connected_account_id,
    )
    logger.info(
        "Part fixe appliquée : facture %s, total %s, application_fee_amount %s",
        invoice_id, total, fee,
    )


def process_invoice_paid_event(
    invoice_data: dict,
    connected_account_id: str,
    db: Session,
    background_tasks: BackgroundTasks | None = None,
):
    """Crédite le wallet du marchand à la facturation d'une Facture Connect
    ou au règlement d'un cycle d'abonnement Connect (les abonnements Stripe
    se règlent eux aussi via une Invoice, portant `subscription` non nul :
    voir create_merchant_subscription/create_connect_invoice dans
    stripe_service.py, qui posent déjà application_fee_percent/
    application_fee_amount sur ce flux). Schéma défensif classique
    (idempotence par référence, lock du wallet) partagé avec
    process_checkout_session_payment (paiement par lien, paiement.py).

    Depuis l'API Stripe 2025-03-31.basil, l'Invoice du webhook n'a plus
    payment_intent, charge, application_fee_amount ni subscription à plat
    (retirés au profit de invoice.payments/invoice.parent — voir le
    changelog "add-support-for-multiple-partial-payments-on-invoices"). Lire
    ces champs sur invoice_data renvoyait donc toujours None/0, en silence
    (fee toujours à 0, available_at toujours None, abonnements classés
    "invoice"). Plutôt que de deviner/recalculer depuis un payload dont la
    forme a changé sous nos pieds, cette fonction relit l'objet PaymentIntent
    réel qui a réglé la facture (2 à 3 appels Stripe, détaillés plus bas) et
    lit directement dessus tout ce qui peut l'être : montant, devise, frais,
    moyen de paiement, carte, description, date de création, date de
    disponibilité des fonds (avec repli sur BalanceTransaction.list si
    l'expand ne suffit pas — constaté peu fiable sur ce flux, contrairement
    au paiement par lien). Si ce PaymentIntent ne peut pas être retrouvé,
    on lève plutôt que de créditer avec des valeurs devinées : l'exception
    remonte jusqu'au handler webhook, qui répond 500 à Stripe, qui retentera
    la livraison (l'idempotence par référence empêche tout double crédit)."""
    import logging
    from decimal import Decimal
    from datetime import datetime, timezone

    logger = logging.getLogger(__name__)

    invoice_id = invoice_data["id"]

    # Seules les factures effectivement payées créditent le wallet.
    if invoice_data.get("status") != "paid":
        return {
            "status": "ignored",
            "invoice_id": invoice_id,
        }

    if not connected_account_id:
        raise ValueError("Compte Connect absent de l'événement facture")

    # Idempotence : ne jamais créditer deux fois la même facture.
    existing = db.query(WalletTransaction).filter(
        WalletTransaction.reference == invoice_id
    ).first()

    if existing:
        return {
            "status": "already_processed",
            "invoice_id": invoice_id,
        }

    profile = db.query(Profile).filter(
        Profile.stripe_account_id == connected_account_id
    ).first()

    if not profile:
        raise ValueError(
            f"Profil introuvable : {connected_account_id}"
        )

    merchant_id = profile.user_id

    wallet = db.query(Wallet).filter(
        Wallet.user_id == merchant_id
    ).with_for_update().first()

    if not wallet:
        raise ValueError(
            f"Portefeuille introuvable : {merchant_id}"
        )

    # Un abonnement Connect se règle via une Invoice portant `subscription` —
    # c'est le seul signal fiable qui distingue un sous-solde "Abonnements"
    # d'un sous-solde "Factures" (customer.subscription.* ne porte, lui,
    # aucune garantie de paiement réussi). Depuis l'API Stripe
    # 2025-03-31.basil, invoice.subscription est retiré au profit de
    # invoice.parent.subscription_details.subscription (avec
    # invoice.parent.type == "subscription_details") — exactement la même
    # vague de retrait que payment_intent/charge. Lire l'ancien champ seul
    # classait donc TOUTE facture d'abonnement comme "invoice" (jamais
    # "subscription"), silencieusement, sur cette clé API (pinnée sur une
    # version postérieure à basil). On garde l'ancien champ en repli, au cas
    # où l'API version du compte changerait.
    parent = invoice_data.get("parent") or {}
    if parent.get("type") == "subscription_details":
        subscription_id = (parent.get("subscription_details") or {}).get("subscription")
    else:
        subscription_id = invoice_data.get("subscription")
    source = "subscription" if subscription_id else "invoice"

    # Retrouve le PaymentIntent qui a réglé cette facture : invoice.payments
    # supporte plusieurs paiements (partiels) par facture, donc on cherche
    # l'entrée réellement payée. expand=["payments.data.payment.payment_intent"]
    # est à la limite Stripe de 4 niveaux d'expand ; aller jusqu'à
    # latest_charge.balance_transaction dans la même requête dépasserait
    # cette limite, d'où le second appel sur le PaymentIntent lui-même.
    inv = stripe.Invoice.retrieve(
        invoice_id,
        expand=["payments.data.payment.payment_intent"],
        stripe_account=connected_account_id,
    )
    payment_intent_ref = None
    for entry in (inv.payments.data if inv.payments else []):
        if entry.status == "paid" and entry.payment.type == "payment_intent":
            payment_intent_ref = entry.payment.payment_intent
            break
    if not payment_intent_ref:
        raise ValueError(
            f"Aucun PaymentIntent réglé trouvé pour la facture {invoice_id}"
        )

    intent = stripe.PaymentIntent.retrieve(
        payment_intent_ref.id,
        expand=["latest_charge.balance_transaction"],
        stripe_account=connected_account_id,
    )

    # Montant et devise directement depuis le PaymentIntent réglé : devise
    # choisie par le marchand pour sa facture/son abonnement (EUR/USD en
    # pratique, jamais XOF - confirmé le 2026-11-18, voir conversation du
    # même jour) - PAS la devise de facturation du marchand. XOF n'est que
    # la devise de payout au marchand, vers laquelle _convert_merchant_
    # amount_to_xof convertit toujours ce montant avec un vrai taux de
    # change (sauf si currency vaut déjà XOF, cas qui n'arrive pas en
    # pratique mais reste géré).
    currency = intent.currency.upper()
    divisor = (
        Decimal("1")
        if currency in ZERO_DECIMAL_CURRENCIES
        else Decimal("100")
    )
    gross_amount = Decimal(intent.amount_received or intent.amount or 0) / divisor
    fee_amount = Decimal(intent.application_fee_amount or 0) / divisor

    # Montant crédité au marchand après la commission Xepay.
    merchant_amount = gross_amount - fee_amount

    if merchant_amount < 0:
        raise ValueError(
            f"Commission supérieure à la facture : {invoice_id}"
        )

    amount_local, rate_used = _convert_merchant_amount_to_xof(db, merchant_amount, currency)

    latest_charge = intent.latest_charge
    payment_method_details = (
        getattr(latest_charge, "payment_method_details", None) if latest_charge else None
    )
    card_info = (
        getattr(payment_method_details, "card", None) if payment_method_details else None
    )

    # expand=["latest_charge.balance_transaction"] n'est pas honoré de façon
    # fiable sur ce flux (constaté : balance_transaction revient comme un ID
    # brut "txn_..." plutôt qu'expandé en objet, contrairement au paiement
    # par lien). Même filet de sécurité que process_checkout_session_payment
    # (paiement.py) : BalanceTransaction.list(source=charge_id) retrouve
    # l'objet complet indépendamment de ce que l'expand a renvoyé.
    balance_tx = (
        getattr(latest_charge, "balance_transaction", None) if latest_charge else None
    )
    if latest_charge and (not balance_tx or isinstance(balance_tx, str)):
        balance_txs = stripe.BalanceTransaction.list(
            source=latest_charge.id,
            limit=1,
            stripe_account=connected_account_id,
        )
        balance_tx = balance_txs.data[0] if balance_txs.data else None
    has_balance_tx = bool(balance_tx) and not isinstance(balance_tx, str)
    available_at = (
        datetime.fromtimestamp(balance_tx.available_on, tz=timezone.utc)
        if has_balance_tx else None
    )
    created_at = datetime.fromtimestamp(intent.created, tz=timezone.utc)

    # StripeFee pour cette charge directe - CORRIGÉ le 2026-11-18 une
    # première fois (une recherche de balance_transaction type "stripe_fee"
    # côté PLATEFORME ne trouvait jamais rien : réservé aux produits Stripe
    # - Radar/Connect/Billing/Identity -, jamais aux frais de traitement
    # carte), puis RE-CORRIGÉ le 2026-12-25 : le repli choisi alors
    # (_estimate_stripe_fee_amount, systématique) ignorait balance_tx,
    # pourtant déjà relu juste au-dessus sur CE MÊME compte connecté - sa
    # fee_details porte le vrai frais Stripe dès que fees_collector="stripe"
    # (voir _resolve_stripe_fee_amount, paiement.py, qui fait déjà cette
    # lecture pour process_checkout_session_payment).
    card_country = getattr(card_info, "country", None) if card_info else None
    stripe_fee_amount = _resolve_stripe_fee_amount(
        connected_account_id, balance_tx if has_balance_tx else None, float(gross_amount), card_country
    )

    stripe_description = (
        getattr(latest_charge, "description", None) if latest_charge else None
    )

    # charge.transfer (destination charges) est systématiquement absent sur
    # ce flux : c'est un direct charge (stripe_account=connected_account_id
    # partout), l'argent est déjà sur le compte connecté dès le départ (pas
    # de Transfer) — transfer_* ne sont donc pas renseignés sur Payment/
    # WalletTransaction. stripe_fee_amount, lui, est une ESTIMATION (voir
    # stripe_fee_amount ci-dessus) - pas lu depuis cette charge ni depuis
    # le solde plateforme.
    fee_id = getattr(latest_charge, "application_fee", None) if latest_charge else None

    # status reste notre vocabulaire domaine, pas le statut brut Stripe
    # ("succeeded", "processing"...) : les agrégats SQL de payout.py (solde
    # disponible, breakdown) filtrent littéralement sur
    # WalletTransaction.status == "success", et Payment utilise sa propre
    # convention "paid"/"pending"/"failed"/"refunded" (voir lien.py,
    # webhooks_api.py, payout.py). Les deux sont dérivés du vrai
    # intent.status plutôt qu'écrits en dur — un paiement qui ne serait pas
    # "succeeded" ici (cas limite : l'InvoicePayment était "paid" mais le
    # PaymentIntent a depuis été contesté/annulé) ne doit pas compter comme
    # crédité ni réglé.
    if intent.status == "succeeded":
        status = "success"
        payment_status = "paid"
    elif intent.status == "processing":
        status = "pending"
        payment_status = "pending"
    else:
        status = "failed"
        payment_status = "failed"

    if status != "success":
        # La facture/l'entrée de paiement est "paid" côté Stripe, mais le
        # PaymentIntent qui l'a réglée ne l'est plus (contesté/annulé entre
        # temps) : ne pas créditer le wallet sur la base d'une incohérence.
        raise ValueError(
            f"PaymentIntent {intent.id} non succeeded ({intent.status}) "
            f"pour la facture {invoice_id}"
        )

    card_brand = getattr(card_info, "brand", None) if card_info else None
    card_last4 = getattr(card_info, "last4", None) if card_info else None
    card_exp_month = getattr(card_info, "exp_month", None) if card_info else None
    card_exp_year = getattr(card_info, "exp_year", None) if card_info else None
    # Apple Pay/Google Pay/Link payés par carte arrivent avec
    # payment_method_details.type == "card" (le wallet est un sous-champ,
    # card.wallet.type) — sans ça, payment_method_type vaut toujours "card"
    # et l'UI affiche le logo Visa/Mastercard au lieu du logo du wallet.
    card_wallet = getattr(card_info, "wallet", None) if card_info else None
    wallet_type = getattr(card_wallet, "type", None) if card_wallet else None
    payment_method_type = wallet_type or (
        getattr(payment_method_details, "type", None) if payment_method_details else None
    )
    description = stripe_description or (
        f"Paiement {'abonnement' if source == 'subscription' else 'facture'} "
        f"Stripe {invoice_id}"
    )

    # S'assure que le client a bien un moyen de paiement par défaut
    # (colonne "Moyen de paiement" de la vue Clients, qui lit
    # customer.invoice_settings.default_payment_method) : pour les
    # factures send_invoice payées via la page hébergée Stripe, ce champ
    # n'est PAS mis à jour automatiquement par Stripe (contrairement aux
    # abonnements créés via Checkout, qui le font déjà eux-mêmes) - posé
    # ici au mieux, sans jamais faire échouer le crédit du wallet si ça rate.
    customer_id = invoice_data.get("customer")
    if customer_id and intent.payment_method:
        try:
            stripe.Customer.modify(
                customer_id,
                invoice_settings={"default_payment_method": intent.payment_method},
                stripe_account=connected_account_id,
            )
        except stripe.error.StripeError:
            pass

    # Le PaymentIntent qui règle une facture/un abonnement n'hérite jamais
    # automatiquement des metadata posées sur l'Invoice/la Subscription à
    # leur création (create_connect_invoice/create_merchant_subscription) -
    # intent.metadata est donc toujours vide sur ce flux. On retrouve donc
    # les vraies metadata (user_id/workspace_id/xepay_type) directement sur
    # l'Invoice (déjà récupérée ci-dessus, aucun appel en plus), avec repli
    # sur la Subscription elle-même si l'Invoice n'en porte pas (un seul
    # appel Stripe supplémentaire, uniquement dans ce cas précis).
    stripe_metadata = intent.metadata.to_dict() if intent.metadata else {}
    if not stripe_metadata:
        stripe_metadata = inv.metadata.to_dict() if inv.metadata else {}
    if not stripe_metadata and subscription_id:
        try:
            sub = stripe.Subscription.retrieve(
                subscription_id,
                stripe_account=connected_account_id,
            )
            stripe_metadata = sub.metadata.to_dict() if sub.metadata else {}
        except stripe.error.StripeError:
            pass

    # Payment n'était jusqu'ici créé que pour le paiement par lien
    # (process_checkout_session_payment) : factures/abonnements ne
    # créditaient que WalletTransaction. Même table, même schéma, pour que
    # les deux flux soient exploitables de la même façon (ex. relevés,
    # rapports). transfer_* ne sont pas renseignés ici (toujours absents sur
    # ce compte Connect pour ce type de charge, voir le commentaire
    # au-dessus de fee_id) ; stripe_fee_amount l'est, voir plus haut.
    payment = Payment(
        user_id=merchant_id,
        client_email=invoice_data.get("customer_email"),
        amount=float(gross_amount),
        currency=currency,
        amount_local=float(amount_local),
        currency_local="XOF",
        rate_used=float(rate_used),
        status=payment_status,
        created_at=created_at,
        source=source,
        charge_type="direct",
        stripe_metadata=stripe_metadata or None,
        stripe_account_id=connected_account_id,
        stripe_payment_intent_id=intent.id,
        charge_id=latest_charge.id if latest_charge else None,
        fee_id=fee_id,
        fee_amount=float(fee_amount),
        stripe_fee_amount=stripe_fee_amount,
        # CORRIGÉ le 2026-12-25 : calculé ici à la main (gross - commission
        # SEULEMENT) jusqu'alors, sans jamais passer par
        # _compute_balance_transaction_net ni soustraire stripe_fee_amount -
        # le net stocké surestimait donc systématiquement de son montant
        # (fees_collector="stripe" : Stripe prélève son frais SÉPARÉMENT,
        # directement sur le compte connecté, en plus de la commission -
        # confirmé sur ce flux via fee_details, voir _resolve_stripe_fee_
        # amount/_stripe_fee_from_balance_tx, paiement.py).
        balance_transaction_net=_compute_balance_transaction_net(
            float(gross_amount), float(fee_amount), stripe_fee_amount
        ),
        available_at=available_at,
        payment_method_id=intent.payment_method,
        payment_method_type=payment_method_type,
        card_brand=card_brand,
        card_last4=card_last4,
        card_exp_month=card_exp_month,
        card_exp_year=card_exp_year,
    )

    tx = WalletTransaction(
        user_id=merchant_id,
        wallet_id=wallet.id,
        source=source,
        type="deposit",
        direction="in",
        amount=amount_local,
        status=status,
        reference=invoice_id,
        fee_id=fee_id,
        fee_amount=fee_amount,
        payment_method_id=intent.payment_method,
        card_brand=card_brand,
        card_last4=card_last4,
        card_exp_month=card_exp_month,
        card_exp_year=card_exp_year,
        available_at=available_at,
        created_at=created_at,
        description=description,
    )

    try:
        db.add(payment)
        db.flush()

        db.add(tx)
        db.flush()

        wallet.balance = (
            Decimal(str(wallet.balance or 0)) + amount_local
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    # Événement public : "subscription.paid" pour une échéance d'abonnement
    # Connect, "invoice.paid" pour une facture ponctuelle - `source` est le
    # seul signal fiable qui les distingue (voir plus haut). En tâche de
    # fond : send_webhook_event retente 3 fois avec 5s de timeout, bien
    # au-delà du délai avant que Stripe ne considère ce webhook en échec.
    if background_tasks is not None:
        background_tasks.add_task(
            send_webhook_event,
            merchant_id,
            "subscription.paid" if source == "subscription" else "invoice.paid",
            {
                "reference": invoice_id,
                "amount": float(gross_amount),
                "currency": currency,
                "amount_xof": float(amount_local),
                "status": "paid",
                "customer_email": invoice_data.get("customer_email"),
                "subscription_id": subscription_id,
            },
        )

    logger.info(
        "Facture Connect traitée : id=%s marchand=%s source=%s montant_XOF=%s",
        invoice_id,
        merchant_id,
        source,
        amount_local,
    )

    # Facture envoyée au CLIENT DU MARCHAND, PDF joint (voir
    # send_connect_invoice_email) - couvre aussi bien une facture ponctuelle
    # qu'un cycle d'abonnement : Stripe émet un invoice.paid à CHAQUE
    # échéance, ce handler est appelé sans filtre sur billing_reason, et
    # chaque cycle porte son propre invoice_id (donc son propre passage de
    # l'idempotence ci-dessus) - la récurrence est couverte sans traitement
    # supplémentaire.
    #
    # Best-effort, contrairement au flux lien de paiement
    # (process_payment_link_invoice_paid, qui lève pour faire retenter
    # Stripe) : ici le wallet vient d'être crédité et commité, donc une
    # exception ferait retenter tout l'événement, que l'idempotence
    # ci-dessus court-circuiterait aussitôt en "already_processed" - l'email
    # ne partirait jamais et on empilerait des 500 pour rien.
    client_email = invoice_data.get("customer_email")
    merchant = db.query(UserDB).filter(UserDB.id == merchant_id).first()
    notify_merchant = bool(
        merchant
        and merchant.email
        and is_notification_enabled(merchant, "paiements.payment_received")
    )
    if client_email or notify_merchant:
        try:
            # Téléchargé UNE fois : le même fichier part au client et au
            # marchand (même principe que process_payment_link_invoice_paid).
            pdf_bytes = _download_invoice_pdf(invoice_data.get("invoice_pdf"))
            if pdf_bytes:
                if client_email:
                    send_connect_invoice_email(
                        client_email,
                        gross_amount,
                        currency,
                        pdf_bytes,
                        is_subscription=(source == "subscription"),
                    )
                if notify_merchant:
                    send_merchant_invoice_email(merchant.email, payment, pdf_bytes)
            else:
                logger.warning(
                    "Facture Connect %s : PDF non téléchargeable, aucune facture envoyée",
                    invoice_id,
                )
        except Exception:
            logger.exception(
                "Facture Connect %s : échec de l'envoi de la facture",
                invoice_id,
            )

    return {
        "status": "processed",
        "invoice_id": invoice_id,
        "merchant_id": merchant_id,
        "source": source,
        "currency": currency,
        "gross_amount": str(gross_amount),
        "application_fee_amount": str(fee_amount),
        "credited_amount_xof": str(amount_local),
    }

@router.post("/webhook/stripe")
async def stripe_webhook(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    import logging
    from datetime import datetime, timezone

    logger = logging.getLogger(__name__)

    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    if not sig_header:
        raise HTTPException(status_code=400, detail="Signature manquante")

    try:
        event = stripe.Webhook.construct_event(
            payload,
            sig_header,
            STRIPE_WEBHOOK_SECRET_CONNECT
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Payload invalide")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Signature invalide")

    event_type = event["type"]
    object_data = event["data"]["object"]

    # Identifiant du compte Connect à l'origine de l'événement.
    connected_account_id = event.account

    try:
        # --------------------------------------------------
        # MISE À JOUR DU COMPTE CONNECT
        # --------------------------------------------------
        if event_type == "account.updated":
            stripe_id = object_data["id"]
            account = stripe.Account.retrieve(stripe_id)

            profile = db.query(Profile).filter(
                Profile.stripe_account_id == stripe_id
            ).first()

            if profile:
                individual = getattr(account, "individual", None)

                first_name = getattr(individual, "first_name", "") or ""
                last_name = getattr(individual, "last_name", "") or ""
                phone = getattr(individual, "phone", None)

                profile.full_name = f"{first_name} {last_name}".strip()

                if phone:
                    profile.phone = phone

                # Détecte que le marchand a ajouté lui-même le compte
                # bancaire Verto sur son Dashboard Express (option A, voir
                # routes/payout.py - Xepay n'a pas le droit de le créer à
                # sa place). Rapprochement par last4 + routing_number :
                # Stripe ne renvoie jamais le numéro de compte complet sur
                # un external_account bank_account, seulement `last4`.
                if (
                    not profile.stripe_external_account_id
                    and profile.verto_usd_account_number
                    and getattr(account, "external_accounts", None)
                ):
                    expected_last4 = profile.verto_usd_account_number[-4:]
                    for ba in account.external_accounts.data:
                        if ba.object != "bank_account":
                            continue
                        if ba.last4 == expected_last4 and (
                            not profile.verto_usd_bank_code
                            or ba.routing_number == profile.verto_usd_bank_code
                        ):
                            profile.stripe_external_account_id = ba.id
                            break

                db.commit()

                user = db.query(UserDB).filter(
                    UserDB.id == profile.user_id
                ).first()

                # Stripe envoie un account.updated par champ rempli pendant
                # l'onboarding - un email à chaque fois serait un spam
                # ("chaque clic -> un mail"). On ne notifie qu'une fois,
                # au moment où le compte devient réellement opérationnel.
                is_ready = bool(account.charges_enabled) and bool(account.payouts_enabled)

                # Événement public : seul moyen pour un intégrateur de savoir
                # QUAND le compte devient capable d'encaisser, sans sonder
                # GET /stripe/status. Émis à chaque account.updated (Stripe
                # en envoie un par champ rempli pendant l'onboarding) avec
                # les trois drapeaux : c'est à l'intégrateur de filtrer sur
                # la transition qui l'intéresse, exactement comme chez Stripe.
                if user:
                    background_tasks.add_task(
                        send_webhook_event, user.id, "account.updated",
                        {
                            "stripe_account_id": stripe_id,
                            "charges_enabled": bool(account.charges_enabled),
                            "payouts_enabled": bool(account.payouts_enabled),
                            "details_submitted": bool(getattr(account, "details_submitted", False)),
                            "ready": is_ready,
                        },
                    )

                if (
                    is_ready
                    and not profile.verification_email_sent
                    and user and user.email
                    and is_notification_enabled(user, "compte.account_updated")
                ):
                    send_account_updated_email(user.email)
                    profile.verification_email_sent = True
                    db.commit()

        # --------------------------------------------------
        # RETRAITS CONNECT
        # --------------------------------------------------
        elif event_type in (
            "payout.paid",
            "payout.failed",
            "payout.canceled"
        ):
            payout_id = object_data["id"]

            wd = db.query(Withdrawal).filter(
                Withdrawal.stripe_payout_id == payout_id
            ).first()

            if wd and wd.status not in ("success", "failed"):
                wallet = db.query(Wallet).filter(
                    Wallet.id == wd.wallet_id
                ).first()

                tx = db.query(WalletTransaction).filter(
                    WalletTransaction.reference == wd.reference
                ).first()

                if event_type == "payout.paid":
                    # "payout.paid" confirme seulement que Stripe a envoyé
                    # les fonds vers l'external_account Verto - PAS que le
                    # virement final vers la banque locale du marchand a
                    # eu lieu (voir webhook/verto.py pour la vraie
                    # confirmation finale, "success"/"failed").
                    wd.status = "stripe_sent"

                    if tx:
                        tx.status = "stripe_sent"
                        tx.description = "Retrait en cours (vers Verto)"

                else:
                    wd.status = "failed"
                    wd.payout_failure_message = object_data.get(
                        "failure_message"
                    )

                    if wallet:
                        wallet.pending -= wd.amount
                        wallet.available += wd.amount

                    if tx:
                        tx.status = "failed"
                        tx.description = "Retrait échoué"

                db.commit()

                merchant = db.query(UserDB).filter(
                    UserDB.id == wd.user_id
                ).first()

                # L'email de succès n'est envoyé qu'à la confirmation finale
                # du virement local (voir webhook/verto.py) - "payout.paid"
                # n'est plus qu'une étape intermédiaire.
                if merchant and merchant.email and event_type != "payout.paid":
                    if is_notification_enabled(merchant, "virement.payout_failed"):
                        send_payout_failed_email(
                            merchant.email, wd.amount
                        )

                # Événement public manquant jusqu'ici : "withdrawal.done"
                # existait (routes/payout.py) sans son pendant d'échec, donc
                # un intégrateur qui réconciliait ses virements attendait un
                # événement qui n'arrivait jamais.
                if event_type != "payout.paid":
                    background_tasks.add_task(
                        send_webhook_event, wd.user_id, "withdrawal.failed",
                        {
                            "withdrawal_id": wd.id,
                            "amount": wd.amount,
                            "currency": "XOF",
                            "status": "failed",
                            "reference": wd.reference,
                            "stripe_payout_id": wd.stripe_payout_id,
                            "failure_message": wd.payout_failure_message,
                        },
                    )
        # --------------------------------------------------
        # FACTURES CONNECT
        # --------------------------------------------------
        elif event_type in (
            "invoice.created",
            "invoice.paid",
            "invoice.payment_failed",
            "invoice.finalized",
            "invoice.voided",
        ):
            invoice_data = (
                object_data.to_dict()
                if hasattr(object_data, "to_dict")
                else dict(object_data)
            )

            # Part FIXE sur les factures d'ABONNEMENT (ajouté le
            # 2026-12-20). Un abonnement Stripe ne prend qu'un
            # application_fee_percent : un montant fixe ne s'y exprime pas,
            # et le pourcentage étant figé à la création alors que les
            # montants de facture varient, on ne peut pas l'y noyer. La
            # seule voie est de poser application_fee_amount sur CHAQUE
            # facture tant qu'elle est en brouillon - d'où ce traitement
            # d'invoice.created.
            #
            # application_fee_percent reste posé sur l'abonnement (voir
            # create_merchant_subscription) et sert de FILET : si cet appel
            # échoue, Stripe applique le pourcentage seul et seuls les
            # 0,05 $ sont perdus, jamais la commission entière.
            #
            # Best-effort de bout en bout : jamais d'exception propagée, un
            # webhook en échec serait rejoué par Stripe en boucle.
            if event_type == "invoice.created" and connected_account_id:
                try:
                    _apply_fixed_fee_to_subscription_invoice(
                        invoice_data, connected_account_id, db
                    )
                except Exception:
                    logger.exception(
                        "Part fixe non appliquée sur la facture %s (compte %s) - "
                        "application_fee_percent de l'abonnement prend le relais",
                        invoice_data.get("id"), connected_account_id,
                    )

            if event_type == "invoice.paid":
                if invoice_data.get("metadata", {}).get("payment_type") == "payment_link":
                    result = process_payment_link_invoice_paid(
                        invoice_data=invoice_data,
                        db=db,
                    )
                    logger.info(
                        "Facture (paiement par lien) traitée : %s",
                        result,
                    )
                else:
                    result = process_invoice_paid_event(
                        invoice_data=invoice_data,
                        connected_account_id=connected_account_id,
                        db=db,
                        background_tasks=background_tasks,
                    )

                    logger.info(
                        "Traitement facture/abonnement Connect : %s",
                        result,
                    )
            else:
                logger.info(
                    "Événement facture Connect : type=%s invoice_id=%s",
                    event_type,
                    invoice_data.get("id"),
                )
                # invoice.finalized/voided restent purement informatifs ;
                # seul l'échec de paiement mérite un événement public (le
                # marchand doit pouvoir relancer son client).
                if event_type == "invoice.payment_failed" and connected_account_id:
                    failed_profile = db.query(Profile).filter(
                        Profile.stripe_account_id == connected_account_id
                    ).first()
                    if failed_profile:
                        background_tasks.add_task(
                            send_webhook_event, failed_profile.user_id, "invoice.payment_failed",
                            {
                                "reference": invoice_data.get("id"),
                                "amount": (invoice_data.get("amount_due") or 0) / 100,
                                "currency": (invoice_data.get("currency") or "usd").upper(),
                                "status": "payment_failed",
                                "customer_email": invoice_data.get("customer_email"),
                            },
                        )
        # --------------------------------------------------
        # CYCLE DE VIE DES ABONNEMENTS CONNECT
        # --------------------------------------------------
        elif event_type in (
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted"
        ):
            subscription_id = object_data["id"]
            subscription_status = object_data.status

            profile = None

            if connected_account_id:
                profile = db.query(Profile).filter(
                    Profile.stripe_account_id == connected_account_id
                ).first()

            logger.info(
                "Stripe subscription event: type=%s "
                "subscription_id=%s status=%s connected_account=%s",
                event_type,
                subscription_id,
                subscription_status,
                connected_account_id
            )

            if not connected_account_id or not profile:
                logger.warning(
                    "Compte Connect ou profil introuvable "
                    "pour l'abonnement %s",
                    subscription_id
                )

            # Événements publics du cycle de vie. Un abonnement créé ou
            # modifié ne signifie PAS qu'un paiement a réussi : c'est
            # "subscription.paid" (voir process_invoice_paid_event) qui
            # porte le règlement effectif de chaque échéance.
            if profile:
                public_event = {
                    "customer.subscription.created": "subscription.created",
                    "customer.subscription.updated": "subscription.updated",
                    "customer.subscription.deleted": "subscription.canceled",
                }[event_type]
                background_tasks.add_task(
                    send_webhook_event, profile.user_id, public_event,
                    {
                        "subscription_id": subscription_id,
                        "status": subscription_status,
                        "customer": object_data.get("customer"),
                        "cancel_at_period_end": bool(object_data.get("cancel_at_period_end")),
                    },
                )

        else:
            return {"status": "ignored", "event_type": event_type}

        return {"ok": True, "event_type": event_type}

    except Exception:
        db.rollback()
        logger.exception(
            "Erreur lors du traitement du webhook Stripe %s",
            event_type
        )
        raise HTTPException(
            status_code=500,
            detail="Erreur de traitement du webhook"
        )


@router.post("/stripe/onboarding-session")
def create_onboarding_session(
    db: Session = Depends(get_db),
    # Même capability que POST /onboarding (AccountLink, redirection
    # externe) - lancer l'onboarding (intégré ou non) reste une action
    # réservée au owner du workspace, voir permission_service.
    # CAPABILITY_DEFAULTS. Crée le compte Stripe Connect Express s'il
    # n'existe pas encore (ensure_merchant_stripe_account, partagée
    # avec /onboarding pour ne jamais dupliquer cette logique), puis
    # une Account Session pour le composant intégré
    # ConnectAccountOnboarding (@stripe/connect-js) - le marchand reste
    # dans l'UI Xepay au lieu d'être redirigé vers une page Stripe
    # externe. /onboarding est conservé tel quel (comportement
    # inchangé), seul le bouton de Paramètres bascule sur ce nouvel
    # endpoint.
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_account_config"))
):
    owner_id = membership.workspace_id
    profile = db.query(Profile).filter(Profile.user_id == owner_id).first()
    if not profile:
        profile = Profile(user_id=owner_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    workspace_user = db.query(UserDB).filter(UserDB.id == owner_id).first()
    account = ensure_merchant_stripe_account(db, profile, workspace_user)
    try:
        session = stripe.AccountSession.create(
            account=account.id,
            components={
                "account_onboarding": {
                    "enabled": True,
                },
            },
        )
        return {"client_secret": session.client_secret}
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=e.user_message or str(e))


@router.post("/stripe/account-session")
def create_account_session(
    db: Session = Depends(get_db),
    # Owner par défaut : ce widget permet de MODIFIER les informations
    # Stripe du compte (Paramètres > Entreprise > Informations sur votre
    # entreprise), pas seulement les consulter - configurable par le
    # owner du workspace (voir permission_service.CAPABILITY_DEFAULTS,
    # "manage_stripe_account_config"), jamais pour les autres workspaces.
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_account_config"))
):
    profile = db.query(Profile).filter(Profile.user_id == membership.workspace_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(status_code=404, detail="Compte Stripe introuvable")
    try:
        session = stripe.AccountSession.create(
            account=profile.stripe_account_id,
            components={
                "account_management": {
                    "enabled": True
                }
            }
        )
        return {
            "client_secret": session.client_secret
        }
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=e.user_message or str(e))
    

@router.post("/stripe/notification-banner-session")
def create_notification_banner_session(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_account_config"))
):
    """Bandeau listant les actions en attente sur le compte connecté
    (exigences de vérification, interventions de risque). Obligatoire
    dans notre configuration : avec losses_collector="stripe" (voir
    stripe_service.create_merchant_account), Stripe porte le risque et
    exige que la plateforme intègre ce composant - c'est le SEUL canal
    par lequel un marchand apprend qu'une action l'attend, puisqu'il n'a
    aucun dashboard Stripe (dashboard="none"). Ne s'affiche que
    lorsqu'il y a réellement quelque chose à signaler."""
    profile = db.query(Profile).filter(Profile.user_id == membership.workspace_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(status_code=404, detail="Compte Stripe introuvable")
    try:
        session = stripe.AccountSession.create(
            account=profile.stripe_account_id,
            components={
                "notification_banner": {
                    "enabled": True,
                    "features": {
                        "external_account_collection": True
                    }
                }
            }
        )
        return {
            "client_secret": session.client_secret
        }
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=e.user_message or str(e))


def get_authorized_connect_profile(
    account_id: str,
    db: Session,
    membership: WorkspaceUser
):
    profile = db.query(Profile).filter(Profile.stripe_account_id == account_id,Profile.user_id == membership.workspace_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Compte Connect introuvable ou non autorisé")
    return profile

@router.post("/stripe/connect/{account_id}/account-session")
def create_connect_activity_session(
    account_id: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing"))
):
    get_authorized_connect_profile(account_id, db, membership)
    try:
        session = stripe.AccountSession.create(
            account=account_id,
            components={
                "payments": {
                    "enabled": True,
                    "features": {
                        "refund_management": True,
                        "dispute_management": True,
                        # Notre flux de paiement (backend/services/stripe_service.py)
                        # ne définit jamais capture_method="manual" : toutes les
                        # charges sont capturées automatiquement par Stripe, il
                        # n'existe donc aucune charge "non capturée" à traiter
                        # dans notre flux — ne pas activer une action qui ne
                        # correspond à aucun état réel chez nous.
                        "capture_payments": False
                    }
                },
                "payment_details": {
                    "enabled": True,
                    "features": {
                        "capture_payments": False
                    }
                },
                "payouts": {
                    "enabled": True,
                    "features": {
                        "standard_payouts": False,
                        "instant_payouts": False
                    }
                }
            }
        )
        return {
            "account_id": account_id,
            "client_secret": session.client_secret
        }
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=e.user_message or str(e))

@router.post("/stripe/connect/invoices")
def create_merchant_invoice(
    data: ConnectInvoiceCreateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()

    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    price = stripe.Price.retrieve(
        data.price_id,
        stripe_account=profile.stripe_account_id,
    )

    amount = price.unit_amount * data.quantity
    # Commission dégressive par volume mensuel du marchand (voir
    # backend/services/commission_service.py), résolue AVANT la création de
    # cette facture pour qu'elle ne compte jamais dans son propre volume -
    # palier 0 (6%) par défaut pour un marchand neuf (anciennement fixé à
    # 1%, insuffisant : le StripeFee réel dépasse souvent ce taux sur ce
    # flux, ce qui faisait perdre de l'argent à la plateforme sur chaque
    # facture, voir process_invoice_paid_event). `amount` est déjà en
    # centimes (price.unit_amount) - contrairement au flux lien de paiement
    # (stripe_service.create_checkout_session), aucune conversion de devise
    # ultérieure ne dépend de ce calcul (voir process_invoice_paid_event qui
    # relit directement intent.application_fee_amount), donc aucun besoin de
    # dupliquer le taux dans une metadata ici.
    # compute_application_fee_cents et non "montant x taux" : la part fixe
    # (FIXED_FEE_CENTS) serait sinon oubliée sur ce flux.
    application_fee_amount = commission_service.compute_application_fee_cents(
        db, membership.workspace_id, int(amount)
    )

    try:
        invoice = create_connect_invoice(
            merchant_account=profile.stripe_account_id,
            customer_id=data.customer_id,
            price_id=data.price_id,
            quantity=data.quantity,
            collection_method=data.collection_method,
            days_until_due=data.days_until_due,
            application_fee_amount=application_fee_amount,
            metadata={
                "user_id": membership.user_id,
                "workspace_id": membership.workspace_id,
                "xepay_type": "merchant_invoice",
            },
        )

        return {
            "id": invoice.id,
            "object": invoice.object,
            "status": invoice.status,
            "customer": invoice.customer,
            "currency": invoice.currency,
            "amount_due": invoice.amount_due,
            "amount_paid": invoice.amount_paid,
            "collection_method": invoice.collection_method,
            "hosted_invoice_url": invoice.hosted_invoice_url,
            "invoice_pdf": invoice.invoice_pdf,
        }

    except stripe.error.StripeError as e:
        print(f"❌ ERREUR création facture (merchant={profile.stripe_account_id}): {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/invoices/{invoice_id}")
def update_merchant_invoice(
    invoice_id: str,
    data: ConnectInvoiceUpdateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    from datetime import datetime, timedelta, timezone

    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        current = stripe.Invoice.retrieve(
            invoice_id,
            stripe_account=profile.stripe_account_id,
        )
        # Seules les factures encore brouillon ou ouvertes (jamais payees/
        # annulees/irrecouvrables) peuvent etre modifiees chez Stripe.
        if current.status not in ("draft", "open"):
            raise HTTPException(
                status_code=400,
                detail=f"Facture non modifiable (statut actuel : {current.status})"
            )
        due_date = int(
            (datetime.now(timezone.utc) + timedelta(days=data.days_until_due)).timestamp()
        )
        invoice = stripe.Invoice.modify(
            invoice_id,
            due_date=due_date,
            stripe_account=profile.stripe_account_id,
        )
        return {"id": invoice.id, "due_date": invoice.due_date, "status": invoice.status}
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/invoices/{invoice_id}/void")
def void_merchant_invoice(
    invoice_id: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        current = stripe.Invoice.retrieve(
            invoice_id,
            stripe_account=profile.stripe_account_id,
        )
        # Stripe distingue les deux cas : un brouillon se SUPPRIME
        # (Invoice.delete, jamais payé/finalisé donc rien à annuler), une
        # facture ouverte s'ANNULE (Invoice.void_invoice, passe à "void" -
        # jamais recouvrable, contrairement à "uncollectible").
        if current.status == "draft":
            stripe.Invoice.delete(
                invoice_id,
                stripe_account=profile.stripe_account_id,
            )
            return {"id": invoice_id, "status": "deleted"}
        elif current.status == "open":
            invoice = stripe.Invoice.void_invoice(
                invoice_id,
                stripe_account=profile.stripe_account_id,
            )
            return {"id": invoice.id, "status": invoice.status}
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Facture non annulable (statut actuel : {current.status})"
            )
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.get("/stripe/connect/invoices")
def list_merchant_invoices(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        invoices = stripe.Invoice.list(
            limit=100,
            stripe_account=profile.stripe_account_id,
        )
        invoices_list = list(invoices.auto_paging_iter())
        emails_by_id = _emails_by_user_id(
            db, [i.metadata.to_dict() if i.metadata else {} for i in invoices_list]
        )
        result = []
        for invoice in invoices_list:
            invoice_data = invoice.to_dict()
            invoice_data["metadata"] = _enrich_metadata(
                invoice_data.get("metadata"), emails_by_id
            )
            result.append(invoice_data)
        return {
            "object": "list",
            "data": result,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/subscriptions")
def create_merchant_subscription(
    data: ConnectSubscriptionCreateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()

    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        metadata = {
            "user_id": str(membership.user_id),
            "workspace_id": str(membership.workspace_id),
            "customer_id": str(data.customer_id),
            "price_id": str(data.price_id),
            "quantity": str(data.quantity),
            "xepay_type": "merchant_subscription",
        }
        # Commission dégressive par volume mensuel du marchand (voir
        # backend/services/commission_service.py), résolue UNE SEULE FOIS
        # ici, à la création de l'abonnement - Stripe applique ensuite ce
        # même application_fee_percent à CHAQUE facture future générée
        # automatiquement par cet abonnement, sans recalcul possible par
        # cycle sans logique webhook supplémentaire (voir la limite connue
        # documentée dans le docstring du module commission_service). Le
        # taux de ce marchand n'est donc réévalué qu'à la création d'un
        # NOUVEL abonnement, pas à chaque renouvellement d'un abonnement
        # existant.
        commission_rate = commission_service.resolve_commission_rate(db, membership.workspace_id)
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer=data.customer_id,
            line_items=[
                {
                    "price": data.price_id,
                    "quantity": data.quantity,
                }
            ],
            metadata=metadata,
            subscription_data={
                "application_fee_percent": float(commission_rate * 100),
                "metadata": metadata,
            },
            success_url="https://www.xepay.finance/signup",
            cancel_url="https://www.xepay.finance/signup",
            stripe_account=profile.stripe_account_id,
        )
        return {
            "id": session.id,
            "url": session.url,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/subscriptions/{subscription_id}/cancel")
def cancel_merchant_subscription(
    subscription_id: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        # Annulation immediate (pas cancel_at_period_end) : Stripe arrete
        # aussitot de facturer, l'abonnement passe directement a "canceled".
        subscription = stripe.Subscription.cancel(
            subscription_id,
            stripe_account=profile.stripe_account_id,
        )
        return {"id": subscription.id, "status": subscription.status}
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/subscriptions/{subscription_id}/quantity")
def update_merchant_subscription_quantity(
    subscription_id: str,
    data: ConnectSubscriptionQuantityUpdateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        current = stripe.Subscription.retrieve(
            subscription_id,
            stripe_account=profile.stripe_account_id,
        )
        item = current.items.data[0] if current.items.data else None
        if not item:
            raise HTTPException(
                status_code=400,
                detail="Aucun élément trouvé sur cet abonnement"
            )
        subscription = stripe.Subscription.modify(
            subscription_id,
            items=[{"id": item.id, "quantity": data.quantity}],
            stripe_account=profile.stripe_account_id,
        )
        return {"id": subscription.id, "quantity": subscription.items.data[0].quantity}
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.get("/stripe/connect/subscriptions")
def list_merchant_subscriptions(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        # status="all" : par défaut, Stripe exclut les abonnements annulés
        # de la liste — nécessaire ici pour que les KPI "Annulés"/"Tout" de
        # la sous-vue Abonnements comptent des valeurs réelles.
        subscriptions = stripe.Subscription.list(
            limit=100,
            status="all",
            stripe_account=profile.stripe_account_id,
        )
        subscriptions_list = list(subscriptions.auto_paging_iter())

        # price.product n'est jamais expand par defaut (juste l'ID en
        # string) - un Product.retrieve par ID UNIQUE (pas par abonnement)
        # pour afficher le nom du produit concerne sans multiplier les
        # appels Stripe si plusieurs abonnements partagent le meme produit.
        product_ids = {
            sub.items.data[0].price.product
            for sub in subscriptions_list
            if sub.items.data and sub.items.data[0].price
        }
        product_names = {}
        for product_id in product_ids:
            try:
                product_names[product_id] = stripe.Product.retrieve(
                    product_id,
                    stripe_account=profile.stripe_account_id,
                ).name
            except stripe.error.StripeError:
                product_names[product_id] = None

        result = []
        for subscription in subscriptions_list:
            sub_data = subscription.to_dict()
            product_id = (
                subscription.items.data[0].price.product
                if subscription.items.data and subscription.items.data[0].price
                else None
            )
            sub_data["product_name"] = product_names.get(product_id)
            result.append(sub_data)

        return {
            "object": "list",
            "data": result,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/customers")
def create_merchant_customer(
    data: ConnectCustomerCreateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()

    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        customer = create_connect_customer(
            merchant_account=profile.stripe_account_id,
            name=data.name,
            email=data.email,
            phone=data.phone,
            country=data.country,
            metadata={
                "user_id": membership.user_id,
                "workspace_id": membership.workspace_id,
                "xepay_type": "merchant_customer",
            },
        )
        return {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
            "phone": customer.phone,
            # customer.address est un StripeObject imbriqué - passé tel
            # quel, sa sérialisation JSON fuite _requestor._options.api_key
            # (confirmé le 2026-11-06). .to_dict() convertit récursivement
            # en primitifs.
            "address": customer.address.to_dict() if customer.address else None,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/customers/{customer_id}")
def update_merchant_customer(
    customer_id: str,
    data: ConnectCustomerCreateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()

    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        customer = update_connect_customer(
            merchant_account=profile.stripe_account_id,
            customer_id=customer_id,
            name=data.name,
            email=data.email,
            phone=data.phone,
            country=data.country,
        )
        return {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
            "phone": customer.phone,
            "address": customer.address.to_dict() if customer.address else None,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

def _emails_by_user_id(db: Session, metadata_dicts: list[dict]) -> dict[str, str]:
    """Resout en un seul aller-retour DB les emails des user_id/workspace_id/
    merchant_id presents dans une liste de metadata Stripe (ce sont tous des
    ID UserDB, workspace_id = l'ID du compte proprietaire - voir
    WorkspaceUser) - pour enrichir l'affichage "qui a cree / quel workspace /
    quel marchand" sans un aller-retour par ligne (customer_id, product_id,
    etc.)."""
    ids = {
        metadata.get("user_id") for metadata in metadata_dicts if metadata
    } | {
        metadata.get("workspace_id") for metadata in metadata_dicts if metadata
    } | {
        metadata.get("merchant_id") for metadata in metadata_dicts if metadata
    }
    ids.discard(None)
    if not ids:
        return {}
    users = db.query(UserDB).filter(UserDB.id.in_(ids)).all()
    return {user.id: user.email for user in users}

def _enrich_metadata(metadata: dict | None, emails_by_id: dict[str, str]) -> dict | None:
    """Remplace user_id/workspace_id/merchant_id par "<id> (email)" quand
    l'email est connu - ne modifie rien d'autre (xepay_type, etc. restent
    tels quels)."""
    if not metadata:
        return metadata
    enriched = dict(metadata)
    for key in ("user_id", "workspace_id", "merchant_id"):
        value = enriched.get(key)
        if value and value in emails_by_id:
            enriched[key] = f"{value} ({emails_by_id[value]})"
    return enriched

@router.get("/stripe/connect/customers")
def list_merchant_customers(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()

    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )

    stripe_account = profile.stripe_account_id

    try:
        customers = stripe.Customer.list(
            limit=100,
            stripe_account=stripe_account,
        )

        emails_by_id = _emails_by_user_id(
            db, [c.metadata.to_dict() if c.metadata else {} for c in customers.data]
        )

        result = []

        for customer in customers.data:

            # ==========================================
            # MOYEN DE PAIEMENT PRINCIPAL
            # ==========================================

            default_payment_method = (
                customer.invoice_settings.default_payment_method
            )

            payment_method_data = None

            if default_payment_method:

                payment_method_id = (
                    default_payment_method.id
                    if hasattr(default_payment_method, "id")
                    else default_payment_method
                )

                payment_method = stripe.PaymentMethod.retrieve(
                    payment_method_id,
                    stripe_account=stripe_account,
                )

                payment_method_data = {
                    "id": payment_method.id,
                    "type": payment_method.type,
                }

                if payment_method.type == "card" and payment_method.card:
                    payment_method_data["card"] = {
                        "brand": payment_method.card.brand,
                        "last4": payment_method.card.last4,
                        "exp_month": payment_method.card.exp_month,
                        "exp_year": payment_method.card.exp_year,
                    }

            # ==========================================
            # PAIEMENTS DU CLIENT
            # ==========================================

            charges = stripe.Charge.list(
                customer=customer.id,
                limit=100,
                stripe_account=stripe_account,
            )

            total_spent = 0
            payments_count = 0
            refunds_total = 0
            disputes_total = 0
            last_payment_at = None

            for charge in charges.data:

                # Paiement réussi
                if charge.paid and not charge.refunded:
                    total_spent += charge.amount
                    payments_count += 1

                # Si le paiement a été partiellement remboursé,
                # on conserve le montant réellement encaissé.
                elif charge.paid:
                    total_spent += (
                        charge.amount - charge.amount_refunded
                    )

                    payments_count += 1

                # Remboursements
                refunds_total += charge.amount_refunded or 0

                # Litiges
                if charge.disputed:
                    disputes_total += charge.amount

                # Dernier paiement réussi
                if charge.paid:
                    if (
                        last_payment_at is None
                        or charge.created > last_payment_at
                    ):
                        last_payment_at = charge.created

            # ==========================================
            # PAYS
            # ==========================================

            country = None

            if customer.address:
                country = customer.address.country
            # ==========================================
            # CLIENT ENRICHI
            # ==========================================
            result.append({
                "id": customer.id,
                "object": customer.object,

                "name": customer.name,
                "email": customer.email,
                "phone": customer.phone,

                "created": customer.created,
                "currency": customer.currency,
                "description": customer.description,
                "delinquent": customer.delinquent,
                # Positif = le client doit ce montant sur sa prochaine
                # facture ("solde restant") ; négatif = crédit. Utilisé par
                # le KPI "Soldes restants" de la sous-vue Clients.
                "balance": customer.balance,

                # StripeObject imbriqués, jamais passés bruts (fuite
                # _requestor._options.api_key à la sérialisation JSON,
                # confirmé le 2026-11-06) - .to_dict() convertit en
                # primitifs, comme déjà fait pour metadata ci-dessous.
                "address": customer.address.to_dict() if customer.address else None,
                "shipping": customer.shipping.to_dict() if customer.shipping else None,

                "country": country,

                "invoice_prefix": customer.invoice_prefix,
                "invoice_settings": customer.invoice_settings.to_dict() if customer.invoice_settings else None,

                "metadata": _enrich_metadata(
                    customer.metadata.to_dict() if customer.metadata else {},
                    emails_by_id,
                ),
                "tax_exempt": customer.tax_exempt,
                "preferred_locales": customer.preferred_locales,

                "default_payment_method": payment_method_data,
                "total_spent": total_spent,
                "payments_count": payments_count,
                "refunds_total": refunds_total,
                "disputes_total": disputes_total,
                "last_payment_at": last_payment_at,
            })

        return {
            "object": "list",
            "data": result,
            "has_more": customers.has_more,
        }

    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.get("/stripe/connect/products")
def list_merchant_products(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    stripe_account = profile.stripe_account_id
    try:
        products = stripe.Product.list(
            limit=100,
            stripe_account=stripe_account,
        )
        products_list = list(products.auto_paging_iter())
        emails_by_id = _emails_by_user_id(
            db, [p.metadata.to_dict() if p.metadata else {} for p in products_list]
        )
        result = []
        for product in products_list:
            prices = stripe.Price.list(
                product=product.id,
                limit=100,
                stripe_account=stripe_account,
            )
            product_data = product.to_dict()
            product_data["metadata"] = _enrich_metadata(
                product_data.get("metadata"), emails_by_id
            )
            product_data["prices"] = [
                price.to_dict()
                for price in prices.auto_paging_iter()
            ]
            result.append(product_data)
        return {
            "object": "list",
            "data": result,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/products")
def create_merchant_product(
    data: ConnectProductCreateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        product, price = create_connect_product(
            merchant_account=profile.stripe_account_id,
            name=data.name,
            description=data.description,
            unit_amount=data.unit_amount,
            currency=data.currency,
            recurring=data.recurring,
            interval=data.interval,
            interval_count=data.interval_count,
            metadata={
                "user_id": membership.user_id,
                "workspace_id": membership.workspace_id,
                "xepay_type": "merchant_product",
            },
        )
        return {
            "product": {
                "id": product.id,
                "name": product.name,
            },
            "price": {
                "id": price.id,
                "unit_amount": price.unit_amount,
                "currency": price.currency,
                # StripeObject imbriqué (null si prix non récurrent) -
                # jamais passé brut, voir commentaire sur customer.address
                # plus haut dans ce fichier.
                "recurring": price.recurring.to_dict() if price.recurring else None,
            },
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

def _set_merchant_product_active(
    product_id: str,
    active: bool,
    db: Session,
    membership: WorkspaceUser,
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        product = stripe.Product.modify(
            product_id,
            active=active,
            stripe_account=profile.stripe_account_id,
        )
        # Les tarifs restent utilisables indefiniment chez Stripe meme si le
        # produit est archive (ils ne sont pas lies automatiquement) : on
        # les desactive/reactive avec le produit pour qu'un produit archive
        # ne reste pas selectionnable dans un nouvel abonnement/facture.
        prices = stripe.Price.list(
            product=product_id,
            limit=100,
            stripe_account=profile.stripe_account_id,
        )
        for price in prices.auto_paging_iter():
            if price.active != active:
                stripe.Price.modify(
                    price.id,
                    active=active,
                    stripe_account=profile.stripe_account_id,
                )
        return {"id": product.id, "active": product.active}
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )

@router.post("/stripe/connect/products/{product_id}/archive")
def archive_merchant_product(
    product_id: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    return _set_merchant_product_active(product_id, False, db, membership)

@router.post("/stripe/connect/products/{product_id}/unarchive")
def unarchive_merchant_product(
    product_id: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    return _set_merchant_product_active(product_id, True, db, membership)

@router.get("/stripe/connect/payment-methods")
def list_merchant_payment_methods(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    try:
        configurations = stripe.PaymentMethodConfiguration.list(
            limit=100,
            stripe_account=profile.stripe_account_id,
        )
        return {
            "object": configurations.object,
            "data": [
                configuration.to_dict()
                for configuration in configurations.auto_paging_iter()
            ],
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )


@router.patch("/stripe/connect/payment-methods/{payment_method}")
def update_merchant_payment_method(
    payment_method: str,
    body: ConnectPaymentMethodUpdateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_account_config")),
):
    """Active/désactive UN moyen de paiement (ex. "klarna") sur la
    PaymentMethodConfiguration DE CE marchand - jamais celle de la
    plateforme. manage_stripe_account_config (owner par défaut, comme
    le branding ci-dessous) plutôt que manage_stripe_billing (lecture
    seule ci-dessus) : ça change ce que PEUVENT payer TOUS les clients
    de ce marchand, pas une simple consultation.

    payment_method vérifié par sa FORME dans la configuration réelle de
    CE compte (champ présent ET structuré en available/
    display_preference, même filtre que celui déjà utilisé côté
    frontend pour peupler le tableau, voir commerce.js) - PAS contre une
    liste figée côté Xepay (CORRIGÉ le 2026-12-31 : un premier jet avait
    une liste de ~36 clés copiée de PAYMENT_METHOD_LABELS, qui n'a
    jamais été pensée comme exhaustive - une vraie config Stripe en
    expose ~45, Stripe en ajoute régulièrement - "google_pay" et 18
    autres clés réelles en étaient absentes, rejetées à tort en 400).
    Toujours à jour par construction, jamais une 2e liste à maintenir en
    parallèle de Stripe.

    Une liste de configurations peut remonter pour un compte Connect :
    celle de la plateforme (son propre is_default) ET celle, propre à
    CE compte, dont `application` pointe vers son account id - jamais
    la même chose. On modifie TOUJOURS celle-ci (déjà le choix du
    frontend pour l'affichage, voir commerce.js : configurations.find
    (c => c.application) || configurations[0]), jamais celle de la
    plateforme qui affecterait tous les autres marchands."""
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(404, "Compte Stripe introuvable")

    try:
        configurations = list(stripe.PaymentMethodConfiguration.list(
            limit=100,
            stripe_account=profile.stripe_account_id,
        ).auto_paging_iter())
        configuration = next((c for c in configurations if c.application), None) or (
            configurations[0] if configurations else None
        )
        if not configuration:
            raise HTTPException(404, "Aucune configuration de moyens de paiement trouvée")

        # "card"/"livemode"/"id"... sont tous des champs PRESENTS sur
        # l'objet (payment_method not in configuration ne suffit pas à
        # les distinguer) - seuls les vrais moyens de paiement sont
        # eux-mêmes structurés en available/display_preference (voir
        # docstring ci-dessus). bool/str/int n'ont pas de "in" (TypeError
        # attrapée ci-dessous), jamais un champ moyen de paiement valide.
        pm_field = configuration[payment_method] if payment_method in configuration else None
        try:
            is_payment_method_field = pm_field is not None and (
                "available" in pm_field or "display_preference" in pm_field
            )
        except TypeError:
            is_payment_method_field = False
        if not is_payment_method_field:
            raise HTTPException(400, f"Moyen de paiement non proposé par Stripe : {payment_method}")

        updated = stripe.PaymentMethodConfiguration.modify(
            configuration.id,
            **{payment_method: {"display_preference": {"preference": "on" if body.enabled else "off"}}},
            stripe_account=profile.stripe_account_id,
        )
        return updated.to_dict()
    except HTTPException:
        raise
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )


@router.get("/stripe/connect/risk")
def list_merchant_risk(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_billing")),
):
    """Vue Risque complète pour le compte connecté. Un Dispute (litige) ne
    représente qu'une contestation déjà déposée par la banque du client -
    un évènement tardif et rare. Le niveau de risque de fraude réel
    (visible dans le Dashboard Stripe) vient de sources distinctes, jamais
    interrogées auparavant ici, d'où une vue vide pour des comptes
    pourtant signalés à risque élevé côté Stripe :
    - Radar Early Fraud Warning : la banque émettrice signale une charge
      comme probablement frauduleuse, souvent bien avant qu'un Dispute
      ne soit (ou soit jamais) déposé.
    - Charge.outcome.risk_level/risk_score : l'évaluation Radar propre à
      CHAQUE charge (confirmé : coexiste avec disputed=False). risk_score
      n'existe que pour les charges par carte (confirmé sur de vraies
      charges : absent - pas juste null - pour cashapp ; outcome entier
      absent pour les paiements par lien, voir ci-dessous).
    - Account.requirements/future_requirements : restrictions côté
      plateforme pouvant découler d'une revue de risque Stripe
      (disabled_reason, errors).

    Pas de score de risque global (ex: le 74/100 du Dashboard) : aucune
    API publique ne l'expose. Les seules API "Account Signals/
    Evaluations" (preview, 2026-08-26) couvrent un sujet différent
    (partage de compte/multi-comptes) et exigent d'envoyer ses propres
    données d'activité - jamais une simple lecture d'un score existant.

    stripe.Charge.list(stripe_account=...) mélange deux natures de
    charges bien distinctes, toutes deux object="charge" (vérifié - ce
    ne sont jamais des objets invalides) :
    - les vraies charges directes (factures/abonnements : carte, cashapp)
      - seules celles-ci ont une évaluation de risque exploitable.
    - le miroir, côté compte connecté, du règlement d'un paiement par
      lien (destination charge) : payment_method_details.type ==
      "stripe_account", source_transfer renseigné, outcome TOUJOURS None
      (vérifié sur un vrai paiement) - aucune évaluation de risque n'a
      jamais lieu sur cette entrée, la vraie charge (avec risque) vit
      sur la PLATEFORME, jamais sur ce compte connecté. Exclues d'abord,
      puis complétées via Payment.charge_id (lien = pas de
      stripe_account, charge sur la plateforme)."""
    profile = db.query(Profile).filter(
        Profile.user_id == membership.workspace_id
    ).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(
            status_code=404,
            detail="Compte Stripe introuvable"
        )
    stripe_account = profile.stripe_account_id
    try:
        disputes = stripe.Dispute.list(limit=100, stripe_account=stripe_account)
        disputes_data = [d.to_dict() for d in disputes.auto_paging_iter()]

        early_fraud_warnings = stripe.radar.EarlyFraudWarning.list(
            limit=100, stripe_account=stripe_account
        )
        early_fraud_warnings_data = [
            efw.to_dict() for efw in early_fraud_warnings.auto_paging_iter()
        ]

        # Charges directes (factures/abonnements) : exclut les miroirs de
        # paiement par lien (payment_method_details.type ==
        # "stripe_account", jamais de vrai outcome - voir docstring).
        direct_charges = stripe.Charge.list(limit=100, stripe_account=stripe_account)
        charges_risk_data = [
            {
                "id": c.id,
                "amount": c.amount,
                "currency": c.currency,
                "created": c.created,
                "disputed": c.disputed,
                "outcome": c.outcome.to_dict() if c.outcome else None,
            }
            for c in direct_charges.auto_paging_iter()
            if not (
                c.payment_method_details
                and c.payment_method_details.type == "stripe_account"
            )
        ]

        # Paiements par lien EN DESTINATION CHARGE uniquement : la vraie
        # charge, avec son évaluation de risque, vit sur la PLATEFORME -
        # jamais stripe_account= ici. Retrouvée via Payment.charge_id (déjà
        # stocké à la création du paiement), pas via stripe_account=. Les
        # liens en direct charge sont déjà inclus dans direct_charges
        # ci-dessus (charge réelle sur le compte connecté, pas un miroir
        # "stripe_account") - les exclure ici évite un Charge.retrieve voué
        # à l'échec (charge introuvable côté plateforme pour ceux-là) et un
        # doublon.
        link_payments = (
            db.query(Payment)
            .filter(
                Payment.user_id == membership.workspace_id,
                Payment.link_id.isnot(None),
                Payment.charge_id.isnot(None),
                Payment.charge_type != "direct",
            )
            .order_by(Payment.created_at.desc())
            .limit(100)
            .all()
        )
        for p in link_payments:
            try:
                c = stripe.Charge.retrieve(p.charge_id)
            except stripe.error.StripeError as e:
                print(f"⚠️ Charge.retrieve (risque, lien) a échoué pour {p.charge_id}: {e}")
                continue
            charges_risk_data.append({
                "id": c.id,
                "amount": c.amount,
                "currency": c.currency,
                "created": c.created,
                "disputed": c.disputed,
                "outcome": c.outcome.to_dict() if c.outcome else None,
            })

        account = stripe.Account.retrieve(stripe_account)
        account_status = {
            "charges_enabled": account.charges_enabled,
            "payouts_enabled": account.payouts_enabled,
            "requirements": account.requirements.to_dict() if account.requirements else None,
            "future_requirements": account.future_requirements.to_dict() if account.future_requirements else None,
        }

        return {
            "disputes": disputes_data,
            "early_fraud_warnings": early_fraud_warnings_data,
            "charges_risk": charges_risk_data,
            "account_status": account_status,
        }
    except stripe.error.StripeError as e:
        print(f"❌ ERREUR récupération risque (merchant={stripe_account}): {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=400,
            detail=e.user_message or str(e)
        )


# ========================================================
# BRANDING DU COMPTE CONNECT (icône, logo, couleurs) - voir conversation
# du 2026-11-11. N'apparaît sur le reçu Stripe que pour un paiement en
# direct charge (stripe_account=) - une destination charge montre
# toujours le branding de la PLATEFORME, jamais celui du marchand
# (confirmé sur le compte Jupe).
# ========================================================

BRANDING_MAX_FILE_BYTES = 512 * 1024  # limite dure Stripe (business_icon/business_logo)
BRANDING_MIN_DIMENSION_PX = 128  # minimum Stripe pour icon ET logo
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


async def _read_upload_capped(file: UploadFile, max_bytes: int) -> bytes:
    """Lit le flux par blocs et s'arrête dès que max_bytes est dépassé -
    jamais tout le flux d'abord puis vérification de sa taille.
    Content-Length est fourni par le client, jamais fiable. Un fichier
    trop gros est donc rejeté sans jamais être entièrement chargé en
    mémoire, et avant même d'atteindre Pillow (donc avant tout appel
    Stripe)."""
    chunks = []
    total = 0
    while True:
        chunk = await file.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(400, "Fichier trop volumineux (512 Ko maximum)")
        chunks.append(chunk)
    return b"".join(chunks)


def _validate_branding_image(data: bytes, require_square: bool) -> None:
    """Valide le VRAI format du fichier (jamais le Content-Type ni
    l'extension du nom de fichier, tous deux fournis par le client) via
    Pillow. Image.MAX_IMAGE_PIXELS est abaissé UNIQUEMENT pour la durée
    de cette validation (sauvegardé/restauré, jamais modifié de façon
    globale et permanente - d'autres usages de Pillow existent dans ce
    process, voir auth.py/export.py) : une icône/logo légitime ne dépasse
    jamais quelques centaines de milliers de pixels, un fichier qui
    revendique bien plus que ça pour un poids de 512 Ko est une bombe de
    décompression, pas une image de marque.

    verify() laisse l'objet Image inutilisable pour toute lecture
    ultérieure (format/size) - on rouvre un Image frais sur le même
    buffer après, comme documenté par Pillow."""
    previous_max_pixels = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = 10_000_000
        buf = io.BytesIO(data)
        try:
            img = Image.open(buf)
            img.verify()
        except Exception:
            raise HTTPException(400, "Fichier image invalide ou corrompu")

        buf.seek(0)
        img = Image.open(buf)
        if img.format not in ("PNG", "JPEG"):
            raise HTTPException(400, "Format non supporté (PNG ou JPG uniquement)")

        width, height = img.size
        if width < BRANDING_MIN_DIMENSION_PX or height < BRANDING_MIN_DIMENSION_PX:
            raise HTTPException(
                400, f"Image trop petite (minimum {BRANDING_MIN_DIMENSION_PX}x{BRANDING_MIN_DIMENSION_PX}px)"
            )
        if require_square and width != height:
            raise HTTPException(400, "L'icône doit être carrée (largeur = hauteur)")
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max_pixels


def _validate_hex_color(value: str) -> None:
    if not _HEX_COLOR_RE.match(value):
        raise HTTPException(400, "Couleur invalide (format #RRGGBB attendu)")


@router.post("/stripe/connect/branding")
async def update_merchant_branding(
    icon: UploadFile | None = File(None),
    logo: UploadFile | None = File(None),
    primary_color: str | None = Form(None),
    secondary_color: str | None = Form(None),
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_account_config")),
):
    """Modifie settings.branding du compte Connect DE CE marchand -
    résolu depuis la session (profile.stripe_account_id), jamais depuis
    le corps de la requête. Ne pose que les champs effectivement fournis
    (icône/logo/couleurs facultatifs chacun) - ne touche à aucun autre
    champ du compte."""
    import logging
    logger = logging.getLogger(__name__)

    profile = db.query(Profile).filter(Profile.user_id == membership.workspace_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(404, "Compte Stripe introuvable")
    account_id = profile.stripe_account_id

    # Limite de fréquence - réutilise telle quelle la protection anti
    # brute-force existante (backend/services/rate_limit.py, 15 min / 5
    # tentatives) plutôt qu'un nouveau mécanisme : une mise à jour de
    # branding est une action ponctuelle de configuration, pas un flux à
    # haute fréquence légitime. Pas de reset() sur succès (contrairement
    # au login) : le but est de plafonner le nombre d'appels à l'API
    # Stripe sur cette fenêtre, succès ou échec confondus.
    if not rate_limit_service.allow_attempt(f"branding:{account_id}"):
        raise HTTPException(429, "Trop de tentatives - réessayez dans quelques minutes")

    if primary_color:
        _validate_hex_color(primary_color)
    if secondary_color:
        _validate_hex_color(secondary_color)

    icon_file_id = None
    logo_file_id = None
    try:
        if icon is not None:
            data = await _read_upload_capped(icon, BRANDING_MAX_FILE_BYTES)
            _validate_branding_image(data, require_square=True)
            icon_file_id = stripe_branding_service.upload_branding_file(data, "business_icon")
        if logo is not None:
            data = await _read_upload_capped(logo, BRANDING_MAX_FILE_BYTES)
            _validate_branding_image(data, require_square=False)
            logo_file_id = stripe_branding_service.upload_branding_file(data, "business_logo")

        return stripe_branding_service.update_account_branding(
            account_id,
            icon_file_id=icon_file_id,
            logo_file_id=logo_file_id,
            primary_color=primary_color,
            secondary_color=secondary_color,
        )
    except HTTPException:
        raise
    except stripe.error.StripeError as e:
        logger.error(
            "Echec mise a jour branding Stripe (compte=%s) : %s (request_id=%s)",
            account_id, e.user_message or str(e), e.request_id,
        )
        raise HTTPException(502, "Impossible d'enregistrer le branding, réessayez plus tard.")


@router.get("/stripe/connect/branding")
def get_merchant_branding(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_stripe_account_config")),
):
    import logging
    logger = logging.getLogger(__name__)

    profile = db.query(Profile).filter(Profile.user_id == membership.workspace_id).first()
    if not profile or not profile.stripe_account_id:
        raise HTTPException(404, "Compte Stripe introuvable")

    try:
        return stripe_branding_service.get_account_branding(profile.stripe_account_id)
    except stripe.error.StripeError as e:
        logger.error(
            "Echec lecture branding Stripe (compte=%s) : %s (request_id=%s)",
            profile.stripe_account_id, e.user_message or str(e), e.request_id,
        )
        raise HTTPException(502, "Impossible de récupérer le branding actuel.")