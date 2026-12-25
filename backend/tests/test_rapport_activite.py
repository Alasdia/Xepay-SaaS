"""Agrégats du rapport d'activité PDF (services/rapport_activite.py).

Les chiffres sont choisis pour que la table « du brut au net » du
document s'additionne à la main :

    4 860,00 brut
    −  90,00 remboursé  (un paiement entièrement remboursé)
    − 147,70 commission Xepay (comptée AUSSI sur le remboursé, la
                               politique ne la rend jamais)
    − 152,34 frais Stripe
    = 4 469,96 net

Même recette que les autres tests du dossier : SQLite en mémoire,
vrais modèles, aucun appel réseau.
"""
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Payment, Profile, Withdrawal, Wallet
from backend.services.rapport_activite import collecter

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

MARCHAND = "u_marchand"
DEBUT, FIN = date(2026, 11, 1), date(2026, 11, 30)


def _p(db, jour, montant, commission, frais, statut="paid", email="a@ex.com",
       moyen="card", marque="visa", devise="USD", heure=12):
    db.add(Payment(
        user_id=MARCHAND, client_email=email, amount=montant, currency=devise,
        status=statut, created_at=datetime(2026, 11, jour, heure, tzinfo=timezone.utc),
        application_fee_requested=commission, stripe_fee_amount=frais,
        stripe_fee_is_estimated=False, payment_method_type=moyen, card_brand=marque,
    ))


class RapportActiviteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = Session()
        db.query(Payment).delete()
        db.add(Profile(user_id=MARCHAND, full_name="Boutique Dakar"))
        # 4 paiements encaissés : 2 400 + 1 500 + 870 + 90 = 4 860
        _p(db, 3, 2400.00, 73.05, 75.90, email="moussa@ex.com", moyen="card", marque="visa")
        _p(db, 12, 1500.00, 45.05, 47.80, email="fatou@ex.com", moyen="apple_pay")
        _p(db, 20, 870.00, 26.15, 25.53, email="moussa@ex.com", moyen="link")
        # Remboursé en entier : le brut le compte, la commission aussi.
        _p(db, 25, 90.00, 3.45, 3.11, statut="refunded", email="haruto@ex.com", moyen="card", marque="mastercard")
        # Hors périmètre du rapport : autre devise, statut non encaissé.
        _p(db, 15, 999.00, 30.0, 30.0, devise="EUR")
        _p(db, 15, 999.00, 30.0, 30.0, statut="pending")
        # Octobre : hors du rapport, mais DANS la période de comparaison -
        # 999,00 + 3 264,16 = 4 263,16, soit +14 % pour les 4 860 de novembre.
        db.add(Payment(user_id=MARCHAND, amount=999.0, currency="USD", status="paid",
                       created_at=datetime(2026, 10, 15, tzinfo=timezone.utc),
                       application_fee_requested=30.0, stripe_fee_amount=30.0))
        db.add(Payment(user_id=MARCHAND, amount=3264.16, currency="USD", status="paid",
                       created_at=datetime(2026, 10, 20, tzinfo=timezone.utc),
                       application_fee_requested=0, stripe_fee_amount=0))
        db.add(Wallet(id="wa_1", user_id=MARCHAND))
        db.add(Withdrawal(user_id=MARCHAND, wallet_id="wa_1", amount=1740000,
                          reference="wd_1", status="success",
                          created_at=datetime(2026, 11, 28, tzinfo=timezone.utc)))
        db.commit()
        cls.r = collecter(db, MARCHAND, DEBUT, FIN)
        db.close()

    def test_la_table_s_additionne(self):
        r = self.r
        self.assertEqual(r["brut"], Decimal("4860.00"))
        self.assertEqual(r["rembourse"], Decimal("90.00"))
        self.assertEqual(r["commission"], Decimal("147.70"))
        self.assertEqual(r["frais"], Decimal("152.34"))
        self.assertEqual(r["net"], Decimal("4469.96"))
        self.assertEqual(r["brut"] - r["rembourse"] - r["commission"] - r["frais"], r["net"])

    def test_le_perimetre_exclut_ce_qui_n_est_pas_encaisse(self):
        # 4 paiements : les EUR, les pending et octobre sont dehors.
        self.assertEqual(self.r["nb_paiements"], 4)

    def test_variation_sur_la_periode_precedente_de_meme_duree(self):
        # Octobre ne doit compter QUE les 30 jours précédant le 1er novembre.
        self.assertIsNotNone(self.r["variation"])
        self.assertEqual(round(self.r["variation"]), 14)

    def test_moyens_de_paiement_resolus_et_ordonnes(self):
        noms = [m[0] for m in self.r["moyens"]]
        self.assertEqual(noms, ["Visa", "Apple Pay", "Link", "Mastercard"])
        # Les parts somment à 100 % du brut.
        self.assertAlmostEqual(sum(m[2] for m in self.r["moyens"]), 100.0, places=6)
        self.assertAlmostEqual(self.r["moyens"][0][2], 2400 / 4860 * 100, places=6)

    def test_meilleur_jour_et_serie_complete(self):
        self.assertEqual(len(self.r["jours"]), 30)          # 1 au 30 inclus
        self.assertEqual(self.r["meilleur_jour"][0], date(2026, 11, 3))
        self.assertEqual(self.r["meilleur_jour"][1], Decimal("2400.00"))

    def test_clients_regroupes_par_email(self):
        clients = self.r["clients"]
        self.assertEqual(clients[0][0], "moussa@ex.com")
        self.assertEqual(clients[0][1], 2)                   # 2 paiements
        self.assertEqual(clients[0][2], Decimal("3270.00"))  # 2400 + 870

    def test_retraits_restent_en_francs_cfa(self):
        self.assertEqual(self.r["retire_xof"], Decimal("1740000"))

    def test_titulaire_du_compte(self):
        self.assertEqual(self.r["titulaire"], "Boutique Dakar")


if __name__ == "__main__":
    unittest.main()
