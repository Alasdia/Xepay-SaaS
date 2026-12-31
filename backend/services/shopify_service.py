"""Pont Shopify pour l'app "Xepay Sync" (voir routes/shopify.py,
models.ShopifyShop) - orchestration des paiements Xepay et liaison des
commandes/factures aux métadonnées Stripe Connect pour une boutique
Shopify connectée.

NON VÉRIFIÉ contre un vrai appel sandbox (contrairement à
services/doola_service.py, qui a pu être vérifié avec de vraies clés) :
aucune app Shopify Partner n'existe encore pour ce projet. L'algorithme
de vérification HMAC OAuth et le endpoint d'échange de code ci-dessous
suivent l'implémentation de référence documentée par Shopify
(shopify.dev/docs/apps/auth/oauth) - à re-vérifier dès que de vraies
clés SHOPIFY_CLIENT_ID/SHOPIFY_CLIENT_SECRET sont disponibles, même
démarche que doola (doc d'abord, inspection de vrais appels ensuite).

Client HTTP asynchrone (httpx.AsyncClient), même convention que
doola_service.py - PAS de retry automatique ici contrairement à
_request() côté doola : un "code" d'autorisation OAuth est à usage
UNIQUE, le rejouer après un éventuel timeout côté client (qui aurait pu
malgré tout être traité côté Shopify) consommerait un code déjà utilisé
et renverrait une erreur non représentative - une seule tentative, à
l'appelant (routes/shopify.py) de renvoyer une erreur claire (502) sans
retenter automatiquement."""

import base64
import hashlib
import hmac
import logging
import os
import re
from urllib.parse import urlencode

import httpx

logger = logging.getLogger(__name__)

SHOPIFY_CLIENT_ID = os.getenv("SHOPIFY_CLIENT_ID")
SHOPIFY_CLIENT_SECRET = os.getenv("SHOPIFY_CLIENT_SECRET")
SHOPIFY_REDIRECT_URI = os.getenv("SHOPIFY_REDIRECT_URI", "https://api.xepay.finance/auth/shopify/callback")
# Doit rester IDENTIQUE aux scopes déclarés dans le Partner Dashboard pour
# "Xepay Sync" - read_customers/write_customers ajoutés le 2026-11-24,
# write_draft_orders ajouté le 2026-11-28 (commande créée depuis le
# dashboard Xepay, voir create_draft_order/complete_draft_order
# plus bas).
# IMPORTANT : ce changement ne s'applique QU'AUX NOUVELLES autorisations -
# une boutique
# déjà connectée (Connect0/Connect1) garde le token émis avec l'ANCIEN
# jeu de scopes tel quel ; elle doit être reconnectée (GET /shopify/
# install, Paramètres > Shopify) pour que Shopify émette un nouveau
# token couvrant read_customers/write_draft_orders (OAuth Shopify : le
# scope d'un token déjà émis ne s'étend jamais rétroactivement,
# re-consentement obligatoire). Un scope demandé ici mais absent du
# Partner Dashboard ferait échouer /admin/oauth/authorize côté Shopify -
# AJOUTER write_draft_orders au Partner Dashboard AVANT de déployer ce
# changement, sinon toute nouvelle connexion échouerait.
SHOPIFY_SCOPES = os.getenv(
    "SHOPIFY_SCOPES",
    "read_orders,write_orders,read_products,write_products,read_customers,write_customers,write_draft_orders",
)
SHOPIFY_TIMEOUT_SECONDS = 10
# Version d'API Admin GraphQL - voir shopify.dev, une release stable par
# trimestre (format AAAA-MM). Doit être mise à jour périodiquement (Shopify
# retire les anciennes versions ~1 an après leur sortie), jamais "latest"
# en dur (casserait silencieusement si Shopify change le schéma).
SHOPIFY_API_VERSION = os.getenv("SHOPIFY_API_VERSION", "2025-01")
# URL de callback du webhook orders/create (routes/webhook/shopify.py) -
# enregistrée automatiquement (register_order_webhook) juste après chaque
# échange OAuth réussi, jamais à configurer à la main dans le Partner
# Dashboard (contrairement à SHOPIFY_REDIRECT_URI, qui EST dans le Partner
# Dashboard - ce sont deux URLs différentes, pas à confondre).
SHOPIFY_ORDERS_WEBHOOK_URL = os.getenv(
    "SHOPIFY_ORDERS_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/orders-create"
)
# Topic de cycle de vie (ajouté le 2026-11-28) - AUCUN mirroring de
# données Shopify (produits/commandes/clients) : le marchand préfère
# explicitement tout lire en direct via l'API, jamais une copie côté
# Xepay (discussion du 2026-11-28, revient sur un chantier de mirroring
# complet construit puis annulé le même jour). Ce topic ne notifie
# qu'un changement d'ÉTAT DE CONNEXION propre à Xepay (voir
# ShopifyShop.uninstalled_at), pas une donnée Shopify.
SHOPIFY_APP_UNINSTALLED_WEBHOOK_URL = os.getenv(
    "SHOPIFY_APP_UNINSTALLED_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/app-uninstalled"
)
# Topics "centre de notifications" (ajoutés le 2026-11-28, voir
# models.Notification) - demande explicite de l'utilisateur : savoir
# quand un produit/client/commande est créé DIRECTEMENT sur la
# boutique Shopify (jamais depuis le dashboard Xepay, qui lui utilise
# les toasts). AUCUN mirroring : seul un évènement ponctuel (titre/
# résumé figés au moment reçu) est créé, jamais une copie synchronisée
# du produit/client - voir routes/webhook/shopify.py.
SHOPIFY_PRODUCTS_CREATE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_PRODUCTS_CREATE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/products-create"
)
SHOPIFY_CUSTOMERS_CREATE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_CUSTOMERS_CREATE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/customers-create"
)
# Modification/suppression (ajoutés le 2026-11-28, même esprit que les
# topics *_CREATE ci-dessus - demande explicite : le marchand n'était
# notifié QUE des créations, jamais des modifications/suppressions
# faites directement sur sa boutique). PRODUCTS_UPDATE/CUSTOMERS_UPDATE
# renvoient l'objet complet (même forme que *_CREATE) ; PRODUCTS_DELETE/
# CUSTOMERS_DELETE/ORDERS_DELETE ne renvoient QUE l'id (confirmé contre
# la doc officielle Shopify le 2026-11-28) - jamais un titre/nom/email à
# afficher pour ceux-là. ORDERS_UPDATED (pas "ORDERS_UPDATE", seul topic
# commande au nom irrégulier) notifie TOUTE modification de commande
# (fulfillment, adresse, statut financier...), sans distinction - une
# détection fine du "vient de passer payée" exigerait de connaître
# l'état PRÉCÉDENT de la commande, donc un mirroring partiel ; hors de
# question (voir discussion du 2026-11-28). Le paiement via Xepay reste
# notifié spécifiquement ailleurs (sync_order_paid_with_shopify/
# sync_draft_order_paid_with_shopify, services/
# shopify_order_sync_service.py), jamais via ce topic générique.
SHOPIFY_PRODUCTS_UPDATE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_PRODUCTS_UPDATE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/products-update"
)
SHOPIFY_PRODUCTS_DELETE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_PRODUCTS_DELETE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/products-delete"
)
SHOPIFY_CUSTOMERS_UPDATE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_CUSTOMERS_UPDATE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/customers-update"
)
SHOPIFY_CUSTOMERS_DELETE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_CUSTOMERS_DELETE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/customers-delete"
)
SHOPIFY_ORDERS_UPDATED_WEBHOOK_URL = os.getenv(
    "SHOPIFY_ORDERS_UPDATED_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/orders-updated"
)
SHOPIFY_ORDERS_DELETE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_ORDERS_DELETE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/orders-delete"
)
# Remboursement initié DIRECTEMENT dans l'admin Shopify (ajouté le
# 2026-11-28, demande explicite) - sens INVERSE de refundCreate
# (shopify_order_sync_service.py::sync_order_refund_with_shopify, qui
# répercute Xepay -> Shopify) : sans ce webhook, un remboursement fait
# à la main dans Shopify ne rembourserait JAMAIS réellement le client
# via Stripe - seul l'affichage Shopify changerait, totalement
# déconnecté de la réalité du paiement. Voir sync_shopify_initiated_
# refund, routes/webhook/shopify.py.
SHOPIFY_REFUNDS_CREATE_WEBHOOK_URL = os.getenv(
    "SHOPIFY_REFUNDS_CREATE_WEBHOOK_URL", "https://api.xepay.finance/webhook/shopify/refunds-create"
)
# Nom EXACT de la méthode de paiement manuelle que le marchand doit créer
# lui-même dans Settings > Payments > Manual payment methods de son admin
# Shopify (aucune API ne permet de la créer, voir le docstring de routes/
# webhook/shopify.py) - seules les commandes payées avec une méthode
# portant CE nom (payment_gateway_names, insensible à la casse) déclenchent
# la création d'un lien Xepay ; toute autre méthode manuelle (COD, virement
# bancaire...) existante par ailleurs chez le marchand est ignorée.
SHOPIFY_MANUAL_GATEWAY_NAME = os.getenv("SHOPIFY_MANUAL_GATEWAY_NAME", "Xepay")

# Domaine Shopify valide : sous-domaine alphanumérique (+ tirets) de
# myshopify.com UNIQUEMENT - vérifié avant toute requête sortante vers
# https://{shop}/admin/oauth/access_token (construite à partir de "shop",
# fourni par le client/Shopify dans la query string) : sans cette
# validation, un "shop" arbitraire dans l'URL de callback permettrait une
# SSRF (POST du code + du client_secret vers un hôte choisi par
# l'attaquant) - jamais fait confiance à "shop" tel quel.
_SHOP_DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9\-]*\.myshopify\.com$")


class ShopifyAPIError(RuntimeError):
    """Erreur Shopify non récupérable - porte le status_code et le corps
    de réponse brut pour que l'appelant (routes/shopify.py) distingue un
    problème de validation (code déjà utilisé/expiré) d'une vraie panne
    côté Shopify."""

    def __init__(self, status_code: int | None, body: str):
        self.status_code = status_code
        self.body = body
        super().__init__(f"Shopify a répondu {status_code}: {body[:500]}")


class ShopifyRateLimitError(ShopifyAPIError):
    """Sous-classe de ShopifyAPIError - levée spécifiquement sur un
    throttling GraphQL (coût de requête dépassé, voir shopify.dev/docs/
    api/usage/limits), jamais sur une vraie panne. Permet à l'appelant
    (routes/shopify.py) de renvoyer un 429 explicite ("réessayez dans
    quelques secondes") plutôt que le 502 générique d'une erreur Shopify
    non récupérable - distinction utile uniquement pour les nouveaux
    endpoints de lecture (products/orders/customers), qui peuvent être
    appelés bien plus souvent qu'un orderMarkAsPaid/register_order_webhook
    (un par paiement) et donc plus susceptibles de heurter la limite."""


class ShopifyScopeError(ShopifyAPIError):
    """Sous-classe de ShopifyAPIError - levée sur un VRAI refus Shopify
    par scope manquant (extensions.code == "ACCESS_DENIED" dans les
    errors GraphQL, confirmé contre shopify.dev/docs/apps/build/
    shopifyql/graphql-admin-api/errors-limits-and-performance le
    2026-11-24). Remplace l'ancienne vérification has_customers_scope/
    has_write_customers_scope basée sur ShopifyShop.scope (la chaîne
    renvoyée par l'échange OAuth) : prouvé PEU FIABLE le même jour -
    une boutique réelle avait read_orders/read_products fonctionnels en
    pratique alors que cette même chaîne ne les listait pas non plus.
    Seul un VRAI refus Shopify (ce type d'exception) doit désormais
    faire foi, jamais une déduction à partir du scope stocké."""


def is_valid_shop_domain(shop: str) -> bool:
    return bool(_SHOP_DOMAIN_RE.match(shop or ""))


def build_authorize_url(shop: str, state: str) -> str:
    """URL vers laquelle rediriger le NAVIGATEUR (jamais un appel serveur
    sortant - pas de risque SSRF ici) pour démarrer/reprendre le
    consentement OAuth Shopify - construite UNIQUEMENT depuis routes/
    shopify.py après is_valid_shop_domain(shop). "state" doit être un
    jeton signé (voir security.create_shopify_state_token) : Shopify le
    renvoie tel quel au callback, qui le revérifie pour se protéger d'un
    CSRF sur le flux d'installation (voir routes/shopify.py)."""
    params = {
        "client_id": SHOPIFY_CLIENT_ID,
        "scope": SHOPIFY_SCOPES,
        "redirect_uri": SHOPIFY_REDIRECT_URI,
        "state": state,
    }
    return f"https://{shop}/admin/oauth/authorize?{urlencode(params)}"


def verify_hmac(params: dict) -> bool:
    """Vérifie la signature "hmac" envoyée par Shopify sur le callback
    OAuth (GET /auth/shopify/callback) - algorithme documenté par
    Shopify : retirer "hmac" (et "signature", héritée de l'ancien schéma)
    des paramètres, trier les clés restantes par ordre alphabétique,
    joindre en "clé=valeur" séparés par "&", puis comparer le HMAC-SHA256
    hex digest de cette chaîne (clé = SHOPIFY_CLIENT_SECRET) à la valeur
    du paramètre "hmac" - hmac.compare_digest (temps constant), jamais
    une simple égalité de chaînes (même raison que _verify_signature,
    routes/webhook/doola.py)."""
    received = params.get("hmac")
    if not SHOPIFY_CLIENT_SECRET or not received:
        return False

    filtered = {k: v for k, v in params.items() if k not in ("hmac", "signature")}
    message = "&".join(f"{k}={v}" for k, v in sorted(filtered.items()))
    expected = hmac.new(
        SHOPIFY_CLIENT_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, received)


async def exchange_code_for_token(shop: str, code: str) -> dict:
    """POST https://{shop}/admin/oauth/access_token - échange le "code"
    d'autorisation contre un token Admin PERMANENT (shpat_...), voir
    routes/shopify.py pour le stockage (chiffré) côté Xepay. "shop" doit
    avoir déjà été validé par is_valid_shop_domain() avant cet appel -
    jamais appelé directement avec une valeur non vérifiée."""
    url = f"https://{shop}/admin/oauth/access_token"
    body = {
        "client_id": SHOPIFY_CLIENT_ID,
        "client_secret": SHOPIFY_CLIENT_SECRET,
        "code": code,
    }

    try:
        async with httpx.AsyncClient(timeout=SHOPIFY_TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=body, headers={"Accept": "application/json"})
    except (httpx.TimeoutException, httpx.TransportError) as e:
        logger.warning("Shopify POST /admin/oauth/access_token (%s) : erreur réseau (%s)", shop, e)
        raise ShopifyAPIError(None, str(e)) from e

    if 200 <= response.status_code < 300:
        return response.json()

    # Jamais le corps complet en warning si jamais Shopify devait un jour y
    # faire écho (il ne le fait pas aujourd'hui) - même prudence que
    # _LOGGED_BODY_MAX_CHARS côté doola_service, mais ici le secret
    # (client_secret) n'est de toute façon JAMAIS dans la réponse, seul le
    # "code" envoyé pourrait l'être, qui est déjà consommé/sans valeur après
    # cet appel.
    logger.warning(
        "Shopify POST /admin/oauth/access_token (%s) : %d - %s",
        shop, response.status_code, response.text[:500],
    )
    raise ShopifyAPIError(response.status_code, response.text)


def verify_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Vérifie l'en-tête "X-Shopify-Hmac-Sha256" d'un webhook Admin
    (orders/create, voir routes/webhook/shopify.py) - ALGORITHME DIFFÉRENT
    de verify_hmac() ci-dessus (qui ne s'applique qu'au callback OAuth,
    sur des paramètres de query string, en hex) : ici c'est un
    HMAC-SHA256 du corps BRUT de la requête, encodé en BASE64 (jamais hex),
    toujours avec SHOPIFY_CLIENT_SECRET (le "shared secret" de l'app, le
    même pour toutes les boutiques - confirmé par la doc Shopify, pas une
    clé par boutique)."""
    if not SHOPIFY_CLIENT_SECRET or not signature_header:
        return False
    expected = base64.b64encode(
        hmac.new(SHOPIFY_CLIENT_SECRET.encode(), raw_body, hashlib.sha256).digest()
    ).decode()
    return hmac.compare_digest(expected, signature_header)


def order_gid(order_id) -> str:
    return f"gid://shopify/Order/{order_id}"


async def _admin_graphql(shop: str, access_token: str, query: str, variables: dict | None = None) -> dict:
    """POST https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json -
    coeur commun à register_order_webhook/mark_order_as_paid. "shop" doit
    déjà avoir été validé par is_valid_shop_domain() par l'appelant (même
    règle anti-SSRF que exchange_code_for_token) - jamais revalidé ici."""
    url = f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json"
    headers = {
        "X-Shopify-Access-Token": access_token,
        "Content-Type": "application/json",
    }
    body = {"query": query, "variables": variables or {}}

    try:
        async with httpx.AsyncClient(timeout=SHOPIFY_TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=body, headers=headers)
    except (httpx.TimeoutException, httpx.TransportError) as e:
        logger.warning("Shopify GraphQL (%s) : erreur réseau (%s)", shop, e)
        raise ShopifyAPIError(None, str(e)) from e

    if response.status_code != 200:
        logger.warning("Shopify GraphQL (%s) : %d - %s", shop, response.status_code, response.text[:500])
        raise ShopifyAPIError(response.status_code, response.text)

    data = response.json()
    if data.get("errors"):
        # Erreurs GraphQL de premier niveau (requête malformée, token
        # invalide/révoqué, scope manquant) - distinctes des userErrors
        # métier renvoyées DANS payload.data (voir mark_order_as_paid), qui
        # elles restent un 200 GraphQL classique.
        errors = data["errors"]
        if any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in errors):
            logger.warning("Shopify GraphQL (%s) : throttled", shop)
            raise ShopifyRateLimitError(200, str(errors))
        if any((e.get("extensions") or {}).get("code") == "ACCESS_DENIED" for e in errors):
            logger.warning("Shopify GraphQL (%s) : accès refusé (scope manquant) - %s", shop, errors)
            raise ShopifyScopeError(200, str(errors))
        logger.warning("Shopify GraphQL (%s) : erreurs %s", shop, errors)
        raise ShopifyAPIError(200, str(errors))
    return data.get("data") or {}


async def _find_order_webhook_subscription_id(shop: str, access_token: str) -> str | None:
    """Liste les abonnements webhook ORDERS_CREATE et renvoie l'id de
    celui qui pointe vers SHOPIFY_ORDERS_WEBHOOK_URL, ou None - factorisé
    le 2026-11-25 (utilisé par register_order_webhook ET par le rapport
    de préparation Buildshop, routes/shopify.py::shopify_readiness, qui
    lui ne fait QUE lire, jamais créer)."""
    existing = await _admin_graphql(
        shop, access_token,
        """
        query {
          webhookSubscriptions(first: 50, topics: [ORDERS_CREATE]) {
            edges { node { id endpoint { __typename ... on WebhookHttpEndpoint { callbackUrl } } } }
          }
        }
        """,
    )
    edges = (existing.get("webhookSubscriptions") or {}).get("edges") or []
    for edge in edges:
        node = edge.get("node") or {}
        endpoint = node.get("endpoint") or {}
        if endpoint.get("callbackUrl") == SHOPIFY_ORDERS_WEBHOOK_URL:
            return node.get("id")
    return None


async def is_order_webhook_registered(shop: str, access_token: str) -> bool:
    """Lecture PURE (jamais de création) - voir
    _find_order_webhook_subscription_id. Utilisée par le rapport de
    préparation Buildshop pour afficher l'état réel sans effet de bord."""
    return bool(await _find_order_webhook_subscription_id(shop, access_token))


async def register_order_webhook(shop: str, access_token: str) -> None:
    """Enregistre (une seule fois par boutique) le webhook orders/create
    vers SHOPIFY_ORDERS_WEBHOOK_URL - appelée depuis routes/shopify.py
    juste après un échange OAuth réussi, ET depuis le rapport de
    préparation Buildshop (POST /shopify/readiness/fix-webhook) comme
    SEULE action corrective automatisable - idempotente par construction
    (voir _find_order_webhook_subscription_id : ne crée rien si CETTE
    URL figure déjà, une ré-installation ou un second appel ne doit
    jamais créer un second abonnement - Shopify livrerait alors CHAQUE
    commande deux fois, créant deux Link Xepay pour la même commande
    malgré la UniqueConstraint de ShopifyOrderPayment, qui ne protège
    que contre un DOUBLE-TRAITEMENT d'un même événement, pas contre deux
    abonnements distincts générant chacun leur propre événement)."""
    if await _find_order_webhook_subscription_id(shop, access_token):
        return

    result = await _admin_graphql(
        shop, access_token,
        """
        mutation webhookSubscriptionCreate($topic: WebhookSubscriptionTopic!, $webhookSubscription: WebhookSubscriptionInput!) {
          webhookSubscriptionCreate(topic: $topic, webhookSubscription: $webhookSubscription) {
            webhookSubscription { id }
            userErrors { field message }
          }
        }
        """,
        {
            "topic": "ORDERS_CREATE",
            "webhookSubscription": {"callbackUrl": SHOPIFY_ORDERS_WEBHOOK_URL, "format": "JSON"},
        },
    )
    user_errors = (result.get("webhookSubscriptionCreate") or {}).get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))


async def _find_app_uninstalled_webhook_subscription_id(shop: str, access_token: str) -> str | None:
    """Même principe que _find_order_webhook_subscription_id, pour le
    topic APP_UNINSTALLED (ajouté le 2026-11-28 - voir models.
    ShopifyShop.uninstalled_at). Dupliqué plutôt que généralisé par
    topic : un seul 2e topic ne justifie pas une abstraction, voir la
    discussion du 2026-11-28 sur le périmètre volontairement restreint
    de ce chantier (cycle de vie uniquement, jamais de mirroring)."""
    existing = await _admin_graphql(
        shop, access_token,
        """
        query {
          webhookSubscriptions(first: 50, topics: [APP_UNINSTALLED]) {
            edges { node { id endpoint { __typename ... on WebhookHttpEndpoint { callbackUrl } } } }
          }
        }
        """,
    )
    edges = (existing.get("webhookSubscriptions") or {}).get("edges") or []
    for edge in edges:
        node = edge.get("node") or {}
        endpoint = node.get("endpoint") or {}
        if endpoint.get("callbackUrl") == SHOPIFY_APP_UNINSTALLED_WEBHOOK_URL:
            return node.get("id")
    return None


async def register_app_uninstalled_webhook(shop: str, access_token: str) -> None:
    """Enregistre (une seule fois par boutique) le webhook app/
    uninstalled - appelée depuis routes/shopify.py juste après un
    échange OAuth réussi, best-effort (même raison que
    register_order_webhook : un échec ici ne doit jamais faire échouer
    tout le callback OAuth, qui a déjà réussi)."""
    if await _find_app_uninstalled_webhook_subscription_id(shop, access_token):
        return

    result = await _admin_graphql(
        shop, access_token,
        """
        mutation webhookSubscriptionCreate($topic: WebhookSubscriptionTopic!, $webhookSubscription: WebhookSubscriptionInput!) {
          webhookSubscriptionCreate(topic: $topic, webhookSubscription: $webhookSubscription) {
            webhookSubscription { id }
            userErrors { field message }
          }
        }
        """,
        {
            "topic": "APP_UNINSTALLED",
            "webhookSubscription": {"callbackUrl": SHOPIFY_APP_UNINSTALLED_WEBHOOK_URL, "format": "JSON"},
        },
    )
    user_errors = (result.get("webhookSubscriptionCreate") or {}).get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))


async def _find_webhook_subscription_id(shop: str, access_token: str, topic: str, callback_url: str) -> str | None:
    """Généralisé le 2026-11-28 (4e topic ajouté - PRODUCTS_CREATE/
    CUSTOMERS_CREATE, voir models.Notification/centre de notifications)
    : au-delà de 2-3 topics quasi identiques, dupliquer encore devenait
    plus coûteux que factoriser. _find_order_webhook_subscription_id/
    _find_app_uninstalled_webhook_subscription_id restent en place tels
    quels (appelants existants déjà testés, jamais retouchés ici) -
    seuls les 2 NOUVEAUX topics ci-dessous passent par cette fonction."""
    existing = await _admin_graphql(
        shop, access_token,
        """
        query($topics: [WebhookSubscriptionTopic!]!) {
          webhookSubscriptions(first: 50, topics: $topics) {
            edges { node { id endpoint { __typename ... on WebhookHttpEndpoint { callbackUrl } } } }
          }
        }
        """,
        {"topics": [topic]},
    )
    edges = (existing.get("webhookSubscriptions") or {}).get("edges") or []
    for edge in edges:
        node = edge.get("node") or {}
        endpoint = node.get("endpoint") or {}
        if endpoint.get("callbackUrl") == callback_url:
            return node.get("id")
    return None


async def _register_webhook_topic(shop: str, access_token: str, topic: str, callback_url: str) -> None:
    """Coeur commun à register_product_created_webhook/
    register_customer_created_webhook ci-dessous - idempotent (voir
    _find_webhook_subscription_id), best-effort à l'appelant
    (routes/shopify.py::shopify_callback, même raison que
    register_order_webhook/register_app_uninstalled_webhook)."""
    if await _find_webhook_subscription_id(shop, access_token, topic, callback_url):
        return
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation webhookSubscriptionCreate($topic: WebhookSubscriptionTopic!, $webhookSubscription: WebhookSubscriptionInput!) {
          webhookSubscriptionCreate(topic: $topic, webhookSubscription: $webhookSubscription) {
            webhookSubscription { id }
            userErrors { field message }
          }
        }
        """,
        {"topic": topic, "webhookSubscription": {"callbackUrl": callback_url, "format": "JSON"}},
    )
    user_errors = (result.get("webhookSubscriptionCreate") or {}).get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))


async def register_product_created_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications (models.Notification) - jamais de
    mirroring : voir routes/webhook/shopify.py::
    shopify_products_create_webhook, qui ne crée qu'un évènement
    ponctuel, jamais une copie synchronisée du produit."""
    await _register_webhook_topic(shop, access_token, "PRODUCTS_CREATE", SHOPIFY_PRODUCTS_CREATE_WEBHOOK_URL)


async def register_customer_created_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications (models.Notification) - jamais de
    mirroring : voir routes/webhook/shopify.py::
    shopify_customers_create_webhook, qui ne crée qu'un évènement
    ponctuel, jamais une copie synchronisée du client."""
    await _register_webhook_topic(shop, access_token, "CUSTOMERS_CREATE", SHOPIFY_CUSTOMERS_CREATE_WEBHOOK_URL)


async def register_product_updated_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications - voir routes/webhook/shopify.py::
    shopify_products_update_webhook."""
    await _register_webhook_topic(shop, access_token, "PRODUCTS_UPDATE", SHOPIFY_PRODUCTS_UPDATE_WEBHOOK_URL)


async def register_product_deleted_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications - voir routes/webhook/shopify.py::
    shopify_products_delete_webhook."""
    await _register_webhook_topic(shop, access_token, "PRODUCTS_DELETE", SHOPIFY_PRODUCTS_DELETE_WEBHOOK_URL)


async def register_customer_updated_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications - voir routes/webhook/shopify.py::
    shopify_customers_update_webhook."""
    await _register_webhook_topic(shop, access_token, "CUSTOMERS_UPDATE", SHOPIFY_CUSTOMERS_UPDATE_WEBHOOK_URL)


async def register_customer_deleted_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications - voir routes/webhook/shopify.py::
    shopify_customers_delete_webhook."""
    await _register_webhook_topic(shop, access_token, "CUSTOMERS_DELETE", SHOPIFY_CUSTOMERS_DELETE_WEBHOOK_URL)


async def register_order_updated_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications - "ORDERS_UPDATED" (pas "ORDERS_UPDATE",
    seul topic commande au nom irrégulier, confirmé contre le schéma
    GraphQL Shopify le 2026-11-28) - voir routes/webhook/shopify.py::
    shopify_orders_updated_webhook."""
    await _register_webhook_topic(shop, access_token, "ORDERS_UPDATED", SHOPIFY_ORDERS_UPDATED_WEBHOOK_URL)


async def register_order_deleted_webhook(shop: str, access_token: str) -> None:
    """Centre de notifications - voir routes/webhook/shopify.py::
    shopify_orders_delete_webhook."""
    await _register_webhook_topic(shop, access_token, "ORDERS_DELETE", SHOPIFY_ORDERS_DELETE_WEBHOOK_URL)


async def register_refund_created_webhook(shop: str, access_token: str) -> None:
    """Remboursement initié directement dans l'admin Shopify - voir
    routes/webhook/shopify.py::shopify_refunds_create_webhook,
    sync_shopify_initiated_refund (shopify_order_sync_service.py)."""
    await _register_webhook_topic(shop, access_token, "REFUNDS_CREATE", SHOPIFY_REFUNDS_CREATE_WEBHOOK_URL)


# Tous les topics que Xepay enregistre sur une boutique connectée -
# miroir de la liste de POST /shopify/readiness/fix-webhook
# (routes/shopify.py), ici pour les RETIRER à la déconnexion.
XEPAY_WEBHOOK_TOPICS: tuple[tuple[str, str], ...] = (
    ("ORDERS_CREATE", SHOPIFY_ORDERS_WEBHOOK_URL),
    ("APP_UNINSTALLED", SHOPIFY_APP_UNINSTALLED_WEBHOOK_URL),
    ("PRODUCTS_CREATE", SHOPIFY_PRODUCTS_CREATE_WEBHOOK_URL),
    ("CUSTOMERS_CREATE", SHOPIFY_CUSTOMERS_CREATE_WEBHOOK_URL),
    ("PRODUCTS_UPDATE", SHOPIFY_PRODUCTS_UPDATE_WEBHOOK_URL),
    ("PRODUCTS_DELETE", SHOPIFY_PRODUCTS_DELETE_WEBHOOK_URL),
    ("CUSTOMERS_UPDATE", SHOPIFY_CUSTOMERS_UPDATE_WEBHOOK_URL),
    ("CUSTOMERS_DELETE", SHOPIFY_CUSTOMERS_DELETE_WEBHOOK_URL),
    ("ORDERS_UPDATED", SHOPIFY_ORDERS_UPDATED_WEBHOOK_URL),
    ("ORDERS_DELETE", SHOPIFY_ORDERS_DELETE_WEBHOOK_URL),
    ("REFUNDS_CREATE", SHOPIFY_REFUNDS_CREATE_WEBHOOK_URL),
)


async def delete_xepay_webhooks(shop: str, access_token: str) -> list[str]:
    """Retire de la boutique les abonnements webhook posés par Xepay -
    appelé à la déconnexion (POST /shopify/disconnect, routes/shopify.py).

    Sans ça, Shopify continuerait d'appeler nos endpoints indéfiniment
    après une déconnexion : les handlers les rejetteraient bien (filtre
    uninstalled_at), mais une boutique déconnectée ne doit plus avoir
    AUCUN contact avec Xepay, à aucun niveau.

    Ne supprime QUE les abonnements pointant vers nos propres callbackUrl
    (voir _find_webhook_subscription_id) - jamais ceux d'une autre app
    installée sur la même boutique. Idempotent : un topic déjà absent est
    simplement sauté.

    Ne lève JAMAIS : renvoie la liste des topics qu'il n'a pas pu retirer.
    La déconnexion côté Xepay (uninstalled_at) ne doit jamais échouer
    parce que Shopify est injoignable ou le token déjà révoqué."""
    failed_topics: list[str] = []
    for topic, callback_url in XEPAY_WEBHOOK_TOPICS:
        try:
            subscription_id = await _find_webhook_subscription_id(shop, access_token, topic, callback_url)
            if not subscription_id:
                continue
            result = await _admin_graphql(
                shop, access_token,
                """
                mutation webhookSubscriptionDelete($id: ID!) {
                  webhookSubscriptionDelete(id: $id) {
                    deletedWebhookSubscriptionId
                    userErrors { field message }
                  }
                }
                """,
                {"id": subscription_id},
            )
            user_errors = (result.get("webhookSubscriptionDelete") or {}).get("userErrors") or []
            if user_errors:
                logger.warning("Suppression du webhook %s refusée par Shopify (%s) : %s", topic, shop, user_errors)
                failed_topics.append(topic)
        except ShopifyAPIError:
            logger.exception("Échec de la suppression du webhook %s pour %s", topic, shop)
            failed_topics.append(topic)
    return failed_topics


async def mark_order_as_paid(shop: str, access_token: str, order_id) -> dict:
    """Mutation orderMarkAsPaid - requiert UNIQUEMENT le scope write_orders
    (déjà accordé par le Partner Dashboard pour "Xepay Sync", confirmé
    par la doc officielle shopify.dev le 2026-11-24) - aucun coût, aucune
    app de paiement certifiée nécessaire. Ne fonctionne que sur une
    commande au solde impayé positif et pas déjà financial_status=PAID
    (Shopify renvoie sinon une userError, voir sync_order_paid_with_shopify
    pour comment l'appelant la traite).

    transactions(first: 5) (ajouté le 2026-11-28) - orderMarkAsPaid crée
    une transaction SALE (commande jamais autorisée au préalable dans
    notre flux) ou CAPTURE (commande déjà autorisée) ; confirmé contre
    shopify.dev que son "gateway" porte soit "manual" (générique), soit
    le nom réel du moyen de paiement choisi au checkout - SEULE
    référence utilisable plus tard pour rembourser cette commande via
    refundCreate (voir sync_order_paid_with_shopify, qui capture
    id+gateway de la transaction la plus récente)."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation orderMarkAsPaid($input: OrderMarkAsPaidInput!) {
          orderMarkAsPaid(input: $input) {
            order {
              id
              displayFinancialStatus
              transactions(first: 5) { id kind status gateway }
            }
            userErrors { field message }
          }
        }
        """,
        {"input": {"id": order_gid(order_id)}},
    )
    payload = result.get("orderMarkAsPaid") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("order") or {}


# =========================================================
# Lecture directe (onglet "Shopify" de Commerce, voir routes/shopify.py)
# =========================================================
# Pur passthrough vers l'API Admin Shopify - AUCUNE table miroir côté
# Xepay, AUCUN objet Stripe créé à partir de ces données (demande
# explicite du 2026-11-24). Une seule page par appel (COMMERCE_PAGE_SIZE
# items, triés du plus récent au plus ancien quand l'objet le permet) -
# pas d'auto-pagination profonde comme register_order_webhook/
# mark_order_as_paid n'en ont pas besoin : ces trois endpoints peuvent
# être appelés bien plus souvent (à chaque ouverture de l'onglet
# Commerce), inutile de multiplier les appels Shopify au-delà de ce que
# l'UI affiche réellement (même principe que les onglets Stripe de
# Commerce, qui chargent au plus 100 lignes en un seul appel).
COMMERCE_PAGE_SIZE = 50


async def get_shop_info(shop: str, access_token: str) -> dict:
    """GET infos de boutique (nom, devise, fuseau horaire) - EN LECTURE
    SEULE : vérifié le 2026-11-25 (doc officielle shopify.dev) qu'AUCUNE
    mutation Admin API ne permet de modifier currencyCode/ianaTimezone
    (fixés à la création de la boutique, modifiables uniquement à la
    main dans l'admin Shopify, parfois même plus du tout après la
    première vente). Utilisée par le rapport de préparation Buildshop
    (routes/shopify.py::shopify_readiness) comme SIGNAL de cohérence
    avec la LLC du marchand, jamais comme cible d'une correction
    automatique - voir les garde-fous documentés sur cette route."""
    result = await _admin_graphql(
        shop, access_token,
        """
        query {
          shop {
            name
            currencyCode
            ianaTimezone
            myshopifyDomain
            shopAddress { company address1 address2 city province zip country }
          }
        }
        """,
    )
    return result.get("shop") or {}


async def get_shop_configuration(shop: str, access_token: str) -> dict:
    """Paramétrage COMPLET de la boutique, pour l'onglet Configuration
    (demande du 2026-12-07 : "je veux la liste complète de la
    configuration/le paramétrage de la boutique").

    Volontairement SÉPARÉE de get_shop_info plutôt qu'un élargissement de
    celle-ci : les checks de shopify_readiness (devise, fuseau horaire,
    entité juridique) dépendent de get_shop_info, et si un seul champ
    demandé ici était refusé par Shopify (scope manquant), l'erreur
    GraphQL ferait tomber TOUTE la requête - donc aussi ces checks, qui
    fonctionnent aujourd'hui. Deux appels, deux échecs indépendants.

    Tous les champs ci-dessous ont été vérifiés contre la doc officielle
    shopify.dev pour l'API 2025-01 le 2026-12-07, un par un. Ne RIEN y
    ajouter sans la même vérification : un nom de champ inexistant ne
    renvoie pas une valeur vide, il invalide la requête entière et vide
    l'onglet. Au passage, ces champs n'existent PAS sur le type Shop,
    contrairement à ce que leur nom laisserait croire : taxSettings,
    shippingZones, enabledSalesChannels, installedApps, paymentGateways,
    markets. billingAddress existe mais est déprécié (shopAddress le
    remplace).

    GraphQL n'a pas d'équivalent de "SELECT *" : "tout l'objet" ne peut
    qu'être énuméré champ par champ, et ce que Shopify renvoie est
    exactement ce qui est demandé ici - jamais davantage."""
    result = await _admin_graphql(
        shop, access_token,
        """
        query {
          shop {
            name
            description
            email
            contactEmail
            url
            myshopifyDomain
            primaryDomain { host url sslEnabled }
            currencyCode
            enabledPresentmentCurrencies
            currencyFormats { moneyFormat moneyWithCurrencyFormat }
            ianaTimezone
            timezoneAbbreviation
            timezoneOffset
            weightUnit
            unitSystem
            taxesIncluded
            taxShipping
            setupRequired
            checkoutApiSupported
            plan { publicDisplayName shopifyPlus partnerDevelopment }
            shopAddress {
              company
              address1
              address2
              city
              province
              provinceCode
              zip
              country
              countryCodeV2
              phone
              formatted
            }
          }
        }
        """,
    )
    return result.get("shop") or {}


async def list_products(shop: str, access_token: str) -> list[dict]:
    """GET produits - titre, statut, stock total, image, fourchette de
    prix (priceRangeV2 : min/max des variantes, jamais un prix unique -
    un produit a au moins une variante, parfois plusieurs à prix
    différents)."""
    result = await _admin_graphql(
        shop, access_token,
        """
        query($first: Int!) {
          products(first: $first, sortKey: UPDATED_AT, reverse: true) {
            edges {
              node {
                id
                title
                status
                totalInventory
                featuredImage { url }
                priceRangeV2 {
                  minVariantPrice { amount currencyCode }
                  maxVariantPrice { amount currencyCode }
                }
              }
            }
          }
        }
        """,
        {"first": COMMERCE_PAGE_SIZE},
    )
    edges = (result.get("products") or {}).get("edges") or []
    return [e["node"] for e in edges]


async def list_orders(shop: str, access_token: str) -> list[dict]:
    """GET commandes - statut financier/livraison, montant total (devise
    de la boutique), client, date - triées de la plus récente à la plus
    ancienne. cancelledAt (null si pas annulée) : seul champ fiable pour
    savoir si "Annuler" doit être proposée côté UI (routes/shopify.py,
    POST /shopify/orders/{id}/cancel) - displayFinancialStatus/
    displayFulfillmentStatus ne reflètent pas forcément l'annulation.
    paymentGatewayNames (camelCase ici, PAS payment_gateway_names comme
    dans le payload REST du webhook orders/create - deux schémas
    différents, voir routes/webhook/shopify.py) : utilisé par le rapport
    de préparation Buildshop pour détecter la méthode "Xepay"."""
    result = await _admin_graphql(
        shop, access_token,
        """
        query($first: Int!) {
          orders(first: $first, sortKey: CREATED_AT, reverse: true) {
            edges {
              node {
                id
                name
                displayFinancialStatus
                displayFulfillmentStatus
                cancelledAt
                createdAt
                paymentGatewayNames
                totalPriceSet { shopMoney { amount currencyCode } }
                customer { displayName email }
              }
            }
          }
        }
        """,
        {"first": COMMERCE_PAGE_SIZE},
    )
    edges = (result.get("orders") or {}).get("edges") or []
    return [e["node"] for e in edges]


async def list_customers(shop: str, access_token: str) -> list[dict]:
    """GET clients - nom, email, nombre de commandes, total dépensé,
    date de création. AUCUNE vérification préalable du scope ici (voir
    ShopifyScopeError plus haut, et le docstring de routes/shopify.py::
    shopify_customers) : un appel sans ce scope échoue côté Shopify avec
    une vraie erreur ACCESS_DENIED, détectée par _admin_graphql - ne
    JAMAIS présupposer l'accès à partir de ShopifyShop.scope, prouvé peu
    fiable le 2026-11-24 (une boutique réelle avait read_orders/
    read_products fonctionnels alors que cette même chaîne ne les
    listait pas non plus)."""
    result = await _admin_graphql(
        shop, access_token,
        """
        query($first: Int!) {
          customers(first: $first, sortKey: UPDATED_AT, reverse: true) {
            edges {
              node {
                id
                displayName
                firstName
                lastName
                email
                phone
                numberOfOrders
                amountSpent { amount currencyCode }
                createdAt
              }
            }
          }
        }
        """,
        {"first": COMMERCE_PAGE_SIZE},
    )
    edges = (result.get("customers") or {}).get("edges") or []
    return [e["node"] for e in edges]


# =========================================================
# Écriture (demande du 2026-11-24, après l'ajout de read_customers/
# write_customers au Partner Dashboard) - signatures vérifiées contre la
# doc officielle shopify.dev le même jour, PAS testées contre un vrai
# appel (aucune app Shopify Partner ne peut être pilotée depuis ce
# sandbox - voir le docstring en tête de fichier). customerCreate/
# productCreate/orderCancel ont chacun leurs propres limites
# documentées, reprises dans les docstrings ci-dessous plutôt que
# redécouvertes en prod.
# =========================================================

def customer_gid(customer_id) -> str:
    return f"gid://shopify/Customer/{customer_id}"


def product_gid(product_id) -> str:
    return f"gid://shopify/Product/{product_id}"


def _customer_input(first_name=None, last_name=None, email=None, phone=None) -> dict:
    """CustomerInput (customerCreate/customerUpdate) - seuls les champs
    non None sont inclus, pour qu'un PATCH partiel (update_customer)
    n'écrase jamais un champ non fourni avec null côté Shopify."""
    data = {}
    if first_name is not None:
        data["firstName"] = first_name
    if last_name is not None:
        data["lastName"] = last_name
    if email is not None:
        data["email"] = email
    if phone is not None:
        data["phone"] = phone
    return data


async def create_customer(shop: str, access_token: str, first_name=None, last_name=None, email=None, phone=None) -> dict:
    """customerCreate - Shopify exige au moins un moyen de contact
    (email/phone/nom), vérifié côté appelant (routes/shopify.py), pas
    ici."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation customerCreate($input: CustomerInput!) {
          customerCreate(input: $input) {
            customer { id firstName lastName email phone createdAt }
            userErrors { field message }
          }
        }
        """,
        {"input": _customer_input(first_name, last_name, email, phone)},
    )
    payload = result.get("customerCreate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("customer") or {}


async def update_customer(shop: str, access_token: str, customer_id, first_name=None, last_name=None, email=None, phone=None) -> dict:
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation customerUpdate($input: CustomerInput!) {
          customerUpdate(input: $input) {
            customer { id firstName lastName email phone createdAt }
            userErrors { field message }
          }
        }
        """,
        {"input": {"id": customer_gid(customer_id), **_customer_input(first_name, last_name, email, phone)}},
    )
    payload = result.get("customerUpdate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("customer") or {}


async def create_product(shop: str, access_token: str, title: str, description: str | None, price: float | None, status: str) -> dict:
    """productCreate - NE CRÉE QU'UNE SEULE VARIANTE et n'accepte pas son
    prix directement (confirmé le 2026-11-24) : si "price" est fourni,
    un second appel (productVariantsBulkUpdate) fixe le prix de cette
    variante par défaut juste après. Le STOCK (inventaire) reste hors
    périmètre - nécessiterait un emplacement (location) + un appel
    distinct (inventoryAdjustQuantities), jamais implémenté ici.

    CORRIGÉ le 2026-11-28 (bug réel en prod, confirmé par les logs -
    "Type mismatch on variable $input and argument input
    (ProductCreateInput! / ProductInput)") : l'argument du champ
    productCreate s'appelle "product" (type ProductCreateInput), PAS
    "input" (qui lui n'accepte que l'ancien ProductInput, déprécié) -
    voir shopify.dev. Variable renommée en conséquence ; title/
    descriptionHtml/status existent bien sur ProductCreateInput
    (vérifié contre le schéma), aucun autre changement."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation productCreate($product: ProductCreateInput!) {
          productCreate(product: $product) {
            product {
              id
              title
              status
              variants(first: 1) { edges { node { id } } }
            }
            userErrors { field message }
          }
        }
        """,
        {"product": {"title": title, "descriptionHtml": description or "", "status": status}},
    )
    payload = result.get("productCreate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    product = payload.get("product") or {}

    if price is not None:
        variant_edges = ((product.get("variants") or {}).get("edges")) or []
        if variant_edges:
            variant_id = variant_edges[0]["node"]["id"]
            await _admin_graphql(
                shop, access_token,
                """
                mutation productVariantsBulkUpdate($productId: ID!, $variants: [ProductVariantsBulkInput!]!) {
                  productVariantsBulkUpdate(productId: $productId, variants: $variants) {
                    userErrors { field message }
                  }
                }
                """,
                {"productId": product["id"], "variants": [{"id": variant_id, "price": str(price)}]},
            )
    return product


async def update_product(shop: str, access_token: str, product_id, title=None, description=None, status=None) -> dict:
    """productUpdate - prix/stock non modifiables ici, même limite que
    create_product (voir son docstring)."""
    input_data = {"id": product_gid(product_id)}
    if title is not None:
        input_data["title"] = title
    if description is not None:
        input_data["descriptionHtml"] = description
    if status is not None:
        input_data["status"] = status
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation productUpdate($input: ProductInput!) {
          productUpdate(input: $input) {
            product { id title status }
            userErrors { field message }
          }
        }
        """,
        {"input": input_data},
    )
    payload = result.get("productUpdate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("product") or {}


# =========================================================
# Thèmes + recherche de produit par titre (Buildshop - voir services/
# buildshop_service.py, routes/shopify.py section "Buildshop") - utilisé
# UNIQUEMENT pour les boutiques pré-transfert provisionnées par l'équipe
# Xepay (ShopifyShop.merchant_id NULL), jamais pour une boutique déjà
# rattachée à un marchand - garde-fou côté routes/shopify.py, jamais ici
# (ces fonctions reçoivent déjà shop/access_token validés par l'appelant,
# même convention que le reste de ce fichier).
# =========================================================

async def create_theme_from_url(shop: str, access_token: str, source_url: str, name: str | None = None, role: str = "UNPUBLISHED") -> dict:
    """themeCreate - ASYNCHRONE côté Shopify (confirmé le 2026-11-27
    contre shopify.dev/docs/api/admin-graphql/latest/mutations/
    themecreate) : la réponse porte un thème avec processing=true juste
    après cet appel, jamais un thème déjà prêt à l'emploi - voir
    list_themes pour le suivi processing/processingFailed, jamais
    supposé terminé ici. role ne peut valoir QUE "UNPUBLISHED" ou
    "DEVELOPMENT" pour un nouveau thème (confirmé contre la même doc) -
    jamais "MAIN" directement : publier (themePublish) est une décision
    humaine distincte, hors périmètre de cette fonction."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation themeCreate($source: URL!, $name: String, $role: ThemeRole) {
          themeCreate(source: $source, name: $name, role: $role) {
            theme { id name role processing processingFailed }
            userErrors { field message }
          }
        }
        """,
        {"source": source_url, "name": name, "role": role},
    )
    payload = result.get("themeCreate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("theme") or {}


async def list_themes(shop: str, access_token: str) -> list[dict]:
    """Lecture PURE - sert à la fois à l'idempotence (provision_theme,
    buildshop_service.py : ne jamais recréer un thème déjà présent sous
    le même nom) et au suivi processing/processingFailed
    (get_buildshop_readiness, buildshop_service.py)."""
    result = await _admin_graphql(
        shop, access_token,
        """
        query {
          themes(first: 20) {
            edges { node { id name role processing processingFailed } }
          }
        }
        """,
    )
    edges = (result.get("themes") or {}).get("edges") or []
    return [e["node"] for e in edges]


async def find_products_by_title(shop: str, access_token: str, title: str) -> list[dict]:
    """Lecture PURE - vérification d'idempotence pour provision_catalog
    (buildshop_service.py) : ne jamais créer un second produit du même
    titre sur un appel répété (retry après échec partiel). Échappe les
    guillemets du titre dans le filtre "query" Shopify (syntaxe de
    recherche dédiée, PAS du GraphQL - un titre contenant déjà un
    guillemet casserait sinon ce filtre)."""
    escaped = (title or "").replace('"', '\\"')
    result = await _admin_graphql(
        shop, access_token,
        """
        query($search: String!) {
          products(first: 5, query: $search) {
            edges { node { id title status } }
          }
        }
        """,
        {"search": f'title:"{escaped}"'},
    )
    edges = (result.get("products") or {}).get("edges") or []
    return [e["node"] for e in edges]


async def cancel_order(shop: str, access_token: str, order_id, reason: str, restock: bool, notify_customer: bool = False, staff_note: str | None = None) -> dict:
    """orderCancel - ASYNCHRONE côté Shopify (confirmé le 2026-11-24) :
    la réponse porte un "job" (id/done), jamais la commande annulée
    directement - aucun polling implémenté ici (hors périmètre), le
    retour expose donc job.id/job.done tels que Shopify les renvoie à
    cet instant (done vaut presque toujours false juste après l'appel),
    à l'appelant (routes/shopify.py) de le présenter comme "annulation
    lancée", jamais "commande annulée" avec certitude."""
    variables = {
        "orderId": order_gid(order_id),
        "reason": reason,
        "restock": restock,
        "notifyCustomer": notify_customer,
    }
    if staff_note is not None:
        variables["staffNote"] = staff_note
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation orderCancel($orderId: ID!, $reason: OrderCancelReason!, $restock: Boolean!, $notifyCustomer: Boolean, $staffNote: String) {
          orderCancel(orderId: $orderId, reason: $reason, restock: $restock, notifyCustomer: $notifyCustomer, staffNote: $staffNote) {
            job { id done }
            orderCancelUserErrors { field message }
          }
        }
        """,
        variables,
    )
    payload = result.get("orderCancel") or {}
    user_errors = payload.get("orderCancelUserErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("job") or {}


# =========================================================
# Commande créée DEPUIS le dashboard Xepay pour un client (ajoutée le
# 2026-11-28, demande explicite) - JAMAIS via le checkout Shopify
# (draftOrderInvoiceSend, écarté : renvoie systématiquement vers le
# checkout Shopify natif, sans paramètre pour y substituer une URL
# externe - voir la discussion du 2026-11-28). À la place :
# create_draft_order construit la commande, un Link Xepay est généré
# et envoyé directement au client (voir routes/shopify.py::
# create_shopify_draft_order), puis complete_draft_order (appelée
# UNIQUEMENT une fois le paiement Xepay acquis, voir
# shopify_order_sync_service.py) la marque payée côté Shopify.
# =========================================================

async def create_draft_order(
    shop: str, access_token: str, line_items: list[dict],
    customer_email: str | None = None, note: str | None = None, tags: list[str] | None = None,
) -> dict:
    """draftOrderCreate - line_items : lignes PERSONNALISÉES
    ({"title","price","quantity"}, jamais un variantId d'un produit
    existant dans cette 1re itération - voir ShopifyDraftOrderLineItem,
    models.py). "note"/"tags" (confirmé le 2026-11-28, DraftOrderInput)
    sont affichés sur la commande RÉSULTANTE dans l'admin Shopify du
    marchand une fois complétée - c'est ce qui permet au marchand de
    voir que cette commande précise a été créée depuis Xepay, même si
    paymentGatewayNames (complete_draft_order, sans paymentGatewayId)
    ne le précise pas."""
    input_data = {
        "lineItems": [
            {"title": li["title"], "originalUnitPrice": str(li["price"]), "quantity": li["quantity"]}
            for li in line_items
        ],
    }
    if customer_email:
        input_data["email"] = customer_email
    if note:
        input_data["note"] = note
    if tags:
        input_data["tags"] = tags

    result = await _admin_graphql(
        shop, access_token,
        """
        mutation draftOrderCreate($input: DraftOrderInput!) {
          draftOrderCreate(input: $input) {
            draftOrder { id totalPriceSet { shopMoney { amount currencyCode } } }
            userErrors { field message }
          }
        }
        """,
        {"input": input_data},
    )
    payload = result.get("draftOrderCreate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("draftOrder") or {}


async def update_draft_order(
    shop: str, access_token: str, draft_order_gid: str, line_items: list[dict],
    customer_email: str | None = None, note: str | None = None,
) -> dict:
    """draftOrderUpdate(id: ID!, input: DraftOrderInput!) - signature
    confirmée contre shopify.dev le 2026-12-04.

    Mêmes lignes PERSONNALISÉES que create_draft_order (jamais un
    variantId). lineItems est REMPLACÉ en bloc, pas fusionné : c'est le
    comportement de DraftOrderInput, l'appelant doit donc toujours
    envoyer la liste complète voulue, jamais un delta.

    Renvoie le total recalculé par Shopify (totalPriceSet), que
    l'appelant DOIT reporter sur le Link Xepay associé - sans quoi le
    client paierait l'ancien montant pour une commande qui en attend un
    autre (voir PATCH /shopify/draft-orders/{gid}, routes/shopify.py)."""
    input_data = {
        "lineItems": [
            {"title": li["title"], "originalUnitPrice": str(li["price"]), "quantity": li["quantity"]}
            for li in line_items
        ],
    }
    if customer_email:
        input_data["email"] = customer_email
    if note:
        input_data["note"] = note

    result = await _admin_graphql(
        shop, access_token,
        """
        mutation draftOrderUpdate($id: ID!, $input: DraftOrderInput!) {
          draftOrderUpdate(id: $id, input: $input) {
            draftOrder { id totalPriceSet { shopMoney { amount currencyCode } } }
            userErrors { field message }
          }
        }
        """,
        {"id": draft_order_gid, "input": input_data},
    )
    payload = result.get("draftOrderUpdate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("draftOrder") or {}


async def delete_draft_order(shop: str, access_token: str, draft_order_gid: str) -> str | None:
    """draftOrderDelete(input: DraftOrderDeleteInput!) - l'id passe dans
    un objet `input`, PAS en argument direct comme draftOrderUpdate
    ci-dessus (asymétrie réelle de l'API Shopify, confirmée contre
    shopify.dev le 2026-12-04). Renvoie deletedId.

    Shopify n'a pas d'équivalent "annuler" pour un brouillon (orderCancel
    ne vaut que pour une vraie Order) : la suppression est le seul moyen
    de retirer une commande créée par erreur. Irréversible côté Shopify -
    l'appelant doit donc désactiver le Link Xepay associé dans la même
    opération, sinon le client pourrait encore payer une commande qui
    n'existe plus (voir DELETE /shopify/draft-orders/{gid})."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation draftOrderDelete($input: DraftOrderDeleteInput!) {
          draftOrderDelete(input: $input) {
            deletedId
            userErrors { field message }
          }
        }
        """,
        {"input": {"id": draft_order_gid}},
    )
    payload = result.get("draftOrderDelete") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("deletedId")


async def complete_draft_order(shop: str, access_token: str, draft_order_gid: str) -> dict:
    """draftOrderComplete SANS paymentGatewayId - confirmé optionnel le
    2026-11-28 (shopify.dev) : aucune API fiable n'expose l'id réel du
    gateway manuel "Xepay" du marchand de toute façon (limitation
    documentée côté Shopify, pas un manque de notre part). Appelée
    UNIQUEMENT une fois le paiement Xepay réellement acquis (voir
    shopify_order_sync_service.py::sync_draft_order_paid_with_shopify),
    jamais avant - cette mutation marque la commande payée, inventaire
    décompté immédiatement côté Shopify.

    order.id (ajouté le 2026-11-28) : draft_order_gid devient OBSOLÈTE
    une fois complété (le brouillon devient une vraie Order, avec son
    PROPRE gid) - sans le capturer ici, impossible de retrouver cette
    commande plus tard (ex. pour un remboursement). order.transactions
    (même raison que mark_order_as_paid ci-dessus) : référence requise
    par refundCreate pour rembourser cette commande plus tard."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation draftOrderComplete($id: ID!) {
          draftOrderComplete(id: $id) {
            draftOrder {
              id
              order { id name transactions(first: 5) { id kind status gateway } }
            }
            userErrors { field message }
          }
        }
        """,
        {"id": draft_order_gid},
    )
    payload = result.get("draftOrderComplete") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("draftOrder") or {}


async def refund_order_payment(
    shop: str, access_token: str, order_gid: str, transaction_id: str, gateway: str, amount: float,
) -> dict:
    """refundCreate - crée une transaction REFUND référençant la
    transaction d'ORIGINE (parentId=transaction_id, gateway IDENTIQUE à
    celle-ci - OrderTransactionInput.gateway est "String!", obligatoire,
    confirmé contre le schéma Shopify le 2026-11-28 ; parentId, lui, est
    optionnel mais indispensable ici pour rattacher visuellement le
    remboursement à la bonne transaction plutôt que d'en créer une
    orpheline). Appelée UNIQUEMENT une fois le remboursement Xepay
    réellement confirmé côté Stripe (voir sync_order_refund_with_shopify/
    sync_draft_order_refund_with_shopify, shopify_order_sync_service.py) -
    ni avant, ni pour deviner un remboursement qui n'a pas encore eu
    lieu. "amount" : Money (string décimale, ex. "12.34") - même
    convention que create_draft_order (originalUnitPrice)."""
    result = await _admin_graphql(
        shop, access_token,
        """
        mutation refundCreate($input: RefundInput!) {
          refundCreate(input: $input) {
            refund { id }
            userErrors { field message }
          }
        }
        """,
        {
            "input": {
                "orderId": order_gid,
                "transactions": [
                    {"orderId": order_gid, "parentId": transaction_id, "gateway": gateway, "kind": "REFUND", "amount": str(amount)},
                ],
            },
        },
    )
    payload = result.get("refundCreate") or {}
    user_errors = payload.get("userErrors") or []
    if user_errors:
        raise ShopifyAPIError(200, str(user_errors))
    return payload.get("refund") or {}
