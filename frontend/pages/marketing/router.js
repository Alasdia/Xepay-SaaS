import { render as renderAccueil, title as titleAccueil, mount as mountAccueil } from "/marketing/views/accueil.js";
import { render as renderFonc, title as titleFonc, mount as mountFonc } from "/marketing/views/fonctionnalite.js";
import { render as renderTarif, title as titleTarif, mount as mountTarif } from "/marketing/views/tarif.js";
import { render as renderApi, title as titleApi } from "/marketing/views/api.js";
import { render as renderAPropos, title as titleAPropos } from "/marketing/views/a-propos.js";
import { render as renderCarrieres, title as titleCarrieres } from "/marketing/views/carrieres.js";
import { render as renderBlog, title as titleBlog } from "/marketing/views/blog.js";
import { render as renderPresse, title as titlePresse } from "/marketing/views/presse.js";
import { render as renderCentreAide, title as titleCentreAide } from "/marketing/views/centre-aide.js";
import { render as renderDocumentation, title as titleDocumentation } from "/marketing/views/documentation.js";
import { render as renderStatut, title as titleStatut } from "/marketing/views/statut.js";
import { render as renderSecurite, title as titleSecurite } from "/marketing/views/securite.js";
import { render as renderMentionsLegales, title as titleMentionsLegales } from "/marketing/views/mentions-legales.js";
import { render as renderCookies, title as titleCookies } from "/marketing/views/cookies.js";
import { lancerPluie } from "/marketing/pluie.js";

const ROUTES = {
  "/accueil": { render: renderAccueil, title: titleAccueil, mount: mountAccueil },
  "/": { render: renderAccueil, title: titleAccueil, mount: mountAccueil },
  "/fonctionnalite": { render: renderFonc, title: titleFonc, mount: mountFonc },
  "/tarif": { render: renderTarif, title: titleTarif, mount: mountTarif },
  "/api": { render: renderApi, title: titleApi },
  "/a-propos": { render: renderAPropos, title: titleAPropos },
  "/carrieres": { render: renderCarrieres, title: titleCarrieres },
  "/blog": { render: renderBlog, title: titleBlog },
  "/presse": { render: renderPresse, title: titlePresse },
  "/centre-aide": { render: renderCentreAide, title: titleCentreAide },
  "/documentation": { render: renderDocumentation, title: titleDocumentation },
  "/statut": { render: renderStatut, title: titleStatut },
  "/securite": { render: renderSecurite, title: titleSecurite },
  "/mentions-legales": { render: renderMentionsLegales, title: titleMentionsLegales },
  "/cookies": { render: renderCookies, title: titleCookies },
};

const SEO = {
  "/accueil": { title: "Xepay — Paiements fintech, de l'Afrique de l'Ouest au monde", description: "Encaissez vos clients du monde entier par carte, en euros ou en dollars, puis retirez en francs CFA vers votre banque locale dans les huit pays de l'UEMOA." },
  "/fonctionnalite": { title: "Fonctionnalités — Paiement en ligne, liens et factures | Xepay", description: "Liens de paiement, encaissement par carte en euros et en dollars, abonnements, factures et retrait en francs CFA vers votre banque locale UEMOA." },
  "/tarif": { title: "Tarifs — Commission de 3% à 1,5% | Xepay", description: "Commission Xepay dégressive de 3% à 1,5% selon votre volume mensuel, plus 0,05 $ par transaction. Frais Stripe détaillés par moyen d'encaissement." },
  "/api": { title: "API de paiement et webhooks | Xepay", description: "Connectez Xepay à votre site ou application avec des clés API et des webhooks pour intégrer vos flux de paiement." },
  "/a-propos": { title: "À propos de Xepay | Paiements fintech en Afrique de l'Ouest", description: "Découvrez Xepay et sa mission : simplifier l'encaissement des paiements internationaux pour les entrepreneurs et entreprises de la zone UEMOA." },
  "/documentation": { title: "Documentation et guides | Xepay", description: "Consultez les guides Xepay pour créer des liens de paiement, encaisser vos clients et gérer vos opérations." },
  "/centre-aide": { title: "Centre d'aide Xepay | Questions fréquentes", description: "Trouvez des réponses sur votre compte Xepay, les paiements, les liens de paiement et l'utilisation de la plateforme." },
  "/securite": { title: "Sécurité des paiements et des données | Xepay", description: "En savoir plus sur les principes de sécurité de Xepay et la protection des paiements et des données." },
  "/mentions-legales": { title: "Mentions légales | Xepay", description: "Informations légales relatives au site Xepay et à son éditeur, Alasdia Technologies LLC." },
  "/cookies": { title: "Politique de cookies | Xepay", description: "Consultez les informations de Xepay sur l'utilisation des cookies." },
  "/carrieres": { title: "Carrières | Xepay", description: "Découvrez les opportunités pour rejoindre Alasdia Technologies LLC, l'entreprise derrière Xepay." },
  "/blog": { title: "Blog | Xepay", description: "Contenus à venir sur les paiements internationaux, la zone UEMOA et les coulisses de Xepay." },
  "/presse": { title: "Presse et kit média | Xepay", description: "Ressources presse Xepay : présentation de la plateforme, contact presse et kit média pour les journalistes et créateurs de contenu." },
  "/statut": { title: "Statut de la plateforme | Xepay", description: "Comment rester informé de la disponibilité des services Xepay : API, dashboard et paiements." }
};

function updateSeo(path) {
  const normalized = normalize(path);
  const data = SEO[normalized] || SEO["/accueil"];
  const canonicalPath = normalized === "/" ? "/accueil" : normalized;
  const canonicalUrl = "https://www.xepay.finance" + canonicalPath;
  document.title = data.title;
  const setMeta = (selector, attributes, content) => {
    let element = document.head.querySelector(selector);
    if (!element) {
      element = document.createElement("meta");
      Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, value));
      document.head.appendChild(element);
    }
    element.setAttribute("content", content);
  };
  setMeta('meta[name="description"]', { name: "description" }, data.description);
  setMeta('meta[property="og:title"]', { property: "og:title" }, data.title);
  setMeta('meta[property="og:description"]', { property: "og:description" }, data.description);
  setMeta('meta[property="og:url"]', { property: "og:url" }, canonicalUrl);
  setMeta('meta[name="twitter:title"]', { name: "twitter:title" }, data.title);
  setMeta('meta[name="twitter:description"]', { name: "twitter:description" }, data.description);
  let canonical = document.head.querySelector('link[rel="canonical"]');
  if (!canonical) {
    canonical = document.createElement("link");
    canonical.setAttribute("rel", "canonical");
    document.head.appendChild(canonical);
  }
  canonical.setAttribute("href", canonicalUrl);
}

const root = document.getElementById("marketing-view");

function normalize(path) {
  path = path.replace(/\/$/, "");
  return path === "" ? "/accueil" : path;
}

function setActiveLink(path) {
  document.querySelectorAll(".nav-links a[data-route], .nav-plain-link[data-route]").forEach((a) => {
    a.classList.toggle("active-link", a.getAttribute("href") === path);
  });
}

let observer = null;
function observeReveals() {
  if (observer) observer.disconnect();
  observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("visible");
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });
  root.querySelectorAll(".reveal").forEach((el) => observer.observe(el));
}

let currentCleanup = null;

// `hash` (ex: "#liens-de-paiement") : fait défiler en douceur jusqu'à la
// section correspondante une fois la vue rendue, au lieu de remonter en
// haut de page - permet à chaque lien de nav/footer de mener vers
// l'espace propre à sa fonctionnalité plutôt que vers le haut de
// /fonctionnalite à chaque fois (voir marketing.html, data-nav-dropdown
// "produits").
function renderRoute(path, { scroll = true, hash = "" } = {}) {
  if (typeof currentCleanup === "function") {
    try { currentCleanup(); } catch (err) { console.error(err); }
  }
  currentCleanup = null;

  const route = ROUTES[normalize(path)] || ROUTES["/accueil"];
  root.innerHTML = route.render();
  updateSeo(path);
  setActiveLink(normalize(path));
  observeReveals();
  if (typeof route.mount === "function") {
    const result = route.mount(root);
    if (typeof result === "function") currentCleanup = result;
  }
  if (!scroll) return;
  if (hash) {
    requestAnimationFrame(() => {
      const target = document.getElementById(hash.slice(1));
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
      else window.scrollTo(0, 0);
    });
  } else {
    window.scrollTo(0, 0);
  }
}

function isInternalRoute(href) {
  try {
    const url = new URL(href, window.location.origin);
    if (url.origin !== window.location.origin) return false;
    return Object.prototype.hasOwnProperty.call(ROUTES, normalize(url.pathname));
  } catch {
    return false;
  }
}

// Intercepte tout lien interne vers une route connue (nav, footer, CTA
// dans le contenu des vues) - pas besoin d'un attribut dédié sur chaque
// lien, seul le chemin compte. Les liens vers /login, /signup, mailto:,
// pages légales etc. ne matchent aucune route et suivent leur navigation
// normale (pages séparées, volontairement hors de ce SPA). "#" (liens
// "à venir" du footer/des dropdowns de nav) est explicitement ignoré :
// sinon son pathname résout sur la page courante, qui matche souvent une
// route connue, et déclenche un renderRoute() inutile.
document.addEventListener("click", (e) => {
  const a = e.target.closest("a");
  if (!a) return;
  const href = a.getAttribute("href");
  if (!href || href === "#" || !isInternalRoute(href)) return;
  e.preventDefault();
  const url = new URL(href, window.location.origin);
  const samePage = url.pathname === window.location.pathname;
  if (!samePage || url.hash !== window.location.hash) {
    history.pushState({}, "", url.pathname + url.hash);
  }
  // Même page, juste une ancre différente (ex: deux liens "Produits" qui
  // mènent tous les deux vers /fonctionnalite) : la vue est déjà rendue,
  // un simple défilement suffit - pas besoin de tout re-rendre.
  if (samePage && url.hash) {
    const target = document.getElementById(url.hash.slice(1));
    if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
  } else {
    renderRoute(url.pathname, { hash: url.hash });
  }
  const navLinks = document.querySelector(".nav-links");
  const hamburger = document.querySelector(".nav-hamburger");
  if (navLinks) navLinks.classList.remove("open");
  if (hamburger) hamburger.classList.remove("open");
});

window.addEventListener("popstate", () => renderRoute(window.location.pathname, { scroll: false }));

renderRoute(window.location.pathname, { hash: window.location.hash });

const hamburger = document.querySelector(".nav-hamburger");
const navLinks = document.querySelector(".nav-links");
if (hamburger && navLinks) {
  hamburger.addEventListener("click", () => {
    navLinks.classList.toggle("open");
    hamburger.classList.toggle("open");
  });
}

// Dropdowns de nav ("Produits", "Ressources") : s'ouvrent au survol
// (clic toujours supporté, pour le tactile/clavier), un seul ouvert à la
// fois, fermeture avec un petit délai (pour tolérer le trajet de la
// souris entre le lien et le panneau) à la sortie, au clic en dehors,
// à l'Échap, ou en cliquant un lien du panneau.
const navDropdowns = Array.from(document.querySelectorAll(".nav-dropdown"));
const CLOSE_DELAY_MS = 150;
let closeTimeoutId = null;

// Floute le reste de la page (#marketing-view, footer) tant qu'un
// dropdown est ouvert - cf. règle CSS "body.nav-dropdown-open".
function syncNavDropdownBlur() {
  const anyOpen = navDropdowns.some((dropdown) => dropdown.classList.contains("is-open"));
  document.body.classList.toggle("nav-dropdown-open", anyOpen);
}

function cancelScheduledClose() {
  if (closeTimeoutId !== null) {
    clearTimeout(closeTimeoutId);
    closeTimeoutId = null;
  }
}

function openNavDropdown(dropdown, trigger, panel) {
  cancelScheduledClose();
  if (dropdown.classList.contains("is-open")) return;
  closeAllNavDropdowns();
  dropdown.classList.add("is-open");
  trigger.setAttribute("aria-expanded", "true");
  panel.hidden = false;
  syncNavDropdownBlur();
}

function closeNavDropdown(dropdown) {
  dropdown.classList.remove("is-open");
  dropdown.querySelector(".nav-dropdown-trigger")?.setAttribute("aria-expanded", "false");
  const panel = dropdown.querySelector(".nav-dropdown-panel");
  if (panel) panel.hidden = true;
  syncNavDropdownBlur();
}

function closeAllNavDropdowns() {
  navDropdowns.forEach(closeNavDropdown);
}

function scheduleClose(dropdown) {
  cancelScheduledClose();
  closeTimeoutId = setTimeout(() => {
    closeTimeoutId = null;
    closeNavDropdown(dropdown);
  }, CLOSE_DELAY_MS);
}

navDropdowns.forEach((dropdown) => {
  const trigger = dropdown.querySelector(".nav-dropdown-trigger");
  const panel = dropdown.querySelector(".nav-dropdown-panel");
  if (!trigger || !panel) return;

  trigger.addEventListener("mouseenter", () => openNavDropdown(dropdown, trigger, panel));
  panel.addEventListener("mouseenter", cancelScheduledClose);
  trigger.addEventListener("mouseleave", () => scheduleClose(dropdown));
  panel.addEventListener("mouseleave", () => scheduleClose(dropdown));

  trigger.addEventListener("click", () => {
    if (dropdown.classList.contains("is-open")) {
      cancelScheduledClose();
      closeNavDropdown(dropdown);
    } else {
      openNavDropdown(dropdown, trigger, panel);
    }
  });

  panel.addEventListener("click", (e) => {
    if (e.target.closest("a")) closeNavDropdown(dropdown);
  });
});

if (navDropdowns.length) {
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".nav-dropdown")) closeAllNavDropdowns();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAllNavDropdowns();
  });
}

// Bouton "Dashboard" : le lien cible /dash/workspace/me/ directement (pas
// /dashboard.html) - vercel.json réécrit tout /dash/(.*) vers
// dashboard.html, et resolveEntryPath() (spa/app.js) ne fait son
// history.replaceState vers /dash/workspace/{id}/ que si l'URL d'entrée
// ne commence PAS déjà par /dash/ : cibler /dash/workspace/me/ dès le nav
// marketing évite donc tout passage visible par /dashboard.html, même
// pour un visiteur déjà connecté.
//
// Pour un visiteur NON connecté en revanche, ce routage direct n'aide pas
// : le cookie de session est host-only sur api.xepay.finance
// (backend/auth.py, set_session_cookies - sans attribut Domain, envoyé au
// host ciblé par la requête quelle que soit l'origine émettrice), et le
// CORS autorise déjà les requêtes avec credentials depuis
// www.xepay.finance (backend/main.py, allow_credentials=True) : on
// vérifie donc la vraie session AVANT de naviguer, pour router
// directement vers /login plutôt que vers le dashboard dans ce cas.
{
  const dashboardLink = document.querySelector('a[href="https://app.xepay.finance/dash/workspace/me/"]');
  if (dashboardLink) {
    fetch("https://api.xepay.finance/me", { credentials: "include" })
      .then((res) => {
        if (!res.ok) dashboardLink.setAttribute("href", "/login");
      })
      .catch(() => {
        dashboardLink.setAttribute("href", "/login");
      });
  }
}

// Pluie des marges latérales (marketing/pluie.js, maquettes/pluie/) -
// remplace les points reliés (mountGutterBg/globe-bg.js, retiré).
// Lancée UNE SEULE FOIS ici, à l'arrivée sur la page marketing : ses
// deux canvas .xp-pluie se créent eux-mêmes (document.body.prepend),
// pas besoin de les poser dans chaque shell statique. Elle reste donc
// en place d'une route à l'autre sans être détruite et reconstruite à
// chaque navigation (jamais plus de deux canvas .xp-pluie puisqu'elle
// n'est appelée qu'une fois par chargement de page) ; "pagehide" est le
// seul moment où l'on quitte vraiment une page marketing côté client
// (navigation interne = même page, pas de rechargement), d'où l'appel
// de la fonction de retrait à ce moment plutôt qu'à chaque route.
const arreterPluie = lancerPluie();
addEventListener("pagehide", () => arreterPluie());
