// Vue "Paramètres" — remplace les anciennes pages dédiées Profil/KYC et
// Sécurité, retirées de la sidebar. Ouverte via l'icône ⚙️ du bandeau jaune
// (#top-banner, voir dashboard.html + spa/app.js).
//
// Page d'accueil (section absente) : 3 sections de "tuiles" cliquables, pas
// de donnée chargée ici (les tuiles sont un menu, pas des KPI en lecture).
// Chaque tuile navigue vers /parametres/:section, qui affiche le detail
// correspondant (contenu déjà fonctionnel, repris tel quel des anciennes
// vues profil.js/securite.js) avec un bouton Retour vers l'accueil.
import { apiFetch } from "../core/apiClient.js";
import { setViewStyles } from "../core/styleLoader.js";
import { showToast } from "../shared/toast.js";
import { viewLoadingHtml } from "../shared/loadingSpinner.js";
import { showWorkspaceSwitchOverlay, hideWorkspaceSwitchOverlay } from "../shared/workspaceSwitchOverlay.js";
import { BUILDNESS_US_STATES, createBuildnessCorrectionRequest, fetchBuildnessCorrectionRequests } from "../shared/buildnessStatus.js";
import { alhuProactiveMessage } from "../shared/alhuWidget.js";
import { clearSession, getWorkspaceId, setWorkspaceId } from "../core/state.js";
import { navigate } from "../core/router.js";
import { getCurrency, getRate, formatMoney } from "../core/currency.js";
import { STRIPE_CONNECT_APPEARANCE, STRIPE_CONNECT_FONTS } from "../shared/stripeConnectAppearance.js";

// Les routes réelles sont /dash/workspace/:workspaceId/parametres(/:section)
// (voir app.js) - jamais /parametres/:section seul, qui ne correspond à
// aucune route enregistrée et laisse navigate() ne rien faire (silencieux,
// aucune erreur). "me" reprend le même repli que app.js quand aucun
// workspace n'est encore mémorisé.
function navigateToSection(section, focus) {
  const query = focus ? `?focus=${encodeURIComponent(focus)}` : "";
  navigate(`/dash/workspace/${encodeURIComponent(getWorkspaceId() || "me")}/parametres/${section}${query}`);
}

// Boutons "Gérer" (Équipe et sécurité) : l'explication de l'action est
// montrée AVANT le clic, en infobulle au survol (voir .params-tooltip-btn),
// pas après coup en toast une fois arrivé sur la vue cible. "focus" (lu
// dans mount() ci-dessous) se contente de scroller vers la bonne
// sous-section et de la surligner brièvement.
const SECURITY_FOCUS_MESSAGES = {
  "2fa": "Activez l'authentification à deux facteurs pour renforcer la sécurité de votre compte.",
  "passkeys": "Ajoutez une clé d'accès (WebAuthn) pour vous connecter sans mot de passe.",
  "sessions": "Retrouvez ici toutes vos sessions actives et déconnectez celles que vous ne reconnaissez pas.",
};

// Menu d'actions "..." des mini-tableaux (Clés d'accès) - même classes CSS
// que .row-menu/.row-menu-trigger/.row-menu-dropdown de commerce.js (voir
// parametres.css), mais déclaré ici au niveau module (une seule fois à
// l'import, jamais ré-enregistré à chaque montage de la vue) pour ne
// jamais dupliquer ce listener document au fil des navigations.
let openParamsRowMenu = null;

function closeParamsRowMenu() {
  if (!openParamsRowMenu) return;
  openParamsRowMenu.classList.remove("row-menu-dropdown-open");
  openParamsRowMenu.style.top = "";
  openParamsRowMenu.style.left = "";
  openParamsRowMenu.closest(".row-menu")?.classList.remove("open");
  openParamsRowMenu = null;
}

function toggleParamsRowMenu(trigger) {
  const row = trigger.closest(".row-menu");
  const dropdown = row.querySelector(".row-menu-dropdown");
  if (dropdown === openParamsRowMenu) {
    closeParamsRowMenu();
    return;
  }
  closeParamsRowMenu();
  dropdown.classList.add("row-menu-dropdown-open");
  row.classList.add("open");
  const rect = trigger.getBoundingClientRect();
  const menuRect = dropdown.getBoundingClientRect();
  let top = rect.bottom + 4;
  if (top + menuRect.height > window.innerHeight) top = rect.top - menuRect.height - 4;
  let left = rect.right - menuRect.width;
  if (left < 4) left = 4;
  dropdown.style.top = `${top}px`;
  dropdown.style.left = `${left}px`;
  openParamsRowMenu = dropdown;
}

document.addEventListener("click", (event) => {
  if (!openParamsRowMenu) return;
  if (event.target.closest(".row-menu-dropdown") || event.target.closest(".row-menu-trigger")) return;
  closeParamsRowMenu();
});

// --- Pagination des tableaux (10 par page) ---
// Même principe que Commerce/Liens/Transactions (PR #72) : la liste
// complète reste chargée telle quelle (aucun changement de fetch), seul le
// découpage par page affiché est fait ici côté client. Partagé par les 7
// tableaux de Paramètres (Membres de l'équipe, Invitations, Permissions,
// Sessions actives, Workspaces, Clés d'accès, Journal d'activité) pour ne
// jamais dupliquer ce mécanisme.
const PARAMS_PAGE_SIZE = 10;

function paramsPageSlice(items, page) {
  const start = (page - 1) * PARAMS_PAGE_SIZE;
  return items.slice(start, start + PARAMS_PAGE_SIZE);
}

// idPrefix doit être unique par tableau (ex: "p-sessions") - les boutons
// générés ici sont lus par délégation depuis le conteneur stable du
// tableau (voir chaque mount*), jamais re-liés individuellement puisque
// recréés à chaque re-rendu.
function paramsPaginationHtml(idPrefix, page, totalItems) {
  const totalPages = Math.max(1, Math.ceil(totalItems / PARAMS_PAGE_SIZE));
  if (totalPages <= 1) return "";
  return `
    <div class="d-flex justify-content-between align-items-center mt-2" data-pagination-prefix="${idPrefix}">
      <span class="text-muted" style="font-size:12.5px;">Page ${page} / ${totalPages}</span>
      <div class="d-flex gap-2">
        <button type="button" data-page-action="prev" class="pagination-nav-btn" ${page <= 1 ? "disabled" : ""}><i class="fa-solid fa-chevron-left"></i></button>
        <button type="button" data-page-action="next" class="pagination-nav-btn" ${page >= totalPages ? "disabled" : ""}><i class="fa-solid fa-chevron-right"></i></button>
      </div>
    </div>
  `;
}

// À appeler une fois par tableau paginé, sur son conteneur stable (jamais
// remplacé par innerHTML - seul son contenu l'est) : délègue les clics
// prev/next vers getPage/setPage/rerender fournis par l'appelant, sans
// jamais devoir ré-attacher de listener à chaque re-rendu.
function wireParamsPagination(on, container, idPrefix, getPage, setPage, rerender) {
  on(container, "click", (e) => {
    const wrap = e.target.closest(`[data-pagination-prefix="${idPrefix}"]`);
    if (!wrap) return;
    const btn = e.target.closest("[data-page-action]");
    if (!btn) return;
    setPage(btn.dataset.pageAction === "prev" ? getPage() - 1 : getPage() + 1);
    rerender();
  });
}

function tile(section, icon, title, sub, danger = false) {
  return `
    <button type="button" class="params-tile${danger ? " params-tile--danger" : ""}" data-section="${section}">
      <i class="${icon} params-tile-icon"></i>
      <div class="params-tile-text">
        <div class="params-tile-title">${title}</div>
        <div class="params-tile-sub">${sub}</div>
      </div>
    </button>
  `;
}

function sectionTitle(label) {
  return `<h6 class="params-section-title">${label}</h6>`;
}

function overviewTemplate() {
  return `
    <div class="params-page">
      <h4 class="fw-bold mb-4 text-muted"><i class="fa-solid fa-gear"></i> Paramètres</h4>

      <section class="params-section">
        ${sectionTitle("Paramètres personnels")}
        <div class="params-tiles-grid">
          ${tile("informations-personnelles", "fa-solid fa-id-card", "Informations personnelles", "Nom, email, téléphone, mot de passe, sessions actives et workspaces")}
          ${tile("authentification", "fa-solid fa-key", "Authentification", "Compte Google, double authentification (2FA) avec code de sauvegarde, et clés d'accès (WebAuthn)")}
          ${tile("notifications", "fa-solid fa-bell", "Paramètres de notifications", "Email, SMS et Push pour chaque catégorie : compte, paiements, virements, solde, abonnements, clients et mises à jour Xepay")}
        </div>
      </section>

      <section class="params-section">
        ${sectionTitle("Paramètres du compte")}
        <div class="params-tiles-grid">
          ${tile("stripe", "fa-brands fa-stripe", "Compte Stripe Connect", "Nom, identifiant et type de compte, statut des paiements et virements, éléments requis par Stripe, et suppression du compte")}
          ${tile("commission", "fa-solid fa-percent", "Commission", "Taux de commission Xepay dégressif selon votre volume encaissé ce mois")}
          ${tile("equipe", "fa-solid fa-users", "Équipe et sécurité", "Membres, rôles et invitations de l'équipe, 2FA, clés d'accès et sessions, et journal d'activité du workspace")}
          ${tile("entreprise", "fa-solid fa-building", "Entreprise", "Créer votre société avec doola, ou gérer raison sociale, représentant légal et documents via Stripe")}
          ${tile("permissions", "fa-solid fa-user-shield", "Permissions", "Rôle minimal requis pour chaque action sensible de l'équipe - personnalisable, réservé au propriétaire du workspace")}
        </div>
      </section>

      <section class="params-section">
        ${sectionTitle("Paramètres produit")}
        <div class="params-tiles-grid">
          ${tile("retraits", "fa-solid fa-building-columns", "Retraits & comptes bancaires", "Virement local UEMOA (Verto) ou compte US/EU")}
          ${tile("shopify", "fa-brands fa-shopify", "Shopify", "Connecter une boutique Shopify et encaisser ses commandes via un lien de paiement Xepay")}
        </div>
      </section>
    </div>
  `;
}

// Fil d'Ariane "Paramètres > {vue}" - remplace l'ancien bouton "← Paramètres"
// + titre séparé. "Paramètres" reste un <button> (pour la navigation SPA via
// #params-back, voir mount()) mais stylé comme un simple lien (couleur du
// site, pas de fond ni de bordure) plutôt qu'un bouton avec icône retour.
function detailHeader(title) {
  return `
    <div class="params-detail-header">
      <nav class="params-breadcrumb" aria-label="Fil d'Ariane">
        <button type="button" class="params-breadcrumb-link" id="params-back">Paramètres</button>
        <span class="params-breadcrumb-sep" aria-hidden="true">›</span>
        <span class="params-breadcrumb-current">${title}</span>
      </nav>
    </div>
  `;
}

const PASSKEY_NAME_MODAL_HTML = `
<div class="modal fade" id="paramsPasskeyNameModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog modal-dialog-centered">
    <div class="modal-content border-0 shadow-lg" style="border-radius: 14px;">
      <div class="modal-header">
        <h5 class="modal-title fw-bold text-dark mb-0">Nommer cette clé d'accès</h5>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fermer"></button>
      </div>
      <div class="modal-body">
        <label class="form-label">Nom</label>
        <input type="text" id="p-passkey-name-input" class="form-control" placeholder="Ex: iPhone de Jean" maxlength="60">
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-light" data-bs-dismiss="modal">Annuler</button>
        <button type="button" id="p-btn-confirm-passkey-name" class="create-client-btn">Continuer</button>
      </div>
    </div>
  </div>
</div>
`;

const TWOFA_MODAL_HTML = `
<div class="modal fade" id="paramsTwoFaModal" tabindex="-1">
  <div class="modal-dialog modal-dialog-centered">
    <div class="modal-content bg-dark text-dark">
      <div class="modal-header">
        <h5 class="modal-title"><i class="fa-solid fa-shield-halved"></i> Activer la 2FA</h5>
        <button class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
      </div>
      <div class="modal-body">
        <div class="text-center">
          <p class="text-muted mb-3" style="font-size:0.85rem;">
            Scannez ce QR code avec Google Authenticator (ou toute app compatible TOTP), puis entrez le code affiché pour confirmer.
          </p>
          <img id="p-twofa-qr-img" src="" alt="QR Code 2FA" style="width:200px; height:200px; border-radius:12px; margin-bottom:16px; background:white; padding:8px;">
          <div class="mb-2" style="font-size:0.75rem; color:#6b7280;">Impossible de scanner ? Entrez ce code manuellement :</div>
          <div class="mb-3"><code id="p-twofa-secret-text" style="font-size:0.8rem; word-break:break-all;"></code></div>
          <label class="form-label">Code de vérification</label>
          <input type="text" id="p-twofa-code" class="form-control text-center" placeholder="123456" maxlength="6" inputmode="numeric">
          <button type="button" class="btn btn-success w-100 mt-3" id="p-btn-verify-2fa">Vérifier et activer</button>
        </div>
      </div>
    </div>
  </div>
</div>
`;

// --- Detail : Informations personnelles ---
function informationsPersonnellesTemplate() {
  return `
    ${detailHeader("Informations personnelles")}

    <div class="params-subsection-header">
      <h6 class="params-subsection-title mb-0">Coordonnées</h6>
      <button type="button" id="p-coordonnees-edit-btn" class="params-edit-btn">Modifier</button>
    </div>
    <p class="params-subsection-sub">Nom et téléphone affichés pour ce workspace (facturation, Stripe) - partagés avec son propriétaire si vous n'en êtes pas vous-même le propriétaire.</p>
    <div class="params-row-list mb-5">
      <div class="params-info-row">
        <span>Nom complet</span>
        <div class="params-row-right" id="p-field-right-full_name"></div>
      </div>
      <div class="params-info-row">
        <span>Email</span>
        <strong id="p-profile-email">—</strong>
      </div>
      <div class="params-info-row">
        <span>Téléphone</span>
        <div class="params-row-right" id="p-field-right-phone"></div>
      </div>
    </div>

    <h6 class="params-subsection-title">Mot de passe</h6>
    <p class="params-subsection-sub">Celui de votre propre compte de connexion : <strong id="p-own-email-password">—</strong> - jamais celui du propriétaire de ce workspace si vous n'en êtes pas vous-même le propriétaire.</p>
    <div class="params-row-list mb-5">
      <div class="params-info-row">
        <span>Mot de passe</span>
        <div class="params-row-right" id="p-field-right-password"></div>
      </div>
    </div>

    <div class="params-subsection-header" id="params-focus-sessions">
      <h6 class="params-subsection-title">Sessions actives</h6>
      <button type="button" id="p-sessions-revoke-others-btn" class="create-client-btn">Se déconnecter de toutes les autres sessions</button>
    </div>
    <p class="params-subsection-sub">Tous les lieux où votre propre compte de connexion (<strong id="p-own-email-sessions">—</strong>) est connecté à Xepay - jamais les sessions du propriétaire de ce workspace si vous n'en êtes pas vous-même le propriétaire.</p>
    <div class="params-table-well">
      <div class="table-wrap params-table-scroll">
        <table class="table params-mini-table">
          <thead>
            <tr>
              <th>Lieu</th>
              <th>Appareil</th>
              <th>Adresse IP</th>
              <th>Heure</th>
              <th></th>
            </tr>
          </thead>
          <tbody id="p-sessions-tbody">
            <tr><td colspan="5" class="text-muted">Chargement...</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div id="p-sessions-pagination"></div>

    <h6 class="params-subsection-title mt-5">Workspaces</h6>
    <p class="params-subsection-sub">La liste des workspaces dont vous êtes membre.</p>
    <div class="params-table-well">
      <div class="table-wrap params-table-scroll">
        <table class="table params-mini-table">
          <thead>
            <tr>
              <th>Nom</th>
              <th>Id</th>
              <th>Propriétaire</th>
              <th>Rôle</th>
              <th>Date</th>
              <th></th>
            </tr>
          </thead>
          <tbody id="p-workspaces-tbody">
            <tr><td colspan="6" class="text-muted">Chargement...</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div id="p-workspaces-pagination"></div>
  `;
}

const FIELD_LABELS = { full_name: "Votre nom complet", phone: "Votre numéro de téléphone" };
const profileFieldValues = { full_name: "", phone: "" };
let coordonneesEditing = false;

// Lecture : valeur simple, sans bouton par champ — le seul bouton
// "Modifier" est celui de l'en-tête de la section Coordonnées (voir
// toggleCoordonneesEdit), qui débloque les deux champs à la fois.
function renderCoordonneesDisplay() {
  for (const field of ["full_name", "phone"]) {
    const container = document.getElementById(`p-field-right-${field}`);
    const value = profileFieldValues[field];
    container.innerHTML = value ? `<strong>${value}</strong>` : `<span class="text-muted">Non renseigné</span>`;
  }
}

function renderCoordonneesEdit() {
  for (const field of ["full_name", "phone"]) {
    const container = document.getElementById(`p-field-right-${field}`);
    container.innerHTML = `<input type="${field === "phone" ? "tel" : "text"}" class="form-control form-control-sm" id="p-field-input-${field}" value="${profileFieldValues[field] || ""}" placeholder="${FIELD_LABELS[field]}">`;
  }
}

// Bouton unique "Modifier" de la section Coordonnées : bascule Nom
// complet + Téléphone en inputs, puis devient "Enregistrer" pour
// sauvegarder les deux en un seul appel PATCH /profile.
async function toggleCoordonneesEdit() {
  const btn = document.getElementById("p-coordonnees-edit-btn");
  if (!coordonneesEditing) {
    renderCoordonneesEdit();
    btn.innerText = "Enregistrer";
    coordonneesEditing = true;
    return;
  }

  const full_name = document.getElementById("p-field-input-full_name").value.trim();
  const phone = document.getElementById("p-field-input-phone").value.trim();
  btn.disabled = true;
  btn.innerText = "Enregistrement...";
  try {
    const res = await apiFetch("/profile", { method: "PATCH", body: { full_name, phone } });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur");
    profileFieldValues.full_name = full_name;
    profileFieldValues.phone = phone;
    showToast("Mis à jour");
    renderCoordonneesDisplay();
    btn.innerText = "Modifier";
    coordonneesEditing = false;
  } catch (err) {
    showToast(err.message, "error");
    btn.innerText = "Enregistrer";
  } finally {
    btn.disabled = false;
  }
}

// Mot de passe : jamais de valeur affichée (masqué), juste un bouton
// "Modifier" qui révèle le même petit formulaire que l'ancienne carte
// Authentification (togglePwd/checkStrength/changeMotDePasse, inchangés).
function renderPasswordDisplay() {
  const container = document.getElementById("p-field-right-password");
  container.innerHTML = `
    <strong>••••••••</strong>
    <button type="button" class="params-edit-btn" id="p-password-edit-btn">Modifier le mot de passe</button>
  `;
  document.getElementById("p-password-edit-btn").addEventListener("click", renderPasswordEdit);
}

function renderPasswordEdit() {
  const container = document.getElementById("p-field-right-password");
  container.innerHTML = `
    <div class="params-pwd-edit">
      <div class="input-wrapper">
        <input type="password" id="p-pwd-actuel" class="form-control form-control-sm" placeholder="Mot de passe actuel">
        <span class="toggle-eye" data-toggle-pwd="p-pwd-actuel"><i class="bi bi-eye-slash"></i></span>
      </div>
      <div class="input-wrapper">
        <input type="password" id="p-pwd-nouveau" class="form-control form-control-sm" placeholder="Nouveau mot de passe">
        <span class="toggle-eye" data-toggle-pwd="p-pwd-nouveau"><i class="bi bi-eye-slash"></i></span>
      </div>
      <div class="progress" style="height:4px;">
        <div id="p-pwd-strength-bar" class="progress-bar" style="width:0%; transition:all .3s;"></div>
      </div>
      <small id="p-pwd-strength-label" class="text-muted d-block"></small>
      <div class="input-wrapper">
        <input type="password" id="p-pwd-confirm" class="form-control form-control-sm" placeholder="Confirmer le mot de passe">
        <span class="toggle-eye" data-toggle-pwd="p-pwd-confirm"><i class="bi bi-eye-slash"></i></span>
      </div>
      <button type="button" class="create-client-btn" id="p-btn-change-pwd">Enregistrer</button>
    </div>
  `;
  container.querySelectorAll("[data-toggle-pwd]").forEach((el) => {
    el.addEventListener("click", () => togglePwd(el.dataset.togglePwd));
  });
  document.getElementById("p-pwd-nouveau").addEventListener("input", (e) => checkStrength(e.target.value));
  document.getElementById("p-btn-change-pwd").addEventListener("click", async () => {
    const ok = await changeMotDePasse();
    if (ok) renderPasswordDisplay();
  });
}

function formatSessionTime(value) {
  if (!value || isNaN(new Date(value))) return "—";
  return new Date(value).toLocaleDateString("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function updateGoogleStatus(linked) {
  const btn = document.getElementById("p-google-btn");
  btn.innerText = linked ? "Déconnecter le compte Google" : "Connecter un compte Google";
  btn.dataset.linked = linked ? "true" : "false";
}

// Widget Google Identity Services (GIS), même pattern que login.js
// (initCodeClient, ux_mode:'popup') - le code obtenu est envoyé à
// /auth/google/link (authentifié) plutôt qu'à /auth/google/exchange
// (login) : ça associe le compte Google à l'utilisateur déjà connecté,
// sans jamais créer de nouvelle session.
const GOOGLE_CLIENT_ID = "366389455040-q0iie187c1ok621vbcl3vkuflib3fvgf.apps.googleusercontent.com";
let googleLinkCodeClient = null;

function getGoogleLinkCodeClient(onCode) {
  if (!window.google?.accounts?.oauth2) return null;
  googleLinkCodeClient = google.accounts.oauth2.initCodeClient({
    client_id: GOOGLE_CLIENT_ID,
    scope: "openid email profile",
    ux_mode: "popup",
    callback: onCode,
    error_callback: (err) => {
      if (err && err.type && err.type.indexOf("popup") === -1) {
        showToast("La connexion avec Google a échoué", "error");
      }
    },
  });
  return googleLinkCodeClient;
}

async function connectGoogle() {
  const client = getGoogleLinkCodeClient(async (response) => {
    if (response.error) {
      showToast("La connexion avec Google a échoué", "error");
      return;
    }
    try {
      const res = await apiFetch("/auth/google/link", {
        method: "POST",
        body: { code: response.code, redirect_uri: window.location.origin },
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Erreur");
      showToast("Compte Google connecté");
      updateGoogleStatus(true, data.google_email);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  if (!client) {
    showToast("Le service Google n'a pas pu se charger, réessayez", "error");
    return;
  }
  client.requestCode();
}

async function disconnectGoogle() {
  try {
    const res = await apiFetch("/auth/google/unlink", { method: "POST" });
    if (!res.ok) throw new Error("Erreur");
    showToast("Compte Google déconnecté");
    updateGoogleStatus(false, null);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function handleGoogleBtnClick() {
  const btn = document.getElementById("p-google-btn");
  if (btn.dataset.linked === "true") disconnectGoogle();
  else connectGoogle();
}

// --- Clés d'accès (WebAuthn) ---
function bufferToBase64url(buffer) {
  const bytes = new Uint8Array(buffer);
  let str = "";
  for (const b of bytes) str += String.fromCharCode(b);
  return btoa(str).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function base64urlToBuffer(base64url) {
  const base64 = base64url.replace(/-/g, "+").replace(/_/g, "/");
  const pad = base64.length % 4 ? "=".repeat(4 - (base64.length % 4)) : "";
  const str = atob(base64 + pad);
  const bytes = new Uint8Array(str.length);
  for (let i = 0; i < str.length; i++) bytes[i] = str.charCodeAt(i);
  return bytes;
}

function passkeyRowMenuHtml(id) {
  return `
    <div class="row-menu" data-passkey-id="${id}">
      <button type="button" class="row-menu-trigger" aria-label="Actions" aria-haspopup="true">•••</button>
      <div class="row-menu-dropdown">
        <button type="button" class="row-menu-item" data-passkey-action="rename">Modifier</button>
        <button type="button" class="row-menu-item row-menu-item-danger" data-passkey-action="delete">Supprimer</button>
      </div>
    </div>
  `;
}

let passkeysList = [];
let passkeysPage = 1;

function renderPasskeysTable() {
  const tbody = document.getElementById("p-passkeys-tbody");
  const pagination = document.getElementById("p-passkeys-pagination");
  if (!tbody) return;
  tbody.innerHTML = passkeysList.length
    ? paramsPageSlice(passkeysList, passkeysPage).map((p) => `
        <tr>
          <td>${p.name}</td>
          <td>${formatSessionTime(p.created_at)}</td>
          <td>${p.last_used_at ? formatSessionTime(p.last_used_at) : "Jamais utilisée"}</td>
          <td>${passkeyRowMenuHtml(p.id)}</td>
        </tr>
      `).join("")
    : `<tr><td colspan="4" class="text-muted">Aucune clé d'accès enregistrée.</td></tr>`;
  if (pagination) pagination.innerHTML = paramsPaginationHtml("p-passkeys", passkeysPage, passkeysList.length);
}

async function loadPasskeys() {
  const tbody = document.getElementById("p-passkeys-tbody");
  try {
    const res = await apiFetch("/passkeys");
    const list = await res.json();
    if (!res.ok) throw new Error("Erreur");
    passkeysList = list;
    passkeysPage = 1;
    renderPasskeysTable();
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="4" class="text-muted">Erreur de chargement.</td></tr>`;
  }
}

let passkeyNameModalInstance = null;

// Étape 1 : juste ouvrir la modal de nom - aucun appel réseau ni prompt
// biométrique tant que le nom n'est pas confirmé (voir confirmPasskeyName).
function registerPasskey() {
  if (!window.PublicKeyCredential) {
    showToast("Les clés d'accès ne sont pas prises en charge par ce navigateur", "error");
    return;
  }
  const input = document.getElementById("p-passkey-name-input");
  if (input) input.value = "";
  if (!passkeyNameModalInstance) {
    passkeyNameModalInstance = bootstrap.Modal.getOrCreateInstance(document.getElementById("paramsPasskeyNameModal"));
  }
  passkeyNameModalInstance.show();
  setTimeout(() => input?.focus(), 200);
}

// Étape 2 (bouton "Continuer" de la modal) : le nom est déjà connu avant
// de déclencher l'invite biométrique native (Face ID/Windows Hello/clé de
// sécurité) - contrairement à l'ancien window.prompt() qui arrivait après.
async function confirmPasskeyName() {
  const name = (document.getElementById("p-passkey-name-input")?.value || "").trim() || "Clé d'accès";
  passkeyNameModalInstance?.hide();

  const btn = document.getElementById("p-passkey-add-btn");
  btn.disabled = true;
  try {
    const startRes = await apiFetch("/passkeys/register/start", { method: "POST" });
    const options = await startRes.json();
    if (!startRes.ok) throw new Error(options.detail || "Erreur");

    const publicKey = {
      ...options,
      challenge: base64urlToBuffer(options.challenge),
      user: { ...options.user, id: base64urlToBuffer(options.user.id) },
      excludeCredentials: (options.excludeCredentials || []).map((c) => ({
        ...c,
        id: base64urlToBuffer(c.id),
      })),
    };

    const credential = await navigator.credentials.create({ publicKey });
    const credentialJson = {
      id: credential.id,
      rawId: bufferToBase64url(credential.rawId),
      type: credential.type,
      response: {
        clientDataJSON: bufferToBase64url(credential.response.clientDataJSON),
        attestationObject: bufferToBase64url(credential.response.attestationObject),
      },
      origin: window.location.origin,
    };

    const finishRes = await apiFetch("/passkeys/register/finish", {
      method: "POST",
      body: { credential: credentialJson, name },
    });
    const data = await finishRes.json();
    if (!finishRes.ok) throw new Error(data.detail || "Erreur");
    showToast("Clé d'accès ajoutée");
    loadPasskeys();
  } catch (err) {
    if (err.name !== "NotAllowedError") {
      showToast(err.message || "Erreur lors de l'ajout de la clé d'accès", "error");
    }
  } finally {
    btn.disabled = false;
  }
}

async function renamePasskey(id) {
  const name = (window.prompt("Nouveau nom de la clé d'accès :") || "").trim();
  if (!name) return;
  try {
    const res = await apiFetch(`/passkeys/${id}`, { method: "PATCH", body: { name } });
    if (!res.ok) throw new Error("Erreur");
    showToast("Clé d'accès renommée");
    loadPasskeys();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function deletePasskey(id) {
  if (!confirm("Supprimer cette clé d'accès ?")) return;
  try {
    const res = await apiFetch(`/passkeys/${id}`, { method: "DELETE" });
    if (!res.ok) throw new Error("Erreur");
    showToast("Clé d'accès supprimée");
    loadPasskeys();
  } catch (err) {
    showToast(err.message, "error");
  }
}

// --- Sessions actives ---
function sessionRowHtml(s) {
  const action = s.is_current
    ? `Actuelle`
    : `<button type="button" class="params-session-logout-btn" data-session-id="${s.id}">Déconnexion</button>`;
  return `
    <tr>
      <td>${s.location}</td>
      <td>${s.device}</td>
      <td>${s.ip}</td>
      <td>${formatSessionTime(s.created_at)}</td>
      <td class="text-end">${action}</td>
    </tr>
  `;
}

let sessionsList = [];
let sessionsPage = 1;

function renderSessionsTable() {
  const tbody = document.getElementById("p-sessions-tbody");
  const pagination = document.getElementById("p-sessions-pagination");
  if (!tbody) return;
  tbody.innerHTML = sessionsList.length
    ? paramsPageSlice(sessionsList, sessionsPage).map(sessionRowHtml).join("")
    : `<tr><td colspan="5" class="text-muted">Aucune session active.</td></tr>`;
  if (pagination) pagination.innerHTML = paramsPaginationHtml("p-sessions", sessionsPage, sessionsList.length);
}

async function loadSessions() {
  const tbody = document.getElementById("p-sessions-tbody");
  try {
    const res = await apiFetch("/sessions");
    const list = await res.json();
    if (!res.ok) throw new Error("Erreur");
    sessionsList = list;
    sessionsPage = 1;
    renderSessionsTable();
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-muted">Erreur de chargement.</td></tr>`;
  }
}

async function revokeSession(id) {
  try {
    const res = await apiFetch(`/sessions/${id}/revoke`, { method: "POST" });
    if (!res.ok) throw new Error("Erreur");
    showToast("Session déconnectée");
    loadSessions();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function revokeOtherSessions() {
  if (!confirm("Déconnecter toutes les autres sessions ?")) return;
  try {
    const res = await apiFetch("/sessions/revoke-others", { method: "POST" });
    if (!res.ok) throw new Error("Erreur");
    showToast("Toutes les autres sessions ont été déconnectées");
    loadSessions();
  } catch (err) {
    showToast(err.message, "error");
  }
}

// --- Workspaces ---
function workspaceRowMenuHtml(id, isOwn) {
  // Pas d'option "Quitter" sur son propre workspace (celui où il est
  // owner) - voir le refus côté backend (POST /workspaces/{id}/leave).
  const leaveItem = isOwn
    ? ""
    : `<button type="button" class="row-menu-item row-menu-item-danger" data-workspace-action="leave">Quitter le workspace</button>`;
  return `
    <div class="row-menu" data-workspace-id="${id}">
      <button type="button" class="row-menu-trigger" aria-label="Actions" aria-haspopup="true">•••</button>
      <div class="row-menu-dropdown">
        ${leaveItem || `<span class="row-menu-item" style="cursor:default; color:#9ca3af;">Votre workspace</span>`}
      </div>
    </div>
  `;
}

let workspacesList = [];
let workspacesPage = 1;

function renderWorkspacesTable() {
  const tbody = document.getElementById("p-workspaces-tbody");
  const pagination = document.getElementById("p-workspaces-pagination");
  if (!tbody) return;
  // Cette table liste TOUS les workspaces (comportement voulu, pas
  // filtré sur l'actif) - mais sans aucune marque, rien ne distingue
  // visuellement celui réellement sélectionné, d'où la confusion après
  // un changement de workspace. Même pattern que "Actuelle" sur Sessions
  // actives.
  const activeId = getWorkspaceId();
  tbody.innerHTML = workspacesList.length
    ? paramsPageSlice(workspacesList, workspacesPage).map((w) => `
        <tr>
          <td>${w.name}</td>
          <td>${w.id}</td>
          <td>${w.owner_email}</td>
          <td>${w.role}</td>
          <td>${formatSessionTime(w.created_at)}</td>
          <td class="text-end">${String(w.id) === activeId ? "Actuel" : workspaceRowMenuHtml(w.id, w.is_own_workspace)}</td>
        </tr>
      `).join("")
    : `<tr><td colspan="6" class="text-muted">Aucun workspace.</td></tr>`;
  if (pagination) pagination.innerHTML = paramsPaginationHtml("p-workspaces", workspacesPage, workspacesList.length);
}

async function loadWorkspaces() {
  const tbody = document.getElementById("p-workspaces-tbody");
  try {
    const res = await apiFetch("/workspaces/me");
    const list = await res.json();
    if (!res.ok) throw new Error("Erreur");
    workspacesList = list;
    workspacesPage = 1;
    renderWorkspacesTable();
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-muted">Erreur de chargement.</td></tr>`;
  }
}

async function leaveWorkspace(id) {
  if (!confirm("Quitter ce workspace ?")) return;
  try {
    const res = await apiFetch(`/workspaces/${id}/leave`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur");
    showToast("Vous avez quitté le workspace");
    loadWorkspaces();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function mountInformationsPersonnelles(on) {
  coordonneesEditing = false;
  on(document.getElementById("p-sessions-revoke-others-btn"), "click", revokeOtherSessions);

  on(document.getElementById("p-sessions-tbody"), "click", (e) => {
    const logoutBtn = e.target.closest(".params-session-logout-btn");
    if (!logoutBtn) return;
    revokeSession(logoutBtn.dataset.sessionId);
  });

  on(document.getElementById("p-workspaces-tbody"), "click", (e) => {
    const trigger = e.target.closest(".row-menu-trigger");
    if (trigger) {
      toggleParamsRowMenu(trigger);
      return;
    }
    const actionBtn = e.target.closest("[data-workspace-action]");
    if (!actionBtn) return;
    const id = actionBtn.closest(".row-menu").dataset.workspaceId;
    closeParamsRowMenu();
    if (actionBtn.dataset.workspaceAction === "leave") leaveWorkspace(id);
  });

  wireParamsPagination(on, document.getElementById("p-sessions-pagination"), "p-sessions", () => sessionsPage, (p) => { sessionsPage = p; }, renderSessionsTable);
  wireParamsPagination(on, document.getElementById("p-workspaces-pagination"), "p-workspaces", () => workspacesPage, (p) => { workspacesPage = p; }, renderWorkspacesTable);

  on(document.getElementById("p-coordonnees-edit-btn"), "click", toggleCoordonneesEdit);
  renderPasswordDisplay();

  (async () => {
    try {
      const res = await apiFetch("/profile");
      const data = await res.json();
      document.getElementById("p-profile-email").innerText = data.email || "—";
      document.getElementById("p-own-email-password").innerText = data.own_email || "—";
      document.getElementById("p-own-email-sessions").innerText = data.own_email || "—";
      profileFieldValues.full_name = data.full_name || "";
      profileFieldValues.phone = data.phone || "";
      renderCoordonneesDisplay();
    } catch (err) {
      console.error("Erreur chargement profil:", err);
    }
  })();

  loadSessions();
  loadWorkspaces();
}

// --- Detail : Authentification (Compte Google, 2FA, Clés d'accès) ---
function authentificationTemplate() {
  return `
    ${detailHeader("Authentification")}
    <p class="params-subsection-sub mb-5">Ces réglages concernent uniquement votre propre compte Xepay - jamais celui du propriétaire de ce workspace si vous n'en êtes pas vous-même le propriétaire.</p>

    <div class="params-subsection-header">
      <h6 class="params-subsection-title">Compte Google</h6>
      <button type="button" id="p-google-btn" class="create-client-btn">Connecter un compte Google</button>
    </div>
    <p class="params-subsection-sub">Connectez-vous à Xepay à l'aide de votre compte Google.</p>

    <div class="params-subsection-header" id="params-focus-2fa">
      <h6 class="params-subsection-title">Authentification à deux facteurs</h6>
      <button type="button" id="p-twofa-toggle-btn" class="create-client-btn">Activer la 2FA</button>
    </div>
    <p class="params-subsection-sub">Renforcez la sécurité de votre compte en utilisant plusieurs méthodes d'authentification pour vérifier votre identité. Vérifiez que vous avez bien votre code de sauvegarde à 24 caractères. Vous pouvez générer un nouveau code de sauvegarde et invalider l'ancien si vous ne l'avez plus.</p>
    <div class="params-row-list mb-5">
      <div class="params-info-row">
        <span>Code de sauvegarde</span>
        <div class="params-row-right" id="p-backup-code-right"></div>
      </div>
    </div>

    <div class="params-subsection-header" id="params-focus-passkeys">
      <h6 class="params-subsection-title">Clés d'accès</h6>
      <button type="button" id="p-passkey-add-btn" class="create-client-btn">+ Ajouter une clé d'accès</button>
    </div>
    <p class="params-subsection-sub">Connectez-vous en toute sécurité à l'aide de vos données biométriques, du code PIN de votre appareil ou de votre clé de sécurité.</p>
    <div class="params-table-well">
      <div class="table-wrap params-table-scroll">
        <table class="table params-mini-table">
          <thead>
            <tr>
              <th>Nom de la clé</th>
              <th>Date d'ajout</th>
              <th>Dernière utilisation</th>
              <th></th>
            </tr>
          </thead>
          <tbody id="p-passkeys-tbody">
            <tr><td colspan="4" class="text-muted">Chargement...</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div id="p-passkeys-pagination"></div>
  `;
}

let twoFaModalInstance = null;
let twoFaCurrentlyEnabled = false;

function togglePwd(id) {
  const input = document.getElementById(id);
  if (!input) return;
  input.type = input.type === "password" ? "text" : "password";
}

function checkStrength(password) {
  const bar = document.getElementById("p-pwd-strength-bar");
  const label = document.getElementById("p-pwd-strength-label");
  let score = 0;
  if (password.length >= 8) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;
  const colors = ["danger", "warning", "info", "success"];
  const texts = ["Faible", "Moyen", "Correct", "Fort"];
  if (password.length === 0) {
    bar.style.width = "0%";
    label.innerText = "";
    return;
  }
  bar.style.width = (score / 4) * 100 + "%";
  bar.className = "progress-bar bg-" + colors[Math.max(score - 1, 0)];
  label.innerText = "Force : " + texts[Math.max(score - 1, 0)];
}

async function changeMotDePasse() {
  const current_password = document.getElementById("p-pwd-actuel").value;
  const new_password = document.getElementById("p-pwd-nouveau").value;
  const confirm_password = document.getElementById("p-pwd-confirm").value;
  try {
    const response = await apiFetch("/change-password", {
      method: "POST",
      body: { current_password, new_password, confirm_password },
    });
    const data = await response.json();
    if (!response.ok) {
      let message = data.detail || "Erreur";
      if (data.detail?.includes("Permission insuffisante")) {
        message = "Seul le propriétaire du compte peut modifier le mot de passe";
      }
      throw new Error(message);
    }
    showToast("Mot de passe mis à jour");
    return true;
  } catch (error) {
    showToast(error.message, "error");
    return false;
  }
}

function updateTwoFaUI() {
  const btn = document.getElementById("p-twofa-toggle-btn");
  if (!btn) return;
  btn.innerText = twoFaCurrentlyEnabled ? "Désactiver la 2FA" : "Activer la 2FA";
}

async function loadTwoFaStatus() {
  try {
    const res = await apiFetch("/profile");
    const data = await res.json();
    twoFaCurrentlyEnabled = !!data.two_factor_enabled;
    updateTwoFaUI();
  } catch (error) {
    console.error("Erreur chargement statut 2FA :", error);
  }
}

async function setup2FA() {
  try {
    const res = await apiFetch("/2fa/setup", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur");
    document.getElementById("p-twofa-qr-img").src = data.qr_code_base64;
    document.getElementById("p-twofa-secret-text").innerText = data.secret;
    document.getElementById("p-twofa-code").value = "";
    if (!twoFaModalInstance) {
      twoFaModalInstance = new bootstrap.Modal(document.getElementById("paramsTwoFaModal"));
    }
    twoFaModalInstance.show();
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function verify2FA() {
  const code = document.getElementById("p-twofa-code").value.trim();
  if (!code || code.length !== 6) {
    showToast("Entrez un code à 6 chiffres", "error");
    return;
  }
  try {
    const res = await apiFetch("/2fa/verify", { method: "POST", body: { code } });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Code incorrect");
    showToast("2FA activée avec succès");
    twoFaCurrentlyEnabled = true;
    updateTwoFaUI();
    twoFaModalInstance.hide();
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function disable2FA() {
  if (!confirm("Voulez-vous vraiment désactiver la 2FA ?")) return;
  try {
    const res = await apiFetch("/2fa/disable", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur");
    showToast("2FA désactivée");
    twoFaCurrentlyEnabled = false;
    updateTwoFaUI();
  } catch (error) {
    showToast(error.message, "error");
  }
}

function handleTwoFaToggle() {
  if (twoFaCurrentlyEnabled) disable2FA();
  else setup2FA();
}

// --- Code de sauvegarde 2FA ---
let backupCodeGeneratedAt = null;

function renderBackupCodeDisplay() {
  const container = document.getElementById("p-backup-code-right");
  if (!container) return;
  container.innerHTML = `
    <strong>${backupCodeGeneratedAt ? `Généré le ${formatSessionTime(backupCodeGeneratedAt)}` : "Non généré"}</strong>
    <button type="button" class="create-client-btn" id="p-backup-code-generate-btn">${backupCodeGeneratedAt ? "Générer un nouveau code" : "Générer un code de sauvegarde"}</button>
  `;
  document.getElementById("p-backup-code-generate-btn").addEventListener("click", generateBackupCode);
}

function renderBackupCodeReveal(code) {
  const container = document.getElementById("p-backup-code-right");
  container.innerHTML = `
    <div class="params-backup-code-reveal">
      <code>${code}</code>
      <button type="button" class="params-edit-btn" id="p-backup-code-copy-btn">Copier</button>
      <small class="text-muted d-block mt-1">Notez ce code, il ne sera plus jamais affiché.</small>
      <button type="button" class="create-client-btn mt-2" id="p-backup-code-done-btn">J'ai noté mon code</button>
    </div>
  `;
  document.getElementById("p-backup-code-copy-btn").addEventListener("click", () => {
    navigator.clipboard.writeText(code);
    showToast("Code copié");
  });
  document.getElementById("p-backup-code-done-btn").addEventListener("click", renderBackupCodeDisplay);
}

async function generateBackupCode() {
  if (!twoFaCurrentlyEnabled) {
    showToast("Activez d'abord la 2FA", "error");
    return;
  }
  if (backupCodeGeneratedAt && !confirm("Générer un nouveau code invalidera l'ancien. Continuer ?")) return;
  try {
    const res = await apiFetch("/2fa/backup-code/generate", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur");
    backupCodeGeneratedAt = data.generated_at;
    renderBackupCodeReveal(data.backup_code);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function mountAuthentification(on) {
  document.body.insertAdjacentHTML("beforeend", TWOFA_MODAL_HTML);
  document.body.insertAdjacentHTML("beforeend", PASSKEY_NAME_MODAL_HTML);
  on(document.getElementById("p-google-btn"), "click", handleGoogleBtnClick);
  on(document.getElementById("p-twofa-toggle-btn"), "click", handleTwoFaToggle);
  on(document.getElementById("p-btn-verify-2fa"), "click", verify2FA);
  on(document.getElementById("p-passkey-add-btn"), "click", registerPasskey);
  on(document.getElementById("p-btn-confirm-passkey-name"), "click", confirmPasskeyName);

  on(document.getElementById("p-passkeys-tbody"), "click", (e) => {
    const trigger = e.target.closest(".row-menu-trigger");
    if (trigger) {
      toggleParamsRowMenu(trigger);
      return;
    }
    const actionBtn = e.target.closest("[data-passkey-action]");
    if (!actionBtn) return;
    const id = actionBtn.closest(".row-menu").dataset.passkeyId;
    closeParamsRowMenu();
    if (actionBtn.dataset.passkeyAction === "rename") renamePasskey(id);
    else if (actionBtn.dataset.passkeyAction === "delete") deletePasskey(id);
  });

  wireParamsPagination(on, document.getElementById("p-passkeys-pagination"), "p-passkeys", () => passkeysPage, (p) => { passkeysPage = p; }, renderPasskeysTable);

  (async () => {
    try {
      const res = await apiFetch("/profile");
      const data = await res.json();
      updateGoogleStatus(data.google_linked);
      backupCodeGeneratedAt = data.two_factor_backup_code_generated_at || null;
      renderBackupCodeDisplay();
    } catch (err) {
      console.error("Erreur chargement profil:", err);
    }
  })();

  loadTwoFaStatus();
  loadPasskeys();
  return () => {
    const modalEl = document.getElementById("paramsTwoFaModal");
    const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
    if (instance) {
      instance.hide();
      instance.dispose();
      document.body.classList.remove("modal-open");
      document.body.style.removeProperty("overflow");
      document.body.style.removeProperty("padding-right");
      document.querySelectorAll(".modal-backdrop").forEach((el) => el.remove());
    }
    modalEl?.remove();
    twoFaModalInstance = null;

    const passkeyModalEl = document.getElementById("paramsPasskeyNameModal");
    const passkeyInstance = passkeyModalEl && bootstrap.Modal.getInstance(passkeyModalEl);
    if (passkeyInstance) {
      passkeyInstance.hide();
      passkeyInstance.dispose();
      document.body.classList.remove("modal-open");
      document.body.style.removeProperty("overflow");
      document.body.style.removeProperty("padding-right");
      document.querySelectorAll(".modal-backdrop").forEach((el) => el.remove());
    }
    passkeyModalEl?.remove();
    passkeyNameModalInstance = null;
  };
}

// --- Detail : Paramètres de notifications ---
// Clé de préférence = "<categorie>.<evenement>" (voir
// UserDB.notification_prefs / is_notification_enabled côté backend).
// SMS/Push : aucune infra (pas de Twilio/Firebase) - colonnes affichées
// mais désactivées, "bientôt disponible", jamais de case qui prétend
// fonctionner sans rien faire derrière.
const NOTIFICATION_CATEGORIES = [
  {
    key: "compte",
    label: "Compte",
    events: [
      { key: "new_device_login", label: "Connexion depuis un nouvel appareil" },
      { key: "account_updated", label: "Modification des informations du compte" },
      { key: "suspicious_activity", label: "Activité suspecte détectée" },
    ],
  },
  {
    key: "paiements",
    label: "Paiements",
    events: [
      { key: "payment_received", label: "Paiement reçu" },
      { key: "payment_failed", label: "Paiement échoué" },
      { key: "payment_refunded", label: "Paiement remboursé" },
    ],
  },
  {
    key: "virement",
    label: "Virement",
    events: [
      { key: "payout_success", label: "Virement réussi" },
      { key: "payout_failed", label: "Virement échoué" },
    ],
  },
  {
    key: "solde",
    label: "Solde",
    events: [
      { key: "balance_updated", label: "Solde mis à jour" },
    ],
  },
  {
    key: "produits",
    label: "Produits",
    events: [
      { key: "subscription_created", label: "Abonnement créé" },
      { key: "subscription_updated", label: "Abonnement mis à jour" },
      { key: "subscription_canceled", label: "Abonnement annulé" },
      { key: "subscription_payment_failed", label: "Paiement d'abonnement échoué" },
      { key: "invoice_paid", label: "Facture payée" },
      { key: "invoice_overdue", label: "Facture en retard" },
    ],
  },
  {
    key: "client",
    label: "Client",
    events: [
      { key: "new_client", label: "Nouveau client" },
    ],
  },
  {
    key: "mises_a_jour_xepay",
    label: "Mises à jour de Xepay",
    events: [
      { key: "product_updates", label: "Nouvelles fonctionnalités" },
    ],
  },
  // Ajouté le 2026-11-27 - jusqu'ici, aucun email n'était envoyé sur les
  // événements du dossier Buildness (formation/EIN via doola), le
  // marchand ne pouvait le savoir qu'en ouvrant "Mon entreprise" -
  // mêmes 3 transitions de statut réellement gérées côté webhook (voir
  // routes/webhook/doola.py, _apply_doola_event).
  {
    key: "entreprise",
    label: "Entreprise (LLC)",
    events: [
      { key: "formation_processing", label: "Dossier en cours de traitement" },
      { key: "formation_completed", label: "Société formée" },
      { key: "formation_failed", label: "Formation échouée" },
    ],
  },
];

function notificationsTemplate() {
  return `
    ${detailHeader("Paramètres de notifications")}
    <p class="params-subsection-sub">Choisissez une catégorie, puis comment être notifié pour chacun de ses événements. SMS et Push arrivent bientôt.</p>
    <div class="notif-layout">
      <div class="notif-tabs">
        ${NOTIFICATION_CATEGORIES.map((cat, i) => `
          <button type="button" class="notif-tab${i === 0 ? " notif-tab--active" : ""}" data-category="${cat.key}">${cat.label}</button>
        `).join("")}
      </div>
      <div class="notif-event-list" id="p-notif-event-list"></div>
    </div>
  `;
}

function notifEventListHtml(categoryKey, prefs) {
  const category = NOTIFICATION_CATEGORIES.find((c) => c.key === categoryKey);
  const rows = category.events.map((ev) => {
    const fullKey = `${category.key}.${ev.key}`;
    const emailEnabled = prefs[fullKey] !== false;
    return `
      <tr data-event-key="${fullKey}">
        <td>${ev.label}</td>
        <td class="text-center notif-channel-col"><input type="checkbox" data-channel="email" ${emailEnabled ? "checked" : ""}></td>
        <td class="text-center notif-channel-col"><input type="checkbox" data-channel="sms" disabled title="Bientôt disponible"></td>
        <td class="text-center notif-channel-col"><input type="checkbox" data-channel="push" disabled title="Bientôt disponible"></td>
      </tr>
    `;
  }).join("");
  return `
    <table class="notif-table">
      <thead>
        <tr>
          <th></th>
          <th class="text-center notif-channel-col">Email</th>
          <th class="text-center notif-channel-col">SMS</th>
          <th class="text-center notif-channel-col">Push</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

async function mountNotifications(on) {
  let prefs = {};
  try {
    const res = await apiFetch("/notification-preferences");
    prefs = await res.json();
  } catch (err) {
    console.error("Erreur chargement préférences de notifications:", err);
  }

  const listEl = document.getElementById("p-notif-event-list");
  listEl.innerHTML = notifEventListHtml(NOTIFICATION_CATEGORIES[0].key, prefs);

  on(document.querySelector(".notif-tabs"), "click", (e) => {
    const tab = e.target.closest(".notif-tab");
    if (!tab) return;
    document.querySelectorAll(".notif-tab").forEach((t) => t.classList.remove("notif-tab--active"));
    tab.classList.add("notif-tab--active");
    listEl.innerHTML = notifEventListHtml(tab.dataset.category, prefs);
  });

  on(listEl, "change", async (e) => {
    const checkbox = e.target.closest('input[data-channel="email"]');
    if (!checkbox || checkbox.disabled) return;
    const row = checkbox.closest("tr");
    const key = row.dataset.eventKey;
    const newValue = checkbox.checked;
    prefs[key] = newValue;
    try {
      const res = await apiFetch("/notification-preferences", {
        method: "POST",
        body: { prefs: { [key]: newValue } },
      });
      if (!res.ok) throw new Error("Erreur");
    } catch (err) {
      checkbox.checked = !newValue;
      prefs[key] = !newValue;
      showToast("Erreur lors de la sauvegarde", "error");
    }
  });
}

// --- Detail : Compte Stripe (KYC) ---
// Colonnes cliquables (même pattern que Paramètres de notifications) :
// Informations du compte (identité) et État du compte (vérification
// Connect + action) - déplacées ici depuis Entreprise, qui ne garde que
// le widget Stripe.
// "Onboarding" (entre "État du compte" et "Branding") n'est PAS un
// onglet statique (demande explicite du 2026-12-22) : il n'apparaît
// qu'après un clic sur "Configurer Stripe" (stripeShowOnboardingTab),
// et disparaît dès que l'onboarding Stripe est terminé
// (details_submitted true) - voir visibleStripeTabs() plus bas, qui
// remplace cette ancienne constante statique.
function visibleStripeTabs() {
  const tabs = [
    { key: "account", label: "Informations du compte" },
    { key: "etat", label: "État du compte" },
  ];
  const detailsSubmitted = !!(stripeStatusData && stripeStatusData.stripe && stripeStatusData.stripe.details_submitted);
  if (stripeShowOnboardingTab && !detailsSubmitted) {
    tabs.push({ key: "onboarding", label: "Onboarding" });
  }
  tabs.push({ key: "branding", label: "Branding" });
  return tabs;
}

function stripeTemplate() {
  return `
    ${detailHeader("Compte Stripe Connect")}
    <p class="params-subsection-sub">Données synchronisées depuis votre compte Stripe Connect.</p>
    <div id="p-stripe-body">${viewLoadingHtml()}</div>
  `;
}

function infoRowsHtml(rows) {
  if (!rows || !rows.length) return `<p class="text-muted">Aucune information disponible.</p>`;
  return `
    <div class="params-row-list">
      ${rows.map(([label, value]) => `<div class="params-info-row"><span>${label}</span><strong style="margin-left:auto;">${value || "—"}</strong></div>`).join("")}
    </div>
  `;
}

const STRIPE_ACCOUNT_TYPE_LABELS = { standard: "Standard", express: "Express", full: "Dashboard complet", custom: "Custom" };
const STRIPE_BUSINESS_TYPE_LABELS = { company: "Société", individual: "Particulier", non_profit: "Association", government_entity: "Organisme public" };

function stripeAccountRows(businessData, statusData) {
  if (!businessData && !statusData) return null;
  const a = (businessData && businessData.account) || {};
  const s = (statusData && statusData.stripe) || {};
  return [
    ["Nom du compte", a.name],
    ["Identifiant du compte", a.id],
    ["Type de compte", STRIPE_ACCOUNT_TYPE_LABELS[a.type] || a.type],
    ["Type d'entreprise", STRIPE_BUSINESS_TYPE_LABELS[a.business_type] || a.business_type],
    ["Adresse de l'entreprise", a.address],
    ["Nom de l'entreprise (Stripe)", s.business_name],
    ["Pays", s.country],
    ["Compte créé le", s.created ? formatSessionTime(s.created) : null],
  ];
}

// Traduit les codes d'exigence Stripe (business_profile.mcc,
// representative.dob.day, tos_acceptance.ip...) en libellés clairs - les
// codes bruts (jargon technique Stripe) ne veulent rien dire pour un
// marchand. Plusieurs codes bruts peuvent partager le même libellé (ex: les
// 3 champs de date de naissance) - dédupliqué à l'affichage.
const STRIPE_REQUIREMENT_LABELS = {
  "business_profile.mcc": "Secteur d'activité",
  "business_profile.url": "Site web de l'entreprise",
  "business_profile.product_description": "Description du produit ou service",
  "business_profile.support_phone": "Téléphone du service client",
  "business_profile.support_email": "Email du service client",
  "business_profile.support_address": "Adresse du service client",
  "business_type": "Type d'entreprise (société, particulier...)",
  "external_account": "Coordonnées bancaires pour recevoir les virements",
  "tos_acceptance.date": "Acceptation des conditions Stripe",
  "tos_acceptance.ip": "Acceptation des conditions Stripe",
  "settings.payments.statement_descriptor": "Libellé affiché sur les relevés bancaires de vos clients",
  "company.name": "Raison sociale de l'entreprise",
  "company.tax_id": "Numéro fiscal (SIRET/TVA) de l'entreprise",
  "company.phone": "Téléphone de l'entreprise",
  "company.address.line1": "Adresse de l'entreprise",
  "company.address.postal_code": "Adresse de l'entreprise",
  "company.address.city": "Adresse de l'entreprise",
  "company.verification.document": "Document d'immatriculation de l'entreprise",
};
for (const field of ["dob.day", "dob.month", "dob.year"]) {
  STRIPE_REQUIREMENT_LABELS[`representative.${field}`] = "Date de naissance du représentant légal";
  STRIPE_REQUIREMENT_LABELS[`individual.${field}`] = "Date de naissance";
}
for (const [key, label] of [
  ["first_name", "Prénom"],
  ["last_name", "Nom"],
  ["email", "Email"],
  ["phone", "Numéro de téléphone"],
  ["id_number", "Numéro d'identité"],
  ["verification.document", "Pièce d'identité"],
  ["address.line1", "Adresse"],
  ["address.postal_code", "Adresse"],
  ["address.city", "Adresse"],
]) {
  STRIPE_REQUIREMENT_LABELS[`representative.${key}`] = `${label} du représentant légal`;
  STRIPE_REQUIREMENT_LABELS[`individual.${key}`] = label;
}

function formatStripeRequirement(code) {
  if (STRIPE_REQUIREMENT_LABELS[code]) return STRIPE_REQUIREMENT_LABELS[code];
  // Repli pour un code non mappé : rendre au moins lisible plutôt que
  // d'afficher le jargon technique Stripe brut.
  return code.replace(/[._]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatStripeRequirementList(codes) {
  const seen = new Set();
  const labels = [];
  for (const code of codes) {
    const label = formatStripeRequirement(code);
    if (!seen.has(label)) {
      seen.add(label);
      labels.push(label);
    }
  }
  return labels;
}

function stripeStatusLabel(data) {
  if (!data || !data.stripe || !data.stripe.details_submitted) return "Non configuré";
  if (data.needs_kyc) return "Vérification requise";
  if (data.future_requirements) return "Opérationnel (vérification finale en attente)";
  return "Entièrement vérifié";
}

function stripeEtatPanelHtml() {
  const data = stripeStatusData;
  const s = (data && data.stripe) || {};
  const req = s.requirements || {};

  const enabledLabels = [];
  const suspendedLabels = [];
  (s.charges_enabled ? enabledLabels : suspendedLabels).push("Paiements");
  (s.payouts_enabled ? enabledLabels : suspendedLabels).push("Virements");

  const currentlyDue = req.currently_due || [];
  // Stripe renvoie eventually_due comme un sur-ensemble de currently_due
  // (tout ce qui est requis maintenant l'est aussi "éventuellement") - pour
  // un compte neuf, les deux listes sont donc souvent identiques. On
  // n'affiche ici que ce qui s'ajoute EN PLUS de "Requis actuellement",
  // plus utile qu'une liste dupliquée.
  const eventuallyDue = (req.eventually_due || []).filter((code) => !currentlyDue.includes(code));

  return `
    <div class="params-subsection-header">
      <h6 class="params-subsection-title mb-0">Vérification</h6>
      <button type="button" id="p-stripe-action-btn" class="create-client-btn">Configurer Stripe</button>
    </div>
    <div class="params-status-blocks">
      <div class="params-status-box">
        <h6>Statut du compte</h6>
        <div class="params-status-value">${stripeStatusLabel(data)}</div>
      </div>
      <div class="params-status-box">
        <h6>Fonctionnalités</h6>
        <ul class="params-feature-list">
          ${enabledLabels.map((l) => `<li class="params-feature-ok"><i class="fa-solid fa-circle-check"></i> ${l} activés</li>`).join("")}
          ${suspendedLabels.map((l) => `<li class="params-feature-off"><i class="fa-solid fa-circle-xmark"></i> ${l} suspendus</li>`).join("")}
        </ul>
      </div>
    </div>
    <h6 class="params-subsection-title">Éléments requis</h6>
    <p class="params-subsection-sub">Documents ou informations à fournir à Stripe pour continuer à traiter des paiements.</p>
    <div class="params-required-groups">
      <div class="params-required-group">
        <div class="params-required-label">Requis actuellement</div>
        ${currentlyDue.length ? `<ul class="params-required-list">${formatStripeRequirementList(currentlyDue).map((x) => `<li>${x}</li>`).join("")}</ul>` : `<p class="text-muted" style="font-size:13.5px;">Aucun</p>`}
      </div>
      <div class="params-required-group">
        <div class="params-required-label">Requis à terme</div>
        ${eventuallyDue.length ? `<ul class="params-required-list">${formatStripeRequirementList(eventuallyDue).map((x) => `<li>${x}</li>`).join("")}</ul>` : `<p class="text-muted" style="font-size:13.5px;">Rien de plus que ce qui est déjà requis actuellement</p>`}
      </div>
    </div>
  `;
}

function stripeAccountPanelHtml() {
  const infoHtml = (!stripeBusinessData && stripeBusinessError)
    ? `<p class="text-muted">${stripeBusinessError}</p>`
    : infoRowsHtml(stripeAccountRows(stripeBusinessData, stripeStatusData));
  return `
    ${infoHtml}
    <div class="params-subsection-header mt-5">
      <h6 class="params-subsection-title mb-0">Zone dangereuse</h6>
      <button type="button" class="params-danger-btn" id="p-stripe-delete-account-btn">Supprimer mon compte</button>
    </div>
    <p class="params-subsection-sub">
      Cette action désactive définitivement votre compte Xepay : vous ne pourrez plus vous connecter ni créer ou recevoir
      de paiements. L'accès de Xepay à votre compte Stripe Connect est coupé en même temps, qui ne pourra donc plus non
      plus être utilisé via Xepay. Aucune donnée (paiements, factures, clients, liens...) n'est pour autant supprimée :
      tout est conservé pour vos obligations comptables et légales. Votre compte Stripe reste par ailleurs entièrement
      sous votre contrôle, directement depuis votre propre Dashboard Stripe.
    </p>
  `;
}

// --- Onglet Branding (icône/logo/couleurs du compte Stripe Connect) ---
// Apparaît sur le Dashboard Stripe du marchand et sur le reçu envoyé à ses
// clients - UNIQUEMENT pour un paiement en direct charge (lien de paiement,
// facture) : une destination charge (abonnement) montre toujours le
// branding Xepay, jamais celui du marchand (confirmé le 2026-11-11).
function stripeBrandingPanelHtml() {
  const b = stripeBrandingData || {};
  const iconUrl = b.icon && b.icon.url;
  const logoUrl = b.logo && b.logo.url;
  return `
    <p class="params-subsection-sub">
      Icône et logo affichés sur votre Dashboard Stripe et sur le reçu envoyé à vos clients -
      <strong>uniquement pour un lien de paiement ou une facture</strong>. Un paiement d'abonnement affiche
      toujours le branding Xepay, jamais le vôtre.
    </p>
    <div class="branding-form">
      <div class="branding-field">
        <label>Icône (carrée)</label>
        <div class="branding-preview-row">
          <div class="branding-preview-box">
            <img id="branding-icon-preview" src="${iconUrl || ""}" style="${iconUrl ? "" : "display:none;"}" alt="Icône">
            <div class="branding-preview-placeholder" id="branding-icon-preview-placeholder" style="${iconUrl ? "display:none;" : ""}"><i class="fa-solid fa-image"></i></div>
          </div>
          <button type="button" class="branding-file-btn" id="branding-icon-choose-btn">Choisir un fichier</button>
          <span class="branding-file-name" id="branding-icon-filename">Aucun fichier choisi</span>
          <input type="file" id="branding-icon-input" accept="image/png,image/jpeg" class="branding-file-input-hidden">
        </div>
        <p class="text-muted" style="font-size:12px;margin-top:6px;">Complétée automatiquement en carré (fond blanc) avant l'envoi - jamais recadrée.</p>
      </div>
      <div class="branding-field">
        <label>Logo</label>
        <div class="branding-preview-row">
          <div class="branding-preview-box">
            <img id="branding-logo-preview" src="${logoUrl || ""}" style="${logoUrl ? "" : "display:none;"}" alt="Logo">
            <div class="branding-preview-placeholder" id="branding-logo-preview-placeholder" style="${logoUrl ? "display:none;" : ""}"><i class="fa-solid fa-image"></i></div>
          </div>
          <button type="button" class="branding-file-btn" id="branding-logo-choose-btn">Choisir un fichier</button>
          <span class="branding-file-name" id="branding-logo-filename">Aucun fichier choisi</span>
          <input type="file" id="branding-logo-input" accept="image/png,image/jpeg" class="branding-file-input-hidden">
        </div>
      </div>
      <div class="branding-field">
        <label>Couleur principale</label>
        <input type="text" id="branding-primary-color" class="branding-color-input" placeholder="#RRGGBB" maxlength="7" value="${b.primary_color || ""}">
      </div>
      <div class="branding-field">
        <label>Couleur secondaire</label>
        <input type="text" id="branding-secondary-color" class="branding-color-input" placeholder="#RRGGBB" maxlength="7" value="${b.secondary_color || ""}">
      </div>
    </div>
    <p id="branding-status" class="text-danger" style="display:none;margin-bottom:12px;"></p>
    <button type="button" id="branding-save-btn" class="create-client-btn">Enregistrer le branding</button>
  `;
}

// Complète (jamais ne recadre) l'image choisie dans un carré targetSize x
// targetSize, fond blanc, image centrée et réduite si besoin - garantit le
// ratio 1:1 exigé par Stripe pour l'icône sans jamais couper une partie de
// l'image d'origine (demande explicite du 2026-11-11).
function padImageToSquare(file, targetSize = 512) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const scale = Math.min(1, targetSize / Math.max(img.width, img.height));
      const drawW = img.width * scale;
      const drawH = img.height * scale;
      const canvas = document.createElement("canvas");
      canvas.width = targetSize;
      canvas.height = targetSize;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, targetSize, targetSize);
      ctx.drawImage(img, (targetSize - drawW) / 2, (targetSize - drawH) / 2, drawW, drawH);
      canvas.toBlob((blob) => {
        URL.revokeObjectURL(url);
        blob ? resolve(blob) : reject(new Error("Impossible de traiter l'image"));
      }, "image/png");
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("Image invalide"));
    };
    img.src = url;
  });
}

const BRANDING_HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/;

function wireBrandingColorInput(id) {
  const input = document.getElementById(id);
  if (!input) return;
  input.addEventListener("input", () => {
    const valid = !input.value || BRANDING_HEX_COLOR_RE.test(input.value);
    input.classList.toggle("is-invalid", !valid);
  });
}

function wireBrandingFileChoice(chooseBtnId, inputId, filenameId, previewId, placeholderId, onFile) {
  const chooseBtn = document.getElementById(chooseBtnId);
  const input = document.getElementById(inputId);
  const filenameEl = document.getElementById(filenameId);
  const previewEl = document.getElementById(previewId);
  const placeholderEl = document.getElementById(placeholderId);
  chooseBtn.addEventListener("click", () => input.click());
  input.addEventListener("change", async () => {
    const file = input.files && input.files[0];
    filenameEl.textContent = file ? file.name : "Aucun fichier choisi";
    if (!file) return;
    try {
      const previewSrc = await onFile(file);
      previewEl.src = previewSrc;
      previewEl.style.display = "";
      placeholderEl.style.display = "none";
    } catch (error) {
      showToast(error.message || "Image invalide", "error");
      input.value = "";
      filenameEl.textContent = "Aucun fichier choisi";
    }
  });
}

function wireStripeBrandingPanel() {
  const saveBtn = document.getElementById("branding-save-btn");
  if (!saveBtn) return;

  const iconInput = document.getElementById("branding-icon-input");
  const logoInput = document.getElementById("branding-logo-input");
  const statusEl = document.getElementById("branding-status");

  let pendingIconBlob = null;
  let pendingLogoFile = null;

  wireBrandingFileChoice("branding-icon-choose-btn", "branding-icon-input", "branding-icon-filename", "branding-icon-preview", "branding-icon-preview-placeholder", async (file) => {
    pendingIconBlob = await padImageToSquare(file);
    return URL.createObjectURL(pendingIconBlob);
  });
  wireBrandingFileChoice("branding-logo-choose-btn", "branding-logo-input", "branding-logo-filename", "branding-logo-preview", "branding-logo-preview-placeholder", async (file) => {
    pendingLogoFile = file;
    return URL.createObjectURL(file);
  });

  wireBrandingColorInput("branding-primary-color");
  wireBrandingColorInput("branding-secondary-color");

  saveBtn.addEventListener("click", async () => {
    statusEl.style.display = "none";

    const primaryColor = document.getElementById("branding-primary-color").value.trim();
    const secondaryColor = document.getElementById("branding-secondary-color").value.trim();
    for (const color of [primaryColor, secondaryColor]) {
      if (color && !BRANDING_HEX_COLOR_RE.test(color)) {
        statusEl.textContent = "Couleur invalide (format #RRGGBB attendu)";
        statusEl.style.display = "";
        return;
      }
    }

    const formData = new FormData();
    if (pendingIconBlob) formData.append("icon", pendingIconBlob, "icon.png");
    if (pendingLogoFile) formData.append("logo", pendingLogoFile, pendingLogoFile.name);
    if (primaryColor) formData.append("primary_color", primaryColor);
    if (secondaryColor) formData.append("secondary_color", secondaryColor);

    saveBtn.disabled = true;
    saveBtn.textContent = "Enregistrement...";
    try {
      const response = await apiFetch("/stripe/connect/branding", { method: "POST", body: formData });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Impossible d'enregistrer le branding");
      showToast("Branding mis à jour", "success");
      stripeBrandingData = data;
      pendingIconBlob = null;
      pendingLogoFile = null;
      iconInput.value = "";
      logoInput.value = "";
      document.getElementById("branding-icon-filename").textContent = "Aucun fichier choisi";
      document.getElementById("branding-logo-filename").textContent = "Aucun fichier choisi";
    } catch (error) {
      statusEl.textContent = error.message || "Erreur lors de l'enregistrement du branding";
      statusEl.style.display = "";
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = "Enregistrer le branding";
    }
  });
}

// Onboarding Stripe Connect intégré (ConnectAccountOnboarding,
// @stripe/connect-js) : son propre onglet (2026-12-22, demande
// explicite - auparavant imbriqué dans l'onglet "État du compte"),
// rempli par mountStripeOnboarding() au clic sur "Configurer Stripe"
// (voir wireStripeActionButton) - le marchand reste dans l'UI Xepay au
// lieu d'être redirigé vers une page Stripe externe (ancien flux : POST
// /onboarding + AccountLink, toujours utilisé par goToStripeLoginLink()
// pour les 2 autres états du bouton, inchangé).
// Titre/texte d'intro + encadré (2026-12-22, 2e retour explicite : "je
// veux plus voir le composant Stripe tel quel, je veux une section,
// comme si le marchand était sur une page onboarding") - même habillage
// que .params-status-box (plus haut, onglet "État du compte") pour
// rester cohérent avec le reste de cette sous-vue, plutôt que le
// composant brut sans aucun contexte autour.
function stripeOnboardingPanelHtml() {
  return `
    <h6 class="params-subsection-title">Configuration de votre compte Stripe</h6>
    <p class="params-subsection-sub">
      Renseignez les informations demandées par Stripe pour activer l'encaissement et les retraits sur votre compte.
      Vous pouvez quitter cet onglet à tout moment : votre progression reste enregistrée, vous pourrez reprendre
      où vous vous étiez arrêté en cliquant à nouveau sur "Configurer Stripe".
    </p>
    <div class="stripe-onboarding-section">
      <div id="p-stripe-onboarding-container"></div>
    </div>
  `;
}

function stripeTabContentHtml(key) {
  if (key === "account") return stripeAccountPanelHtml();
  if (key === "etat") return stripeEtatPanelHtml();
  if (key === "onboarding") return stripeOnboardingPanelHtml();
  if (key === "branding") return stripeBrandingPanelHtml();
  return "";
}

function stripeTabsHtml() {
  const tabs = visibleStripeTabs();
  return `
    <div class="notif-layout">
      <div class="notif-tabs">
        ${tabs.map((t) => `<button type="button" class="notif-tab${t.key === stripeActiveTab ? " notif-tab--active" : ""}" data-stripe-tab="${t.key}">${t.label}</button>`).join("")}
      </div>
      <div class="notif-event-list">
        ${tabs.map((t) => `<div data-stripe-panel="${t.key}" style="${t.key === stripeActiveTab ? "" : "display:none;"}">${stripeTabContentHtml(t.key)}</div>`).join("")}
      </div>
    </div>
  `;
}

// Ré-affiche la barre d'onglets + son contenu à partir de l'état déjà en
// mémoire (stripeActiveTab/stripeShowOnboardingTab), SANS recharger les
// données réseau - contrairement à loadStripeDetails(). Utilisé pour
// faire apparaître l'onglet Onboarding au clic sur "Configurer Stripe",
// sans un aller-retour serveur inutile pour un simple changement d'onglet.
function rerenderStripeTabs() {
  const body = document.getElementById("p-stripe-body");
  if (!body) return;
  body.innerHTML = stripeTabsHtml();
  wireStripeActionButton();
  wireStripeBrandingPanel();
}

let stripeBusinessData = null;
let stripeBusinessError = null;
let stripeStatusData = null;
let stripeBrandingData = null;
let stripeActiveTab = "account";
// Remis à false à CHAQUE rechargement du statut (loadStripeDetails,
// contrairement à alhuStripeOfferShown plus bas) : l'onglet Onboarding
// ne doit réapparaître qu'après un NOUVEAU clic sur "Configurer Stripe",
// jamais rester affiché (vide) après être sorti du composant intégré -
// voir wireStripeActionButton/mountStripeOnboarding.
let stripeShowOnboardingTab = false;
// Remis à false à chaque NAVIGATION vers cette section (mountStripe),
// pas à chaque rechargement interne du statut (loadStripeDetails peut
// être rappelée dans la même visite, ex. à la sortie de l'onboarding
// intégré) - demande du 2026-11-27 : l'offre proactive d'Alhu ne doit
// apparaître qu'une fois par visite de "Compte Stripe Connect".
let alhuStripeOfferShown = false;

async function goToStripeLoginLink() {
  const res = await apiFetch("/stripe/login-link");
  const d = await res.json();
  if (!res.ok) {
    let message = d.detail || "Impossible d'accéder à Stripe";
    if (d.detail === "Permission insuffisante") message = "Seul le propriétaire du compte peut effectuer cette vérification";
    showToast(message, "error");
    return;
  }
  window.location.href = d.url;
}

// Monte le composant Stripe Connect intégré ConnectAccountOnboarding
// (@stripe/connect-js) dans #p-stripe-onboarding-container (son propre
// onglet "Onboarding" depuis le 2026-12-22, voir stripeOnboardingPanelHtml
// - la visibilité du conteneur est désormais gérée par le panneau
// d'onglet lui-même, plus par ce conteneur directement), à la place de
// la redirection externe (ancien flux : POST /onboarding + AccountLink,
// toujours utilisé par goToStripeLoginLink() pour les 2 autres états du
// bouton, inchangé). fetchClientSecret rappelle le backend à chaque
// besoin (jamais un client_secret mis en cache ici) : une Account
// Session Stripe doit être fraîche, et c'est /stripe/onboarding-session
// qui décide seul, côté serveur, pour QUEL compte Connect (celui du
// workspace courant, authentifié) - jamais un ID fourni par le client.
async function mountStripeOnboarding() {
  const container = document.getElementById("p-stripe-onboarding-container");
  if (!container) return;
  if (!window.StripeConnect) {
    showToast("Impossible de charger le module Stripe Connect", "error");
    return;
  }
  container.innerHTML = "";
  const stripeConnect = window.StripeConnect.init({
    publishableKey: window.STRIPE_PUBLISHABLE_KEY,
    fetchClientSecret: async () => {
      const res = await apiFetch("/stripe/onboarding-session", { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Impossible de créer la session Stripe");
      return data.client_secret;
    },
    // appearance gardé (couleur des boutons + référence de police, un
    // simple objet, aucune requête réseau) - demande explicite du
    // 2026-12-22 de ne PAS retirer l'identité Xepay sans qu'on le
    // demande. Seul "fonts" est retiré ici (contrairement aux 4 autres
    // composants, voir shared/stripeConnectAppearance.js) : lui
    // déclenche une requête réseau (Google Fonts) PENDANT l'init, cause
    // probable de la popup d'authentification Stripe apparue le même
    // jour que son ajout (PR #279) - qui n'apparaissait pas avant.
    // Conséquence : fontFamily ne s'appliquera pas réellement ici (la
    // police référencée n'est jamais chargée sans "fonts"), mais la
    // couleur des boutons reste active.
    appearance: STRIPE_CONNECT_APPEARANCE,
  });
  const component = stripeConnect.create("account-onboarding");
  // Ne suppose jamais que l'onboarding est "terminé" juste parce que le
  // composant s'est fermé (le marchand peut avoir quitté en cours de
  // route) - recharge toujours l'état réel depuis Stripe (/stripe/status
  // via loadStripeDetails) pour remettre à jour le bouton/le panneau.
  component.setOnExit(() => {
    loadStripeDetails();
  });
  container.appendChild(component);
}

function wireStripeActionButton() {
  const btn = document.getElementById("p-stripe-action-btn");
  if (!btn) return;
  const data = stripeStatusData;
  btn.disabled = false;
  btn.style.display = "";
  if (!data.stripe || !data.stripe.details_submitted) {
    if (stripeShowOnboardingTab) {
      // Onboarding déjà en cours dans son propre onglet (voir
      // visibleStripeTabs) : le bouton n'a plus rien à faire tant qu'on
      // n'en est pas sorti (loadStripeDetails, au retour, le remet).
      btn.style.display = "none";
      return;
    }
    // Compte Stripe pas encore (ou pas du tout) onboardé : onboarding
    // intégré dans l'UI Xepay (ConnectAccountOnboarding), plus de
    // redirection externe. Ouvre son propre onglet "Onboarding" (2026-
    // 12-22, demande explicite) plutôt que de s'afficher inline ici.
    btn.innerText = "Configurer Stripe";
    btn.onclick = () => {
      stripeShowOnboardingTab = true;
      stripeActiveTab = "onboarding";
      rerenderStripeTabs();
      mountStripeOnboarding();
    };
  } else if (data.needs_kyc) {
    btn.innerText = "Compléter la vérification";
    btn.onclick = () => goToStripeLoginLink();
  } else if (data.future_requirements) {
    btn.innerText = "Compléter la vérification finale";
    btn.onclick = () => goToStripeLoginLink();
  } else {
    // Compte entièrement vérifié, plus rien à faire : le bouton
    // disparaît entièrement (2026-12-22, demande explicite - "pareil
    // pour le bouton Configurer Stripe") plutôt que de rester affiché
    // désactivé.
    btn.style.display = "none";
  }
}

async function loadStripeDetails() {
  const body = document.getElementById("p-stripe-body");
  stripeBusinessData = null;
  stripeBusinessError = null;
  stripeStatusData = null;
  stripeBrandingData = null;
  stripeActiveTab = "account";
  stripeShowOnboardingTab = false;
  try {
    const [bizRes, statusRes, brandingRes] = await Promise.all([
      apiFetch("/stripe/business-details"),
      apiFetch("/stripe/status"),
      apiFetch("/stripe/connect/branding"),
    ]);
    // Non bloquant (contrairement à statusRes) : un onglet Branding en
    // erreur ne doit jamais empêcher d'afficher le reste de la page.
    if (brandingRes.ok) {
      stripeBrandingData = await brandingRes.json();
    }
    if (bizRes.ok) {
      stripeBusinessData = await bizRes.json();
    } else {
      try {
        const errData = await bizRes.json();
        stripeBusinessError = errData.detail ? `${errData.detail} (HTTP ${bizRes.status})` : `Erreur HTTP ${bizRes.status}`;
      } catch (e) {
        stripeBusinessError = `Erreur HTTP ${bizRes.status}`;
      }
    }
    if (statusRes.ok) {
      stripeStatusData = await statusRes.json();
    } else {
      let message = "Impossible de charger les informations Stripe";
      try {
        const errData = await statusRes.json();
        if (errData.detail === "Permission insuffisante") message = "Seul le propriétaire du compte peut configurer Stripe";
        else if (errData.detail) message = errData.detail;
      } catch (e) {}
      body.innerHTML = `<p class="text-muted">${message}</p>`;
      return;
    }
    body.innerHTML = stripeTabsHtml();
    wireStripeActionButton();
    wireStripeBrandingPanel();

    // Offre proactive d'Alhu (demande du 2026-11-27) - une seule fois
    // par visite de cette section (voir alhuStripeOfferShown), jamais
    // tant que le compte n'est pas "Entièrement vérifié". openPanel:true
    // (CORRIGÉ le 2026-11-27, signalé par l'utilisateur) : un simple
    // badge sur le bouton flottant ne suffit pas pour une étape aussi
    // critique - un marchand qui n'ouvre jamais le chat ne verrait
    // sinon jamais cette proposition.
    if (!alhuStripeOfferShown && stripeStatusLabel(stripeStatusData) !== "Entièrement vérifié") {
      alhuStripeOfferShown = true;
      alhuProactiveMessage(
        "Je vois que votre compte Stripe Connect n'est pas encore entièrement activé. Je peux vous dire précisément ce qu'il vous reste à fournir, et vous accompagner jusqu'à l'activation complète - voulez-vous de l'aide ?",
        { openPanel: true }
      );
    }
  } catch (err) {
    body.innerHTML = `<p class="text-muted">Erreur de chargement.</p>`;
  }
}

function mountStripe(on) {
  alhuStripeOfferShown = false;
  on(document.getElementById("p-stripe-body"), "click", (e) => {
    if (e.target.closest("#p-stripe-delete-account-btn")) {
      supprimerCompte();
      return;
    }
    const tabBtn = e.target.closest("[data-stripe-tab]");
    if (!tabBtn) return;
    stripeActiveTab = tabBtn.dataset.stripeTab;
    document.querySelectorAll("[data-stripe-tab]").forEach((b) => b.classList.toggle("notif-tab--active", b.dataset.stripeTab === stripeActiveTab));
    document.querySelectorAll("[data-stripe-panel]").forEach((p) => { p.style.display = p.dataset.stripePanel === stripeActiveTab ? "" : "none"; });
  });
  loadStripeDetails();
}

// --- Detail : Commission (ex-"Plans et frais", retiré le 2026-11-23 avec
// tout le mécanisme de plan Free/Pro/Business - demande explicite de
// l'utilisateur, "c'est à l'ancienne". Seule la commission dégressive par
// volume (commission_service.py, un mécanisme entièrement à part) est
// conservée - voir GET /me/commission, backend/routes/users.py. ---
// 2e colonne (2026-12-22, demande explicite) : la sous-vue n'utilisait
// que 72% de la largeur (même convention que le reste de Paramètres,
// voir .params-row-list etc.) - les 25% restants accueillent
// maintenant un encart "Frais Stripe par produit", une info totalement
// absente jusqu'ici : "Frais Xepay" ci-dessus ne couvre QUE la
// commission Xepay, jamais les frais que Stripe lui-même prélève en
// plus sur Billing/Invoicing (fees_collector="stripe" depuis la
// configuration SaaS du 2026-12-02 - voir backend/services/
// stripe_service.py).
// Taux vérifiés sur stripe.com/billing/pricing et
// stripe.com/invoicing/pricing (2026-12-22) : Xepay n'a aucun forfait
// Stripe négocié (confirmé par l'utilisateur), donc tarification par
// défaut - Invoicing palier "Starter", Billing "pay-as-you-go". Ces
// taux sont PUBLICS et VALABLES AUJOURD'HUI seulement - Stripe peut les
// changer sans que ce commentaire ni ce code ne le reflètent
// automatiquement.
// Réécrit le 2026-12-22 (retour explicite : "flou et trop générique...
// pas de données métier... tu parles à des marchands qui n'ont aucune
// compétence technique") - les pourcentages abstraits ("+0,7% du
// volume facturé") remplacés par des exemples en dollars, sur une base
// ronde de 100$ facturés, plus parlant pour quelqu'un qui ne manipule
// pas des pourcentages au quotidien. Conclusion pratique ajoutée
// ("Pour payer le moins de frais possible...") plutôt que de laisser
// le marchand déduire lui-même l'implication des 3 chiffres.
// Réécrit le 2026-12-22 (2e retour) : l'annonce principale repasse en
// pourcentage (pas "par 100$", réservé à l'exemple juste en dessous) -
// et "Rien de plus" précisé explicitement par rapport à quoi (les
// frais de carte bancaire déjà comptés ailleurs), pour qu'un marchand
// sans compétence technique comprenne ce que ça change concrètement
// pour un lien de paiement, pas juste "rien" sans référence.
// Réécrit le 2026-12-22 (3e retour) : tarif COMPLET affiché pour
// chaque produit (base carte 2,9% + 0,30$ incluse dans chaque ligne),
// plutôt que seulement le supplément par rapport à cette base - le
// marchand voit directement le taux total appliqué, pas besoin de
// recomposer lui-même "base + supplément".
// Réécrit le 2026-12-22 (4e retour) : une courte phrase d'usage
// ajoutée sous chaque taux (à quoi sert ce moyen de paiement, pas
// juste son prix) - et la note sur la relation Xepay/Stripe (forfait,
// date de vérification) retirée, hors sujet pour le marchand.
function commissionStripeFeesAsideHtml() {
  return `
    <h6 class="params-subsection-title">Ce que Stripe prend selon comment vous vous faites payer</h6>
    <p class="params-subsection-sub" style="max-width:100%;">
      Ces frais sont prélevés par Stripe lui-même (jamais inclus dans "Frais Xepay" ci-contre), et varient selon l'outil utilisé pour encaisser :
    </p>
    <div class="commission-stripe-fee-row">
      <span>Un lien de paiement</span>
      <strong>2,9% + 0,30 $</strong>
      <small>Pour un achat ponctuel, à partager en un clic (réseaux sociaux, message, e-mail).</small>
    </div>
    <div class="commission-stripe-fee-row">
      <span>Un abonnement</span>
      <strong>2,9% + 0,30 $ + 0,7%</strong>
      <small>Pour facturer le même client à intervalle régulier, automatiquement (mensuel, annuel...).</small>
    </div>
    <div class="commission-stripe-fee-row">
      <span>Une facture</span>
      <strong>2,9% + 0,30 $ + 0,4%</strong>
      <small>Pour un client précis qui doit payer un montant donné avant une date donnée (ex: prestation B2B).</small>
    </div>
    <p class="commission-stripe-fee-note">
      Exemple : sur un abonnement de 100 $, Stripe retient 3,90 $ au total (2,90 $ + 0,30 $ + 0,70 $) - contre 3,20 $ avec un simple lien de paiement.
      Pour payer le moins de frais possible, privilégiez un lien de paiement quand c'est possible.
    </p>
    <p class="commission-stripe-fee-note">
      Le 0,7% (abonnements) et le 0,4% (factures) peuvent être prélevés par Stripe soit à chaque paiement, soit une fois par mois sur le total encaissé via ce moyen de paiement - Xepay ne contrôle pas lequel des deux s'applique.
    </p>
  `;
}

function commissionTemplate() {
  return `
    ${detailHeader("Commission")}
    <div class="commission-layout">
      <div class="commission-layout-main">
        <h6 class="params-subsection-title">Frais Xepay</h6>
        <p class="params-subsection-sub">La commission Xepay baisse automatiquement avec votre volume encaissé dans le mois en cours, et s'accompagne d'une part fixe par transaction : plus vous encaissez, plus votre taux baisse sur ce qui dépasse chaque palier — jamais rétroactivement sur ce qui est déjà encaissé. Elle est déduite automatiquement du montant transféré sur votre compte Stripe Connect, quel que soit le type de paiement (lien, abonnement ou facture) — vous n'avez rien à calculer ni à reverser vous-même. Les montants ci-dessous sont convertis dans la devise choisie dans le sélecteur de la vue Accueil. Les factures/abonnements facturés en EUR ne sont pas encore pris en compte dans ce volume (conversion à venir) — seuls vos paiements en USD, y compris tous vos liens de paiement quelle que soit leur devise d'origine, y comptent pour l'instant.</p>
        <div class="params-row-list mb-4">
          <div class="params-info-row"><span>Volume encaissé ce mois</span><strong id="p-commission-volume">—</strong></div>
          <div class="params-info-row"><span>Votre taux actuel</span><strong id="p-commission-rate">—</strong></div>
        </div>
        <div class="commission-bar-wrap" id="p-commission-stairs">
          ${viewLoadingHtml()}
        </div>
        <div class="commission-legend">
          <i class="fa-solid fa-circle-info"></i>
          <span>Comme une tranche d'impôt : chaque palier ne s'applique qu'au montant encaissé <strong>au-dessus</strong> de son seuil — jamais à la totalité de votre volume, et jamais rétroactivement sur ce que vous avez déjà encaissé plus tôt dans le mois. Le palier se réinitialise au 1er de chaque mois.</span>
        </div>
      </div>
      <aside class="commission-stripe-fees">
        ${commissionStripeFeesAsideHtml()}
      </aside>
    </div>
  `;
}

// Les seuils renvoyés par /me/commission (tiers) sont en USD (voir
// backend/services/commission_service.py) - convertis ici uniquement pour
// l'affichage, dans la devise choisie dans le sélecteur de la vue Accueil
// (core/currency.js) ; la logique de palier côté backend reste en USD,
// seul ce libellé change.
function formatAmountUsd(usdValue) {
  const currency = getCurrency();
  return formatMoney(usdValue * getRate("USD", currency), currency);
}

// Même correctif que mountCommissionData() (Math.round arrondissait
// 2,5% -> 3% et 1,5% -> 2%, deux des quatre paliers du barème actuel -
// voir backend/services/commission_service.py) - manquait encore dans
// la visualisation des paliers (ex-commissionStairsHtml, devenue
// commissionProgressBarHtml plus bas), qui affichait donc les mêmes
// taux faux pour les paliers 2 et 4 malgré ce correctif posé ailleurs
// (retour explicite du 2026-12-22).
function formatRatePct(rate) {
  return (rate * 100).toLocaleString("fr-FR", { maximumFractionDigits: 2 });
}

// Visualisation en barre UNIQUE (pas de cartes/segments séparés par des
// espaces) du barème renvoyé par /me/commission (tiers) - 3e retour
// explicite du 2026-12-22, qui corrige 2 erreurs de la version
// précédente :
// - Segments à largeur ÉGALE (flex:1 chacun) - "des segments égaux",
//   PAS 10/20/30/40 (ces 4 nombres ne décrivent QUE l'opacité de la
//   couleur Xepay de chaque segment, jamais sa largeur).
// - Le crochet au-dessus de chaque segment est une vraie accolade
//   (pointe au CENTRE, comme "{"), pas des pattes aux 2 extrémités
//   (qui donnaient un "[", pas demandé). Dessiné en SVG (viewBox
//   étiré sur 100% de la largeur, preserveAspectRatio="none") plutôt
//   qu'en CSS bordures : fiable quelle que soit la largeur réelle du
//   segment, un triangle CSS pur n'aurait pas pu s'étirer pareil.
// 4e retour (2026-12-22) : accolade renversée (pointe vers le HAUT,
// vers le taux juste au-dessus, au lieu de vers le bas) - path
// retourné verticalement (y=2 <-> y=9). Et ses 2 extrémités touchent
// maintenant exactement 0 et 100 du viewBox (plus d'inset à 2/98,
// largeur CSS passée de 90% à 100%) pour que la limite de chaque
// segment tombe pile avec le bout de son accolade, pas en retrait.
// Jamais dupliqué en dur : SEGMENT_OPACITY_PCT suppose exactement 4
// paliers dans cet ordre (3%/2,5%/2%/1,5%, voir backend/services/
// commission_service.py) - si leur nombre changeait, ce tableau
// redeviendrait faux (pas de calcul dynamique possible à partir du
// taux seul, qui ne porte aucune notion d'opacité).
const SEGMENT_OPACITY_PCT = [20, 40, 60, 80];

function commissionProgressBarHtml(tiers, currentRate, volumeUsd) {
  if (!tiers || !tiers.length) return `<p class="text-muted">Indisponible</p>`;
  const currentIndex = tiers.findIndex((t) => t.rate === currentRate);
  const next = tiers[currentIndex + 1];

  const opacityOf = (i) => (SEGMENT_OPACITY_PCT[i] ?? 25) / 100;

  // Arcs aux 2 extrémités - 2 mini-SVG À PART (PAS
  // preserveAspectRatio="none", pas étirés) plutôt qu'un coin CSS
  // (border-radius) - sa géométrie est ambiguë à déduire sans rendu
  // réel, d'où l'arc mal placé des versions précédentes.
  // 4e retour (2026-12-22) : sens de courbure (sweep-flag) à nouveau
  // inversé, en gardant les mêmes points de départ/arrivée (et donc
  // la même position entre le crochet et la barre, voir
  // .commission-bar2-bracket-cap, bottom: -3px, inchangée) - seul le
  // côté vers lequel chaque arc bombe change.
  const bracketSvg = `
    <div class="commission-bar2-bracket-wrap">
      <svg class="commission-bar2-bracket" viewBox="0 0 100 10" preserveAspectRatio="none">
        <path d="M0,9 L44,9 L50,2 L56,9 L100,9" />
      </svg>
      <svg class="commission-bar2-bracket-cap commission-bar2-bracket-cap--left" viewBox="0 0 6 6">
        <path d="M0,0 A6,6 0 0,0 6,6" />
      </svg>
      <svg class="commission-bar2-bracket-cap commission-bar2-bracket-cap--right" viewBox="0 0 6 6">
        <path d="M6,0 A6,6 0 0,1 0,6" />
      </svg>
    </div>
  `;

  const segments = tiers.map((t, i) => {
    const isCurrent = i === currentIndex;
    return `
      <div class="commission-bar2-segment">
        <div class="commission-bar2-label${isCurrent ? " is-current" : ""}">
          ${formatRatePct(t.rate)}%
          ${isCurrent ? '<span class="commission-step-badge">Vous êtes ici</span>' : ""}
        </div>
        ${bracketSvg}
      </div>
    `;
  }).join("");

  const track = tiers.map((t, i) => `<div class="commission-bar2-fill" style="background: rgba(180, 83, 9, ${opacityOf(i)});"></div>`).join("");

  const rangeLabels = tiers.map((t, i) => {
    const n = tiers[i + 1];
    const rangeLabel = n ? `${formatAmountUsd(t.from)} – ${formatAmountUsd(n.from)}` : `${formatAmountUsd(t.from)}+`;
    return `<div class="commission-bar2-range${i === currentIndex ? " is-current" : ""}">${rangeLabel}</div>`;
  }).join("");

  const caption = next
    ? `Encore ${formatAmountUsd(Math.max(0, next.from - volumeUsd))} avant de passer à ${formatRatePct(next.rate)}%`
    : "Palier le plus bas déjà atteint ce mois-ci";

  return `
    <div class="commission-bar2-brackets-row">${segments}</div>
    <div class="commission-bar2-track">${track}</div>
    <div class="commission-bar2-ranges-row">${rangeLabels}</div>
    <div class="commission-bar-caption">${caption}</div>
  `;
}

async function mountCommissionData() {
  try {
    const res = await apiFetch("/me/commission");
    const commission = await res.json();
    document.getElementById("p-commission-volume").innerText = formatAmountUsd(commission.volume_this_month);
    // formatRatePct (voir plus haut) : Math.round arrondissait 2,5% a 3%
    // et 1,5% a 2%, deux des quatre paliers s'affichaient faux.
    const ratePct = formatRatePct(commission.current_rate);
    // Part fixe affichee a cote du taux : elle s'ajoute a CHAQUE
    // transaction, quel que soit le palier (voir FIXED_FEE_CENTS,
    // backend/services/commission_service.py).
    const fixed = (commission.fixed_fee_cents ?? 0) / 100;
    document.getElementById("p-commission-rate").innerText =
      fixed > 0 ? `${ratePct} % + ${fixed.toFixed(2)} $` : `${ratePct} %`;
    document.getElementById("p-commission-stairs").innerHTML = commissionProgressBarHtml(commission.tiers, commission.current_rate, commission.volume_this_month);
  } catch (err) {
    console.error("Erreur chargement commission:", err);
  }
}

function mountCommission() {
  mountCommissionData();
}

// --- Detail : Sessions actives ---
// Zone dangereuse (suppression du compte) : déplacée dans l'onglet
// Informations du compte de Compte Stripe Connect (stripeTabContentHtml),
// plus de vue/tuile dédiée - supprimerCompte reste la même fonction,
// juste appelée depuis mountStripe désormais.
async function supprimerCompte() {
  if (!confirm("Voulez-vous vraiment supprimer votre compte ?")) return;
  try {
    const response = await apiFetch("/delete-account", { method: "DELETE" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Erreur suppression");
    showToast("Compte supprimé avec succès");
    clearSession();
    window.location.href = "/login";
  } catch (error) {
    showToast(error.message, "error");
  }
}

// --- Detail : Équipe et sécurité ---
const TEAM_ROLES = ["admin", "manager", "membre", "lecteur"];
const TEAM_ROLE_LABELS = { owner: "Propriétaire", admin: "Admin", manager: "Manager", membre: "Membre", lecteur: "Lecteur" };

const TEAM_INVITE_MODAL_HTML = `
<div class="modal fade" id="paramsInviteModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog modal-dialog-centered modal-sm">
    <div class="modal-content">
      <div class="modal-body p-3">
        <h6 class="fw-bold text-dark mb-3">Inviter un membre</h6>
        <input type="email" id="p-invite-email" class="form-control form-control-sm mb-2" placeholder="email@entreprise.com">
        <select id="p-invite-role" class="form-select form-select-sm mb-3">
          <option value="admin">Admin</option>
          <option value="manager" selected>Manager</option>
          <option value="membre">Membre</option>
          <option value="lecteur">Lecteur</option>
        </select>
        <div class="d-flex justify-content-end gap-2 pt-2 border-top">
          <button type="button" class="btn btn-light btn-sm fw-bold px-3 py-1" style="font-size: 0.8rem; border-radius: 6px;" data-bs-dismiss="modal">Annuler</button>
          <button type="button" class="btn btn-dark btn-sm fw-bold px-3 py-1" style="font-size: 0.8rem; border-radius: 6px;" id="p-invite-send-btn">Envoyer l'invitation</button>
        </div>
      </div>
    </div>
  </div>
</div>
`;

// Colonnes cliquables (même pattern que Paramètres de notifications/
// Entreprise/Compte Stripe Connect) : Équipe (invitation, tableau des
// membres, KPI) et Historique de sécurité (statut 2FA/clés/sessions +
// journal des événements). Les 2 panneaux restent dans le DOM
// (display:none) pour ne jamais perdre l'état d'un onglet à l'autre.
const EQUIPE_TABS = [
  { key: "equipe", label: "Équipe" },
  { key: "historique", label: "Historique de sécurité" },
];

function equipeTemplate() {
  return `
    ${detailHeader("Équipe et sécurité")}
    <div class="notif-layout">
      <div class="notif-tabs" id="p-equipe-tabs">
        ${EQUIPE_TABS.map((t, i) => `<button type="button" class="notif-tab${i === 0 ? " notif-tab--active" : ""}" data-equipe-tab="${t.key}">${t.label}</button>`).join("")}
      </div>
      <div class="notif-event-list">
        <div data-equipe-panel="equipe">
          <div class="params-subsection-header">
            <h6 class="params-subsection-title mb-0">Membres de l'équipe</h6>
            <div class="d-flex align-items-center gap-2">
              <select id="p-team-workspace-switcher" class="form-select form-select-sm" style="width:auto;" aria-label="Changer de workspace"></select>
              <button type="button" id="p-team-invite-btn" class="create-client-btn">+ Inviter un membre</button>
            </div>
          </div>
          <p class="params-subsection-sub">Les personnes ayant accès à votre espace Xepay et leur rôle.</p>
          <div id="p-team-body">${viewLoadingHtml()}</div>
        </div>
        <div data-equipe-panel="historique" style="display:none;">
          <h6 class="params-subsection-title">Sécurité du compte</h6>
          <p class="params-subsection-sub">Aperçu des protections actives sur votre compte.</p>
          <div class="params-row-list mb-5">
            <div class="params-info-row">
              <span>Authentification à deux facteurs</span>
              <div class="params-row-right"><strong id="p-sec-2fa-status">—</strong><button type="button" class="params-edit-btn params-tooltip-btn" data-tooltip="${SECURITY_FOCUS_MESSAGES["2fa"]}" id="p-sec-nav-2fa">Gérer</button></div>
            </div>
            <div class="params-info-row">
              <span>Clés d'accès (WebAuthn)</span>
              <div class="params-row-right"><strong id="p-sec-passkeys-count">—</strong><button type="button" class="params-edit-btn params-tooltip-btn" data-tooltip="${SECURITY_FOCUS_MESSAGES["passkeys"]}" id="p-sec-nav-passkeys">Gérer</button></div>
            </div>
            <div class="params-info-row">
              <span>Sessions actives</span>
              <div class="params-row-right"><strong id="p-sec-sessions-count">—</strong><button type="button" class="params-edit-btn params-tooltip-btn" data-tooltip="${SECURITY_FOCUS_MESSAGES["sessions"]}" id="p-sec-nav-sessions">Gérer</button></div>
            </div>
          </div>

          <h6 class="params-subsection-title">Journal d'activité</h6>
          <p class="params-subsection-sub">Activité de ce workspace : connexions, mot de passe, 2FA, clés d'accès, compte Google et actions d'équipe de tous ses membres.</p>
          <div id="p-security-history-body">${viewLoadingHtml()}</div>
        </div>
      </div>
    </div>
  `;
}


function teamMemberRowHtml(u) {
  const roleLabel = TEAM_ROLE_LABELS[u.role] || u.role;
  const statusLabel = u.status === "suspended" ? "Suspendu" : "Actif";
  const menu = u.role === "owner"
    ? ""
    : `
      <div class="row-menu" data-user-id="${u.id}">
        <button type="button" class="row-menu-trigger" aria-label="Actions" aria-haspopup="true">•••</button>
        <div class="row-menu-dropdown">
          <button type="button" class="row-menu-item" data-team-action="role">Changer le rôle</button>
          <button type="button" class="row-menu-item" data-team-action="toggle">${u.status === "suspended" ? "Réactiver" : "Suspendre"}</button>
          <button type="button" class="row-menu-item row-menu-item-danger" data-team-action="delete">Supprimer</button>
        </div>
      </div>`;
  return `
    <tr>
      <td>${u.name}</td>
      <td>${u.email}</td>
      <td>${roleLabel}</td>
      <td>${statusLabel}</td>
      <td>${formatSessionTime(u.last)}</td>
      <td class="text-end">${menu}</td>
    </tr>
  `;
}

function teamInviteRowHtml(inv) {
  return `<tr><td>${inv.email}</td><td>${TEAM_ROLE_LABELS[inv.role] || inv.role}</td><td>${inv.days_remaining} j</td></tr>`;
}

// KPI cliquables (même .commerce-kpi que le reste de l'app, voir
// parametres.css) : "Membres actifs"/"Administrateurs" filtrent le tableau
// des membres, "Invitations en attente" fait défiler jusqu'à la table des
// invitations (ce n'est pas un attribut d'une ligne membre, rien à
// filtrer). Re-cliquer le filtre actif le désactive (retour à "Tous").
function teamKpiHtml(users, invites, activeFilter) {
  const kpis = [
    { filter: "active", label: "Membres actifs", count: users.filter((u) => u.status !== "suspended").length },
    { filter: "invites", label: "Invitations en attente", count: invites.length },
    { filter: "admin", label: "Administrateurs", count: users.filter((u) => u.role === "admin" || u.role === "owner").length },
  ];
  return `
    <div class="commerce-kpi-filters">
      ${kpis.map((k) => `
        <button type="button" class="commerce-kpi${k.filter === activeFilter ? " active" : ""}" data-team-filter="${k.filter}">
          <span class="commerce-kpi-label">${k.label}</span>
          <strong class="commerce-kpi-value">${k.count}</strong>
        </button>
      `).join("")}
    </div>
  `;
}

function filterTeamUsers(users, activeFilter) {
  if (activeFilter === "active") return users.filter((u) => u.status !== "suspended");
  if (activeFilter === "admin") return users.filter((u) => u.role === "admin" || u.role === "owner");
  return users;
}

function teamContentHtml(users, invites, activeFilter, membersPage, invitesPage) {
  const filtered = filterTeamUsers(users, activeFilter);
  return `
    ${teamKpiHtml(users, invites, activeFilter)}
    <div class="params-table-well">
      <div class="table-wrap params-table-scroll">
        <table class="table params-mini-table">
          <thead><tr><th>Nom</th><th>Email</th><th>Rôle</th><th>Statut</th><th>Dernière connexion</th><th></th></tr></thead>
          <tbody>${filtered.length ? paramsPageSlice(filtered, membersPage).map(teamMemberRowHtml).join("") : `<tr><td colspan="6" class="text-muted">Aucun membre pour ce filtre.</td></tr>`}</tbody>
        </table>
      </div>
    </div>
    ${paramsPaginationHtml("p-team-members", membersPage, filtered.length)}
    ${invites.length ? `
      <h6 class="params-subsection-title mt-5" id="p-team-invites-anchor">Invitations en attente</h6>
      <p class="params-subsection-sub">Invitations envoyées, pas encore acceptées.</p>
      <div class="params-table-well">
        <div class="table-wrap params-table-scroll">
          <table class="table params-mini-table">
            <thead><tr><th>Email</th><th>Rôle</th><th>Expire dans</th></tr></thead>
            <tbody>${paramsPageSlice(invites, invitesPage).map(teamInviteRowHtml).join("")}</tbody>
          </table>
        </div>
      </div>
      ${paramsPaginationHtml("p-team-invites", invitesPage, invites.length)}
    ` : ""}
  `;
}

let teamUsers = [];
let teamInvites = [];
let teamActiveFilter = null;
let teamMembersPage = 1;
let teamInvitesPage = 1;

// Sélecteur de workspace (Équipe) - même logique que multiUsers.js :
// liste les workspaces dont on est membre, présélectionne celui déjà
// mémorisé (repli sur son propre workspace sinon), et un changement
// recharge la liste des membres pour le workspace nouvellement actif.
async function loadTeamWorkspaces() {
  const select = document.getElementById("p-team-workspace-switcher");
  if (!select) return;
  try {
    const res = await apiFetch("/workspaces/me");
    const workspaces = await res.json();
    if (!res.ok || !Array.isArray(workspaces)) return;
    select.innerHTML = workspaces.map((w) => `<option value="${w.id}">${w.name}</option>`).join("");
    const saved = getWorkspaceId();
    if (saved && workspaces.some((w) => String(w.id) === saved)) {
      select.value = saved;
    } else if (workspaces.length) {
      const ownWorkspace = workspaces.find((w) => w.role === "owner") || workspaces[0];
      select.value = ownWorkspace.id;
      setWorkspaceId(ownWorkspace.id);
    }
  } catch (err) {
    console.error("Erreur chargement workspaces:", err);
  }
}

async function switchTeamWorkspace(workspaceId, workspaceName) {
  // Petit modal de chargement affiché IMMÉDIATEMENT au clic (même principe
  // que le "Changement de compte" de Stripe), masqué seulement une fois la
  // nouvelle vue Dashboard réellement montée (await navigate(), voir
  // core/router.js) - jamais sur un simple timer, pour ne jamais le cacher
  // avant que le nouveau contexte soit prêt.
  showWorkspaceSwitchOverlay(workspaceName);
  try {
    setWorkspaceId(workspaceId);
    // Journalise l'accès à CE workspace (Journal d'activité) - la connexion
    // elle-même ne porte jamais ce workspace précis (voir
    // resolve_log_workspace_id côté backend), donc sans cet appel explicite
    // le propriétaire ne pourrait jamais répondre à "qui a accédé à mon
    // workspace, et quand ?". Best-effort : n'empêche jamais la bascule.
    apiFetch("/security/log-workspace-access", { method: "POST" }).catch(() => {});
    // Redirige vers le Dashboard du nouveau workspace (demande du
    // 2026-11-22, plutôt que de rester sur Équipe) : navigate() remet
    // aussi l'URL en cohérence avec le workspace actif - le routeur
    // resynchronise workspace_id depuis le segment d'URL à chaque
    // navigation (voir app.js, onRouteChange) - si seul le localStorage
    // change, un simple rafraîchissement ou un clic sidebar annule
    // silencieusement le changement en revenant à l'ancien workspace_id
    // toujours présent dans l'URL.
    await navigate(`/dash/workspace/${encodeURIComponent(workspaceId)}/`, { replace: true });
  } finally {
    hideWorkspaceSwitchOverlay();
  }
}

async function loadTeam() {
  const body = document.getElementById("p-team-body");
  try {
    const res = await apiFetch("/users");
    if (res.status === 403) {
      body.innerHTML = `<p class="text-muted">Accès à l'équipe non autorisé.</p>`;
      return;
    }
    if (!res.ok) throw new Error("Erreur");
    teamUsers = await res.json();
    teamInvites = [];
    try {
      const invRes = await apiFetch("/invites");
      if (invRes.ok) teamInvites = await invRes.json();
    } catch (e) {}
    teamActiveFilter = null;
    teamMembersPage = 1;
    teamInvitesPage = 1;
    renderTeamContent();
  } catch (err) {
    body.innerHTML = `<p class="text-muted">Erreur de chargement.</p>`;
  }
}

function renderTeamContent() {
  const body = document.getElementById("p-team-body");
  if (body) body.innerHTML = teamContentHtml(teamUsers, teamInvites, teamActiveFilter, teamMembersPage, teamInvitesPage);
}

async function changeTeamMemberRole(u) {
  const current = TEAM_ROLES.includes(u.role) ? u.role : "membre";
  const next = TEAM_ROLES[(TEAM_ROLES.indexOf(current) + 1) % TEAM_ROLES.length];
  try {
    const res = await apiFetch(`/users/${u.id}/role`, { method: "PUT", body: { role: next } });
    if (!res.ok) throw new Error("Erreur");
    showToast(`Rôle mis à jour : ${TEAM_ROLE_LABELS[next]}`);
    loadTeam();
  } catch (err) {
    showToast("Impossible de modifier ce rôle", "error");
  }
}

async function toggleTeamMember(u) {
  try {
    const res = await apiFetch(`/users/${u.id}/toggle`, { method: "POST" });
    if (!res.ok) throw new Error("Erreur");
    loadTeam();
  } catch (err) {
    showToast("Impossible de modifier ce statut", "error");
  }
}

async function deleteTeamMember(u) {
  if (!confirm(`Supprimer ${u.name} de l'équipe ?`)) return;
  try {
    const res = await apiFetch(`/users/${u.id}`, { method: "DELETE" });
    if (!res.ok) throw new Error("Erreur");
    showToast("Membre supprimé");
    loadTeam();
  } catch (err) {
    showToast("Impossible de supprimer ce membre", "error");
  }
}

async function sendTeamInvite() {
  const email = document.getElementById("p-invite-email").value.trim();
  const role = document.getElementById("p-invite-role").value;
  if (!email) return;
  const btn = document.getElementById("p-invite-send-btn");
  btn.disabled = true;
  try {
    const res = await apiFetch("/invites", { method: "POST", body: { email, role } });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Erreur");
    showToast("Invitation envoyée");
    bootstrap.Modal.getInstance(document.getElementById("paramsInviteModal"))?.hide();
    document.getElementById("p-invite-email").value = "";
    loadTeam();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
}

async function loadAccountSecuritySummary() {
  try {
    const res = await apiFetch("/profile");
    const data = await res.json();
    document.getElementById("p-sec-2fa-status").innerText = data.two_factor_enabled ? "Activée" : "Désactivée";
  } catch (err) {}
  try {
    const res = await apiFetch("/sessions");
    const list = await res.json();
    document.getElementById("p-sec-sessions-count").innerText = res.ok ? `${list.length} active${list.length > 1 ? "s" : ""}` : "—";
  } catch (err) {}
  try {
    const res = await apiFetch("/passkeys");
    const list = await res.json();
    document.getElementById("p-sec-passkeys-count").innerText = res.ok ? `${list.length}` : "—";
  } catch (err) {}
}

function securityEventRowHtml(e) {
  return `<tr><td>${e.description}</td><td>${e.actor_email || "—"}</td><td>${e.ip || "—"}</td><td>${formatSessionTime(e.created_at)}</td></tr>`;
}

let securityEventsList = [];
let securityHistoryPage = 1;

function renderSecurityHistoryTable() {
  const body = document.getElementById("p-security-history-body");
  if (!body) return;
  body.innerHTML = securityEventsList.length
    ? `
      <div class="params-table-well">
        <div class="table-wrap params-table-scroll">
          <table class="table params-mini-table">
            <thead><tr><th>Événement</th><th>Auteur</th><th>Adresse IP</th><th>Date</th></tr></thead>
            <tbody>${paramsPageSlice(securityEventsList, securityHistoryPage).map(securityEventRowHtml).join("")}</tbody>
          </table>
        </div>
      </div>
      ${paramsPaginationHtml("p-security-history", securityHistoryPage, securityEventsList.length)}
    `
    : `<p class="text-muted">Aucun événement enregistré pour le moment.</p>`;
}

async function loadSecurityHistory() {
  const body = document.getElementById("p-security-history-body");
  try {
    const res = await apiFetch("/security/events");
    if (!res.ok) throw new Error("Erreur");
    securityEventsList = await res.json();
    securityHistoryPage = 1;
    renderSecurityHistoryTable();
  } catch (err) {
    body.innerHTML = `<p class="text-muted">Erreur de chargement.</p>`;
  }
}

function mountEquipe(on) {
  document.body.insertAdjacentHTML("beforeend", TEAM_INVITE_MODAL_HTML);

  on(document.getElementById("p-equipe-tabs"), "click", (e) => {
    const tabBtn = e.target.closest("[data-equipe-tab]");
    if (!tabBtn) return;
    document.querySelectorAll("[data-equipe-tab]").forEach((b) => b.classList.toggle("notif-tab--active", b === tabBtn));
    document.querySelectorAll("[data-equipe-panel]").forEach((p) => { p.style.display = p.dataset.equipePanel === tabBtn.dataset.equipeTab ? "" : "none"; });
  });

  on(document.getElementById("p-team-invite-btn"), "click", () => {
    bootstrap.Modal.getOrCreateInstance(document.getElementById("paramsInviteModal")).show();
  });
  on(document.getElementById("p-invite-send-btn"), "click", sendTeamInvite);
  on(document.getElementById("p-team-workspace-switcher"), "change", (e) => {
    const name = e.target.options[e.target.selectedIndex]?.textContent || "";
    switchTeamWorkspace(e.target.value, name);
  });

  on(document.getElementById("p-team-body"), "click", (e) => {
    const kpiBtn = e.target.closest("[data-team-filter]");
    if (kpiBtn) {
      const filter = kpiBtn.dataset.teamFilter;
      if (filter === "invites") {
        const anchor = document.getElementById("p-team-invites-anchor");
        if (anchor) anchor.scrollIntoView({ behavior: "smooth", block: "start" });
        else showToast("Aucune invitation en attente");
        return;
      }
      teamActiveFilter = teamActiveFilter === filter ? null : filter;
      teamMembersPage = 1;
      renderTeamContent();
      return;
    }
    const pageWrap = e.target.closest("[data-pagination-prefix]");
    if (pageWrap) {
      const pageBtn = e.target.closest("[data-page-action]");
      if (!pageBtn) return;
      const dir = pageBtn.dataset.pageAction === "prev" ? -1 : 1;
      if (pageWrap.dataset.paginationPrefix === "p-team-members") teamMembersPage += dir;
      else if (pageWrap.dataset.paginationPrefix === "p-team-invites") teamInvitesPage += dir;
      renderTeamContent();
      return;
    }
    const trigger = e.target.closest(".row-menu-trigger");
    if (trigger) {
      toggleParamsRowMenu(trigger);
      return;
    }
    const actionBtn = e.target.closest("[data-team-action]");
    if (!actionBtn) return;
    const userId = actionBtn.closest(".row-menu").dataset.userId;
    const u = teamUsers.find((x) => x.id === userId);
    closeParamsRowMenu();
    if (!u) return;
    if (actionBtn.dataset.teamAction === "role") changeTeamMemberRole(u);
    else if (actionBtn.dataset.teamAction === "toggle") toggleTeamMember(u);
    else if (actionBtn.dataset.teamAction === "delete") deleteTeamMember(u);
  });

  on(document.getElementById("p-sec-nav-2fa"), "click", () => navigateToSection("authentification", "2fa"));
  on(document.getElementById("p-sec-nav-passkeys"), "click", () => navigateToSection("authentification", "passkeys"));
  on(document.getElementById("p-sec-nav-sessions"), "click", () => navigateToSection("informations-personnelles", "sessions"));

  wireParamsPagination(on, document.getElementById("p-security-history-body"), "p-security-history", () => securityHistoryPage, (p) => { securityHistoryPage = p; }, renderSecurityHistoryTable);

  loadTeamWorkspaces();
  loadTeam();
  loadAccountSecuritySummary();
  loadSecurityHistory();

  return () => {
    const modalEl = document.getElementById("paramsInviteModal");
    const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
    if (instance) {
      instance.hide();
      instance.dispose();
      document.body.classList.remove("modal-open");
      document.body.style.removeProperty("overflow");
      document.body.style.removeProperty("padding-right");
      document.querySelectorAll(".modal-backdrop").forEach((el) => el.remove());
    }
    modalEl?.remove();
  };
}

// --- Detail : Entreprise ---
// Un seul bloc (plus de colonnes "Informations du compte"/"État du
// compte" - déplacées dans Compte Stripe Connect) : juste le widget
// Stripe account_management, chargé à la demande via "Se connecter".
// Le partenaire de formation de société est doola (confirmé le
// 2026-12-23 ; les mentions "Firstbase/Atlas" qui traînaient ici et dans
// tout le marketing dataient d'avant ce choix). L'intégration se fera
// par iFrame, pas par API - voir shared/llcStatus.js et
// shared/llcBanner.js, où le point de branchement est déjà réservé. Déplacé depuis retraitsTemplate le 2026-11-08 : la
// création de société est le préalable à tout (Stripe Connect, Verto,
// retraits), elle a donc plus sa place ici, avant la gestion des
// informations d'entreprise elle-même, qu'au milieu du detail "Retraits".
function entrepriseTemplate() {
  return `
    ${detailHeader("Entreprise")}

    <div id="p-notification-banner-container"></div>

    <div id="p-buildness-container"></div>

    <div id="p-buildness-correction-container"></div>

    <div class="params-subsection-header" style="margin-top: 32px;">
      <h6 class="params-subsection-title mb-0">Informations sur votre entreprise</h6>
      <button type="button" id="p-company-widget-btn" class="create-client-btn">Se connecter</button>
    </div>
    <p class="params-subsection-sub">Déjà une société ? Détails d'entreprise, représentant légal et documents, gérés directement via Stripe.</p>
    <div id="p-company-widget-container"></div>
  `;
}

// --- Buildness (LLC US + EIN via doola, voir backend/routes/buildness.py)
// - vit dans la tuile "Entreprise" (remplace les liens Firstbase/Atlas),
// même patron que Verto plus bas dans ce fichier pour le fond (modale
// Bootstrap insérée dans document.body, voir VERTO_ONBOARDING_MODAL_HTML)
// mais pas pour la forme : refonte du 2026-11-22, modèle "carte promo
// Stripe Atlas" - aucun champ de formulaire visible sur la page elle-
// même (voir buildnessCardHtml), le formulaire vit entièrement dans
// #paramsBuildnessWizardModal, ouvert uniquement au clic sur "Créer ma
// société". Carte STATIQUE depuis le 2026-11-24 (demande explicite) :
// cette vue ne sert QU'À lancer/relancer un dossier, jamais à en
// afficher l'avancement - voir spa/views/monEntreprise.js pour le
// suivi (statut, nom, État, EIN...), accessible depuis la sidebar. ---

const BUILDNESS_INFO_MODAL_HTML = `
<div class="modal fade" id="paramsBuildnessInfoModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog modal-dialog-centered">
    <div class="modal-content border-0 shadow-lg">
      <div class="modal-header border-0">
        <h5 class="modal-title fw-bold">Comment ça marche</h5>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fermer"></button>
      </div>
      <div class="modal-body">
        <ol class="params-promo-steps">
          <li>Renseignez le nom de votre LLC, l'État de formation souhaité et vos informations de fondateur.</li>
          <li>Xepay transmet votre dossier à <strong>doola</strong>, notre partenaire spécialisé dans la formation de sociétés américaines.</li>
          <li>doola constitue votre LLC et obtient votre EIN (identifiant fiscal fédéral) - généralement en quelques jours.</li>
          <li>Une fois l'EIN obtenu, vous pouvez finaliser l'activation de votre compte Stripe Connect.</li>
        </ol>
        <p class="params-subsection-sub" style="max-width:100%;">Le suivi se fait directement sur cette page, qui se met à jour automatiquement jusqu'à la fin du processus.</p>
      </div>
      <div class="modal-footer border-0">
        <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Fermer</button>
      </div>
    </div>
  </div>
</div>
`;

// "Demander une correction" (déplacé depuis spa/views/monEntreprise.js
// le 2026-11-27, demande explicite : ce mécanisme appartient à la page
// de GESTION de la société - Paramètres > Entreprise, point d'entrée
// pour lancer/relancer un dossier - pas à "Mon entreprise", qui ne sert
// QUE à consulter l'avancement, voir son commentaire d'en-tête) - doola
// n'expose aucun endpoint pour modifier une société déjà créée (vérifié
// dans leur doc API + Embedded SDK + spec OpenAPI) et n'a de relation
// directe qu'avec Xepay : ce formulaire ne fait qu'enregistrer la
// demande côté Xepay (POST /buildness/correction-request) et alerter un
// humain côté Xepay par email - JAMAIS une mise à jour automatique chez
// doola, d'où l'avertissement explicite dans le corps du modal.
const BUILDNESS_CORRECTION_MODAL_HTML = `
<div class="modal fade" id="buildnessCorrectionModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog modal-dialog-centered">
    <div class="modal-content">
      <div class="modal-header border-0">
        <h5 class="modal-title fw-bold">Demander une correction</h5>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fermer"></button>
      </div>
      <div class="modal-body px-4 pb-4">
        <p class="text-muted" style="font-size:13px;">doola n'a de relation directe qu'avec Xepay : votre demande nous est transmise, nous relayons ensuite la correction auprès d'eux - ce n'est pas une modification automatique.</p>
        <form id="p-buildness-correction-form">
          <div class="form-group">
            <label>Champ à corriger</label>
            <select id="p-buildness-correction-field" class="form-select" required>
              <option value="" disabled selected>Choisir un champ</option>
              <option value="Raison sociale">Raison sociale</option>
              <option value="Adresse commerciale">Adresse commerciale</option>
              <option value="Secteur d'activité">Secteur d'activité</option>
              <option value="Description de l'activité">Description de l'activité</option>
              <option value="Autre">Autre</option>
            </select>
          </div>
          <div class="form-group" id="p-buildness-correction-field-other-group" style="display:none;">
            <label>Précisez le champ</label>
            <input type="text" id="p-buildness-correction-field-other" class="form-control">
          </div>
          <div class="form-group">
            <label>Nouvelle valeur souhaitée</label>
            <input type="text" id="p-buildness-correction-value" class="form-control" required>
          </div>
          <div class="form-group">
            <label>Note (optionnel)</label>
            <textarea id="p-buildness-correction-note" class="form-control"></textarea>
          </div>
          <button type="submit" class="create-client-btn" id="p-buildness-correction-submit">Envoyer la demande</button>
        </form>
      </div>
    </div>
  </div>
</div>
`;

const BUILDNESS_CORRECTION_STATUS_LABELS = { pending: "En attente", resolved: "Résolue", rejected: "Refusée" };

function formatBuildnessCorrectionDate(value) {
  if (!value || isNaN(new Date(value))) return "—";
  return new Date(value).toLocaleDateString("fr-FR", { day: "2-digit", month: "short", year: "numeric" });
}

function buildnessCorrectionRowHtml(r) {
  const statusLabel = BUILDNESS_CORRECTION_STATUS_LABELS[r.status] || r.status;
  return `
    <div class="params-correction-row">
      <div class="fw-semibold" style="font-size:13px;">${r.field_label} → ${r.requested_value}</div>
      <div class="text-muted" style="font-size:12.5px;">${formatBuildnessCorrectionDate(r.created_at)} - ${statusLabel}</div>
    </div>
  `;
}

// Même disposition que la section "Informations sur votre entreprise"
// juste en dessous (titre + bouton sur la même ligne, voir
// .params-subsection-header) - corrigé le 2026-11-27 : pas de fond
// teinté (contrairement à la carte Buildness au-dessus, qui est le
// grand encart promo hero), cette section est une sous-section comme
// les autres de cette page.
function buildnessCorrectionSectionHtml(requests) {
  return `
    <div class="params-subsection-header" style="margin-top: 32px;">
      <h6 class="params-subsection-title mb-0">Demander une correction</h6>
      <button type="button" class="create-client-btn" id="p-buildness-open-correction">Demander une correction</button>
    </div>
    <p class="params-subsection-sub">Une info à corriger sur votre LLC (adresse, secteur, description...) ? doola n'a de relation directe qu'avec Xepay - votre demande nous est transmise, nous relayons ensuite la correction auprès d'eux.</p>
    ${requests && requests.length ? `<div>${requests.map(buildnessCorrectionRowHtml).join("")}</div>` : ""}
  `;
}

function buildnessWizardStateOptionsHtml() {
  return BUILDNESS_US_STATES.map(
    ([code, name]) => `<option value="${code}">${name} (${code})</option>`
  ).join("");
}

// Même composant que #paramsVertoOnboardingModal (voir plus bas dans ce
// fichier) : bande de marque fixe à gauche, contenu à droite qui change
// étape par étape - demandé explicitement le 2026-11-23. CSS dupliqué
// sous #paramsBuildnessWizardModal dans parametres.css (mêmes classes
// .p-verto-modal-*, même raison que pour .create-client-btn plus haut :
// éviter de dépendre d'un sélecteur scopé à l'ID du modal Verto).
const BUILDNESS_WIZARD_MODAL_HTML = `
<div class="modal fade" id="paramsBuildnessWizardModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog">
    <div class="modal-content border-0 shadow-lg">
      <div class="p-verto-modal-left">
        <div class="p-verto-modal-brands">
          <span class="p-verto-icon-badge"><img src="/favicon.svg" alt="Xepay" class="xepay-icon"></span>
          <span class="p-verto-icon-x">×</span>
          <span class="p-verto-icon-badge"><img src="/assets/doola-icon.png" alt="doola"></span>
        </div>
        <h5>Xepay &amp; doola</h5>
        <p>doola est notre partenaire spécialisé dans la formation de sociétés américaines (LLC) et l'obtention de l'EIN (identifiant fiscal fédéral) - nécessaire pour activer pleinement votre compte Stripe Connect. Tout le parcours se fait ici, dans Xepay : vous remplissez le formulaire, signez les documents et suivez l'avancement depuis cette page, sans créer de compte doola ni quitter la plateforme.</p>
        <p>Les informations ci-contre sont transmises à doola pour constituer votre société. Comptez généralement quelques jours ouvrés entre la soumission du dossier et l'obtention de l'EIN.</p>
        <div class="p-verto-modal-links">
          <a href="/politique-confidentialite" target="_blank" rel="noopener">Politique de confidentialité</a>
          <a href="/conditions-utilisation" target="_blank" rel="noopener">Conditions d'utilisation</a>
        </div>
      </div>
      <div class="p-verto-modal-right">
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fermer"></button>
        <div class="p-verto-modal-content">
        <h5 class="fw-bold text-dark mb-3">Créer ma société</h5>
        <form id="p-buildness-wizard-form">
          <div class="p-verto-field">
            <label>Nom de la LLC</label>
            <p class="p-verto-field-help">Le nom exact que vous souhaitez déposer auprès de l'État.</p>
            <input type="text" name="company_name" class="form-control" placeholder="Ex: Xepay Ventures LLC" required>
          </div>
          <div class="p-verto-field">
            <label>État de formation souhaité</label>
            <p class="p-verto-field-help">L'État américain où votre LLC sera enregistrée (ex: Delaware, Wyoming).</p>
            <select name="state" class="form-select" required>
              <option value="" disabled selected>Choisir un État</option>
              ${buildnessWizardStateOptionsHtml()}
            </select>
          </div>
          <div class="p-verto-field">
            <label>Prénom et nom du fondateur</label>
            <p class="p-verto-field-help">La personne qui dirige/possède la société - vérifiée par doola.</p>
            <div class="row g-2">
              <div class="col-6"><input type="text" name="first_name" class="form-control" placeholder="Prénom" required></div>
              <div class="col-6"><input type="text" name="last_name" class="form-control" placeholder="Nom" required></div>
            </div>
          </div>
          <div class="p-verto-field">
            <label>Email du fondateur</label>
            <p class="p-verto-field-help">Utilisé par doola pour le suivi de votre dossier.</p>
            <input type="email" name="email" class="form-control" required>
          </div>
          <div class="p-verto-field">
            <label>Téléphone du fondateur</label>
            <p class="p-verto-field-help">Format international (ex: +33612345678).</p>
            <input type="tel" name="phone" class="form-control" placeholder="+33612345678" required>
          </div>
          <div class="p-verto-field">
            <label>Pays de résidence du fondateur</label>
            <p class="p-verto-field-help">Votre pays de résidence actuel, pas l'État de formation de la LLC ci-dessus.</p>
            <select name="country" id="p-buildness-country-select" class="form-select" required>
              <option value="" disabled selected>Chargement...</option>
            </select>
          </div>
          <div class="p-verto-field">
            <label>Adresse du fondateur</label>
            <p class="p-verto-field-help">Votre adresse personnelle - utilisée par doola pour vous identifier comme responsable de la société.</p>
            <input type="text" name="address_line1" class="form-control mb-2" placeholder="Numéro et rue" required>
            <input type="text" name="address_line2" class="form-control mb-2" placeholder="Complément d'adresse (optionnel)">
            <div class="row g-2">
              <div class="col-6"><input type="text" name="address_city" class="form-control" placeholder="Ville" required></div>
              <div class="col-6"><input type="text" name="address_region" class="form-control" placeholder="Région / Province" required></div>
            </div>
            <input type="text" name="address_postal_code" class="form-control mt-2" placeholder="Code postal" required>
          </div>
          <div class="p-verto-field">
            <label>Secteur d'activité</label>
            <p class="p-verto-field-help">Celui qui décrit le mieux l'activité de votre société.</p>
            <select name="industry" id="p-buildness-industry-select" class="form-select" required>
              <option value="" disabled selected>Chargement...</option>
            </select>
          </div>
          <div class="p-verto-field">
            <label>Description de l'activité</label>
            <p class="p-verto-field-help">En quelques mots, 50 caractères maximum.</p>
            <input type="text" name="description" class="form-control" maxlength="50" required>
          </div>
        </form>
        </div>
        <div class="d-flex justify-content-end gap-2 mt-4">
          <button type="submit" form="p-buildness-wizard-form" id="p-buildness-submit-btn" class="create-client-btn">Lancer la création de ma LLC</button>
        </div>
      </div>
    </div>
  </div>
</div>
`;

// --- Carte promo (toujours visible, jamais de champ de formulaire) ---
// Carte STATIQUE, jamais de statut/suivi ici (retiré le 2026-11-24,
// demande explicite) : Paramètres > Entreprise est uniquement le point
// d'entrée pour LANCER/RELANCER un dossier, peu importe l'état d'un
// dossier précédent - le suivi vit exclusivement dans la vue "Mon
// entreprise" (spa/views/monEntreprise.js, accessible depuis la
// sidebar).
function buildnessCardHtml() {
  return `
    <div class="params-promo-card">
      <h3 class="params-promo-title">Créer votre entreprise aux États-Unis avec Xepay Buildness</h3>
      <p class="params-promo-sub">Pour encaisser vos paiements via Stripe Connect en toute légalité aux États-Unis, il vous faut une société américaine (LLC) et son EIN (identifiant fiscal fédéral délivré par l'IRS) - sans ça, Stripe limite ou bloque l'activation complète de votre compte. Xepay s'occupe de toute la constitution avec notre partenaire doola : choix de l'État, dépôt des statuts, obtention de l'EIN - sans démarche administrative ni déplacement de votre côté.</p>
      <div class="params-promo-actions">
        <button type="button" id="p-buildness-cta-btn" class="create-client-btn">Créer ma société (500 $)</button>
        <button type="button" id="p-buildness-info-btn" class="create-client-btn">En savoir plus</button>
      </div>
    </div>
  `;
}

function renderBuildnessSection() {
  const container = document.getElementById("p-buildness-container");
  if (!container) return;
  container.innerHTML = buildnessCardHtml();

  // Retour de Stripe après paiement (success_url de POST /buildness/checkout,
  // voir routes/buildness.py) - le crédit lui-même vient du webhook
  // (asynchrone, serveur-à-serveur), jamais de ce paramètre d'URL - voir
  // openBuildnessWizardAfterPayment ci-dessous pour la course possible
  // entre cette redirection (immédiate) et le webhook (peut arriver
  // quelques instants après).
  const params = new URLSearchParams(window.location.search);
  if (params.get("buildness_payment") === "success") {
    showToast("Paiement reçu - ouverture de votre dossier...", "success");
    openBuildnessWizardAfterPayment(container.querySelector("#p-buildness-cta-btn"));
  } else if (params.get("buildness_payment") === "cancelled") {
    showToast("Paiement annulé", "warning");
  }

  const ctaBtn = container.querySelector("#p-buildness-cta-btn");
  if (ctaBtn) ctaBtn.addEventListener("click", () => startBuildnessFlow(ctaBtn));
  const infoBtn = container.querySelector("#p-buildness-info-btn");
  if (infoBtn) {
    infoBtn.addEventListener("click", () => {
      bootstrap.Modal.getOrCreateInstance(document.getElementById("paramsBuildnessInfoModal")).show();
    });
  }
}

// Verrouille la largeur du bouton avant de remplacer son contenu par un
// simple cercle (corrigé le 2026-11-26 : sans ça, le bouton se
// rétrécissait au même instant, son innerHTML passant d'un texte à un
// cercle de 16px sur un .create-client-btn en width:fit-content par
// défaut). Cercle à 2px, couleur du site (#b45309) à 70% d'opacité -
// style posé en ligne pour surcharger les valeurs par défaut de
// .spinner-border (bootstrap). justify-content forcé à "center" (pas
// défini par .create-client-btn, qui s'aligne normalement à gauche pour
// du texte+icône) pour que le cercle seul soit centré dans le bouton,
// pas collé à son bord gauche.
function showButtonSpinner(btn) {
  if (!btn) return;
  btn.style.width = `${btn.offsetWidth}px`;
  btn.style.justifyContent = "center";
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true" style="border-width:2px; border-color:rgba(180,83,9,0.7); border-right-color:transparent;"></span>`;
}

function restoreButtonLabel(btn, originalLabel) {
  if (!btn) return;
  btn.disabled = false;
  btn.innerHTML = originalLabel;
  btn.style.width = "";
  btn.style.justifyContent = "";
}

// "Créer ma société" (demande du 2026-11-26, 500 USD dus avant toute
// formation - voir POST /buildness/checkout, /buildness/onboard) :
// vérifie d'abord si un paiement déjà effectué attend d'être utilisé
// (GET /buildness/credit-status, pur affichage - /buildness/onboard
// reste la seule vraie vérification côté serveur) - ouvre l'assistant
// directement si oui, sinon redirige vers le paiement Stripe.
async function startBuildnessFlow(triggerBtn) {
  const originalLabel = triggerBtn ? triggerBtn.innerHTML : null;
  showButtonSpinner(triggerBtn);
  try {
    const res = await apiFetch("/buildness/credit-status");
    const data = await res.json();
    if (res.ok && data.has_unused_credit) {
      // Restaure le bouton AVANT de passer la main - CORRIGÉ le
      // 2026-11-26 : openBuildnessWizard capture elle-même
      // triggerBtn.innerHTML comme "valeur d'origine" à restaurer plus
      // tard, mais à cet instant le bouton affiche encore CE spinner -
      // elle restaurait donc le spinner lui-même indéfiniment au lieu
      // du libellé du bouton.
      restoreButtonLabel(triggerBtn, originalLabel);
      openBuildnessWizard(triggerBtn);
      return;
    }
    const checkoutRes = await apiFetch("/buildness/checkout", { method: "POST" });
    const checkoutData = await checkoutRes.json();
    if (!checkoutRes.ok || !checkoutData.checkout_url) {
      throw new Error(checkoutData.detail || "Impossible de démarrer le paiement");
    }
    // Bouton figé au chargement indéfiniment au retour en arrière depuis
    // Stripe (signalé le 2026-11-26) : la navigation vers checkout_url
    // (autre origine) ne décharge pas vraiment cette page, elle la gèle -
    // le bouton "Retour" du navigateur la restaure donc depuis le
    // bfcache EXACTEMENT dans l'état figé au moment du départ (spinner
    // inclus), sans jamais ré-exécuter ce code. "pageshow" avec
    // persisted=true est l'évènement standard pour détecter cette
    // restauration et remettre le bouton dans son état normal.
    window.addEventListener(
      "pageshow",
      (event) => {
        if (event.persisted) restoreButtonLabel(triggerBtn, originalLabel);
      },
      { once: true }
    );
    window.location.href = checkoutData.checkout_url;
  } catch (err) {
    showToast(err.message || "Erreur lors de la vérification du paiement", "error");
    restoreButtonLabel(triggerBtn, originalLabel);
  }
}

// Ouvre directement l'assistant au retour de Stripe (demande du
// 2026-11-26 : le marchand doit arriver sur le modal de création dès
// que le paiement est fait, pas juste sur la carte avec un bouton à
// recliquer). Le webhook checkout.session.completed (serveur-à-serveur,
// voir routes/webhook/buildness_payment.py) peut arriver quelques
// instants APRÈS cette redirection navigateur (immédiate dès le
// paiement confirmé côté Stripe) - on retente /buildness/credit-status
// jusqu'à 5 fois (1s d'écart) avant d'ouvrir l'assistant quand même :
// le paiement est déjà confirmé par Stripe à ce stade (success_url
// n'est atteinte qu'après), /buildness/onboard refera de toute façon la
// vraie vérification au moment de soumettre.
async function openBuildnessWizardAfterPayment(triggerBtn, attempt = 0) {
  try {
    const res = await apiFetch("/buildness/credit-status");
    const data = await res.json();
    if (res.ok && data.has_unused_credit) {
      openBuildnessWizard(triggerBtn);
      return;
    }
  } catch (err) {
    // Ignoré - retenté ci-dessous comme un simple "pas encore disponible".
  }
  if (attempt < 5) {
    setTimeout(() => openBuildnessWizardAfterPayment(triggerBtn, attempt + 1), 1000);
  } else {
    openBuildnessWizard(triggerBtn);
  }
}

// --- Formulaire en une seule étape (modale Bootstrap, insérée dans
// document.body par mountEntreprise - voir VERTO_ONBOARDING_MODAL_HTML
// pour le même patron de bande de marque à gauche/contenu à droite).
// Simplifié le 2026-11-23 (était en 3 étapes avec barre de progression)
// : 5 champs au total ne justifiaient pas un stepper - tout tient sur un
// seul écran, avec défilement vertical de .p-verto-modal-right si
// nécessaire (overflow-y:auto déjà posé sur cette classe). La validation
// native du navigateur (attributs required + comportement par défaut du
// <form>) suffit avant soumission, plus besoin de la valider "étape par
// étape". submitBuildnessOnboard (plus bas) lit les mêmes champs nommés,
// logique métier inchangée. ---

// Pays/secteurs d'activité acceptés par doola (voir GET /buildness/
// countries, /buildness/naics-codes) - référentiels, jamais de texte
// libre côté UI (doola rejette toute valeur hors liste). Chargés une
// seule fois par session (pas à chaque ouverture du wizard) : ces listes
// ne changent pas en cours de session, inutile de les re-fetcher.
let buildnessCountriesCache = null;
let buildnessNaicsCache = null;

async function loadBuildnessReferenceOptions() {
  const countrySelect = document.getElementById("p-buildness-country-select");
  const industrySelect = document.getElementById("p-buildness-industry-select");

  if (!buildnessCountriesCache) {
    try {
      const res = await apiFetch("/buildness/countries");
      buildnessCountriesCache = res.ok ? await res.json() : [];
    } catch (err) {
      buildnessCountriesCache = [];
    }
  }
  if (countrySelect) {
    countrySelect.innerHTML = buildnessCountriesCache.length
      ? `<option value="" disabled selected>Choisir un pays</option>${buildnessCountriesCache.map((c) => `<option value="${c.code}">${c.name}</option>`).join("")}`
      : `<option value="" disabled selected>Indisponible, réessayez plus tard</option>`;
  }

  if (!buildnessNaicsCache) {
    try {
      const res = await apiFetch("/buildness/naics-codes");
      buildnessNaicsCache = res.ok ? await res.json() : [];
    } catch (err) {
      buildnessNaicsCache = [];
    }
  }
  if (industrySelect) {
    industrySelect.innerHTML = buildnessNaicsCache.length
      ? `<option value="" disabled selected>Choisir un secteur</option>${buildnessNaicsCache.map((n) => `<option value="${n.industry}">${n.industry}</option>`).join("")}`
      : `<option value="" disabled selected>Indisponible, réessayez plus tard</option>`;
  }
}

// triggerBtn (demandé le 2026-11-24) : petit cercle de chargement sur le
// bouton cliqué pendant que les référentiels (pays/secteurs) se
// chargent - la modale ne s'ouvre qu'une fois prête, plutôt que de
// l'afficher immédiatement avec des menus encore vides.
function openBuildnessWizard(triggerBtn) {
  const form = document.getElementById("p-buildness-wizard-form");
  if (form) form.reset();
  const submitBtn = document.getElementById("p-buildness-submit-btn");
  if (submitBtn) {
    submitBtn.disabled = false;
    submitBtn.textContent = "Lancer la création de ma LLC";
  }
  const originalLabel = triggerBtn ? triggerBtn.innerHTML : null;
  showButtonSpinner(triggerBtn);
  loadBuildnessReferenceOptions().finally(() => {
    restoreButtonLabel(triggerBtn, originalLabel);
    bootstrap.Modal.getOrCreateInstance(document.getElementById("paramsBuildnessWizardModal")).show();
  });
}

async function submitBuildnessOnboard(e) {
  e.preventDefault();
  const form = e.target;
  const btn = document.getElementById("p-buildness-submit-btn");
  const originalLabel = btn.innerHTML;
  showButtonSpinner(btn);

  const body = {
    company_name: form.company_name.value.trim(),
    state: form.state.value,
    first_name: form.first_name.value.trim(),
    last_name: form.last_name.value.trim(),
    email: form.email.value.trim(),
    phone: form.phone.value.trim(),
    country: form.country.value,
    address_line1: form.address_line1.value.trim(),
    address_line2: form.address_line2.value.trim() || null,
    address_city: form.address_city.value.trim(),
    address_region: form.address_region.value.trim(),
    address_postal_code: form.address_postal_code.value.trim(),
    industry: form.industry.value,
    description: form.description.value.trim(),
  };

  try {
    const res = await apiFetch("/buildness/onboard", { method: "POST", body });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Échec de la demande");
    // Pas de statut/suivi affiché ici (retiré le 2026-11-24) - le suivi
    // vit exclusivement dans "Mon entreprise".
    showToast("Demande envoyée - suivi disponible dans \"Mon entreprise\"", "success");
    const modalEl = document.getElementById("paramsBuildnessWizardModal");
    const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
    if (instance) instance.hide();
  } catch (err) {
    showToast(err.message || "Erreur lors de l'envoi", "error");
  } finally {
    restoreButtonLabel(btn, originalLabel);
  }
}

let companyWidgetLoaded = false;

async function loadCompanyWidget() {
  const btn = document.getElementById("p-company-widget-btn");
  const container = document.getElementById("p-company-widget-container");
  if (!btn || companyWidgetLoaded) return;
  btn.disabled = true;
  btn.innerText = "Connexion...";
  try {
    const res = await apiFetch("/stripe/account-session", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail === "Permission insuffisante" ? "Seul le propriétaire du compte peut modifier ces informations" : (data.detail || "Erreur Stripe"));
    const stripeConnect = window.StripeConnect.init({
      publishableKey: window.STRIPE_PUBLISHABLE_KEY,
      fetchClientSecret: () => Promise.resolve(data.client_secret),
      // Identité Xepay (2026-12-22, demande explicite, étendue à TOUS
      // les composants Stripe de l'app) - voir shared/stripeConnectAppearance.js.
      fonts: STRIPE_CONNECT_FONTS,
      appearance: STRIPE_CONNECT_APPEARANCE,
    });
    const component = stripeConnect.create("account-management");
    container.appendChild(component);
    btn.classList.add("d-none");
    companyWidgetLoaded = true;
  } catch (err) {
    showToast(err.message || "Impossible de charger les informations", "error");
    btn.disabled = false;
    btn.innerText = "Se connecter";
  }
}

let notificationBannerLoaded = false;

// Contrairement à loadCompanyWidget ci-dessus, ce bandeau se monte TOUT
// SEUL, sans bouton : il reste invisible tant qu'aucune action n'est
// attendue, et quand il y en a une (exigence de vérification,
// intervention de risque), le marchand doit la voir sans avoir à
// cliquer quoi que ce soit - il n'a aucun dashboard Stripe où la
// découvrir autrement (voir create_notification_banner_session).
async function loadNotificationBanner() {
  const container = document.getElementById("p-notification-banner-container");
  if (!container || notificationBannerLoaded) return;
  try {
    const res = await apiFetch("/stripe/notification-banner-session", { method: "POST" });
    const data = await res.json();
    if (!res.ok) return;
    const stripeConnect = window.StripeConnect.init({
      publishableKey: window.STRIPE_PUBLISHABLE_KEY,
      fetchClientSecret: () => Promise.resolve(data.client_secret),
      // Identité Xepay (2026-12-22, demande explicite, étendue à TOUS
      // les composants Stripe de l'app) - voir shared/stripeConnectAppearance.js.
      fonts: STRIPE_CONNECT_FONTS,
      appearance: STRIPE_CONNECT_APPEARANCE,
    });
    const component = stripeConnect.create("notification-banner");
    container.appendChild(component);
    notificationBannerLoaded = true;
  } catch (err) {
    // Silencieux : un bandeau d'alerte qui ne charge pas ne doit pas
    // produire une erreur visible par-dessus le reste de la page.
    console.warn("Bandeau de notifications Stripe indisponible :", err);
  }
}

function openBuildnessCorrectionModal() {
  const form = document.getElementById("p-buildness-correction-form");
  if (form) form.reset();
  const otherGroup = document.getElementById("p-buildness-correction-field-other-group");
  if (otherGroup) otherGroup.style.display = "none";
  bootstrap.Modal.getOrCreateInstance(document.getElementById("buildnessCorrectionModal")).show();
}

async function submitBuildnessCorrection(e) {
  e.preventDefault();
  const fieldSelect = document.getElementById("p-buildness-correction-field");
  const fieldOther = document.getElementById("p-buildness-correction-field-other");
  const fieldLabel = fieldSelect.value === "Autre" ? (fieldOther.value || "").trim() : fieldSelect.value;
  const requestedValue = document.getElementById("p-buildness-correction-value").value.trim();
  const note = document.getElementById("p-buildness-correction-note").value.trim();
  if (!fieldLabel || !requestedValue) return;

  const btn = document.getElementById("p-buildness-correction-submit");
  const originalHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>`;
  try {
    await createBuildnessCorrectionRequest(fieldLabel, requestedValue, note);
    showToast("Demande envoyée - nous la transmettrons à doola", "success");
    const modalEl = document.getElementById("buildnessCorrectionModal");
    const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
    if (instance) instance.hide();
    loadBuildnessCorrectionSection();
  } catch (err) {
    showToast(err.message || "Erreur lors de l'envoi", "error");
  } finally {
    btn.disabled = false;
    btn.innerHTML = originalHtml;
  }
}

function loadBuildnessCorrectionSection() {
  const el = document.getElementById("p-buildness-correction-container");
  if (!el) return;
  fetchBuildnessCorrectionRequests()
    .then((requests) => {
      el.innerHTML = buildnessCorrectionSectionHtml(requests);
      el.querySelector("#p-buildness-open-correction")?.addEventListener("click", openBuildnessCorrectionModal);
    })
    .catch((err) => console.warn("Echec recuperation demandes de correction Buildness :", err));
}

function mountEntreprise(on) {
  companyWidgetLoaded = false;
  on(document.getElementById("p-company-widget-btn"), "click", loadCompanyWidget);

  notificationBannerLoaded = false;
  loadNotificationBanner();

  document.body.insertAdjacentHTML("beforeend", BUILDNESS_INFO_MODAL_HTML);
  document.body.insertAdjacentHTML("beforeend", BUILDNESS_WIZARD_MODAL_HTML);
  document.body.insertAdjacentHTML("beforeend", BUILDNESS_CORRECTION_MODAL_HTML);

  // BUG PRÉ-EXISTANT (jamais présent dans aucune version antérieure de ce
  // fichier, confirmé par `git log -S` - trouvé le 2026-11-24 suite à un
  // signalement utilisateur) : submitBuildnessOnboard n'était jamais
  // câblée à l'événement "submit" du formulaire. Le bouton "Lancer la
  // création de ma LLC" déclenchait donc une soumission HTML native
  // (rechargement de page) au lieu d'un appel à /buildness/onboard -
  // aucune requête réseau, aucune erreur visible, "aucun résultat".
  on(document.getElementById("p-buildness-wizard-form"), "submit", submitBuildnessOnboard);

  on(document.getElementById("p-buildness-correction-field"), "change", (e) => {
    const otherGroup = document.getElementById("p-buildness-correction-field-other-group");
    if (otherGroup) otherGroup.style.display = e.target.value === "Autre" ? "" : "none";
  });
  on(document.getElementById("p-buildness-correction-form"), "submit", submitBuildnessCorrection);

  renderBuildnessSection();
  loadBuildnessCorrectionSection();

  return () => {
    for (const id of ["paramsBuildnessInfoModal", "paramsBuildnessWizardModal", "buildnessCorrectionModal"]) {
      const modalEl = document.getElementById(id);
      const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
      if (instance) {
        instance.hide();
        instance.dispose();
      }
      modalEl?.remove();
    }
    document.body.classList.remove("modal-open");
    document.body.style.removeProperty("overflow");
    document.body.style.removeProperty("padding-right");
    document.querySelectorAll(".modal-backdrop").forEach((el) => el.remove());
  };
}

// --- Shopify ("Xepay Sync", voir backend/routes/shopify.py) - encaisser
// les commandes Shopify via un lien de paiement Xepay plutôt que Shopify
// Payments (demande du 2026-11-24). Vue DÉDIÉE dans "Paramètres produit"
// (déplacée le 2026-11-24 : ce n'est pas une affaire de société/légal
// comme Buildness/Stripe Business, c'est un produit/une intégration -
// même bloc que "Retraits & comptes bancaires" ci-dessous) - vivait par
// erreur dans la vue "Entreprise" juste avant ce correctif. Même patron
// visuel que Buildness (.params-promo-card) : une carte qui affiche soit
// le formulaire de connexion (domaine *.myshopify.com), soit la boutique
// déjà connectée (GET /shopify/status) - jamais les deux à la fois.
const XEPAY_API_BASE_URL = "https://api.xepay.finance";
const SHOPIFY_DOMAIN_RE = /^[a-z0-9][a-z0-9-]*\.myshopify\.com$/;

function shopifyTemplate() {
  return `
    ${detailHeader("Shopify")}
    <p class="params-subsection-sub" style="max-width:100%;">Encaissez vos commandes Shopify avec un lien de paiement Xepay au lieu de Shopify Payments, avec mise à jour automatique du statut payé sur Shopify.</p>
    <div id="p-shopify-container"></div>
  `;
}

// PLUS de comparaison de scopes ici (SHOPIFY_EXPECTED_SCOPES vs
// status.scope) - SUPPRIMÉE le 2026-11-28, signalé par l'utilisateur
// sur une boutique VENANT D'ÊTRE connectée (donc le token le plus
// récent possible) qui affichait pourtant des scopes "manquants"
// inventés par cette comparaison, jamais par Shopify lui-même. Cause :
// status.scope (ShopifyShop.scope, la chaîne brute renvoyée par
// l'échange OAuth) a déjà été prouvée PEU FIABLE pour ce genre de
// comparaison côté SERVEUR le 2026-11-24 (voir routes/shopify.py,
// has_customers_scope/has_write_customers_scope retirées à cette
// date - "une boutique réelle avait read_orders/read_products
// fonctionnels alors que cette même chaîne ne les listait pas non
// plus") ; ce bloc frontend comparait encore cette même chaîne
// peu fiable sans avoir jamais été corrigé en même temps, 4 jours
// après. La SEULE source de vérité reste un VRAI appel Shopify au
// moment de l'action (ShopifyScopeError, levée UNIQUEMENT sur un
// vrai refus ACCESS_DENIED - voir shopify_customers/
// shopify_create_customer, routes/shopify.py) : plus aucune
// déduction a priori n'est affichée ici.
//
// Installer/rouvrir "Xepay Sync" depuis l'admin Shopify NE redemande
// JAMAIS les scopes à jour (voir handle_shopify_app_entry, backend/
// routes/shopify.py : une boutique déjà connectée saute directement sur
// la page "connecté", sans jamais repasser par /admin/oauth/authorize) -
// découvert le 2026-11-24 après plusieurs tentatives infructueuses. Le
// SEUL moyen de forcer une nouvelle demande de consentement (donc une
// nouvelle liste de scopes, si le Partner Dashboard en déclare de
// nouveaux) est de rappeler GET /shopify/install explicitement - ce
// bouton reste donc utile en soi, même sans diagnostic automatique
// pour savoir QUAND s'en servir.
function shopifyCardHtml(status) {
  if (status && status.connected) {
    // Le nom de la passerelle et le domaine ne sont JAMAIS interpolés ici :
    // manual_gateway_name est du texte libre saisi par le marchand, donc
    // posé via .textContent/.value après insertion (voir
    // renderShopifySection) plutôt que concaténé dans ce gabarit.
    return `
      <div class="params-promo-card">
        <h3 class="params-promo-title">Boutique Shopify connectée</h3>
        <p class="params-promo-sub">Xepay Sync encaisse les commandes de <strong id="p-shopify-domain-label"></strong> payées avec la méthode de paiement manuelle <strong id="p-shopify-gateway-label"></strong> et met à jour leur statut sur Shopify une fois réglées.</p>
        <p class="params-promo-sub" style="margin-top:8px;">En cas d'erreur de permission sur une action précise (clients, produits, commandes...), renouvelez les autorisations ci-dessous après les avoir ajoutées au Partner Dashboard.</p>
        <div class="params-promo-actions" style="gap:8px; align-items:center; flex-wrap:wrap; margin-top:8px;">
          <button type="button" id="p-shopify-reconnect-btn" class="create-client-btn" data-shop-domain="${status.shop_domain}">Renouveler les autorisations</button>
        </div>
      </div>

      <div class="params-promo-card" style="margin-top:16px;">
        <h3 class="params-promo-title">Méthode de paiement manuelle</h3>
        <p class="params-promo-sub">Nom de la méthode que vous avez créée dans votre admin Shopify (Paramètres &gt; Paiements &gt; Méthodes de paiement manuelles). Une commande n'est encaissée par Xepay que si le nom choisi au checkout contient ce texte - la casse n'a pas d'importance.</p>
        <p class="params-promo-sub" style="margin-top:8px;">Renseignez-le si votre méthode porte un autre nom que celui par défaut : sinon, ses commandes sont ignorées sans message d'erreur et vos clients n'ont aucun moyen de payer.</p>
        <div class="params-promo-actions" style="gap:8px; align-items:center; flex-wrap:wrap; margin-top:8px;">
          <input type="text" id="p-shopify-gateway-input" class="form-control" style="max-width:280px;" maxlength="100" placeholder="Xepay">
          <button type="button" id="p-shopify-gateway-save-btn" class="create-client-btn">Enregistrer</button>
        </div>
        <p class="params-promo-sub" id="p-shopify-gateway-hint" style="margin-top:8px;"></p>
      </div>

      <div class="params-promo-card" style="margin-top:16px;">
        <h3 class="params-promo-title">Déconnecter la boutique</h3>
        <p class="params-promo-sub">Xepay cesse immédiatement d'encaisser les commandes de cette boutique et retire ses webhooks côté Shopify. Les commandes et paiements déjà enregistrés sont conservés.</p>
        <p class="params-promo-sub" style="margin-top:8px;">Réversible : vous pourrez reconnecter la même boutique à tout moment depuis cette page.</p>
        <div class="params-promo-actions" style="margin-top:8px;">
          <button type="button" id="p-shopify-disconnect-btn" class="params-danger-btn">Déconnecter cette boutique</button>
        </div>
      </div>
    `;
  }
  return `
    <div class="params-promo-card">
      <h3 class="params-promo-title">Connecter une boutique Shopify</h3>
      <p class="params-promo-sub">Créez d'abord, dans votre admin Shopify (Paramètres &gt; Paiements &gt; Méthodes de paiement manuelles), une méthode dont le nom contient "Xepay" - c'est gratuit et ne demande aucune app de paiement. Connectez ensuite votre boutique ci-dessous.</p>
      <p class="params-promo-sub" style="margin-top:8px;">Si votre méthode porte déjà un autre nom, vous pourrez le déclarer ici après la connexion plutôt que de la renommer dans Shopify.</p>
      <div class="params-promo-actions" style="gap:8px; align-items:center; flex-wrap:wrap;">
        <input type="text" id="p-shopify-domain-input" class="form-control" style="max-width:280px;" placeholder="maboutique.myshopify.com">
        <button type="button" id="p-shopify-connect-btn" class="create-client-btn">Connecter</button>
      </div>
    </div>
  `;
}

async function renderShopifySection() {
  const container = document.getElementById("p-shopify-container");
  if (!container) return;
  container.innerHTML = `<div class="params-promo-card">${viewLoadingHtml()}</div>`;

  let status = { connected: false };
  try {
    const res = await apiFetch("/shopify/status");
    if (res.ok) status = await res.json();
  } catch (err) {
    // Silencieux : affiche le formulaire de connexion par défaut.
  }

  container.innerHTML = shopifyCardHtml(status);
  const connectBtn = container.querySelector("#p-shopify-connect-btn");
  if (connectBtn) {
    connectBtn.addEventListener("click", () => {
      const input = container.querySelector("#p-shopify-domain-input");
      const shop = (input?.value || "").trim().toLowerCase();
      if (!SHOPIFY_DOMAIN_RE.test(shop)) {
        showToast("Domaine invalide (attendu : maboutique.myshopify.com)", "error");
        return;
      }
      // Navigation top-level classique (PAS un appel apiFetch) : /shopify/
      // install (routes/shopify.py) répond par une redirection HTTP vers
      // l'écran de consentement OAuth Shopify - cette page n'est jamais
      // chargée dans une iframe (contrairement à handle_shopify_app_entry,
      // déclenchée par Shopify lui-même), donc aucun contournement
      // window.top n'est nécessaire ici.
      window.location.href = `${XEPAY_API_BASE_URL}/shopify/install?shop=${encodeURIComponent(shop)}`;
    });
  }
  const reconnectBtn = container.querySelector("#p-shopify-reconnect-btn");
  if (reconnectBtn) {
    reconnectBtn.addEventListener("click", () => {
      // Même route que "Connecter" (GET /shopify/install) - seul moyen de
      // redéclencher l'écran de consentement OAuth et donc d'obtenir un
      // nouveau token couvrant les scopes récemment ajoutés au Partner
      // Dashboard (voir le commentaire au-dessus de shopifyCardHtml :
      // rouvrir "Xepay Sync" depuis Shopify ne le fait JAMAIS). Domaine
      // déjà connu (status.shop_domain) - pas besoin de le ressaisir.
      const shop = reconnectBtn.dataset.shopDomain;
      window.location.href = `${XEPAY_API_BASE_URL}/shopify/install?shop=${encodeURIComponent(shop)}`;
    });
  }

  // Texte libre côté marchand : posé via textContent/.value, jamais
  // concaténé dans le gabarit HTML (voir shopifyCardHtml).
  const domainLabel = container.querySelector("#p-shopify-domain-label");
  if (domainLabel) domainLabel.textContent = status.shop_domain || "";
  const gatewayLabel = container.querySelector("#p-shopify-gateway-label");
  if (gatewayLabel) gatewayLabel.textContent = `"${status.manual_gateway_name || ""}"`;

  const gatewayInput = container.querySelector("#p-shopify-gateway-input");
  const gatewayHint = container.querySelector("#p-shopify-gateway-hint");
  const renderGatewayHint = () => {
    if (!gatewayHint) return;
    gatewayHint.textContent = status.manual_gateway_name_is_default
      ? `Valeur par défaut appliquée : "${status.manual_gateway_name}". Laissez le champ vide pour la conserver.`
      : `Nom personnalisé appliqué : "${status.manual_gateway_name}". Videz le champ pour revenir au nom par défaut.`;
  };
  if (gatewayInput) {
    // Pré-rempli UNIQUEMENT si le marchand a personnalisé le nom : sinon
    // le placeholder montre déjà le défaut, et un champ pré-rempli
    // laisserait croire qu'une valeur propre à la boutique est enregistrée.
    gatewayInput.value = status.manual_gateway_name_is_default ? "" : (status.manual_gateway_name || "");
    renderGatewayHint();
  }

  const gatewaySaveBtn = container.querySelector("#p-shopify-gateway-save-btn");
  if (gatewaySaveBtn && gatewayInput) {
    gatewaySaveBtn.addEventListener("click", async () => {
      const previousLabel = gatewaySaveBtn.textContent;
      gatewaySaveBtn.disabled = true;
      gatewaySaveBtn.textContent = "Enregistrement...";
      try {
        const res = await apiFetch("/shopify/settings", {
          method: "PATCH",
          // Chaîne vide volontairement envoyée : c'est ainsi qu'on revient
          // au nom par défaut de la plateforme (voir PATCH /shopify/settings).
          body: { manual_gateway_name: gatewayInput.value.trim() },
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || "Impossible d'enregistrer la méthode de paiement");
        status.manual_gateway_name = data.manual_gateway_name;
        status.manual_gateway_name_is_default = data.manual_gateway_name_is_default;
        if (gatewayLabel) gatewayLabel.textContent = `"${data.manual_gateway_name}"`;
        gatewayInput.value = data.manual_gateway_name_is_default ? "" : data.manual_gateway_name;
        renderGatewayHint();
        showToast("Méthode de paiement enregistrée", "success");
      } catch (err) {
        showToast(err.message || "Erreur lors de l'enregistrement", "error");
      } finally {
        gatewaySaveBtn.disabled = false;
        gatewaySaveBtn.textContent = previousLabel;
      }
    });
  }

  const disconnectBtn = container.querySelector("#p-shopify-disconnect-btn");
  if (disconnectBtn) {
    const runDisconnect = async (force) => {
      const res = await apiFetch("/shopify/disconnect", { method: "POST", body: { force } });
      const data = await res.json().catch(() => ({}));
      // 409 = des commandes payées sur Xepay ne sont pas encore marquées
      // payées sur Shopify (voir POST /shopify/disconnect) : on ne force
      // JAMAIS sans un second accord explicite du marchand, la synchro
      // devenant impossible après déconnexion.
      if (res.status === 409 && !force) {
        if (confirm(`${data.detail}\n\nDéconnecter quand même ?`)) return runDisconnect(true);
        return null;
      }
      if (!res.ok) throw new Error(data.detail || "Impossible de déconnecter la boutique");
      return data;
    };
    disconnectBtn.addEventListener("click", async () => {
      if (!confirm("Déconnecter cette boutique Shopify ? Xepay cessera d'encaisser ses commandes.")) return;
      const previousLabel = disconnectBtn.textContent;
      disconnectBtn.disabled = true;
      disconnectBtn.textContent = "Déconnexion...";
      try {
        const data = await runDisconnect(false);
        if (!data) return;
        showToast(
          data.webhooks_removed
            ? "Boutique Shopify déconnectée"
            : "Boutique déconnectée - certains webhooks n'ont pas pu être retirés côté Shopify",
          data.webhooks_removed ? "success" : "warning",
        );
        // Recharge la section : elle doit maintenant afficher le
        // formulaire de connexion, pas la boutique déconnectée.
        renderShopifySection();
      } catch (err) {
        showToast(err.message || "Erreur lors de la déconnexion", "error");
      } finally {
        disconnectBtn.disabled = false;
        disconnectBtn.textContent = previousLabel;
      }
    });
  }
}

function mountShopify() {
  renderShopifySection();
}

// --- Detail : Permissions (rôle minimal par action, configurable par le
// owner - voir backend/services/permission_service.py) ---
function permissionsTemplate() {
  return `
    ${detailHeader("Permissions")}
    <p class="params-subsection-sub">Choisissez, pour chaque action sensible, le rôle minimal requis dans votre équipe. La configuration actuelle de Xepay est déjà appliquée par défaut ci-dessous - vous pouvez la personnaliser pour ce workspace à tout moment, et revenir au défaut en un clic. Réservé au propriétaire du workspace.</p>
    <div id="p-permissions-body">${viewLoadingHtml()}</div>
  `;
}

// Même ordre que ROLE_ORDER côté backend (permission_service.py) - du
// plus privilégié au moins privilégié.
const PERMISSION_ROLE_OPTIONS = ["owner", "admin", "manager", "membre", "lecteur"];

function permissionsMessageHtml(message) {
  return `<p class="text-muted">${message}</p>`;
}

function permissionRowHtml(cap) {
  return `
    <tr>
      <td>
        <div class="fw-semibold">${cap.label}</div>
        <div class="text-muted" style="font-size:12.5px;">${cap.description}</div>
      </td>
      <td>
        <select class="form-select form-select-sm p-permission-select" style="width:auto;" data-capability="${cap.key}">
          ${PERMISSION_ROLE_OPTIONS.map((r) => `<option value="${r}"${r === cap.current_role ? " selected" : ""}>${TEAM_ROLE_LABELS[r]}</option>`).join("")}
        </select>
      </td>
      <td class="text-end">
        ${cap.is_overridden ? `<button type="button" class="params-edit-btn p-permission-reset" data-capability="${cap.key}">Réinitialiser</button>` : `<span class="text-muted" style="font-size:12px;">Par défaut</span>`}
      </td>
    </tr>
  `;
}

function permissionsTableHtml(capabilities, page) {
  return `
    <div class="params-table-well">
      <div class="table-wrap params-table-scroll">
        <table class="table params-mini-table">
          <thead><tr><th>Action</th><th>Rôle minimal</th><th></th></tr></thead>
          <tbody>${paramsPageSlice(capabilities, page).map(permissionRowHtml).join("")}</tbody>
        </table>
      </div>
    </div>
    ${paramsPaginationHtml("p-permissions", page, capabilities.length)}
  `;
}

let permissionsCapabilities = [];
let permissionsPage = 1;

function mountPermissions(on) {
  const body = document.getElementById("p-permissions-body");

  on(body, "click", (e) => {
    const pageWrap = e.target.closest('[data-pagination-prefix="p-permissions"]');
    if (!pageWrap) return;
    const pageBtn = e.target.closest("[data-page-action]");
    if (!pageBtn) return;
    permissionsPage += pageBtn.dataset.pageAction === "prev" ? -1 : 1;
    body.innerHTML = permissionsTableHtml(permissionsCapabilities, permissionsPage);
    wireRows();
  });

  function wireRows() {
    body.querySelectorAll(".p-permission-select").forEach((select) => {
      on(select, "change", async () => {
        const key = select.dataset.capability;
        const minRole = select.value;
        select.disabled = true;
        try {
          const res = await apiFetch(`/workspace/permissions/${encodeURIComponent(key)}`, { method: "PUT", body: { min_role: minRole } });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || "Erreur lors de la mise à jour");
          permissionsCapabilities = data.capabilities;
          body.innerHTML = permissionsTableHtml(permissionsCapabilities, permissionsPage);
          wireRows();
          showToast("Permission mise à jour");
        } catch (err) {
          showToast(err.message, "error");
          select.disabled = false;
        }
      });
    });
    body.querySelectorAll(".p-permission-reset").forEach((btn) => {
      on(btn, "click", async () => {
        const key = btn.dataset.capability;
        btn.disabled = true;
        try {
          const res = await apiFetch(`/workspace/permissions/${encodeURIComponent(key)}/reset`, { method: "POST" });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || "Erreur lors de la réinitialisation");
          permissionsCapabilities = data.capabilities;
          body.innerHTML = permissionsTableHtml(permissionsCapabilities, permissionsPage);
          wireRows();
          showToast("Permission réinitialisée");
        } catch (err) {
          showToast(err.message, "error");
          btn.disabled = false;
        }
      });
    });
  }

  async function load() {
    try {
      const res = await apiFetch("/workspace/permissions");
      if (res.status === 403) {
        body.innerHTML = permissionsMessageHtml("Réservé au propriétaire du workspace.");
        return;
      }
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Erreur de chargement");
      permissionsCapabilities = data.capabilities;
      permissionsPage = 1;
      body.innerHTML = permissionsTableHtml(permissionsCapabilities, permissionsPage);
      wireRows();
    } catch (err) {
      body.innerHTML = permissionsMessageHtml("Erreur de chargement.");
    }
  }

  load();
}

// --- Detail : Retraits & comptes bancaires ---
// Rebaptisé le 2026-11-08 (ex-"Retraits & Comptes US") : le nom d'origine
// ne décrivait plus que l'option secondaire (US/EU) alors que le virement
// local UEMOA via Verto est l'option principale. La création de société
// (via doola) a été déplacée dans le detail "Entreprise"
// (entrepriseTemplate ci-dessous) - ce detail ne garde que le flux de
// retrait lui-même.
//
// Architecture "Zero-Custody" (voir backend/services/verto_service.py) :
// Stripe Connect Express -> wallet USD dédié Verto -> compte bancaire
// local UEMOA du marchand, jamais un pivot détenu par Xepay. L'option US
// (voir "Entreprise") reste proposée en alternative pour
// qui préfère un compte bancaire US/EU plutôt que le virement local.
//
// 4 étapes, chacune débloquant la suivante (voir vertoComptesBancairesHtml
// et vertoRetraitHtml - étapes 1 et 2 dans l'onglet "Comptes bancaires",
// étapes 3 et 4 dans l'onglet "Retrait", verrouillé jusqu'à l'étape 2) :
//   1. Enregistrement du sous-compte Verto (onboarding KYC/KYB)
//   2. Liaison du compte USD Verto sur le Dashboard Stripe Express du
//      marchand (lui seul peut l'ajouter - voir routes/payout.py -
//      détectée automatiquement par webhook, voir webhook/stripe.py)
//   3. Enregistrement du compte bancaire local UEMOA (bénéficiaire)
//   4. Prêt pour les retraits locaux
//
// Deux listes de pays bien distinctes (correction du 2026-11-07) :
// - VERTO_COMPANY_COUNTRIES (pays DE LA SOCIÉTÉ, étapes 1 et 2) : la
//   société déclarée à Verto doit correspondre à l'entité Stripe réelle
//   du marchand, pas à son pays de résidence. backend/routes/users.py
//   (POST /onboarding) appelle stripe.Account.create(type="express",
//   email=...) SANS paramètre `country` - Stripe affecte alors le compte
//   au pays de la plateforme Xepay elle-même (confirmé par la doc Stripe :
//   "The country of the account defaults to the same country as your
//   platform"), donc United States pour la quasi-totalité des marchands
//   actuels. La liste couvre les pays réellement supportés par Stripe
//   (requête live sur stripe.CountrySpec.list() le 2026-11-07, 121 pays),
//   United States présélectionné par défaut. Seules les valeurs UEMOA
//   ci-dessous restent confirmées contre l'énumération propre à Verto
//   (docs.verto.co/reference/create_a_sub-account_new, 2026-11-06) - les
//   115 autres valeurs (dont "United States") sont NON CONFIRMÉES contre
//   cette énumération Verto, à vérifier en sandbox une fois le 403
//   "Access Denied" débloqué.
// - VERTO_UEMOA_COUNTRIES (pays DE LA BANQUE/DU BÉNÉFICIAIRE, formulaire
//   bénéficiaire) : reste restreint à l'UEMOA sans ambiguïté, puisque
//   c'est précisément la destination locale réelle du virement. Mali et
//   Guinée-Bissau sont ABSENTS de l'énumération pays de Verto (vérifié) -
//   non proposés dans ce sélecteur.
const VERTO_COMPANY_COUNTRIES = [
  { value: "United Arab Emirates", label: "Émirats arabes unis" },
  { value: "Antigua and Barbuda", label: "Antigua-et-Barbuda" },
  { value: "Albania", label: "Albanie" },
  { value: "Armenia", label: "Arménie" },
  { value: "Angola", label: "Angola" },
  { value: "Argentina", label: "Argentine" },
  { value: "Austria", label: "Autriche" },
  { value: "Australia", label: "Australie" },
  { value: "Azerbaijan", label: "Azerbaïdjan" },
  { value: "Bosnia and Herzegovina", label: "Bosnie-Herzégovine" },
  { value: "Bangladesh", label: "Bangladesh" },
  { value: "Belgium", label: "Belgique" },
  { value: "Bulgaria", label: "Bulgarie" },
  { value: "Bahrain", label: "Bahreïn" },
  { value: "Benin", label: "Bénin" },
  { value: "Brunei", label: "Brunei" },
  { value: "Bolivia", label: "Bolivie" },
  { value: "Brazil", label: "Brésil" },
  { value: "Bahamas", label: "Bahamas" },
  { value: "Bhutan", label: "Bhoutan" },
  { value: "Botswana", label: "Botswana" },
  { value: "Canada", label: "Canada" },
  { value: "Switzerland", label: "Suisse" },
  { value: "Cote D'Ivoire", label: "Côte d'Ivoire" },
  { value: "Chile", label: "Chili" },
  { value: "Colombia", label: "Colombie" },
  { value: "Costa Rica", label: "Costa Rica" },
  { value: "Cyprus", label: "Chypre" },
  { value: "Czech Republic", label: "République tchèque" },
  { value: "Germany", label: "Allemagne" },
  { value: "Denmark", label: "Danemark" },
  { value: "Dominican Republic", label: "République dominicaine" },
  { value: "Algeria", label: "Algérie" },
  { value: "Ecuador", label: "Équateur" },
  { value: "Estonia", label: "Estonie" },
  { value: "Egypt", label: "Égypte" },
  { value: "Spain", label: "Espagne" },
  { value: "Ethiopia", label: "Éthiopie" },
  { value: "Finland", label: "Finlande" },
  { value: "France", label: "France" },
  { value: "Gabon", label: "Gabon" },
  { value: "United Kingdom", label: "Royaume-Uni" },
  { value: "Ghana", label: "Ghana" },
  { value: "Gibraltar", label: "Gibraltar" },
  { value: "Gambia", label: "Gambie" },
  { value: "Greece", label: "Grèce" },
  { value: "Guatemala", label: "Guatemala" },
  { value: "Guyana", label: "Guyana" },
  { value: "Hong Kong", label: "Hong Kong" },
  { value: "Croatia", label: "Croatie" },
  { value: "Hungary", label: "Hongrie" },
  { value: "Indonesia", label: "Indonésie" },
  { value: "Ireland", label: "Irlande" },
  { value: "Israel", label: "Israël" },
  { value: "India", label: "Inde" },
  { value: "Iceland", label: "Islande" },
  { value: "Italy", label: "Italie" },
  { value: "Jamaica", label: "Jamaïque" },
  { value: "Jordan", label: "Jordanie" },
  { value: "Japan", label: "Japon" },
  { value: "Kenya", label: "Kenya" },
  { value: "Cambodia", label: "Cambodge" },
  { value: "South Korea", label: "Corée du Sud" },
  { value: "Kuwait", label: "Koweït" },
  { value: "Kazakhstan", label: "Kazakhstan" },
  { value: "Laos", label: "Laos" },
  { value: "Saint Lucia", label: "Sainte-Lucie" },
  { value: "Liechtenstein", label: "Liechtenstein" },
  { value: "Sri Lanka", label: "Sri Lanka" },
  { value: "Lithuania", label: "Lituanie" },
  { value: "Luxembourg", label: "Luxembourg" },
  { value: "Latvia", label: "Lettonie" },
  { value: "Morocco", label: "Maroc" },
  { value: "Monaco", label: "Monaco" },
  { value: "Moldova", label: "Moldavie" },
  { value: "Madagascar", label: "Madagascar" },
  { value: "North Macedonia", label: "Macédoine du Nord" },
  { value: "Mongolia", label: "Mongolie" },
  { value: "Macao", label: "Macao" },
  { value: "Malta", label: "Malte" },
  { value: "Mauritius", label: "Maurice" },
  { value: "Mexico", label: "Mexique" },
  { value: "Malaysia", label: "Malaisie" },
  { value: "Mozambique", label: "Mozambique" },
  { value: "Namibia", label: "Namibie" },
  { value: "Niger", label: "Niger" },
  { value: "Nigeria", label: "Nigeria" },
  { value: "Netherlands", label: "Pays-Bas" },
  { value: "Norway", label: "Norvège" },
  { value: "New Zealand", label: "Nouvelle-Zélande" },
  { value: "Oman", label: "Oman" },
  { value: "Panama", label: "Panama" },
  { value: "Peru", label: "Pérou" },
  { value: "Philippines", label: "Philippines" },
  { value: "Pakistan", label: "Pakistan" },
  { value: "Poland", label: "Pologne" },
  { value: "Portugal", label: "Portugal" },
  { value: "Paraguay", label: "Paraguay" },
  { value: "Qatar", label: "Qatar" },
  { value: "Romania", label: "Roumanie" },
  { value: "Serbia", label: "Serbie" },
  { value: "Rwanda", label: "Rwanda" },
  { value: "Saudi Arabia", label: "Arabie saoudite" },
  { value: "Sweden", label: "Suède" },
  { value: "Singapore", label: "Singapour" },
  { value: "Slovenia", label: "Slovénie" },
  { value: "Slovakia", label: "Slovaquie" },
  { value: "San Marino", label: "Saint-Marin" },
  { value: "Senegal", label: "Sénégal" },
  { value: "El Salvador", label: "Salvador" },
  { value: "Thailand", label: "Thaïlande" },
  { value: "Tunisia", label: "Tunisie" },
  { value: "Turkey", label: "Turquie" },
  { value: "Trinidad and Tobago", label: "Trinité-et-Tobago" },
  { value: "Taiwan", label: "Taïwan" },
  { value: "Tanzania", label: "Tanzanie" },
  { value: "United States", label: "États-Unis" },
  { value: "Uruguay", label: "Uruguay" },
  { value: "Uzbekistan", label: "Ouzbékistan" },
  { value: "Vietnam", label: "Vietnam" },
  { value: "South Africa", label: "Afrique du Sud" },
];

const VERTO_COMPANY_DEFAULT_COUNTRY = "United States";

const VERTO_UEMOA_COUNTRIES = [
  { value: "Benin", label: "Bénin" },
  { value: "Burkina Faso", label: "Burkina Faso" },
  { value: "Cote D'Ivoire", label: "Côte d'Ivoire" },
  { value: "Niger", label: "Niger" },
  { value: "Senegal", label: "Sénégal" },
  { value: "Togo", label: "Togo" },
];

const VERTO_ENTITY_TYPES = [
  { value: "Limited Liability Company", label: "SARL / LLC" },
  { value: "Private Limited Company", label: "Société anonyme (SA)" },
  { value: "Sole Trader / Sole Proprietorship / Freelancers", label: "Entreprise individuelle" },
  { value: "Partnerships", label: "Partenariat" },
  { value: "Non Profit / Charity", label: "Association / ONG" },
];

function vertoCompanyCountryOptionsHtml() {
  return VERTO_COMPANY_COUNTRIES.map((c) => `<option value="${c.value}"${c.value === VERTO_COMPANY_DEFAULT_COUNTRY ? " selected" : ""}>${c.label}</option>`).join("");
}

function vertoCountryOptionsHtml() {
  return VERTO_UEMOA_COUNTRIES.map((c) => `<option value="${c.value}">${c.label}</option>`).join("");
}

function vertoEntityTypeOptionsHtml() {
  return VERTO_ENTITY_TYPES.map((t) => `<option value="${t.value}">${t.label}</option>`).join("");
}

let vertoStatusData = null;

// Deux sous-vues (2026-11-08) : "Comptes bancaires" (infrastructure -
// sous-compte Verto puis wallet USD) doit être complété avant "Retrait"
// (banque locale UEMOA, destination finale) - on ne peut pas retirer sans
// d'abord disposer d'un compte. Même pattern que STRIPE_TABS/EQUIPE_TABS
// (.notif-tabs) ci-dessus dans ce fichier.
const RETRAITS_TABS = [
  { key: "comptes", label: "Comptes bancaires" },
  { key: "retrait", label: "Retrait" },
];
let retraitsActiveTab = "comptes";

function vertoStatusLabel(data) {
  if (!data || data.status === "not_started") return "Non démarré";
  if (data.status === "sub_account_created") return "Sous-compte créé";
  if (data.status === "kyb_submitted") return "Vérification en cours";
  if (data.status === "rejected") return "Refusé";
  if (data.status === "approved") return "Approuvé";
  return data.status;
}

// Un seul représentant/actionnaire en v1 (toujours marqué
// isControllingOfficer=true, condition minimale Verto "au moins un
// actionnaire +25% et un dirigeant") - suffisant pour une PME dirigée par
// son fondateur unique, cas très majoritaire chez nos marchands UEMOA.
// Ajouter plusieurs associés est une amélioration future, pas nécessaire
// pour débloquer l'onboarding.
//
// Modal en 2 étapes (découpage backend du 2026-11-07, voir
// backend/routes/verto.py) : étape 1 crée uniquement le sous-compte
// (POST /verto/onboarding/sub-account), étape 2 soumet le KYB sur ce
// sous-compte déjà créé (POST /verto/onboarding/kyb-data) - jamais les
// deux dans le même appel, pour que l'étape 1 soit persistée même si
// l'étape 2 échoue ou est abandonnée. showVertoStep() bascule entre les
// deux sans fermer le modal ; un marchand qui revient avec le statut
// "sub_account_created" rouvre directement à l'étape 2 (voir
// p-btn-continue-verto-kyb dans vertoComptesBancairesHtml).
const VERTO_INPUT_STYLE = "background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;";

const VERTO_ONBOARDING_MODAL_HTML = `
<div class="modal fade" id="paramsVertoOnboardingModal" tabindex="-1" aria-hidden="true">
  <div class="modal-dialog">
    <div class="modal-content border-0 shadow-lg">
      <div class="p-verto-modal-left">
        <div class="p-verto-modal-brands">
          <span class="p-verto-icon-badge"><img src="/favicon.svg" alt="Xepay" class="xepay-icon"></span>
          <span class="p-verto-icon-x">×</span>
          <span class="p-verto-icon-badge"><img src="/assets/verto-icon.png" alt="Verto"></span>
        </div>
        <h5>Xepay &amp; Verto</h5>
        <p>Verto est notre partenaire bancaire agréé pour les virements locaux UEMOA. Vos fonds transitent par un wallet USD dédié chez Verto, jamais détenu par Xepay à aucune étape ("Zero-Custody") - Xepay n'a jamais accès à votre argent, seulement à son acheminement.</p>
        <p>Les informations ci-contre sont transmises directement à Verto pour créer et vérifier votre sous-compte. Elles n'incluent aucun document pour l'instant - Verto peut vous en demander par e-mail si nécessaire.</p>
        <div class="p-verto-modal-links">
          <a href="/politique-confidentialite" target="_blank" rel="noopener">Politique de confidentialité</a>
          <a href="/conditions-utilisation" target="_blank" rel="noopener">Conditions d'utilisation</a>
        </div>
      </div>
      <div class="p-verto-modal-right">
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fermer"></button>
        <div class="p-verto-modal-content">
        <h5 class="fw-bold text-dark mb-1" id="p-verto-modal-title">Démarrer mon enregistrement</h5>
        <p id="p-verto-onboarding-rejected-notice" class="text-warning small mb-3" style="display:none;"><i class="fa-solid fa-triangle-exclamation"></i> Votre précédente demande a été refusée. Vous pouvez soumettre un nouveau dossier ci-dessous.</p>

        <div id="p-verto-step-1">
          <form id="p-verto-step1-form">
            <div class="p-verto-field">
              <label>Pays de la société</label>
              <p class="p-verto-field-help">Le pays de l'entité reconnue par Stripe pour votre compte marchand - pas nécessairement votre pays de résidence.</p>
              <select name="country" class="form-select form-select-sm text-dark" style="${VERTO_INPUT_STYLE}" required>
                ${vertoCompanyCountryOptionsHtml()}
              </select>
            </div>
            <div class="p-verto-field">
              <label>Secteur d'activité</label>
              <p class="p-verto-field-help">L'activité principale de votre entreprise, telle que déclarée à Verto.</p>
              <input type="text" name="sub_category" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Ex: Financial Services" required>
            </div>
            <div class="p-verto-field">
              <label>Nom légal de la société</label>
              <p class="p-verto-field-help">Le nom exact enregistré auprès de l'administration - doit correspondre à celui utilisé pour votre compte Stripe.</p>
              <input type="text" name="company_name" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Ex: Xepay LLC" required>
            </div>
            <div class="p-verto-field">
              <label>N° d'enregistrement de la société</label>
              <p class="p-verto-field-help">Numéro d'immatriculation officiel (ex: numéro de dépôt auprès de l'État pour une LLC).</p>
              <input type="text" name="identification_number" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Ex: numéro d'immatriculation de l'État (LLC)" required>
            </div>
            <div class="p-verto-field">
              <label>N° fiscal/EIN (optionnel)</label>
              <p class="p-verto-field-help">Si votre société dispose d'un identifiant fiscal (EIN aux États-Unis, ou équivalent local), indiquez-le ici.</p>
              <input type="text" name="tax_id_or_ein" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}">
            </div>
          </form>
        </div>

        <div id="p-verto-step-2" style="display:none;">
          <form id="p-verto-step2-form">
            <div class="p-verto-field">
              <label>Pays de la société</label>
              <p class="p-verto-field-help">Doit correspondre au pays sélectionné à l'étape précédente.</p>
              <select name="country" class="form-select form-select-sm text-dark" style="${VERTO_INPUT_STYLE}" required>
                ${vertoCompanyCountryOptionsHtml()}
              </select>
            </div>
            <div class="p-verto-field">
              <label>Forme juridique</label>
              <p class="p-verto-field-help">La structure légale de votre entreprise (SARL/LLC, société individuelle, etc.).</p>
              <select name="entity_type" class="form-select form-select-sm text-dark" style="${VERTO_INPUT_STYLE}" required>
                ${vertoEntityTypeOptionsHtml()}
              </select>
            </div>
            <div class="p-verto-field">
              <label>Adresse de la société</label>
              <p class="p-verto-field-help">Adresse légale complète du siège social.</p>
              <input type="text" name="address_line1" class="form-control form-control-sm text-dark mb-2" style="${VERTO_INPUT_STYLE}" placeholder="Adresse" required>
              <div class="row g-2">
                <div class="col-6">
                  <input type="text" name="city" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Ville" required>
                </div>
                <div class="col-6">
                  <input type="text" name="zip_code" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Code postal">
                </div>
              </div>
            </div>
            <div class="p-verto-field">
              <label>Représentant principal</label>
              <p class="p-verto-field-help">La personne dirigeante et actionnaire à au moins 25% du capital - Verto vérifie son identité (KYC).</p>
              <div class="row g-2 mb-2">
                <div class="col-6">
                  <input type="text" name="rep_first_name" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Prénom" required>
                </div>
                <div class="col-6">
                  <input type="text" name="rep_last_name" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Nom" required>
                </div>
              </div>
              <input type="email" name="rep_email" class="form-control form-control-sm text-dark mb-2" style="${VERTO_INPUT_STYLE}" placeholder="Email - utilisé par Verto pour le consentement aux conditions" required>
              <input type="tel" name="rep_phone" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" placeholder="Téléphone, ex: +2250700000000" required>
            </div>
            <div class="p-verto-field">
              <label>Date de naissance du représentant</label>
              <p class="p-verto-field-help">Nécessaire pour la vérification d'identité (KYC).</p>
              <input type="date" name="rep_dob" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" required>
            </div>
            <div class="p-verto-field">
              <label>% de détention du capital</label>
              <p class="p-verto-field-help">Part du capital détenue par ce représentant - 100% par défaut si vous êtes seul fondateur.</p>
              <input type="number" name="rep_ownership" min="1" max="100" value="100" class="form-control form-control-sm text-dark" style="${VERTO_INPUT_STYLE}" required>
            </div>
          </form>
        </div>
        </div>

        <div class="d-flex justify-content-end gap-2 mt-2">
          <button type="button" class="btn btn-light" data-bs-dismiss="modal">Annuler</button>
          <button type="button" id="p-btn-verto-step1-next" class="create-client-btn">Continuer</button>
          <button type="button" id="p-btn-verto-step2-submit" class="create-client-btn" style="display:none;">Envoyer mon dossier</button>
        </div>
      </div>
    </div>
  </div>
</div>
`;

function showVertoStep(step) {
  document.getElementById("p-verto-step-1").style.display = step === 1 ? "" : "none";
  document.getElementById("p-verto-step-2").style.display = step === 2 ? "" : "none";
  document.getElementById("p-btn-verto-step1-next").style.display = step === 1 ? "" : "none";
  document.getElementById("p-btn-verto-step2-submit").style.display = step === 2 ? "" : "none";
  document.getElementById("p-verto-modal-title").innerText = step === 1 ? "Démarrer mon enregistrement" : "Compléter mon dossier";
}

function vertoUsdAccountHtml(data) {
  return `
    <div style="max-width:72%;">
      <p class="params-subsection-sub">Votre sous-compte est approuvé. Pour recevoir vos virements, ajoutez ce compte bancaire USD comme compte de paiement sur votre Dashboard Stripe Express - c'est Stripe qui vous demande de confirmer, Xepay ne peut pas le faire à votre place.</p>
      <div class="params-row-list mb-3">
        <div class="params-info-row"><span>N° de compte</span><strong>${data.usd_account_number || "—"}</strong></div>
        <div class="params-info-row"><span>Code banque (routing)</span><strong>${data.usd_bank_code || "—"}</strong></div>
        <div class="params-info-row"><span>Banque</span><strong>${data.usd_bank_name || "—"}</strong></div>
      </div>
      <div class="d-flex gap-2">
        <button type="button" id="p-verto-copy-account" class="params-edit-btn">Copier le n° de compte</button>
        <button type="button" id="p-verto-open-stripe" class="create-client-btn">Ouvrir mon Dashboard Stripe</button>
        <button type="button" id="p-verto-refresh-link" class="params-edit-btn">J'ai ajouté le compte - vérifier</button>
      </div>
    </div>
  `;
}

// Affichage persistant (une fois lié) du wallet USD dans l'onglet
// "Comptes bancaires" - contrairement à vertoUsdAccountHtml ci-dessus
// (utilisée pendant l'étape de liaison elle-même), pas de bouton
// "vérifier" puisque c'est déjà fait.
function vertoUsdAccountReadyHtml(data) {
  return `
    <div style="max-width:72%;">
      <p class="params-subsection-sub">Votre compte bancaire USD (wallet Verto), lié à votre Dashboard Stripe Express.</p>
      <div class="params-row-list mb-3">
        <div class="params-info-row"><span>N° de compte</span><strong>${data.usd_account_number || "—"}</strong></div>
        <div class="params-info-row"><span>Code banque (routing)</span><strong>${data.usd_bank_code || "—"}</strong></div>
        <div class="params-info-row"><span>Banque</span><strong>${data.usd_bank_name || "—"}</strong></div>
      </div>
      <div class="d-flex gap-2">
        <button type="button" id="p-verto-copy-account" class="params-edit-btn">Copier le n° de compte</button>
        <button type="button" id="p-verto-open-stripe" class="create-client-btn">Ouvrir mon Dashboard Stripe</button>
      </div>
    </div>
  `;
}

function vertoBeneficiaryFormHtml() {
  return `
    <div style="max-width:72%;">
      <p class="params-subsection-sub">Compte bancaire local UEMOA, destination finale de vos retraits.</p>
      <form id="p-verto-beneficiary-form" class="d-flex flex-column gap-2 mb-3">
        <div>
          <label class="form-label text-dark fw-bold" style="font-size: 11px;">IBAN</label>
          <input type="text" name="iban" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
        </div>
        <div class="row g-2">
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Code SWIFT/BIC</label>
            <input type="text" name="bic" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
          </div>
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Nom de la banque</label>
            <input type="text" name="bank_name" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
          </div>
        </div>
        <div class="row g-2">
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Pays de la banque</label>
            <select name="bank_country_code" class="form-select form-select-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
              ${vertoCountryOptionsHtml()}
            </select>
          </div>
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Pays du bénéficiaire</label>
            <select name="beneficiary_country_code" class="form-select form-select-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
              ${vertoCountryOptionsHtml()}
            </select>
          </div>
        </div>
        <div>
          <label class="form-label text-dark fw-bold" style="font-size: 11px;">Adresse du bénéficiaire</label>
          <input type="text" name="beneficiary_address_line1" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
        </div>
        <div class="row g-2">
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Ville du bénéficiaire</label>
            <input type="text" name="beneficiary_city" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
          </div>
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Code postal du bénéficiaire</label>
            <input type="text" name="beneficiary_postal_code" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
          </div>
        </div>
        <div class="row g-2">
          <div class="col-6">
            <label class="form-label text-dark fw-bold" style="font-size: 11px;">Région du bénéficiaire</label>
            <input type="text" name="beneficiary_state_or_province" class="form-control form-control-sm text-dark" style="background-color: #ffffff !important; color: #000000 !important; border: 1px solid #ced4da !important;" required>
          </div>
        </div>
      </form>
      <button type="button" id="p-btn-register-beneficiary" class="create-client-btn mt-2">Enregistrer ce compte bancaire</button>
    </div>
  `;
}

// Fond teinté (2%, même couleur que le reste de l'app) sur chaque étape.
const VERTO_SECTION_TINT = "background: rgba(180, 83, 9, 0.02); border-radius: 12px; padding: 20px;";

// Onglet "Comptes bancaires" : toute l'infrastructure en amont du retrait
// lui-même - création du sous-compte Verto (KYC/KYB), puis liaison du
// wallet USD à Stripe. Une fois lié, reste affiché en lecture (coordonnées
// du wallet) indépendamment de l'état du bénéficiaire local.
function vertoComptesBancairesHtml() {
  const data = vertoStatusData;
  const status = (data && data.status) || "not_started";

  if (status === "not_started" || status === "rejected") {
    return `
      <div style="${VERTO_SECTION_TINT}">
        <div class="params-subsection-header">
          <h6 class="params-subsection-title mb-0">Démarrer mon enregistrement</h6>
        </div>
        <p class="params-subsection-sub" style="max-width:100%;">Ces informations sont transmises à Verto (notre partenaire bancaire pour les virements locaux) afin de créer et vérifier votre sous-compte. Elles n'incluent aucun document pour l'instant - Verto peut vous en demander par e-mail si nécessaire.</p>
        <button type="button" id="p-btn-open-verto-onboarding" class="create-client-btn">Démarrer mon enregistrement</button>
      </div>
    `;
  }

  if (status === "sub_account_created") {
    return `
      <div style="${VERTO_SECTION_TINT}">
        <div class="params-subsection-header">
          <h6 class="params-subsection-title mb-0">Compléter mon dossier</h6>
        </div>
        <p class="params-subsection-sub" style="max-width:100%;">Votre sous-compte Verto a été créé. Il reste à transmettre les informations de votre entreprise et de son représentant.</p>
        <button type="button" id="p-btn-continue-verto-kyb" class="create-client-btn">Continuer mon enregistrement</button>
      </div>
    `;
  }

  if (status === "kyb_submitted") {
    const consent = data.director_consent_status || "not_sent";
    // Consentement du dirigeant (PARTNER_REFERRED) - voir le plan du
    // 2026-11-07. "accepted" n'affiche rien de plus que le message
    // générique (le KYB peut rester en cours même consentement donné).
    const consentNotice = consent === "sent"
      ? `<p class="params-subsection-sub" style="max-width:100%;">E-mail envoyé au dirigeant, en attente de son acceptation des conditions Verto.</p>
         <button type="button" id="p-btn-resend-director-consent" class="params-edit-btn">Renvoyer l'e-mail</button>`
      : consent === "not_sent"
      ? `<p class="params-subsection-sub" style="max-width:100%;">En attente d'envoi des conditions au dirigeant.</p>`
      : "";
    return `
      <div style="${VERTO_SECTION_TINT}">
        <div class="params-subsection-header">
          <h6 class="params-subsection-title mb-0">Vérification en cours</h6>
        </div>
        <p class="params-subsection-sub" style="max-width:100%;">Votre dossier est en cours de vérification par Verto. Vous recevrez une notification dès qu'il sera approuvé - généralement sous quelques jours ouvrés.</p>
        ${consentNotice}
      </div>
    `;
  }

  if (status === "approved" && !data.stripe_external_account_linked) {
    return `
      <div style="${VERTO_SECTION_TINT}">
        <div class="params-subsection-header">
          <h6 class="params-subsection-title mb-0">Lier votre compte bancaire USD</h6>
        </div>
        ${vertoUsdAccountHtml(data)}
      </div>
    `;
  }

  // Lié - affichage persistant, quel que soit l'état du bénéficiaire local
  // (onglet "Retrait").
  return `
    <div style="${VERTO_SECTION_TINT}">
      <div class="params-subsection-header">
        <h6 class="params-subsection-title mb-0">Compte bancaire actif</h6>
      </div>
      ${vertoUsdAccountReadyHtml(data)}
    </div>
  `;
}

// Onglet "Retrait" : la destination finale, locale (UEMOA) - verrouillé
// tant que l'onglet "Comptes bancaires" n'est pas terminé (on ne peut pas
// retirer sans disposer d'un compte).
function vertoRetraitHtml() {
  const data = vertoStatusData;
  const status = (data && data.status) || "not_started";
  const accountReady = status === "approved" && data.stripe_external_account_linked;

  if (!accountReady) {
    return `
      <div style="${VERTO_SECTION_TINT}">
        <div class="params-subsection-header">
          <h6 class="params-subsection-title mb-0">Compte bancaire requis</h6>
        </div>
        <p class="params-subsection-sub" style="max-width:100%;">Terminez d'abord l'onglet <strong>Comptes bancaires</strong> - impossible d'enregistrer une destination de retrait sans disposer au préalable d'un compte bancaire actif.</p>
        <button type="button" id="p-btn-goto-comptes-tab" class="params-edit-btn">Aller à "Comptes bancaires"</button>
      </div>
    `;
  }

  if (!data.beneficiary_registered) {
    return `
      <div style="${VERTO_SECTION_TINT}">
        <div class="params-subsection-header">
          <h6 class="params-subsection-title mb-0">Enregistrer votre compte bancaire local</h6>
        </div>
        ${vertoBeneficiaryFormHtml()}
      </div>
    `;
  }

  return `
    <div style="${VERTO_SECTION_TINT}">
      <div class="params-subsection-header">
        <h6 class="params-subsection-title mb-0">Compte bancaire local prêt</h6>
      </div>
      <p class="params-subsection-sub" style="max-width:100%;">${data.beneficiary_bank_name || "—"} •••• ${data.beneficiary_bank_iban_last4 || ""} — déclenchez vos retraits locaux depuis "Retirer des fonds" (vue Solde).</p>
    </div>
  `;
}

function vertoTabPanelHtml(key) {
  if (key === "comptes") return vertoComptesBancairesHtml();
  if (key === "retrait") return vertoRetraitHtml();
  return "";
}

function vertoTabsHtml() {
  return `
    <div class="notif-layout">
      <div class="notif-tabs">
        ${RETRAITS_TABS.map((t) => `<button type="button" class="notif-tab${t.key === retraitsActiveTab ? " notif-tab--active" : ""}" data-retraits-tab="${t.key}">${t.label}</button>`).join("")}
      </div>
      <div class="notif-event-list">
        ${RETRAITS_TABS.map((t) => `<div data-retraits-panel="${t.key}" style="${t.key === retraitsActiveTab ? "" : "display:none;"}">${vertoTabPanelHtml(t.key)}</div>`).join("")}
      </div>
    </div>
  `;
}

async function loadVertoStatus() {
  const body = document.getElementById("p-verto-body");
  if (!body) return;
  try {
    const res = await apiFetch("/verto/status");
    if (!res.ok) {
      let message = "Impossible de charger le statut";
      try {
        const errData = await res.json();
        if (errData.detail === "Permission insuffisante") message = "Seul le propriétaire du compte peut configurer les retraits locaux";
        else if (errData.detail) message = errData.detail;
      } catch (e) {}
      body.innerHTML = `<p class="text-muted">${message}</p>`;
      return;
    }
    vertoStatusData = await res.json();
    body.innerHTML = vertoTabsHtml();
  } catch (err) {
    body.innerHTML = `<p class="text-muted">Erreur de chargement.</p>`;
  }
}

async function createVertoSubAccount() {
  const btn = document.getElementById("p-btn-verto-step1-next");
  const form = document.getElementById("p-verto-step1-form");
  if (!form.reportValidity()) return;
  const fd = new FormData(form);
  const payload = {
    country: fd.get("country"),
    company_name: fd.get("company_name"),
    sub_category: fd.get("sub_category"),
    identification_number: fd.get("identification_number"),
    tax_id_or_ein: fd.get("tax_id_or_ein") || null,
  };
  btn.disabled = true;
  btn.innerText = "Création en cours...";
  try {
    const res = await apiFetch("/verto/onboarding/sub-account", { method: "POST", body: payload });
    const data = await res.json();
    if (res.ok) {
      showToast("Sous-compte créé - complétez votre dossier", "success");
      showVertoStep(2);
      await loadVertoStatus();
    } else {
      showToast(data.detail || "Erreur lors de la création", "error");
    }
  } catch (err) {
    showToast("Erreur de connexion au serveur", "error");
  } finally {
    btn.disabled = false;
    btn.innerText = "Continuer";
  }
}

async function submitVertoKybData() {
  const btn = document.getElementById("p-btn-verto-step2-submit");
  const form = document.getElementById("p-verto-step2-form");
  if (!form.reportValidity()) return;
  const fd = new FormData(form);
  const countryCode = fd.get("rep_phone").startsWith("+") ? fd.get("rep_phone").match(/^\+(\d{1,3})/)?.[1] : null;
  const payload = {
    kyc_payload: {
      selectedProducts: ["Collect", "Pay"],
      company: { type: fd.get("entity_type") },
      companyAddresses: [{
        action: "ADD",
        data: {
          type: "COMPANY_ADDRESS",
          addressLine1: fd.get("address_line1"),
          city: fd.get("city"),
          zipCode: fd.get("zip_code") || null,
          country: fd.get("country"),
        },
      }],
      shareholders: [{
        action: "ADD",
        data: {
          ownerType: "INDIVIDUAL",
          firstName: fd.get("rep_first_name"),
          lastName: fd.get("rep_last_name"),
          email: fd.get("rep_email"),
          dateOfBirth: fd.get("rep_dob"),
          nationality: fd.get("country"),
          countryCallingCode: countryCode ? `+${countryCode}` : null,
          phoneNumber: fd.get("rep_phone").replace(/^\+\d{1,3}/, ""),
          percentOwnershipInCompany: parseInt(fd.get("rep_ownership") || "100", 10),
          isControllingOfficer: true,
          shareholderRole: "Director",
        },
      }],
    },
  };
  btn.disabled = true;
  btn.innerText = "Envoi en cours...";
  try {
    const res = await apiFetch("/verto/onboarding/kyb-data", { method: "POST", body: payload });
    const data = await res.json();
    if (res.ok) {
      showToast("Dossier envoyé - en cours de vérification", "success");
      const modalEl = document.getElementById("paramsVertoOnboardingModal");
      const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
      if (instance) instance.hide();
      await loadVertoStatus();
    } else {
      showToast(data.detail || "Erreur lors de l'envoi", "error");
    }
  } catch (err) {
    showToast("Erreur de connexion au serveur", "error");
  } finally {
    btn.disabled = false;
    btn.innerText = "Envoyer mon dossier";
  }
}

async function registerVertoBeneficiary() {
  const btn = document.getElementById("p-btn-register-beneficiary");
  const form = document.getElementById("p-verto-beneficiary-form");
  const fd = new FormData(form);
  const payload = {
    iban: fd.get("iban"),
    bic: fd.get("bic"),
    bank_name: fd.get("bank_name"),
    bank_country_code: fd.get("bank_country_code"),
    beneficiary_address_line1: fd.get("beneficiary_address_line1"),
    beneficiary_country_code: fd.get("beneficiary_country_code"),
    beneficiary_city: fd.get("beneficiary_city"),
    beneficiary_postal_code: fd.get("beneficiary_postal_code"),
    beneficiary_state_or_province: fd.get("beneficiary_state_or_province"),
  };
  btn.disabled = true;
  btn.innerText = "Enregistrement...";
  try {
    const res = await apiFetch("/verto/beneficiary", { method: "POST", body: payload });
    const data = await res.json();
    if (res.ok) {
      showToast("Compte bancaire enregistré", "success");
      await loadVertoStatus();
    } else {
      showToast(data.detail || "Erreur lors de l'enregistrement", "error");
    }
  } catch (err) {
    showToast("Erreur de connexion au serveur", "error");
  } finally {
    btn.disabled = false;
    btn.innerText = "Enregistrer ce compte bancaire";
  }
}

async function resendDirectorConsent() {
  const btn = document.getElementById("p-btn-resend-director-consent");
  if (btn) { btn.disabled = true; btn.innerText = "Envoi..."; }
  try {
    const res = await apiFetch("/verto/resend-director-consent", { method: "POST" });
    const data = await res.json();
    if (res.ok) {
      showToast("E-mail renvoyé");
      await loadVertoStatus();
    } else {
      showToast(data.detail || "Erreur lors de l'envoi", "error");
    }
  } catch (err) {
    showToast("Erreur de connexion au serveur", "error");
  } finally {
    if (btn) { btn.disabled = false; btn.innerText = "Renvoyer l'e-mail"; }
  }
}

function switchRetraitsTab(key) {
  retraitsActiveTab = key;
  document.querySelectorAll("[data-retraits-tab]").forEach((b) => b.classList.toggle("notif-tab--active", b.dataset.retraitsTab === key));
  document.querySelectorAll("[data-retraits-panel]").forEach((p) => { p.style.display = p.dataset.retraitsPanel === key ? "" : "none"; });
}

function mountRetraits(on) {
  retraitsActiveTab = "comptes";
  document.body.insertAdjacentHTML("beforeend", VERTO_ONBOARDING_MODAL_HTML);
  on(document.getElementById("p-btn-verto-step1-next"), "click", () => createVertoSubAccount());
  on(document.getElementById("p-btn-verto-step2-submit"), "click", () => submitVertoKybData());

  const body = document.getElementById("p-verto-body");
  on(body, "click", (e) => {
    const tabBtn = e.target.closest("[data-retraits-tab]");
    if (tabBtn) { switchRetraitsTab(tabBtn.dataset.retraitsTab); return; }
    if (e.target.closest("#p-btn-goto-comptes-tab")) { switchRetraitsTab("comptes"); return; }
    if (e.target.closest("#p-btn-open-verto-onboarding")) {
      const notice = document.getElementById("p-verto-onboarding-rejected-notice");
      if (notice) notice.style.display = vertoStatusData && vertoStatusData.status === "rejected" ? "" : "none";
      showVertoStep(1);
      bootstrap.Modal.getOrCreateInstance(document.getElementById("paramsVertoOnboardingModal")).show();
    }
    if (e.target.closest("#p-btn-continue-verto-kyb")) {
      showVertoStep(2);
      bootstrap.Modal.getOrCreateInstance(document.getElementById("paramsVertoOnboardingModal")).show();
    }
    if (e.target.closest("#p-btn-register-beneficiary")) registerVertoBeneficiary();
    if (e.target.closest("#p-verto-refresh-link")) {
      // Bascule automatiquement vers l'onglet "Retrait" dès que le compte
      // vient de devenir actif - c'est précisément le moment où cette
      // étape se débloque.
      loadVertoStatus().then(() => {
        if (vertoStatusData && vertoStatusData.status === "approved" && vertoStatusData.stripe_external_account_linked) {
          switchRetraitsTab("retrait");
        }
      });
    }
    if (e.target.closest("#p-verto-copy-account")) {
      navigator.clipboard.writeText((vertoStatusData && vertoStatusData.usd_account_number) || "");
      showToast("N° de compte copié");
    }
    if (e.target.closest("#p-verto-open-stripe")) goToStripeLoginLink();
    if (e.target.closest("#p-btn-resend-director-consent")) resendDirectorConsent();
  });
  loadVertoStatus();

  return () => {
    const modalEl = document.getElementById("paramsVertoOnboardingModal");
    const instance = modalEl && bootstrap.Modal.getInstance(modalEl);
    if (instance) {
      instance.hide();
      instance.dispose();
      document.body.classList.remove("modal-open");
      document.body.style.removeProperty("overflow");
      document.body.style.removeProperty("padding-right");
      document.querySelectorAll(".modal-backdrop").forEach((el) => el.remove());
    }
    modalEl?.remove();
  };
}

// Une seule section fonctionnelle : le virement local UEMOA (voir
// mountRetraits). L'option US/EU n'a pas de formulaire propre ici - elle
// dépend d'une société reconnue par Stripe, dont la création (via doola)
// vit maintenant dans le detail "Entreprise" (entrepriseTemplate) ;
// ce detail ne fait plus qu'y renvoyer.
function retraitsTemplate() {
  return `
    ${detailHeader("Retraits & comptes bancaires")}

    <div class="params-subsection-header">
      <h6 class="params-subsection-title mb-0">Virement vers votre compte bancaire local (UEMOA)</h6>
    </div>
    <p class="params-subsection-sub" style="max-width:100%;">Les fonds collectés sur Xepay transitent par un wallet USD dédié (jamais détenu par Xepay) avant d'être reversés vers votre compte bancaire local, en Bénin, Burkina Faso, Côte d'Ivoire, Niger, Sénégal ou Togo. Deux étapes, dans l'ordre : <strong>Comptes bancaires</strong> (votre wallet USD) puis <strong>Retrait</strong> (votre banque locale UEMOA, destination finale) - vous déclenchez ensuite chaque retrait vous-même depuis le bouton "Retirer des fonds" (vue Solde).</p>
    <div id="p-verto-body">${viewLoadingHtml()}</div>

    <div class="params-subsection-header" style="margin-top: 32px;">
      <h6 class="params-subsection-title mb-0">Vous préférez un compte bancaire US ou EU ?</h6>
    </div>
    <p class="params-subsection-sub" style="max-width:100%;">Si vous disposez déjà d'une société et d'un compte bancaire domiciliés en zone Europe ou aux États-Unis, Stripe peut y verser directement vos virements - sans passer par le circuit local ci-dessus. Pas encore de société reconnue par Stripe ? Rendez-vous dans Paramètres → <strong>Entreprise</strong> pour en créer une.</p>
  `;
}

const SECTIONS = {
  "informations-personnelles": { title: "Informations personnelles", template: informationsPersonnellesTemplate, mount: (on) => mountInformationsPersonnelles(on) },
  "authentification": { title: "Authentification", template: authentificationTemplate, mount: (on) => mountAuthentification(on) },
  "notifications": { title: "Paramètres de notifications", template: notificationsTemplate, mount: (on) => mountNotifications(on) },
  "stripe": { title: "Compte Stripe Connect", template: stripeTemplate, mount: (on) => mountStripe(on) },
  "commission": { title: "Commission", template: commissionTemplate, mount: () => mountCommission() },
  "equipe": { title: "Équipe et sécurité", template: equipeTemplate, mount: (on) => mountEquipe(on) },
  "entreprise": { title: "Entreprise", template: entrepriseTemplate, mount: (on) => mountEntreprise(on) },
  "permissions": { title: "Permissions", template: permissionsTemplate, mount: (on) => mountPermissions(on) },
  "retraits": { title: "Retraits & comptes bancaires", template: retraitsTemplate, mount: (on) => mountRetraits(on) },
  "shopify": { title: "Shopify", template: shopifyTemplate, mount: () => mountShopify() },
};

export async function mount(container, params = {}) {
  await setViewStyles(["responsive.css", "parametres.css", "profil.css", "sécurité.css"]);

  const boundListeners = [];
  function on(target, type, fn) {
    if (!target) return;
    target.addEventListener(type, fn);
    boundListeners.push({ target, type, fn });
  }

  const workspaceId = params.workspaceId;
  const section = params.section;
  let extraCleanup = null;

  if (section && SECTIONS[section]) {
    const def = SECTIONS[section];
    container.innerHTML = def.template();
    on(document.getElementById("params-back"), "click", () => {
      navigate(`/dash/workspace/${encodeURIComponent(workspaceId)}/parametres`);
    });
    const result = def.mount(on);
    if (typeof result === "function") extraCleanup = result;

    const focusId = new URLSearchParams(location.search).get("focus");
    if (focusId) {
      const target = document.getElementById(`params-focus-${focusId}`);
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "center" });
        target.classList.add("params-focus-highlight");
        setTimeout(() => target.classList.remove("params-focus-highlight"), 2200);
      }
      history.replaceState({}, "", location.pathname);
    }
  } else {
    container.innerHTML = overviewTemplate();
    container.querySelectorAll("[data-section]").forEach((el) => {
      on(el, "click", () => {
        navigate(`/dash/workspace/${encodeURIComponent(workspaceId)}/parametres/${el.dataset.section}`);
      });
    });
  }

  return {
    unmount() {
      boundListeners.forEach(({ target, type, fn }) => target.removeEventListener(type, fn));
      if (extraCleanup) extraCleanup();
    },
  };
}
