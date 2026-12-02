import unittest
import uuid
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Payment, Profile, UserDB, Wallet, WalletTransaction

# Même neutralisation que test_webhook_checkout_session_race.py :
# backend/routes/__init__.py ouvre une vraie connexion réseau à la base de
# prod (engine.connect()) au moment même de l'import du package.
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
    import backend.routes.webhook.paiement as paiement_module
finally:
    _database.engine.connect = _real_engine_connect

process_payment_link_invoice_paid = paiement_module.process_payment_link_invoice_paid

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

paiement_module.SessionLocal = TestingSessionLocal


def seed_merchant_and_payment(stripe_invoice_id="in_test_1", client_email="client@example.com"):
    db = TestingSessionLocal()
    merchant = UserDB(email=f"merchant-{uuid.uuid4().hex}@example.com", password="x")
    db.add(merchant)
    db.flush()
    db.add(Wallet(user_id=merchant.id, balance=0))
    db.add(Profile(user_id=merchant.id, stripe_account_id="acct_123"))
    payment = Payment(
        user_id=merchant.id,
        client_email=client_email,
        amount=100.0,
        currency="USD",
        status="paid",
        stripe_payment_intent_id="pi_test_1",
        stripe_invoice_id=stripe_invoice_id,
    )
    db.add(payment)
    db.commit()
    merchant_id, payment_id = merchant.id, payment.id
    db.close()
    return merchant_id, payment_id


class TestProcessPaymentLinkInvoicePaid(unittest.TestCase):
    @patch("backend.routes.webhook.paiement._download_invoice_pdf", return_value=b"%PDF-fake")
    @patch("backend.routes.webhook.paiement.send_merchant_invoice_email")
    @patch("backend.routes.webhook.paiement.send_payment_link_invoice_email")
    def test_sends_client_and_merchant_emails_without_crediting_wallet(
        self, mock_client_email, mock_merchant_email, mock_download,
    ):
        """Régression directe sur l'incident du 2026-11-29 (PR #196/#197,
        reverté) : l'Invoice auto-générée par invoice_creation sur la
        Checkout Session ne doit JAMAIS créditer le wallet - seulement
        envoyer les emails de facture, le crédit ayant déjà eu lieu sur
        checkout.session.completed."""
        merchant_id, payment_id = seed_merchant_and_payment()

        db = TestingSessionLocal()
        result = process_payment_link_invoice_paid(
            {
                "id": "in_test_1",
                "status": "paid",
                "invoice_pdf": "https://stripe.example/invoice.pdf",
                "hosted_invoice_url": "https://stripe.example/invoice",
                "metadata": {"payment_type": "payment_link"},
            },
            db,
        )
        db.close()

        self.assertEqual(result["status"], "sent")
        self.assertEqual(result["payment_id"], payment_id)
        mock_client_email.assert_called_once()
        mock_merchant_email.assert_called_once()
        # Le PDF est téléchargé une seule fois et JOINT aux deux emails -
        # aucun lien transmis à la place du fichier.
        mock_download.assert_called_once_with("https://stripe.example/invoice.pdf")
        self.assertEqual(mock_client_email.call_args.args[-1], b"%PDF-fake")
        self.assertEqual(mock_merchant_email.call_args.args[-1], b"%PDF-fake")

        db = TestingSessionLocal()
        tx_count = db.query(WalletTransaction).filter(
            WalletTransaction.user_id == merchant_id
        ).count()
        wallet = db.query(Wallet).filter(Wallet.user_id == merchant_id).first()
        db.close()

        self.assertEqual(tx_count, 0)
        self.assertEqual(wallet.balance, 0)

    @patch("backend.routes.webhook.paiement.send_merchant_invoice_email")
    @patch("backend.routes.webhook.paiement.send_payment_link_invoice_email")
    def test_raises_when_no_matching_payment_yet(
        self, mock_client_email, mock_merchant_email,
    ):
        """Constaté en prod le 2026-11-30 : invoice.paid peut arriver avant
        que process_checkout_session_payment (tâche de fond) ait fini de
        créer le Payment. Lever (plutôt que renvoyer un no-op silencieux)
        fait répondre 500 au webhook, et Stripe retente la livraison plus
        tard - quand le Payment existera."""
        db = TestingSessionLocal()
        with self.assertRaises(ValueError):
            process_payment_link_invoice_paid(
                {"id": "in_does_not_exist", "status": "paid"},
                db,
            )
        db.close()

        mock_client_email.assert_not_called()
        mock_merchant_email.assert_not_called()

    @patch("backend.routes.webhook.paiement._download_invoice_pdf", return_value=b"%PDF-fake")
    @patch("backend.routes.webhook.paiement.send_merchant_invoice_email")
    @patch("backend.routes.webhook.paiement.send_payment_link_invoice_email")
    def test_skips_client_email_when_no_client_email_on_payment(
        self, mock_client_email, mock_merchant_email, mock_download,
    ):
        seed_merchant_and_payment(stripe_invoice_id="in_test_2", client_email=None)

        db = TestingSessionLocal()
        result = process_payment_link_invoice_paid(
            {
                "id": "in_test_2",
                "status": "paid",
                "invoice_pdf": "https://stripe.example/invoice.pdf",
            },
            db,
        )
        db.close()

        self.assertEqual(result["status"], "sent")
        mock_client_email.assert_not_called()
        mock_merchant_email.assert_called_once()

    @patch("backend.routes.webhook.paiement._download_invoice_pdf", return_value=None)
    @patch("backend.routes.webhook.paiement.send_merchant_invoice_email")
    @patch("backend.routes.webhook.paiement.send_payment_link_invoice_email")
    def test_raises_without_sending_when_pdf_cannot_be_downloaded(
        self, mock_client_email, mock_merchant_email, mock_download,
    ):
        """Le PDF étant la pièce jointe elle-même, un email sans lui n'a
        aucun intérêt : on lève pour que Stripe retente la livraison,
        plutôt que d'envoyer une facture vide."""
        seed_merchant_and_payment(stripe_invoice_id="in_test_3")

        db = TestingSessionLocal()
        with self.assertRaises(ValueError):
            process_payment_link_invoice_paid(
                {
                    "id": "in_test_3",
                    "status": "paid",
                    "invoice_pdf": "https://stripe.example/invoice.pdf",
                },
                db,
            )
        db.close()

        mock_client_email.assert_not_called()
        mock_merchant_email.assert_not_called()


if __name__ == "__main__":
    unittest.main()
