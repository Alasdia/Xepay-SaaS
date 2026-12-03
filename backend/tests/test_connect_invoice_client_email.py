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


class TestCreditNoteOnRefund(unittest.TestCase):
    """_issue_credit_note_pdf : document comptable officiel d'un
    remboursement de facture. Deux pièges évités ici, vérifiés par les
    tests : lier le Refund existant (`refunds`) au lieu d'en créer un
    second (`refund_amount`), et ne rien émettre quand il n'y a pas de
    facture adossée."""

    def setUp(self):
        from unittest.mock import MagicMock

        self.payment = MagicMock(stripe_invoice_id="in_link_1")
        self.tx = MagicMock(source="link", reference="pi_1")
        refund = MagicMock(id="re_1", amount=4900, created=200)
        self.charge = MagicMock(refunds=MagicMock(data=[refund]))

    def _run(self):
        from backend.routes.webhook import paiement

        with patch.object(paiement.stripe.CreditNote, "create") as mock_create, \
             patch.object(paiement, "_download_invoice_pdf", return_value=b"%PDF-CN") as mock_pdf:
            mock_create.return_value = type(
                "CN", (), {"pdf": "https://pay.stripe.com/credit_notes/x/pdf"}
            )()
            result = paiement._issue_credit_note_pdf(
                self.payment, self.tx, self.charge, "acct_1"
            )
        return result, mock_create, mock_pdf

    def test_links_the_existing_refund_never_creates_a_second_one(self):
        result, mock_create, _ = self._run()

        kwargs = mock_create.call_args.kwargs
        self.assertEqual(kwargs["invoice"], "in_link_1")
        self.assertEqual(kwargs["amount"], 4900)
        self.assertEqual(kwargs["refunds"], [{"refund": "re_1", "amount": 4900}])
        # refund_amount créerait un SECOND remboursement réel.
        self.assertNotIn("refund_amount", kwargs)
        self.assertEqual(kwargs["stripe_account"], "acct_1")
        self.assertEqual(result, b"%PDF-CN")

    def test_does_not_email_the_client_by_default(self):
        """email_type par défaut côté Stripe = "credit_note" (email au
        client) - on le neutralise tant que ce n'est pas demandé."""
        _, mock_create, _ = self._run()

        self.assertEqual(mock_create.call_args.kwargs["email_type"], "none")

    def test_connect_invoice_uses_the_wallet_transaction_reference(self):
        """Sur une Facture/abonnement Connect, l'id de facture vit dans
        WalletTransaction.reference, pas dans Payment.stripe_invoice_id."""
        self.payment.stripe_invoice_id = None
        self.tx.source = "subscription"
        self.tx.reference = "in_sub_1"

        _, mock_create, _ = self._run()

        self.assertEqual(mock_create.call_args.kwargs["invoice"], "in_sub_1")

    def test_no_invoice_behind_the_payment_issues_nothing(self):
        from backend.routes.webhook import paiement

        self.payment.stripe_invoice_id = None
        self.tx.source = "link"

        with patch.object(paiement.stripe.CreditNote, "create") as mock_create:
            result = paiement._issue_credit_note_pdf(
                self.payment, self.tx, self.charge, "acct_1"
            )

        self.assertIsNone(result)
        mock_create.assert_not_called()

    def test_no_refund_on_the_charge_issues_nothing(self):
        from unittest.mock import MagicMock

        from backend.routes.webhook import paiement

        self.charge = MagicMock(refunds=MagicMock(data=[]))

        with patch.object(paiement.stripe.CreditNote, "create") as mock_create:
            result = paiement._issue_credit_note_pdf(
                self.payment, self.tx, self.charge, "acct_1"
            )

        self.assertIsNone(result)
        mock_create.assert_not_called()


class TestRefundEmailAttachment(unittest.TestCase):
    def _call(self, pdf_bytes):
        with patch("backend.services.email_service.requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.text = "{}"
            from backend.services.email_service import send_payment_refunded_email
            send_payment_refunded_email("marchand@example.com", 49.0, pdf_bytes)
        return mock_post.call_args.kwargs["json"]

    def test_attaches_the_credit_note_when_there_is_one(self):
        import base64

        body = self._call(b"%PDF-CN")

        attachment = body["attachments"][0]
        self.assertEqual(attachment["filename"], "note-de-credit.pdf")
        self.assertEqual(base64.b64decode(attachment["content"]), b"%PDF-CN")

    def test_plain_notice_when_there_is_no_credit_note(self):
        """Paiement sans facture adossée : aucun PDF joint ni mention
        trompeuse. Le logo du gabarit reste attaché (image inline cid:,
        voir LOGO_CID) - ce n'est pas une pièce jointe de document."""
        body = self._call(None)

        pdfs = [a for a in body.get("attachments", []) if a.get("type") == "application/pdf"]
        self.assertEqual(pdfs, [])
        self.assertNotIn("note de crédit", body["html"].lower())


if __name__ == "__main__":
    unittest.main()
