"""count_unsynced_paid_orders : combien de commandes Shopify sont
RÉELLEMENT désynchronisées (payées chez Xepay, encore impayées chez
Shopify).

Ce compteur alimente l'avertissement de l'onglet Commerce. Le bouton
"Réessayer la synchronisation" existait déjà, mais rien n'indiquait
jamais qu'il fallait l'utiliser : une commande payée pouvait rester
affichée impayée sur Shopify indéfiniment, sans que personne le sache.

Le piège évité ici : compter les seules lignes sans date de synchro
ferait remonter toutes les commandes dont le client n'a tout simplement
pas encore payé - une fausse alerte permanente, pire que pas
d'indicateur. Le critère doit rester identique à celui de
reconcile_unsynced_shopify_payments (un Payment "paid" rattaché au Link).
"""
import unittest
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import (
    Link,
    Payment,
    ShopifyDraftOrderPayment,
    ShopifyOrderPayment,
    UserDB,
)
from backend.services.shopify_order_sync_service import count_unsynced_paid_orders

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)

SHOP = "ma-boutique.myshopify.com"
OTHER_SHOP = "autre-boutique.myshopify.com"


class TestCountUnsyncedPaidOrders(unittest.TestCase):
    def setUp(self):
        self.db = TestingSessionLocal()
        for model in (ShopifyDraftOrderPayment, ShopifyOrderPayment, Payment, Link, UserDB):
            self.db.query(model).delete()
        self.db.commit()
        self.merchant = UserDB(email="marchand@example.com", password="x")
        self.db.add(self.merchant)
        self.db.flush()
        self.db.commit()
        self.addCleanup(self.db.close)
        self._n = 0

    def _link(self, paid_on_xepay):
        link = Link(user_id=self.merchant.id, amount=10)
        self.db.add(link)
        self.db.flush()
        if paid_on_xepay:
            self.db.add(Payment(
                user_id=self.merchant.id, link_id=link.id,
                amount=10, currency="USD", status="paid",
            ))
        return link

    def _order(self, paid_on_xepay, synced, shop=SHOP):
        self._n += 1
        link = self._link(paid_on_xepay)
        self.db.add(ShopifyOrderPayment(
            shop_domain=shop,
            shopify_order_id=str(self._n),
            shopify_order_gid=f"gid://shopify/Order/{self._n}",
            link_id=link.id,
            merchant_id=self.merchant.id,
            marked_paid_at=datetime.now(timezone.utc) if synced else None,
        ))
        self.db.commit()

    def _draft_order(self, paid_on_xepay, synced):
        self._n += 1
        link = self._link(paid_on_xepay)
        self.db.add(ShopifyDraftOrderPayment(
            shop_domain=SHOP,
            draft_order_gid=f"gid://shopify/DraftOrder/{self._n}",
            link_id=link.id,
            merchant_id=self.merchant.id,
            completed_at=datetime.now(timezone.utc) if synced else None,
        ))
        self.db.commit()

    def test_counts_only_orders_paid_on_xepay_but_not_synced(self):
        self._order(paid_on_xepay=True, synced=False)
        self._order(paid_on_xepay=True, synced=False)
        self._order(paid_on_xepay=True, synced=True)

        self.assertEqual(
            count_unsynced_paid_orders(self.db, SHOP),
            {"orders": 2, "draft_orders": 0, "total": 2},
        )

    def test_an_order_the_customer_has_not_paid_is_not_a_desync(self):
        """Le faux positif à éviter : sans Payment "paid", la commande est
        simplement en attente du client, pas désynchronisée."""
        self._order(paid_on_xepay=False, synced=False)

        self.assertEqual(count_unsynced_paid_orders(self.db, SHOP)["total"], 0)

    def test_nothing_to_report_when_everything_is_synced(self):
        self._order(paid_on_xepay=True, synced=True)

        self.assertEqual(count_unsynced_paid_orders(self.db, SHOP)["total"], 0)

    def test_draft_orders_are_counted_too(self):
        self._draft_order(paid_on_xepay=True, synced=False)
        self._draft_order(paid_on_xepay=True, synced=True)
        self._order(paid_on_xepay=True, synced=False)

        self.assertEqual(
            count_unsynced_paid_orders(self.db, SHOP),
            {"orders": 1, "draft_orders": 1, "total": 2},
        )

    def test_another_shop_is_never_counted(self):
        self._order(paid_on_xepay=True, synced=False, shop=OTHER_SHOP)

        self.assertEqual(count_unsynced_paid_orders(self.db, SHOP)["total"], 0)
        self.assertEqual(count_unsynced_paid_orders(self.db, OTHER_SHOP)["total"], 1)


if __name__ == "__main__":
    unittest.main()
