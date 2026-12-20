// Source de vérité de l'état "le marchand a-t-il une société américaine ?",
// lue par llcBanner.js et postLlcOnboardingBanner.js.
//
// Remplace fetchBuildnessStatus (shared/buildnessStatus.js, supprimé avec
// le produit Buildness) : c'est ICI que l'iFrame doola viendra se brancher.
//
// En attendant, la seule source est la DÉCLARATION du marchand
// (profiles.llc_self_declared, posée par le bouton "J'ai déjà une société"
// du bandeau) - Xepay ne forme plus de société et n'a aucun moyen de
// vérifier quoi que ce soit. "completed" signifie donc "il affirme en
// avoir une", pas "c'est vérifié".
//
// Les deux bandeaux restent mutuellement exclusifs : tant que rien n'est
// déclaré, inutile de lister les étapes d'activation Stripe/Verto qui
// viennent après.
import { apiFetch } from "../core/apiClient.js";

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
  _cache = { status: profile.llc_self_declared ? "completed" : "not_started" };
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
