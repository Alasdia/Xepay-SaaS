import unittest
from unittest.mock import MagicMock

# backend/routes/__init__.py ouvre une vraie connexion réseau à la base de
# prod (engine.connect()) au moment même de l'import du package — neutralisé
# le temps du seul import, même technique que les autres tests de ce module.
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

_compute_partial_refund_update = paiement_module._compute_partial_refund_update


def _fake_refund(refund_id, amount_cents, created=1000):
    r = MagicMock()
    r.id = refund_id
    r.amount = amount_cents
    r.created = created
    return r


class TestComputePartialRefundUpdate(unittest.TestCase):
    """BUG CRITIQUE (voir conversation du 2026-11-29) : un remboursement
    partiel débitait tx.amount EN ENTIER (pas le montant réellement
    remboursé) et passait tx.status à "refunded" dès le premier
    remboursement, bloquant tout remboursement partiel suivant."""

    def test_full_refund_amount_debited_not_total_tx_amount(self):
        # Paiement de 100 USD net marchand, remboursement partiel de 30 USD
        # (3000 cents) - seul ce montant doit être débité, pas les 100.
        update = _compute_partial_refund_update(
            tx_amount=100.0,
            tx_refund_id=None,
            latest_refund=_fake_refund("re_1", amount_cents=3000),
            charge_fully_refunded=False,
            rate_used=1,
        )
        self.assertIsNotNone(update)
        self.assertEqual(update["refund_amount_local"], 30)
        self.assertEqual(update["new_tx_amount"], 70.0)
        self.assertEqual(update["new_status"], "partially_refunded")
        self.assertEqual(update["refund_id"], "re_1")

    def test_rate_used_applied_to_convert_refund_amount(self):
        # Même refund de 30 USD, mais converti en XOF (rate_used=600) -
        # comme le crédit initial (Payment.rate_used), jamais recalculé.
        update = _compute_partial_refund_update(
            tx_amount=60000.0,
            tx_refund_id=None,
            latest_refund=_fake_refund("re_1", amount_cents=3000),
            charge_fully_refunded=False,
            rate_used=600,
        )
        self.assertEqual(update["refund_amount_local"], 18000)
        self.assertEqual(update["new_tx_amount"], 42000.0)

    def test_second_partial_refund_is_still_processed(self):
        """Avant le correctif : un 2e remboursement partiel ne débitait
        plus rien, car la garde était `tx.status != "refunded"` (déjà
        passé à "refunded" par erreur dès le 1er). L'idempotence se fait
        maintenant sur refund.id : un refund.id DIFFÉRENT du précédent doit
        toujours être traité, même si tx.status vaut déjà
        "partially_refunded"."""
        first = _compute_partial_refund_update(
            tx_amount=100.0, tx_refund_id=None,
            latest_refund=_fake_refund("re_1", amount_cents=3000),
            charge_fully_refunded=False, rate_used=1,
        )
        second = _compute_partial_refund_update(
            tx_amount=first["new_tx_amount"], tx_refund_id=first["refund_id"],
            latest_refund=_fake_refund("re_2", amount_cents=2000),
            charge_fully_refunded=False, rate_used=1,
        )
        self.assertIsNotNone(second)
        self.assertEqual(second["refund_amount_local"], 20)
        self.assertEqual(second["new_tx_amount"], 50.0)
        self.assertEqual(second["new_status"], "partially_refunded")

    def test_same_refund_id_is_ignored_idempotent(self):
        """Un même refund.id déjà appliqué (webhook redélivré/dupliqué) ne
        doit JAMAIS redébiter le wallet une seconde fois."""
        update = _compute_partial_refund_update(
            tx_amount=70.0, tx_refund_id="re_1",
            latest_refund=_fake_refund("re_1", amount_cents=3000),
            charge_fully_refunded=False, rate_used=1,
        )
        self.assertIsNone(update)

    def test_full_refund_confirmed_by_stripe_sets_refunded_status(self):
        update = _compute_partial_refund_update(
            tx_amount=100.0, tx_refund_id=None,
            latest_refund=_fake_refund("re_1", amount_cents=10000),
            charge_fully_refunded=True, rate_used=1,
        )
        self.assertEqual(update["new_status"], "refunded")

    def test_cumulative_partial_refunds_reaching_zero_sets_refunded_status(self):
        # object_data.refunded peut rester False chez Stripe tant que la
        # Charge elle-même n'est pas marquée refunded=true, mais notre
        # solde interne (tx.amount) peut déjà être tombé à 0/en dessous.
        update = _compute_partial_refund_update(
            tx_amount=20.0, tx_refund_id="re_1",
            latest_refund=_fake_refund("re_2", amount_cents=2000),
            charge_fully_refunded=False, rate_used=1,
        )
        self.assertEqual(update["new_tx_amount"], 0.0)
        self.assertEqual(update["new_status"], "refunded")

    def test_no_refund_data_returns_none(self):
        update = _compute_partial_refund_update(
            tx_amount=100.0, tx_refund_id=None, latest_refund=None,
            charge_fully_refunded=False, rate_used=1,
        )
        self.assertIsNone(update)


if __name__ == "__main__":
    unittest.main()
