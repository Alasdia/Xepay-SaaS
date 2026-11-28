"""Remboursement Xepay répercuté vers Shopify (ajouté le 2026-11-28,
demande explicite : la fonctionnalité de remboursement Xepay existante
- routes/payout.py, webhook/paiement.py::charge.refunded - ne touchait
jusqu'ici jamais Shopify) :

1. _pick_relevant_transaction (services/shopify_order_sync_service.py) -
   choisit, parmi les transactions renvoyées par orderMarkAsPaid/
   draftOrderComplete, celle à retenir comme référence pour un
   remboursement futur (kind SALE/CAPTURE, status SUCCESS uniquement).
2. refund_order_payment (services/shopify_service.py) - forme exacte de
   la mutation refundCreate (gateway/parentId/kind/amount).
3. sync_order_paid_with_shopify/sync_draft_order_paid_with_shopify
   capturent désormais cette transaction (+ shopify_order_gid pour les
   draft orders, le gid du brouillon devenant obsolète une fois
   complété).
4. sync_order_refund_with_shopify/sync_draft_order_refund_with_shopify -
   répercutent le remboursement, avec les mêmes garanties "ne lève
   jamais" que le reste de ce module.

routes/payout.py::refund_payment et webhook/paiement.py::charge.refunded
(les 2 points d'entrée réels) n'ont AUCUN harness pytest existant pour
Stripe (PaymentIntent/Charge/Refund) - pas élargi ici, voir le PR."""
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Link, ShopifyDraftOrderPayment, ShopifyOrderPayment, ShopifyShop, UserDB
from backend.security import encrypt_secret
from backend.services.shopify_service import ShopifyScopeError
from backend.services.shopify_order_sync_service import (
    _pick_relevant_transaction,
    sync_draft_order_paid_with_shopify,
    sync_draft_order_refund_with_shopify,
    sync_order_paid_with_shopify,
    sync_order_refund_with_shopify,
)

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)


class PickRelevantTransactionTests(unittest.TestCase):
    def test_returns_none_for_empty_or_missing(self):
        self.assertIsNone(_pick_relevant_transaction(None))
        self.assertIsNone(_pick_relevant_transaction([]))

    def test_ignores_failed_and_non_sale_transactions(self):
        transactions = [
            {"id": "gid://shopify/OrderTransaction/1", "kind": "AUTHORIZATION", "status": "SUCCESS", "gateway": "manual"},
            {"id": "gid://shopify/OrderTransaction/2", "kind": "SALE", "status": "FAILURE", "gateway": "manual"},
        ]
        self.assertIsNone(_pick_relevant_transaction(transactions))

    def test_picks_the_latest_sale_or_capture(self):
        transactions = [
            {"id": "gid://shopify/OrderTransaction/1", "kind": "SALE", "status": "SUCCESS", "gateway": "manual"},
            {"id": "gid://shopify/OrderTransaction/2", "kind": "CAPTURE", "status": "SUCCESS", "gateway": "Xepay"},
        ]
        picked = _pick_relevant_transaction(transactions)
        self.assertEqual(picked["id"], "gid://shopify/OrderTransaction/2")
        self.assertEqual(picked["gateway"], "Xepay")


class RefundOrderPaymentGraphqlShapeTests(unittest.IsolatedAsyncioTestCase):
    async def test_sends_the_expected_refundCreate_variables(self):
        import backend.services.shopify_service as shopify_service

        with patch.object(shopify_service, "_admin_graphql") as mock_graphql:
            async def _graphql(*a, **kw):
                return {"refundCreate": {"refund": {"id": "gid://shopify/Refund/1"}, "userErrors": []}}

            mock_graphql.side_effect = _graphql

            await shopify_service.refund_order_payment(
                "shop.myshopify.com", "token", "gid://shopify/Order/1",
                "gid://shopify/OrderTransaction/1", "manual", 29.0,
            )
            mock_graphql.assert_called_once()
            variables = mock_graphql.call_args[0][3]
            self.assertEqual(variables["input"]["orderId"], "gid://shopify/Order/1")
            transaction_input = variables["input"]["transactions"][0]
            self.assertEqual(transaction_input["parentId"], "gid://shopify/OrderTransaction/1")
            self.assertEqual(transaction_input["gateway"], "manual")
            self.assertEqual(transaction_input["kind"], "REFUND")
            self.assertEqual(transaction_input["amount"], "29.0")


class SyncFunctionsCaptureTransactionTests(unittest.TestCase):
    """sync_order_paid_with_shopify/sync_draft_order_paid_with_shopify
    doivent désormais capturer la transaction d'origine (+ le gid de la
    vraie commande pour un draft order) - sans ça, aucun remboursement
    futur ne serait synchronisable."""

    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"capture-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.shop = f"capture-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))
        self.link = Link(id=f"lk_capture_{suffix}", token=f"tok_capture_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande")
        self.db.add(self.link)
        self.db.flush()
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch("backend.services.shopify_order_sync_service.mark_order_as_paid")
    def test_sync_order_paid_captures_transaction(self, mock_mark_paid):
        suffix = id(self)
        order_payment = ShopifyOrderPayment(
            shop_domain=self.shop, shopify_order_id=f"ord_{suffix}", shopify_order_gid=f"gid://shopify/Order/{suffix}",
            link_id=self.link.id, merchant_id=self.owner.id,
        )
        self.db.add(order_payment)
        self.db.commit()

        async def _mark_paid(*a, **kw):
            return {
                "id": f"gid://shopify/Order/{suffix}",
                "transactions": [{"id": "gid://shopify/OrderTransaction/9", "kind": "SALE", "status": "SUCCESS", "gateway": "manual"}],
            }

        mock_mark_paid.side_effect = _mark_paid
        sync_order_paid_with_shopify(self.db, self.link, "xepay-ref-capture-1")

        self.db.refresh(order_payment)
        self.assertEqual(order_payment.shopify_transaction_id, "gid://shopify/OrderTransaction/9")
        self.assertEqual(order_payment.shopify_transaction_gateway, "manual")

    @patch("backend.services.shopify_order_sync_service.complete_draft_order")
    def test_sync_draft_order_paid_captures_order_gid_and_transaction(self, mock_complete):
        suffix = id(self)
        draft_payment = ShopifyDraftOrderPayment(
            shop_domain=self.shop, draft_order_gid=f"gid://shopify/DraftOrder/{suffix}",
            link_id=self.link.id, merchant_id=self.owner.id,
        )
        self.db.add(draft_payment)
        self.db.commit()

        async def _complete(*a, **kw):
            return {
                "id": f"gid://shopify/DraftOrder/{suffix}",
                "order": {
                    "id": f"gid://shopify/Order/{suffix}",
                    "name": "#9001",
                    "transactions": [{"id": "gid://shopify/OrderTransaction/10", "kind": "SALE", "status": "SUCCESS", "gateway": "manual"}],
                },
            }

        mock_complete.side_effect = _complete
        sync_draft_order_paid_with_shopify(self.db, self.link, "xepay-ref-capture-2")

        self.db.refresh(draft_payment)
        self.assertEqual(draft_payment.shopify_order_gid, f"gid://shopify/Order/{suffix}")
        self.assertEqual(draft_payment.shopify_transaction_id, "gid://shopify/OrderTransaction/10")
        self.assertEqual(draft_payment.shopify_transaction_gateway, "manual")


class SyncOrderRefundWithShopifyTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"refund-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.shop = f"refund-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))
        self.link = Link(id=f"lk_refund_{suffix}", token=f"tok_refund_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande")
        self.db.add(self.link)
        self.db.flush()
        from datetime import datetime, timezone
        self.order_payment = ShopifyOrderPayment(
            shop_domain=self.shop, shopify_order_id=f"ord_{suffix}", shopify_order_gid=f"gid://shopify/Order/{suffix}",
            link_id=self.link.id, merchant_id=self.owner.id, marked_paid_at=datetime.now(timezone.utc),
            shopify_transaction_id=f"gid://shopify/OrderTransaction/{suffix}", shopify_transaction_gateway="manual",
        )
        self.db.add(self.order_payment)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_refunds_and_notifies(self, mock_refund):
        from backend.models import Notification

        async def _refund(*a, **kw):
            return {"id": "gid://shopify/Refund/1"}

        mock_refund.side_effect = _refund
        sync_order_refund_with_shopify(self.db, self.link, 29.0)

        self.db.refresh(self.order_payment)
        self.assertIsNotNone(self.order_payment.refunded_at)
        notif = self.db.query(Notification).filter(
            Notification.workspace_id == self.owner.id, Notification.event_type == "shopify_order_refunded"
        ).first()
        self.assertIsNotNone(notif)

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_no_op_when_not_yet_paid(self, mock_refund):
        self.order_payment.marked_paid_at = None
        self.db.commit()
        sync_order_refund_with_shopify(self.db, self.link, 29.0)
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_no_op_when_already_refunded(self, mock_refund):
        from datetime import datetime, timezone
        self.order_payment.refunded_at = datetime.now(timezone.utc)
        self.db.commit()
        sync_order_refund_with_shopify(self.db, self.link, 29.0)
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_no_op_when_transaction_reference_missing(self, mock_refund):
        self.order_payment.shopify_transaction_id = None
        self.db.commit()
        sync_order_refund_with_shopify(self.db, self.link, 29.0)
        mock_refund.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_permanent_shopify_error_still_marks_nothing(self, mock_refund):
        async def _denied(*a, **kw):
            raise ShopifyScopeError(200, "ACCESS_DENIED")

        mock_refund.side_effect = _denied
        sync_order_refund_with_shopify(self.db, self.link, 29.0)
        self.db.refresh(self.order_payment)
        self.assertIsNone(self.order_payment.refunded_at)


class SyncDraftOrderRefundWithShopifyTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"refund-draft-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.shop = f"refund-draft-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))
        self.link = Link(id=f"lk_refund_draft_{suffix}", token=f"tok_refund_draft_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande")
        self.db.add(self.link)
        self.db.flush()
        from datetime import datetime, timezone
        self.draft_payment = ShopifyDraftOrderPayment(
            shop_domain=self.shop, draft_order_gid=f"gid://shopify/DraftOrder/{suffix}",
            shopify_order_gid=f"gid://shopify/Order/{suffix}",
            link_id=self.link.id, merchant_id=self.owner.id, completed_at=datetime.now(timezone.utc),
            shopify_transaction_id=f"gid://shopify/OrderTransaction/{suffix}", shopify_transaction_gateway="manual",
        )
        self.db.add(self.draft_payment)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_refunds_and_notifies(self, mock_refund):
        from backend.models import Notification

        async def _refund(*a, **kw):
            return {"id": "gid://shopify/Refund/1"}

        mock_refund.side_effect = _refund
        sync_draft_order_refund_with_shopify(self.db, self.link, 20.0)

        self.db.refresh(self.draft_payment)
        self.assertIsNotNone(self.draft_payment.refunded_at)
        notif = self.db.query(Notification).filter(
            Notification.workspace_id == self.owner.id, Notification.event_type == "shopify_draft_order_refunded"
        ).first()
        self.assertIsNotNone(notif)

    @patch("backend.services.shopify_order_sync_service.refund_order_payment")
    def test_no_op_when_order_gid_missing(self, mock_refund):
        self.draft_payment.shopify_order_gid = None
        self.db.commit()
        sync_draft_order_refund_with_shopify(self.db, self.link, 20.0)
        mock_refund.assert_not_called()


if __name__ == "__main__":
    unittest.main()
