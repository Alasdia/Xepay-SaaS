"""Routes Buildness (anciennement "BildBus", renommé le 2026-11-22 -
formation de LLC US + EIN via doola, voir services/doola_service.py,
services/doola_mock_service.py, routes/webhook/doola.py) - prérequis à
l'activation du compte Stripe Connect d'un marchand non-résident."""

import logging
import os
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import (
    BuildnessCorrectionRequest,
    BuildnessCorrectionRequestCreate,
    BuildnessCustomer,
    BuildnessCompany,
    BuildnessLlcCredit,
    BuildnessOnboardRequest,
    BuildnessSignatureSessionRequest,
    WorkspaceUser,
)
from backend.middleware.authorization import require_capability
from backend.services.doola_client import get_doola_service, DoolaNotConfiguredError
from backend.services.doola_service import DoolaAPIError
from backend.services.email_service import send_buildness_correction_request_internal_email

router = APIRouter()
logger = logging.getLogger(__name__)

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
STRIPE_BUILDNESS_PRICE_ID = os.getenv("STRIPE_BUILDNESS_PRICE_ID")
FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "https://app.xepay.finance")


def _get_unused_credit(db: Session, workspace_id: str) -> BuildnessLlcCredit | None:
    """Dernier crédit payé et pas encore consommé pour ce workspace (voir
    BuildnessLlcCredit, models.py) - jamais plus d'un ne devrait exister
    en pratique (on en consomme un à chaque onboarding réussi), mais
    .first() reste sûr même si plusieurs s'accumulaient."""
    return (
        db.query(BuildnessLlcCredit)
        .filter(BuildnessLlcCredit.workspace_id == workspace_id, BuildnessLlcCredit.status == "paid_unused")
        .order_by(BuildnessLlcCredit.created_at.asc())
        .first()
    )


@router.post("/buildness/checkout", status_code=200)
def create_buildness_checkout(
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
):
    """Crée une Checkout Session Stripe sur le compte PLATEFORME Xepay
    (jamais Connect - voir services/stripe_service.py pour la
    distinction) pour les 500 USD dus avant toute formation de LLC. Le
    crédit (BuildnessLlcCredit) n'est posé qu'à la réception du webhook
    checkout.session.completed (routes/webhook/buildness_payment.py),
    jamais ici - cette route ne fait que démarrer le paiement."""
    if not STRIPE_BUILDNESS_PRICE_ID:
        raise HTTPException(503, "Le paiement de formation de LLC n'est pas encore configuré.")
    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{"price": STRIPE_BUILDNESS_PRICE_ID, "quantity": 1}],
            metadata={"workspace_id": membership.workspace_id, "purpose": "buildness_llc_formation"},
            success_url=f"{FRONTEND_BASE_URL}/dash/workspace/{membership.workspace_id}/parametres/entreprise?buildness_payment=success",
            cancel_url=f"{FRONTEND_BASE_URL}/dash/workspace/{membership.workspace_id}/parametres/entreprise?buildness_payment=cancelled",
        )
    except stripe.error.StripeError as e:
        logger.exception("Echec creation Checkout Session Buildness pour workspace_id=%s", membership.workspace_id)
        raise HTTPException(502, "Impossible de démarrer le paiement. Réessayez plus tard.") from e
    return {"checkout_url": session.url}


@router.get("/buildness/credit-status")
def get_buildness_credit_status(
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """Permet au frontend de savoir, AVANT de cliquer "Créer ma société",
    s'il doit rediriger vers /buildness/checkout ou ouvrir directement
    l'assistant - jamais exposé ailleurs que pour cette décision
    d'affichage, /buildness/onboard reste la seule vraie vérification
    (jamais fait confiance côté client)."""
    has_unused_credit = _get_unused_credit(db, membership.workspace_id) is not None
    return {"has_unused_credit": has_unused_credit}


def _get_latest_company(db: Session, merchant_id: str) -> BuildnessCompany | None:
    """Résolution merchant_id -> dernier BuildnessCompany, factorisée le
    2026-11-24 (dupliquée dans GET /buildness/status, /status/{id}/raw,
    /documents, /documents/{id} sinon) - renvoie None si le marchand n'a
    jamais rien soumis (voir les appelants pour le "not_started")."""
    customer = (
        db.query(BuildnessCustomer)
        .filter(BuildnessCustomer.xepay_merchant_id == merchant_id)
        .first()
    )
    if not customer:
        return None
    return (
        db.query(BuildnessCompany)
        .filter(BuildnessCompany.customer_id == customer.id)
        .order_by(BuildnessCompany.created_at.desc())
        .first()
    )


@router.get("/buildness/naics-codes")
async def get_buildness_naics_codes(
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
):
    """Secteurs d'activité acceptés par create_company (voir
    doola_service.list_naics_codes) - exposé pour peupler un menu
    déroulant côté formulaire Buildness plutôt que de laisser le
    marchand taper un texte libre que doola rejetterait."""
    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")
    try:
        return await doola.list_naics_codes()
    except DoolaAPIError:
        logger.exception("Echec recuperation des codes NAICS doola")
        raise HTTPException(502, "Impossible de recuperer la liste des secteurs d'activite.")


@router.get("/buildness/countries")
async def get_buildness_countries(
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
):
    """Pays acceptés comme countryOfResidence/adresse (voir
    doola_service.list_countries)."""
    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")
    try:
        return await doola.list_countries()
    except DoolaAPIError:
        logger.exception("Echec recuperation des pays doola")
        raise HTTPException(502, "Impossible de recuperer la liste des pays.")


@router.post("/buildness/onboard", status_code=202)
async def onboard_buildness(
    body: BuildnessOnboardRequest,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """Crée (si besoin) le customer doola du marchand, puis la LLC.
    Persistance immédiate après CHAQUE appel réseau réussi - même
    discipline que _get_locked_or_create_profile/create_verto_sub_account
    (routes/verto.py) : ne jamais laisser une ressource réellement créée
    chez le partenaire sans trace côté Xepay si l'étape suivante échoue.

    customer_id réutilisé si déjà créé pour ce marchand (xepay_merchant_id
    UNIQUE, voir models.py) - jamais un second customer doola pour la
    même tentative/un double-clic."""
    merchant_id = membership.workspace_id

    # Bloqué tant que ce workspace n'a pas payé 500 USD (voir
    # POST /buildness/checkout, BuildnessLlcCredit) - jamais de LLC
    # formée gratuitement. Le crédit n'est consommé qu'après un
    # create_company réussi plus bas, jamais ici.
    credit = _get_unused_credit(db, merchant_id)
    if not credit:
        raise HTTPException(402, "Payez d'abord la formation de votre LLC (POST /buildness/checkout).")

    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        # Ni vraie clé doola, ni BUILDNESS_ALLOW_MOCK - voir doola_client.py.
        # 503 explicite plutôt qu'un appel réseau avec une clé vide/absente
        # qui échouerait plus bas de façon confuse, ou (pire) qu'un
        # basculement silencieux sur le mock en production.
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")

    customer = (
        db.query(BuildnessCustomer)
        .filter(BuildnessCustomer.xepay_merchant_id == merchant_id)
        .first()
    )
    if not customer:
        try:
            # countryOfResidence/phoneNumber requis par la vraie API doola
            # (confirmé le 2026-11-23) - manquaient avant cette correction,
            # ce qui aurait fait échouer tout appel réel en validation.
            doola_customer_id = await doola.create_customer({
                "email": body.email,
                "firstName": body.first_name,
                "lastName": body.last_name,
                "countryOfResidence": body.country,
                "phoneNumber": body.phone,
            })
        except DoolaAPIError:
            logger.exception("Echec creation customer doola pour merchant_id=%s", merchant_id)
            raise HTTPException(502, "Erreur lors de la creation du dossier. Reessayez plus tard.")

        customer = BuildnessCustomer(
            xepay_merchant_id=merchant_id,
            doola_customer_id=doola_customer_id,
            email=body.email,
            first_name=body.first_name,
            last_name=body.last_name,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)

    # Ligne locale "draft" posée AVANT l'appel create_company (contrairement
    # au customer ci-dessus, qui lui a besoin de l'ID doola pour exister -
    # doola_company_id est nullable précisément pour permettre ce brouillon,
    # voir models.py) : même en cas d'échec total de l'appel doola
    # ci-dessous, le marchand garde une trace de sa demande.
    company = BuildnessCompany(
        customer_id=customer.id,
        company_name=body.company_name,
        state=body.state,
        status="draft",
        last_successful_step="draft",
    )
    db.add(company)
    db.commit()
    db.refresh(company)

    # Adresse unique réutilisée à 3 endroits distincts du schéma doola
    # (responsibleParty, members[0], addresses[mailing]) - voir le
    # commentaire de BuildnessOnboardRequest (models.py) : doola exige ces
    # 3 adresses séparément, mais le marchand n'en a saisi qu'une seule
    # (lui-même étant le seul fondateur/responsable dans ce flux Buildness).
    address_dto = {
        "line1": body.address_line1,
        "city": body.address_city,
        "state": body.address_region,
        "postalCode": body.address_postal_code,
        "country": body.country,
        "phone": body.phone,
    }
    if body.address_line2:
        address_dto["line2"] = body.address_line2

    try:
        response = await doola.create_company(customer.doola_customer_id, {
            # nameOptions : liste de noms candidats par ordre de préférence
            # chez doola - un seul candidat ici (le formulaire Xepay ne
            # propose qu'un nom, pas plusieurs alternatives).
            "nameOptions": [{"name": body.company_name, "entityTypeEnding": "LLC"}],
            "state": body.state,
            "industry": body.industry,
            "description": body.description,
            "responsibleParty": {
                "legalFirstName": body.first_name,
                "legalLastName": body.last_name,
                "email": body.email,
                "address": address_dto,
            },
            # CORRIGÉ le 2026-11-25 : inversé par rapport à l'exemple
            # canonique de la doc doola (docs.doola.com/api/formation.md),
            # qui associe "mailing" à provider=registeredAgent et
            # "business" à provider=customer - l'ancienne version faisait
            # l'inverse, donc "Adresse commerciale" affichait en réalité
            # l'adresse de l'agent enregistré (jamais celle du fondateur,
            # même en tant qu'approximation). "mailing" (provider=
            # registeredAgent, pas d'adresse à donner - doola met la
            # sienne) est la seule adresse qui reçoit réellement le
            # courrier officiel, déjà exposée côté Xepay via
            # raw.registeredAgent (champ séparé, voir monEntreprise.js) -
            # pas besoin d'un affichage dédié supplémentaire pour elle.
            "addresses": [
                {"provider": "customer", "type": "business", "address": address_dto},
                {"provider": "registeredAgent", "type": "mailing"},
            ],
            "members": [
                {
                    "legalFirstName": body.first_name,
                    "legalLastName": body.last_name,
                    "isNaturalPerson": True,
                    "address": address_dto,
                    "ownershipPercent": 100,
                }
            ],
            # Formation (créer la LLC) + RegisteredAgent (adresse business
            # ci-dessus) + EinCreation (obtenir l'EIN - toute la raison
            # d'être de Buildness pour Xepay) - les 3 services nécessaires
            # au parcours complet annoncé au marchand.
            "services": [
                {"service": "Formation"},
                {"service": "RegisteredAgent"},
                {"service": "EinCreation"},
            ],
        })
    except DoolaAPIError as e:
        # 4xx doola (status_code < 500) : rejet métier probable (ex. nom
        # déjà pris, État invalide) - peu de chances qu'un simple retry
        # change le résultat, marqué "failed". 5xx/erreur réseau épuisée
        # (status_code None ou >= 500) : on ne sait pas si doola a ou non
        # traité la demande - laissé en "draft", à retenter plutôt qu'à
        # classer en échec définitif. last_successful_step n'est PAS touché
        # ici (reste "draft") - c'est précisément ce qui permet au
        # frontend de savoir où le processus s'est arrêté si le statut
        # finit "failed" plus tard, voir models.py.
        company.status = "failed" if (e.status_code and e.status_code < 500) else "draft"
        db.commit()
        logger.exception("Echec creation company doola pour company_id=%s", company.id)
        raise HTTPException(502, "Dossier enregistre, mais l'envoi a doola a echoue. Reessayez plus tard.")

    company.doola_company_id = response.get("doolaCompanyId")
    company.status = "submitted"
    company.last_successful_step = "submitted"

    # Crédit consommé UNIQUEMENT ici, sur le vrai succès de
    # create_company - jamais sur la branche d'échec ci-dessus, pour que
    # le marchand puisse réessayer sans repayer 500 USD.
    credit.status = "consumed"
    credit.consumed_at = datetime.now(timezone.utc)
    credit.buildness_company_id = company.id

    db.commit()

    return {"status": company.status, "company_id": company.id}


@router.get("/buildness/status/{merchant_id}")
def get_buildness_status(
    merchant_id: str,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """merchant_id dans l'URL (demandé dans le cahier des charges) DOIT
    rester celui du workspace authentifié - sans ce contrôle, un membre
    pourrait lire l'avancement LLC/EIN d'un AUTRE marchand en changeant
    juste l'ID dans l'URL (IDOR). Pas de différence fonctionnelle avec un
    endpoint sans paramètre (comme GET /verto/status) : le contrôle existe
    uniquement pour honorer la forme d'URL demandée sans l'ouvrir à tous."""
    if merchant_id != membership.workspace_id:
        raise HTTPException(403, "Acces refuse.")

    company = _get_latest_company(db, merchant_id)
    if not company:
        return {"status": "not_started"}

    return {
        "status": company.status,
        "company_id": company.id,
        "company_name": company.company_name,
        "state": company.state,
        "last_successful_step": company.last_successful_step,
        "ein_number": company.ein_number,
        "updated_at": company.updated_at,
    }


@router.get("/buildness/status/{merchant_id}/raw")
async def get_buildness_status_raw(
    merchant_id: str,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """Réponse BRUTE de doola (GET /v1/partner/companies/{id}), sans
    aucune mise en forme côté Xepay - contrairement à GET
    /buildness/status ci-dessus, qui n'expose qu'un sous-ensemble de
    champs déjà renommés. Ajoutée le 2026-11-24 pour du debug (voir
    spa/views/monEntreprise.js, console.log), réutilisée depuis le
    2026-11-24 comme source des panneaux "récap officiel"/"informations
    du fondateur" de Mon entreprise - plutôt que de dupliquer ces champs
    (responsibleParty/addresses/registeredAgent/ein/
    formationFilingNumber...) dans le schéma Xepay, qui ne les stocke
    jamais (voir BuildnessCompany/BuildnessCustomer, models.py)."""
    if merchant_id != membership.workspace_id:
        raise HTTPException(403, "Acces refuse.")

    company = _get_latest_company(db, merchant_id)
    if not company or not company.doola_company_id:
        # draft (create_company jamais réussi) : rien à aller chercher
        # chez doola, aucun doolaCompanyId n'existe encore.
        return {"status": (company.status if company else "not_started")}

    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")
    try:
        raw = await doola.get_company_status(company.doola_company_id)
    except DoolaAPIError:
        logger.exception("Echec recuperation statut brut doola pour company_id=%s", company.id)
        raise HTTPException(502, "Impossible de recuperer le statut depuis doola.")

    # Auto-resynchronisation (ajoutée le 2026-12-31) : un échec passé du
    # webhook company_ein_issued (voir routes/webhook/doola.py, corrigé le
    # même jour) a pu laisser company.status bloqué en base alors que
    # doola a DÉJÀ l'EIN depuis longtemps - cette route est déjà appelée à
    # chaque chargement de "Mon entreprise" et fait déjà cet appel doola,
    # donc profite de la réponse déjà en main pour corriger la dérive au
    # lieu d'exiger une intervention manuelle en base par dossier bloqué.
    # ein présent = preuve suffisante côté doola que la société est
    # formée, quel que soit le statut local actuel (y compris "failed").
    ein = raw.get("ein")
    if ein and company.status != "completed":
        company.status = "completed"
        company.last_successful_step = "completed"
        company.ein_number = str(ein)
        db.commit()

    return raw


@router.post("/buildness/signature-session/{merchant_id}")
async def create_buildness_signature_session(
    merchant_id: str,
    body: BuildnessSignatureSessionRequest,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """Crée une session de signature doola (SS4/FORM8821) et renvoie son
    URL intégrable en iframe - voir doola_service.create_signature_session.

    C'est ce qui DÉBLOQUE une formation arrêtée sur
    signatureRequirements=[{"documentType":"SS4","status":"PENDING"}] :
    un fondateur non-résident sans SSN doit signer son SS-4 avant que
    doola puisse demander l'EIN, et doola n'envoie rien de lui-même -
    c'est au partenaire de créer la session (découvert le 2026-11-24, ce
    blocage existait sur les 3 LLC sandbox sans qu'aucune UI Xepay ne le
    signale).

    POST (pas GET) et jamais mis en cache côté Xepay : chaque appel crée
    une NOUVELLE session, dont l'URL expire 2h après émission."""
    if merchant_id != membership.workspace_id:
        raise HTTPException(403, "Acces refuse.")

    company = _get_latest_company(db, merchant_id)
    if not company or not company.doola_company_id:
        raise HTTPException(404, "Aucun dossier Buildness a signer.")

    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")
    try:
        return await doola.create_signature_session(company.doola_company_id, body.document_type)
    except DoolaAPIError:
        logger.exception(
            "Echec creation session de signature doola (%s) pour company_id=%s",
            body.document_type, company.id,
        )
        raise HTTPException(502, "Impossible de demarrer la signature. Reessayez plus tard.")


@router.get("/buildness/documents/{merchant_id}")
async def get_buildness_documents(
    merchant_id: str,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """Métadonnées des documents de formation (Articles of Organization,
    lettre EIN...) - voir doola_service.list_documents pour la réserve
    NON VÉRIFIÉ sur la forme exacte de chaque entrée (jamais eu de vrai
    document en sandbox pour vérifier). Transmis tel quel, jamais
    reformaté ici."""
    if merchant_id != membership.workspace_id:
        raise HTTPException(403, "Acces refuse.")

    company = _get_latest_company(db, merchant_id)
    if not company or not company.doola_company_id:
        return []

    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")
    try:
        return await doola.list_documents(company.doola_company_id)
    except DoolaAPIError:
        logger.exception("Echec recuperation documents doola pour company_id=%s", company.id)
        raise HTTPException(502, "Impossible de recuperer les documents depuis doola.")


@router.get("/buildness/documents/{merchant_id}/{document_id}")
async def get_buildness_document(
    merchant_id: str,
    document_id: str,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    """Détail d'UN document + downloadUrl pré-signée à durée de vie
    courte (voir doola_service.get_document) - appelée au clic sur
    "Télécharger" plutôt que de garder/réutiliser une URL déjà expirée."""
    if merchant_id != membership.workspace_id:
        raise HTTPException(403, "Acces refuse.")

    company = _get_latest_company(db, merchant_id)
    if not company or not company.doola_company_id:
        raise HTTPException(404, "Document introuvable.")

    try:
        doola = get_doola_service()
    except DoolaNotConfiguredError:
        raise HTTPException(503, "Buildness n'est pas encore disponible. Réessayez plus tard.")
    try:
        return await doola.get_document(company.doola_company_id, document_id)
    except DoolaAPIError:
        logger.exception("Echec recuperation document doola id=%s pour company_id=%s", document_id, company.id)
        raise HTTPException(502, "Impossible de recuperer ce document depuis doola.")


# Demande de correction (ajouté le 2026-11-27) - vérifié dans la doc
# officielle de doola (API + Embedded SDK + spec OpenAPI) qu'il n'existe
# AUCUN endpoint pour modifier une société déjà créée, et que leur
# mécanisme de "required actions" est exclusivement réactif (doola nous
# demande une info précise, jamais l'inverse). doola n'a de relation
# directe qu'avec Xepay : ces 2 routes ne font qu'enregistrer la demande
# et alerter un humain côté Xepay par email (voir
# BuildnessCorrectionRequest, models.py) - AUCUNE mise à jour
# automatique n'est envoyée à doola.
@router.post("/buildness/correction-request", status_code=201)
def create_buildness_correction_request(
    body: BuildnessCorrectionRequestCreate,
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    merchant_id = membership.workspace_id
    company = _get_latest_company(db, merchant_id)
    if not company:
        raise HTTPException(404, "Aucun dossier de société trouvé pour ce workspace.")

    request_row = BuildnessCorrectionRequest(
        workspace_id=merchant_id,
        company_id=company.id,
        field_label=body.field_label,
        requested_value=body.requested_value,
        note=body.note,
    )
    db.add(request_row)
    db.commit()
    db.refresh(request_row)

    send_buildness_correction_request_internal_email(
        merchant_id, company.company_name, company.doola_company_id,
        body.field_label, body.requested_value, body.note,
    )

    return {
        "id": request_row.id,
        "status": request_row.status,
        "created_at": request_row.created_at,
    }


@router.get("/buildness/correction-requests")
def list_buildness_correction_requests(
    membership: WorkspaceUser = Depends(require_capability("manage_company_formation")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(BuildnessCorrectionRequest)
        .filter(BuildnessCorrectionRequest.workspace_id == membership.workspace_id)
        .order_by(BuildnessCorrectionRequest.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "field_label": r.field_label,
            "requested_value": r.requested_value,
            "note": r.note,
            "status": r.status,
            "created_at": r.created_at,
            "resolved_at": r.resolved_at,
        }
        for r in rows
    ]
