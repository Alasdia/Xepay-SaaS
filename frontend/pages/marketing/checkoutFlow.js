// Maquette animée du bloc "Paiement en ligne" de la vue Fonctionnalités.
//
// C'est une ILLUSTRATION marketing, pas une capture : boutique, clients
// et montants sont fictifs (example.com), l'interface est simplifiée, et
// le temps est condensé. Le raccourci de mise en scène assumé est la
// ligne qui apparaît dans le tableau de bord juste après le paiement -
// dans le produit, le marchand actualise pour la voir.
//
// Ce sur quoi la mise en scène ne triche PAS, vérifié dans le code :
// - la page de paiement est une page Stripe DISTINCTE du site du
//   marchand, et elle ne porte ni son logo ni ses couleurs. Le branding
//   marchand ne s'applique qu'aux direct charges ; en destination charge
//   c'est celui de la plateforme qui sort (voir l'en-tête de
//   services/stripe_branding_service.py).
// - le statut affiché est "Payé", le libellé réel de la colonne
//   (statusMap dans spa/views/transactions.js). Les chips de filtre
//   disent "Réussi" pour la même valeur - c'est la colonne qui est
//   illustrée ici.
//
// L'animation ne tourne que lorsque la maquette est visible, et
// prefers-reduced-motion la laisse sur son état final, qui est celui posé
// dans le balisage.

const TYPE_MS = 55;

export function mountCheckoutFlow(root = document) {
  const scene = root.querySelector("[data-xpf-scene]");
  if (!scene) return () => {};

  const field = scene.querySelector("[data-xpf-card]");
  const caret = scene.querySelector("[data-xpf-caret]");
  const count = scene.querySelector("[data-xpf-count]");
  // Le numéro de carte et le total final sont lus depuis le DOM plutôt
  // qu'écrits ici : le balisage reste la seule source de vérité, et
  // l'état rendu sans JavaScript est exactement celui que l'animation
  // reconstitue à la fin de chaque cycle.
  const cardText = field ? field.textContent.trim() : "";
  const countTo = count ? count.textContent.trim() : "";
  const countFrom = String(Math.max(0, (parseInt(countTo, 10) || 1) - 1));

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  let runId = 0;
  let playing = false;

  async function play() {
    const id = ++runId;
    const stopped = () => id !== runId;

    while (!stopped()) {
      // 1. La cliente est sur la boutique du marchand.
      scene.dataset.xpfStep = "shop";
      if (field) field.textContent = "";
      if (caret) caret.hidden = true;
      if (count) count.textContent = countFrom;
      await wait(2000);
      if (stopped()) return;

      // 2. Page Stripe, saisie de la carte.
      scene.dataset.xpfStep = "stripe";
      await wait(650);
      if (stopped()) return;
      if (caret) caret.hidden = false;
      for (let i = 1; i <= cardText.length; i++) {
        if (stopped()) return;
        field.textContent = cardText.slice(0, i);
        await wait(TYPE_MS);
      }
      if (caret) caret.hidden = true;
      await wait(450);
      if (stopped()) return;

      // 3. Traitement, confirmation, puis la ligne rejoint le tableau.
      scene.dataset.xpfStep = "pending";
      await wait(1000);
      if (stopped()) return;
      scene.dataset.xpfStep = "paid";
      await wait(700);
      if (stopped()) return;
      scene.dataset.xpfStep = "done";
      if (count) count.textContent = countTo;
      await wait(4200);
    }
  }

  if (reduceMotion) return () => {};

  const observer = new IntersectionObserver(
    (entries) => {
      const visible = entries.some((e) => e.isIntersecting);
      if (visible === playing) return;
      playing = visible;
      // Incrémenter runId suffit à faire sortir la boucle : chaque await
      // vérifie stopped() au réveil, donc aucun timer ne survit à la
      // sortie de l'écran ni au changement de route.
      if (visible) play();
      else runId++;
    },
    { threshold: 0.3 }
  );
  observer.observe(scene);

  return function cleanup() {
    runId++;
    observer.disconnect();
  };
}
