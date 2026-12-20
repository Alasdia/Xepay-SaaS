// Décalage de #sidebar/#main-content sous #top-banner + N bandeaux
// d'alerte empilés (llcBanner.js, postLlcOnboardingBanner.js, le bandeau
// transitoire de toast.js) - extrait le 2026-11-27 pour que CHAQUE
// bandeau recalcule le total à partir de TOUS les bandeaux
// ".top-stack-banner" actuellement visibles, plutôt que chacun ne
// connaisse que sa propre hauteur.
//
// DEUX VALEURS MESURÉES, publiées en variables CSS (corrigé le
// 2026-12-20, symptôme signalé : "sur certaines vues le bandeau d'alerte
// et le haut de la sidebar coïncident, sur d'autres il y a un petit
// espace mort entre les deux") :
//   --top-banner-height : hauteur réelle de #top-banner, sous laquelle
//                         les bandeaux d'alerte se calent.
//   --top-stack-offset  : cette hauteur + celle des bandeaux visibles,
//                         d'où partent #sidebar et #main-content.
// Le bas du dernier bandeau et le haut de la sidebar sortent donc de la
// MÊME mesure : ils ne peuvent plus diverger. Avant, le bandeau était
// posé à "top: 5vh" en dur côté CSS pendant que la sidebar partait d'une
// hauteur mesurée - les deux ne coïncidaient que tant que la mesure
// valait exactement 5vh.
//
// Pourquoi des variables CSS et pas seulement des styles inline : la
// media query mobile (max-width:768px, sidebar.css) repositionne
// #sidebar/#main-content en !important, ce qui ÉCRASE un style inline -
// un bandeau visible recouvrait donc le contenu sur mobile au lieu de le
// décaler. En passant par une variable, la règle !important lit elle
// aussi la valeur mesurée. Le repli 5vh dans chaque var() couvre
// l'instant avant le premier calcul.

// Un ResizeObserver plutôt qu'un simple listener "resize" : la hauteur
// d'un bandeau change aussi SANS redimensionnement de fenêtre - au
// changement de vue (styleLoader échange la feuille de style, et chaque
// vue redéfinit la police globale, donc le texte du bandeau ne fait plus
// la même hauteur), à l'arrivée d'une police web, ou quand son contenu
// change. C'était la cause de l'espace mort : le décalage était calculé
// au démarrage puis jamais réévalué, alors qu'il devenait faux dès la
// navigation suivante.
const _observed = new WeakSet();
let _observer = null;

function ensureObserver() {
  if (_observer || typeof ResizeObserver === "undefined") return _observer;
  _observer = new ResizeObserver(() => applyTopStackOffset());
  return _observer;
}

function observeOnce(el) {
  const obs = ensureObserver();
  if (!obs || !el || _observed.has(el)) return;
  obs.observe(el);
  _observed.add(el);
}

export function applyTopStackOffset() {
  const topBanner = document.getElementById("top-banner");
  const sidebar = document.getElementById("sidebar");
  const mainContent = document.getElementById("main-content");
  if (!topBanner || !sidebar || !mainContent) return;

  observeOnce(topBanner);
  const topHeight = topBanner.getBoundingClientRect().height;

  let total = topHeight;
  document.querySelectorAll(".top-stack-banner").forEach((el) => {
    // Observé même masqué : il doit déclencher un recalcul dès qu'il
    // réapparaît ou que son contenu change.
    observeOnce(el);
    if (el.style.display !== "none") total += el.getBoundingClientRect().height;
  });

  // Aucune boucle de ResizeObserver à craindre : on ne modifie ici que le
  // top/height de #sidebar et le margin-top de #main-content - aucun des
  // éléments OBSERVÉS (#top-banner et les bandeaux, tous en
  // position:fixed et width:100%) ne change de hauteur en conséquence.
  const root = document.documentElement;
  root.style.setProperty("--top-banner-height", `${topHeight}px`);
  root.style.setProperty("--top-stack-offset", `${total}px`);

  // top/height n'ont de sens que tant que la sidebar est en position:fixed.
  // Entre 769px et 960px elle repasse en position:relative et suit le flux
  // (voir la media query max-width:960px, sidebar.css) : un "top" en pixels
  // la DÉCALERAIT alors vers le bas de toute la hauteur de la pile, ce qui
  // créait un espace mort sous les bandeaux. On nettoie l'inline dans ce
  // cas plutôt que de poser une valeur qui ne veut rien dire.
  if (getComputedStyle(sidebar).position === "fixed") {
    sidebar.style.top = `${total}px`;
    sidebar.style.height = `calc(100vh - ${total}px)`;
  } else {
    sidebar.style.removeProperty("top");
    sidebar.style.removeProperty("height");
  }
  mainContent.style.marginTop = `${total}px`;
}

// Conservé malgré le ResizeObserver : #top-banner est dimensionné en vh,
// donc un redimensionnement de fenêtre change SA hauteur sans changer
// celle des bandeaux - et sur un navigateur sans ResizeObserver, c'est le
// seul déclencheur restant. Idempotent : un 2e appel depuis un autre
// bandeau ne ré-attache rien.
let _wired = false;
export function initTopStackResizeListener() {
  if (_wired) return;
  _wired = true;
  window.addEventListener("resize", applyTopStackOffset);
}
