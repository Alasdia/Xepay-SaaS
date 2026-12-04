"""Édition et suppression d'une commande brouillon créée depuis Xepay et
PAS ENCORE PAYÉE (PATCH/DELETE /shopify/draft-orders/{gid}).

Avant ça, une commande créée par erreur était figée : ni modifiable, ni
supprimable depuis Xepay (seulement POST et GET existaient), et Shopify
n'offre pas d'"annulation" pour un brouillon (orderCancel ne vaut que
pour une vraie Order).

Les deux couplages critiques testés ici - ce sont eux qui font la
différence entre une fonctionnalité correcte et un bug d'argent :

1. PATCH doit reporter sur le Link Xepay le total recalculé par Shopify,
   sinon le client paie l'ancien montant pour une commande qui en attend
   un autre.
2. DELETE doit rendre le Link IMPAYABLE, sinon le client peut encore
   payer une commande qui n'existe plus côté Shopify : encaissement sans
   contrepartie. Le champ qui compte est `deleted` : GET /pay/{token}
   (routes/lien.py) ne teste que `deleted`, max_uses/paiements réussis et
   expires_at - jamais `active`, qui ne sert qu'à filtrer un export.
   Poser `active=False` seul n'aurait donc rien bloqué du tout.

Et le refus 409 ne se fie pas à completed_at seul : un paiement peut être
acquis sans que draftOrderComplete soit passé (cas de désynchronisation,
voir count_unsynced_paid_orders) - se fier à completed_at laisserait
supprimer une commande déjà payée.

Même harnais que test_shopify_draft_orders.py.
"""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.auth import get_current_user
from backend.database import Base, get_db
from backend.models import (
    Link,
    Payment,
    ShopifyDraftOrderPayment,
    ShopifyShop,
    UserDB,
    WorkspaceUser,
    generate_prefixed_id,
)
from backend.security import encrypt_secret
from backend.services.shopify_service import ShopifyAPIError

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
    from backend.routes.shopify import router as shopify_router
finally:
    _database.engine.connect = _real_engine_connect

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

_active_user_id = {"value": None}

GID = "gid://shopify/DraftOrder/42"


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
    app.include_router(shopify_router)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


class _Base(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        suffix = id(self)
        self.owner = UserDB(email=f"edit-owner-{suffix}@example.com", password="x")
        self.db.add(self.owner)
        self.db.flush()
        self.workspace_id = self.owner.id
        self.db.add(WorkspaceUser(user_id=self.owner.id, workspace_id=self.workspace_id, role="owner"))
        self.shop = f"edit-{suffix}.myshopify.com"
        self.db.add(ShopifyShop(
            shop_domain=self.shop, merchant_id=self.owner.id, access_token=encrypt_secret("shpat_fake"),
        ))

        self.link = Link(
            id=generate_prefixed_id("lk"),
            token=f"tok{suffix}",
            user_id=self.workspace_id,
            email="client@example.com",
            name="Commande Shopify",
            amount=49.90,
            currency="EUR",
            url="https://api.xepay.finance/pay/pl_abc",
            active=True,
            deleted=False,
            max_uses=1,
        )
        self.db.add(self.link)
        self.db.flush()
        self.record = ShopifyDraftOrderPayment(
            shop_domain=self.shop,
            draft_order_gid=GID,
            link_id=self.link.id,
            merchant_id=self.workspace_id,
        )
        self.db.add(self.record)
        self.db.commit()

        _active_user_id["value"] = self.owner.id
        self.client = TestClient(build_app())
        self.headers = {"X-Workspace-Id": self.workspace_id}
        self.addCleanup(self.db.close)

    def _mark_paid_via_payment(self):
        """Paiement acquis côté Xepay, mais draftOrderComplete pas encore
        passé : completed_at reste NULL (cas de désynchronisation)."""
        self.db.add(Payment(
            user_id=self.workspace_id, link_id=self.link.id,
            amount=49.90, currency="EUR", status="paid",
        ))
        self.db.commit()

    def _patch(self, price=59.90):
        return self.client.patch(
            f"/shopify/draft-orders/{GID}",
            headers=self.headers,
            json={"line_items": [{"title": "T-shirt", "price": price, "quantity": 2}]},
        )

    def _delete(self):
        return self.client.delete(f"/shopify/draft-orders/{GID}", headers=self.headers)


class TestUpdateDraftOrder(_Base):
    def test_reports_the_recalculated_total_on_the_xepay_link(self):
        """Le couplage critique : sans ça, le client paierait l'ancien
        montant pour une commande qui en attend un autre."""
        async def _update(*args, **kwargs):
            return {"id": GID, "totalPriceSet": {"shopMoney": {"amount": "119.80", "currencyCode": "EUR"}}}

        with patch("backend.routes.shopify.update_draft_order", side_effect=_update):
            res = self._patch()

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["amount"], 119.80)
        self.db.refresh(self.link)
        self.assertEqual(self.link.amount, 119.80)

    def test_keeps_the_same_payment_link(self):
        """L'email déjà reçu par le client doit continuer de fonctionner :
        même token, même URL."""
        original_url = self.link.url

        async def _update(*args, **kwargs):
            return {"id": GID, "totalPriceSet": {"shopMoney": {"amount": "119.80", "currencyCode": "EUR"}}}

        with patch("backend.routes.shopify.update_draft_order", side_effect=_update):
            res = self._patch()

        self.assertEqual(res.json()["pay_url"], original_url)
        self.db.refresh(self.link)
        self.assertEqual(self.link.url, original_url)

    def test_sends_the_full_line_item_list_to_shopify(self):
        """DraftOrderInput REMPLACE lineItems en bloc - la route doit
        transmettre la liste complète, jamais un delta."""
        captured = {}

        async def _update(shop, token, gid, line_items, **kwargs):
            captured["gid"] = gid
            captured["line_items"] = line_items
            captured["note"] = kwargs.get("note")
            return {"id": GID, "totalPriceSet": {"shopMoney": {"amount": "119.80", "currencyCode": "EUR"}}}

        with patch("backend.routes.shopify.update_draft_order", side_effect=_update):
            self._patch()

        self.assertEqual(captured["gid"], GID)
        self.assertEqual(captured["line_items"], [{"title": "T-shirt", "price": 59.90, "quantity": 2}])
        self.assertIn("Xepay", captured["note"])

    def test_refuses_when_already_completed(self):
        self.record.completed_at = datetime.now(timezone.utc)
        self.db.commit()

        with patch("backend.routes.shopify.update_draft_order") as mock_update:
            res = self._patch()

        self.assertEqual(res.status_code, 409)
        mock_update.assert_not_called()

    def test_refuses_when_paid_but_not_yet_synced(self):
        """Le cas que completed_at seul ne couvre pas : argent encaissé,
        draftOrderComplete pas encore passé."""
        self._mark_paid_via_payment()

        with patch("backend.routes.shopify.update_draft_order") as mock_update:
            res = self._patch()

        self.assertEqual(res.status_code, 409)
        mock_update.assert_not_called()

    def test_unknown_draft_order_is_404(self):
        with patch("backend.routes.shopify.update_draft_order") as mock_update:
            res = self.client.patch(
                "/shopify/draft-orders/gid://shopify/DraftOrder/999",
                headers=self.headers,
                json={"line_items": [{"title": "X", "price": 10, "quantity": 1}]},
            )

        self.assertEqual(res.status_code, 404)
        mock_update.assert_not_called()

    def test_shopify_refusal_leaves_the_link_untouched(self):
        async def _update(*args, **kwargs):
            raise ShopifyAPIError(200, "[{'message': 'refus'}]")

        with patch("backend.routes.shopify.update_draft_order", side_effect=_update):
            res = self._patch()

        self.assertEqual(res.status_code, 400)
        self.db.refresh(self.link)
        self.assertEqual(self.link.amount, 49.90)


class TestDeleteDraftOrder(_Base):
    def test_makes_the_xepay_link_unpayable(self):
        """Le couplage critique : sans ça, le client peut encore payer une
        commande supprimée côté Shopify. Vérifie `deleted` et PAS
        seulement `active` : GET /pay/{token} (routes/lien.py) ne teste
        que `deleted` - poser `active=False` seul n'aurait rien bloqué."""
        async def _delete(*args, **kwargs):
            return GID

        with patch("backend.routes.shopify.delete_draft_order", side_effect=_delete):
            res = self._delete()

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["deleted"])
        self.db.refresh(self.link)
        self.assertTrue(self.link.deleted)
        self.assertFalse(self.link.active)

    def test_shopify_refusal_keeps_the_link_payable(self):
        """Ordre volontaire : Shopify d'abord. Si la suppression échoue,
        la commande existe toujours et son lien doit rester payable."""
        async def _delete(*args, **kwargs):
            raise ShopifyAPIError(200, "[{'message': 'refus'}]")

        with patch("backend.routes.shopify.delete_draft_order", side_effect=_delete):
            res = self._delete()

        self.assertEqual(res.status_code, 400)
        self.db.refresh(self.link)
        self.assertFalse(self.link.deleted)

    def test_refuses_when_already_completed(self):
        self.record.completed_at = datetime.now(timezone.utc)
        self.db.commit()

        with patch("backend.routes.shopify.delete_draft_order") as mock_delete:
            res = self._delete()

        self.assertEqual(res.status_code, 409)
        mock_delete.assert_not_called()
        self.db.refresh(self.link)
        self.assertFalse(self.link.deleted)

    def test_refuses_when_paid_but_not_yet_synced(self):
        """Encaissement sans contrepartie évité : le client a payé, la
        commande ne doit pas pouvoir disparaître."""
        self._mark_paid_via_payment()

        with patch("backend.routes.shopify.delete_draft_order") as mock_delete:
            res = self._delete()

        self.assertEqual(res.status_code, 409)
        mock_delete.assert_not_called()
        self.db.refresh(self.link)
        self.assertFalse(self.link.deleted)

    def test_unknown_draft_order_is_404(self):
        with patch("backend.routes.shopify.delete_draft_order") as mock_delete:
            res = self.client.delete(
                "/shopify/draft-orders/gid://shopify/DraftOrder/999", headers=self.headers,
            )

        self.assertEqual(res.status_code, 404)
        mock_delete.assert_not_called()


class TestWorkspaceIsolation(_Base):
    def test_another_workspace_cannot_touch_this_draft_order(self):
        """Le brouillon appartient à un autre marchand : 404, jamais un
        409 ni un message qui révélerait son existence."""
        other = UserDB(email=f"other-{id(self)}@example.com", password="x")
        self.db.add(other)
        self.db.flush()
        self.db.add(WorkspaceUser(user_id=other.id, workspace_id=other.id, role="owner"))
        self.db.add(ShopifyShop(
            shop_domain=f"other-{id(self)}.myshopify.com",
            merchant_id=other.id,
            access_token=encrypt_secret("shpat_other"),
        ))
        self.db.commit()
        _active_user_id["value"] = other.id

        with patch("backend.routes.shopify.update_draft_order") as mock_update, \
             patch("backend.routes.shopify.delete_draft_order") as mock_delete:
            patch_res = self.client.patch(
                f"/shopify/draft-orders/{GID}",
                headers={"X-Workspace-Id": other.id},
                json={"line_items": [{"title": "X", "price": 10, "quantity": 1}]},
            )
            delete_res = self.client.delete(
                f"/shopify/draft-orders/{GID}", headers={"X-Workspace-Id": other.id},
            )

        self.assertEqual(patch_res.status_code, 404)
        self.assertEqual(delete_res.status_code, 404)
        mock_update.assert_not_called()
        mock_delete.assert_not_called()
        self.db.refresh(self.link)
        self.assertFalse(self.link.deleted)
        self.assertEqual(self.link.amount, 49.90)


if __name__ == "__main__":
    unittest.main()
