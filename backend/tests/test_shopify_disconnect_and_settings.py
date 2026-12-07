"""Déconnexion d'une boutique Shopify et modification de ses réglages.

Deux trous comblés ici (demande du 2026-12-07) :

1. DÉCONNEXION - une fois connectée, une boutique ne pouvait PLUS être
   déconnectée depuis Xepay. Seul le webhook app/uninstalled (donc une
   désinstallation faite depuis l'admin Shopify) posait uninstalled_at.
   Le marchand n'avait aucun moyen d'arrêter l'encaissement depuis son
   dashboard.

2. RÉGLAGES - le nom de la méthode de paiement manuelle attendue au
   checkout était une constante GLOBALE à toute la plateforme
   (SHOPIFY_MANUAL_GATEWAY_NAME, "Xepay"). Un marchand ayant nommé la
   sienne autrement ("Mobile Money", "Paiement en ligne"...) voyait ses
   commandes ignorées SILENCIEUSEMENT : aucun lien créé, aucune erreur,
   client sans moyen de payer. Il est désormais configurable PAR
   BOUTIQUE (ShopifyShop.manual_gateway_name).

Les couplages qui comptent vraiment, testés ici :

- uninstalled_at suffit-il réellement à couper le flux ? Le test ne se
  contente pas de lire la colonne : il rejoue le webhook orders/create
  après déconnexion et vérifie qu'AUCUN lien n'est créé.
- access_token ne doit JAMAIS être vidé (contrainte explicite du modèle,
  "la colonne access_token ne doit jamais être vide").
- La déconnexion refuse (409) de laisser des commandes payées sur Xepay
  non synchronisées sur Shopify, sauf force explicite - sinon elles
  restent affichées impayées sur la boutique, définitivement.
- Shopify injoignable ne doit pas empêcher la déconnexion côté Xepay.
- Le nom par boutique doit être réellement respecté par le handler, et
  deux boutiques doivent pouvoir en avoir deux différents en même temps
  (c'est précisément ce qui était impossible avant).
"""
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.auth import get_current_user
from backend.database import Base, get_db
from backend.models import (
    Link,
    Payment,
    ShopifyOrderPayment,
    ShopifyShop,
    UserDB,
    WorkspaceUser,
    generate_prefixed_id,
)
from backend.security import encrypt_secret
from backend.services.shopify_service import SHOPIFY_MANUAL_GATEWAY_NAME, ShopifyAPIError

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
    from backend.routes.webhook import shopify as shopify_webhook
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
    app.include_router(shopify_webhook.router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


class _Base(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"shopify-cfg-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.workspace_id = self.owner.id
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.workspace_id, role="owner"))
        self.shop = f"cfg-{suffix}.myshopify.com"
        self.shop_row = ShopifyShop(
            shop_domain=self.shop,
            merchant_id=self.owner.id,
            access_token=encrypt_secret("shpat_fake"),
        )
        self.db.add(self.shop_row)
        self.db.commit()

        _active_user_id["value"] = self.owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.workspace_id}

        # Les handlers webhook ouvrent leur propre session via SessionLocal().
        self._session_patch = patch.object(shopify_webhook, "SessionLocal", TestingSessionLocal)
        self._session_patch.start()
        self.addCleanup(self._session_patch.stop)
        self._sig_patch = patch.object(shopify_webhook, "verify_webhook_signature", return_value=True)
        self._sig_patch.start()
        self.addCleanup(self._sig_patch.stop)

        self.addCleanup(self.db.close)

    def _post_order(self, gateways, order_id=9001, financial_status="pending"):
        """Rejoue le webhook orders/create - seul moyen de prouver ce qui
        se passe RÉELLEMENT en bout de chaîne (lien créé ou non)."""
        return self.client.post(
            "/webhook/shopify/orders-create",
            headers={"X-Shopify-Hmac-Sha256": "peu-importe", "X-Shopify-Shop-Domain": self.shop},
            content=json.dumps({
                "id": order_id,
                "name": f"#{order_id}",
                "total_price": "70.00",
                "currency": "USD",
                "financial_status": financial_status,
                "payment_gateway_names": gateways,
            }),
        )

    def _add_unsynced_paid_order(self):
        """Commande payée côté Xepay mais PAS encore marquée payée sur
        Shopify - même critère que count_unsynced_paid_orders."""
        link = Link(id=generate_prefixed_id("lk"), user_id=self.workspace_id, amount=70)
        self.db.add(link)
        self.db.flush()
        self.db.add(Payment(
            user_id=self.workspace_id, link_id=link.id,
            amount=70, currency="USD", status="paid",
        ))
        self.db.add(ShopifyOrderPayment(
            shop_domain=self.shop,
            shopify_order_id="7001",
            shopify_order_gid="gid://shopify/Order/7001",
            link_id=link.id,
            merchant_id=self.workspace_id,
            marked_paid_at=None,
        ))
        self.db.commit()

    def _reload_shop(self):
        self.db.expire_all()
        return self.db.query(ShopifyShop).filter(ShopifyShop.shop_domain == self.shop).first()


class TestDisconnect(_Base):
    def test_disconnect_marks_uninstalled_without_ever_clearing_the_token(self):
        with patch.object(shopify_webhook, "create_notification"), \
             patch("backend.routes.shopify.delete_xepay_webhooks", return_value=[]) as mock_delete:
            res = self.client.post("/shopify/disconnect", headers=self.headers, json={})

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["disconnected"])
        self.assertTrue(body["webhooks_removed"])

        shop = self._reload_shop()
        self.assertIsNotNone(shop.uninstalled_at)
        # access_token NOT NULL est une contrainte explicite du modèle :
        # la déconnexion le laisse tel quel, simplement inutilisé.
        self.assertTrue(shop.access_token)
        mock_delete.assert_called_once()

    def test_disconnect_actually_stops_orders_from_creating_links(self):
        """La preuve en bout de chaîne : il ne suffit pas que la colonne
        soit posée, le flux doit réellement être coupé."""
        with patch.object(shopify_webhook, "create_notification"), \
             patch("backend.routes.shopify.delete_xepay_webhooks", return_value=[]):
            self.client.post("/shopify/disconnect", headers=self.headers, json={})

        with patch.object(shopify_webhook, "create_notification") as mock_notif:
            res = self._post_order([SHOPIFY_MANUAL_GATEWAY_NAME], order_id=9101)

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get("ignored"))
        mock_notif.assert_not_called()
        self.assertEqual(
            self.db.query(ShopifyOrderPayment).filter(ShopifyOrderPayment.shopify_order_id == "9101").count(),
            0,
        )

    def test_status_reports_not_connected_after_disconnect(self):
        with patch("backend.routes.shopify.delete_xepay_webhooks", return_value=[]):
            self.client.post("/shopify/disconnect", headers=self.headers, json={})

        res = self.client.get("/shopify/status", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["connected"])

    def test_unsynced_paid_orders_block_the_disconnect(self):
        """Déconnecter maintenant rendrait la synchronisation impossible :
        des commandes payées resteraient affichées impayées sur la
        boutique, définitivement."""
        self._add_unsynced_paid_order()

        with patch("backend.routes.shopify.delete_xepay_webhooks", return_value=[]) as mock_delete:
            res = self.client.post("/shopify/disconnect", headers=self.headers, json={})

        self.assertEqual(res.status_code, 409)
        self.assertIn("synchronis", res.json()["detail"].lower())
        # Rien ne doit avoir été entamé : ni webhooks retirés, ni colonne posée.
        mock_delete.assert_not_called()
        self.assertIsNone(self._reload_shop().uninstalled_at)

    def test_force_overrides_the_unsynced_guard(self):
        self._add_unsynced_paid_order()

        with patch("backend.routes.shopify.delete_xepay_webhooks", return_value=[]):
            res = self.client.post("/shopify/disconnect", headers=self.headers, json={"force": True})

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["unsynced_orders_at_disconnect"], 1)
        self.assertIsNotNone(self._reload_shop().uninstalled_at)

    def test_shopify_being_unreachable_never_blocks_the_disconnect(self):
        """Un token déjà révoqué ou Shopify en panne ne doit pas laisser le
        marchand prisonnier d'une intégration qu'il veut couper."""
        with patch("backend.routes.shopify.delete_xepay_webhooks", side_effect=ShopifyAPIError(500, "panne")):
            res = self.client.post("/shopify/disconnect", headers=self.headers, json={})

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["disconnected"])
        self.assertFalse(body["webhooks_removed"])
        self.assertTrue(body["failed_topics"])
        self.assertIsNotNone(self._reload_shop().uninstalled_at)

    def test_partial_webhook_removal_is_reported_not_hidden(self):
        with patch("backend.routes.shopify.delete_xepay_webhooks", return_value=["REFUNDS_CREATE"]):
            res = self.client.post("/shopify/disconnect", headers=self.headers, json={})

        body = res.json()
        self.assertFalse(body["webhooks_removed"])
        self.assertEqual(body["failed_topics"], ["REFUNDS_CREATE"])

    def test_disconnect_without_a_connected_shop_is_404(self):
        self.shop_row.uninstalled_at = datetime.now(timezone.utc)
        self.db.commit()

        res = self.client.post("/shopify/disconnect", headers=self.headers, json={})
        self.assertEqual(res.status_code, 404)


class TestGatewayNameSetting(_Base):
    def test_status_exposes_the_platform_default_when_nothing_is_configured(self):
        res = self.client.get("/shopify/status", headers=self.headers)
        body = res.json()
        self.assertEqual(body["manual_gateway_name"], SHOPIFY_MANUAL_GATEWAY_NAME)
        self.assertTrue(body["manual_gateway_name_is_default"])

    def test_patch_stores_a_shop_specific_name(self):
        res = self.client.patch(
            "/shopify/settings", headers=self.headers,
            json={"manual_gateway_name": "Mobile Money"},
        )

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["manual_gateway_name"], "Mobile Money")
        self.assertFalse(res.json()["manual_gateway_name_is_default"])
        self.assertEqual(self._reload_shop().manual_gateway_name, "Mobile Money")

    def test_empty_string_reverts_to_the_platform_default(self):
        self.shop_row.manual_gateway_name = "Mobile Money"
        self.db.commit()

        res = self.client.patch("/shopify/settings", headers=self.headers, json={"manual_gateway_name": "  "})

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["manual_gateway_name"], SHOPIFY_MANUAL_GATEWAY_NAME)
        self.assertTrue(res.json()["manual_gateway_name_is_default"])
        # NULL en base, PAS une chaîne vide : une cible vide ferait ignorer
        # TOUTES les commandes de la boutique (_uses_xepay_gateway).
        self.assertIsNone(self._reload_shop().manual_gateway_name)

    def test_omitting_the_field_leaves_it_unchanged(self):
        self.shop_row.manual_gateway_name = "Mobile Money"
        self.db.commit()

        res = self.client.patch("/shopify/settings", headers=self.headers, json={})

        self.assertEqual(res.status_code, 200)
        self.assertEqual(self._reload_shop().manual_gateway_name, "Mobile Money")

    def test_settings_without_a_connected_shop_is_404(self):
        self.shop_row.uninstalled_at = datetime.now(timezone.utc)
        self.db.commit()

        res = self.client.patch("/shopify/settings", headers=self.headers, json={"manual_gateway_name": "X"})
        self.assertEqual(res.status_code, 404)


class TestGatewayNameIsHonouredByTheWebhook(_Base):
    """Le cœur de la fonctionnalité : le réglage doit changer ce que le
    handler orders/create accepte RÉELLEMENT, pas seulement ce que
    l'API renvoie."""

    def _is_matched(self, gateways, order_id):
        with patch.object(shopify_webhook, "create_notification"):
            res = self._post_order(gateways, order_id=order_id)
        self.assertEqual(res.status_code, 200)
        return not res.json().get("ignored", False)

    def test_a_custom_name_makes_its_orders_accepted(self):
        """Le cas qui échouait silencieusement : la méthode du marchand
        s'appelle "Mobile Money", rien ne contient "Xepay"."""
        self.assertFalse(self._is_matched(["Mobile Money"], 9201))

        self.client.patch("/shopify/settings", headers=self.headers, json={"manual_gateway_name": "Mobile Money"})

        self.assertTrue(self._is_matched(["Mobile Money"], 9202))

    def test_a_custom_name_stops_matching_the_platform_default(self):
        """Contrôle négatif : le réglage REMPLACE la cible, il ne s'y
        ajoute pas - sinon il n'isolerait rien."""
        self.client.patch("/shopify/settings", headers=self.headers, json={"manual_gateway_name": "Mobile Money"})

        self.assertFalse(self._is_matched([SHOPIFY_MANUAL_GATEWAY_NAME], 9203))

    def test_matching_stays_case_insensitive_and_partial(self):
        """Le réglage ne doit pas régresser la correspondance par
        inclusion insensible à la casse (PR #221)."""
        self.client.patch("/shopify/settings", headers=self.headers, json={"manual_gateway_name": "Mobile Money"})

        self.assertTrue(self._is_matched(["Paiement MOBILE MONEY (UEMOA)"], 9204))

    def test_two_shops_can_use_two_different_names_at_once(self):
        """Exactement ce qui était impossible avec une constante globale."""
        other_owner = UserDB(email=f"other-{id(self)}@example.com", password="x")
        self.db.add(other_owner)
        self.db.flush()
        other_shop = f"other-{id(self)}.myshopify.com"
        self.db.add(ShopifyShop(
            shop_domain=other_shop, merchant_id=other_owner.id,
            access_token=encrypt_secret("shpat_fake2"), manual_gateway_name="Wave",
        ))
        self.client.patch("/shopify/settings", headers=self.headers, json={"manual_gateway_name": "Mobile Money"})
        self.db.commit()

        resolved_here = shopify_webhook._resolve_shop_gateway_name(self.db, self.shop)
        resolved_other = shopify_webhook._resolve_shop_gateway_name(self.db, other_shop)

        self.assertEqual(resolved_here, "Mobile Money")
        self.assertEqual(resolved_other, "Wave")

    def test_an_uninstalled_shop_falls_back_to_the_default(self):
        """La valeur ne sert alors qu'au message de log - le handler
        rejette déjà la boutique sur uninstalled_at."""
        self.shop_row.manual_gateway_name = "Mobile Money"
        self.shop_row.uninstalled_at = datetime.now(timezone.utc)
        self.db.commit()

        self.assertEqual(
            shopify_webhook._resolve_shop_gateway_name(self.db, self.shop),
            SHOPIFY_MANUAL_GATEWAY_NAME,
        )


if __name__ == "__main__":
    unittest.main()
