"""Remboursement initié DIRECTEMENT dans l'admin Shopify (ajouté le
2026-11-28, demande explicite - sens inverse de sync_order_refund_with_
shopify/sync_draft_order_refund_with_shopify, qui répercutent Xepay ->
Shopify) : sync_shopify_initiated_refund (services/
shopify_order_sync_service.py) déclenche le VRAI remboursement Stripe,
sans quoi le client ne serait jamais remboursé pour de vrai malgré ce
que Shopify affiche.

Mocke stripe.PaymentIntent.retrieve/Charge.retrieve/Refund.create -
aucun appel réseau réel, même conventions SQLite mémoire que le reste
de ce dossier."""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import (
    Link,
    Notification,
    Payment,
    Profile,
    ShopifyDraftOrderPayment,
    ShopifyOrderPayment,
    UserDB,
    Wallet,
    WalletTransaction,
)
from backend.services.shopify_order_sync_service import sync_shopify_initiated_refund

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)


def _refund_payload(order_id, amount="29.00", kind="refund"):
    return {"order_id": order_id, "transactions": [{"id": 1, "amount": amount, "currency": "USD", "kind": kind, "status": "success"}]}


class SyncShopifyInitiatedRefundTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"shop-refund-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.db.add(Profile(user_id=self.owner.id, stripe_account_id="acct_fake"))
        self.wallet = Wallet(user_id=self.owner.id, balance=100.0)
        self.db.add(self.wallet)
        self.db.flush()

        self.shop = f"shop-refund-{suffix}.myshopify.com"
        self.order_id = 900000 + (suffix % 100000)
        self.link = Link(id=f"lk_shopref_{suffix}", token=f"tok_shopref_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande")
        self.db.add(self.link)
        self.db.flush()

        self.payment = Payment(
            id=f"py_shopref_{suffix}", user_id=self.owner.id, link_id=self.link.id, amount=29.0,
            status="paid", stripe_payment_intent_id=f"pi_shopref_{suffix}", charge_type="destination",
        )
        self.db.add(self.payment)

        self.tx = WalletTransaction(
            user_id=self.owner.id, wallet_id=self.wallet.id, type="deposit", direction="in",
            amount=29.0, status="success", reference=self.payment.stripe_payment_intent_id,
            source="payment_link",
        )
        self.db.add(self.tx)

        self.order_payment = ShopifyOrderPayment(
            shop_domain=self.shop, shopify_order_id=str(self.order_id), shopify_order_gid=f"gid://shopify/Order/{self.order_id}",
            link_id=self.link.id, merchant_id=self.owner.id, marked_paid_at=datetime.now(timezone.utc),
            shopify_transaction_id="gid://shopify/OrderTransaction/1", shopify_transaction_gateway="manual",
        )
        self.db.add(self.order_payment)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def _mock_stripe(self, refund_status="succeeded"):
        # Charge.retrieve est appelée 2 FOIS par sync_shopify_initiated_
        # refund : une 1re lecture (AVANT Refund.create, pour vérifier
        # qu'elle n'est pas déjà remboursée) qui doit renvoyer
        # refunded=False pour que le flux "nominal" continue jusqu'à
        # l'appel Stripe, puis une 2e lecture (APRÈS) qui confirme
        # refunded=True - jamais le même objet pour les deux appels.
        intent = SimpleNamespace(latest_charge="ch_fake")
        charge_before = SimpleNamespace(refunded=False, amount=2900, currency="usd")
        charge_after = SimpleNamespace(refunded=True, amount=2900, currency="usd")
        refund = SimpleNamespace(id="re_fake", status=refund_status)
        return intent, [charge_before, charge_after], refund

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    @patch("backend.services.shopify_order_sync_service.stripe.Charge.retrieve")
    @patch("backend.services.shopify_order_sync_service.stripe.PaymentIntent.retrieve")
    def test_refunds_via_stripe_and_notifies(self, mock_pi, mock_charge, mock_refund):
        intent, charges, refund = self._mock_stripe()
        mock_pi.return_value = intent
        mock_charge.side_effect = charges
        mock_refund.return_value = refund

        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id))

        self.db.refresh(self.order_payment)
        self.db.refresh(self.payment)
        self.db.refresh(self.tx)
        self.db.refresh(self.wallet)
        self.assertIsNotNone(self.order_payment.refunded_at)
        self.assertEqual(self.payment.status, "refunded")
        self.assertEqual(self.tx.status, "refunded")
        self.assertEqual(self.wallet.balance, 71.0)

        mock_refund.assert_called_once()
        call_kwargs = mock_refund.call_args.kwargs
        self.assertEqual(call_kwargs["amount"], 2900)
        self.assertEqual(call_kwargs["idempotency_key"], f"xepay-shopify-initiated-refund-{self.payment.id}")

        notif = self.db.query(Notification).filter(
            Notification.workspace_id == self.owner.id, Notification.event_type == "shopify_initiated_refund_synced"
        ).first()
        self.assertIsNotNone(notif)

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    def test_already_refunded_is_a_no_op(self, mock_refund):
        self.order_payment.refunded_at = datetime.now(timezone.utc)
        self.db.commit()
        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id))
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    def test_not_yet_paid_is_a_no_op(self, mock_refund):
        self.order_payment.marked_paid_at = None
        self.db.commit()
        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id))
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    def test_unknown_order_is_a_no_op(self, mock_refund):
        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id + 1))
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    def test_ignores_non_refund_transaction_kinds(self, mock_refund):
        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id, kind="sale"))
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.stripe.Charge.retrieve")
    @patch("backend.services.shopify_order_sync_service.stripe.PaymentIntent.retrieve")
    def test_already_refunded_on_stripe_side_marks_without_calling_refund_create(self, mock_pi, mock_charge):
        intent = SimpleNamespace(latest_charge="ch_fake")
        mock_pi.return_value = intent
        mock_charge.return_value = SimpleNamespace(refunded=True, amount=2900, currency="usd")

        with patch("backend.services.shopify_order_sync_service.stripe.Refund.create") as mock_refund:
            sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id))
            mock_refund.assert_not_called()

        self.db.refresh(self.order_payment)
        self.db.refresh(self.payment)
        self.db.refresh(self.tx)
        self.db.refresh(self.wallet)
        self.assertIsNotNone(self.order_payment.refunded_at)
        # Bug réel corrigé le 2026-11-28 : cette branche ("déjà
        # remboursé côté Stripe") posait auparavant SEULEMENT
        # refunded_at - payment.status/le wallet restaient bloqués sur
        # "paid", malgré un vrai remboursement Stripe confirmé (onglet
        # Commandes à jour, sous-vue Paiements figée).
        self.assertEqual(self.payment.status, "refunded")
        self.assertEqual(self.tx.status, "refunded")
        self.assertEqual(self.wallet.balance, 71.0)

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    @patch("backend.services.shopify_order_sync_service.stripe.Charge.retrieve")
    @patch("backend.services.shopify_order_sync_service.stripe.PaymentIntent.retrieve")
    def test_stripe_failure_notifies_without_marking_refunded(self, mock_pi, mock_charge, mock_refund):
        import stripe as stripe_module

        intent = SimpleNamespace(latest_charge="ch_fake")
        charge = SimpleNamespace(refunded=False, amount=2900, currency="usd")
        mock_pi.return_value = intent
        mock_charge.return_value = charge
        mock_refund.side_effect = stripe_module.error.StripeError("boom")

        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id))

        self.db.refresh(self.order_payment)
        self.assertIsNone(self.order_payment.refunded_at)
        notif = self.db.query(Notification).filter(
            Notification.workspace_id == self.owner.id, Notification.event_type == "shopify_initiated_refund_failed"
        ).first()
        self.assertIsNotNone(notif)


class SyncShopifyInitiatedRefundDraftOrderTests(unittest.TestCase):
    """Même flux, pour une commande créée DEPUIS Xepay (résolution via
    shopify_order_gid, pas shopify_order_id - voir
    _resolve_shopify_tracked_order)."""

    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"shop-refund-draft-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.db.add(Profile(user_id=self.owner.id, stripe_account_id="acct_fake"))
        self.wallet = Wallet(user_id=self.owner.id, balance=50.0)
        self.db.add(self.wallet)
        self.db.flush()

        self.shop = f"shop-refund-draft-{suffix}.myshopify.com"
        self.order_id = 950000 + (suffix % 100000)
        self.link = Link(id=f"lk_shopref_draft_{suffix}", token=f"tok_shopref_draft_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande")
        self.db.add(self.link)
        self.db.flush()

        self.payment = Payment(
            id=f"py_shopref_draft_{suffix}", user_id=self.owner.id, link_id=self.link.id, amount=20.0,
            status="paid", stripe_payment_intent_id=f"pi_shopref_draft_{suffix}", charge_type="destination",
        )
        self.db.add(self.payment)
        self.tx = WalletTransaction(
            user_id=self.owner.id, wallet_id=self.wallet.id, type="deposit", direction="in",
            amount=20.0, status="success", reference=self.payment.stripe_payment_intent_id,
            source="payment_link",
        )
        self.db.add(self.tx)

        self.draft_payment = ShopifyDraftOrderPayment(
            shop_domain=self.shop, draft_order_gid=f"gid://shopify/DraftOrder/{self.order_id}",
            shopify_order_gid=f"gid://shopify/Order/{self.order_id}",
            link_id=self.link.id, merchant_id=self.owner.id, completed_at=datetime.now(timezone.utc),
            shopify_transaction_id="gid://shopify/OrderTransaction/2", shopify_transaction_gateway="manual",
        )
        self.db.add(self.draft_payment)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch("backend.services.shopify_order_sync_service.stripe.Refund.create")
    @patch("backend.services.shopify_order_sync_service.stripe.Charge.retrieve")
    @patch("backend.services.shopify_order_sync_service.stripe.PaymentIntent.retrieve")
    def test_refunds_draft_order_via_stripe(self, mock_pi, mock_charge, mock_refund):
        from types import SimpleNamespace as NS

        mock_pi.return_value = NS(latest_charge="ch_fake")
        mock_charge.side_effect = [NS(refunded=False, amount=2000, currency="usd"), NS(refunded=True, amount=2000, currency="usd")]
        mock_refund.return_value = NS(id="re_fake", status="succeeded")

        sync_shopify_initiated_refund(self.db, self.shop, _refund_payload(self.order_id, amount="20.00"))

        self.db.refresh(self.draft_payment)
        self.assertIsNotNone(self.draft_payment.refunded_at)
        notif = self.db.query(Notification).filter(
            Notification.workspace_id == self.owner.id, Notification.event_type == "shopify_initiated_refund_synced"
        ).first()
        self.assertIsNotNone(notif)


if __name__ == "__main__":
    unittest.main()
