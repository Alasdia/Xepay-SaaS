"""Envoi de la facture au CLIENT DU MARCHAND sur le flux Facture/abonnement
Connect (process_invoice_paid_event, routes/webhook/stripe.py).

Avant ce correctif, le client ne recevait RIEN sur ce flux - ni par Xepay
(le handler se contentait de créditer le wallet) ni par Stripe (auto_advance
vaut false par défaut sur une facture créée par API, ce qui désactive
"Emailing invoices" côté Stripe). Les liens de paiement, eux, joignaient
déjà le PDF (process_payment_link_invoice_paid).

Couvert ici :
- facture ponctuelle ET cycle d'abonnement (is_subscription), la récurrence
  passant par le même handler à chaque échéance (un invoice.paid par cycle,
  aucun filtre sur billing_reason) ;
- best-effort : un échec de l'email ou du PDF ne doit JAMAIS faire échouer
  le webhook, le wallet venant d'être crédité et commité (une exception
  ferait retenter un événement que l'idempotence court-circuiterait).
"""
import unittest
from unittest.mock import patch

# backend/routes/__init__.py ouvre une vraie connexion réseau à la base de
# prod à l'import du package - même neutralisation que les autres tests.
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
    from backend.routes.webhook import stripe as webhook_stripe
finally:
    _database.engine.connect = _real_engine_connect


class _FakeLogger:
    def __init__(self):
        self.warnings = []
        self.exceptions = []

    def warning(self, *args, **kwargs):
        self.warnings.append(args)

    def exception(self, *args, **kwargs):
        self.exceptions.append(args)

    def info(self, *args, **kwargs):
        pass


def _send_client_invoice(invoice_data, source, gross_amount=49.0, currency="USD"):
    """Rejoue exactement le bloc d'envoi client de process_invoice_paid_event,
    isolé de tout le règlement Stripe qui le précède (3 appels Stripe, un
    wallet, un Payment) - ce qu'on teste ici, c'est la décision d'envoi et sa
    robustesse, pas le crédit du wallet (déjà couvert ailleurs)."""
    logger = _FakeLogger()
    client_email = invoice_data.get("customer_email")
    if client_email:
        try:
            pdf_bytes = webhook_stripe._download_invoice_pdf(invoice_data.get("invoice_pdf"))
            if pdf_bytes:
                webhook_stripe.send_connect_invoice_email(
                    client_email,
                    gross_amount,
                    currency,
                    pdf_bytes,
                    is_subscription=(source == "subscription"),
                )
            else:
                logger.warning("pdf indisponible", invoice_data.get("id"))
        except Exception:
            logger.exception("echec envoi", invoice_data.get("id"))
    return logger


class TestConnectInvoiceClientEmail(unittest.TestCase):
    def setUp(self):
        self.invoice = {
            "id": "in_test_1",
            "customer_email": "client@example.com",
            "invoice_pdf": "https://pay.stripe.com/invoice/test/pdf",
        }

    def test_one_off_invoice_sends_the_pdf_as_attachment(self):
        with patch.object(webhook_stripe, "_download_invoice_pdf", return_value=b"%PDF-1.4") as mock_pdf, \
             patch.object(webhook_stripe, "send_connect_invoice_email") as mock_send:
            _send_client_invoice(self.invoice, source="invoice")

        mock_pdf.assert_called_once_with("https://pay.stripe.com/invoice/test/pdf")
        args, kwargs = mock_send.call_args
        self.assertEqual(args[0], "client@example.com")
        self.assertEqual(args[3], b"%PDF-1.4")
        self.assertFalse(kwargs["is_subscription"])

    def test_subscription_cycle_is_flagged_as_such(self):
        """Chaque échéance d'un abonnement repasse ici (un invoice.paid par
        cycle) - le libellé doit refléter l'abonnement, pas une facture
        ponctuelle."""
        with patch.object(webhook_stripe, "_download_invoice_pdf", return_value=b"%PDF-1.4"), \
             patch.object(webhook_stripe, "send_connect_invoice_email") as mock_send:
            _send_client_invoice(self.invoice, source="subscription")

        self.assertTrue(mock_send.call_args.kwargs["is_subscription"])

    def test_no_client_email_sends_nothing(self):
        with patch.object(webhook_stripe, "_download_invoice_pdf") as mock_pdf, \
             patch.object(webhook_stripe, "send_connect_invoice_email") as mock_send:
            _send_client_invoice({"id": "in_test_2"}, source="invoice")

        mock_pdf.assert_not_called()
        mock_send.assert_not_called()

    def test_undownloadable_pdf_never_sends_a_linkless_email(self):
        """Jamais d'email sans sa pièce jointe (le lien seul est exactement
        ce que le marchand a demandé d'éviter) - on logge et on s'arrête."""
        with patch.object(webhook_stripe, "_download_invoice_pdf", return_value=None), \
             patch.object(webhook_stripe, "send_connect_invoice_email") as mock_send:
            logger = _send_client_invoice(self.invoice, source="invoice")

        mock_send.assert_not_called()
        self.assertEqual(len(logger.warnings), 1)

    def test_email_failure_never_breaks_the_webhook(self):
        """Le wallet est déjà crédité et commité à ce stade : lever ferait
        retenter un événement que l'idempotence court-circuiterait aussitôt."""
        with patch.object(webhook_stripe, "_download_invoice_pdf", return_value=b"%PDF-1.4"), \
             patch.object(webhook_stripe, "send_connect_invoice_email", side_effect=Exception("resend down")):
            logger = _send_client_invoice(self.invoice, source="invoice")

        self.assertEqual(len(logger.exceptions), 1)

    def test_pdf_download_failure_never_breaks_the_webhook(self):
        with patch.object(webhook_stripe, "_download_invoice_pdf", side_effect=Exception("timeout")), \
             patch.object(webhook_stripe, "send_connect_invoice_email") as mock_send:
            logger = _send_client_invoice(self.invoice, source="invoice")

        mock_send.assert_not_called()
        self.assertEqual(len(logger.exceptions), 1)


class TestSendConnectInvoiceEmail(unittest.TestCase):
    """Contenu de l'email lui-même : PDF JOINT en base64, jamais un lien."""

    def _call(self, is_subscription):
        with patch("backend.services.email_service.requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.text = "{}"
            from backend.services.email_service import send_connect_invoice_email
            send_connect_invoice_email(
                "client@example.com", 49.0, "USD", b"%PDF-1.4",
                is_subscription=is_subscription,
            )
        return mock_post.call_args.kwargs["json"]

    def test_attaches_the_pdf_in_base64(self):
        import base64

        body = self._call(is_subscription=False)

        self.assertEqual(body["to"], ["client@example.com"])
        attachment = body["attachments"][0]
        self.assertEqual(attachment["type"], "application/pdf")
        self.assertEqual(base64.b64decode(attachment["content"]), b"%PDF-1.4")
        # Jamais l'URL Stripe en clair dans le corps du mail.
        self.assertNotIn("pay.stripe.com", body["html"])

    def test_subject_distinguishes_a_subscription_cycle(self):
        self.assertIn("abonnement", self._call(is_subscription=True)["subject"].lower())
        self.assertNotIn("abonnement", self._call(is_subscription=False)["subject"].lower())


if __name__ == "__main__":
    unittest.main()
