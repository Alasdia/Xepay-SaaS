"""Outil get_shopify_status d'Alhu : état réel de l'intégration Shopify du
marchand + étapes de mise en route.

Alhu n'avait AUCUN moyen de répondre à "ma boutique est-elle connectée" ou
"comment je branche Shopify" : le mécanisme vit dans le backend (hors du
périmètre de list_product_files/read_product_file, limité à frontend/), et
l'instruction côté frontend est au caractère ~144 000 d'un parametres.js de
~199 000, donc au-delà de _PRODUCT_READ_MAX_CHARS (40 000) - lecture
tronquée silencieusement. D'où un outil dédié qui sert ces étapes
directement.

Mêmes conventions que test_alhu_llc_details.py (SQLite mémoire,
WorkspaceUser réels, aucun appel réseau).
"""
import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import (
    Link,
    ShopifyOrderPayment,
    ShopifyShop,
    UserDB,
    WorkspaceUser,
)
from backend.services import alhu_service
from backend.services.shopify_service import SHOPIFY_MANUAL_GATEWAY_NAME

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

_NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def _assert_same_instant(test, actual_iso: str, expected: datetime):
    """SQLite stocke des datetimes NAÏFS : au round-trip, le fuseau posé par
    DateTime(timezone=True) est perdu, donc .isoformat() rend
    "...T10:00:00" ici et "...T10:00:00+00:00" sur Postgres. On compare donc
    l'instant, pas la chaîne brute."""
    parsed = datetime.fromisoformat(actual_iso)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    test.assertEqual(parsed, expected)


class TestGetShopifyStatus(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        for model in (ShopifyOrderPayment, ShopifyShop, Link, WorkspaceUser, UserDB):
            self.db.query(model).delete()
        self.db.commit()

        self.owner = UserDB(email="owner@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.workspace_id = self.owner.id
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.workspace_id, role="owner"))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def _add_shop(self, uninstalled_at=None):
        shop = ShopifyShop(
            shop_domain="ma-boutique.myshopify.com",
            merchant_id=self.workspace_id,
            access_token="chiffre",
            installed_at=_NOW - timedelta(days=3),
            uninstalled_at=uninstalled_at,
        )
        self.db.add(shop)
        self.db.commit()
        return shop

    def _add_order(self, order_id, marked_paid_at=None, refunded_at=None):
        link = Link(user_id=self.workspace_id, amount=10)
        self.db.add(link)
        self.db.flush()
        payment = ShopifyOrderPayment(
            shop_domain="ma-boutique.myshopify.com",
            shopify_order_id=order_id,
            shopify_order_gid=f"gid://shopify/Order/{order_id}",
            link_id=link.id,
            merchant_id=self.workspace_id,
            marked_paid_at=marked_paid_at,
            refunded_at=refunded_at,
        )
        self.db.add(payment)
        self.db.commit()
        return payment

    def _run(self, caller_user_id=None):
        return alhu_service._get_shopify_status(
            self.db, self.workspace_id, caller_user_id or self.owner.id
        )

    def test_no_shop_still_returns_the_setup_steps(self):
        """Le cas le plus utile : le marchand n'a rien branché et demande
        comment faire - Alhu doit pouvoir répondre sans lire aucun fichier."""
        result = self._run()

        self.assertFalse(result["connected"])
        self.assertEqual(result["gateway_name"], SHOPIFY_MANUAL_GATEWAY_NAME)
        self.assertTrue(result["setup_steps"])
        self.assertNotIn("shop_domain", result)

    def test_setup_steps_name_the_real_gateway(self):
        """Le nom vient de la constante, jamais d'une copie en dur - sinon
        le marchand crée une méthode au mauvais nom et rien ne marche."""
        steps = " ".join(self._run()["setup_steps"])

        self.assertIn(SHOPIFY_MANUAL_GATEWAY_NAME, steps)
        self.assertIn("Méthodes de paiement manuelles", steps)

    def test_connected_shop_reports_sync_counts(self):
        self._add_shop()
        self._add_order("1001", marked_paid_at=_NOW - timedelta(hours=5))
        self._add_order("1002", marked_paid_at=_NOW - timedelta(hours=1))
        self._add_order("1003")  # en attente de paiement
        self._add_order("1004", marked_paid_at=_NOW - timedelta(days=1), refunded_at=_NOW)

        result = self._run()

        self.assertTrue(result["connected"])
        self.assertEqual(result["shop_domain"], "ma-boutique.myshopify.com")
        self.assertEqual(result["orders_total"], 4)
        self.assertEqual(result["orders_paid_and_synced"], 3)
        self.assertEqual(result["orders_awaiting_payment"], 1)
        self.assertEqual(result["orders_refunded"], 1)
        _assert_same_instant(self, result["last_paid_order_at"], _NOW - timedelta(hours=1))

    def test_uninstalled_shop_is_not_connected(self):
        """uninstalled_at est le SEUL signal de désinstallation (access_token
        n'est jamais vidé) - la ligne existe encore mais la boutique ne
        synchronise plus."""
        self._add_shop(uninstalled_at=_NOW - timedelta(hours=2))

        result = self._run()

        self.assertFalse(result["connected"])
        _assert_same_instant(self, result["uninstalled_at"], _NOW - timedelta(hours=2))
        self.assertEqual(result["shop_domain"], "ma-boutique.myshopify.com")

    def test_never_exposes_the_access_token(self):
        self._add_shop()

        result = self._run()

        self.assertNotIn("access_token", result)
        self.assertNotIn("chiffre", str(result))

    def test_other_workspace_orders_are_never_counted(self):
        self._add_shop()
        self._add_order("1001", marked_paid_at=_NOW)

        other = UserDB(email="other@example.com", password="x")
        self.db.add(other)
        self.db.flush()
        other_link = Link(user_id=other.id, amount=99)
        self.db.add(other_link)
        self.db.flush()
        self.db.add(ShopifyOrderPayment(
            shop_domain="autre-boutique.myshopify.com",
            shopify_order_id="9999",
            shopify_order_gid="gid://shopify/Order/9999",
            link_id=other_link.id,
            merchant_id=other.id,
            marked_paid_at=_NOW,
        ))
        self.db.commit()

        result = self._run()

        self.assertEqual(result["orders_total"], 1)

    def test_member_without_the_capability_gets_nothing(self):
        self._add_shop()
        reader = UserDB(email="reader@example.com", password="x")
        self.db.add(reader)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=reader.id, workspace_id=self.workspace_id, role="lecteur"))
        self.db.commit()

        result = self._run(caller_user_id=reader.id)

        self.assertIn("error", result)
        self.assertNotIn("shop_domain", result)


class TestShopifyStatusToolWiring(unittest.TestCase):
    def test_tool_is_gated_by_the_shopify_integration_capability(self):
        gated = {
            tool_def["name"]: capability
            for tool_def, capability in alhu_service._CAPABILITY_GATED_TOOLS
        }
        self.assertEqual(gated.get("get_shopify_status"), "manage_shopify_integration")
        self.assertNotIn("get_shopify_status", [t["name"] for t in alhu_service._BASE_TOOLS])

    def test_tool_has_a_status_label(self):
        self.assertIn("get_shopify_status", alhu_service._TOOL_STATUS_LABELS)


if __name__ == "__main__":
    unittest.main()
