"""Part fixe par transaction (FIXED_FEE_CENTS), ajoutée le 2026-12-20.

Demande : "+0,05 $ sur chaque transaction, peu importe le seuil et le
moyen utilisé pour l'encaissement". Elle s'ajoute au pourcentage dégressif
de COMMISSION_TIERS, elle ne le remplace pas.

Ce qui est vérifié ici :
1. La part fixe s'applique à TOUS les paliers, y compris le plus bas
   (1,5%) - c'est le sens de "peu importe le seuil".
2. compute_application_fee_cents est le SEUL point de calcul : un appelant
   qui recomposerait "montant x taux" oublierait la part fixe, et c'est
   exactement le bug que ces tests doivent rendre impossible à réintroduire
   silencieusement.
3. Elle s'applique même à un micro-paiement, où elle pèse proportionnellement
   plus que le pourcentage - comportement voulu, mais qui doit rester un
   choix explicite et non une surprise.
"""
import unittest
from decimal import Decimal
from unittest.mock import patch

from backend.services import commission_service


class TestFixedFeeAppliesToEveryTier(unittest.TestCase):
    """La part fixe ne dépend pas du palier : elle s'ajoute identiquement
    au taux le plus élevé comme au plus bas."""

    def _fee_at_rate(self, rate: str, amount_cents: int) -> int:
        with patch.object(
            commission_service, "resolve_commission_rate", return_value=Decimal(rate)
        ):
            return commission_service.compute_application_fee_cents(None, "us_x", amount_cents)

    def test_every_tier_gets_the_same_fixed_part(self):
        # 100,00 $ -> le pourcentage varie, la part fixe non.
        for rate, pct_cents in [("0.03", 300), ("0.025", 250), ("0.02", 200), ("0.015", 150)]:
            with self.subTest(rate=rate):
                self.assertEqual(
                    self._fee_at_rate(rate, 10000),
                    pct_cents + commission_service.FIXED_FEE_CENTS,
                )

    def test_lowest_tier_is_not_exempt(self):
        """Le palier le plus bas est celui où l'oubli serait le plus
        tentant (gros volume, marchand attentif à ses frais)."""
        self.assertEqual(self._fee_at_rate("0.015", 10000), 150 + 5)

    def test_fixed_part_applies_to_a_micro_payment(self):
        """Sur 1,00 $ au taux le plus bas, la part fixe (5c) dépasse le
        pourcentage (1,5c). Voulu - mais que ça reste un choix assumé."""
        self.assertEqual(self._fee_at_rate("0.015", 100), 1 + 5)


class TestFixedFeeIsExposedToMerchants(unittest.TestCase):
    def test_public_helper_matches_the_constant(self):
        """La tuile Commission lit cette valeur plutôt que de la coder en
        dur : les deux ne doivent jamais pouvoir diverger."""
        self.assertEqual(
            commission_service.fixed_fee_cents(), commission_service.FIXED_FEE_CENTS
        )

    def test_tiers_stay_free_of_the_fixed_part(self):
        """commission_tiers_public ne renvoie QUE des pourcentages : la
        part fixe est un champ distinct, sinon le frontend l'afficherait
        comme un 5e palier."""
        for tier in commission_service.commission_tiers_public():
            self.assertEqual(set(tier), {"from", "rate"})
            self.assertLess(tier["rate"], 1)


class TestTiersRemainUnchanged(unittest.TestCase):
    """Garde-fou sur la règle de non-régression du module : la part fixe
    s'ajoute, elle ne devait modifier aucun taux existant."""

    def test_tiers_are_still_3_to_1_5_percent(self):
        rates = [float(rate) for _threshold, rate in commission_service.COMMISSION_TIERS]
        self.assertEqual(rates, [0.03, 0.025, 0.02, 0.015])

    def test_thresholds_are_still_sorted_ascending(self):
        thresholds = [t for t, _r in commission_service.COMMISSION_TIERS]
        self.assertEqual(thresholds, sorted(thresholds))


if __name__ == "__main__":
    unittest.main()
