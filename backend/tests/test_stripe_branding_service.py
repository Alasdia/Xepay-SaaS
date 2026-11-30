import io
import unittest
from unittest.mock import MagicMock, patch

from backend.services import stripe_branding_service


class TestApplyDefaultBranding(unittest.TestCase):
    @patch("backend.services.stripe_branding_service.stripe.Account.modify")
    @patch("backend.services.stripe_branding_service.stripe.File.create")
    def test_uploads_default_icon_and_logo_without_stripe_account(
        self, mock_file_create, mock_account_modify,
    ):
        """Les fichiers business_icon/business_logo doivent être uploadés
        avec la clé PLATEFORME, jamais avec stripe_account= (voir le
        docstring du module : un fichier créé avec ce paramètre devient
        introuvable pour Account.modify)."""
        mock_file_create.side_effect = [
            MagicMock(id="file_icon_1"),
            MagicMock(id="file_logo_1"),
        ]
        mock_account_modify.return_value = MagicMock(settings=MagicMock(branding=None))

        stripe_branding_service.apply_default_branding("acct_new_merchant")

        self.assertEqual(mock_file_create.call_count, 2)
        for call in mock_file_create.call_args_list:
            self.assertNotIn("stripe_account", call.kwargs)
            self.assertIn("file_link_data", call.kwargs)

        mock_account_modify.assert_called_once_with(
            "acct_new_merchant",
            settings={
                "branding": {
                    "icon": "file_icon_1",
                    "logo": "file_logo_1",
                    "primary_color": stripe_branding_service.DEFAULT_PRIMARY_COLOR,
                    "secondary_color": stripe_branding_service.DEFAULT_SECONDARY_COLOR,
                }
            },
        )

    @patch("backend.services.stripe_branding_service.stripe.Account.modify")
    @patch("backend.services.stripe_branding_service.stripe.File.create")
    def test_reuploads_fresh_files_on_each_call_no_caching(
        self, mock_file_create, mock_account_modify,
    ):
        """Pas de cache d'id de fichier en variable de process (voir
        docstring d'apply_default_branding) : deux appels successifs
        ré-uploadent chacun leurs propres fichiers."""
        mock_file_create.side_effect = [
            MagicMock(id="file_icon_1"), MagicMock(id="file_logo_1"),
            MagicMock(id="file_icon_2"), MagicMock(id="file_logo_2"),
        ]
        mock_account_modify.return_value = MagicMock(settings=MagicMock(branding=None))

        stripe_branding_service.apply_default_branding("acct_a")
        stripe_branding_service.apply_default_branding("acct_b")

        self.assertEqual(mock_file_create.call_count, 4)


if __name__ == "__main__":
    unittest.main()
