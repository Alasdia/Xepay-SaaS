"""Catalogue des événements webhook exposés publiquement.

Un intégrateur s'abonne à un événement depuis l'UI (WEBHOOK_EVENTS dans
frontend/pages/spa/views/api.js) et son serveur attend de le recevoir.
Toute dérive entre ce catalogue et ce que le backend émet réellement est
silencieuse et invisible côté Xepay :

- un événement proposé mais jamais émis fait attendre l'intégrateur
  indéfiniment (c'était le cas de withdrawal.failed, qui n'existait pas
  alors que withdrawal.done était proposé) ;
- un événement émis mais absent du catalogue est injoignable, puisque
  send_webhook_event filtre sur la liste souscrite (webhook.events).

D'où ce test de cohérence, volontairement basé sur une lecture des
sources : il n'existe aucune déclaration partagée entre le frontend
statique et le backend Python sur laquelle s'appuyer.
"""
import re
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_FRONTEND_VIEW = _ROOT / "frontend" / "pages" / "spa" / "views" / "api.js"
_EMITTERS = [
    _ROOT / "backend" / "routes" / "webhook" / "paiement.py",
    _ROOT / "backend" / "routes" / "webhook" / "stripe.py",
    _ROOT / "backend" / "routes" / "payout.py",
]

_EVENT_NAME = r'"([a-z]+\.[a-z_]+)"'


def _catalog() -> set[str]:
    """Événements proposés à l'abonnement (bloc WEBHOOK_EVENTS)."""
    source = _FRONTEND_VIEW.read_text(encoding="utf-8")
    block = source.split("const TEMPLATE")[0]
    return set(re.findall(_EVENT_NAME, block))


def _emitted() -> set[str]:
    """Événements réellement passés à send_webhook_event, sous ses trois
    formes d'appel : littéral, table de correspondance (abonnements) et
    ternaire (facture vs échéance d'abonnement).

    `(?:_blocking)?` : un appelant qui tourne DÉJÀ dans le pool de
    threads dédié aux appels externes (process_checkout_session_payment)
    appelle send_webhook_event_blocking plutôt que le point d'entrée
    async - l'événement est émis pareil, et doit rester compté ici."""
    found = set()
    for path in _EMITTERS:
        src = path.read_text(encoding="utf-8")
        found |= set(re.findall(
            r"send_webhook_event(?:_blocking)?[,(]\s*[^,]+,\s*\n?\s*" + _EVENT_NAME, src
        ))
        found |= set(re.findall(
            r'"customer\.subscription\.[a-z]+":\s*' + _EVENT_NAME, src
        ))
        found |= set(re.findall(
            r'"(subscription\.paid)" if source == "subscription" else "(invoice\.paid)"',
            src,
        )[0] if re.search(r'"subscription\.paid" if source', src) else [])
    return found


class TestPublicWebhookEventCatalog(unittest.TestCase):
    def setUp(self):
        self.catalog = _catalog()
        self.emitted = _emitted()
        # Garde-fou : si une des deux extractions casse (refactor de la
        # forme d'appel ou du catalogue), le test doit échouer bruyamment
        # au lieu de comparer deux ensembles vides.
        self.assertGreaterEqual(len(self.catalog), 10, "extraction du catalogue cassée")
        self.assertGreaterEqual(len(self.emitted), 10, "extraction des émissions cassée")

    def test_every_advertised_event_is_actually_emitted(self):
        """Un événement proposé mais jamais émis fait attendre
        l'intégrateur indéfiniment."""
        self.assertEqual(sorted(self.catalog - self.emitted), [])

    def test_every_emitted_event_is_subscribable(self):
        """send_webhook_event filtre sur la liste souscrite : un événement
        absent du catalogue ne peut jamais être reçu."""
        self.assertEqual(sorted(self.emitted - self.catalog), [])

    def test_the_withdrawal_pair_is_symmetric(self):
        """Régression : withdrawal.done existait sans son pendant d'échec."""
        self.assertIn("withdrawal.done", self.emitted)
        self.assertIn("withdrawal.failed", self.emitted)

    def test_subscription_lifecycle_is_covered(self):
        """La fonctionnalité d'abonnement marchand -> client existait
        (POST /stripe/connect/subscriptions) sans aucun événement."""
        for event in (
            "subscription.created",
            "subscription.paid",
            "subscription.updated",
            "subscription.canceled",
        ):
            self.assertIn(event, self.emitted)
            self.assertIn(event, self.catalog)


class TestSubscriptionEventMapping(unittest.TestCase):
    """La correspondance Stripe -> événement public est une table indexée
    par event_type : une entrée manquante lèverait un KeyError au milieu
    du handler, pas un simple oubli silencieux."""

    def test_the_three_stripe_subscription_events_are_mapped(self):
        src = (_ROOT / "backend" / "routes" / "webhook" / "stripe.py").read_text(encoding="utf-8")
        mapping = dict(re.findall(
            r'"(customer\.subscription\.[a-z]+)":\s*"([a-z]+\.[a-z_]+)"', src
        ))
        self.assertEqual(
            mapping,
            {
                "customer.subscription.created": "subscription.created",
                "customer.subscription.updated": "subscription.updated",
                "customer.subscription.deleted": "subscription.canceled",
            },
        )
        # Le handler ne dispatche que sur ces trois types (voir le tuple du
        # elif) : toute divergence entre le tuple et la table est un
        # KeyError en production.
        dispatched = re.search(
            r'elif event_type in \(\s*((?:\s*"customer\.subscription\.[a-z]+",?\s*)+)\)',
            src,
        )
        self.assertIsNotNone(dispatched, "tuple de dispatch des abonnements introuvable")
        self.assertEqual(
            set(re.findall(r'"(customer\.subscription\.[a-z]+)"', dispatched.group(1))),
            set(mapping),
        )


if __name__ == "__main__":
    unittest.main()
