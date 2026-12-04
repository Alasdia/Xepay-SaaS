"""Gardes du handler orders/create - le point d'entrée de TOUT l'argent
qui passe par Shopify, et le seul qui n'avait quasiment aucun test
(seul test_notifications.py le touchait, et uniquement pour vérifier
qu'une notification est créée).

Trois corrections couvertes ici :

1. `uninstalled_at` n'était pas filtré : une boutique désinstallée
   continuait de générer des liens de paiement et d'envoyer des emails à
   ses clients, alors que son access_token est révoqué côté Shopify.

2. La passerelle était comparée EXACTEMENT au nom attendu : un marchand
   ayant nommé sa méthode manuelle "Paiement Xepay" ou "Xepay (carte)"
   voyait ses commandes ignorées SILENCIEUSEMENT - aucun lien créé,
   aucune erreur, client sans moyen de payer.

3. Une commande en attente dont aucune passerelle ne correspond est
   désormais logguée avec les noms réellement reçus : une hypothèse sur
   un format externe ne se valide pas par un test, seulement par ce que
   la prod renvoie.

Les gardes déjà présentes (HMAC, domaine, JSON, id manquant) sont aussi
vérifiées ici : elles étaient correctes en code mais rien n'aurait
attrapé une régression.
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

from backend.database import Base
from backend.models import ShopifyShop, UserDB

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
    from backend.routes.webhook import shopify as shopify_webhook
finally:
    _database.engine.connect = _real_engine_connect

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

SHOP = "ma-boutique.myshopify.com"


def _order(gateways, financial_status="pending", order_id=1001):
    return {
        "id": order_id,
        "name": f"#{order_id}",
        "total_price": "70.00",
        "currency": "USD",
        "financial_status": financial_status,
        "payment_gateway_names": gateways,
    }


class _Base(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(shopify_webhook.router)
        self.client = TestClient(app)

        self.db = TestingSessionLocal()
        self.db.query(ShopifyShop).delete()
        self.db.query(UserDB).delete()
        self.db.commit()

        self.owner = UserDB(email="marchand@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.merchant_id = self.owner.id
        self.db.commit()

        # Toutes les sessions ouvertes par le handler pointent sur la base
        # de test (il appelle SessionLocal() directement, pas Depends).
        self._session_patch = patch.object(shopify_webhook, "SessionLocal", TestingSessionLocal)
        self._session_patch.start()
        self.addCleanup(self._session_patch.stop)

        # Signature Shopify considérée valide : ce qu'on teste ici, ce sont
        # les gardes métier en aval (un test dédié couvre le rejet HMAC).
        self._sig_patch = patch.object(shopify_webhook, "verify_webhook_signature", return_value=True)
        self._sig_patch.start()
        self.addCleanup(self._sig_patch.stop)

        self.addCleanup(self.db.close)

    def _add_shop(self, uninstalled_at=None, merchant_id=...):
        shop = ShopifyShop(
            shop_domain=SHOP,
            merchant_id=self.merchant_id if merchant_id is ... else merchant_id,
            access_token="chiffre",
            uninstalled_at=uninstalled_at,
        )
        self.db.add(shop)
        self.db.commit()
        return shop

    def _post(self, order, shop=SHOP):
        headers = {"X-Shopify-Hmac-Sha256": "peu-importe"}
        if shop:
            headers["X-Shopify-Shop-Domain"] = shop
        return self.client.post(
            "/webhook/shopify/orders-create",
            headers=headers,
            content=json.dumps(order),
        )


class TestUninstalledShopIsIgnored(_Base):
    def test_uninstalled_shop_never_gets_a_payment_link(self):
        """Régression : sans le filtre uninstalled_at, une boutique
        désinstallée générait encore des liens et des emails."""
        self._add_shop(uninstalled_at=datetime(2026, 12, 1, tzinfo=timezone.utc))

        with patch.object(shopify_webhook, "create_notification") as mock_notif:
            response = self._post(_order(["Xepay"]))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json().get("ignored"))
        # Pas de notification non plus : la boutique ne doit plus avoir
        # aucun contact avec Xepay, à aucun niveau.
        mock_notif.assert_not_called()

    def test_connected_shop_is_still_served(self):
        """Contrôle négatif : le filtre ne doit pas bloquer une boutique
        normalement connectée."""
        self._add_shop()

        with patch.object(shopify_webhook, "create_notification") as mock_notif:
            response = self._post(_order(["Xepay"]))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json().get("ignored", False))
        mock_notif.assert_called_once()


class TestGatewayMatching(_Base):
    """La comparaison est désormais une INCLUSION insensible à la casse."""

    def setUp(self):
        super().setUp()
        self._add_shop()

    def _is_matched(self, gateways):
        with patch.object(shopify_webhook, "create_notification"):
            response = self._post(_order(gateways))
        self.assertEqual(response.status_code, 200)
        return not response.json().get("ignored", False)

    def test_exact_name_matches(self):
        self.assertTrue(self._is_matched(["Xepay"]))

    def test_case_insensitive(self):
        self.assertTrue(self._is_matched(["XEPAY"]))

    def test_merchant_named_it_slightly_differently(self):
        """Le cas qui échouait silencieusement avant ce correctif."""
        self.assertTrue(self._is_matched(["Paiement Xepay"]))
        self.assertTrue(self._is_matched(["Xepay (carte)"]))

    def test_another_manual_method_is_not_matched(self):
        self.assertFalse(self._is_matched(["Cash on Delivery (COD)"]))
        self.assertFalse(self._is_matched(["shopify_payments"]))

    def test_matches_when_mixed_with_other_gateways(self):
        self.assertTrue(self._is_matched(["authorize_net", "Xepay"]))

    def test_already_paid_order_is_ignored(self):
        with patch.object(shopify_webhook, "create_notification"):
            response = self._post(_order(["Xepay"], financial_status="paid"))
        self.assertTrue(response.json().get("ignored"))


class TestUnmatchedPendingOrderIsLogged(_Base):
    def test_pending_order_with_unknown_gateway_logs_the_received_names(self):
        """L'échec doit cesser d'être silencieux : c'est le seul moyen de
        découvrir qu'un marchand a mal nommé sa méthode de paiement."""
        self._add_shop()

        with patch.object(shopify_webhook, "create_notification"), \
             patch.object(shopify_webhook.logger, "warning") as mock_warn:
            self._post(_order(["Virement bancaire"]))

        self.assertTrue(mock_warn.called)
        logged = " ".join(str(a) for a in mock_warn.call_args.args)
        self.assertIn("Virement bancaire", logged + str(mock_warn.call_args.args))

    def test_already_paid_order_is_not_logged_as_suspicious(self):
        """Une commande déjà payée ailleurs est le cas NORMAL (Shopify
        livre ce webhook pour toutes les commandes) - la logguer noierait
        le signal utile."""
        self._add_shop()

        with patch.object(shopify_webhook, "create_notification"), \
             patch.object(shopify_webhook.logger, "warning") as mock_warn:
            self._post(_order(["shopify_payments"], financial_status="paid"))

        mock_warn.assert_not_called()


class TestRequestGuards(_Base):
    """Gardes déjà correctes en code, mais que rien ne protégeait d'une
    régression."""

    def test_invalid_hmac_is_rejected(self):
        self._sig_patch.stop()
        with patch.object(shopify_webhook, "verify_webhook_signature", return_value=False):
            response = self._post(_order(["Xepay"]))
        self._sig_patch.start()
        self.assertEqual(response.status_code, 401)

    def test_missing_shop_domain_header_is_rejected(self):
        self.assertEqual(self._post(_order(["Xepay"]), shop=None).status_code, 400)

    def test_invalid_shop_domain_is_rejected(self):
        self.assertEqual(self._post(_order(["Xepay"]), shop="evil.example.com").status_code, 400)

    def test_order_without_id_is_rejected(self):
        order = _order(["Xepay"])
        del order["id"]
        self.assertEqual(self._post(order).status_code, 400)


if __name__ == "__main__":
    unittest.main()
