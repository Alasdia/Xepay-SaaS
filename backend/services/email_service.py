import html
import logging
import os
import base64
import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
# Domaine d'envoi - CORRIGÉ le 2026-11-28 (déplivrabilité) : alasdia.com
# était encore utilisé partout alors que xepay.finance (le vrai domaine
# de l'app, api.xepay.finance/app.xepay.finance) est déjà vérifié chez
# Resend ET sur leur nouvelle infra "Forge" (meilleure délivrabilité,
# annoncée par Resend) - alasdia.com restait sur l'ancienne infra ET
# avait une config DKIM invalide (deux clés TXT différentes publiées au
# même sélecteur resend._domainkey.alasdia.com, confirmé par DNS direct
# et comparaison avec le dashboard Resend). Au-delà du DNS, "Xepay
# <noreply@alasdia.com>" est un nom de marque qui ne correspond pas au
# domaine d'envoi - signal classique de phishing pour les filtres
# anti-spam (confirmé en prod le 2026-11-28 : email "delivered" selon
# Resend/SES mais jamais reçu sur une adresse @outlook.com, alors que
# @gmail.com fonctionnait).
RESEND_FROM_ADDRESS = os.getenv("RESEND_FROM_ADDRESS", "Xepay <noreply@xepay.finance>")
# Boîte interne Xepay (jamais doola, jamais le marchand) qui reçoit les
# demandes de correction Buildness (voir send_buildness_correction_
# request_internal_email ci-dessous) - doola n'a de relation directe
# qu'avec Xepay, un humain ici relaie ensuite manuellement vers leur
# support s'il y a lieu.
BUILDNESS_CORRECTION_NOTIFY_EMAIL = os.getenv("BUILDNESS_CORRECTION_NOTIFY_EMAIL")
# Boîte interne Xepay (jamais le marchand) qui reçoit les demandes de
# boutique Shopify "prête à l'emploi" (Buildshop, voir send_shopify_
# store_request_internal_email ci-dessous) - un humain assigne ensuite
# manuellement une boutique déjà provisionnée (services/
# buildshop_service.py) et effectue le transfert Partner Dashboard,
# confirmé impossible à automatiser.
SHOPIFY_STORE_REQUEST_NOTIFY_EMAIL = os.getenv("SHOPIFY_STORE_REQUEST_NOTIFY_EMAIL")

# ─── Gabarit visuel partagé ────────────────────────────────────────────
# Tous les emails passent par _render_email/_send ci-dessous. Mise en
# page en TABLES et styles INLINE, pas en flex/grid ni feuille de style :
# Outlook (moteur Word) ignore la majorité du CSS moderne, et plusieurs
# clients suppriment carrément les balises <style>. Largeur bornée à
# 600px, la seule qui s'affiche correctement partout (y compris le volet
# de lecture Outlook).
BRAND_COLOR = "#ce7a36"
APP_URL = "https://app.xepay.finance"
HELP_URL = "https://www.xepay.finance/centre-aide"

# Identité affichée en pied de page. Les marchands ne connaissent que
# "Xepay" : la raison sociale (Alasdia Technologies LLC) n'apparaît donc
# pas - choix explicite du 2026-12-03.
#
# L'adresse postale (celle enregistrée de la LLC) est affichée par CHOIX,
# pas par obligation - correction d'une affirmation erronée faite en
# introduisant ce pied de page. Le guide CAN-SPAM de la FTC n'impose
# l'adresse postale qu'aux messages COMMERCIAUX ; il classe à part les
# messages "transactional or relationship", qu'il déclare "otherwise
# exempt from most provisions of the CAN-SPAM Act" (seule contrainte :
# pas d'information de routage trompeuse). Or la quasi-totalité des
# emails de ce fichier sont transactionnels (facture, remboursement,
# virement, alerte de connexion, échéance d'abonnement) : l'adresse n'y
# est donc PAS requise. Elle reste utile comme signal de confiance, et
# couvre le cas où un email deviendrait promotionnel - mais elle peut
# être retirée sans risque légal.
#
# À ne pas confondre non plus avec l'incident de délivrabilité Outlook
# documenté plus haut (RESEND_FROM_ADDRESS) : celui-là venait d'un DKIM
# invalide et d'un domaine d'envoi ne correspondant pas à la marque,
# jamais d'une adresse postale manquante.
LEGAL_BRAND_LINE = "Xepay Financial Technology"
LEGAL_ADDRESS = "1021 E Lincolnway, Ste 10459, Cheyenne, Wyoming 82001, États-Unis"

# Police du tableau de bord (DM Sans, voir --font-m dans dashboard.html)
# pour que l'email prolonge le produit. Chargée par <link> Google Fonts :
# honorée par Apple Mail/iOS/Thunderbolt, ignorée par Outlook et Gmail
# web - d'où la pile de repli derrière, qui doit rester lisible seule.
FONT_STACK = "'DM Sans','Helvetica Neue',Helvetica,Arial,sans-serif"
FONT_LINK = (
    '<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap" '
    'rel="stylesheet">'
)

# Logo embarqué en PIÈCE JOINTE INLINE (cid:), pas en URL distante : une
# image hébergée est bloquée par défaut par Outlook, Gmail et la plupart
# des clients (l'utilisateur doit cliquer "afficher les images"), ce qui
# faisait apparaître l'en-tête vide. Un attachement cid s'affiche sans
# cette autorisation. Lu une seule fois au chargement du module, en
# chemin relatif à CE fichier (jamais au répertoire de travail, qui
# dépend de la façon dont le process est lancé).
_LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "email-logo.png")
LOGO_CID = "xepay-logo"
try:
    with open(_LOGO_PATH, "rb") as _f:
        _LOGO_BASE64 = base64.b64encode(_f.read()).decode("utf-8")
except OSError as _e:
    # Jamais bloquant : sans logo, l'en-tête retombe sur le nom en texte.
    logger.warning("Logo email introuvable (%s) : %s", _LOGO_PATH, _e)
    _LOGO_BASE64 = None

# Couleur de l'accent (surtitre, encadré, bouton) selon la nature du
# message - un échec de paiement ne doit pas arriver avec la même charge
# visuelle qu'une confirmation.
_TONES = {
    "neutral": BRAND_COLOR,
    "success": "#16a34a",
    "warning": "#d97706",
    "danger": "#dc2626",
}


def _esc(value) -> str:
    """Toute valeur interpolée dans un email passe par ici. Plusieurs
    proviennent d'une saisie libre (nom de société, note, email d'un
    membre) : les injecter brutes dans du HTML casserait la mise en page
    au mieux, injecterait du balisage arbitraire au pire."""
    return html.escape("" if value is None else str(value))


def _render_rows(rows) -> str:
    """Tableau clé/valeur - libellé discret à gauche, valeur en évidence à
    droite. Remplace les `<p><b>Label :</b> valeur</p>` en vrac, illisibles
    dès qu'il y a plus de deux informations."""
    if not rows:
        return ""

    cells = "".join(
        f"""
        <tr>
          <td style="padding:10px 0;border-bottom:1px solid #eef0f4;font-size:13px;color:#6b7280;">{_esc(label)}</td>
          <td style="padding:10px 0;border-bottom:1px solid #eef0f4;font-size:13px;color:#0f1115;font-weight:600;text-align:right;">{_esc(value)}</td>
        </tr>
        """
        for label, value in rows
    )
    return f"""
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:24px 0 8px;border-collapse:collapse;">
      {cells}
    </table>
    """


def _render_cta(cta, accent) -> str:
    """Bouton "bulletproof" : un <table> avec bgcolor, pas un <a> stylé -
    seule forme qui reste cliquable et colorée sous Outlook. Volontairement
    FIN (padding vertical serré, 13px, graisse 500) : un gros bloc coloré
    fait "newsletter promotionnelle", pas notification de produit."""
    if not cta:
        return ""
    return f"""
    <table role="presentation" cellpadding="0" cellspacing="0" style="margin:26px 0 4px;">
      <tr>
        <td bgcolor="{accent}" style="border-radius:6px;">
          <a href="{_esc(cta['url'])}"
             style="display:inline-block;padding:8px 17px;font-family:{FONT_STACK};font-size:13px;font-weight:500;line-height:1.3;color:#ffffff;text-decoration:none;border-radius:6px;">
            {_esc(cta['label'])}
          </a>
        </td>
      </tr>
    </table>
    """


# Le pied de page rappelle l'adresse destinataire, que seul _send connaît
# (les 22 fonctions d'envoi appellent _render_email sans se préoccuper du
# gabarit). Plutôt que de faire passer le destinataire dans chacune, le
# rendu laisse ce jeton et _send le substitue - remplacement d'un jeton
# que NOUS contrôlons, jamais une réécriture du HTML produit.
_ACCOUNT_LINE_TOKEN = "<!--XEPAY_ACCOUNT_LINE-->"


def _render_account_line(account_email) -> str:
    if not account_email:
        return ""
    return f"""
        <p style="margin:0 0 14px;font-family:{FONT_STACK};font-size:10px;line-height:1.6;color:#6b7280;">
          Envoyé à <span style="color:#374151;">{_esc(account_email)}</span> au sujet de votre compte Xepay.
        </p>
        """


def _render_footer(account_email) -> str:
    """Pied de page : identité légale complète + rappel du compte concerné.

    Le rappel "envoyé à telle adresse au sujet de votre compte Xepay" est
    ce qui permet au destinataire de distinguer un vrai email d'un
    hameçonnage, et évite les signalements en spam quand plusieurs
    personnes d'un même workspace reçoivent des notifications."""
    account_line = _render_account_line(account_email) if account_email else _ACCOUNT_LINE_TOKEN
    return f"""
    <tr>
      <td style="padding:22px 32px 26px;background:#fdf8f5;">
        {account_line}
        <p style="margin:0 0 4px;font-family:{FONT_STACK};font-size:10px;font-weight:700;color:{BRAND_COLOR};letter-spacing:0.02em;">
          {_esc(LEGAL_BRAND_LINE)}
        </p>
        <p style="margin:0 0 16px;font-family:{FONT_STACK};font-size:10px;line-height:1.6;color:#9ca3af;">
          {_esc(LEGAL_ADDRESS)}
        </p>
        <p style="margin:0 0 10px;font-family:{FONT_STACK};font-size:10px;line-height:1.6;">
          <a href="{APP_URL}" style="color:#6b7280;text-decoration:none;border-bottom:1px solid #d1d5db;">Tableau de bord</a>
          <span style="color:#d1d5db;"> &nbsp;·&nbsp; </span>
          <a href="{HELP_URL}" style="color:#6b7280;text-decoration:none;border-bottom:1px solid #d1d5db;">Centre d'aide</a>
        </p>
        <p style="margin:0;font-family:{FONT_STACK};font-size:10px;line-height:1.6;color:#b0b6bf;">
          Message automatique : cette adresse ne reçoit pas de réponse. Vous pouvez régler
          quelles notifications vous recevez depuis Paramètres &gt; Notifications.
        </p>
      </td>
    </tr>
    """


def _render_email(
    title,
    lead=None,
    *,
    paragraphs=(),
    rows=(),
    cta=None,
    callout=None,
    tone="neutral",
    preheader=None,
    eyebrow=None,
    account_email=None,
) -> str:
    accent = _TONES.get(tone, BRAND_COLOR)
    body_paragraphs = "".join(
        f'<p style="margin:0 0 14px;font-family:{FONT_STACK};font-size:13px;line-height:1.7;color:#4b5563;">{_esc(p)}</p>'
        for p in paragraphs
    )
    callout_block = (
        f"""
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:22px 0 4px;">
          <tr>
            <td style="padding:14px 16px;background:#f9fafb;border-left:3px solid {accent};border-radius:0 6px 6px 0;font-family:{FONT_STACK};font-size:13px;line-height:1.6;color:#4b5563;">
              {_esc(callout)}
            </td>
          </tr>
        </table>
        """
        if callout
        else ""
    )
    # Surtitre : catégorise le message d'un coup d'œil (Paiement,
    # Sécurité, Abonnement...), comme le fait Stripe sur ses propres
    # notifications - évite d'avoir à lire le titre pour savoir de quoi
    # il s'agit.
    eyebrow_block = (
        f"""
        <p style="margin:0 0 8px;font-family:{FONT_STACK};font-size:10px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:{accent};">
          {_esc(eyebrow)}
        </p>
        """
        if eyebrow
        else ""
    )
    # Texte d'aperçu affiché par la boîte de réception à côté de l'objet,
    # sans apparaître dans le corps du message.
    preheader_block = (
        f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{_esc(preheader)}</div>'
        if preheader
        else ""
    )
    logo_block = (
        f'<img src="cid:{LOGO_CID}" width="106" alt="Xepay" style="display:block;width:106px;height:auto;border:0;">'
        if _LOGO_BASE64
        else f'<span style="font-family:{FONT_STACK};font-size:19px;font-weight:700;color:{BRAND_COLOR};letter-spacing:-0.01em;">Xepay</span>'
    )
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{FONT_LINK}
</head>
<body style="margin:0;padding:0;background:#f1f2f5;">
  {preheader_block}
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f2f5;padding:36px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#ffffff;border:1px solid #e4e7ec;border-radius:14px;overflow:hidden;">
          <tr>
            <td style="padding:21px 32px 19px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                <tr>
                  <td align="left" style="vertical-align:middle;">{logo_block}</td>
                  <td align="right" style="vertical-align:middle;font-family:{FONT_STACK};font-size:11px;color:#9ca3af;letter-spacing:0.04em;">
                    xepay.finance
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:28px 32px 32px;">
              {eyebrow_block}
              <h1 style="margin:0 0 12px;font-family:{FONT_STACK};font-size:21px;line-height:1.35;font-weight:600;color:#15171c;letter-spacing:-0.01em;">{_esc(title)}</h1>
              {f'<p style="margin:0 0 14px;font-family:{FONT_STACK};font-size:13px;line-height:1.7;color:#4b5563;">{_esc(lead)}</p>' if lead else ""}
              {body_paragraphs}
              {_render_rows(rows)}
              {callout_block}
              {_render_cta(cta, accent)}
            </td>
          </tr>
          {_render_footer(account_email)}
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _pdf_attachment(pdf_bytes, filename):
    return [
        {
            "filename": filename,
            "content": base64.b64encode(pdf_bytes).decode("utf-8"),
            "type": "application/pdf",
        }
    ]


def _send(to_email, subject, html_body, attachments=None, log_label="EMAIL"):
    """Point d'envoi unique - évite de répéter 22 fois le même appel
    Resend, et garantit que tous les emails partent avec le même gabarit,
    le même logo inline et le même pied de page."""
    payload = {
        "from": RESEND_FROM_ADDRESS,
        "to": [to_email],
        "subject": subject,
        "html": html_body.replace(_ACCOUNT_LINE_TOKEN, _render_account_line(to_email)),
    }
    all_attachments = list(attachments or [])
    if _LOGO_BASE64:
        # content_id : affiche le logo sans que le client demande
        # l'autorisation de charger les images distantes (voir LOGO_CID).
        all_attachments.append(
            {
                "filename": "xepay-logo.png",
                "content": _LOGO_BASE64,
                "content_type": "image/png",
                "content_id": LOGO_CID,
            }
        )
    if all_attachments:
        payload["attachments"] = all_attachments
    response = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
    )
    print(log_label, response.status_code, response.text)
    return response


def is_notification_enabled(user, event_key: str, legacy_flag: bool | None = None) -> bool:
    """Paramètres > Notifications (granulaire, voir UserDB.notification_prefs).
    Clé absente -> `legacy_flag` si fourni (ancien alert_login/payment/
    suspect, pour ne pas réactiver silencieusement une alerte déjà
    désactivée par un utilisateur existant), sinon True (opt-out)."""
    if not user:
        return True
    prefs = user.notification_prefs or {}
    if event_key in prefs:
        return bool(prefs[event_key])
    if legacy_flag is not None:
        return bool(legacy_flag)
    return True


def send_payment_link_invoice_email(to_email, amount, currency, pdf_bytes):
    """Envoyée quand l'Invoice Stripe auto-générée par invoice_creation
    (voir stripe_service.create_checkout_session) est marquée payée -
    toujours après checkout.session.completed, qui a déjà crédité le
    wallet (voir process_payment_link_invoice_paid). Le PDF Stripe est
    JOINT à l'email, jamais envoyé sous forme de lien à cliquer : il est
    téléchargé côté serveur par _download_invoice_pdf (routes/webhook/
    paiement.py) puis encodé en base64 ici, le format d'attachement
    attendu par Resend."""
    _send(
        to_email,
        "Votre facture Xepay",
        _render_email(
            "Paiement confirmé",
            "Votre paiement a bien été reçu. La facture correspondante est jointe à cet email.",
            rows=[("Montant", f"{amount} {currency}")],
            tone="success",
            eyebrow="Paiement",
            preheader=f"Facture de {amount} {currency}",
        ),
        attachments=_pdf_attachment(pdf_bytes, "facture.pdf"),
        log_label="PAYMENT LINK INVOICE EMAIL",
    )


def send_connect_invoice_email(to_email, amount, currency, pdf_bytes, is_subscription=False):
    """Envoyée au CLIENT DU MARCHAND quand une Facture Connect ou un cycle
    d'abonnement Connect est payé (voir process_invoice_paid_event,
    routes/webhook/stripe.py) - factures créées par le marchand via
    /stripe/connect/invoices et /stripe/connect/subscriptions, pas les
    liens de paiement (qui ont leur propre email, voir
    send_payment_link_invoice_email).

    Avant cet envoi, le client ne recevait RIEN sur ce flux : Stripe ne
    poste pas la facture tout seul (auto_advance vaut false par défaut sur
    une facture créée par API, ce qui désactive "Emailing invoices" chez
    Stripe) et le webhook ne faisait que créditer le wallet du marchand.

    Comme pour les liens de paiement, le PDF Stripe (déjà au branding du
    marchand) est JOINT, jamais envoyé sous forme de lien à cliquer."""
    titre = "Paiement de votre abonnement confirmé" if is_subscription else "Paiement confirmé"
    sujet = "Votre facture d'abonnement" if is_subscription else "Votre facture"
    _send(
        to_email,
        sujet,
        _render_email(
            titre,
            "Votre paiement a bien été reçu. La facture correspondante est jointe à cet email.",
            rows=[("Montant", f"{amount} {currency}")],
            tone="success",
            eyebrow="Paiement",
            preheader=f"Facture de {amount} {currency}",
        ),
        attachments=_pdf_attachment(pdf_bytes, "facture.pdf"),
        log_label="CONNECT INVOICE EMAIL",
    )


def send_merchant_invoice_email(to_email, payment, pdf_bytes):
    _send(
        to_email,
        "Facture disponible pour votre paiement reçu",
        _render_email(
            "Nouveau paiement reçu",
            "La facture de ce paiement est jointe à cet email.",
            rows=[
                ("Montant", f"{payment.amount} {payment.currency}"),
                ("Client", payment.client_email or "—"),
            ],
            tone="success",
            eyebrow="Paiement reçu",
            preheader=f"Paiement de {payment.amount} {payment.currency}",
        ),
        attachments=_pdf_attachment(pdf_bytes, "facture.pdf"),
        log_label="MERCHANT INVOICE EMAIL",
    )


def send_merchant_notification(to_email, payment):
    _send(
        to_email,
        "Nouveau paiement reçu",
        _render_email(
            "Nouveau paiement reçu",
            rows=[
                ("Montant", f"{payment.amount} {payment.currency}"),
                ("Client", payment.client_email or "—"),
                ("Statut", payment.status),
            ],
            cta={"label": "Voir la transaction", "url": APP_URL},
            tone="success",
            eyebrow="Paiement reçu",
            preheader=f"Paiement de {payment.amount} {payment.currency}",
        ),
        log_label="MERCHANT EMAIL",
    )


def send_subscription_email(to_email, plan, pdf_bytes, is_renewal=False):
    """Facture de l'abonnement SaaS Xepay (plan Free/Pro/Business payé par
    le marchand À Xepay) - à la souscription (checkout.session.completed)
    comme à chaque échéance (invoice.paid), voir routes/webhook/
    abonnement.py.

    Le PDF Stripe est JOINT, jamais envoyé sous forme de lien : ce flux
    était resté sur deux liens cliquables (invoice_pdf +
    hosted_invoice_url) alors que tous les autres emails de facture
    attachent le document depuis les PR #202/#206."""
    if is_renewal:
        titre, sujet = "Abonnement renouvelé", "Facture de votre abonnement Xepay"
        lead = f"Votre abonnement {plan} a été renouvelé. La facture est jointe à cet email."
    else:
        titre, sujet = "Bienvenue sur Xepay", "Abonnement Xepay activé"
        lead = f"Votre abonnement {plan} est maintenant actif. La facture est jointe à cet email."
    _send(
        to_email,
        sujet,
        _render_email(
            titre,
            lead,
            rows=[("Plan", plan)],
            cta={"label": "Ouvrir mon tableau de bord", "url": APP_URL},
            tone="success",
            eyebrow="Abonnement",
            preheader=f"Abonnement {plan}",
        ),
        attachments=_pdf_attachment(pdf_bytes, "facture.pdf"),
        log_label="SUBSCRIPTION EMAIL",
    )


def send_invitation_email(
    to_email,
    invite_link,
    inviter_email,
    role
):
    _send(
        to_email,
        "Invitation à rejoindre Xepay",
        _render_email(
            "Vous avez été invité sur Xepay",
            f"{inviter_email} vous a invité à rejoindre son workspace.",
            rows=[("Rôle attribué", role)],
            cta={"label": "Rejoindre le workspace", "url": invite_link},
            callout=f"Si le bouton ne fonctionne pas, copiez ce lien dans votre navigateur : {invite_link}",
            eyebrow="Équipe",
            preheader=f"{inviter_email} vous invite sur Xepay",
        ),
        log_label="INVITATION EMAIL",
    )


def send_login_alert_email(email, device, ip):
    _send(
        email,
        "Nouvelle connexion à votre compte Xepay",
        _render_email(
            "Nouvelle connexion détectée",
            "Une connexion à votre compte Xepay vient d'avoir lieu.",
            rows=[("Appareil", device), ("Adresse IP", ip)],
            callout=(
                "Si c'était vous, aucune action n'est nécessaire. Sinon, changez immédiatement "
                "votre mot de passe et activez la double authentification."
            ),
            tone="warning",
            eyebrow="Sécurité",
            preheader=f"Connexion depuis {ip}",
        ),
        log_label="LOGIN ALERT EMAIL",
    )


def send_payment_failed_email(to_email, reason="Paiement échoué ou annulé"):
    _send(
        to_email,
        "Échec du paiement",
        _render_email(
            "Paiement non abouti",
            "Le paiement n'a pas pu être finalisé.",
            rows=[("Raison", reason)],
            tone="danger",
            eyebrow="Paiement",
            preheader=reason,
        ),
        log_label="FAILED EMAIL",
    )


def send_payment_refunded_email(to_email, amount, pdf_bytes=None):
    """pdf_bytes : PDF de la NOTE DE CRÉDIT Stripe (credit note) émise pour
    ce remboursement, quand le paiement était adossé à une facture - c'est
    le document comptable officiel d'un remboursement de facture, avec son
    propre numéro de séquence, jamais la facture d'origine renvoyée telle
    quelle. Reste None pour un paiement sans facture : on envoie alors le
    simple avis, comme avant (voir le handler charge.refunded,
    routes/webhook/paiement.py)."""
    _send(
        to_email,
        "Remboursement effectué",
        _render_email(
            "Remboursement confirmé",
            "Ce montant a été remboursé sur votre transaction."
            + (" La note de crédit est jointe à cet email." if pdf_bytes else ""),
            rows=[("Montant remboursé", amount)],
            eyebrow="Remboursement",
            preheader=f"Remboursement de {amount}",
        ),
        attachments=_pdf_attachment(pdf_bytes, "note-de-credit.pdf") if pdf_bytes else None,
        log_label="REFUND EMAIL",
    )


def send_payout_success_email(to_email, amount):
    _send(
        to_email,
        "Virement réussi",
        _render_email(
            "Virement exécuté",
            "Votre virement a été envoyé vers votre compte bancaire.",
            rows=[("Montant", amount)],
            tone="success",
            eyebrow="Virement",
            preheader=f"Virement de {amount} exécuté",
        ),
        log_label="PAYOUT SUCCESS EMAIL",
    )


def send_payout_failed_email(to_email, amount):
    _send(
        to_email,
        "Échec du virement",
        _render_email(
            "Virement échoué ou annulé",
            "Le virement n'a pas pu aboutir. Les fonds ont été recrédités sur votre solde disponible.",
            rows=[("Montant", amount)],
            cta={"label": "Voir mon solde", "url": APP_URL},
            tone="danger",
            eyebrow="Virement",
            preheader=f"Virement de {amount} échoué",
        ),
        log_label="PAYOUT FAILED EMAIL",
    )


def send_account_updated_email(to_email):
    _send(
        to_email,
        "Mise à jour de votre compte Stripe Connect",
        _render_email(
            "Compte mis à jour",
            "Les informations de votre profil et de votre compte Connect ont été synchronisées avec succès.",
            cta={"label": "Voir mon compte", "url": APP_URL},
            tone="success",
            eyebrow="Compte",
            preheader="Votre compte Connect est à jour",
        ),
        log_label="ACCOUNT UPDATED EMAIL",
    )


def send_subscription_updated_email(to_email, plan, status):
    _send(
        to_email,
        "Mise à jour de votre abonnement Xepay",
        _render_email(
            "Abonnement mis à jour",
            "Votre abonnement vient d'être modifié.",
            rows=[("Plan", plan), ("Statut", status)],
            eyebrow="Abonnement",
            preheader=f"Plan {plan} - {status}",
        ),
        log_label="SUBSCRIPTION UPDATED EMAIL",
    )


def send_subscription_canceled_email(to_email):
    _send(
        to_email,
        "Résiliation de votre abonnement Xepay",
        _render_email(
            "Abonnement résilié",
            "Votre abonnement a été résilié. Vous êtes revenu au plan gratuit (Free).",
            cta={"label": "Choisir un plan", "url": APP_URL},
            tone="warning",
            eyebrow="Abonnement",
            preheader="Retour au plan Free",
        ),
        log_label="SUBSCRIPTION CANCELED EMAIL",
    )


def send_payment_failed_subscription_email(to_email):
    _send(
        to_email,
        "Échec du prélèvement de votre abonnement",
        _render_email(
            "Échec de paiement",
            "Le prélèvement automatique de votre abonnement a échoué.",
            paragraphs=["Mettez à jour votre moyen de paiement pour éviter une interruption de service."],
            cta={"label": "Mettre à jour mon paiement", "url": APP_URL},
            tone="danger",
            eyebrow="Abonnement",
            preheader="Action requise sur votre abonnement",
        ),
        log_label="SUBSCRIPTION PAYMENT FAILED EMAIL",
    )


def send_shopify_payment_link_email(to_email, order_name, amount, currency, pay_url):
    """Envoyé par routes/webhook/shopify.py (orders/create) quand un
    client choisit la méthode manuelle "Payer via Xepay" - les
    instructions de checkout Shopify étant STATIQUES (pas de lien
    dynamique par commande possible nativement, voir le docstring de ce
    fichier côté webhook), c'est le SEUL canal qui transmette au client
    un lien de paiement propre à SA commande."""
    _send(
        to_email,
        f"Finalisez le paiement de votre commande {order_name}",
        _render_email(
            f"Votre commande {order_name} est prête à être payée",
            "Finalisez votre paiement en toute sécurité via le lien ci-dessous.",
            rows=[("Commande", order_name), ("Montant", f"{amount} {currency}")],
            cta={"label": "Payer maintenant", "url": pay_url},
            eyebrow="Commande",
            preheader=f"{amount} {currency} à régler pour {order_name}",
        ),
        log_label="SHOPIFY PAYMENT LINK EMAIL",
    )


# Notifications Buildness (LLC/EIN via doola) - ajoutées le 2026-11-27,
# déclenchées depuis routes/webhook/doola.py (_apply_doola_event) sur les
# 3 vraies transitions de statut gérées (processing/completed/failed),
# même garde is_notification_enabled que le reste de ce fichier
# (catégorie "entreprise" dans NOTIFICATION_CATEGORIES, spa/views/
# parametres.js).
def send_buildness_processing_email(to_email, company_name):
    _send(
        to_email,
        "Votre dossier de création de société est en cours",
        _render_email(
            "Dossier en cours de traitement",
            f"La formation de {company_name} a été transmise à l'État et est en cours de traitement.",
            rows=[("Société", company_name), ("Statut", "En cours de traitement")],
            cta={"label": "Suivre mon dossier", "url": APP_URL},
            eyebrow="Entreprise",
            preheader=f"{company_name} - dossier transmis à l'État",
        ),
        log_label="BUILDNESS PROCESSING EMAIL",
    )


def send_buildness_completed_email(to_email, company_name, ein_number=None):
    rows = [("Société", company_name)]
    if ein_number:
        rows.append(("EIN (identifiant fiscal)", ein_number))
    _send(
        to_email,
        "Votre société est formée",
        _render_email(
            "Félicitations, votre société est formée",
            f"{company_name} est officiellement formée et son EIN a été émis.",
            rows=rows,
            cta={"label": "Voir mes documents", "url": APP_URL},
            tone="success",
            eyebrow="Entreprise",
            preheader=f"{company_name} est formée",
        ),
        log_label="BUILDNESS COMPLETED EMAIL",
    )


def send_buildness_failed_email(to_email, company_name):
    _send(
        to_email,
        "Problème avec votre dossier de création de société",
        _render_email(
            "Votre dossier n'a pas pu aboutir",
            f"La formation de {company_name} a échoué.",
            rows=[("Société", company_name), ("Statut", "Échec")],
            paragraphs=["Rendez-vous dans Paramètres > Entreprise sur votre tableau de bord pour réessayer."],
            cta={"label": "Réessayer", "url": APP_URL},
            tone="danger",
            eyebrow="Entreprise",
            preheader=f"{company_name} - dossier en échec",
        ),
        log_label="BUILDNESS FAILED EMAIL",
    )


def send_buildness_correction_request_internal_email(workspace_id, company_name, doola_company_id, field_label, requested_value, note):
    """Vers BUILDNESS_CORRECTION_NOTIFY_EMAIL (boîte interne Xepay),
    JAMAIS vers doola ni le marchand - voir BuildnessCorrectionRequest
    (models.py) : doola n'a de relation directe qu'avec Xepay, c'est
    donc un humain côté Xepay qui lit cet email et relaie manuellement
    la demande à leur support s'il y a lieu. doola_company_id (demandé
    le 2026-11-27, manquait jusqu'ici) est l'identifiant à communiquer à
    doola pour qu'ils retrouvent la société - company_name seul ne
    suffit pas (pas garanti unique chez eux, "raison sociale validée
    par l'État" peut même différer du nom demandé initialement). Pas de
    garde is_notification_enabled : ce n'est pas une préférence de
    notification du marchand, c'est une alerte opérationnelle interne,
    toujours envoyée."""
    if not BUILDNESS_CORRECTION_NOTIFY_EMAIL:
        logger.warning(
            "BUILDNESS_CORRECTION_NOTIFY_EMAIL non configuré - demande de correction "
            "(workspace_id=%s, company=%s, doolaCompanyId=%s, champ=%s) non notifiée par email.",
            workspace_id, company_name, doola_company_id, field_label,
        )
        return
    # field_label/requested_value/note viennent en texte libre d'un membre
    # quelconque du workspace : _esc (appliqué par _render_email à chaque
    # valeur) est ce qui les rend sûrs dans un email HTML.
    rows = [
        ("Workspace", workspace_id or "—"),
        ("Société", company_name or "—"),
        ("doolaCompanyId", doola_company_id or "manquant - dossier jamais soumis à doola"),
        ("Champ à corriger", field_label or "—"),
        ("Nouvelle valeur souhaitée", requested_value or "—"),
    ]
    if note:
        rows.append(("Note du marchand", note))
    _send(
        BUILDNESS_CORRECTION_NOTIFY_EMAIL,
        f"[Buildness] Demande de correction - {company_name or ''} ({doola_company_id or 'doolaCompanyId manquant'})",
        _render_email(
            "Nouvelle demande de correction Buildness",
            "Un marchand demande la correction d'une information sur sa société.",
            rows=rows,
            callout=(
                "doola n'a de relation directe qu'avec Xepay : relayer manuellement cette "
                "demande à leur support si nécessaire."
            ),
            tone="warning",
            eyebrow="Interne · Buildness",
            preheader=f"Correction demandée - {company_name or ''}",
        ),
        log_label="BUILDNESS CORRECTION REQUEST INTERNAL EMAIL",
    )


def send_shopify_store_request_internal_email(workspace_id, owner_email, requester_email, note):
    """Vers SHOPIFY_STORE_REQUEST_NOTIFY_EMAIL (boîte interne Xepay),
    JAMAIS vers le marchand - voir ShopifyStoreRequest (models.py) :
    aucune boutique n'est assignée/transférée automatiquement, c'est un
    humain côté Xepay qui lit cet email et assigne manuellement une
    boutique déjà provisionnée (services/buildshop_service.py) puis
    effectue le "Transfer store" (Partner Dashboard, confirmé
    impossible à automatiser via l'API publique Shopify). Pas de garde
    is_notification_enabled : ce n'est pas une préférence de
    notification du marchand, c'est une alerte opérationnelle interne,
    toujours envoyée. Peut être déclenché depuis le dashboard ou depuis
    Alhu (voir alhu_service.py::_request_shopify_store) - même route/
    même email dans les deux cas, aucune distinction nécessaire ici.

    owner_email/requester_email (ajoutés le 2026-11-27, manquaient
    jusqu'ici - un humain ne peut rien faire d'un simple workspace_id
    opaque type "us_...") : owner_email = email du PROPRIÉTAIRE du
    workspace (toujours présent, résolu via UserDB.id == workspace_id -
    c'est lui qui recevra la boutique au transfert). requester_email =
    email de la personne qui a RÉELLEMENT soumis la demande - peut
    différer de owner_email si le propriétaire a personnalisé
    "manage_shopify_integration" pour un rôle inférieur (admin/manager),
    affiché seulement dans ce cas pour ne jamais dupliquer
    l'information quand c'est la même personne."""
    if not SHOPIFY_STORE_REQUEST_NOTIFY_EMAIL:
        logger.warning(
            "SHOPIFY_STORE_REQUEST_NOTIFY_EMAIL non configuré - demande de boutique Shopify "
            "(workspace_id=%s, owner=%s) non notifiée par email.",
            workspace_id, owner_email,
        )
        return
    rows = [
        ("Marchand (propriétaire)", owner_email or "—"),
        ("Workspace", workspace_id or "—"),
    ]
    if requester_email and requester_email != owner_email:
        rows.append(("Demandé par", f"{requester_email} (rôle différent du propriétaire)"))
    if note:
        rows.append(("Note du marchand", note))
    _send(
        SHOPIFY_STORE_REQUEST_NOTIFY_EMAIL,
        f"[Buildshop] Nouvelle demande de boutique Shopify - {owner_email or ''}",
        _render_email(
            'Nouvelle demande de boutique Shopify "prête à l\'emploi"',
            "Un marchand demande l'assignation d'une boutique déjà provisionnée.",
            rows=rows,
            callout=(
                "Assigner manuellement une boutique déjà provisionnée (voir GET /buildshop/readiness) "
                "puis effectuer le transfert depuis le Partner Dashboard Shopify."
            ),
            tone="warning",
            eyebrow="Interne · Buildshop",
            preheader=f"Demande de boutique - {owner_email or ''}",
        ),
        log_label="SHOPIFY STORE REQUEST INTERNAL EMAIL",
    )
