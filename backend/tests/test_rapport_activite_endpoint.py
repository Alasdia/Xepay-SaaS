"""GET /reports/activite/pdf : le rapport d'activité mis en page.

Ce que l'agrégation seule (test_rapport_activite.py) ne couvre pas : la
route rend bien un PDF, TENTE une réconciliation Stripe (brut/commission/
frais, voir _reconcile_activite) sans jamais en dépendre pour servir le
document — un Stripe en échec marque juste le PDF non réconcilié, il ne
le bloque pas. Contrairement à /reports/pdf (récap de solde), aucun échec
Stripe ne renvoie d'erreur HTTP ici.

L'isolation par workspace est vérifiée aussi : un membre ne doit voir que
les paiements du workspace actif, jamais les siens propres (même faille
que celle corrigée dans _build_db_csv, voir routes/reports.py).

Même recette de stub de base que test_reports_reconciliation.py.
"""
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.database as _database
from backend.auth import get_current_user
from backend.database import Base, get_db
from backend.models import Payment, Profile, UserDB, WorkspaceUser


class _NullConnection:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *args, **kwargs):
        return None


_real = _database.engine.connect
_database.engine.connect = lambda *a, **kw: _NullConnection()
try:
    from backend.routes.reports import router as reports_router
finally:
    _database.engine.connect = _real

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

_actif = {"value": None}


def _get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_user():
    db = TestingSessionLocal()
    u = db.query(UserDB).filter(UserDB.id == _actif["value"]).first()
    db.close()
    return u


class RapportActiviteEndpointTests(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        self.owner = UserDB(email=f"o-{id(self)}@ex.com", password="x")
        self.membre = UserDB(email=f"m-{id(self)}@ex.com", password="x")
        self.db.add_all([self.owner, self.membre])
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.owner.id, role="owner"))
        self.db.add(WorkspaceUser(user_id=self.membre.id, workspace_id=self.owner.id, role="manager"))
        self.db.add(Profile(user_id=self.owner.id, full_name="Boutique Dakar",
                            stripe_account_id=f"acct_{id(self)}"))
        self.db.add(Payment(
            user_id=self.owner.id, client_email="client@ex.com", amount=420.0, currency="USD",
            status="paid", created_at=datetime(2026, 11, 12, tzinfo=timezone.utc),
            application_fee_requested=12.65, stripe_fee_amount=12.48,
            stripe_fee_is_estimated=False, payment_method_type="card", card_brand="visa",
        ))
        # Paiement PERSONNEL du membre : hors du workspace, jamais dans le rapport.
        self.db.add(Payment(
            user_id=self.membre.id, client_email="perso@ex.com", amount=9999.0, currency="USD",
            status="paid", created_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
        ))
        self.db.commit()
        _actif["value"] = self.owner.id

        app = FastAPI()
        app.include_router(reports_router)
        app.dependency_overrides[get_db] = _get_db
        app.dependency_overrides[get_current_user] = _get_user
        self.client = TestClient(app)

    def tearDown(self):
        self.db.query(Payment).delete()
        self.db.query(WorkspaceUser).delete()
        self.db.query(Profile).delete()
        self.db.query(UserDB).delete()
        self.db.commit()
        self.db.close()

    def _get(self, debut="2026-11-01", fin="2026-11-30", limite=True, workspace=None):
        # Le limiteur est fail-closed sans Redis (voir services/rate_limit.py) :
        # sans ce patch, tout renverrait 429 en test.
        # X-Workspace-Id porte le workspace ACTIF (voir get_membership) ; à
        # défaut, c'est celui de l'appelant.
        h = {"X-Workspace-Id": workspace or self.owner.id}
        with patch("backend.routes.reports.rate_limit_service.allow_attempt", return_value=limite):
            return self.client.get(
                f"/reports/activite/pdf?start_date={debut}&end_date={fin}", headers=h)

    def test_le_limiteur_est_respecte(self):
        self.assertEqual(self._get(limite=False).status_code, 429)

    def test_rend_un_pdf_avec_le_bon_nom_de_fichier(self):
        with patch("backend.routes.reports._reconcile_activite", return_value=True):
            r = self._get()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"), "la réponse n'est pas un PDF")
        self.assertGreater(len(r.content), 5000)
        self.assertIn("rapport_activite_2026-11-01_2026-11-30.pdf",
                      r.headers.get("content-disposition", ""))

    def test_stripe_en_echec_bloque_le_pdf(self):
        """Stripe injoignable (ou compte non éligible) : _reconcile_activite
        capture l'erreur et renvoie False (voir routes/reports.py) - la
        route doit alors REFUSER de servir le document, pas le rendre quand
        même. Demande explicite : un document financier ne doit jamais
        affirmer ce qu'il n'a pas pu vérifier."""
        import stripe as stripe_module
        with patch("backend.routes.reports._run_stripe_report",
                   side_effect=stripe_module.error.StripeError("indisponible")):
            r = self._get()
        self.assertEqual(r.status_code, 409)
        self.assertFalse(r.content.startswith(b"%PDF"))

    def test_divergence_bloque_le_pdf(self):
        """Même garantie quand Stripe RÉPOND mais que les montants ne
        collent pas (pas seulement quand Stripe est injoignable)."""
        with patch("backend.routes.reports._reconcile_activite", return_value=False) as reconcile_mock:
            r = self._get()
        self.assertEqual(r.status_code, 409)
        self.assertFalse(r.content.startswith(b"%PDF"))
        reconcile_mock.assert_called_once()

    def test_reconciliation_reussie_sert_le_pdf(self):
        with patch("backend.routes.reports._reconcile_activite", return_value=True) as reconcile_mock:
            r = self._get()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))
        reconcile_mock.assert_called_once()

    def test_le_rapport_porte_sur_le_workspace_pas_sur_l_appelant(self):
        """Un membre invité consulte le workspace du owner : le rapport doit
        porter sur LE WORKSPACE (420 $), jamais sur ses 9 999 $ personnels —
        la faille corrigée dans _build_db_csv, qui filtrait par utilisateur
        connecté plutôt que par workspace actif. Réconciliation forcée à
        True : ce test porte sur l'isolation, pas sur Stripe."""
        from datetime import date
        from backend.services.rapport_activite import collecter
        _actif["value"] = self.membre.id
        with patch("backend.routes.reports._reconcile_activite", return_value=True):
            r = self._get(workspace=self.owner.id)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))
        d = collecter(self.db, self.owner.id, date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(float(d["brut"]), 420.0)
        perso = collecter(self.db, self.membre.id, date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(float(perso["brut"]), 9999.0)   # bien séparés

    def test_un_etranger_au_workspace_est_refuse(self):
        etranger = UserDB(email=f"x-{id(self)}@ex.com", password="x")
        self.db.add(etranger)
        self.db.commit()
        _actif["value"] = etranger.id
        self.assertEqual(self._get(workspace=self.owner.id).status_code, 403)

    def test_dates_invalides_refusees(self):
        self.assertEqual(self._get("pas-une-date", "2026-11-30").status_code, 400)
        self.assertEqual(self._get("2026-11-30", "2026-11-01").status_code, 400)

    def test_periode_vide_rend_quand_meme_un_document(self):
        r = self._get("2026-01-01", "2026-01-31")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))



def _bt(id, type, amount, net, currency="usd", fee_details=()):
    """Une BalanceTransaction telle que l'SDK Stripe la renvoie : montants
    en CENTIMES, fee_details déjà peuplés (vérifié sur un compte réel :
    aucun `expand` n'est nécessaire)."""
    from unittest.mock import MagicMock
    bt = MagicMock()
    bt.id, bt.type, bt.amount, bt.net, bt.currency = id, type, amount, net, currency
    bt.fee_details = []
    for t, montant in fee_details:
        fd = MagicMock()
        fd.type, fd.amount = t, montant
        bt.fee_details.append(fd)
    return bt


def _page(data, has_more=False):
    from unittest.mock import MagicMock
    lot = MagicMock()
    lot.data, lot.has_more = data, has_more
    return lot


class TotauxStripeActiviteTests(unittest.TestCase):
    """_totaux_stripe_activite : reconstruit les totaux depuis les
    BalanceTransaction, seule source où la commission Xepay et le frais
    Stripe sont SÉPARÉS.

    Régression visée : le rapport balance_change_from_activity ne les
    sépare pas sur un compte connecté en charge directe - il n'émet
    aucune ligne platform_earning/fee, les deux prélèvements étant fondus
    dans la colonne "fee" de la charge. Vérifié sur acct_1UiCht1BNrgAuQCJ :
    la réconciliation d'avant lisait commission=0 et frais=0, donc
    échouait sur CHAQUE rapport contenant un paiement."""

    def _appel(self, pages):
        from datetime import date
        from backend.routes.reports import _totaux_stripe_activite
        with patch("stripe.BalanceTransaction.list", side_effect=pages) as m:
            totaux = _totaux_stripe_activite("acct_1", date(2026, 12, 2), date(2026, 12, 3), "USD")
        return totaux, m

    def test_separe_commission_et_frais_depuis_fee_details(self):
        # Les trois vraies charges relevées sur le compte de test.
        page = _page([
            _bt("txn_1", "charge", 6000, 5616, fee_details=[("stripe_fee", 204), ("application_fee", 180)]),
            _bt("txn_2", "payment", 7000, 6557, fee_details=[("application_fee", 210), ("stripe_fee", 233)]),
            _bt("txn_3", "payment", 4000, 3734, fee_details=[("stripe_fee", 146), ("application_fee", 120)]),
        ])
        totaux, _ = self._appel([page])
        self.assertEqual(totaux["brut"], Decimal("170"))
        self.assertEqual(totaux["commission"], Decimal("5.10"))
        self.assertEqual(totaux["frais"], Decimal("5.83"))
        self.assertEqual(totaux["net"], Decimal("159.07"))
        self.assertEqual(totaux["rembourse"], Decimal("0"))
        # Et la table du document s'additionne toujours.
        self.assertEqual(totaux["brut"] - totaux["commission"] - totaux["frais"], totaux["net"])

    def test_les_remboursements_comptent_en_valeur_absolue(self):
        page = _page([
            _bt("txn_1", "charge", 6000, 5616, fee_details=[("stripe_fee", 204), ("application_fee", 180)]),
            _bt("txn_2", "refund", -2000, -2000),
        ])
        totaux, _ = self._appel([page])
        self.assertEqual(totaux["rembourse"], Decimal("20"))
        self.assertEqual(totaux["brut"], Decimal("60"))      # le remboursement ne gonfle pas le brut
        self.assertEqual(totaux["net"], Decimal("36.16"))    # 56.16 - 20

    def test_les_virements_sortent_du_net_mais_pas_les_autres_imprevus(self):
        """Un payout déplace un solde déjà gagné : l'inclure fausserait le
        net. Un litige, lui, doit rester compté - c'est tout l'intérêt du
        garde-fou."""
        page = _page([
            _bt("txn_1", "charge", 6000, 5616, fee_details=[("stripe_fee", 204), ("application_fee", 180)]),
            _bt("txn_2", "payout", -5000, -5000),
            _bt("txn_3", "adjustment", -300, -300),
        ])
        totaux, _ = self._appel([page])
        self.assertEqual(totaux["net"], Decimal("53.16"))    # 56.16 - 3.00, le payout exclu

    def test_ignore_les_autres_devises(self):
        page = _page([
            _bt("txn_1", "charge", 6000, 5616, fee_details=[("stripe_fee", 204), ("application_fee", 180)]),
            _bt("txn_2", "charge", 9900, 9500, currency="eur", fee_details=[("stripe_fee", 400)]),
        ])
        totaux, _ = self._appel([page])
        self.assertEqual(totaux["brut"], Decimal("60"))
        self.assertEqual(totaux["net"], Decimal("56.16"))

    def test_pagine_jusqu_au_bout(self):
        p1 = _page([_bt("txn_1", "charge", 6000, 5616, fee_details=[("application_fee", 180)])], has_more=True)
        p2 = _page([_bt("txn_2", "charge", 4000, 3800, fee_details=[("application_fee", 120)])])
        totaux, m = self._appel([p1, p2])
        self.assertEqual(m.call_count, 2)
        self.assertEqual(totaux["brut"], Decimal("100"))
        self.assertEqual(totaux["commission"], Decimal("3"))
        # La 2e page repart après le dernier id de la 1re.
        self.assertEqual(m.call_args_list[1].kwargs["starting_after"], "txn_1")

    def test_periode_trop_volumineuse_refuse_plutot_que_de_tronquer(self):
        from datetime import date
        from backend.routes.reports import _totaux_stripe_activite, _TropDeTransactions
        toujours_plus = _page([_bt("txn_x", "charge", 100, 100)], has_more=True)
        with patch("stripe.BalanceTransaction.list", return_value=toujours_plus):
            with self.assertRaises(_TropDeTransactions):
                _totaux_stripe_activite("acct_1", date(2026, 12, 2), date(2026, 12, 3), "USD")

    def test_la_fenetre_couvre_la_derniere_journee_en_entier(self):
        """Régression : la période doit aller jusqu'à la fin du dernier
        jour, pas s'arrêter à son minuit (voir _bornes)."""
        from datetime import date, datetime, timezone
        _, m = self._appel([_page([])])
        cree = m.call_args_list[0].kwargs["created"]
        self.assertEqual(cree["gte"], int(datetime(2026, 12, 2, tzinfo=timezone.utc).timestamp()))
        self.assertEqual(cree["lt"], int(datetime(2026, 12, 4, tzinfo=timezone.utc).timestamp()))
        self.assertEqual((cree["lt"] - cree["gte"]) / 86400, 2)


class ReconcileActiviteTests(unittest.TestCase):
    def _profile(self):
        from backend.models import Profile
        return Profile(user_id="u1", stripe_account_id="acct_1")

    def _donnees(self, **surcharges):
        d = {"brut": Decimal("170"), "commission": Decimal("5.10"), "frais": Decimal("5.83"),
             "rembourse": Decimal("0"), "net": Decimal("159.07")}
        d.update(surcharges)
        return d

    def _reconcilie(self, donnees, totaux_stripe):
        from datetime import date
        from backend.routes.reports import _reconcile_activite
        with patch("backend.routes.reports._totaux_stripe_activite", return_value=totaux_stripe):
            return _reconcile_activite(None, self._profile(), "u1",
                                       date(2026, 12, 2), date(2026, 12, 3), "USD", donnees)

    def test_reconcilie_quand_tout_colle(self):
        self.assertTrue(self._reconcilie(self._donnees(), self._donnees()))

    def test_commission_divergente_bloque(self):
        self.assertFalse(self._reconcilie(self._donnees(), self._donnees(commission=Decimal("9"))))

    def test_frais_divergents_bloquent(self):
        self.assertFalse(self._reconcilie(self._donnees(), self._donnees(frais=Decimal("9"))))

    def test_remboursement_partiel_non_suivi_bloque(self):
        """Son montant n'est stocké nulle part côté Xepay : Stripe le voit,
        nous non - la réconciliation doit le repérer."""
        self.assertFalse(self._reconcilie(self._donnees(), self._donnees(rembourse=Decimal("20"))))

    def test_net_divergent_bloque_meme_si_les_quatre_collent(self):
        self.assertFalse(self._reconcilie(self._donnees(), self._donnees(net=Decimal("156.07"))))

    def test_erreur_stripe_bloque_sans_lever(self):
        from datetime import date
        import stripe as stripe_module
        from backend.routes.reports import _reconcile_activite
        with patch("backend.routes.reports._totaux_stripe_activite",
                   side_effect=stripe_module.error.StripeError("panne")):
            self.assertFalse(_reconcile_activite(None, self._profile(), "u1",
                                                 date(2026, 12, 2), date(2026, 12, 3), "USD", self._donnees()))

    def test_periode_trop_volumineuse_bloque_sans_lever(self):
        from datetime import date
        from backend.routes.reports import _reconcile_activite, _TropDeTransactions
        with patch("backend.routes.reports._totaux_stripe_activite", side_effect=_TropDeTransactions()):
            self.assertFalse(_reconcile_activite(None, self._profile(), "u1",
                                                 date(2026, 12, 2), date(2026, 12, 3), "USD", self._donnees()))


if __name__ == "__main__":
    unittest.main()
