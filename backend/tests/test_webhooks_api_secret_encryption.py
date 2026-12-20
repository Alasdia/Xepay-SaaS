"""Chiffrement de Webhook.secret, préfixes xepay_* et en-têtes sans "X-".

Avant ça : le secret HMAC d'un webhook marchand (celui qui signe
X-Xepay-Signature, utilisé par les clients du marchand pour vérifier
l'authenticité des événements) était stocké EN CLAIR en base - une fuite
de base aurait permis de forger des événements payment.success/
refund.issued signés valides vers n'importe quel endpoint enregistré.

Pas de migration pour les secrets déjà en base (choix explicite,
pré-lancement) : un webhook créé avant ce changement a un secret en clair
non-Fernet, et decrypt_secret() lève dessus - send_webhook_event et
POST /webhooks-api/{id}/test doivent alors ignorer best-effort CE
webhook précis, jamais planter sur les autres webhooks du même marchand.

Les en-têtes passent de X-Xepay-* à Xepay-* (sans préfixe, RFC 6648) et
les préfixes de clés de pk_live_/sk_live_/whsec_ à xepay_pk_live_/
xepay_sk_live_/xepay_whsec_ - puis, le 2026-12-20, les deux clés d'API
à pubk_/seck_ (le secret de webhook garde xepay_whsec_).
"""
import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.auth import get_current_user
from backend.database import Base, get_db
from backend.models import UserDB, Webhook, WebhookDeliveryLog
from backend.security import decrypt_secret, encrypt_secret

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
    from backend.routes.api_keys import router as api_keys_router
    from backend.routes.webhooks_api import router as webhooks_router
    from backend.services.webhook_service import send_webhook_event_blocking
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
    app.include_router(webhooks_router)
    app.include_router(api_keys_router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


class _Base(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.user = UserDB(email=f"webhooks-{suffix}@example.com", password="x")
        self.db.add(self.user)
        self.db.flush()
        self.db.commit()
        _active_user_id["value"] = self.user.id
        self.client = TestClient(build_app())
        self.addCleanup(self.db.close)


class TestWebhookSecretIsEncryptedAtRest(_Base):
    def test_stored_secret_is_not_the_plaintext_shown_to_the_merchant(self):
        res = self.client.post("/webhooks-api", json={"url": "https://exemple.com/hook", "events": ["payment.success"]})

        self.assertEqual(res.status_code, 200)
        shown_secret = res.json()["secret"]
        self.assertTrue(shown_secret.startswith("xepay_whsec_"))

        stored = self.db.query(Webhook).filter(Webhook.user_id == self.user.id).first()
        # Le secret montré au marchand n'apparaît PAS tel quel en base.
        self.assertNotEqual(stored.secret, shown_secret)
        # Mais il s'en déduit par déchiffrement - la valeur reste la même.
        self.assertEqual(decrypt_secret(stored.secret), shown_secret)


class TestWebhookPrefixes(_Base):
    def test_webhook_secret_prefix_is_xepay_whsec(self):
        res = self.client.post("/webhooks-api", json={"url": "https://exemple.com/hook", "events": ["payment.success"]})
        self.assertTrue(res.json()["secret"].startswith("xepay_whsec_"))

    def test_api_key_prefixes_are_pubk_and_seck(self):
        """Préfixes raccourcis le 2026-12-20 (xepay_pk_live_/xepay_sk_live_
        -> pubk_/seck_). Aucune clé existante n'est invalidée : le préfixe
        n'est lu nulle part à l'authentification, il n'est que généré et
        affiché - les clés déjà émises gardent donc l'ancien et restent
        valides."""
        res = self.client.get("/api-keys")
        body = res.json()
        self.assertTrue(body["public_key"].startswith("pubk_"))
        self.assertTrue(body["secret_key"].startswith("seck_"))


class TestSendWebhookEventHeadersAndSigning(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.user = UserDB(email=f"send-{suffix}@example.com", password="x")
        self.db.add(self.user)
        self.db.flush()
        self.raw_secret = f"xepay_whsec_test{suffix}"
        self.webhook = Webhook(
            user_id=self.user.id,
            url="https://exemple.com/hook",
            events="payment.success",
            is_active=True,
            secret=encrypt_secret(self.raw_secret),
        )
        self.db.add(self.webhook)
        self.db.commit()
        self.addCleanup(self.db.close)

    def test_headers_have_no_x_prefix_and_use_hyphens(self):
        """RFC 6648 (plus de "X-") + jamais d'underscore (Nginx retire ces
        en-têtes par défaut, underscores_in_headers off)."""
        with patch("backend.services.webhook_service.SessionLocal", TestingSessionLocal), \
             patch("backend.services.webhook_service.assert_public_webhook_url"), \
             patch("backend.services.webhook_service.requests.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            send_webhook_event_blocking(self.user.id, "payment.success", {"amount": 10})

        headers = mock_post.call_args.kwargs["headers"]
        self.assertIn("Xepay-Signature", headers)
        self.assertIn("Xepay-Event", headers)
        self.assertIn("Xepay-Timestamp", headers)
        for key in headers:
            self.assertFalse(key.startswith("X-"), key)
            self.assertNotIn("_", key)

    def test_signature_is_computed_with_the_decrypted_secret(self):
        import hashlib
        import hmac

        with patch("backend.services.webhook_service.SessionLocal", TestingSessionLocal), \
             patch("backend.services.webhook_service.assert_public_webhook_url"), \
             patch("backend.services.webhook_service.requests.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            send_webhook_event_blocking(self.user.id, "payment.success", {"amount": 10})

        sent_body = mock_post.call_args.kwargs["content"]
        sent_signature = mock_post.call_args.kwargs["headers"]["Xepay-Signature"]
        expected = hmac.new(self.raw_secret.encode("utf-8"), sent_body, hashlib.sha256).hexdigest()
        self.assertEqual(sent_signature, expected)

    def test_legacy_plaintext_secret_is_skipped_not_fatal(self):
        """Pas de migration pour les secrets déjà en base (choix
        explicite) : un secret créé avant ce chiffrement casse SEULEMENT
        sa propre livraison, jamais celle des autres webhooks du même
        marchand."""
        legacy = Webhook(
            user_id=self.user.id,
            url="https://exemple.com/legacy",
            events="payment.success",
            is_active=True,
            secret="whsec_en_clair_jamais_chiffre",
        )
        self.db.add(legacy)
        self.db.commit()

        with patch("backend.services.webhook_service.SessionLocal", TestingSessionLocal), \
             patch("backend.services.webhook_service.assert_public_webhook_url"), \
             patch("backend.services.webhook_service.requests.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            send_webhook_event_blocking(self.user.id, "payment.success", {"amount": 10})

        # Le webhook EN CLAIR n'a jamais été envoyé - seul le valide l'a
        # été (1 seul appel HTTP, vers la bonne URL).
        self.assertEqual(mock_post.call_count, 1)
        self.assertEqual(mock_post.call_args.args[0], "https://exemple.com/hook")

        logs = self.db.query(WebhookDeliveryLog).filter(WebhookDeliveryLog.webhook_id == legacy.id).all()
        self.assertEqual(len(logs), 1)
        self.assertFalse(logs[0].success)
        self.assertEqual(logs[0].status_code, 0)

    def test_legacy_secret_does_not_crash_the_whole_delivery_loop(self):
        """Le webhook légitime créé APRÈS doit toujours recevoir
        l'événement, même si un webhook légitime créé AVANT (en clair)
        est traité en premier dans la même requête."""
        legacy = Webhook(
            user_id=self.user.id,
            url="https://exemple.com/legacy",
            events="payment.success",
            is_active=True,
            secret="whsec_en_clair",
        )
        self.db.add(legacy)
        self.db.commit()

        with patch("backend.services.webhook_service.SessionLocal", TestingSessionLocal), \
             patch("backend.services.webhook_service.assert_public_webhook_url"), \
             patch("backend.services.webhook_service.requests.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            try:
                send_webhook_event_blocking(self.user.id, "payment.success", {"amount": 10})
            except Exception as e:
                self.fail(f"send_webhook_event_blocking a levé au lieu d'ignorer le webhook illisible : {e}")

        delivered_urls = [c.args[0] if c.args else c.kwargs.get("url") for c in mock_post.call_args_list]
        self.assertIn("https://exemple.com/hook", delivered_urls)


if __name__ == "__main__":
    unittest.main()
