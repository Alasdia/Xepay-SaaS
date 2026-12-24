// Maquette animée du bloc "Paiement en ligne" de la vue Fonctionnalités.
//
// Illustration marketing composée : la boutique et le tableau de bord
// sont dessinés et fictifs (example.com), tandis que la page de paiement
// est faite de DEUX CAPTURES du vrai checkout Xepay en mode test. Le
// temps est condensé, et le raccourci de mise en scène assumé est la
// ligne qui apparaît dans le tableau de bord juste après le paiement -
// dans le produit, le marchand actualise pour la voir.
//
// Ce sur quoi la mise en scène ne triche PAS, vérifié dans le code :
// - la page de paiement est une page Stripe DISTINCTE du site du
//   marchand : ce sont deux CAPTURES du vrai checkout Xepay en mode
//   test, le formulaire carte puis l'étape Link. L'e-mail et le numéro
//   de téléphone de la seconde ont été caviardés dans le fichier image
//   lui-même - une mosaïque, pas un flou CSS qui se désactive d'un clic.
// - le statut affiché est "Payé", le libellé réel de la colonne
//   (statusMap dans spa/views/transactions.js). Les chips de filtre
//   disent "Réussi" pour la même valeur - c'est la colonne qui est
//   illustrée ici.
//
// L'animation ne tourne que lorsque la maquette est visible, et
// prefers-reduced-motion la laisse sur son état final, qui est celui posé
// dans le balisage.

export function mountCheckoutFlow(root = document) {
  const scene = root.querySelector("[data-xpf-scene]");
  if (!scene) return () => {};

  const count = scene.querySelector("[data-xpf-count]");
  // Le total final est lu depuis le DOM plutôt qu'écrit ici : le balisage
  // reste la seule source de vérité, et l'état rendu sans JavaScript est
  // exactement celui que l'animation reconstitue à la fin de chaque cycle.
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
      // Les cinq états sont conservés ; seul ce qu'ils affichent a changé
      // depuis que la page de paiement est faite de captures réelles :
      //   shop    -> la boutique du marchand
      //   stripe  -> capture 1, le formulaire carte du checkout
      //   pending -> capture 2, l'étape Link
      //   paid    -> la confirmation
      //   done    -> la confirmation, et la ligne rejoint le tableau
      // Les durées sont allongées en conséquence : il n'y a plus de saisie
      // à animer, et une capture demande d'être regardée plus longtemps
      // qu'un champ qui se remplit.
      scene.dataset.xpfStep = "shop";
      if (count) count.textContent = countFrom;
      await wait(1900);
      if (stopped()) return;

      scene.dataset.xpfStep = "stripe";
      await wait(2600);
      if (stopped()) return;

      scene.dataset.xpfStep = "pending";
      await wait(2600);
      if (stopped()) return;

      scene.dataset.xpfStep = "paid";
      await wait(900);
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
