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

    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_creates_account_with_saas_responsibilities(self, mock_client_cls):
        account, params = self._run(mock_client_cls)

        self.assertEqual(account.id, "acct_new_1")
        self.assertEqual(params["dashboard"], "none")
        self.assertEqual(
            params["defaults"]["responsibilities"],
            {"fees_collector": "stripe", "losses_collector": "stripe"},
        )

    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_keeps_the_three_configurations_and_country(self, mock_client_cls):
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

    @patch("backend.services.stripe_service.stripe.Account.modify")
    @patch("backend.services.stripe_service.stripe.StripeClient")
    def test_creation_itself_never_waits_on_the_post_creation_steps(
        self, mock_client_cls, mock_modify,
    ):
        """Virements manuels, 1099-K et branding sont posés à part par
        finalize_merchant_account_setup (en tâche de fond depuis /signup),
        jamais dans l'appel de création lui-même."""
        self._run(mock_client_cls)

        mock_modify.assert_not_called()


class TestEnsureMerchantStripeAccount(unittest.TestCase):
    @patch("backend.services.stripe_service.finalize_merchant_account_setup")
    @patch("backend.services.stripe_service.create_merchant_account")
    def test_creates_through_the_shared_function_when_missing(self, mock_create, mock_finalize):
        """Aucune création de compte en direct ici : ce 3e chemin passait
        encore par l'API v1 legacy (type="express"), qui ne permet pas la
        configuration SaaS. Pas de BackgroundTasks sur cette route, donc les
        étapes post-création sont appelées directement."""
        mock_create.return_value = MagicMock(id="acct_lazy_1")
        profile = MagicMock(stripe_account_id=None)
        db = MagicMock()

        account = stripe_service.ensure_merchant_stripe_account(
            db, profile, MagicMock(email="merchant@example.com")
        )

        mock_create.assert_called_once_with("merchant@example.com")
        mock_finalize.assert_called_once_with("acct_lazy_1")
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
