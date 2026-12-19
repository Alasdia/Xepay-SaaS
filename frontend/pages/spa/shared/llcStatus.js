// Source de vérité de l'état "le marchand a-t-il une LLC américaine ?",
// lue par llcBanner.js et postLlcOnboardingBanner.js.
//
// Remplace fetchBuildnessStatus (shared/buildnessStatus.js, supprimé avec
// le produit Buildness) : c'est ICI que l'iFrame doola viendra se brancher.
// Tant qu'elle n'est pas en place, aucune source ne permet de savoir si le
// marchand a formé sa société - on renvoie donc "not_started", ce qui
// affiche le bandeau "il vous faut une LLC" et garde
// postLlcOnboardingBanner masqué, exactement comme avant quand aucun
// dossier n'avait été lancé.
//
// Les deux bandeaux restent ainsi mutuellement exclusifs : tant que la LLC
// n'est pas formée, inutile de lister les étapes d'activation Stripe/Verto
// qui viennent après.
export async function fetchLlcStatus() {
  return { status: "not_started" };
}
