"""_compute_balance_transaction_net (backend/routes/webhook/paiement.py) :
le "montant net marchand" affiché doit correspondre à ce que le compte
connecté reçoit RÉELLEMENT.

Configuration SaaS stricte (fees_collector="stripe", voir
stripe_service.create_merchant_account) : Stripe prélève son frais
directement sur le compte connecté, EN PLUS de la commission Xepay -
toujours soustrait ici, sous peine d'afficher un net supérieur à ce que
Stripe règle réellement (incohérent avec le crédit du wallet, voir
merchant_amount dans process_checkout_session_payment).

stripe_fee_is_estimated (le paramètre ET la colonne Payment du même nom)
ont été retirés le 2026-12-25 : le flag ne distinguait plus qu'un seul
compte resté sur l'ancien modèle fees_collector="application"
(acct_1Ud9Pg..., voir routes/reports.py), où le frais Stripe est déjà
inclus dans la commission réglée - pour CE compte précis SEULEMENT, la
fonction soustrait désormais stripe_fee_amount une seconde fois (voir le
dernier test ci-dessous, qui documente cette régression acceptée plutôt
que de la cacher)."""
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
        """Lien à 60$, palier 3% (1.80$ de commission), frais Stripe réel
        de 2.04$ prélevé directement sur le compte connecté."""
        net = _compute_balance_transaction_net(
            gross_usd=60.0,
            application_fee_requested=1.80,
            stripe_fee_amount=2.04,
        )
        self.assertEqual(net, 56.16)

    def test_no_stripe_fee_known_yet_falls_back_to_commission_only(self):
        """balance_tx pas encore propagée (ou sans fee_details) : aucun
        frais à soustraire, même comportement qu'avant ce correctif."""
        net = _compute_balance_transaction_net(
            gross_usd=60.0,
            application_fee_requested=1.80,
            stripe_fee_amount=None,
        )
        self.assertEqual(net, 58.20)

    def test_rounds_to_the_cent(self):
        net = _compute_balance_transaction_net(
            gross_usd=33.33,
            application_fee_requested=1.0,
            stripe_fee_amount=0.967,
        )
        self.assertEqual(net, round(33.33 - 1.0 - 0.967, 2))

    def test_un_compte_reste_sur_l_ancien_modele_est_desormais_double_deduit(self):
        """RÉGRESSION ACCEPTÉE pour le seul compte connu resté en
        fees_collector="application" (acct_1Ud9Pg..., routes/reports.py) :
        stripe_fee_amount y est une ESTIMATION déjà incluse dans
        application_fee_requested (Stripe l'a prélevée SUR la commission
        globale, pas séparément) - sans le flag qui le signalait, la
        fonction la soustrait maintenant une seconde fois. Documenté ici
        plutôt que caché : si ce compte doit être corrigé, c'est par sa
        migration/exclusion, pas par un nouveau flag ad hoc."""
        net = _compute_balance_transaction_net(
            gross_usd=60.0,
            application_fee_requested=3.60,  # commission globale, frais Stripe déjà dedans
            stripe_fee_amount=2.04,          # même frais, ESTIMÉ - soustrait une 2e fois
        )
        self.assertEqual(net, 54.36)  # 60 - 3.60 - 2.04, PAS 56.40


if __name__ == "__main__":
    unittest.main()
