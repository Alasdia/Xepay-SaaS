"""Déclaration "j'ai déjà une société" (profiles.llc_self_declared).

Depuis le retrait de Buildness, Xepay n'a plus aucune source de vérité
sur le fait qu'un marchand possède une société américaine : cette
déclaration est la seule, et c'est elle qui décide si le bandeau
"une société est nécessaire" reste affiché (spa/shared/llcBanner.js) ou
si les étapes d'activation Stripe/Verto prennent le relais
(spa/shared/postLlcOnboardingBanner.js).

Ce qui est vérifié ici :
1. GET /profile l'expose à TOUT membre (require_member) - un non-owner
   doit savoir où en est le workspace, même s'il ne peut pas déclarer.
2. PATCH /profile l'écrit, et seulement quand le champ est fourni :
   une mise à jour du nom/téléphone ne doit jamais la réinitialiser
   (même convention "seul un champ non-None est modifié" que le reste).
3. Elle est bien PERSISTÉE : c'est tout l'intérêt par rapport à un
   masquage local, qui serait perdu au prochain appareil.
"""
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.auth import get_current_user
from backend.models import UserDB, WorkspaceUser, Profile

# Même précaution que test_verto_routes.py : backend/routes/__init__.py
# ouvre une vraie connexion réseau à la base de prod à l'import du
# package - neutralisée le temps du seul import.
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
    from backend.routes.users import router as users_router
finally:
    _database.engine.connect = _real_engine_connect

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

_active_user_id = {"value": None}


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def override_get_current_user():
    db = TestingSessionLocal()
    user = db.query(UserDB).filter(UserDB.id == _active_user_id["value"]).first()
    db.close()
    return user


def build_app():
    app = FastAPI()
    app.include_router(users_router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


class TestLlcSelfDeclaration(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        owner = UserDB(email=f"llc-decl-{id(self)}@example.com", password="x")
        self.db.add(owner)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=owner.id, workspace_id=owner.id, role="owner"))
        self.db.add(Profile(user_id=owner.id, full_name="Fondateur", phone="+221700000000"))
        self.db.commit()
        self.owner_id = owner.id
        _active_user_id["value"] = owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.owner_id}

    def tearDown(self):
        self.db.close()

    def _profile_row(self):
        db = TestingSessionLocal()
        try:
            return db.query(Profile).filter(Profile.user_id == self.owner_id).first()
        finally:
            db.close()

    def test_defaults_to_not_declared(self):
        res = self.client.get("/profile", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        self.assertIs(res.json()["llc_self_declared"], False)

    def test_patch_records_the_declaration_and_persists_it(self):
        res = self.client.patch("/profile", headers=self.headers, json={"llc_self_declared": True})
        self.assertEqual(res.status_code, 200)
        self.assertIs(res.json()["llc_self_declared"], True)

        # Persistée en base, pas seulement renvoyée dans la réponse.
        self.assertIs(bool(self._profile_row().llc_self_declared), True)
        # Et relue par un GET ultérieur (ce que fait llcStatus.js au
        # prochain chargement de l'app).
        self.assertIs(self.client.get("/profile", headers=self.headers).json()["llc_self_declared"], True)

    def test_updating_name_never_resets_the_declaration(self):
        """Le piège de la convention "seul un champ non-None est modifié" :
        un PATCH qui ne parle que du nom ne doit pas remettre la
        déclaration à false et faire réapparaître le bandeau."""
        self.client.patch("/profile", headers=self.headers, json={"llc_self_declared": True})

        res = self.client.patch("/profile", headers=self.headers, json={"full_name": "Autre Nom"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["full_name"], "Autre Nom")
        self.assertIs(res.json()["llc_self_declared"], True)
        self.assertIs(bool(self._profile_row().llc_self_declared), True)

    def test_declaration_can_be_revoked(self):
        """Le marchand (ou le support) doit pouvoir revenir en arrière :
        une déclaration faite par erreur masquerait sinon définitivement
        l'information qu'une société est requise pour encaisser."""
        self.client.patch("/profile", headers=self.headers, json={"llc_self_declared": True})
        res = self.client.patch("/profile", headers=self.headers, json={"llc_self_declared": False})
        self.assertIs(res.json()["llc_self_declared"], False)
        self.assertIs(bool(self._profile_row().llc_self_declared), False)


if __name__ == "__main__":
    unittest.main()
