// Bandeau "prochaine étape d'activation" — demande du 2026-11-27 :
// "lorsqu'il crée sa LLC, est-ce qu'il y a une alerte qui lui dit les
// onboardings qu'il doit faire pour commencer à recevoir les paiements
// de ses clients... et pour activer les retraits de ses fonds vers son
// compte bancaire local UEMOA ?" - avant ce chantier, la réponse était
// non : une fois la LLC formée, le bandeau llcBanner.js disparaît et
// rien ne prend le relais.
//
// Mutuellement exclusif avec llcBanner.js (celui-ci exige une société
// formée, l'autre son contraire) - jamais visibles en même temps,
// mais partage son créneau (juste sous #top-banner) et le même
// mécanisme d'offset partagé (voir shared/topBannerStack.js).
//
// 3 étapes SÉQUENTIELLES, dans l'ordre métier confirmé par l'utilisateur
// le 2026-11-27 (jamais Stripe Connect en premier) :
//   1. Récupérer les coordonnées bancaires USD du wallet Verto (GET
//      /verto/status -> usd_account_number) - c'est CE compte qui sert
//      de destination de payout externe à Stripe (Stripe interdit à la
//      plateforme de le faire à sa place, voir models.py).
//   2. Ajouter ce compte USD dans le Dashboard Stripe Express pour
//      activer l'encaissement ET le virement (GET /stripe/status ->
//      charges_enabled && payouts_enabled).
//   3. Enregistrer la destination finale, locale UEMOA, dans Verto
//      (GET /verto/status -> beneficiary_registered) - dernière étape
//      avant de pouvoir réellement déclencher un retrait.
//
// Aligné avec le partenariat Verto encore en cours de finalisation
// (2026-11-27) : construit dès maintenant (UI/UX de la colonne
// vertébrale "payout UEMOA" du produit), indépendamment de
// VERTO_ENABLED - ce flag ne bloque que les actions d'ÉCRITURE
// (routes/verto.py), jamais GET /verto/status, lu ici en lecture seule.
import { fetchLlcStatus } from "./llcStatus.js";
import { apiFetch } from "../core/apiClient.js";
import { navigate } from "../core/router.js";
import { getWorkspaceId } from "../core/state.js";
import { applyTopStackOffset, initTopStackResizeListener } from "./topBannerStack.js";

const STEPS = {
  verto: {
    icon: "fa-solid fa-building-columns",
    title: "Récupérez vos coordonnées bancaires USD",
    sub: "Avant d'activer Stripe Connect, générez le compte bancaire USD dédié (Verto) qui servira de destination à vos virements Stripe - c'est ce compte que vous ajouterez ensuite dans votre Dashboard Stripe Express.",
    ctaLabel: "Récupérer mes coordonnées",
    ctaTarget: "parametres/retraits",
  },
  stripe: {
    icon: "fa-brands fa-stripe",
    title: "Activez votre compte Stripe Connect",
    sub: "Ajoutez votre compte bancaire USD dans votre Dashboard Stripe Express et complétez votre vérification d'identité pour commencer à encaisser les paiements de vos clients et activer vos virements.",
    ctaLabel: "Activer Stripe Connect",
    ctaTarget: "parametres/stripe",
  },
  uemoa: {
    icon: "fa-solid fa-money-bill-transfer",
    title: "Enregistrez votre compte bancaire local",
    sub: "Dernière étape : enregistrez votre compte bancaire local (Bénin, Burkina Faso, Côte d'Ivoire, Niger, Sénégal ou Togo) pour pouvoir retirer vos fonds vers votre banque.",
    ctaLabel: "Enregistrer mon compte local",
    ctaTarget: "parametres/retraits",
  },
  // 4e étape, facultative (2026-12-29) : contrairement aux trois
  // précédentes, aucune fonctionnalité n'en dépend - seul le rendu de
  // Checkout/factures change (voir stripe_branding_service.py). D'où le
  // bouton "Plus tard" (skippable:true), absent des 3 autres étapes, et
  // un skip par onglet de navigateur (sessionStorage) plutôt que
  // définitif : la relance reste "tant que le branding est vide",
  // demande explicite, pas "tant que l'utilisateur ne l'a pas fermée une
  // fois".
  branding: {
    icon: "fa-solid fa-palette",
    title: "Ajoutez votre marque",
    sub: "Posez votre logo et vos couleurs : vos clients les verront sur Checkout et sur vos factures, à la place de ceux de Xepay.",
    ctaLabel: "Ajouter mon logo",
    ctaTarget: "parametres/branding",
    skippable: true,
  },
};

const BRANDING_SKIP_KEY = "xepay:branding-banner-skip";

// Lecture seule, 3 appels indépendants (jamais un seul "état global"
// côté serveur) - tolère qu'un seul des 3 échoue (ex. rôle insuffisant
// pour /verto/status, réservé au propriétaire du workspace, voir
// permission_service.CAPABILITY_DEFAULTS["manage_stripe_account_config"])
// en masquant alors tout le bandeau : un non-owner ne peut agir sur
// aucune de ces 3 étapes, aucune raison de l'en notifier.
async function fetchOnboardingState() {
  const [stripeRes, vertoRes, brandingRes] = await Promise.all([
    apiFetch("/stripe/status"),
    apiFetch("/verto/status"),
    apiFetch("/stripe/connect/branding"),
  ]);
  if (!stripeRes.ok || !vertoRes.ok) {
    throw new Error("Statut d'onboarding indisponible.");
  }
  const [llc, stripe, verto] = await Promise.all([
    fetchLlcStatus(),
    stripeRes.json(),
    vertoRes.json(),
  ]);
  // brandingRes best-effort : un échec (ex. compte Stripe pas encore créé)
  // ne doit pas casser les 3 étapes précédentes, juste faire sauter la 4e.
  const branding = brandingRes.ok ? await brandingRes.json() : null;
  return { llc, stripe, verto, branding };
}

function nextStepKey({ llc, stripe, verto, branding }) {
  if (llc.status !== "completed") return null; // Pris en charge par llcBanner.js.
  if (!verto.usd_account_number) return "verto";
  const stripeReady = Boolean(stripe.stripe && stripe.stripe.charges_enabled && stripe.stripe.payouts_enabled);
  if (!stripeReady) return "stripe";
  if (!verto.beneficiary_registered) return "uemoa";
  const brandingEmpty = branding && !branding.icon && !branding.logo && !branding.primary_color && !branding.secondary_color;
  if (brandingEmpty && !sessionStorage.getItem(BRANDING_SKIP_KEY)) return "branding";
  return null; // Les 3 étapes obligatoires (+ le branding, sauf "Plus tard") sont faites.
}

export async function initPostLlcOnboardingBanner() {
  if (document.getElementById("post-llc-onboarding-banner")) return;

  document.body.insertAdjacentHTML(
    "afterbegin",
    `<div id="post-llc-onboarding-banner" class="top-stack-banner" style="display:none;"></div>`
  );
  initTopStackResizeListener();
  await refreshPostLlcOnboardingBanner();
}

// Réévalue l'étape à afficher sans recréer l'élément - appelé par
// llcBanner.js juste après la déclaration "j'ai déjà une société" : celle-ci
// fait passer llcStatus à "completed", donc ce bandeau a désormais quelque
// chose à montrer, alors que initPostLlcOnboardingBanner() a déjà tourné au
// démarrage (et ressortirait immédiatement sur son garde d'élément).
export async function refreshPostLlcOnboardingBanner() {
  const existing = document.getElementById("post-llc-onboarding-banner");
  if (!existing) return;
  // Reparti de masqué : sans ça, une réévaluation qui ne trouve plus
  // d'étape à afficher laisserait l'ancien contenu visible.
  existing.style.display = "none";

  let state;
  try {
    state = await fetchOnboardingState();
  } catch (err) {
    applyTopStackOffset();
    return;
  }

  const key = nextStepKey(state);
  if (!key) {
    applyTopStackOffset();
    return;
  }

  const step = STEPS[key];
  const el = document.getElementById("post-llc-onboarding-banner");
  el.style.display = "flex";
  el.innerHTML = `
    <div id="post-llc-onboarding-banner-icon"><i class="${step.icon}"></i></div>
    <div id="post-llc-onboarding-banner-body">
      <div id="post-llc-onboarding-banner-title">${step.title}</div>
      <p id="post-llc-onboarding-banner-sub">${step.sub}</p>
    </div>
    <button type="button" id="post-llc-onboarding-banner-cta">${step.ctaLabel}</button>
    ${step.skippable ? `<button type="button" id="post-llc-onboarding-banner-skip">Plus tard</button>` : ""}
  `;
  document.getElementById("post-llc-onboarding-banner-cta").addEventListener("click", () => {
    navigate(`/dash/workspace/${encodeURIComponent(getWorkspaceId())}/${step.ctaTarget}`);
  });
  if (step.skippable) {
    document.getElementById("post-llc-onboarding-banner-skip").addEventListener("click", () => {
      sessionStorage.setItem(BRANDING_SKIP_KEY, "1");
      refreshPostLlcOnboardingBanner();
    });
  }

  applyTopStackOffset();
}
