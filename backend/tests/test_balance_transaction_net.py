"""_compute_balance_transaction_net (backend/routes/webhook/paiement.py) :
le "montant net marchand" affiché doit correspondre à ce que le compte
connecté reçoit RÉELLEMENT, sous les deux configurations de responsabilité
possibles (voir stripe_service.create_merchant_account) :

- fees_collector="application" (ancien modèle, comptes historiques) :
  Stripe prélève son frais SUR la commission globale elle-même - le net
  marchand ne soustrait donc la commission globale qu'une fois, jamais
  le frais Stripe en plus. stripe_fee_amount n'y est alors qu'une
  ESTIMATION d'affichage (stripe_fee_is_estimated=True), jamais prélevée
  réellement sur CETTE balance_transaction.

- fees_collector="stripe" (config SaaS actuelle, PR #207/#213) : Stripe
  prélève son frais directement sur le compte connecté, EN PLUS de la
  commission - un frais RÉEL et non estimé (stripe_fee_is_estimated=False)
  signale ce cas, et doit être soustrait en plus, sous peine d'afficher
  un net supérieur à ce que Stripe règle réellement (incohérent avec le
  crédit du wallet, voir merchant_amount dans
  process_checkout_session_payment, qui fait déjà cette distinction).

Avant ce correctif, le net affiché valait toujours gross - commission,
sans distinction - correct seulement dans le premier cas.
"""
import unittest

# backend/routes/__init__.py ouvre une vraie connexion réseau à la base de
# prod (engine.connect()) au moment même de l'import du package - même
# neutralisation que test_webhook_checkout_session_race.py.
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
    from backend.routes.webhook.paiement import _compute_balance_transaction_net
finally:
    _database.engine.connect = _real_engine_connect


class TestComputeBalanceTransactionNet(unittest.TestCase):
    def test_real_stripe_fee_is_deducted_in_addition_to_the_commission(self):
        """Cas réel qui a motivé ce correctif : lien à 60$, palier 3%
        (1.80$ de commission), frais Stripe réel de 2.04$ prélevé
        directement sur le compte connecté (fees_collector="stripe")."""
        net = _compute_balance_transaction_net(
            gross_usd=60.0,
            application_fee_requested=1.80,
            stripe_fee_amount=2.04,
            stripe_fee_is_estimated=False,
        )
        self.assertEqual(net, 56.16)

    def test_estimated_stripe_fee_is_never_deducted_twice(self):
        """fees_collector="application" : le frais Stripe sort de la
        commission elle-même (déjà réglée par Stripe au Connect), jamais
        du solde du marchand - une estimation d'affichage ne doit pas
        réduire le net une seconde fois."""
        net = _compute_balance_transaction_net(
            gross_usd=60.0,
            application_fee_requested=3.60,
            stripe_fee_amount=2.04,
            stripe_fee_is_estimated=True,
        )
        self.assertEqual(net, 56.40)  # 60 - 3.60, jamais - 2.04 en plus

    def test_no_stripe_fee_known_yet_falls_back_to_commission_only(self):
        """balance_tx pas encore propagée (ou sans fee_details) : aucun
        frais à soustraire, même comportement qu'avant ce correctif."""
        net = _compute_balance_transaction_net(
            gross_usd=60.0,
            application_fee_requested=1.80,
            stripe_fee_amount=None,
            stripe_fee_is_estimated=None,
        )
        self.assertEqual(net, 58.20)

    def test_rounds_to_the_cent(self):
        net = _compute_balance_transaction_net(
            gross_usd=33.33,
            application_fee_requested=1.0,
            stripe_fee_amount=0.967,
            stripe_fee_is_estimated=False,
        )
        self.assertEqual(net, round(33.33 - 1.0 - 0.967, 2))


if __name__ == "__main__":
    unittest.main()
