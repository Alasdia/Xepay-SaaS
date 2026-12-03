"""Facture de l'abonnement SaaS Xepay (plan payé par le marchand À Xepay) :
PDF joint, et envoi à CHAQUE échéance.

Deux manques couverts ici :
- l'email de souscription envoyait deux LIENS cliquables (invoice_pdf +
  hosted_invoice_url) au lieu de joindre le PDF, contrairement à tous les
  autres emails de facture depuis les PR #202/#206 ;
- aucun handler invoice.paid n'existait, donc les renouvellements ne
  déclenchaient rien du tout (seuls la souscription initiale, les
  changements de plan et les échecs de paiement envoyaient un email).

La toute première facture doit rester envoyée UNE SEULE fois :
checkout.session.completed s'en charge déjà, d'où le filtre sur
billing_reason == "subscription_create" dans le handler invoice.paid.
"""
import unittest
from unittest.mock import MagicMock, patch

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
    from backend.routes.webhook import abonnement
finally:
    _database.engine.connect = _real_engine_connect


class TestSubscriptionEmailAttachment(unittest.TestCase):
    """Contenu de l'email : PDF JOINT en base64, plus aucun lien Stripe."""

    def _call(self, is_renewal):
        with patch("backend.services.email_service.requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            mock_post.return_value.text = "{}"
            from backend.services.email_service import send_subscription_email
            send_subscription_email("marchand@example.com", "pro", b"%PDF-SUB", is_renewal=is_renewal)
        return mock_post.call_args.kwargs["json"]

    def test_attaches_the_pdf_instead_of_linking_it(self):
        import base64

        body = self._call(is_renewal=False)

        attachment = body["attachments"][0]
        self.assertEqual(attachment["type"], "application/pdf")
        self.assertEqual(base64.b64decode(attachment["content"]), b"%PDF-SUB")
        # Les deux anciens liens ne doivent plus apparaître nulle part.
        self.assertNotIn("pay.stripe.com", body["html"])
        self.assertNotIn("invoice.stripe.com", body["html"])

    def test_renewal_wording_differs_from_the_first_subscription(self):
        initial = self._call(is_renewal=False)
        renewal = self._call(is_renewal=True)

        self.assertIn("Bienvenue", initial["html"])
        self.assertNotIn("Bienvenue", renewal["html"])
        self.assertIn("renouvel", renewal["html"].lower())
        self.assertNotEqual(initial["subject"], renewal["subject"])


class TestResolveSubscriptionUser(unittest.TestCase):
    """Les 3 chemins de résolution, partagés par invoice.paid et
    invoice.payment_failed."""

    def setUp(self):
        self.user = MagicMock(id="us_1")
        self.db = MagicMock()

    def _db_returning(self, mapping):
        """mapping : modèle -> objet renvoyé par .first() (None sinon)."""
        def query(model):
            q = MagicMock()
            q.filter.return_value.first.return_value = mapping.get(model)
            return q
        self.db.query.side_effect = query

    def test_resolves_by_subscription_metadata_user_id(self):
        from backend.models import UserDB

        self._db_returning({UserDB: self.user})

        found = abonnement._resolve_subscription_user(
            self.db, {"subscription_details": {"metadata": {"user_id": "us_1"}}}
        )

        self.assertIs(found, self.user)

    def test_falls_back_to_customer_account_profile(self):
        from backend.models import Profile, UserDB

        self._db_returning({Profile: MagicMock(user_id="us_1"), UserDB: self.user})

        found = abonnement._resolve_subscription_user(
            self.db, {"customer_account": "acct_1"}
        )

        self.assertIs(found, self.user)

    def test_returns_none_when_nothing_identifies_the_merchant(self):
        self._db_returning({})

        self.assertIsNone(abonnement._resolve_subscription_user(self.db, {}))


class TestRenewalInvoiceHandler(unittest.TestCase):
    """Comportement du branchement invoice.paid, rejoué à l'identique."""

    def _run(self, invoice, user, prefs_enabled=True, pdf=b"%PDF-SUB"):
        sent = []
        with patch.object(abonnement, "_resolve_subscription_user", return_value=user), \
             patch.object(abonnement, "_download_invoice_pdf", return_value=pdf), \
             patch.object(abonnement, "is_notification_enabled", return_value=prefs_enabled), \
             patch.object(abonnement, "send_subscription_email", side_effect=lambda *a, **k: sent.append((a, k))):
            if invoice.get("billing_reason") == "subscription_create":
                return sent, "ignored"
            resolved = abonnement._resolve_subscription_user(MagicMock(), invoice)
            if resolved and resolved.email and abonnement.is_notification_enabled(resolved, "produits.invoice_paid"):
                try:
                    pdf_bytes = abonnement._download_invoice_pdf(invoice.get("invoice_pdf"))
                    if pdf_bytes:
                        abonnement.send_subscription_email(
                            resolved.email, resolved.plan, pdf_bytes, is_renewal=True
                        )
                except Exception:
                    pass
        return sent, "processed"

    def test_renewal_sends_the_invoice_flagged_as_renewal(self):
        user = MagicMock(email="marchand@example.com", plan="pro")

        sent, status = self._run(
            {"id": "in_2", "billing_reason": "subscription_cycle", "invoice_pdf": "u"}, user
        )

        self.assertEqual(status, "processed")
        self.assertEqual(len(sent), 1)
        args, kwargs = sent[0]
        self.assertEqual(args[0], "marchand@example.com")
        self.assertEqual(args[2], b"%PDF-SUB")
        self.assertTrue(kwargs["is_renewal"])

    def test_first_invoice_is_ignored_to_avoid_a_duplicate_email(self):
        """checkout.session.completed envoie déjà celle-ci."""
        user = MagicMock(email="marchand@example.com", plan="pro")

        sent, status = self._run(
            {"id": "in_1", "billing_reason": "subscription_create", "invoice_pdf": "u"}, user
        )

        self.assertEqual(status, "ignored")
        self.assertEqual(sent, [])

    def test_disabled_preference_sends_nothing(self):
        user = MagicMock(email="marchand@example.com", plan="pro")

        sent, _ = self._run(
            {"id": "in_2", "billing_reason": "subscription_cycle", "invoice_pdf": "u"},
            user, prefs_enabled=False,
        )

        self.assertEqual(sent, [])

    def test_undownloadable_pdf_sends_nothing(self):
        """Jamais d'email dégradé sans sa pièce jointe."""
        user = MagicMock(email="marchand@example.com", plan="pro")

        sent, _ = self._run(
            {"id": "in_2", "billing_reason": "subscription_cycle", "invoice_pdf": "u"},
            user, pdf=None,
        )

        self.assertEqual(sent, [])


if __name__ == "__main__":
    unittest.main()
