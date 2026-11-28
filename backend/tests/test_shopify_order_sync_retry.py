"""_run_shopify_call_with_retries (services/shopify_order_sync_service.py,
ajouté le 2026-11-28) - jusqu'ici, un échec TRANSITOIRE (rate limit,
panne réseau) lors de la synchronisation du paiement vers Shopify
(orderMarkAsPaid/draftOrderComplete) laissait la commande définitivement
désynchronisée après une seule tentative, sans aucun moyen de la
rattraper. Ce fichier vérifie :

1. Un échec transitoire (ShopifyRateLimitError, ou ShopifyAPIError
   réseau/5xx) est bien retenté, jusqu'à MAX_SHOPIFY_SYNC_ATTEMPTS.
2. Un refus Shopify DÉFINITIF (ShopifyScopeError, userError métier -
   status_code 200/4xx) n'est JAMAIS retenté - relevé immédiatement.
3. sync_order_paid_with_shopify/sync_draft_order_paid_with_shopify
   (déjà testés par ailleurs pour leur comportement "chemin heureux")
   bénéficient bien de ce retry de bout en bout.

time.sleep PATCHÉ partout ici (jamais un vrai sleep dans la suite de
tests - le pire cas cumulerait ~70s)."""
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Link, ShopifyDraftOrderPayment, ShopifyOrderPayment, ShopifyShop, UserDB
from backend.security import encrypt_secret
from backend.services.shopify_service import ShopifyAPIError, ShopifyScopeError, ShopifyRateLimitError
from backend.services.shopify_order_sync_service import (
    MAX_SHOPIFY_SYNC_ATTEMPTS,
    _run_shopify_call_with_retries,
    sync_draft_order_paid_with_shopify,
    sync_order_paid_with_shopify,
)

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)


class RunShopifyCallWithRetriesTests(unittest.TestCase):
    @patch("backend.services.shopify_order_sync_service.time.sleep")
    def test_retries_on_rate_limit_then_succeeds(self, mock_sleep):
        calls = {"count": 0}

        async def flaky():
            calls["count"] += 1
            if calls["count"] < 3:
                raise ShopifyRateLimitError(200, "throttled")
            return {"ok": True}

        result = _run_shopify_call_with_retries(flaky, log_context="test")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(calls["count"], 3)
        self.assertEqual(mock_sleep.call_count, 2)

    @patch("backend.services.shopify_order_sync_service.time.sleep")
    def test_retries_on_network_error_then_gives_up(self, mock_sleep):
        calls = {"count": 0}

        async def always_down():
            calls["count"] += 1
            raise ShopifyAPIError(None, "network error")

        with self.assertRaises(ShopifyAPIError):
            _run_shopify_call_with_retries(always_down, log_context="test")
        self.assertEqual(calls["count"], MAX_SHOPIFY_SYNC_ATTEMPTS)
        self.assertEqual(mock_sleep.call_count, MAX_SHOPIFY_SYNC_ATTEMPTS - 1)

    @patch("backend.services.shopify_order_sync_service.time.sleep")
    def test_never_retries_a_permanent_scope_error(self, mock_sleep):
        calls = {"count": 0}

        async def scope_denied():
            calls["count"] += 1
            raise ShopifyScopeError(200, "ACCESS_DENIED")

        with self.assertRaises(ShopifyScopeError):
            _run_shopify_call_with_retries(scope_denied, log_context="test")
        self.assertEqual(calls["count"], 1)
        mock_sleep.assert_not_called()

    @patch("backend.services.shopify_order_sync_service.time.sleep")
    def test_never_retries_a_business_user_error(self, mock_sleep):
        # userError métier (ex. "commande déjà annulée") - status_code
        # 200, pas une sous-classe ShopifyScopeError/ShopifyRateLimitError
        # mais le même principe : aucune nouvelle tentative ne changerait
        # ce résultat.
        calls = {"count": 0}

        async def rejected():
            calls["count"] += 1
            raise ShopifyAPIError(200, "[{'field': ['id'], 'message': 'Order already cancelled'}]")

        with self.assertRaises(ShopifyAPIError):
            _run_shopify_call_with_retries(rejected, log_context="test")
        self.assertEqual(calls["count"], 1)
        mock_sleep.assert_not_called()


class SyncFunctionsUseRetryTests(unittest.TestCase):
    """Vérifie que sync_order_paid_with_shopify/sync_draft_order_paid_
    with_shopify passent bien PAR le retry de bout en bout (pas juste le
    helper isolé ci-dessus) - un échec transitoire suivi d'un succès
    marque bien la commande payée, exactement comme si le premier appel
    avait réussi directement."""

    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"retry-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.shop = f"retry-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))
        self.link = Link(id=f"lk_retry_{suffix}", token=f"tok_retry_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande Shopify")
        self.db.add(self.link)
        self.db.flush()
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch("backend.services.shopify_order_sync_service.time.sleep")
    @patch("backend.services.shopify_order_sync_service.mark_order_as_paid")
    def test_sync_order_paid_recovers_from_one_transient_failure(self, mock_mark_paid, mock_sleep):
        suffix = id(self)
        order_payment = ShopifyOrderPayment(
            shop_domain=self.shop, shopify_order_id=f"ord_retry_{suffix}", shopify_order_gid=f"gid://shopify/Order/retry{suffix}",
            link_id=self.link.id, merchant_id=self.owner.id,
        )
        self.db.add(order_payment)
        self.db.commit()

        calls = {"count": 0}

        async def flaky(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                raise ShopifyRateLimitError(200, "throttled")
            return {"id": "gid://shopify/Order/1"}

        mock_mark_paid.side_effect = flaky

        sync_order_paid_with_shopify(self.db, self.link, "xepay-ref-retry-1")

        self.db.refresh(order_payment)
        self.assertEqual(calls["count"], 2)
        self.assertIsNotNone(order_payment.marked_paid_at)

    @patch("backend.services.shopify_order_sync_service.time.sleep")
    @patch("backend.services.shopify_order_sync_service.complete_draft_order")
    def test_sync_draft_order_paid_recovers_from_one_transient_failure(self, mock_complete, mock_sleep):
        suffix = id(self)
        draft_payment = ShopifyDraftOrderPayment(
            shop_domain=self.shop, draft_order_gid=f"gid://shopify/DraftOrder/retry{suffix}",
            link_id=self.link.id, merchant_id=self.owner.id,
        )
        self.db.add(draft_payment)
        self.db.commit()

        calls = {"count": 0}

        async def flaky(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                raise ShopifyAPIError(503, "temporarily unavailable")
            return {"id": draft_payment.draft_order_gid, "order": {"id": "gid://shopify/Order/1"}}

        mock_complete.side_effect = flaky

        sync_draft_order_paid_with_shopify(self.db, self.link, "xepay-ref-retry-2")

        self.db.refresh(draft_payment)
        self.assertEqual(calls["count"], 2)
        self.assertIsNotNone(draft_payment.completed_at)


if __name__ == "__main__":
    unittest.main()
