// Messages éphémères (succès/erreur d'une action) — rendus comme un
// BANDEAU dans la pile du haut, plus comme un toast flottant (demande du
// 2026-12-19 : "plus de toasts, on les fusionne aux mécanismes d'alerte
// actuels").
//
// La fonction garde volontairement son nom et sa signature
// showToast(message, type) : les ~148 points d'appel répartis sur
// parametres.js/commerce.js/transactions.js/solde.js/notificationsPanel.js
// n'ont pas à changer, seul le rendu bascule. Renommer aurait transformé
// un changement de rendu en refactorisation de 148 lignes, sans bénéfice.
//
// Cohabitation avec les bandeaux persistants (llcBanner.js,
// postLlcOnboardingBanner.js) : le message PREND LEUR PLACE pendant
// quelques secondes puis la leur rend. Jamais d'empilement - un seul
// bandeau à l'écran à tout instant, et #main-content ne se décale donc
// qu'une fois dans chaque sens plutôt qu'à chaque message.
import { applyTopStackOffset, initTopStackResizeListener } from "./topBannerStack.js";

const DISPLAY_MS = 3500;

// Même icône que #llc-required-banner-icon (36px, teintée selon le type,
// voir sidebar.css) - demande explicite du 2026-12-22 : "les toasts
// héritent du même style que le bandeau d'alerte en gardant juste les
// codes couleur". `success` reste le type par défaut de showToast().
const ICON_BY_TYPE = {
  success: "fa-circle-check",
  error: "fa-circle-exclamation",
  warning: "fa-triangle-exclamation",
  info: "fa-circle-info",
};

// Les bandeaux persistants masqués par le message en cours, à ré-afficher
// à sa disparition. Module-level : un 2e message arrivant pendant le
// premier ne doit pas écraser cette liste par un tableau vide (ils sont
// déjà masqués à ce moment-là), sinon ils ne reviendraient jamais.
let _yielded = [];
let _hideTimer = null;

function ensureBannerEl() {
  let el = document.getElementById("transient-alert-banner");
  if (el) return el;
  el = document.createElement("div");
  el.id = "transient-alert-banner";
  el.className = "top-stack-banner";
  el.style.display = "none";
  document.body.insertAdjacentElement("afterbegin", el);
  initTopStackResizeListener();
  return el;
}

function restoreYielded() {
  _yielded.forEach((other) => { other.style.display = "flex"; });
  _yielded = [];
}

export function showToast(message, type = "success") {
  const el = ensureBannerEl();

  // Un message déjà affiché est remplacé par le nouveau (jamais empilé) :
  // on annule sa fin de vie, mais SANS restaurer les bandeaux persistants
  // au passage - ils doivent rester masqués jusqu'au dernier message.
  if (_hideTimer) clearTimeout(_hideTimer);

  document.querySelectorAll(".top-stack-banner").forEach((other) => {
    if (other !== el && other.style.display !== "none") {
      other.style.display = "none";
      if (!_yielded.includes(other)) _yielded.push(other);
    }
  });

  el.className = `top-stack-banner transient-alert transient-alert--${type}`;
  const icon = ICON_BY_TYPE[type] || ICON_BY_TYPE.success;
  el.innerHTML = `
    <div class="transient-alert-icon"><i class="fa-solid ${icon}"></i></div>
    <div class="transient-alert-body"><span></span></div>
    <button type="button" class="transient-alert-close" aria-label="Fermer">&times;</button>
  `;
  // textContent, jamais innerHTML : plusieurs appelants passent un message
  // d'erreur venant du serveur, qui ne doit pas pouvoir injecter de balise.
  el.querySelector(".transient-alert-body span").textContent = message;
  el.style.display = "flex";
  applyTopStackOffset();

  const dismiss = () => {
    if (_hideTimer) clearTimeout(_hideTimer);
    _hideTimer = null;
    el.style.display = "none";
    restoreYielded();
    applyTopStackOffset();
  };

  el.querySelector(".transient-alert-close").addEventListener("click", dismiss);
  _hideTimer = setTimeout(dismiss, DISPLAY_MS);
}
