"""Stripe Tax sur les encaissements d'un compte connecté.

Xepay encaisse en direct charge (`stripe_account=` sur chaque appel) : le
marchand est le vendeur de référence, donc c'est SON compte connecté qui
porte les réglages Stripe Tax (adresse d'origine + immatriculations) et
c'est lui le redevable de la taxe collectée - jamais la plateforme. Ce
module ne fait que répondre à "ce compte est-il prêt à collecter ?", pour
n'activer `automatic_tax` que là où Stripe peut réellement calculer.

Pourquoi conditionner plutôt qu'activer partout : `automatic_tax` sur un
compte sans adresse d'origine fait ÉCHOUER l'appel Stripe. Comme la
création de Checkout Session d'un lien de paiement est dans le chemin
critique côté payeur, l'activer sans condition casserait l'encaissement
de tous les marchands qui n'ont pas encore rempli leurs réglages
fiscaux. Toute erreur de lecture est donc traitée comme "pas prêt"
(fail-safe : on préfère ne pas collecter plutôt que refuser un paiement).
"""
import time

import stripe

# Durée de vie du cache mémoire. Évite un aller-retour Stripe à chaque
# ouverture d'un lien de paiement par un payeur. La péremption est
# inoffensive dans les deux sens : un négatif périmé ne fait que retarder
# la collecte de quelques minutes, et un positif périmé est rattrapé par
# le repli sans `automatic_tax` de stripe_service.create_checkout_session.
_CACHE_TTL_SECONDS = 300

# {stripe_account_id: (is_active, monotonic_deadline)}
_cache: dict[str, tuple[bool, float]] = {}


def is_tax_active(stripe_account_id: str) -> bool:
    """True seulement si Stripe Tax est réellement opérationnel sur ce
    compte connecté (`tax.Settings.status == "active"`, ce qui suppose au
    minimum une adresse d'origine renseignée). Un compte "pending" n'a
    pas d'adresse d'origine utilisable : Stripe lèverait au calcul."""
    if not stripe_account_id:
        return False

    cached = _cache.get(stripe_account_id)
    if cached and cached[1] > time.monotonic():
        return cached[0]

    try:
        settings = stripe.tax.Settings.retrieve(stripe_account=stripe_account_id)
        is_active = settings.get("status") == "active"
    except stripe.error.StripeError as e:
        print(f"⚠️ Lecture des réglages Stripe Tax impossible ({stripe_account_id}): {e}")
        return False

    _cache[stripe_account_id] = (is_active, time.monotonic() + _CACHE_TTL_SECONDS)
    return is_active


def automatic_tax_param(stripe_account_id: str) -> dict:
    """À splatter (`**`) sur un appel Stripe : pose `automatic_tax`
    uniquement si le compte peut collecter, sinon rien du tout (l'appel
    reste alors identique à ce qu'il était avant Stripe Tax)."""
    if is_tax_active(stripe_account_id):
        return {"automatic_tax": {"enabled": True}}
    return {}


def invalidate(stripe_account_id: str) -> None:
    """Oublie l'état mis en cache - appelé quand le marchand vient de
    toucher à ses réglages fiscaux, pour que le changement soit visible
    immédiatement plutôt qu'au bout du TTL."""
    _cache.pop(stripe_account_id, None)
