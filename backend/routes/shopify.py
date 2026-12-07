"""Routes OAuth Shopify pour l'app "Xepay Sync" (voir services/
shopify_service.py, models.ShopifyShop) - dédiées et séparées des routes
/login et /auth/google/... existantes (routes/users.py, backend/auth.py) :
ni importées depuis ces fichiers, ni ajoutées dans l'un d'eux, pour ne
jamais faire dépendre ce flux Shopify de leur logique de session
(cookies/CSRF) - callback et entrée embarquée sont des appels
serveur-à-navigateur sans cookie Xepay, comme /auth/google/callback
l'est déjà pour Google, mais dans leur propre fichier plutôt que mélangés
au même router.

handle_shopify_app_entry() : logique de GET / (voir backend/main.py,
home()) quand "shop" est présent - c'est l'URL d'application telle
qu'enregistrée dans le Partner Dashboard pour "Xepay Sync"
(https://api.xepay.finance, sans sous-chemin), donc Shopify charge
directement la racine du backend depuis l'iframe embarqué de l'admin,
jamais /auth/shopify/... pour ce premier contact. Trouvé le 2026-11-24 :
"/" n'était pas exemptée du middleware de session Xepay
(middleware/log_middleware.py), qui renvoyait {"error":"Unauthorized"}
avant même d'atteindre cette logique - corrigé côté middleware, cette
fonction gère la logique métier (déjà installé ? sinon, lance l'OAuth).

CORRIGÉ le 2026-11-24 (après déploiement réel + rechargement de "Xepay
Sync" sur la boutique de test Connect1) : handle_shopify_app_entry
renvoyait un 302 HTTP classique vers /admin/oauth/authorize en réponse
à une requête chargée DANS l'iframe de l'admin Shopify. Shopify interdit
d'afficher ses propres pages admin.shopify.com à l'intérieur d'une
iframe (X-Frame-Options: deny, anti-clickjacking côté Shopify) - la
navigation échouait donc avec "admin.shopify.com n'autorise pas la
connexion" (+ une erreur postMessage secondaire, App Bridge ne
complétant jamais son handshake avec le parent). Toute redirection vers
une page Shopify (admin.oauth.authorize) depuis une requête qui PEUT
être embarquée doit donc être faite en JS sur window.top (voir
_oauth_redirect_html), jamais via un Location HTTP - voir
handle_shopify_app_entry. Le callback (/auth/shopify/callback), lui,
s'exécute TOUJOURS en top-level (Shopify ne rend jamais son écran de
consentement OAuth dans une iframe, quoi que fasse l'app), donc son
302 final vers /admin/apps/{client_id} reste un Location HTTP normal -
jamais besoin du même contournement là.

NON VÉRIFIÉ contre un vrai aller-retour Shopify complet (consentement
réel, redirection) - une vraie app Shopify Partner existe ("Xepay
Sync", clés en prod), mais ce sandbox de développement n'a pas de
navigateur pour suivre le consentement OAuth réel : vérifié ici par
simulation (DB jetable + hmac recalculé + échange de code mocké, voir
le script de test), jamais par un vrai appel. À confirmer par le
marchand sur Connect1."""

import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.external_call_pool import run_isolated
from backend.middleware.authorization import require_capability
from backend.models import (
    BuildshopProvisionRequest,
    Link,
    Payment,
    ShopifyCustomerUpsertRequest,
    ShopifyDraftOrderCreateRequest,
    ShopifyDraftOrderPayment,
    ShopifyDisconnectRequest,
    ShopifyDraftOrderUpdateRequest,
    ShopifyOrderCancelRequest,
    ShopifyOrderPayment,
    ShopifyProductUpsertRequest,
    ShopifySettingsUpdate,
    ShopifyShop,
    ShopifyStoreRequest,
    ShopifyStoreRequestCreate,
    UserDB,
    WorkspaceUser,
    generate_prefixed_id,
)
from backend.routes.buildness import _get_latest_company
from backend.security import create_shopify_state_token, decode_shopify_state_token, decrypt_secret, encrypt_secret
from backend.services.email_service import send_shopify_payment_link_email, send_shopify_store_request_internal_email
from backend.services.shopify_order_sync_service import count_unsynced_paid_orders, reconcile_unsynced_shopify_payments
from backend.services.buildshop_service import (
    get_buildshop_readiness,
    provision_catalog,
    provision_theme,
    provision_webhook,
)
from backend.services.shopify_service import (
    SHOPIFY_CLIENT_ID,
    SHOPIFY_MANUAL_GATEWAY_NAME,
    XEPAY_WEBHOOK_TOPICS,
    ShopifyAPIError,
    ShopifyRateLimitError,
    ShopifyScopeError,
    build_authorize_url,
    cancel_order,
    create_customer,
    create_draft_order,
    create_product,
    delete_draft_order,
    delete_xepay_webhooks,
    exchange_code_for_token,
    get_shop_configuration,
    get_shop_info,
    is_order_webhook_registered,
    is_valid_shop_domain,
    list_customers,
    list_orders,
    list_products,
    register_app_uninstalled_webhook,
    register_customer_created_webhook,
    register_customer_deleted_webhook,
    register_customer_updated_webhook,
    register_order_deleted_webhook,
    register_order_updated_webhook,
    register_refund_created_webhook,
    register_order_webhook,
    update_draft_order,
    register_product_created_webhook,
    register_product_deleted_webhook,
    register_product_updated_webhook,
    update_customer,
    update_product,
    verify_hmac,
)

PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "https://api.xepay.finance")

router = APIRouter()
logger = logging.getLogger(__name__)


def _frame_ancestors_header(shop: str) -> dict:
    """Content-Security-Policy frame-ancestors : autorise EXPLICITEMENT
    Shopify à afficher nos pages dans son iframe (admin.shopify.com ET le
    domaine {shop} historique) - recommandé par Shopify pour toute page
    d'app embarquée. N'a aucun rapport avec le blocage observé sur
    Connect1 (qui venait de NOUS en train de tenter d'afficher LEUR
    domaine dans l'iframe, pas l'inverse) mais c'est la même famille de
    règle anti-clickjacking, posée ici par rigueur plutôt que de laisser
    le navigateur appliquer un défaut implicite."""
    return {"Content-Security-Policy": f"frame-ancestors https://{shop} https://admin.shopify.com;"}


def _embedded_connected_html(shop: str) -> str:
    """Page minimale servie DANS l'iframe Shopify quand la boutique est
    déjà connectée (ShopifyShop.access_token présent) - le meta
    "shopify-api-key" + app-bridge.js sont requis par Shopify pour
    qu'une app embarquée reste valide dans son iframe (sans ça, Shopify
    affiche sa propre erreur "app non embarquée correctement"). Pas
    encore de vrai tableau de bord embarqué ici (hors périmètre de ce
    correctif, qui ne visait qu'à débloquer l'ouverture de l'app) -
    seulement la confirmation que la connexion a réussi."""
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="shopify-api-key" content="{SHOPIFY_CLIENT_ID}">
<script src="https://cdn.shopify.com/shopifycloud/app-bridge.js"></script>
<title>Xepay Sync</title>
</head>
<body style="font-family:-apple-system,sans-serif;padding:2rem;color:#1a1a1a;">
<h2>Xepay Sync est connecté</h2>
<p>La boutique <strong>{shop}</strong> est synchronisée avec Xepay.</p>
</body>
</html>"""


def _oauth_redirect_html(authorize_url: str) -> str:
    """Page de "breakout" hors iframe - voir le docstring en tête de
    fichier pour l'incident Connect1 du 2026-11-24 qui a motivé ce
    correctif. JAMAIS un 302 HTTP classique ici : cette page est 200 OK
    et son SEUL contenu utile est ce script, qui fait naviguer la fenêtre
    de PLUS HAUT NIVEAU (window.top, jamais self si on est dans l'iframe)
    vers l'écran de consentement OAuth Shopify - admin.shopify.com refuse
    d'être affiché À L'INTÉRIEUR d'une iframe (X-Frame-Options: deny),
    donc seule la fenêtre de plus haut niveau peut s'y rendre.
    json.dumps() : échappe correctement authorize_url pour une injection
    sûre dans le <script>, même si l'URL (construite par urlencode, voir
    build_authorize_url) ne contient déjà aucun caractère dangereux."""
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Xepay Sync</title></head>
<body>
<script>
(function() {{
  var url = {json.dumps(authorize_url)};
  if (window.top === window.self) {{
    window.location.assign(url);
  }} else {{
    window.top.location.assign(url);
  }}
}})();
</script>
</body>
</html>"""


def handle_shopify_app_entry(params: dict, db: Session) -> Response:
    shop = params.get("shop")
    if not shop or not is_valid_shop_domain(shop):
        raise HTTPException(status_code=400, detail="Domaine shop invalide")

    if not verify_hmac(params):
        raise HTTPException(status_code=401, detail="Signature hmac invalide")

    headers = _frame_ancestors_header(shop)

    existing = db.query(ShopifyShop).filter(ShopifyShop.shop_domain == shop).first()
    if existing and existing.access_token:
        return HTMLResponse(_embedded_connected_html(shop), headers=headers)

    # Pas encore de token pour cette boutique (première installation ou
    # scopes révoqués/ré-installation) : on lance/reprend le consentement
    # OAuth. state signé (create_shopify_state_token) - revérifié par
    # shopify_callback ci-dessous, seule protection CSRF du flux (aucune
    # session serveur n'existe à ce stade pour stocker un nonce
    # autrement, voir security.py). La redirection elle-même passe par
    # _oauth_redirect_html (breakout JS), PAS un RedirectResponse - voir
    # le docstring en tête de fichier.
    state = create_shopify_state_token("")
    authorize_url = build_authorize_url(shop, state)
    return HTMLResponse(_oauth_redirect_html(authorize_url), headers=headers)


@router.get("/auth/shopify/callback")
async def shopify_callback(request: Request, db: Session = Depends(get_db)):
    params = dict(request.query_params)
    shop = params.get("shop")
    code = params.get("code")

    if not shop or not code or not params.get("hmac"):
        raise HTTPException(status_code=400, detail="Paramètres shop/code/hmac manquants")

    # Validé AVANT tout usage de "shop" dans une URL sortante (voir
    # is_valid_shop_domain, anti-SSRF) - un domaine hors *.myshopify.com
    # est rejeté ici, jamais seulement loggé.
    if not is_valid_shop_domain(shop):
        raise HTTPException(status_code=400, detail="Domaine shop invalide")

    if not verify_hmac(params):
        raise HTTPException(status_code=401, detail="Signature hmac invalide")

    # "state" OPTIONNEL (revenu en arrière le 2026-11-24 - rendu
    # obligatoire par erreur précédemment) : CORRIGÉ après avoir constaté
    # que access_token ne se mettait JAMAIS à jour en base lors d'une
    # ré-autorisation déclenchée nativement par Shopify (le bandeau
    # "nouvelle version disponible, mettre à jour les autorisations" qui
    # apparaît automatiquement dans l'admin Shopify après la publication
    # d'une nouvelle version de l'app) - ce flux natif ne passe JAMAIS
    # par GET /shopify/install (seul émetteur du state signé), donc
    # aucun state valide n'accompagne son callback. Avec state
    # obligatoire, cette route rejetait alors SYSTÉMATIQUEMENT ce
    # callback (400 "state manquant") avant même d'écrire quoi que ce
    # soit en base - exactement le symptôme observé ("le token ne se met
    # jamais à jour"), quelle que soit la méthode utilisée côté Shopify.
    #
    # La vraie protection anti-forgerie de ce callback reste verify_hmac
    # ci-dessus (déjà obligatoire) : elle prouve que la requête vient
    # réellement de Shopify (signée avec SHOPIFY_CLIENT_SECRET), que le
    # state soit présent ou non. state ne sert plus qu'à résoudre
    # OPPORTUNÉMENT le merchant_id quand le flux est bien passé par
    # /shopify/install (voir handle_shopify_app_entry/shopify_install) -
    # absent ou invalide, merchant_id reste simplement NULL/inchangé,
    # jamais une erreur bloquante.
    state = params.get("state")
    merchant_id = None
    if state:
        decoded_state = decode_shopify_state_token(state)
        if decoded_state:
            merchant_id = decoded_state.get("sub") or None

    try:
        token_data = await exchange_code_for_token(shop, code)
    except ShopifyAPIError as e:
        logger.warning("Échec échange code Shopify pour %s : %s", shop, e.status_code)
        raise HTTPException(status_code=502, detail="Échec de l'échange avec Shopify") from e

    access_token = token_data.get("access_token")
    if not access_token:
        # Jamais le corps de token_data dans un log/une exception : même en
        # cas de réponse 2xx malformée, il peut contenir shpat_... - voir
        # tête de fichier.
        logger.warning("Réponse Shopify 2xx sans access_token pour %s", shop)
        raise HTTPException(status_code=502, detail="Réponse Shopify inattendue")

    encrypted_token = encrypt_secret(access_token)
    scope = token_data.get("scope")

    existing = db.query(ShopifyShop).filter(ShopifyShop.shop_domain == shop).first()
    if existing:
        existing.access_token = encrypted_token
        existing.scope = scope
        # Ré-installation après une désinstallation (webhook app/
        # uninstalled, voir routes/webhook/shopify.py) - redevient
        # "connectée" immédiatement, jamais besoin d'attendre quoi que
        # ce soit d'autre.
        existing.uninstalled_at = None
        if merchant_id:
            existing.merchant_id = merchant_id
    else:
        db.add(ShopifyShop(
            shop_domain=shop,
            merchant_id=merchant_id,
            access_token=encrypted_token,
            scope=scope,
        ))
    db.commit()

    # Enregistrement des webhooks - UNIQUEMENT best-effort (chacun
    # indépendamment protégé) : un échec ici (réseau, token déjà
    # invalidé juste après coup...) ne doit jamais faire échouer le
    # callback OAuth lui-même, qui a déjà réussi et déjà committé le
    # token. orders/create : sans lui, "Payer via Xepay" (routes/
    # webhook/shopify.py) ne recevra simplement jamais de commande.
    # app/uninstalled : sans lui, ShopifyShop.uninstalled_at ne sera
    # jamais posé si le marchand désinstalle l'app.
    try:
        await register_order_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook orders/create pour %s", shop)
    try:
        await register_app_uninstalled_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook app/uninstalled pour %s", shop)
    # products/create, customers/create, +update/delete (ajoutés le
    # 2026-11-28) : centre de notifications (models.Notification) - sans
    # eux, le marchand n'est jamais averti d'un produit/client créé,
    # modifié ou supprimé directement sur sa boutique Shopify (ni d'une
    # commande modifiée/supprimée, voir orders/updated + orders/delete
    # plus bas).
    try:
        await register_product_created_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook products/create pour %s", shop)
    try:
        await register_customer_created_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook customers/create pour %s", shop)
    # Modification/suppression (ajoutés le 2026-11-28, même centre de
    # notifications) - best-effort, même raison que les 4 webhooks
    # ci-dessus : un échec ici ne doit jamais faire échouer le callback
    # OAuth, qui a déjà réussi et déjà committé le token.
    try:
        await register_product_updated_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook products/update pour %s", shop)
    try:
        await register_product_deleted_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook products/delete pour %s", shop)
    try:
        await register_customer_updated_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook customers/update pour %s", shop)
    try:
        await register_customer_deleted_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook customers/delete pour %s", shop)
    try:
        await register_order_updated_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook orders/updated pour %s", shop)
    try:
        await register_order_deleted_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook orders/delete pour %s", shop)
    # refunds/create (ajouté le 2026-11-28, demande explicite) : sans ce
    # webhook, un remboursement initié directement dans l'admin Shopify
    # ne rembourserait jamais réellement le client via Stripe (voir
    # sync_shopify_initiated_refund, services/shopify_order_sync_service.py).
    try:
        await register_refund_created_webhook(shop, access_token)
    except ShopifyAPIError:
        logger.exception("Échec de l'enregistrement du webhook refunds/create pour %s", shop)

    # Rattrape les commandes restées désynchronisées côté Shopify avant
    # cette (re)connexion (ajouté le 2026-11-28) - le nouveau token peut
    # réussir là où l'ancien a échoué (ex. token révoqué au moment du
    # paiement). Best-effort, même raison que les webhooks ci-dessus :
    # un échec ici ne doit jamais faire échouer le callback OAuth.
    # run_isolated OBLIGATOIRE ici : cette route est `async def`, donc un
    # appel direct exécuterait reconcile_unsynced_shopify_payments SUR la
    # boucle d'événements - elle boucle sur CHAQUE commande désynchronisée
    # avec jusqu'à ~70s de backoff chacune, ce qui gelait tout le worker
    # (toutes les requêtes de tous les marchands) pendant une panne
    # Shopify, et pas seulement une place du pool de threads.
    try:
        await run_isolated(reconcile_unsynced_shopify_payments, db, shop)
    except Exception:
        logger.exception("Échec de la reconciliation des paiements Shopify pour %s", shop)

    # Redirige vers l'admin Shopify de la boutique (jamais vers
    # app.xepay.finance) : une app embarquée doit rester embarquée après
    # le consentement OAuth - Shopify recharge alors l'iframe sur l'URL
    # d'application (GET /, voir handle_shopify_app_entry ci-dessus), qui
    # trouvera cette fois un ShopifyShop.access_token et affichera la
    # page connectée au lieu de relancer l'OAuth (pas de boucle). Jamais
    # le token (ni son préfixe) dans cette URL ni dans un log.
    return RedirectResponse(url=f"https://{shop}/admin/apps/{SHOPIFY_CLIENT_ID}")


@router.get("/shopify/install")
def shopify_install(
    shop: str,
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_integration")),
):
    """Point d'entrée authentifié (Paramètres > Intégrations côté SPA,
    voir frontend/pages/spa/views/parametres.js) - RATTACHE réellement
    la boutique au marchand : contrairement à handle_shopify_app_entry
    (déclenchée par Shopify lui-même, qui ne connaît aucun merchant_id
    Xepay), cette route tourne dans une session Xepay authentifiée et
    peut donc signer le "state" avec le VRAI workspace_id
    (membership.workspace_id), que shopify_callback lira pour poser
    ShopifyShop.merchant_id.

    PAS un breakout iframe ici (contrairement à handle_shopify_app_entry)
    : cette page n'est JAMAIS chargée dans l'iframe Shopify - le marchand
    clique un lien depuis app.xepay.finance (fenêtre top-level normale),
    donc un Location HTTP classique vers /admin/oauth/authorize fonctionne
    sans aucun problème X-Frame-Options (voir le docstring en tête de
    fichier pour l'incident Connect1 - il ne concernait QUE le cas
    embarqué)."""
    if not is_valid_shop_domain(shop):
        raise HTTPException(status_code=400, detail="Domaine shop invalide (attendu : boutique.myshopify.com)")

    state = create_shopify_state_token(membership.workspace_id)
    return RedirectResponse(url=build_authorize_url(shop, state))


@router.get("/shopify/status")
def shopify_status(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_integration")),
):
    """Statut de connexion pour CE workspace (Paramètres > Intégrations) -
    ne renvoie jamais le token, même chiffré."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        return {"connected": False}
    return {
        "connected": True,
        "shop_domain": shop_row.shop_domain,
        "scope": shop_row.scope,
        # Réglages modifiables (PATCH /shopify/settings) - manual_gateway_name
        # est renvoyé résolu (valeur propre à la boutique ou défaut de la
        # plateforme) pour que l'UI affiche ce qui s'applique RÉELLEMENT,
        # avec is_default pour distinguer les deux cas.
        "manual_gateway_name": shop_row.manual_gateway_name or SHOPIFY_MANUAL_GATEWAY_NAME,
        "manual_gateway_name_is_default": not (shop_row.manual_gateway_name or "").strip(),
    }


@router.patch("/shopify/settings")
def update_shopify_settings(
    body: ShopifySettingsUpdate,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_integration")),
):
    """Modifie les réglages Xepay de la boutique connectée (Paramètres >
    Shopify) - par opposition à GET /shopify/readiness, qui ne fait que
    LIRE la config réelle côté Shopify.

    Seul réglage exposé : manual_gateway_name, le nom de la méthode de
    paiement manuelle que le marchand a créée dans son admin Shopify.
    Jusqu'ici cette valeur était GLOBALE à toute la plateforme
    (SHOPIFY_MANUAL_GATEWAY_NAME) : un marchand l'ayant nommée autrement
    qu'"Xepay" voyait ses commandes ignorées SILENCIEUSEMENT (aucun lien
    créé, aucune erreur, client sans moyen de payer).

    Ne touche VOLONTAIREMENT ni la devise, ni le fuseau horaire, ni les
    scopes : les deux premiers sont en lecture seule côté API Shopify
    (vérifié le 2026-11-25, voir get_shop_info) et les scopes ne peuvent
    changer que par un nouveau consentement OAuth (GET /shopify/install,
    bouton "Renouveler les autorisations"). Les webhooks ont déjà leur
    action dédiée (POST /shopify/readiness/fix-webhook)."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")

    if body.manual_gateway_name is not None:
        name = body.manual_gateway_name.strip()
        # Chaîne vide = revenir explicitement au défaut de la plateforme
        # (NULL en base), jamais une passerelle qui ne matcherait rien -
        # _uses_xepay_gateway renvoie False sur une cible vide, ce qui
        # ignorerait TOUTES les commandes de la boutique.
        shop_row.manual_gateway_name = name or None

    db.commit()
    db.refresh(shop_row)
    logger.info(
        "Réglages Shopify mis à jour pour %s (workspace %s) - passerelle manuelle : %r",
        shop_row.shop_domain, membership.workspace_id, shop_row.manual_gateway_name,
    )
    return {
        "shop_domain": shop_row.shop_domain,
        "manual_gateway_name": shop_row.manual_gateway_name or SHOPIFY_MANUAL_GATEWAY_NAME,
        "manual_gateway_name_is_default": not (shop_row.manual_gateway_name or "").strip(),
    }


@router.post("/shopify/disconnect")
async def disconnect_shopify(
    body: ShopifyDisconnectRequest | None = None,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_integration")),
):
    """Déconnecte la boutique de Xepay (Paramètres > Shopify).

    uninstalled_at est le SEUL signal de déconnexion (même champ que le
    webhook app/uninstalled) : access_token n'est jamais vidé (contrainte
    explicite du modèle, "la colonne access_token ne doit jamais être
    vide"), il devient simplement inutilisé. Toutes les lectures le
    filtrent déjà (_get_connected_shop ici, _resolve_shop_merchant_id et
    le handler orders/create dans routes/webhook/shopify.py), donc poser
    ce champ suffit à couper tout contact Xepay -> Shopify.

    Les webhooks sont retirés côté Shopify en plus (delete_xepay_webhooks,
    services/shopify_service.py) pour couper aussi le sens Shopify ->
    Xepay : sans ça, Shopify continuerait de nous appeler indéfiniment.
    Best-effort, et JAMAIS bloquant : un token déjà révoqué ou Shopify
    injoignable ne doit pas empêcher la déconnexion côté Xepay.

    Réversible : se reconnecter via GET /shopify/install remet
    uninstalled_at à NULL et réenregistre les webhooks (voir
    shopify_callback) - la même ligne ShopifyShop est réutilisée
    (shop_domain UNIQUE).

    Garde-fou : refuse (409) s'il reste des commandes payées sur Xepay mais
    pas encore marquées payées sur Shopify - déconnecter à ce moment-là
    rendrait la synchronisation impossible, laissant des commandes payées
    affichées impayées sur la boutique. `force: true` passe outre
    explicitement."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")

    shop = shop_row.shop_domain
    force = bool(body.force) if body else False
    unsynced = count_unsynced_paid_orders(db, shop)
    if unsynced["total"] and not force:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{unsynced['total']} commande(s) payée(s) sur Xepay ne sont pas encore "
                "synchronisée(s) avec Shopify. Lancez \"Réessayer la synchronisation\" "
                "avant de déconnecter, ou confirmez la déconnexion malgré tout."
            ),
        )

    # Avant de poser uninstalled_at : une fois la boutique marquée
    # déconnectée, plus rien ne doit utiliser ce token (même règle que
    # partout ailleurs), y compris cet appel-ci.
    failed_topics: list[str] = []
    try:
        failed_topics = await delete_xepay_webhooks(shop, decrypt_secret(shop_row.access_token))
    except Exception:
        logger.exception("Échec du retrait des webhooks Shopify pour %s - déconnexion poursuivie", shop)
        failed_topics = [t for t, _ in XEPAY_WEBHOOK_TOPICS]

    shop_row.uninstalled_at = datetime.now(timezone.utc)
    db.commit()
    logger.info(
        "Boutique Shopify %s déconnectée (workspace %s) - webhooks non retirés : %s, commandes non synchronisées ignorées : %d",
        shop, membership.workspace_id, failed_topics or "aucun", unsynced["total"],
    )
    return {
        "shop_domain": shop,
        "disconnected": True,
        "webhooks_removed": not failed_topics,
        "failed_topics": failed_topics,
        "unsynced_orders_at_disconnect": unsynced["total"],
    }


# Demande d'une boutique Shopify "prête à l'emploi" (ajouté le
# 2026-11-27, même esprit que /buildness/correction-request plus haut
# dans ce fichier) : le transfert réel d'une boutique Buildshop déjà
# provisionnée (voir services/buildshop_service.py, section "Buildshop"
# plus bas dans ce fichier) reste une action PUREMENT MANUELLE (Partner
# Dashboard "Transfer store" - confirmé impossible à automatiser via
# l'API publique Shopify). Ces 2 routes n'assignent/ne transfèrent
# RIEN : elles enregistrent la demande et alertent un humain côté Xepay
# par email (voir ShopifyStoreRequest, models.py). Même capacité que
# /shopify/install ("manage_shopify_integration") : demander une
# boutique relève de la même responsabilité que la connecter.
@router.post("/shopify/store-request", status_code=201)
def create_shopify_store_request(
    body: ShopifyStoreRequestCreate,
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_integration")),
    db: Session = Depends(get_db),
):
    request_row = ShopifyStoreRequest(workspace_id=membership.workspace_id, note=body.note)
    db.add(request_row)
    db.commit()
    db.refresh(request_row)

    # owner_email/requester_email (jamais juste workspace_id, un humain
    # ne peut rien en faire) - workspace_id EST l'id du propriétaire par
    # convention dans tout ce projet, requester_email peut différer si
    # le propriétaire a personnalisé cette capacité pour un rôle moindre.
    owner = db.query(UserDB).filter(UserDB.id == membership.workspace_id).first()
    requester = db.query(UserDB).filter(UserDB.id == membership.user_id).first()
    send_shopify_store_request_internal_email(
        membership.workspace_id,
        owner.email if owner else None,
        requester.email if requester else None,
        body.note,
    )

    return {"id": request_row.id, "status": request_row.status, "created_at": request_row.created_at}


@router.get("/shopify/store-requests")
def list_shopify_store_requests(
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_integration")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ShopifyStoreRequest)
        .filter(ShopifyStoreRequest.workspace_id == membership.workspace_id)
        .order_by(ShopifyStoreRequest.created_at.desc())
        .all()
    )
    return [
        {"id": r.id, "note": r.note, "status": r.status, "created_at": r.created_at, "resolved_at": r.resolved_at}
        for r in rows
    ]


def _get_connected_shop(db: Session, workspace_id: str) -> ShopifyShop | None:
    """Résout la boutique connectée pour CE workspace - jamais par un
    "shop" fourni par le client (contrairement à handle_shopify_app_entry/
    shopify_callback, qui eux répondent à Shopify lui-même) : les
    endpoints de lecture ci-dessous (products/orders/customers) ne
    doivent jamais pouvoir lire les données d'une AUTRE boutique que
    celle réellement rattachée à ce workspace.

    Trié par updated_at (PAS installed_at, corrigé le 2026-11-24) :
    installed_at n'est posé qu'une seule fois, à la création de la
    ligne, jamais retouché ensuite (contrairement à updated_at,
    onupdate=... - voir models.ShopifyShop) - si ce workspace a plus
    d'une ligne ShopifyShop (ex. deux boutiques de test connectées à
    des moments différents), trier par installed_at aurait toujours
    renvoyé la boutique créée EN PREMIER/DERNIER selon l'ordre, jamais
    celle réellement rafraîchie le plus récemment (scope/token mis à
    jour via un reconsentement OAuth, qui ne change QUE updated_at) -
    symptôme observé : un scope qui semblait ne jamais se mettre à
    jour, alors qu'une AUTRE ligne, non affichée, l'était bien.

    uninstalled_at IS NULL (ajouté le 2026-11-28, webhook app/
    uninstalled) : une boutique désinstallée ne doit plus jamais
    apparaître comme "connectée" nulle part (GET /shopify/status,
    onglet Commerce...), même si access_token (jamais vidé, voir
    models.ShopifyShop) a toujours sa dernière valeur connue - celle-ci
    est révoquée côté Shopify, tout appel réel échouerait."""
    shop_row = (
        db.query(ShopifyShop)
        .filter(ShopifyShop.merchant_id == workspace_id, ShopifyShop.uninstalled_at.is_(None))
        .order_by(ShopifyShop.updated_at.desc())
        .first()
    )
    if not shop_row or not shop_row.access_token:
        return None
    return shop_row


# =========================================================
# Onglet "Shopify" de Commerce (voir frontend/pages/spa/views/
# commerce.js, renderShopify) - lecture DIRECTE depuis l'API Admin
# Shopify, demandée explicitement le 2026-11-24 : AUCUNE table miroir
# côté Xepay, AUCUN objet Stripe créé à partir de ces données - voir
# services/shopify_service.py (list_products/list_orders/list_customers,
# section dédiée). require_capability("view_shopify_data") (manager,
# même niveau que les onglets Stripe de Commerce) - distinct de
# "manage_shopify_integration" (owner), réservée à la connexion/
# déconnexion elle-même.
# =========================================================

@router.get("/shopify/products")
async def shopify_products(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("view_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    try:
        products = await list_products(shop_row.shop_domain, decrypt_secret(shop_row.access_token))
    except ShopifyScopeError:
        raise HTTPException(status_code=409, detail="Le scope read_products n'est pas accordé - reconnectez la boutique")
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError:
        logger.exception("Échec list_products pour %s", shop_row.shop_domain)
        raise HTTPException(status_code=502, detail="Impossible de récupérer les produits Shopify")
    return {"shop_domain": shop_row.shop_domain, "data": products}


@router.get("/shopify/orders")
async def shopify_orders(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("view_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    try:
        orders = await list_orders(shop_row.shop_domain, decrypt_secret(shop_row.access_token))
    except ShopifyScopeError:
        raise HTTPException(status_code=409, detail="Le scope read_orders n'est pas accordé - reconnectez la boutique")
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError:
        logger.exception("Échec list_orders pour %s", shop_row.shop_domain)
        raise HTTPException(status_code=502, detail="Impossible de récupérer les commandes Shopify")
    # Désynchronisations réelles (payé chez Xepay, encore impayé chez
    # Shopify) renvoyées avec la liste : évite un aller-retour séparé, et
    # c'est l'onglet où le marchand peut agir (bouton "Réessayer la
    # synchronisation").
    return {
        "shop_domain": shop_row.shop_domain,
        "data": orders,
        "unsynced": count_unsynced_paid_orders(db, shop_row.shop_domain),
    }


@router.get("/shopify/customers")
async def shopify_customers(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("view_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    # PLUS de pré-vérification sur ShopifyShop.scope (has_customers_scope,
    # retirée le 2026-11-24 - prouvée peu fiable : une boutique réelle
    # avait read_orders/read_products fonctionnels alors que cette même
    # chaîne ne les listait pas non plus). On tente l'appel réel et on
    # ne renvoie 409 QUE si Shopify le refuse vraiment (ShopifyScopeError,
    # extensions.code=="ACCESS_DENIED") - jamais une déduction a priori.
    try:
        customers = await list_customers(shop_row.shop_domain, decrypt_secret(shop_row.access_token))
    except ShopifyScopeError:
        # 409 (pas 404/403) : la boutique EST bien connectée, c'est
        # spécifiquement le scope client que Shopify refuse - le
        # frontend affiche un message dédié (voir renderShopify,
        # commerce.js), sans jamais bloquer products/orders qui restent
        # indépendants de ce scope.
        raise HTTPException(
            status_code=409,
            detail="Le scope read_customers n'est pas accordé - reconnectez la boutique après l'avoir ajouté au Partner Dashboard",
        )
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError:
        logger.exception("Échec list_customers pour %s", shop_row.shop_domain)
        raise HTTPException(status_code=502, detail="Impossible de récupérer les clients Shopify")
    return {"shop_domain": shop_row.shop_domain, "data": customers}


# =========================================================
# Écriture (demande du 2026-11-24) - require_capability("manage_shopify_data")
# (manager, même niveau que manage_stripe_billing côté Commerce Stripe) -
# distincte de "view_shopify_data" (lecture) et "manage_shopify_integration"
# (owner, connexion elle-même). Mêmes codes d'erreur que les endpoints de
# lecture (404/409/429/502) + 400 sur une userError Shopify (validation -
# jamais une vraie panne, voir chaque except ShopifyAPIError plus bas qui
# NE distingue PAS 400 vs 502 pour l'instant : _admin_graphql ne porte pas
# cette distinction côté exception, voir son docstring).
# =========================================================

@router.post("/shopify/customers")
async def shopify_create_customer(
    data: ShopifyCustomerUpsertRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    if not any([data.first_name, data.last_name, data.email, data.phone]):
        raise HTTPException(status_code=400, detail="Au moins un nom, email ou téléphone est requis")
    # PLUS de pré-vérification sur ShopifyShop.scope - voir shopify_customers
    # ci-dessus pour la raison (has_write_customers_scope retirée, prouvée
    # peu fiable). On tente l'appel réel, 409 UNIQUEMENT si Shopify refuse
    # vraiment (ShopifyScopeError - except SPÉCIFIQUE, placé AVANT le
    # except ShopifyAPIError générique ci-dessous, sinon ce dernier
    # l'intercepterait en premier puisque ShopifyScopeError en est une
    # sous-classe).
    try:
        customer = await create_customer(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token),
            data.first_name, data.last_name, data.email, data.phone,
        )
    except ShopifyScopeError:
        raise HTTPException(
            status_code=409,
            detail="Le scope write_customers n'est pas accordé - reconnectez la boutique après l'avoir ajouté au Partner Dashboard",
        )
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec customerCreate pour %s : %s", shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la création de ce client")
    return {"shop_domain": shop_row.shop_domain, "data": customer}


@router.patch("/shopify/customers/{customer_id}")
async def shopify_update_customer(
    customer_id: str,
    data: ShopifyCustomerUpsertRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    try:
        customer = await update_customer(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token), customer_id,
            data.first_name, data.last_name, data.email, data.phone,
        )
    except ShopifyScopeError:
        raise HTTPException(
            status_code=409,
            detail="Le scope write_customers n'est pas accordé - reconnectez la boutique après l'avoir ajouté au Partner Dashboard",
        )
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec customerUpdate pour %s : %s", shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la modification de ce client")
    return {"shop_domain": shop_row.shop_domain, "data": customer}


@router.post("/shopify/products")
async def shopify_create_product(
    data: ShopifyProductUpsertRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    try:
        product = await create_product(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token),
            data.title, data.description, data.price, data.status,
        )
    except ShopifyScopeError:
        raise HTTPException(status_code=409, detail="Le scope write_products n'est pas accordé - reconnectez la boutique")
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec productCreate pour %s : %s", shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la création de ce produit")
    return {"shop_domain": shop_row.shop_domain, "data": product}


@router.patch("/shopify/products/{product_id}")
async def shopify_update_product(
    product_id: str,
    data: ShopifyProductUpsertRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    try:
        product = await update_product(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token), product_id,
            data.title, data.description, data.status,
        )
    except ShopifyScopeError:
        raise HTTPException(status_code=409, detail="Le scope write_products n'est pas accordé - reconnectez la boutique")
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec productUpdate pour %s : %s", shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la modification de ce produit")
    return {"shop_domain": shop_row.shop_domain, "data": product}


@router.post("/shopify/orders/{order_id}/cancel")
async def shopify_cancel_order(
    order_id: str,
    data: ShopifyOrderCancelRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    try:
        job = await cancel_order(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token), order_id,
            data.reason, data.restock, data.notify_customer, data.staff_note,
        )
    except ShopifyScopeError:
        raise HTTPException(status_code=409, detail="Le scope write_orders n'est pas accordé - reconnectez la boutique")
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec orderCancel pour %s : %s", shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé l'annulation de cette commande")
    # orderCancel est ASYNCHRONE côté Shopify (voir cancel_order,
    # services/shopify_service.py) - "job" porte id/done, done vaut
    # presque toujours false ici : c'est une annulation LANCÉE, pas
    # confirmée. Le frontend doit l'afficher comme telle.
    return {"shop_domain": shop_row.shop_domain, "job": job}


# =========================================================
# Commande créée DEPUIS le dashboard Xepay pour un client du marchand
# (demande explicite du 2026-11-28 : "le marchand doit comprendre que
# cette commande... est payée via un lien xepay") - voir
# services/shopify_service.py::create_draft_order/complete_draft_order
# pour la discussion complète (draftOrderInvoiceSend écarté, jamais via
# le checkout Shopify natif). Même capacité que les autres écritures
# Shopify (manage_shopify_data). Le Link généré ici suit EXACTEMENT le
# même schéma que shopify_orders_create_webhook (routes/webhook/
# shopify.py) - token haché, pas d'expiration, max_uses=1 - afin que
# tout le reste du flux de paiement Xepay (page /pay/{token}, webhook
# process_checkout_session_payment) traite ce lien sans aucune
# distinction particulière.
# =========================================================

@router.post("/shopify/draft-orders", status_code=201)
async def create_shopify_draft_order(
    data: ShopifyDraftOrderCreateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")

    line_items = [item.model_dump() for item in data.line_items]
    # note/tags : AFFICHÉS sur la commande résultante dans l'admin Shopify
    # du marchand (voir create_draft_order) - c'est ce qui permet au
    # marchand de comprendre, en consultant Shopify, que cette commande
    # précise a été créée depuis Xepay et sera payée via un lien Xepay
    # (paymentGatewayNames ne le précisera pas, voir complete_draft_order).
    note = "Commande créée depuis le dashboard Xepay - payée via un lien de paiement Xepay."
    if data.note:
        note = f"{note} {data.note}"

    try:
        draft_order = await create_draft_order(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token), line_items,
            customer_email=data.customer_email, note=note, tags=["Xepay"],
        )
    except ShopifyScopeError:
        raise HTTPException(
            status_code=409,
            detail="Le scope write_draft_orders n'est pas accordé - reconnectez la boutique après l'avoir ajouté au Partner Dashboard",
        )
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec draftOrderCreate pour %s : %s", shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la création de cette commande")

    draft_order_gid = draft_order.get("id")
    if not draft_order_gid:
        logger.error("draftOrderCreate sans id pour %s : %s", shop_row.shop_domain, draft_order)
        raise HTTPException(status_code=502, detail="Réponse Shopify inattendue")

    total = (draft_order.get("totalPriceSet") or {}).get("shopMoney") or {}
    amount = total.get("amount")
    currency = total.get("currencyCode") or "USD"

    raw_token = generate_prefixed_id("pl")
    hashed_token = hashlib.sha256(raw_token.encode()).hexdigest()
    pay_url = f"{PUBLIC_API_URL}/pay/{raw_token}"

    link = Link(
        id=generate_prefixed_id("lk"),
        token=hashed_token,
        user_id=membership.workspace_id,
        email=data.customer_email,
        name=f"Commande Shopify {data.customer_name or data.customer_email}",
        amount=float(amount) if amount is not None else None,
        currency=str(currency).upper(),
        url=pay_url,
        created_at=datetime.now(timezone.utc),
        active=True,
        # Pas d'expiration, max_uses=1 : même convention que le Link généré
        # par shopify_orders_create_webhook (routes/webhook/shopify.py).
        expires_at=None,
        max_uses=1,
        link_metadata={
            "workspace_id": membership.workspace_id,
            "user_id": membership.workspace_id,
            "xepay_type": "shopify_draft_order_payment",
            "shopify_shop_domain": shop_row.shop_domain,
            "shopify_draft_order_gid": draft_order_gid,
        },
        source="shopify",
    )
    db.add(link)
    db.flush()

    db.add(ShopifyDraftOrderPayment(
        shop_domain=shop_row.shop_domain,
        draft_order_gid=draft_order_gid,
        link_id=link.id,
        merchant_id=membership.workspace_id,
    ))
    db.commit()

    try:
        send_shopify_payment_link_email(data.customer_email, data.customer_name or data.customer_email, amount, currency, pay_url)
    except Exception:
        # Best-effort, même convention que shopify_orders_create_webhook : le
        # Link existe déjà et reste consultable/renvoyable depuis le
        # dashboard Xepay même si cet envoi échoue.
        logger.exception("Échec envoi email lien Xepay pour la commande Shopify (draft %s)", draft_order_gid)

    return {"shop_domain": shop_row.shop_domain, "draft_order_gid": draft_order_gid, "pay_url": pay_url, "customer_email": data.customer_email}


def _get_editable_draft_order(db: Session, workspace_id: str, draft_order_gid: str):
    """Retrouve une commande brouillon de CE workspace encore modifiable,
    avec son Link Xepay. Deux refus distincts, volontairement séparés :

    - 404 : brouillon inconnu, ou appartenant à un autre workspace (jamais
      une fuite d'information sur l'existence d'un brouillon d'autrui).
    - 409 : déjà payé - draftOrderUpdate/draftOrderDelete n'ont plus de
      sens, l'argent est encaissé. Un remboursement est alors le seul
      recours (voir POST /payments/{id}/refund).

    Le refus 409 ne se contente PAS de completed_at : ce champ n'est posé
    qu'une fois draftOrderComplete réussi, or un paiement peut être
    acquis côté Xepay sans que cette synchro soit encore passée (c'est
    exactement le cas de désynchronisation que couvre
    count_unsynced_paid_orders). Se fier à completed_at seul laisserait
    donc supprimer une commande DÉJÀ PAYÉE par le client : encaissement
    sans contrepartie. Le critère réel est l'existence d'un Payment
    "paid" rattaché au Link - le même que
    _resolve_xepay_reference_for_link (shopify_order_sync_service.py)."""
    record = (
        db.query(ShopifyDraftOrderPayment)
        .filter(
            ShopifyDraftOrderPayment.draft_order_gid == draft_order_gid,
            ShopifyDraftOrderPayment.merchant_id == workspace_id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Commande brouillon introuvable")
    link = db.query(Link).filter(Link.id == record.link_id).first()
    already_paid = record.completed_at is not None
    if not already_paid and link:
        already_paid = (
            db.query(Payment)
            .filter(Payment.link_id == link.id, Payment.status == "paid")
            .first()
            is not None
        )
    if already_paid:
        raise HTTPException(
            status_code=409,
            detail="Cette commande est déjà payée - elle ne peut plus être modifiée ni supprimée",
        )
    return record, link


@router.patch("/shopify/draft-orders/{draft_order_gid:path}")
async def update_shopify_draft_order(
    draft_order_gid: str,
    data: ShopifyDraftOrderUpdateRequest,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    """Modifie une commande créée depuis Xepay et PAS ENCORE PAYÉE.

    Le montant du Link Xepay est reporté depuis le total recalculé par
    Shopify : sans ça, le client paierait l'ancien montant pour une
    commande qui en attend un autre, et draftOrderComplete marquerait
    payée une commande dont le règlement ne correspond pas.

    Le lien de paiement reste le MÊME (même token, même URL) - l'email
    déjà reçu par le client continue de fonctionner. Aucun nouvel email
    n'est envoyé : c'est au marchand de prévenir son client que le
    montant a changé, Xepay n'a pas à décider d'écrire au client dans
    son dos."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")

    record, link = _get_editable_draft_order(db, membership.workspace_id, draft_order_gid)
    if record.shop_domain != shop_row.shop_domain:
        raise HTTPException(status_code=404, detail="Commande brouillon introuvable")

    note = "Commande créée depuis le dashboard Xepay - payée via un lien de paiement Xepay."
    if data.note:
        note = f"{note} {data.note}"

    try:
        draft_order = await update_draft_order(
            shop_row.shop_domain, decrypt_secret(shop_row.access_token), draft_order_gid,
            [item.model_dump() for item in data.line_items], note=note,
        )
    except ShopifyScopeError:
        raise HTTPException(
            status_code=409,
            detail="Le scope write_draft_orders n'est pas accordé - reconnectez la boutique après l'avoir ajouté au Partner Dashboard",
        )
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec draftOrderUpdate pour %s (%s) : %s", draft_order_gid, shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la modification de cette commande")

    total = (draft_order.get("totalPriceSet") or {}).get("shopMoney") or {}
    amount = total.get("amount")
    currency = total.get("currencyCode")
    if link and amount is not None:
        link.amount = float(amount)
        if currency:
            link.currency = str(currency).upper()
        db.commit()

    return {
        "shop_domain": shop_row.shop_domain,
        "draft_order_gid": draft_order_gid,
        "amount": float(amount) if amount is not None else None,
        "currency": (currency or (link.currency if link else None)),
        "pay_url": link.url if link else None,
    }


@router.delete("/shopify/draft-orders/{draft_order_gid:path}")
async def delete_shopify_draft_order(
    draft_order_gid: str,
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    """Supprime une commande créée depuis Xepay et PAS ENCORE PAYÉE.

    Shopify n'offre pas d'"annulation" pour un brouillon (orderCancel ne
    vaut que pour une vraie Order) : la suppression est le seul recours
    pour une commande créée par erreur.

    Le Link Xepay est désactivé DANS la même opération - sans ça, le
    client pourrait encore payer une commande qui n'existe plus côté
    Shopify, l'argent arriverait, et draftOrderComplete échouerait sur un
    brouillon supprimé : encaissement sans contrepartie.

    Ordre volontaire : Shopify d'abord, désactivation locale ensuite. Si
    Shopify refuse, rien n'est désactivé et le lien reste valide (la
    commande existe toujours). L'inverse laisserait un lien mort pour une
    commande bien vivante."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")

    record, link = _get_editable_draft_order(db, membership.workspace_id, draft_order_gid)
    if record.shop_domain != shop_row.shop_domain:
        raise HTTPException(status_code=404, detail="Commande brouillon introuvable")

    try:
        await delete_draft_order(shop_row.shop_domain, decrypt_secret(shop_row.access_token), draft_order_gid)
    except ShopifyScopeError:
        raise HTTPException(
            status_code=409,
            detail="Le scope write_draft_orders n'est pas accordé - reconnectez la boutique après l'avoir ajouté au Partner Dashboard",
        )
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError as e:
        logger.warning("Échec draftOrderDelete pour %s (%s) : %s", draft_order_gid, shop_row.shop_domain, e.body)
        raise HTTPException(status_code=400, detail="Shopify a refusé la suppression de cette commande")

    if link:
        # `deleted`, PAS `active` : la route publique de paiement
        # (GET /pay/{token}, routes/lien.py) ne teste QUE link.deleted,
        # max_uses/paiements réussis et expires_at - jamais link.active,
        # qui ne sert qu'à filtrer un export (routes/export.py). Poser
        # active=False n'aurait donc rien empêché : le client aurait pu
        # payer une commande supprimée côté Shopify.
        link.deleted = True
        link.active = False
        db.commit()
    # ShopifyDraftOrderPayment est volontairement CONSERVÉE, sans
    # marqueur de suppression : aucun code ne la confondrait avec un
    # brouillon vivant (reconcile_unsynced_shopify_payments l'ignore
    # faute de Payment payé, et la liste de l'onglet Commerce est lue en
    # direct chez Shopify, où le brouillon n'existe plus). Ajouter une
    # colonne deleted_at imposerait une migration pour une information
    # que rien ne consomme.

    return {"shop_domain": shop_row.shop_domain, "draft_order_gid": draft_order_gid, "deleted": True}


@router.get("/shopify/draft-orders")
def list_shopify_draft_orders(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("view_shopify_data")),
):
    """Historique des commandes créées DEPUIS le dashboard Xepay (ajouté
    le 2026-11-28, demande explicite : le marchand veut aussi les VOIR
    sur le dashboard, pas seulement les créer) - scopé par merchant_id,
    jamais par _get_connected_shop : contrairement aux autres endpoints
    de lecture Shopify ci-dessus, cet historique reste consultable même
    si la boutique a depuis été déconnectée/reconnectée (registre propre
    à Xepay, voir ShopifyDraftOrderPayment).

    Montant/email/lien proviennent du Link Xepay associé (jamais stockés
    une seconde fois sur ShopifyDraftOrderPayment) - "status" est déduit
    de completed_at/refunded_at + Payment.status une fois refunded_at
    posé (ajouté le 2026-11-28 : refunded_at seul ne distingue pas un
    remboursement total d'un partiel - voir sync_draft_order_refund_
    with_shopify/sync_shopify_initiated_refund, qui acceptent un montant
    partiel - alors que Payment.status, lui, porte déjà cette
    distinction "refunded"/"partially_refunded", même convention que
    l'onglet Paiements). Sans appel Shopify à chaque affichage, cette
    table existe justement pour éviter ça."""
    rows = (
        db.query(ShopifyDraftOrderPayment, Link)
        .join(Link, Link.id == ShopifyDraftOrderPayment.link_id)
        .filter(ShopifyDraftOrderPayment.merchant_id == membership.workspace_id)
        .order_by(ShopifyDraftOrderPayment.created_at.desc())
        .all()
    )

    def _status_for(draft_payment, link) -> str:
        if draft_payment.refunded_at:
            payment = (
                db.query(Payment)
                .filter(Payment.link_id == link.id, Payment.status.in_(["refunded", "partially_refunded"]))
                .order_by(Payment.created_at.desc())
                .first()
            )
            if payment and payment.status == "partially_refunded":
                return "partially_refunded"
            return "refunded"
        return "paid" if draft_payment.completed_at else "pending"

    return {
        "data": [
            {
                "id": draft_payment.id,
                "customer_email": link.email,
                "label": link.name,
                "amount": link.amount,
                "currency": link.currency,
                "pay_url": link.url,
                "status": _status_for(draft_payment, link),
                "completed_at": draft_payment.completed_at,
                "refunded_at": draft_payment.refunded_at,
                "created_at": draft_payment.created_at,
                "shopify_draft_order_gid": draft_payment.draft_order_gid,
            }
            for draft_payment, link in rows
        ]
    }


def _resync_shopify_payments_blocking(db: Session, workspace_id: str) -> dict:
    shop_row = _get_connected_shop(db, workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    result = reconcile_unsynced_shopify_payments(db, shop_row.shop_domain)
    return {"shop_domain": shop_row.shop_domain, **result}


@router.post("/shopify/resync")
async def resync_shopify_payments(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    """Bouton "Réessayer la synchronisation" (Commerce > Shopify, ajouté
    le 2026-11-28) - complète le retry automatique avec backoff
    (sync_order_paid_with_shopify/sync_draft_order_paid_with_shopify,
    shopify_order_sync_service.py) pour les 2 cas qu'il ne couvre pas :
    une panne Shopify plus longue que ses ~70s de patience, ou un
    marchand qui préfère réessayer manuellement plutôt que d'attendre
    une reconnexion (voir aussi le rattrapage automatique dans
    shopify_callback). Même capacité que les autres écritures Shopify
    (manage_shopify_data).

    `async def` + run_isolated plutôt qu'une route `def` : reconcile_
    unsynced_shopify_payments boucle sur CHAQUE commande désynchronisée
    avec jusqu'à ~70s de backoff chacune (donc potentiellement plusieurs
    MINUTES sur une boutique qui en a plusieurs). Déclarée `def`, cette
    route occupait tout ce temps une place du pool par défaut de 40,
    partagé avec les ~160 autres routes synchrones de l'app."""
    return await run_isolated(_resync_shopify_payments_blocking, db, membership.workspace_id)


# =========================================================
# "Buildshop" - rapport de préparation technique de la boutique (demande
# du 2026-11-25) : AUCUNE UI/thème/design, uniquement la lecture d'état
# réel (jamais ShopifyShop.scope, voir PR #107) et UNE SEULE action
# corrective, l'enregistrement du webhook orders/create - idempotent et
# sans risque. Devise/fuseau horaire/taxes/marchés restent des SIGNAUX
# affichés pour action manuelle du marchand, jamais corrigés
# automatiquement (devise/fuseau horaire sont de toute façon en lecture
# seule côté API Shopify, vérifié le 2026-11-25 - voir get_shop_info).
# =========================================================

def _check(key: str, label: str, status: str, detail: str) -> dict:
    return {"key": key, "label": label, "status": status, "detail": detail}


@router.get("/shopify/readiness")
async def shopify_readiness(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("view_shopify_data")),
):
    """Rapport de préparation technique - chaque item est vérifié par un
    VRAI appel Shopify (jamais une déduction depuis une colonne stockée,
    leçon de PR #107). Purement en LECTURE - aucun effet de bord, voir
    POST /shopify/readiness/fix-webhook pour la seule action corrective
    disponible."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    shop = shop_row.shop_domain
    token = decrypt_secret(shop_row.access_token)

    checks = []

    # Webhook orders/create - seul item avec une action corrective (voir
    # POST /shopify/readiness/fix-webhook).
    try:
        registered = await is_order_webhook_registered(shop, token)
        checks.append(_check(
            "orders_webhook", "Webhook commandes",
            "ok" if registered else "warning",
            "Enregistré - les commandes Shopify génèrent bien un lien Xepay." if registered
            else "Non enregistré - aucune commande ne générera de lien Xepay tant que ce n'est pas corrigé.",
        ))
    except ShopifyAPIError:
        logger.exception("Échec vérification webhook orders/create pour %s", shop)
        checks.append(_check("orders_webhook", "Webhook commandes", "error", "Impossible de vérifier (erreur Shopify)."))

    # Devise/fuseau horaire - SIGNAL uniquement, jamais corrigé (lecture
    # seule côté API, voir get_shop_info).
    shop_legal_name = None
    try:
        info = await get_shop_info(shop, token)
        currency = info.get("currencyCode")
        currency_ok = currency == "USD"
        checks.append(_check(
            "currency", "Devise de la boutique",
            "ok" if currency_ok else "warning",
            f"{currency or '—'}" + ("" if currency_ok else " - une LLC US encaisse généralement en USD ; à corriger manuellement dans l'admin Shopify si besoin (non modifiable via l'API)."),
        ))
        checks.append(_check(
            "timezone", "Fuseau horaire de la boutique", "ok",
            f"{info.get('ianaTimezone') or '—'} - purement informatif, non modifiable via l'API.",
        ))
        shop_address = info.get("shopAddress") or {}
        raw_legal_name = shop_address.get("company")
        shop_legal_name = raw_legal_name.strip() if isinstance(raw_legal_name, str) and raw_legal_name.strip() else None
        address_parts = [
            shop_address.get("address1"), shop_address.get("address2"),
            shop_address.get("city"), shop_address.get("province"),
            shop_address.get("zip"), shop_address.get("country"),
        ]
        shop_address_line = ", ".join(p.strip() for p in address_parts if isinstance(p, str) and p.strip())
    except ShopifyAPIError:
        logger.exception("Échec récupération des infos boutique pour %s", shop)
        checks.append(_check("currency", "Devise de la boutique", "error", "Impossible de vérifier (erreur Shopify)."))
        shop_address_line = ""

    # Ce check reflète UNIQUEMENT ce que Shopify retourne pour l'adresse
    # de facturation de la boutique (lu en direct via l'API à chaque
    # appel, jamais une déduction) - son statut ne doit jamais dépendre
    # de la présence ou de l'absence d'une LLC Buildness en base Xepay.
    # La comparaison avec Buildness, quand une LLC y existe, n'est
    # qu'une information complémentaire - corrigé le 2026-11-25 après
    # plusieurs retours : les premières versions faisaient encore
    # dépendre le statut de la base Xepay, à l'inverse de l'objectif du
    # check (afficher la config réelle de la boutique, pas l'état de
    # notre propre DB).
    company = _get_latest_company(db, membership.workspace_id)
    company_formed = company and company.status == "completed"

    if shop_legal_name:
        detail = f"Entité enregistrée sur Shopify : \"{shop_legal_name}\"."
        if shop_address_line:
            detail += f" Adresse : {shop_address_line}."
        status = "ok"
        if company_formed:
            names_match = shop_legal_name.lower() == company.company_name.strip().lower()
            if names_match:
                detail += f" Correspond à la LLC Buildness (\"{company.company_name}\", {company.state})."
            else:
                status = "warning"
                detail += f" Ne correspond pas à la LLC Buildness (\"{company.company_name}\", {company.state}) - mettez à jour l'adresse de facturation dans l'admin Shopify (Paramètres > Détails de la boutique) si besoin."
        checks.append(_check("llc_alignment", "Entité juridique de la boutique", status, detail))
    else:
        checks.append(_check(
            "llc_alignment", "Entité juridique de la boutique", "warning",
            "Aucune entreprise renseignée dans l'adresse de facturation Shopify - complétez-la dans l'admin Shopify (Paramètres > Détails de la boutique).",
        ))

    # Accès réel confirmé (tentative directe, jamais une déduction depuis
    # le scope stocké - PR #107).
    try:
        products_data = await list_products(shop, token)
        if products_data:
            checks.append(_check("products_access", "Catalogue produits", "ok", f"{len(products_data)} produit(s) configuré(s)."))
        else:
            checks.append(_check("products_access", "Catalogue produits", "warning", "Aucun produit configuré - ajoutez au moins un produit avant la passation."))
    except ShopifyScopeError:
        checks.append(_check("products_access", "Catalogue produits", "warning", "Scope read_products refusé par Shopify."))
    except ShopifyAPIError:
        logger.exception("Échec list_products (readiness) pour %s", shop)
        checks.append(_check("products_access", "Catalogue produits", "error", "Impossible de vérifier (erreur Shopify)."))

    try:
        orders_data = await list_orders(shop, token)
        checks.append(_check("orders_access", "Accès aux commandes", "ok", f"{len(orders_data)} commande(s) lue(s) (0 est normal pour une boutique neuve)."))
    except ShopifyScopeError:
        checks.append(_check("orders_access", "Accès aux commandes", "warning", "Scope read_orders refusé par Shopify."))
    except ShopifyAPIError:
        logger.exception("Échec list_orders (readiness) pour %s", shop)
        checks.append(_check("orders_access", "Accès aux commandes", "error", "Impossible de vérifier (erreur Shopify)."))

    try:
        await list_customers(shop, token)
        checks.append(_check("customers_access", "Accès aux clients", "ok", "Lecture réussie."))
    except ShopifyScopeError:
        checks.append(_check("customers_access", "Accès aux clients", "warning", "Scope read_customers refusé par Shopify."))
    except ShopifyAPIError:
        logger.exception("Échec list_customers (readiness) pour %s", shop)
        checks.append(_check("customers_access", "Accès aux clients", "error", "Impossible de vérifier (erreur Shopify)."))

    # Preuve RÉELLE d'encaissement de bout en bout - CORRIGÉ le
    # 2026-11-25 : l'ancienne version devinait depuis
    # Order.paymentGatewayNames (l'historique Shopify), un signal fragile
    # qui ne distinguait pas "jamais essayé" de "essayé mais jamais payé".
    # ShopifyOrderPayment (notre propre table, alimentée par le webhook
    # orders/create - routes/webhook/shopify.py) donne la preuve exacte :
    # marked_paid_at renseigné = webhook -> lien Xepay -> paiement ->
    # orderMarkAsPaid ont TOUS réellement fonctionné pour cette boutique.
    total_xepay_orders = db.query(ShopifyOrderPayment).filter(ShopifyOrderPayment.shop_domain == shop).count()
    paid_xepay_orders = db.query(ShopifyOrderPayment).filter(
        ShopifyOrderPayment.shop_domain == shop, ShopifyOrderPayment.marked_paid_at.isnot(None)
    ).count()
    if paid_xepay_orders > 0:
        checks.append(_check(
            "xepay_payment_flow", "Flux de paiement Xepay", "ok",
            f"Validé de bout en bout - {paid_xepay_orders} commande(s) réellement payée(s) via \"Xepay\" et confirmée(s) sur Shopify (orderMarkAsPaid).",
        ))
    elif total_xepay_orders > 0:
        checks.append(_check(
            "xepay_payment_flow", "Flux de paiement Xepay", "warning",
            f"{total_xepay_orders} commande(s) créée(s) avec la méthode \"Xepay\" mais aucune encore payée - complétez un paiement test avant la passation pour valider tout le flux.",
        ))
    else:
        checks.append(_check(
            "xepay_payment_flow", "Flux de paiement Xepay", "warning",
            "Aucune commande \"Xepay\" détectée - passez une commande test avec cette méthode pour valider le flux (création du lien, paiement, confirmation Shopify) avant la passation.",
        ))

    # Zones de livraison / marchés / taxes de base - AUCUN contrôle API
    # fiable retenu (schéma deliveryProfiles multi-niveaux, ET Shopify
    # crée de toute façon un profil de livraison par défaut sur TOUTE
    # nouvelle boutique - "au moins un profil existe" ne serait donc pas
    # un signal informatif). Checklist déclarative : jamais "ok"
    # automatiquement, toujours un rappel d'action manuelle.
    checks.append(_check(
        "shipping_markets_taxes", "Livraison / marchés / taxes", "warning",
        "Non automatisable - vérifiez manuellement vos zones de livraison, marchés et taxes de base dans l'admin Shopify (Paramètres > Livraison, Paramètres > Taxes) avant la passation.",
    ))

    # Statut global de passation - pure agrégation des checks ci-dessus,
    # aucun nouvel appel Shopify.
    has_error = any(c["status"] == "error" for c in checks)
    has_warning = any(c["status"] == "warning" for c in checks)
    overall_status = "needs_attention" if (has_error or has_warning) else "ready"
    outstanding = [c["label"] for c in checks if c["status"] in ("warning", "error")]

    # Paramétrage complet de la boutique (demande du 2026-12-07) - EN PLUS
    # des checks ci-dessus, qui restent la partie actionnable du rapport.
    # Les checks répondent "qu'est-ce qui bloque ?", ce bloc répond
    # "comment cette boutique est-elle réglée ?" : deux questions
    # différentes, deux sections.
    #
    # Renvoyé tel que Shopify le donne, sans rien retirer ni réinterpréter
    # (contrairement aux checks) : c'est précisément la demande. Son
    # échec est isolé - un refus de Shopify ici laisse tous les checks
    # intacts et vaut None, que le frontend sait afficher.
    try:
        shop_configuration = await get_shop_configuration(shop, token)
    except ShopifyScopeError:
        logger.warning("Scope refusé pour le paramétrage complet de %s", shop)
        shop_configuration = None
    except ShopifyAPIError:
        logger.exception("Échec récupération du paramétrage complet pour %s", shop)
        shop_configuration = None

    return {
        "shop_domain": shop,
        "status": overall_status,
        "outstanding": outstanding,
        "checks": checks,
        "shop_configuration": shop_configuration,
    }


@router.post("/shopify/readiness/fix-webhook")
async def shopify_readiness_fix_webhook(
    db: Session = Depends(get_db),
    membership: WorkspaceUser = Depends(require_capability("manage_shopify_data")),
):
    """Action corrective du rapport de préparation - idempotente (voir
    register_order_webhook/_find_order_webhook_subscription_id) : rejouer
    cette action sans risque, jamais de doublon d'abonnement.

    CORRIGÉ le 2026-11-28 (demande explicite : "je ne vois pas
    l'intérêt" d'exiger une reconnexion OAuth complète juste pour
    enregistrer un NOUVEAU topic webhook ajouté après coup, ex.
    REFUNDS_CREATE) - jusqu'ici, un topic ajouté au code n'était
    enregistré QUE via shopify_callback (donc seulement au moment
    d'une connexion/reconnexion). Mais un nouveau topic qui ne requiert
    PAS de nouveau scope (ex. REFUNDS_CREATE, confirmé le 2026-11-28 :
    write_orders suffit, déjà accordé sur toute boutique connectée)
    n'a structurellement AUCUN besoin d'une reconnexion - le token déjà
    stocké est tout aussi valide pour enregistrer ce webhook. Ce bouton
    réenregistre désormais TOUS les topics connus, pas seulement
    orders/create, avec le token déjà en base. Chaque topic est
    indépendamment protégé : un échec sur l'un (ex. scope réellement
    manquant pour un topic qui, lui, en aurait besoin) ne doit jamais
    empêcher les autres de s'enregistrer."""
    shop_row = _get_connected_shop(db, membership.workspace_id)
    if not shop_row:
        raise HTTPException(status_code=404, detail="Aucune boutique Shopify connectée")
    shop = shop_row.shop_domain
    token = decrypt_secret(shop_row.access_token)

    registrations = [
        ("orders/create", register_order_webhook),
        ("app/uninstalled", register_app_uninstalled_webhook),
        ("products/create", register_product_created_webhook),
        ("customers/create", register_customer_created_webhook),
        ("products/update", register_product_updated_webhook),
        ("products/delete", register_product_deleted_webhook),
        ("customers/update", register_customer_updated_webhook),
        ("customers/delete", register_customer_deleted_webhook),
        ("orders/updated", register_order_updated_webhook),
        ("orders/delete", register_order_deleted_webhook),
        ("refunds/create", register_refund_created_webhook),
    ]
    failed_topics = []
    for topic_label, register_fn in registrations:
        try:
            await register_fn(shop, token)
        except ShopifyScopeError:
            logger.warning("Scope manquant pour le webhook %s (%s) - reconnexion requise pour CE topic précis", topic_label, shop)
            failed_topics.append(topic_label)
        except ShopifyRateLimitError:
            raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
        except ShopifyAPIError:
            logger.exception("Échec de l'enregistrement du webhook %s pour %s", topic_label, shop)
            failed_topics.append(topic_label)

    logger.info("Webhooks vérifiés/réparés pour %s (workspace %s) - échecs : %s", shop, membership.workspace_id, failed_topics or "aucun")
    return {"shop_domain": shop, "ok": not failed_topics, "failed_topics": failed_topics}


# =========================================================
# "Buildshop" (provisioning) - automatise le thème/catalogue/webhook
# d'une boutique PRÉ-TRANSFERT (demande du 2026-11-27, suite de la
# discussion d'architecture) - voir le docstring de services/
# buildshop_service.py pour le détail de ce qui reste MANUEL (création
# du Client Transfer Store, moyen de paiement manuel "Xepay",
# installation OAuth de l'app) et pourquoi (limites structurelles de
# l'API Shopify, pas de notre implémentation).
#
# AUCUN rapport avec le rapport de préparation GET /shopify/readiness
# ci-dessus : celui-là est merchant-facing (gaté par une capacité de
# workspace, pour une boutique déjà rattachée à un marchand réel).
# Ici, aucun marchand n'existe encore - gaté par une clé interne
# partagée (_require_buildshop_internal_key), jamais par
# get_current_user/get_membership. Le garde-fou critique est
# _require_buildshop_shop : il refuse systématiquement toute boutique
# déjà rattachée à un marchand (ShopifyShop.merchant_id non NULL),
# qu'une mauvaise utilisation de ces routes ne puisse JAMAIS toucher
# une boutique en production chez un marchand.
# =========================================================

BUILDSHOP_INTERNAL_API_KEY = os.getenv("BUILDSHOP_INTERNAL_API_KEY")


def _require_buildshop_internal_key(x_buildshop_internal_key: str | None = Header(default=None)):
    """Gate dédiée aux 2 routes Buildshop ci-dessous - jamais
    get_current_user/get_membership : ces routes agissent AVANT qu'un
    marchand existe (boutique pré-transfert), aucune session Xepay ni
    capacité de workspace ne correspond à "l'équipe interne qui
    provisionne une boutique". Clé partagée comparée en temps constant
    (hmac.compare_digest, même précaution que verify_hmac/
    verify_webhook_signature plus haut dans ce fichier) - non
    configurée = routes indisponibles (503), jamais un contournement
    implicite qui les laisserait ouvertes sans clé."""
    if not BUILDSHOP_INTERNAL_API_KEY:
        raise HTTPException(status_code=503, detail="Buildshop non configuré (BUILDSHOP_INTERNAL_API_KEY manquante)")
    if not x_buildshop_internal_key or not hmac.compare_digest(x_buildshop_internal_key, BUILDSHOP_INTERNAL_API_KEY):
        raise HTTPException(status_code=401, detail="Clé interne invalide")


def _require_buildshop_shop(db: Session, shop_domain: str) -> ShopifyShop:
    """Résout une boutique PRÉ-TRANSFERT par shop_domain (jamais par
    merchant_id/membership, contrairement à _get_connected_shop plus
    haut - ces routes n'ont aucun marchand authentifié). GARDE-FOU
    CRITIQUE, jamais contourné : refuse toute boutique déjà rattachée à
    un marchand réel (merchant_id non NULL) - aucune action Buildshop
    ne doit jamais pouvoir s'exécuter sur la boutique d'un marchand en
    production."""
    if not is_valid_shop_domain(shop_domain):
        raise HTTPException(status_code=400, detail="Domaine shop invalide (attendu : boutique.myshopify.com)")
    shop_row = db.query(ShopifyShop).filter(ShopifyShop.shop_domain == shop_domain).first()
    if not shop_row or not shop_row.access_token:
        raise HTTPException(
            status_code=404,
            detail="Boutique introuvable - l'app Xepay doit déjà être installée à la main sur cette boutique (voir l'étape manuelle d'installation OAuth).",
        )
    if shop_row.merchant_id is not None:
        raise HTTPException(status_code=409, detail="Cette boutique est déjà rattachée à un marchand - provisioning Buildshop refusé.")
    return shop_row


@router.post("/buildshop/provision")
async def buildshop_provision(
    body: BuildshopProvisionRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_require_buildshop_internal_key),
):
    """Démarre le provisioning (thème + catalogue + webhook) d'une
    boutique pré-transfert déjà installée à la main. Thème créé de
    façon ASYNCHRONE côté Shopify (processing pas forcément terminé à
    la fin de cet appel, voir provision_theme/services/
    buildshop_service.py) - utiliser GET /buildshop/readiness pour
    confirmer l'état réel avant le transfert manuel final, jamais
    déduit de la seule réponse ci-dessous. Chaque étape est idempotente
    (voir buildshop_service.py) : rappelable sans risque après un échec
    partiel."""
    shop_row = _require_buildshop_shop(db, body.shop_domain)
    token = decrypt_secret(shop_row.access_token)
    catalog = [item.model_dump() for item in body.catalog] if body.catalog is not None else None

    try:
        theme_result = await provision_theme(shop_row.shop_domain, token)
        catalog_result = await provision_catalog(shop_row.shop_domain, token, catalog)
        webhook_result = await provision_webhook(shop_row.shop_domain, token)
    except ShopifyScopeError:
        raise HTTPException(status_code=409, detail="Un scope requis n'est pas accordé sur cette boutique - réinstallez l'app")
    except ShopifyRateLimitError:
        raise HTTPException(status_code=429, detail="Limite Shopify atteinte, réessayez dans quelques secondes")
    except ShopifyAPIError:
        logger.exception("Échec provisioning Buildshop pour %s", shop_row.shop_domain)
        raise HTTPException(status_code=502, detail="Échec du provisioning Shopify")

    logger.info("Buildshop : provisioning exécuté pour %s", shop_row.shop_domain)
    return {
        "shop_domain": shop_row.shop_domain,
        "theme": theme_result,
        "catalog": catalog_result,
        "webhook": webhook_result,
    }


@router.get("/buildshop/readiness")
async def buildshop_readiness(
    shop_domain: str,
    db: Session = Depends(get_db),
    _: None = Depends(_require_buildshop_internal_key),
):
    """Équivalent Buildshop de GET /shopify/readiness ci-dessus - mêmes
    conventions de réponse (status/outstanding/checks), mais gatée par
    la clé interne Buildshop (aucun marchand n'est rattaché à une
    boutique pré-transfert, aucune capacité de workspace n'a de sens
    ici). À appeler après POST /buildshop/provision, et avant le
    "Transfer store" manuel dans le Partner Dashboard, pour confirmer
    thème traité, catalogue présent et webhook enregistré."""
    shop_row = _require_buildshop_shop(db, shop_domain)
    token = decrypt_secret(shop_row.access_token)
    checks = await get_buildshop_readiness(shop_row.shop_domain, token)

    has_error = any(c["status"] == "error" for c in checks)
    has_warning = any(c["status"] == "warning" for c in checks)
    overall_status = "needs_attention" if (has_error or has_warning) else "ready"
    outstanding = [c["label"] for c in checks if c["status"] in ("warning", "error")]

    return {"shop_domain": shop_row.shop_domain, "status": overall_status, "outstanding": outstanding, "checks": checks}
