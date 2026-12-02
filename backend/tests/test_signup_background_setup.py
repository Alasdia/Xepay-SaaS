import unittest
from unittest.mock import patch

import stripe

from backend.services import stripe_service


class TestFinalizeMerchantAccountSetup(unittest.TestCase):
    """finalize_merchant_account_setup regroupe les 3 appels Stripe sortis
    de la création de compte (horaire de virement, 1099-K, branding) -
    aucun n'est requis pour qu'une inscription aboutisse, donc aucun ne
    doit jamais lever au-delà de cette fonction. /signup et l'inscription
    Google l'exécutent en tâche de fond (BackgroundTasks)."""

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    def test_runs_all_three_steps_on_the_right_account(self, mock_modify, mock_branding):
        stripe_service.finalize_merchant_account_setup("acct_123")

        modify_kwargs = [c.kwargs for c in mock_modify.call_args_list]
        modify_args = [c.args[0] for c in mock_modify.call_args_list]
        self.assertEqual(modify_args, ["acct_123", "acct_123"])
        self.assertTrue(any(
            k.get("settings", {}).get("payouts", {}).get("schedule", {}).get("interval") == "manual"
            for k in modify_kwargs
        ))
        self.assertTrue(any(
            "tax_reporting_us_1099_k" in k.get("capabilities", {})
            for k in modify_kwargs
        ))
        mock_branding.assert_called_once_with("acct_123")

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    def test_payout_schedule_failure_does_not_block_the_rest(self, mock_modify, mock_branding):
        mock_modify.side_effect = [
            stripe.error.StripeError("boom"),
            None,
        ]

        stripe_service.finalize_merchant_account_setup("acct_123")

        self.assertEqual(mock_modify.call_count, 2)
        mock_branding.assert_called_once_with("acct_123")

    @patch("backend.services.stripe_service.stripe_branding_service.apply_default_branding")
    @patch("backend.services.stripe_service.stripe.Account.modify")
    def test_branding_failure_never_propagates(self, mock_modify, mock_branding):
        mock_branding.side_effect = Exception("boom")

        try:
            stripe_service.finalize_merchant_account_setup("acct_123")
        except Exception:
            self.fail("finalize_merchant_account_setup ne doit jamais lever")


if __name__ == "__main__":
    unittest.main()
