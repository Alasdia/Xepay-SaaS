"""Rattrapage des commandes Shopify restées désynchronisées (ajouté le
2026-11-28, après constat que ni le retry avec backoff (services/
shopify_order_sync_service.py::_run_shopify_call_with_retries) ni rien
d'autre ne couvraient un token révoqué au moment du paiement ou une
panne Shopify plus longue que les ~70s de patience du retry) :

1. reconcile_unsynced_shopify_payments (services/
   shopify_order_sync_service.py) - rattrape toutes les lignes
   ShopifyOrderPayment/ShopifyDraftOrderPayment non synchronisées d'une
   boutique, en réutilisant sync_order_paid_with_shopify/
   sync_draft_order_paid_with_shopify (donc leur propre retry).
2. POST /shopify/resync (routes/shopify.py) - bouton "Réessayer la
   synchronisation" (Commerce > Shopify), appelle la même fonction.
3. Appelée aussi best-effort depuis shopify_callback (NON testée ici -
   ce callback OAuth n'a aucun harness pytest existant, vérifié
   uniquement par simulation manuelle, voir routes/shopify.py).

Même conventions SQLite mémoire + patch de SessionLocal là où elle est
IMPORTÉE que les autres fichiers de ce dossier - aucun appel réel à
Shopify (mark_order_as_paid/complete_draft_order mockés)."""
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.auth import get_current_user
from backend.models import Link, Payment, ShopifyDraftOrderPayment, ShopifyOrderPayment, ShopifyShop, UserDB, WorkspaceUser
from backend.security import encrypt_secret
from backend.services.shopify_order_sync_service import reconcile_unsynced_shopify_payments

import backend.database as _database


class _NullConnection:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *args, **kwargs):
        return None


_real_engine_connect = _database.engine.connect
_database.engine.connect = lambda *a, **kw: _NullConnection()
try:
    from backend.routes.shopify import router as shopify_router
finally:
    _database.engine.connect = _real_engine_connect

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

_active_user_id = {"value": None}


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def override_get_current_user():
    db = TestingSessionLocal()
    user = db.query(UserDB).filter(UserDB.id == _active_user_id["value"]).first()
    db.close()
    return user


def build_app():
    app = FastAPI()
    app.include_router(shopify_router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


class ReconcileUnsyncedShopifyPaymentsTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"reconcile-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.shop = f"reconcile-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))

        # Commande A (flux classique) - PAYÉE côté Xepay (Payment "paid")
        # mais jamais synchronisée côté Shopify (marked_paid_at vide) -
        # celle qu'on doit rattraper.
        self.order_link = Link(id=f"lk_order_{suffix}", token=f"tok_order_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande A")
        self.db.add(self.order_link)
        self.db.flush()
        self.db.add(Payment(id=f"py_order_{suffix}", user_id=self.owner.id, link_id=self.order_link.id, amount=10, status="paid", stripe_payment_intent_id=f"pi_order_{suffix}"))
        self.order_payment = ShopifyOrderPayment(
            shop_domain=self.shop, shopify_order_id=f"ord_{suffix}", shopify_order_gid=f"gid://shopify/Order/{suffix}",
            link_id=self.order_link.id, merchant_id=self.owner.id,
        )
        self.db.add(self.order_payment)

        # Commande B (draft order Xepay) - même situation.
        self.draft_link = Link(id=f"lk_draft_{suffix}", token=f"tok_draft_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande B")
        self.db.add(self.draft_link)
        self.db.flush()
        self.db.add(Payment(id=f"py_draft_{suffix}", user_id=self.owner.id, link_id=self.draft_link.id, amount=20, status="paid", stripe_payment_intent_id=f"pi_draft_{suffix}"))
        self.draft_payment = ShopifyDraftOrderPayment(
            shop_domain=self.shop, draft_order_gid=f"gid://shopify/DraftOrder/{suffix}",
            link_id=self.draft_link.id, merchant_id=self.owner.id,
        )
        self.db.add(self.draft_payment)

        # Commande C - Link existe, JAMAIS payée côté Xepay (aucun
        # Payment "paid") - ne doit JAMAIS être "rattrapée" (elle n'est
        # simplement pas encore payée, ce n'est pas un échec à corriger).
        self.unpaid_link = Link(id=f"lk_unpaid_{suffix}", token=f"tok_unpaid_{suffix}", user_id=self.owner.id, email=self.owner.email, name="Commande C")
        self.db.add(self.unpaid_link)
        self.db.flush()
        self.unpaid_order_payment = ShopifyOrderPayment(
            shop_domain=self.shop, shopify_order_id=f"ord_unpaid_{suffix}", shopify_order_gid=f"gid://shopify/Order/unpaid{suffix}",
            link_id=self.unpaid_link.id, merchant_id=self.owner.id,
        )
        self.db.add(self.unpaid_order_payment)

        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch("backend.services.shopify_order_sync_service.complete_draft_order")
    @patch("backend.services.shopify_order_sync_service.mark_order_as_paid")
    def test_reconciles_both_order_types_and_skips_unpaid(self, mock_mark_paid, mock_complete):
        async def _mark_paid(*a, **kw):
            return {"id": "x"}

        async def _complete(*a, **kw):
            return {"id": "x", "order": {"id": "y"}}

        mock_mark_paid.side_effect = _mark_paid
        mock_complete.side_effect = _complete

        result = reconcile_unsynced_shopify_payments(self.db, self.shop)

        self.assertEqual(result["orders_synced"], 1)
        self.assertEqual(result["orders_still_failing"], 0)
        self.assertEqual(result["draft_orders_synced"], 1)
        self.assertEqual(result["draft_orders_still_failing"], 0)

        self.db.refresh(self.order_payment)
        self.db.refresh(self.draft_payment)
        self.db.refresh(self.unpaid_order_payment)
        self.assertIsNotNone(self.order_payment.marked_paid_at)
        self.assertIsNotNone(self.draft_payment.completed_at)
        self.assertIsNone(self.unpaid_order_payment.marked_paid_at)
        # Commande C jamais appelée (aucun Payment "paid") - un seul
        # appel réel pour mark_order_as_paid, celui de la commande A.
        mock_mark_paid.assert_called_once()

    @patch("backend.services.shopify_order_sync_service.complete_draft_order")
    @patch("backend.services.shopify_order_sync_service.mark_order_as_paid")
    def test_still_failing_counted_when_shopify_rejects_permanently(self, mock_mark_paid, mock_complete):
        from backend.services.shopify_service import ShopifyScopeError

        async def _always_denied(*a, **kw):
            raise ShopifyScopeError(200, "ACCESS_DENIED")

        mock_mark_paid.side_effect = _always_denied
        mock_complete.side_effect = _always_denied

        result = reconcile_unsynced_shopify_payments(self.db, self.shop)

        self.assertEqual(result["orders_synced"], 0)
        self.assertEqual(result["orders_still_failing"], 1)
        self.assertEqual(result["draft_orders_synced"], 0)
        self.assertEqual(result["draft_orders_still_failing"], 1)


class ResyncShopifyPaymentsRouteTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"resync-route-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.workspace_id = self.owner.id
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.workspace_id, role="owner"))
        self.shop = f"resync-route-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))
        self.db.commit()
        _active_user_id["value"] = self.owner.id
        self.app = build_app()
        self.client = TestClient(self.app)

    def tearDown(self):
        self.db.close()

    def test_no_connected_shop_returns_404(self):
        self.db.query(ShopifyShop).delete()
        self.db.commit()
        res = self.client.post("/shopify/resync", headers={"X-Workspace-Id": self.workspace_id})
        self.assertEqual(res.status_code, 404)

    def test_returns_summary_with_nothing_to_sync(self):
        res = self.client.post("/shopify/resync", headers={"X-Workspace-Id": self.workspace_id})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["shop_domain"], self.shop)
        self.assertEqual(body["orders_synced"], 0)
        self.assertEqual(body["draft_orders_synced"], 0)


if __name__ == "__main__":
    unittest.main()
