"""POST /shopify/readiness/fix-webhook (routes/shopify.py) - CORRIGÉ le
2026-11-28, demande explicite ("je ne vois pas l'intérêt" d'exiger une
reconnexion OAuth complète juste pour enregistrer un nouveau topic
webhook qui ne requiert pas de nouveau scope, ex. REFUNDS_CREATE) :
réenregistre désormais TOUS les topics webhook connus avec le token
déjà en base, jamais seulement orders/create comme avant - sans jamais
exiger de reconnexion pour un topic qui n'a pas besoin d'un nouveau
scope.

Mocke les 11 fonctions register_* (importées dans routes/shopify.py) -
aucun appel réel à Shopify, même conventions SQLite mémoire que le
reste de ce dossier."""
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.auth import get_current_user
from backend.models import ShopifyShop, UserDB, WorkspaceUser
from backend.security import encrypt_secret
from backend.services.shopify_service import ShopifyAPIError, ShopifyScopeError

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

REGISTER_FUNCTION_NAMES = [
    "register_order_webhook",
    "register_app_uninstalled_webhook",
    "register_product_created_webhook",
    "register_customer_created_webhook",
    "register_product_updated_webhook",
    "register_product_deleted_webhook",
    "register_customer_updated_webhook",
    "register_customer_deleted_webhook",
    "register_order_updated_webhook",
    "register_order_deleted_webhook",
    "register_refund_created_webhook",
]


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


class ShopifyFixWebhookRouteTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"fixwebhook-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.workspace_id = self.owner.id
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.workspace_id, role="owner"))
        self.shop = f"fixwebhook-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake")))
        self.db.commit()
        _active_user_id["value"] = self.owner.id
        self.app = build_app()
        self.client = TestClient(self.app)

    def tearDown(self):
        self.db.close()

    def _patch_all_registrations(self, side_effects: dict | None = None):
        """Patche les 11 fonctions register_* dans le namespace
        routes/shopify.py (là où elles sont importées, jamais à leur
        origine shopify_service.py) - side_effects : {nom: exception}
        pour celles qui doivent échouer, les autres réussissent (pas
        d'exception, retour None comme les vraies fonctions)."""
        patchers = []
        mocks = {}
        for name in REGISTER_FUNCTION_NAMES:
            mock_fn = AsyncMock()
            if side_effects and name in side_effects:
                mock_fn.side_effect = side_effects[name]
            patcher = patch(f"backend.routes.shopify.{name}", mock_fn)
            patcher.start()
            patchers.append(patcher)
            mocks[name] = mock_fn
        self.addCleanup(lambda: [p.stop() for p in patchers])
        return mocks

    def test_registers_all_known_webhook_topics(self):
        mocks = self._patch_all_registrations()
        res = self.client.post("/shopify/readiness/fix-webhook", headers={"X-Workspace-Id": self.workspace_id})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["failed_topics"], [])
        for name, mock_fn in mocks.items():
            mock_fn.assert_called_once()

    def test_one_topic_failing_does_not_block_the_others(self):
        mocks = self._patch_all_registrations(side_effects={"register_refund_created_webhook": ShopifyScopeError(200, "ACCESS_DENIED")})
        res = self.client.post("/shopify/readiness/fix-webhook", headers={"X-Workspace-Id": self.workspace_id})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["failed_topics"], ["refunds/create"])
        # Les 10 autres topics ont quand même été tentés, malgré
        # l'échec de celui-ci.
        for name, mock_fn in mocks.items():
            if name != "register_refund_created_webhook":
                mock_fn.assert_called_once()

    def test_generic_shopify_api_error_is_also_isolated_per_topic(self):
        mocks = self._patch_all_registrations(side_effects={"register_order_updated_webhook": ShopifyAPIError(502, "boom")})
        res = self.client.post("/shopify/readiness/fix-webhook", headers={"X-Workspace-Id": self.workspace_id})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["failed_topics"], ["orders/updated"])
        mocks["register_refund_created_webhook"].assert_called_once()

    def test_no_connected_shop_returns_404(self):
        self.db.query(ShopifyShop).delete()
        self.db.commit()
        self._patch_all_registrations()
        res = self.client.post("/shopify/readiness/fix-webhook", headers={"X-Workspace-Id": self.workspace_id})
        self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
