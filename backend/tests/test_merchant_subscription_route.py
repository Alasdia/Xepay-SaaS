import unittest
from unittest.mock import MagicMock, patch

# Même neutralisation que test_webhook_checkout_session_race.py :
# backend/routes/__init__.py ouvre une vraie connexion à la base de prod
# au moment de l'import du package.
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
    import backend.routes.webhook.stripe as stripe_routes
finally:
    _database.engine.connect = _real_engine_connect


def fake_db_with_profile(stripe_account_id="acct_123"):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = MagicMock(
        stripe_account_id=stripe_account_id
    )
    return db


def fake_request(customer_id="cus_1", price_id="price_1", quantity=1):
    return MagicMock(customer_id=customer_id, price_id=price_id, quantity=quantity)


class TestMerchantSubscriptionTax(unittest.TestCase):
    @patch("backend.routes.webhook.stripe.commission_service.resolve_commission_rate")
    @patch("backend.routes.webhook.stripe.stripe_tax_service.is_tax_active", return_value=True)
    @patch("backend.routes.webhook.stripe.stripe.checkout.Session.create")
    def test_enables_automatic_tax_when_ready(
        self, mock_create, mock_tax_active, mock_rate,
    ):
        from decimal import Decimal
        mock_rate.return_value = Decimal("0.06")
        mock_create.return_value = MagicMock(id="cs_1", url="https://checkout/sub")

        stripe_routes.create_merchant_subscription(
            data=fake_request(),
            db=fake_db_with_profile(),
            membership=MagicMock(user_id="us_1", workspace_id="us_1"),
        )

        _, kwargs = mock_create.call_args
        self.assertEqual(kwargs["automatic_tax"], {"enabled": True})
        self.assertEqual(kwargs["stripe_account"], "acct_123")

    @patch("backend.routes.webhook.stripe.commission_service.resolve_commission_rate")
    @patch("backend.routes.webhook.stripe.stripe_tax_service.is_tax_active", return_value=False)
    @patch("backend.routes.webhook.stripe.stripe.checkout.Session.create")
    def test_omits_automatic_tax_when_not_configured(
        self, mock_create, mock_tax_active, mock_rate,
    ):
        from decimal import Decimal
        mock_rate.return_value = Decimal("0.06")
        mock_create.return_value = MagicMock(id="cs_1", url="https://checkout/sub")

        stripe_routes.create_merchant_subscription(
            data=fake_request(),
            db=fake_db_with_profile(),
            membership=MagicMock(user_id="us_1", workspace_id="us_1"),
        )

        _, kwargs = mock_create.call_args
        self.assertNotIn("automatic_tax", kwargs)


if __name__ == "__main__":
    unittest.main()
