"""Liste blanche et limite de débit de GET /reports/{report_key}.

Généralisé le 2026-12-21 à partir du seul report_type balance.summary.1
pour accueillir aussi all_fees.incurred_at.itemized.2 (frais détaillés,
dont Billing/Invoicing). Ce qui est vérifié ici ne touche jamais Stripe :

1. Un report_key hors de ALLOWED_REPORTS est rejeté (404) AVANT tout appel
   Stripe - jamais un report_type passé tel quel par le frontend, qui
   pourrait sinon cibler un rapport à portée platform-wide ou aux
   paramètres obligatoires non gérés par ce flux.
2. GET /reports expose les clés valides sans jamais appeler Stripe (pure
   métadonnée statique).
3. La limite de débit (par marchand ET par rapport) coupe avant tout
   appel Stripe - Stripe lie son allocation de lecture au volume de
   transactions du compte, pas au nombre de clics, un marchand qui
   régénère son rapport en boucle consommerait ce budget sans aucune
   transaction en face.

Le flux heureux (ReportRun réel, sondage, téléchargement) n'est pas
retesté ici : c'est le même mécanisme que balance.summary.1 avait déjà en
production avant cette généralisation.
"""
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.auth import get_current_user
from backend.models import UserDB, WorkspaceUser, Profile

# Même précaution que test_verto_routes.py : backend/routes/__init__.py
# ouvre une vraie connexion réseau à la base de prod à l'import du
# package - neutralisée le temps du seul import.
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
    from backend.routes.reports import router as reports_router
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
    app.include_router(reports_router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


class TestReportsWhitelist(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        owner = UserDB(email=f"reports-{id(self)}@example.com", password="x")
        self.db.add(owner)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=owner.id, workspace_id=owner.id, role="owner"))
        self.db.add(Profile(user_id=owner.id, stripe_account_id=f"acct_{id(self)}"))
        self.db.commit()
        self.owner_id = owner.id
        _active_user_id["value"] = owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.owner_id}

    def tearDown(self):
        self.db.close()

    def test_list_reports_never_calls_stripe(self):
        with patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run:
            res = self.client.get("/reports", headers=self.headers)
            mock_run.create.assert_not_called()
        self.assertEqual(res.status_code, 200)
        keys = {r["key"] for r in res.json()}
        self.assertEqual(keys, {"financial", "fees"})

    def test_unknown_report_key_rejected_before_any_stripe_call(self):
        with patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run:
            res = self.client.get(
                "/reports/connected_account_payout_reconciliation.by_id.itemized.4",
                params={"start_date": "2026-12-01", "end_date": "2026-12-15"},
                headers=self.headers,
            )
            mock_run.create.assert_not_called()
        self.assertEqual(res.status_code, 404)

    def test_rate_limit_blocks_before_any_stripe_call(self):
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=False), \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run:
            res = self.client.get(
                "/reports/fees",
                params={"start_date": "2026-12-01", "end_date": "2026-12-15"},
                headers=self.headers,
            )
            mock_run.create.assert_not_called()
        self.assertEqual(res.status_code, 429)

    def test_rate_limit_key_is_scoped_per_report(self):
        """Épuiser la limite sur "financial" ne doit jamais bloquer "fees" :
        sinon un marchand qui a déjà régénéré son rapport de solde ne
        pourrait plus jamais consulter ses frais ce jour-là."""
        seen_keys = []

        def fake_allow(key):
            seen_keys.append(key)
            return "financial" not in key  # bloque "financial", laisse passer "fees"

        with patch("backend.routes.reports.rate_limit_service.allow_attempt", side_effect=fake_allow), \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run, \
             patch("backend.routes.reports.requests.get") as mock_requests_get:
            mock_run.create.return_value.id = "rr_test"
            mock_run.retrieve.return_value.status = "succeeded"
            mock_run.retrieve.return_value.result.id = "file_test"
            mock_requests_get.return_value.status_code = 200
            mock_requests_get.return_value.content = b"ok"

            blocked = self.client.get(
                "/reports/financial",
                params={"start_date": "2026-12-01", "end_date": "2026-12-15"},
                headers=self.headers,
            )
            allowed = self.client.get(
                "/reports/fees",
                params={"start_date": "2026-12-01", "end_date": "2026-12-15"},
                headers=self.headers,
            )
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(allowed.status_code, 200)
        self.assertTrue(any("financial" in k for k in seen_keys))
        self.assertTrue(any("fees" in k for k in seen_keys))


if __name__ == "__main__":
    unittest.main()


class TestLiveModeOnlyReports(unittest.TestCase):
    """all_fees.* n'existe pas en sandbox (colonne "Sandbox report ID" à
    "Not applicable" dans la table officielle). Stripe renvoie alors un
    message technique que le marchand ne peut pas interpréter - on le
    traduit en quelque chose d'actionnable, c'est-à-dire ici : rien à
    faire tant que la plateforme tourne sur une clé de test."""

    def setUp(self):
        self.db = TestingSessionLocal()
        owner = UserDB(email=f"reports-live-{id(self)}@example.com", password="x")
        self.db.add(owner)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=owner.id, workspace_id=owner.id, role="owner"))
        self.db.add(Profile(user_id=owner.id, stripe_account_id=f"acct_{id(self)}"))
        self.db.commit()
        self.owner_id = owner.id
        _active_user_id["value"] = owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.owner_id}

    def tearDown(self):
        self.db.close()

    def test_metadata_flags_which_reports_need_live_mode(self):
        """Exposé pour qu'une UI puisse annoncer la contrainte AVANT le
        clic, plutôt que de laisser le marchand la découvrir par une
        erreur."""
        res = self.client.get("/reports", headers=self.headers)
        flags = {r["key"]: r["live_mode_only"] for r in res.json()}
        self.assertTrue(flags["fees"])
        self.assertFalse(flags["financial"])

    def test_live_mode_error_is_translated(self):
        import stripe as _stripe

        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=True), \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run:
            mock_run.create.side_effect = _stripe.error.InvalidRequestError(
                "This report type is only available for live data and requires a live mode key.",
                param=None,
            )
            res = self.client.get(
                "/reports/fees",
                params={"start_date": "2026-12-01", "end_date": "2026-12-15"},
                headers=self.headers,
            )
        self.assertEqual(res.status_code, 400)
        detail = res.json()["detail"]
        self.assertIn("mode réel", detail)
        # Le texte Stripe brut ne doit pas transparaître.
        self.assertNotIn("live mode key", detail)
