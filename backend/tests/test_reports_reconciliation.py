"""Nouveau mécanisme de rapports (2026-12-22, repartant de zéro - voir
l'historique des PR #259 à #264 pour la version précédente, abandonnée).

GET /reports/csv : construit le CSV à partir de la base Xepay (client,
montant XOF, statut), mais ne le sert QUE si ses totaux agrégés sur la
période (brut/frais/net) correspondent à ceux de Stripe pour la même
période. En cas d'écart, repli SILENCIEUX sur le CSV Stripe brut - jamais
d'erreur ni d'avertissement visible, c'est juste le fichier qui change de
source.

GET /reports/pdf : reconstruit un PDF à partir de balance.summary.1, le
même rapport que le composant Stripe intégré "balance_report" (bouton
"Rapport financier Stripe"). Mise en page Xepay, jamais une capture du
composant - impossible, c'est un iframe isolé.

Ce qui est vérifié ici :
1. Les fonctions pures de réconciliation (_sum_csv_columns, _reconciles)
   - sans toucher Stripe ni la base.
2. L'isolation par workspace du CSV base : faille jamais relevée sur
   l'ancien /export/csv (filtrait par user_id CONNECTÉ, pas par le
   workspace ACTIF), corrigée dans cette réécriture.
3. Le repli vers Stripe quand les totaux divergent, et le chemin base
   quand ils correspondent - sans jamais exposer l'écart au marchand.
4. La limite de débit, toujours en place (son bien-fondé reste discuté,
   voir la conversation du 2026-12-21 - pas retiré unilatéralement ici).
"""
import unittest
from decimal import Decimal
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.auth import get_current_user
from backend.models import UserDB, WorkspaceUser, Profile, Payment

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
    from backend.routes import reports as reports_module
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


FAKE_AVAILABLE_START = 1735689600  # 2025-01-01 (large marge, hors sujet de ces tests)
FAKE_AVAILABLE_END = 1798243200    # 2026-12-26


def _mock_report_type(mock_rt):
    mock_rt.retrieve.return_value.data_available_start = FAKE_AVAILABLE_START
    mock_rt.retrieve.return_value.data_available_end = FAKE_AVAILABLE_END


def _mock_report_run(mock_run, csv_text: str):
    mock_run.create.return_value.id = "rr_test"
    mock_run.retrieve.return_value.status = "succeeded"
    mock_run.retrieve.return_value.result.id = "file_test"
    return csv_text.encode("utf-8")


class TestPureReconciliationFunctions(unittest.TestCase):
    """Aucun accès réseau ni base ici - juste les fonctions de calcul."""

    def test_sum_csv_columns(self):
        csv_text = "gross,fee,net\n100.00,3.00,97.00\n50.00,1.50,48.50\n"
        totals = reports_module._sum_csv_columns(csv_text.encode("utf-8"), ["gross", "fee", "net"])
        self.assertEqual(totals["gross"], Decimal("150.00"))
        self.assertEqual(totals["fee"], Decimal("4.50"))
        self.assertEqual(totals["net"], Decimal("145.50"))

    def test_sum_csv_columns_ignores_blank_and_malformed(self):
        csv_text = "gross,fee,net\n100.00,,97.00\nabc,1.50,def\n"
        totals = reports_module._sum_csv_columns(csv_text.encode("utf-8"), ["gross", "fee", "net"])
        self.assertEqual(totals["gross"], Decimal("100.00"))
        self.assertEqual(totals["fee"], Decimal("1.50"))
        self.assertEqual(totals["net"], Decimal("97.00"))

    def test_reconciles_within_tolerance(self):
        db_totals = {"gross": Decimal("100.00"), "fee": Decimal("3.00"), "net": Decimal("97.00")}
        stripe_totals = {"gross": Decimal("100.005"), "fee": Decimal("3.00"), "net": Decimal("97.00")}
        self.assertTrue(reports_module._reconciles(db_totals, stripe_totals))

    def test_does_not_reconcile_beyond_tolerance(self):
        db_totals = {"gross": Decimal("100.00"), "fee": Decimal("3.00"), "net": Decimal("97.00")}
        stripe_totals = {"gross": Decimal("105.00"), "fee": Decimal("3.00"), "net": Decimal("97.00")}
        self.assertFalse(reports_module._reconciles(db_totals, stripe_totals))

    def test_does_not_reconcile_on_fee_mismatch_alone(self):
        """Le cas qui a motivé ce mécanisme : un brut identique mais un
        frais qui diverge (compte fees_collector="application", ou frais
        Billing/Invoicing jamais captés côté base) doit être détecté."""
        db_totals = {"gross": Decimal("100.00"), "fee": Decimal("3.00"), "net": Decimal("97.00")}
        stripe_totals = {"gross": Decimal("100.00"), "fee": Decimal("4.00"), "net": Decimal("96.00")}
        self.assertFalse(reports_module._reconciles(db_totals, stripe_totals))


class TestCsvWorkspaceIsolation(unittest.TestCase):
    """Faille jamais relevée sur l'ancien /export/csv : il filtrait par
    Payment.user_id == l'utilisateur CONNECTÉ, pas par le workspace
    ACTIF. Un membre invité dans le workspace d'un autre marchand
    exportait ses propres paiements, jamais ceux du workspace consulté."""

    def setUp(self):
        self.db = TestingSessionLocal()
        self.owner = UserDB(email=f"owner-{id(self)}@example.com", password="x")
        self.other = UserDB(email=f"other-{id(self)}@example.com", password="x")
        self.db.add_all([self.owner, self.other])
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.owner.id, role="owner"))
        # "other" est MEMBRE du workspace du owner, mais reste lui-même
        # un utilisateur distinct avec ses propres Payment.
        self.db.add(WorkspaceUser(user_id=self.other.id, workspace_id=self.owner.id, role="manager"))
        self.db.add(Profile(user_id=self.owner.id, stripe_account_id=f"acct_{id(self)}"))
        self.db.add(Payment(
            user_id=self.owner.id, client_email="client-du-workspace@ex.com",
            amount=100.0, currency="USD", amount_local=60000.0, status="paid",
        ))
        self.db.add(Payment(
            user_id=self.other.id, client_email="paiement-personnel-du-membre@ex.com",
            amount=5.0, currency="USD", amount_local=3000.0, status="paid",
        ))
        self.db.commit()
        self.client = TestClient(build_app())

    def tearDown(self):
        self.db.close()

    def test_member_exporting_the_workspace_sees_workspace_payments_not_their_own(self):
        _active_user_id["value"] = self.other.id
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=True), \
             patch("backend.routes.reports.stripe.reporting.ReportType") as mock_rt, \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run, \
             patch("backend.routes.reports.requests.get") as mock_requests_get:
            _mock_report_type(mock_rt)
            # Stripe "confirme" exactement les totaux du workspace (100$,
            # 0 de frais) : le CSV base doit donc être servi tel quel.
            mock_requests_get.return_value.status_code = 200
            mock_requests_get.return_value.content = _mock_report_run(mock_run, "gross,fee,net\n100.00,0,100.00\n")
            res = self.client.get(
                "/reports/csv",
                params={"start_date": "2026-01-01", "end_date": "2026-12-31"},
                headers={"X-Workspace-Id": self.owner.id},
            )
        self.assertEqual(res.status_code, 200)
        body = res.content.decode("utf-8")
        self.assertIn("client-du-workspace@ex.com", body)
        self.assertNotIn("paiement-personnel-du-membre@ex.com", body)


class TestReconciliationFallback(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        owner = UserDB(email=f"recon-{id(self)}@example.com", password="x")
        self.db.add(owner)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=owner.id, workspace_id=owner.id, role="owner"))
        self.db.add(Profile(user_id=owner.id, stripe_account_id=f"acct_{id(self)}"))
        self.db.add(Payment(
            user_id=owner.id, client_email="client@ex.com",
            amount=100.0, currency="USD", amount_local=60000.0,
            application_fee_requested=3.0, status="paid",
        ))
        self.db.commit()
        self.owner_id = owner.id
        _active_user_id["value"] = owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.owner_id}

    def tearDown(self):
        self.db.close()

    def _get_csv(self, stripe_csv_text: str):
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=True), \
             patch("backend.routes.reports.stripe.reporting.ReportType") as mock_rt, \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run, \
             patch("backend.routes.reports.requests.get") as mock_requests_get:
            _mock_report_type(mock_rt)
            mock_requests_get.return_value.status_code = 200
            mock_requests_get.return_value.content = _mock_report_run(mock_run, stripe_csv_text)
            return self.client.get(
                "/reports/csv",
                params={"start_date": "2026-01-01", "end_date": "2026-12-31"},
                headers=self.headers,
            )

    def test_matching_totals_serve_the_database_csv(self):
        res = self._get_csv("gross,fee,net\n100.00,3.00,97.00\n")
        self.assertEqual(res.status_code, 200)
        self.assertIn("client@ex.com", res.content.decode("utf-8"))
        self.assertIn("rapport_paiements_", res.headers["content-disposition"])
        self.assertNotIn("stripe", res.headers["content-disposition"])

    def test_mismatched_totals_fall_back_to_stripe_csv_silently(self):
        """Le cas concret découvert le 2026-12-21 : un frais qui diverge
        (fees_collector="application", ou Billing/Invoicing jamais
        captés) doit basculer vers le fichier Stripe - sans message
        d'erreur, sans avertissement visible (décision du 2026-12-22)."""
        res = self._get_csv("gross,fee,net\n100.00,9.00,91.00\n")
        self.assertEqual(res.status_code, 200)
        body = res.content.decode("utf-8")
        self.assertNotIn("client@ex.com", body)  # jamais la donnée base
        self.assertIn("rapport_paiements_stripe_", res.headers["content-disposition"])
        # Toujours un fichier exploitable - jamais un message d'erreur.
        self.assertIn("gross,fee,net", body)


class TestRateLimitStillApplies(unittest.TestCase):
    """Le bien-fondé de cette limite reste discuté (voir la conversation
    du 2026-12-21 : l'API Reporting est exclue de l'allocation de
    lectures Stripe qui la justifiait) - pas retirée unilatéralement ici,
    seulement reconduite à l'identique sur les deux nouveaux endpoints."""

    def setUp(self):
        self.db = TestingSessionLocal()
        owner = UserDB(email=f"ratelimit-{id(self)}@example.com", password="x")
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

    def test_csv_blocked_before_any_stripe_call(self):
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=False), \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run:
            res = self.client.get(
                "/reports/csv",
                params={"start_date": "2026-01-01", "end_date": "2026-12-31"},
                headers=self.headers,
            )
            mock_run.create.assert_not_called()
        self.assertEqual(res.status_code, 429)

    def test_pdf_blocked_before_any_stripe_call(self):
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=False), \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run:
            res = self.client.get(
                "/reports/pdf",
                params={"start_date": "2026-01-01", "end_date": "2026-12-31"},
                headers=self.headers,
            )
            mock_run.create.assert_not_called()
        self.assertEqual(res.status_code, 429)


class TestPdfReport(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        owner = UserDB(email=f"pdf-{id(self)}@example.com", password="x")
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

    def test_pdf_built_from_balance_summary(self):
        stripe_csv = (
            "category,currency,description,net_amount\n"
            "starting_balance,usd,Starting balance (2026-01-01),0.00\n"
            "activity,usd,Activity,97.00\n"
            "payouts,usd,Total payouts,-50.00\n"
            "ending_balance,usd,Ending balance (2026-12-31),47.00\n"
        )
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=True), \
             patch("backend.routes.reports.stripe.reporting.ReportType") as mock_rt, \
             patch("backend.routes.reports.stripe.reporting.ReportRun") as mock_run, \
             patch("backend.routes.reports.requests.get") as mock_requests_get:
            _mock_report_type(mock_rt)
            mock_requests_get.return_value.status_code = 200
            mock_requests_get.return_value.content = _mock_report_run(mock_run, stripe_csv)
            mock_run.create.return_value.id = "rr_test"
            res = self.client.get(
                "/reports/pdf",
                params={"start_date": "2026-01-01", "end_date": "2026-12-31"},
                headers=self.headers,
            )
            self.assertEqual(
                mock_run.create.call_args.kwargs["report_type"],
                reports_module.SUMMARY_REPORT_TYPE,
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers["content-type"], "application/pdf")
        self.assertTrue(res.content.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
