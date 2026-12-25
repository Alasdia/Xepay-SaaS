"""Taux USD -> F CFA du site public (services/taux_marketing.py).

Ce taux ne sert QU'À L'AFFICHAGE marketing. Il ne touche ni au crédit du
solde marchand (table `exchange_rates`, routes/webhook/paiement.py) ni au
retrait (routes/payout.py, voir AVANT-LANCEMENT.md §11) - d'où une table
dédiée, `marketing_fx_rates`.

Les cas couverts sont ceux qui comptent pour une page marketing : elle
ne doit jamais afficher 0, jamais une case vide, jamais planter parce que
la BCE ne répond pas, et jamais gober une valeur aberrante.

La base garde le taux de RÉFÉRENCE (audit) ; la route sert le taux NET,
référence moins MARGE_CHANGE. La composition n'est jamais exposée.

Même recette que les autres tests du dossier : SQLite en mémoire, vrais
modèles. Le cas 1 appelle réellement la BCE (flux public, ~1,5 ko) ;
les autres neutralisent le réseau en pointant une URL qui n'existe pas.
"""
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# backend/routes/__init__.py ouvre une connexion réseau à la base de prod
# au moment de l'import du package - même neutralisation que les autres
# tests du dossier.
import backend.database as _database


class _NullConnection:
    def __enter__(self): return self
    def __exit__(self, *exc): return False
    def execute(self, *args, **kwargs): return None


_real_connect = _database.engine.connect
_database.engine.connect = lambda *a, **kw: _NullConnection()
try:
    from backend.models import MarketingFxRate
    from backend.services import taux_marketing as T
finally:
    _database.engine.connect = _real_connect

INJOIGNABLE = "https://bce-injoignable.invalid/eurofxref-daily.xml"

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
MarketingFxRate.__table__.create(bind=engine)
Session = sessionmaker(bind=engine)


class TauxMarketingTests(unittest.TestCase):
    def setUp(self):
        self.db = Session()
        self.db.query(MarketingFxRate).delete()
        self.db.commit()
        self.url_reelle = T.BCE_URL

    def tearDown(self):
        T.BCE_URL = self.url_reelle
        self.db.close()

    def _poser(self, taux, jour, age_heures):
        self.db.add(MarketingFxRate(
            paire="USD_XOF", taux=Decimal(taux), eur_usd=Decimal("1.0695"),
            date_bce=jour, source="BCE",
            recupere_le=datetime.now(timezone.utc) - timedelta(hours=age_heures)))
        self.db.commit()

    def test_la_bce_donne_un_taux_date(self):
        """655,957 (parité fixe XOF/EUR) divisé par le cours EUR/USD."""
        r = T.taux_courant(self.db)
        self.assertGreater(r["taux"], 0)
        self.assertGreater(r["eur_usd"], 0)
        self.assertFalse(r["repli"])
        self.assertEqual(r["source"], "BCE")
        date.fromisoformat(r["date"])          # une vraie date, pas une chaîne libre
        # Plage de bon sens : l'EUR/USD n'a jamais quitté 0,8 - 1,6.
        self.assertTrue(410 < r["taux"] < 820, r["taux"])

    def test_un_taux_frais_ne_redeclenche_pas_d_appel_reseau(self):
        self._poser("600.000", date(2026, 12, 24), age_heures=2)
        T.BCE_URL = INJOIGNABLE                # tout appel échouerait
        r = T.taux_courant(self.db)
        self.assertEqual(r["taux"], float(T._net(Decimal("600.000"))))
        self.assertFalse(r["repli"])

    def test_la_marge_est_retranchee_et_jamais_exposee(self):
        """La base garde la référence, le site reçoit le net. Ni la
        référence ni la marge ne doivent sortir dans la réponse : la page
        n'affiche qu'un taux, jamais sa composition."""
        self._poser("600.000", date(2026, 12, 24), age_heures=2)
        T.BCE_URL = INJOIGNABLE
        r = T.taux_courant(self.db)
        attendu = 600.0 * (1 - float(T.MARGE_CHANGE))
        self.assertAlmostEqual(r["taux"], attendu, places=2)
        self.assertLess(r["taux"], 600.0)
        self.assertEqual(float(self.db.query(MarketingFxRate).one().taux), 600.0)
        self.assertEqual(set(r), {"taux", "eur_usd", "date", "source", "repli"})

    def test_bce_injoignable_dernier_taux_connu_avec_sa_date(self):
        """Le cas qui compte : la page affiche quand même un taux daté."""
        self._poser("598.250", date(2026, 12, 22), age_heures=96)
        T.BCE_URL = INJOIGNABLE
        r = T.taux_courant(self.db)
        self.assertEqual(r["taux"], float(T._net(Decimal("598.250"))))
        self.assertEqual(r["date"], "2026-12-22")
        self.assertTrue(r["repli"])            # signalé comme non rafraîchi

    def test_valeur_aberrante_refusee_on_garde_l_ancienne(self):
        """Écart de plus de 5 % : on ne remplace pas, on alerte."""
        self._poser("400.000", date(2026, 12, 23), age_heures=48)
        r = T.taux_courant(self.db)            # la vraie BCE donne ~613
        self.assertEqual(r["taux"], float(T._net(Decimal("400.000"))))
        self.assertEqual(r["date"], "2026-12-23")
        self.assertEqual(self.db.query(MarketingFxRate).count(), 1)

    def test_jamais_zero_ni_vide_meme_table_vide_et_bce_muette(self):
        T.BCE_URL = INJOIGNABLE
        r = T.taux_courant(self.db)
        self.assertGreater(r["taux"], 0)
        self.assertTrue(r["date"])
        self.assertTrue(r["repli"])


if __name__ == "__main__":
    unittest.main()
