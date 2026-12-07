"""Paramétrage complet de la boutique dans GET /shopify/readiness
(demande du 2026-12-07 : "je veux la liste complète de la configuration/
le paramétrage de la boutique dans l'onglet configuration").

Jusqu'ici la route ne demandait à Shopify que 5 champs de boutique (name,
currencyCode, ianaTimezone, myshopifyDomain, shopAddress) et n'en
exposait que des CHECKS interprétés (ok/warning/error). Le marchand ne
pouvait donc pas voir comment sa boutique était réellement réglée.

Précision qui a motivé la forme de ce correctif : il n'y avait AUCUN
"objet brut" filtré côté serveur. GraphQL ne renvoie que les champs
demandés et n'a pas d'équivalent de "SELECT *" - Xepay n'a jamais reçu
plus que ces 5 champs. Exposer le paramétrage complet imposait donc d'en
DEMANDER plus à Shopify, pas de retirer un filtre.

Les deux points que ces tests protègent :

1. L'ISOLATION DES ÉCHECS. get_shop_configuration est une requête
   SÉPARÉE de get_shop_info, volontairement : une seule erreur GraphQL
   (un champ refusé par scope) invalide la requête ENTIÈRE qui la
   contient. Les avoir fusionnées aurait fait tomber les checks devise/
   fuseau/entité juridique - qui fonctionnent aujourd'hui - le jour où un
   champ du paramétrage serait refusé.

2. LES NOMS DE CHAMPS. Un nom de champ inexistant ne renvoie pas une
   valeur vide : il invalide la requête et vide l'onglet. Le test
   ci-dessous interdit explicitement 6 noms qui SONT plausibles mais
   n'existent PAS sur le type Shop (vérifié contre shopify.dev pour
   l'API 2025-01 le 2026-12-07) - ils avaient été proposés de bonne foi
   avant vérification.
"""
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.auth import get_current_user
from backend.database import Base, get_db
from backend.models import ShopifyShop, UserDB, WorkspaceUser
from backend.security import encrypt_secret
from backend.services import shopify_service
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

# Renvoyé par un vrai appel get_shop_configuration (forme conforme aux
# types vérifiés : ShopPlan, CurrencyFormats, Domain, ShopAddress).
FAKE_CONFIGURATION = {
    "name": "Ma Boutique",
    "description": None,
    "email": "owner@example.com",
    "contactEmail": "contact@example.com",
    "url": "https://maboutique.example",
    "myshopifyDomain": "maboutique.myshopify.com",
    "primaryDomain": {"host": "maboutique.example", "url": "https://maboutique.example", "sslEnabled": True},
    "currencyCode": "USD",
    "enabledPresentmentCurrencies": ["USD", "XOF"],
    "currencyFormats": {"moneyFormat": "${{amount}}", "moneyWithCurrencyFormat": "${{amount}} USD"},
    "ianaTimezone": "America/New_York",
    "timezoneAbbreviation": "EST",
    "timezoneOffset": "-05:00",
    "weightUnit": "KILOGRAMS",
    "unitSystem": "METRIC_SYSTEM",
    "taxesIncluded": False,
    "taxShipping": False,
    "setupRequired": False,
    "checkoutApiSupported": True,
    "plan": {"publicDisplayName": "Basic", "shopifyPlus": False, "partnerDevelopment": True},
    "shopAddress": {
        "company": "Alasdia Technologies LLC",
        "address1": "1 Main St", "address2": None,
        "city": "Dover", "province": "Delaware", "provinceCode": "DE",
        "zip": "19901", "country": "United States", "countryCodeV2": "US",
        "phone": "+13025550000",
        "formatted": ["Alasdia Technologies LLC", "1 Main St", "Dover DE 19901", "United States"],
    },
}

# N'existent PAS sur le type Shop en 2025-01, malgré des noms très
# plausibles - vérifiés un par un contre shopify.dev le 2026-12-07.
# billingAddress existe mais est DÉPRÉCIÉ (shopAddress le remplace).
NONEXISTENT_SHOP_FIELDS = [
    "taxSettings",
    "shippingZones",
    "enabledSalesChannels",
    "installedApps",
    "paymentGateways",
    "markets",
    "billingAddress",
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


class _Base(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"cfg-full-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.workspace_id = self.owner.id
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.workspace_id, role="owner"))
        self.shop = f"cfgfull-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(
            shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake"),
        ))
        self.db.commit()

        _active_user_id["value"] = self.owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.workspace_id}
        self.addCleanup(self.db.close)

    def _readiness(self, configuration_side_effect=None, configuration_return=FAKE_CONFIGURATION):
        """Neutralise tous les appels Shopify de la route sauf celui dont
        ce test s'occupe."""
        patches = {
            "is_order_webhook_registered": AsyncMock(return_value=True),
            "get_shop_info": AsyncMock(return_value={
                "currencyCode": "USD",
                "ianaTimezone": "America/New_York",
                "shopAddress": {"company": "Alasdia Technologies LLC", "city": "Dover", "country": "United States"},
            }),
            "list_products": AsyncMock(return_value=[{"id": "gid://shopify/Product/1"}]),
            "list_orders": AsyncMock(return_value=[]),
            "list_customers": AsyncMock(return_value=[]),
        }
        if configuration_side_effect is not None:
            patches["get_shop_configuration"] = AsyncMock(side_effect=configuration_side_effect)
        else:
            patches["get_shop_configuration"] = AsyncMock(return_value=configuration_return)

        with patch.multiple("backend.routes.shopify", **patches):
            return self.client.get("/shopify/readiness", headers=self.headers)


class TestConfigurationIsExposed(_Base):
    def test_readiness_returns_the_full_configuration(self):
        res = self._readiness()

        self.assertEqual(res.status_code, 200)
        config = res.json()["shop_configuration"]
        # Renvoyé tel que Shopify l'a donné, sans réinterprétation : c'est
        # précisément ce qui était demandé.
        self.assertEqual(config, FAKE_CONFIGURATION)

    def test_configuration_carries_settings_absent_from_the_checks(self):
        """Les checks n'ont jamais exposé ces réglages - c'est tout
        l'intérêt du bloc."""
        config = self._readiness().json()["shop_configuration"]

        for field in ["weightUnit", "taxesIncluded", "taxShipping", "setupRequired",
                      "enabledPresentmentCurrencies", "timezoneOffset", "checkoutApiSupported"]:
            self.assertIn(field, config, f"{field} doit être exposé au frontend")
        self.assertEqual(config["plan"]["publicDisplayName"], "Basic")

    def test_checks_are_still_returned_alongside(self):
        """Le paramétrage s'AJOUTE au rapport, il ne le remplace pas."""
        body = self._readiness().json()
        self.assertTrue(body["checks"])
        self.assertIn("status", body)
        self.assertIn("outstanding", body)


class TestFailureIsolation(_Base):
    """La raison d'être d'une requête SÉPARÉE de get_shop_info."""

    def test_a_scope_refusal_on_the_configuration_keeps_every_check(self):
        res = self._readiness(configuration_side_effect=ShopifyScopeError(200, "ACCESS_DENIED"))

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIsNone(body["shop_configuration"])
        # Les checks devise/fuseau/entité viennent de get_shop_info, qui
        # est une requête distincte : ils doivent être intacts.
        keys = {c["key"] for c in body["checks"]}
        self.assertIn("currency", keys)
        self.assertIn("timezone", keys)
        self.assertIn("llc_alignment", keys)
        self.assertNotIn("error", [c["status"] for c in body["checks"] if c["key"] == "currency"])

    def test_a_shopify_outage_on_the_configuration_never_500s(self):
        res = self._readiness(configuration_side_effect=ShopifyAPIError(500, "panne"))

        self.assertEqual(res.status_code, 200)
        self.assertIsNone(res.json()["shop_configuration"])
        self.assertTrue(res.json()["checks"])


class TestQueryOnlyUsesVerifiedFields(unittest.TestCase):
    """Un nom de champ inexistant n'est pas ignoré par Shopify : il
    invalide la requête entière et vide l'onglet. Ce test fige la
    vérification faite contre shopify.dev plutôt que de la refaire de
    mémoire."""

    def _query_source(self):
        import inspect
        return inspect.getsource(shopify_service.get_shop_configuration)

    def test_no_invented_field_names_are_requested(self):
        source = self._query_source()
        # Le docstring les CITE comme contre-exemples : on ne regarde que
        # la requête elle-même, pas la prose autour.
        query_only = source.split('"""', 2)[-1]

        for field in NONEXISTENT_SHOP_FIELDS:
            self.assertNotIn(
                field, query_only,
                f"{field} n'existe pas (ou est déprécié) sur le type Shop en 2025-01 : "
                "demandé dans la requête, il invaliderait TOUTE la requête GraphQL et "
                "viderait l'onglet Configuration. Vérifier sur shopify.dev avant d'ajouter un champ.",
            )

    def test_the_verified_fields_are_actually_requested(self):
        """Contrôle positif : sans lui, le test ci-dessus passerait aussi
        sur une requête vide."""
        query_only = self._query_source().split('"""', 2)[-1]

        for field in ["weightUnit", "unitSystem", "taxesIncluded", "taxShipping",
                      "setupRequired", "checkoutApiSupported", "enabledPresentmentCurrencies",
                      "timezoneAbbreviation", "timezoneOffset", "contactEmail",
                      "primaryDomain", "currencyFormats", "plan", "shopAddress"]:
            self.assertIn(field, query_only, f"{field} est vérifié et doit être demandé")


if __name__ == "__main__":
    unittest.main()
