// Source de vérité de l'état "le marchand a-t-il une société américaine ?",
// lue par llcBanner.js et postLlcOnboardingBanner.js.
//
// CORRIGÉ le 2026-12-31 (signalé par l'utilisateur : le bandeau ne
// disparaissait jamais après une vraie formation de LLC) - Buildness a
// été restauré (voir backend/routes/buildness.py) depuis que ce fichier
// a été écrit le 19 décembre, mais ne lisait toujours QUE la DÉCLARATION
// du marchand (profiles.llc_self_declared, bouton "J'ai déjà une
// société"), jamais le vrai statut du dossier - "completed" côté
// Buildness ne faisait donc rien ici. "completed" signifie maintenant
// société FORMÉE PAR XEPAY (BuildnessCompany.status) OU déclarée par le
// marchand (il en avait déjà une) - les deux sont des preuves valables,
// jamais l'une exclusive de l'autre.
//
// Les deux bandeaux restent mutuellement exclusifs : tant que rien n'est
// déclaré/formé, inutile de lister les étapes d'activation Stripe/Verto
// qui viennent après.
import { apiFetch } from "../core/apiClient.js";
import { fetchBuildnessStatus } from "./buildnessStatus.js";

// Mémoïsé : llcBanner et postLlcOnboardingBanner s'initialisent tous les
// deux au démarrage de l'app et liraient sinon /profile deux fois pour la
// même réponse. Invalidé par setLlcDeclared, jamais expiré autrement - un
// rechargement de page suffit à repartir de zéro.
let _cache = null;

export async function fetchLlcStatus() {
  if (_cache) return _cache;
  const res = await apiFetch("/profile");
  if (!res.ok) throw new Error("Statut de la société indisponible.");
  const profile = await res.json();

  // GET /buildness/status exige manage_company_formation (owner par
  // défaut, personnalisable) - un membre non-owner y reçoit un 403,
  // jamais une raison de bloquer TOUT le bandeau pour lui : on retombe
  // alors silencieusement sur la seule déclaration, déjà fiable pour cet
  // usage (masquer/montrer un bandeau, pas une preuve légale).
  let buildnessCompleted = false;
  try {
    const buildness = await fetchBuildnessStatus();
    buildnessCompleted = buildness.status === "completed";
  } catch (err) {
    // 403, panne temporaire de doola, etc. - jamais bloquant ici.
  }

  _cache = { status: (buildnessCompleted || profile.llc_self_declared) ? "completed" : "not_started" };
  return _cache;
}

// Appelé par le bouton "J'ai déjà une société". Lève si l'appel échoue -
// l'appelant doit laisser le bandeau en place plutôt que de le masquer
// sur une déclaration qui n'a pas été enregistrée.
export async function setLlcDeclared() {
  // body en objet simple, jamais une chaîne déjà sérialisée : apiFetch ne
  // pose Content-Type: application/json que dans le premier cas (voir
  // buildRequest), et FastAPI rejetterait un corps sans ce header.
  const res = await apiFetch("/profile", {
    method: "PATCH",
    body: { llc_self_declared: true },
  });
  if (!res.ok) throw new Error("Déclaration non enregistrée.");
  _cache = { status: "completed" };
}
