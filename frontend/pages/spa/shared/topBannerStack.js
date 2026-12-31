// Décalage de #sidebar/#main-content sous #top-banner + N bandeaux
// empilés (ex. llcBanner.js, postLlcOnboardingBanner.js) - extrait le
// 2026-11-27 (ajout du 2e bandeau) pour que CHAQUE bandeau recalcule le
// total à partir de TOUS les bandeaux ".top-stack-banner" actuellement
// visibles, plutôt que chacun ne connaisse que sa propre hauteur :
// aujourd'hui ces 2 bandeaux sont mutuellement exclusifs (l'un exige
// Buildness "completed", l'autre son contraire), mais s'ils ne
// recalculaient QUE leur propre hauteur, le dernier des 2
// addEventListener("resize", ...) à se déclencher écraserait l'offset
// posé par l'autre avec une valeur fausse (0 pour celui qui est
// masqué) - en sommant tout ce qui est visible à chaque appel, peu
// importe lequel des 2 scripts déclenche le recalcul, le résultat est
// toujours correct.
// La géométrie est exacte PAR CONSTRUCTION, il n'y a rien à ajuster :
// #top-banner fait height:5vh avec un padding seulement horizontal et
// aucune bordure, donc son rect vertical vaut exactement 5vh - la même
// valeur que le "top: 5vh" des bandeaux. Le bas du dernier bandeau
// (5vh + sa hauteur) et le décalage calculé ici (5vh + sa hauteur) sont
// donc le même nombre, au pixel près.
//
// Le seul moyen d'obtenir un espace mort est une mesure PÉRIMÉE. C'était
// le cas : cette fonction n'était appelée qu'au démarrage, au
// redimensionnement, et à l'affichage d'un message éphémère - jamais
// quand la hauteur d'un bandeau change pour une autre raison. Or elle
// change au changement de vue (styleLoader échange la feuille de style
// et chaque vue redéfinit la police globale, donc le texte du bandeau ne
// fait plus la même hauteur) et à l'arrivée d'une police web. D'où un
// collage parfait sur la vue où le calcul avait eu lieu, et quelques
// pixels de vide ailleurs.
//
// Un ResizeObserver corrige ça à la source, sans qu'aucun appelant ait à
// y penser. AUCUNE autre géométrie n'est touchée : la tentative
// précédente (PR #240, revertée) avait aussi repointé le "top" des
// barres sticky de Commerce/Liens/Transactions sur le total de la pile -
// une barre position:sticky dont le top dépasse sa position naturelle
// est poussée vers le bas par le navigateur, laissant sa place vide et
// chevauchant la suite. Leur 5vh est délibéré : ne pas y retoucher.
const _observed = new WeakSet();
let _observer = null;

function observeOnce(el) {
  if (typeof ResizeObserver === "undefined" || !el || _observed.has(el)) return;
  if (!_observer) _observer = new ResizeObserver(() => applyTopStackOffset());
  _observer.observe(el);
  _observed.add(el);
}

export function applyTopStackOffset() {
  const topBanner = document.getElementById("top-banner");
  const sidebar = document.getElementById("sidebar");
  const mainContent = document.getElementById("main-content");
  if (!topBanner || !sidebar || !mainContent) return;

  // Aucune boucle à craindre : on ne modifie ci-dessous que le top/height
  // de #sidebar et le margin-top de #main-content, et aucun des éléments
  // observés (#top-banner et les bandeaux, tous position:fixed et
  // width:100%) n'en change de hauteur.
  observeOnce(topBanner);

  let total = topBanner.getBoundingClientRect().height;
  document.querySelectorAll(".top-stack-banner").forEach((el) => {
    // Observé même masqué : sa hauteur doit être à jour dès qu'il
    // réapparaît.
    observeOnce(el);
    if (el.style.display !== "none") total += el.getBoundingClientRect().height;
  });

  sidebar.style.top = `${total}px`;
  sidebar.style.height = `calc(100vh - ${total}px)`;
  mainContent.style.marginTop = `${total}px`;

  // Exposée en variable CSS pour tout consommateur HORS sidebar/main-content
  // (ex: positionnement du modal "Rapport de solde Stripe", transactions.css)
  // qui doit démarrer juste sous la pile de bandeaux actuelle, qu'elle
  // contienne seulement #top-banner (5vh) ou aussi un bandeau d'alerte
  // (.top-stack-banner, ex: llcBanner.js) actuellement visible.
  document.documentElement.style.setProperty("--top-stack-offset", `${total}px`);
}

// Un seul listener "resize" partagé entre tous les bandeaux empilés
// (idempotent - un 2e appel depuis un autre bandeau ne ré-attache rien)
// plutôt qu'un par bandeau, qui recalculeraient tous la même chose en
// double à chaque redimensionnement.
let _wired = false;
export function initTopStackResizeListener() {
  if (_wired) return;
  _wired = true;
  window.addEventListener("resize", applyTopStackOffset);
}
