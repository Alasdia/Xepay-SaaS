import unittest
from unittest.mock import MagicMock

# backend/routes/__init__.py ouvre une vraie connexion réseau à la base de
# prod (engine.connect()) au moment même de l'import du package — neutralisé
# le temps du seul import, même technique que test_webhook_checkout_session_
# race.py.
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
    import backend.routes.webhook.stripe as stripe_webhook_module
finally:
    _database.engine.connect = _real_engine_connect

process_invoice_paid_event = stripe_webhook_module.process_invoice_paid_event


class TestInvoicePaidPaymentLinkGuard(unittest.TestCase):
    """Incident 2026-11-29 : invoice_creation sur la Checkout Session d'un
    paiement par lien (stripe_service.create_checkout_session) génère aussi
    un événement invoice.paid, que process_invoice_paid_event traitait comme
    une vraie Facture/Abonnement Connect et créditait - en plus du crédit
    déjà fait par checkout.session.completed pour CE MÊME paiement. Chaque
    paiement par lien était donc crédité deux fois (reference=payment_
    intent_id ET reference=invoice_id)."""

    def test_ignores_invoice_tagged_as_payment_link(self):
        db = MagicMock()
        invoice_data = {
            "id": "in_test_123",
            "status": "paid",
            "metadata": {"source": "xepay", "payment_type": "payment_link"},
        }

        result = process_invoice_paid_event(
            invoice_data=invoice_data,
            connected_account_id="acct_test_123",
            db=db,
        )

        self.assertEqual(result["status"], "ignored_payment_link_invoice")
        db.query.assert_not_called()

    def test_does_not_ignore_a_genuine_connect_invoice(self):
        """xepay_type="merchant_invoice" (Facture Connect, voir routes/
        webhook/stripe.py POST /stripe/connect/invoices) n'a jamais
        payment_type="payment_link" - le garde-fou ne doit pas la court-
        circuiter. connected_account_id=None fait lever juste après (la
        toute prochaine vérification) : preuve que l'exécution a bien
        dépassé le garde-fou sans avoir besoin de mocker tout le reste du
        crédit du wallet."""
        db = MagicMock()
        invoice_data = {
            "id": "in_test_456",
            "status": "paid",
            "metadata": {"user_id": "u_1", "xepay_type": "merchant_invoice"},
        }

        with self.assertRaises(ValueError):
            process_invoice_paid_event(
                invoice_data=invoice_data,
                connected_account_id=None,
                db=db,
            )


if __name__ == "__main__":
    unittest.main()
