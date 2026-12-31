"""Outil get_llc_details d'Alhu : les informations OFFICIELLES de la LLC
du marchand (raison sociale, EIN, adresse américaine, agent enregistré,
représentant légal), lues en direct chez doola et destinées à être
recopiées dans le formulaire d'onboarding Stripe Connect.

BuildnessCompany ne stocke que nom/État/statut/EIN/étape et AUCUNE
adresse : get_buildness_status ne pouvait donc pas répondre à "quelle est
l'adresse de ma société". Ces tests couvrent les 4 situations réelles
(dossier absent, brouillon jamais soumis à doola, réponse doola complète,
doola indisponible) + le gating par capacité.

Mêmes conventions que test_alhu_workspace_isolation.py (SQLite mémoire,
WorkspaceUser réels) - aucun appel réseau, le service doola est mocké.
"""
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import (
    BuildnessCompany,
    BuildnessCustomer,
    UserDB,
    WorkspaceUser,
)
from backend.services import alhu_service
from backend.services.doola_client import DoolaNotConfiguredError
from backend.services.doola_service import DoolaAPIError

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

# Forme alignée sur doola_mock_service.get_company_status, elle-même
# alignée sur une vraie réponse sandbox inspectée le 2026-11-24.
_DOOLA_RESPONSE = {
    "doolaCompanyId": "co_real_1",
    "status": "processing",
    "ein": "99-9999999",
    "formationFilingNumber": "FILING-0001",
    "legalName": "Alasdia Test LLC",
    "responsibleParty": {
        "legalFirstName": "Jean",
        "legalLastName": "Dupont",
        "email": "jean@example.com",
        "address": {"line1": "12 rue de la Paix", "city": "Paris", "postalCode": "75002", "country": "FRA", "phone": "+33612345678"},
    },
    "addresses": [
        {"provider": "customer", "type": "mailing", "address": {"line1": "12 rue de la Paix", "city": "Paris", "postalCode": "75002", "country": "FRA"}},
        {"provider": "registeredAgent", "type": "business", "address": {"line1": "30 N Gould St", "line2": "STE R", "city": "Sheridan", "state": "WYOMING", "postalCode": "82801", "country": "USA"}},
    ],
    "registeredAgent": {
        "name": "Registered Agents, Inc.",
        "address": {"line1": "30 N Gould St", "city": "Sheridan", "state": "WY", "postalCode": "82801", "country": "USA"},
    },
}


class _FakeDoola:
    """Le vrai service expose des coroutines (doola_service) - get_llc_details
    les exécute via asyncio.run, donc le double doit être async aussi."""

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.called_with = None

    async def get_company_status(self, company_id: str) -> dict:
        self.called_with = company_id
        if self.error:
            raise self.error
        return self.result


class TestGetLlcDetails(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        for model in (WorkspaceUser, BuildnessCompany, BuildnessCustomer, UserDB):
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

    def _add_company(self, doola_company_id="co_real_1", status="processing"):
        customer = BuildnessCustomer(
            xepay_merchant_id=self.workspace_id,
            doola_customer_id="cus_real_1",
            email="owner@example.com",
            first_name="Jean",
            last_name="Dupont",
        )
        self.db.add(customer)
        self.db.flush()
        company = BuildnessCompany(
            customer_id=customer.id,
            doola_company_id=doola_company_id,
            company_name="Alasdia Test LLC",
            state="WYOMING",
            status=status,
            ein_number="99-9999999",
        )
        self.db.add(company)
        self.db.commit()
        return company

    def _run(self, caller_user_id=None):
        return alhu_service._get_llc_details(
            self.db, self.workspace_id, caller_user_id or self.owner.id
        )

    def test_returns_the_fields_needed_for_stripe_onboarding(self):
        self._add_company()
        fake = _FakeDoola(result=_DOOLA_RESPONSE)

        with patch("backend.services.alhu_service.get_doola_service", return_value=fake):
            result = self._run()

        self.assertEqual(fake.called_with, "co_real_1")
        self.assertEqual(result["legal_name"], "Alasdia Test LLC")
        self.assertEqual(result["ein"], "99-9999999")
        self.assertEqual(result["formation_filing_number"], "FILING-0001")
        self.assertEqual(result["state_of_formation"], "WYOMING")
        # L'adresse AMÉRICAINE (agent enregistré) est celle attendue par
        # Stripe pour l'entreprise - jamais l'adresse postale française.
        self.assertEqual(result["business_address"]["line1"], "30 N Gould St")
        self.assertEqual(result["business_address"]["country"], "USA")
        self.assertEqual(result["mailing_address"]["country"], "FRA")
        self.assertEqual(result["registered_agent"]["name"], "Registered Agents, Inc.")
        self.assertEqual(result["responsible_party"]["first_name"], "Jean")
        self.assertEqual(result["responsible_party"]["address"]["phone"], "+33612345678")

    def test_no_company_at_all(self):
        with patch("backend.services.alhu_service.get_doola_service") as mock_service:
            result = self._run()

        self.assertEqual(result, {"status": "not_started"})
        mock_service.assert_not_called()

    def test_draft_never_submitted_to_doola(self):
        """doola_company_id nullable = create_company jamais abouti : il n'y
        a aucun dossier à interroger, et surtout rien à inventer."""
        self._add_company(doola_company_id=None, status="draft")

        with patch("backend.services.alhu_service.get_doola_service") as mock_service:
            result = self._run()

        self.assertEqual(result["status"], "draft")
        self.assertIn("detail", result)
        mock_service.assert_not_called()

    def test_doola_api_error_is_reported_not_raised(self):
        self._add_company()
        fake = _FakeDoola(error=DoolaAPIError(502, "boom"))

        with patch("backend.services.alhu_service.get_doola_service", return_value=fake):
            result = self._run()

        self.assertIn("error", result)
        self.assertNotIn("legal_name", result)

    def test_doola_not_configured_is_reported_not_raised(self):
        self._add_company()

        with patch(
            "backend.services.alhu_service.get_doola_service",
            side_effect=DoolaNotConfiguredError("pas de clé"),
        ):
            result = self._run()

        self.assertIn("error", result)

    def test_member_without_the_capability_gets_nothing(self):
        """EIN, adresses et identité du représentant sont bien plus
        sensibles que le simple statut : même capacité que la route
        équivalente (manage_company_formation, owner par défaut)."""
        self._add_company()
        reader = UserDB(email="reader@example.com", password="x")
        self.db.add(reader)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=reader.id, workspace_id=self.workspace_id, role="lecteur"))
        self.db.commit()

        with patch("backend.services.alhu_service.get_doola_service") as mock_service:
            result = self._run(caller_user_id=reader.id)

        self.assertIn("error", result)
        self.assertNotIn("ein", result)
        mock_service.assert_not_called()


class TestLlcDetailsToolWiring(unittest.TestCase):
    def test_tool_is_gated_by_the_company_formation_capability(self):
        gated = {
            tool_def["name"]: capability
            for tool_def, capability in alhu_service._CAPABILITY_GATED_TOOLS
        }
        self.assertEqual(gated.get("get_llc_details"), "manage_company_formation")
        # Jamais dans _BASE_TOOLS (qui est servi à tout membre).
        self.assertNotIn("get_llc_details", [t["name"] for t in alhu_service._BASE_TOOLS])

    def test_tool_has_a_status_label(self):
        self.assertIn("get_llc_details", alhu_service._TOOL_STATUS_LABELS)


if __name__ == "__main__":
    unittest.main()
