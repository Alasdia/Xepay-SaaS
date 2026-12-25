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


if __name__ == "__main__":
    unittest.main()


class SumByReportingCategoryTests(unittest.TestCase):
    """_sum_by_reporting_category : reporting_category est une COLONNE
    renvoyée par balance_change_from_activity.itemized.7 (confirmé,
    docs.stripe.com/reports/reporting-categories), pas seulement un
    filtre de requête - un seul CSV suffit pour séparer charge (brut),
    platform_earning (commission Xepay) et fee (frais Stripe)."""

    def test_regroupe_et_somme_par_categorie(self):
        from backend.routes.reports import _sum_by_reporting_category
        csv_bytes = (
            "gross,reporting_category\n"
            "100.00,charge\n"
            "50.00,charge\n"
            "-4.50,platform_earning\n"
            "-4.65,fee\n"
        ).encode("utf-8")
        totals = _sum_by_reporting_category(csv_bytes, "gross")
        from decimal import Decimal
        self.assertEqual(totals["charge"], Decimal("150.00"))
        self.assertEqual(totals["platform_earning"], Decimal("-4.50"))
        self.assertEqual(totals["fee"], Decimal("-4.65"))

    def test_lignes_sans_categorie_ou_vides_ignorees(self):
        from backend.routes.reports import _sum_by_reporting_category
        csv_bytes = "gross,reporting_category\n,charge\n10.00,\nabc,charge\n".encode("utf-8")
        totals = _sum_by_reporting_category(csv_bytes, "gross")
        self.assertNotIn("charge", totals)   # seule ligne "charge" a un gross invalide/absent


class ReconcileActiviteTests(unittest.TestCase):
    """_reconcile_activite : compare la base à Stripe composante par
    composante (brut/commission/frais/remboursé, signe neutralisé) PLUS
    net contre le total Stripe TOUTES catégories confondues - ce dernier
    attrape ce que les quatre composantes ne modélisent pas (un litige,
    un ajustement...), voir le docstring de la fonction."""

    def _stripe_csv(self, brut, commission, frais, rembourse="0", autre=None):
        """`net` vaut `gross` pour chaque ligne (synthèse simplifiée, pas de
        second niveau de frais par ligne) : la somme des "net" reconstitue
        donc exactement gross_charge - commission - frais - remboursé,
        sauf quand `autre` ajoute une ligne hors des quatre catégories
        comparées - précisément ce que le total "net" doit détecter."""
        lignes = [(brut, "charge"), (f"-{commission}", "platform_earning"),
                 (f"-{frais}", "fee"), (f"-{rembourse}", "refund")]
        out = "gross,net,reporting_category\n"
        for gross, cat in lignes:
            out += f"{gross},{gross},{cat}\n"
        if autre is not None:
            montant, cat = autre
            out += f"{montant},{montant},{cat}\n"
        return out.encode("utf-8")

    def test_reconcilie_quand_tout_collait(self):
        from datetime import date
        from backend.routes.reports import _reconcile_activite
        from backend.models import Profile
        profile = Profile(user_id="u1", stripe_account_id="acct_1")
        donnees = {"brut": Decimal("150.00"), "commission": Decimal("4.50"),
                  "frais": Decimal("4.65"), "rembourse": Decimal("0"), "net": Decimal("140.85")}
        with patch("backend.routes.reports._clamp_activite_window", return_value=(0, 1)), \
             patch("backend.routes.reports._run_stripe_report",
                   return_value=self._stripe_csv("150.00", "4.50", "4.65")):
            self.assertTrue(_reconcile_activite(None, profile, "u1", date(2026, 11, 1), date(2026, 11, 30), "USD", donnees))

    def test_non_reconcilie_quand_un_seul_montant_diverge(self):
        from datetime import date
        from backend.routes.reports import _reconcile_activite
        from backend.models import Profile
        profile = Profile(user_id="u1", stripe_account_id="acct_1")
        donnees = {"brut": Decimal("150.00"), "commission": Decimal("4.50"),
                  "frais": Decimal("4.65"), "rembourse": Decimal("0"), "net": Decimal("140.85")}
        with patch("backend.routes.reports._clamp_activite_window", return_value=(0, 1)), \
             patch("backend.routes.reports._run_stripe_report",
                   return_value=self._stripe_csv("150.00", "9.00", "4.65")):  # commission divergente
            self.assertFalse(_reconcile_activite(None, profile, "u1", date(2026, 11, 1), date(2026, 11, 30), "USD", donnees))

    def test_remboursement_non_pris_en_compte_fait_diverger(self):
        """Un remboursement PARTIEL (montant non stocké côté Xepay, voir
        rapport_activite.collecter) apparaît chez Stripe mais pas dans
        donnees["rembourse"] : la réconciliation doit le repérer, ce
        n'est pas un faux positif."""
        from datetime import date
        from backend.routes.reports import _reconcile_activite
        from backend.models import Profile
        profile = Profile(user_id="u1", stripe_account_id="acct_1")
        donnees = {"brut": Decimal("150.00"), "commission": Decimal("4.50"),
                  "frais": Decimal("4.65"), "rembourse": Decimal("0"), "net": Decimal("140.85")}
        with patch("backend.routes.reports._clamp_activite_window", return_value=(0, 1)), \
             patch("backend.routes.reports._run_stripe_report",
                   return_value=self._stripe_csv("150.00", "4.50", "4.65", rembourse="20.00")):
            self.assertFalse(_reconcile_activite(None, profile, "u1", date(2026, 11, 1), date(2026, 11, 30), "USD", donnees))

    def test_net_diverge_meme_si_les_quatre_composantes_collent(self):
        """Une catégorie Stripe imprévue (ici fictive, "other_adjustment")
        ne fait partie d'AUCUNE des quatre composantes comparées : brut/
        commission/frais/remboursé collent tous, mais le total net,
        toutes catégories confondues, diverge - c'est exactement ce que
        cette comparaison supplémentaire doit attraper."""
        from datetime import date
        from backend.routes.reports import _reconcile_activite
        from backend.models import Profile
        profile = Profile(user_id="u1", stripe_account_id="acct_1")
        donnees = {"brut": Decimal("150.00"), "commission": Decimal("4.50"),
                  "frais": Decimal("4.65"), "rembourse": Decimal("0"), "net": Decimal("140.85")}
        with patch("backend.routes.reports._clamp_activite_window", return_value=(0, 1)), \
             patch("backend.routes.reports._run_stripe_report",
                   return_value=self._stripe_csv("150.00", "4.50", "4.65", autre=("-3.00", "other_adjustment"))):
            self.assertFalse(_reconcile_activite(None, profile, "u1", date(2026, 11, 1), date(2026, 11, 30), "USD", donnees))

    def test_erreur_stripe_rend_non_reconcilie_sans_lever(self):
        from datetime import date
        import stripe as stripe_module
        from backend.routes.reports import _reconcile_activite
        from backend.models import Profile
        profile = Profile(user_id="u1", stripe_account_id="acct_1")
        donnees = {"brut": Decimal("1"), "commission": Decimal("1"), "frais": Decimal("1"),
                  "rembourse": Decimal("0"), "net": Decimal("0")}
        with patch("backend.routes.reports._clamp_activite_window",
                   side_effect=stripe_module.error.StripeError("down")):
            self.assertFalse(_reconcile_activite(None, profile, "u1", date(2026, 11, 1), date(2026, 11, 30), "USD", donnees))


from decimal import Decimal  # noqa: E402  (utilisé par les classes ci-dessus)


class ClampActiviteWindowTests(unittest.TestCase):
    """_clamp_activite_window : la fenêtre envoyée à Stripe doit couvrir
    EXACTEMENT celle que rapport_activite.collecter a comptée en base.

    Régression visée : la fonction partagée _clamp_to_available_window
    reparse une date nue ("2026-11-30") en MINUIT, ce qui excluait toute
    la dernière journée côté Stripe alors que la base la compte en entier
    - un écart systématique, sur la quasi-totalité des périodes réelles.
    """

    def _report_type(self, dispo_debut, dispo_fin):
        from unittest.mock import MagicMock
        obj = MagicMock()
        obj.data_available_start = dispo_debut
        obj.data_available_end = dispo_fin
        return obj

    def test_la_fenetre_couvre_la_derniere_journee_en_entier(self):
        from datetime import date, datetime, timezone
        from backend.routes.reports import _clamp_activite_window
        debut, fin = date(2026, 11, 1), date(2026, 11, 30)
        # Stripe a tout consolidé, largement au-delà : aucun rognage.
        large_debut = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp())
        large_fin = int(datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp())
        with patch("stripe.reporting.ReportType.retrieve",
                   return_value=self._report_type(large_debut, large_fin)):
            start, end = _clamp_activite_window("t", "acct_1", debut, fin)
        # Le 1er à 00:00:00 UTC, et le 30 jusqu'à la toute fin de journée.
        self.assertEqual(start, int(datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp()))
        self.assertEqual(end, int(datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp()))
        # Soit très exactement 30 jours, pas 29.
        self.assertEqual((end - start) / 86400, 30)

    def test_periode_partiellement_non_consolidee_leve_un_message_actionnable(self):
        """Stripe n'a consolidé que jusqu'au 28 alors qu'on demande
        jusqu'au 30 : il ne faut PAS comparer un total Stripe tronqué à
        un total base complet (divergence garantie, diagnostic faux) -
        mais dire au marchand de choisir une date de fin plus ancienne."""
        from datetime import date, datetime, timezone
        from fastapi import HTTPException
        from backend.routes.reports import _clamp_activite_window
        dispo_debut = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp())
        dispo_fin = int(datetime(2026, 11, 28, tzinfo=timezone.utc).timestamp())
        with patch("stripe.reporting.ReportType.retrieve",
                   return_value=self._report_type(dispo_debut, dispo_fin)):
            with self.assertRaises(HTTPException) as ctx:
                _clamp_activite_window("t", "acct_1", date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("pas encore fini de consolider", ctx.exception.detail)
        self.assertIn("28/11/2026", ctx.exception.detail)

    def test_periode_entierement_hors_fenetre_le_dit_autrement(self):
        from datetime import date, datetime, timezone
        from fastapi import HTTPException
        from backend.routes.reports import _clamp_activite_window
        dispo_debut = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp())
        dispo_fin = int(datetime(2026, 2, 1, tzinfo=timezone.utc).timestamp())
        with patch("stripe.reporting.ReportType.retrieve",
                   return_value=self._report_type(dispo_debut, dispo_fin)):
            with self.assertRaises(HTTPException) as ctx:
                _clamp_activite_window("t", "acct_1", date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Aucune donnée Stripe", ctx.exception.detail)

    def test_message_de_non_consolidation_remonte_au_client_sans_devenir_un_409(self):
        """Le 400 précis ne doit PAS être absorbé en False par
        _reconcile_activite, sinon le marchand lirait "les chiffres ne
        correspondent pas" là où il s'agit juste d'attendre Stripe."""
        from datetime import date, datetime, timezone
        from fastapi import HTTPException
        from backend.routes.reports import _reconcile_activite
        from backend.models import Profile
        profile = Profile(user_id="u1", stripe_account_id="acct_1")
        donnees = {"brut": Decimal("1"), "commission": Decimal("0"), "frais": Decimal("0"),
                  "rembourse": Decimal("0"), "net": Decimal("1")}
        dispo_debut = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp())
        dispo_fin = int(datetime(2026, 11, 28, tzinfo=timezone.utc).timestamp())
        with patch("stripe.reporting.ReportType.retrieve",
                   return_value=self._report_type(dispo_debut, dispo_fin)):
            with self.assertRaises(HTTPException) as ctx:
                _reconcile_activite(None, profile, "u1", date(2026, 11, 1), date(2026, 11, 30), "USD", donnees)
        self.assertEqual(ctx.exception.status_code, 400)
