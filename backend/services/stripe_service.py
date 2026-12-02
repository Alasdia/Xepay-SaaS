import stripe
import os
from decimal import Decimal
from backend.models import Link, UserDB, Profile
from backend.services import commission_service
from backend.services import stripe_branding_service
from backend.services import stripe_tax_service
import stripe

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

def ensure_merchant_stripe_account(db, profile: Profile, user: UserDB):
    """Garantit que `profile` a un compte Stripe Connect Express (le crée
    sinon, avec la capacité tax_reporting_us_1099_k demandée) et renvoie
    l'objet Account Stripe (créé ou déjà existant). Partagée par
    l'onboarding hébergé (routes/users.py, POST /onboarding, AccountLink
    - redirection externe) et l'onboarding intégré (routes/webhook/
    stripe.py, POST /stripe/onboarding-session, AccountSession -
    ConnectAccountOnboarding dans l'UI Xepay) pour ne jamais dupliquer
    cette logique de création entre les deux flux."""
    if not profile.stripe_account_id:
        account = stripe.Account.create(
            type="express",
            email=user.email,
        )
        try:
            stripe.Account.modify(
                account.id,
                capabilities={
                    "tax_reporting_us_1099_k": {"requested": True}
                }
            )
        except stripe.error.StripeError as e:
            print("❌ ERREUR tax_reporting_us_1099_k :", repr(e))
        try:
            stripe_branding_service.apply_default_branding(account.id)
        except Exception as e:
            print("❌ ERREUR branding par défaut :", repr(e))
        profile.stripe_account_id = account.id
        db.commit()
        return account
    return stripe.Account.retrieve(profile.stripe_account_id)

def create_checkout_session(
    db,
    mode,
    email,
    user_id,
    amount=None,
    link_id=None,
    plan=None,
    currency="USD",
):
    currency = currency.lower()
    if currency not in ["usd", "eur"]:
        raise Exception("Currency not supported")
    if mode == "payment":
        link = db.query(Link).filter(Link.id == link_id).first()
        if not link:
            raise Exception("Link not found")
        merchant = db.query(UserDB).filter(UserDB.id == link.user_id).first()
        profile = db.query(Profile).filter(
            Profile.user_id == merchant.id
        ).first()
        if not profile or not profile.stripe_account_id:
            raise Exception("Merchant Stripe account not found")
        stripe_account_id = profile.stripe_account_id
        amount_cents = int(amount * 100)
        # Commission dégressive par volume mensuel du marchand (voir
        # backend/services/commission_service.py) - résolue ICI, avant que
        # ce paiement n'existe en base, pour qu'il ne compte jamais dans son
        # propre volume. Le taux est dupliqué dans la metadata
        # (commission_rate_applied) : c'est la seule trace de "quel taux a
        # réellement été appliqué à CETTE transaction" - indispensable au
        # webhook de règlement (routes/webhook/paiement.py), qui normalise
        # tout en USD via la balance_transaction Stripe et ne peut donc pas
        # relire application_fee_amount directement (il reste dans la
        # devise d'origine du lien) ni se contenter de ré-appeler
        # resolve_commission_rate (le volume du mois aurait pu bouger entre
        # la création de cette session et le règlement du paiement).
        commission_rate = commission_service.resolve_commission_rate(db, merchant.id)
        application_fee_amount = int(Decimal(amount_cents) * commission_rate)
        # Direct charge (2026-11-12) : la Checkout Session est créée sur le
        # compte connecté du marchand (stripe_account=) au lieu de la
        # plateforme - le PaymentIntent/Charge y vivent directement, le reçu
        # Stripe sort au nom du marchand (son settings.branding), plus de
        # Xepay. transfer_data/on_behalf_of retirés : propres aux
        # destination charges (l'ancien modèle), Stripe les refuse sur un
        # direct charge. application_fee_amount reste identique - c'est lui
        # qui fait encore de Xepay le bénéficiaire de la commission, direct
        # charge ou pas. Même principe déjà en place pour les factures/
        # abonnements (create_connect_invoice ci-dessous, stripe_account=
        # déjà utilisé là) - voir aussi webhook/paiement.py et payout.py, mis
        # à jour pour lire Payment.charge_type plutôt que de supposer le
        # type de charge depuis link_id.
        # Stripe Tax : activé seulement si le compte connecté peut
        # réellement collecter (adresse d'origine + immatriculations
        # renseignées par le marchand lui-même, voir
        # services/stripe_tax_service.py). La taxe est calculée et due par
        # le marchand, vendeur de référence du direct charge - jamais par
        # la plateforme.
        session_params = dict(
            mode=mode,
            customer_email=None,
            invoice_creation={
                "enabled": True,
                "invoice_data": {
                    "metadata": {
                        "source": "xepay",
                        "payment_type": "payment_link",
                        "link_id": str(link.id),
                    }
                },
            },
            payment_intent_data={
                "application_fee_amount": application_fee_amount,
                "metadata": {
                    "source": "xepay",
                    "payment_type": "payment_link",
                    "link_id": str(link.id),
                    "merchant_id": str(merchant.id),
                    "user_id": str(user_id),
                    "stripe_account_id": str(stripe_account_id),
                    "commission_rate_applied": str(commission_rate),
                }
            },
            metadata={
                "source": "xepay",
                "payment_type": "payment_link",
                "user_id": str(user_id),
                "link_id": str(link.id),
                "merchant_id": str(merchant.id),
                "stripe_account_id": str(stripe_account_id)
            },
            line_items=[{
                "price_data": {
                    "currency": currency.lower(),
                    "product_data": {
                        "name": "Paiement Xepay",
                    },
                    "unit_amount": amount_cents,
                },
                "quantity": 1,
            }],
            success_url="https://app.xepay.finance/success.html",
            cancel_url="https://app.xepay.finance/cancel.html",
            stripe_account=stripe_account_id,
        )
        tax_params = stripe_tax_service.automatic_tax_param(stripe_account_id)
        try:
            session = stripe.checkout.Session.create(**session_params, **tax_params)
        except stripe.error.StripeError as e:
            # Un payeur ne doit JAMAIS être bloqué par la configuration
            # fiscale du marchand : si l'échec peut venir d'automatic_tax
            # (réglages Stripe Tax devenus incomplets depuis la dernière
            # lecture, cache périmé), on retente une fois sans la taxe
            # plutôt que de refuser le paiement.
            if tax_params:
                print(
                    f"⚠️ Checkout Session refusée avec automatic_tax "
                    f"({stripe_account_id}) : {e.user_message or str(e)} - "
                    f"nouvelle tentative sans taxe"
                )
                stripe_tax_service.invalidate(stripe_account_id)
                try:
                    session = stripe.checkout.Session.create(**session_params)
                except stripe.error.StripeError as retry_error:
                    raise Exception(
                        f"Impossible de créer le paiement sur le compte connecté "
                        f"({stripe_account_id}) : "
                        f"{retry_error.user_message or str(retry_error)}"
                    )
            else:
                # Le cas attendu en pratique : le compte connecté n'a pas (ou pas
                # encore) la capacité card_payments active - un direct charge
                # l'exige, contrairement à l'ancien destination charge (qui ne
                # demandait que transfers). Message explicite plutôt que de
                # laisser remonter l'erreur Stripe brute telle quelle.
                raise Exception(
                    f"Impossible de créer le paiement sur le compte connecté "
                    f"({stripe_account_id}) : {e.user_message or str(e)}"
                )
        return session.url
    elif mode == "subscription":
        price_map = {
            "pro": "price_1ULaX80I86XW25IrFJBTIif0",
            "business": "price_1ULaZ30I86XW25IrZPncow7U"
        }
        price_id = price_map.get(plan)
        if not price_id:
            raise Exception("Plan invalide")
        # L'abonnement Xepay (facturation SaaS) est désormais porté par la
        # configuration "customer" du MÊME compte v2 que le marchand utilise
        # déjà comme "merchant"/"recipient" (voir account_configuration dans
        # /signup et l'inscription Google, backend/routes/users.py) - un seul
        # objet Stripe par marchand au lieu d'un Customer v1 séparé.
        # customer_account remplace donc customer_email : Stripe n'auto-crée
        # plus de Customer, il facture directement ce compte. stripe_version
        # requis par appel (pas de réglage global) car "customer"/
        # customer_account restent une fonctionnalité preview chez Stripe à
        # ce jour - voir la vérification faite en direct sur l'API le
        # 2026-10-25 (confirmée disponible pour cette plateforme).
        profile = db.query(Profile).filter(Profile.user_id == user_id).first()
        if not profile or not profile.stripe_account_id:
            raise Exception("Merchant Stripe account not found")
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer_account=profile.stripe_account_id,
            metadata={
                "user_id": str(user_id),
                "plan": plan
            },
            subscription_data={
                "metadata": {
                    "user_id": str(user_id),
                    "plan": plan
                }
            },
            line_items=[{
                "price": price_id,
                "quantity": 1,
            }],
            success_url="https://app.xepay.finance/success.html",
            cancel_url="https://app.xepay.finance/cancel.html",
            stripe_version="2025-09-30.preview",
        )
        return session.url

def create_connect_invoice(
    merchant_account: str,
    customer_id: str,
    price_id: str,
    quantity: int = 1,
    collection_method: str = "send_invoice",
    days_until_due: int | None = 7,
    application_fee_amount: int | None = None,
    metadata: dict | None = None,
):
    """
    Crée et finalise une facture dans le compte Stripe Connect du marchand.

    `automatic_tax` n'est posé que si le marchand a réellement configuré
    Stripe Tax sur son compte (voir services/stripe_tax_service.py) -
    sinon Stripe refuserait la finalisation faute d'adresse d'origine.
    Contrairement au lien de paiement, aucun repli silencieux ici : c'est
    le marchand qui déclenche l'action, et la route appelante remonte déjà
    l'erreur Stripe telle quelle en 400 (routes/webhook/stripe.py).
    """
    invoice_params = {
        "customer": customer_id,
        "collection_method": collection_method,
        "metadata": metadata or {},
        **stripe_tax_service.automatic_tax_param(merchant_account),
    }
    if collection_method == "send_invoice" and days_until_due is not None:
        invoice_params["days_until_due"] = days_until_due
    if application_fee_amount is not None:
        invoice_params["application_fee_amount"] = application_fee_amount
    invoice = stripe.Invoice.create(
        **invoice_params,
        stripe_account=merchant_account,
    )
    stripe.InvoiceItem.create(
        customer=customer_id,
        invoice=invoice.id,
        pricing={
            "price": price_id,
        },
        quantity=quantity,
        stripe_account=merchant_account,
    )
    invoice = stripe.Invoice.finalize_invoice(
        invoice.id,
        stripe_account=merchant_account,
    )
    return invoice


def create_connect_customer(
    merchant_account: str,
    name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    country: str | None = None,
    metadata: dict | None = None,
):
    params = {"metadata": metadata or {}}
    if name:
        params["name"] = name
    if email:
        params["email"] = email
    if phone:
        params["phone"] = phone
    if country:
        params["address"] = {"country": country}
    return stripe.Customer.create(
        **params,
        stripe_account=merchant_account,
    )

def update_connect_customer(
    merchant_account: str,
    customer_id: str,
    name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    country: str | None = None,
):
    # Meme logique que create_connect_customer : un champ vide/absent n'est
    # pas envoye (donc jamais efface involontairement), seuls les champs
    # effectivement renseignes dans le formulaire sont mis a jour.
    params = {}
    if name:
        params["name"] = name
    if email:
        params["email"] = email
    if phone:
        params["phone"] = phone
    if country:
        params["address"] = {"country": country}
    return stripe.Customer.modify(
        customer_id,
        **params,
        stripe_account=merchant_account,
    )

def create_connect_product(
    merchant_account: str,
    name: str,
    description: str | None,
    unit_amount: int,
    currency: str,
    recurring: bool = False,
    interval: str | None = None,
    interval_count: int = 1,
    metadata: dict | None = None,
):
    product = stripe.Product.create(
        name=name,
        description=description,
        metadata=metadata or {},
        stripe_account=merchant_account,
    )
    price_params = {
        "product": product.id,
        "unit_amount": unit_amount,
        "currency": currency.lower(),
        "metadata": metadata or {},
    }
    if recurring:
        price_params["recurring"] = {
            "interval": interval or "month",
            "interval_count": interval_count or 1,
        }
    price = stripe.Price.create(
        **price_params,
        stripe_account=merchant_account,
    )
    return product, price