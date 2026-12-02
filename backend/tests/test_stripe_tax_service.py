import unittest
from unittest.mock import MagicMock, patch

import stripe

from backend.services import stripe_tax_service


class TestIsTaxActive(unittest.TestCase):
    def setUp(self):
        stripe_tax_service._cache.clear()

    @patch("backend.services.stripe_tax_service.stripe.tax.Settings.retrieve")
    def test_active_account_collects_tax(self, mock_retrieve):
        mock_retrieve.return_value = {"status": "active"}

        self.assertTrue(stripe_tax_service.is_tax_active("acct_1"))
        self.assertEqual(
            stripe_tax_service.automatic_tax_param("acct_1"),
            {"automatic_tax": {"enabled": True}},
        )

    @patch("backend.services.stripe_tax_service.stripe.tax.Settings.retrieve")
    def test_pending_account_does_not_collect(self, mock_retrieve):
        """Un compte "pending" n'a pas d'adresse d'origine exploitable :
        activer automatic_tax ferait échouer l'appel Stripe."""
        mock_retrieve.return_value = {"status": "pending"}

        self.assertFalse(stripe_tax_service.is_tax_active("acct_2"))
        self.assertEqual(stripe_tax_service.automatic_tax_param("acct_2"), {})

    @patch("backend.services.stripe_tax_service.stripe.tax.Settings.retrieve")
    def test_stripe_error_is_treated_as_not_active(self, mock_retrieve):
        """Fail-safe : on préfère ne pas collecter de taxe plutôt que
        risquer de refuser un paiement."""
        mock_retrieve.side_effect = stripe.error.InvalidRequestError("boom", None)

        self.assertFalse(stripe_tax_service.is_tax_active("acct_3"))
        self.assertEqual(stripe_tax_service.automatic_tax_param("acct_3"), {})

    @patch("backend.services.stripe_tax_service.stripe.tax.Settings.retrieve")
    def test_missing_account_id_never_calls_stripe(self, mock_retrieve):
        self.assertFalse(stripe_tax_service.is_tax_active(None))
        self.assertFalse(stripe_tax_service.is_tax_active(""))
        mock_retrieve.assert_not_called()

    @patch("backend.services.stripe_tax_service.stripe.tax.Settings.retrieve")
    def test_result_is_cached_then_invalidated(self, mock_retrieve):
        """Le cache évite un aller-retour Stripe à chaque ouverture d'un
        lien de paiement ; invalidate() le vide quand le marchand vient de
        toucher à ses réglages."""
        mock_retrieve.return_value = {"status": "active"}

        self.assertTrue(stripe_tax_service.is_tax_active("acct_4"))
        self.assertTrue(stripe_tax_service.is_tax_active("acct_4"))
        self.assertEqual(mock_retrieve.call_count, 1)

        stripe_tax_service.invalidate("acct_4")
        self.assertTrue(stripe_tax_service.is_tax_active("acct_4"))
        self.assertEqual(mock_retrieve.call_count, 2)

    @patch("backend.services.stripe_tax_service.stripe.tax.Settings.retrieve")
    def test_reads_settings_on_the_connected_account(self, mock_retrieve):
        """Les réglages fiscaux lus sont ceux du compte connecté (le
        marchand, vendeur de référence), jamais ceux de la plateforme."""
        mock_retrieve.return_value = {"status": "active"}

        stripe_tax_service.is_tax_active("acct_5")

        mock_retrieve.assert_called_once_with(stripe_account="acct_5")


if __name__ == "__main__":
    unittest.main()
