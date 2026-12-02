import unittest
from unittest.mock import MagicMock, patch

from backend.services import stripe_service


class TestCreateMerchantAccount(unittest.TestCase):
    """Configuration SaaS (et non marketplace) du compte connecté - les
    trois valeurs sont liées par Stripe : dashboard="express" imposerait
    fees_collector/losses_collector="application", et
    losses_collector="application" imposerait fees_collector="application"
    (voir le docstring de create_merchant_account)."""

    def _run(self, mock_client_cls, email="merchant@example.com", country="US"):
        created = MagicMock(id="acct_new_1")
        mock_client_cls.return_value.v2.core.accounts.create.return_value = created
        account = stripe_service.create_merchant_account(email, country=country)
        _, kwargs = mock_client_cls.return_value.v2.core.accounts.create.call_args
        return account, kwargs["params"]

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_creates_account_with_saas_responsibilities(
        self, mock_client_cls, mock_modify, mock_branding,
    ):
        account, params = self._run(mock_client_cls)

        self.assertEqual(account.id, "acct_new_1")
        self.assertEqual(params["dashboard"], "none")
        self.assertEqual(
            params["defaults"]["responsibilities"],
            {"fees_collector": "stripe", "losses_collector": "stripe"},
        )

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_keeps_the_three_configurations_and_country(
        self, mock_client_cls, mock_modify, mock_branding,
    ):
        """merchant (encaissement), recipient (virements) et customer
        (facturation de l'abonnement Xepay sur ce même compte v2)."""
        _, params = self._run(mock_client_cls, country="SN")

        self.assertEqual(params["identity"]["country"], "SN")
        self.assertIn("card_payments", params["configuration"]["merchant"]["capabilities"])
        self.assertIn(
            "stripe_transfers",
            params["configuration"]["recipient"]["capabilities"]["stripe_balance"],
        )
        self.assertIn(
            "automatic_indirect_tax",
            params["configuration"]["customer"]["capabilities"],
        )

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_applies_post_creation_steps(
        self, mock_client_cls, mock_modify, mock_branding,
    ):
        """Virements manuels, 1099-K et branding par défaut : trois étapes
        qui étaient dupliquées sur chaque site de création avant d'être
        regroupées ici."""
        self._run(mock_client_cls)

        modify_kwargs = [c.kwargs for c in mock_modify.call_args_list]
        self.assertTrue(any(
            k.get("settings", {}).get("payouts", {}).get("schedule", {}).get("interval") == "manual"
            for k in modify_kwargs
        ))
        self.assertTrue(any(
            "tax_reporting_us_1099_k" in k.get("capabilities", {})
            for k in modify_kwargs
        ))
        mock_branding.assert_called_once_with("acct_new_1")

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_branding_failure_never_blocks_account_creation(
        self, mock_client_cls, mock_modify, mock_branding,
    ):
        mock_branding.side_effect = Exception("boom")

        account, _ = self._run(mock_client_cls)

        self.assertEqual(account.id, "acct_new_1")


class TestEnsureMerchantStripeAccount(unittest.TestCase):
    @patch("backend.services.stripe_service.create_merchant_account")
    def test_creates_through_the_shared_function_when_missing(self, mock_create):
        """Aucune création de compte en direct ici : ce 3e chemin passait
        encore par l'API v1 legacy (type="express"), qui ne permet pas la
        configuration SaaS."""
        mock_create.return_value = MagicMock(id="acct_lazy_1")
        profile = MagicMock(stripe_account_id=None)
        db = MagicMock()

        account = stripe_service.ensure_merchant_stripe_account(
            db, profile, MagicMock(email="merchant@example.com")
        )

        mock_create.assert_called_once_with("merchant@example.com")
        self.assertEqual(profile.stripe_account_id, "acct_lazy_1")
        self.assertEqual(account.id, "acct_lazy_1")

    @patch("backend.services.stripe_service.stripe.Account.retrieve")
    @patch("backend.services.stripe_service.create_merchant_account")
    def test_reuses_existing_account(self, mock_create, mock_retrieve):
        mock_retrieve.return_value = MagicMock(id="acct_existing")
        profile = MagicMock(stripe_account_id="acct_existing")

        account = stripe_service.ensure_merchant_stripe_account(
            MagicMock(), profile, MagicMock(email="merchant@example.com")
        )

        mock_create.assert_not_called()
        self.assertEqual(account.id, "acct_existing")


if __name__ == "__main__":
    unittest.main()
