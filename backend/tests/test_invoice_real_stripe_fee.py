"""Frais Stripe sur les Factures/abonnements Connect (process_invoice_
paid_event, routes/webhook/stripe.py).

Avant le 2026-12-25, le flux factures/abonnements calculait TOUJOURS une
ESTIMATION (stripe_fee_is_estimated=True figé), même sur un compte en
fees_collector="stripe" où le vrai frais est disponible sur la charge -
constaté sur un compte réel (acct_1UiCht1BNrgAuQCJ) : deux paiements
Billing (une création d'abonnement, un règlement de facture) montraient
tous deux stripe_fee_is_estimated=True en base alors que leur
balance_transaction portait fee_details=[stripe_fee, application_fee]
exactement comme un paiement par lien ordinaire. Conséquence en cascade
côté frontend (transactions.js, xepayShare/commissionGlobale) : "Commission
Xepay" ressortait NÉGATIVE (commission - frais) et "Commission globale"
omettait le frais Stripe - les deux croyaient lire un compte resté sur
l'ancien modèle.

Le correctif relit _resolve_stripe_fee_amount (paiement.py), déjà utilisée
par process_checkout_session_payment, au lieu d'estimer sans condition -
testé ici avec les DEUX vrais fee_details relevés sur ce compte.

Le flag lui-même (et la colonne Payment.stripe_fee_is_estimated) a été
retiré le même jour : _resolve_stripe_fee_amount ne renvoie désormais plus
qu'un montant, jamais un couple (montant, est_une_estimation)."""
import unittest
from unittest.mock import MagicMock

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
    from backend.routes.webhook.paiement import _resolve_stripe_fee_amount
finally:
    _database.engine.connect = _real_engine_connect


def _balance_tx(fee_details):
    bt = MagicMock()
    bt.fee_details = []
    for t, amount_cents in fee_details:
        fd = MagicMock()
        fd.type, fd.amount = t, amount_cents
        bt.fee_details.append(fd)
    return bt


class ResolveStripeFeeAmountTests(unittest.TestCase):
    def test_lit_le_vrai_frais_sur_une_creation_d_abonnement(self):
        # txn_3UqPjW1BNrgAuQCJ0Pq0l32E, compte acct_1UiCht1BNrgAuQCJ.
        bt = _balance_tx([("stripe_fee", 105), ("application_fee", 78)])
        montant = _resolve_stripe_fee_amount("acct_1", bt, 26.0, "US")
        self.assertEqual(montant, 1.05)

    def test_lit_le_vrai_frais_sur_un_reglement_de_facture(self):
        # txn_3UqPgu1BNrgAuQCJ0Bs0yWvS, même compte.
        bt = _balance_tx([("application_fee", 56), ("stripe_fee", 79)])
        montant = _resolve_stripe_fee_amount("acct_1", bt, 17.0, "US")
        self.assertEqual(montant, 0.79)

    def test_sans_balance_transaction_rien_a_lire(self):
        """Pas encore de balance_transaction (trop tôt, ou l'appelant a
        volontairement passé None faute de l'avoir - voir has_balance_tx
        dans process_invoice_paid_event) : rien à estimer, None."""
        montant = _resolve_stripe_fee_amount("acct_1", None, 26.0, "US")
        self.assertIsNone(montant)

    def test_balance_transaction_sans_entree_stripe_fee_retombe_sur_l_estimation(self):
        """Seul vrai cas d'estimation : un compte resté en fees_collector=
        "application" (ancien modèle), où la balance_transaction existe
        mais sans ligne stripe_fee - aucune source fiable par transaction."""
        bt = _balance_tx([("application_fee", 78)])  # pas de ligne stripe_fee
        montant = _resolve_stripe_fee_amount("acct_1", bt, 26.0, "US")
        self.assertAlmostEqual(montant, 26.0 * 0.029 + 0.30, places=2)


if __name__ == "__main__":
    unittest.main()
