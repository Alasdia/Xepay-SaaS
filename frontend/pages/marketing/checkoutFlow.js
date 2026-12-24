// Maquette animée du bloc "Paiement en ligne" de la vue Fonctionnalités.
//
// Illustration marketing composée : le tableau de bord est dessiné et
// fictif (example.com), tandis que l'écran du téléphone est fait de DEUX
// CAPTURES du vrai checkout Xepay en mode test, suivies d'un écran de
// confirmation. Le temps est condensé, et le raccourci de mise en scène
// assumé est la ligne qui apparaît dans le tableau de bord juste après
// le paiement - dans le produit, le marchand actualise pour la voir.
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
  // Le tableau compte huit lignes, dont quatre toujours visibles. Les
  // quatre suivantes se révèlent une par paiement : 4, 5, 6, 7, 8, puis
  // retour à 4. Le compteur "Réussis" vaut toujours le nombre de lignes
  // affichées. Les bornes sont lues depuis le balisage - l'état rendu
  // sans JavaScript (8 lignes, compteur à 8) est ainsi exactement celui
  // que l'animation atteint en fin de cycle.
  const ROWS_MIN = 4;
  const ROWS_MAX = parseInt(scene.dataset.xpfRows, 10) || 8;
  let rows = ROWS_MAX;

  // Le montant affiché sur le téléphone est celui de la ligne qui va
  // s'ajouter : chaque ligne révélable porte le sien en
  // data-xpf-row-amount. Le téléphone annonce donc toujours le paiement
  // qu'on verra atterrir dans le tableau juste après.
  const amountEl = scene.querySelector("[data-xpf-amount]");
  const typeEl = scene.querySelector("[data-xpf-type]");
  const payBtn = scene.querySelector("[data-xpf-paybtn]");
  const CARD = "4242 4242 4242 4242";
  const amountFor = (n) => {
    const row = scene.querySelector(`.xpf-row--r${n}[data-xpf-row-amount]`);
    return row ? row.dataset.xpfRowAmount : "";
  };

  function setRows(n) {
    rows = n;
    scene.dataset.xpfRows = String(n);
    if (count) count.textContent = String(n);
  }

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  let runId = 0;
  let playing = false;

  async function play() {
    const id = ++runId;
    const stopped = () => id !== runId;

    while (!stopped()) {
      // Quatre états : le téléphone démarre directement sur le checkout.
      //   stripe  -> capture 1, le formulaire carte avec le montant
      //   pending -> capture 2, l'étape Link
      //   paid    -> la confirmation
      //   done    -> la confirmation, et une ligne rejoint le tableau
      // Chaque paiement ajoute une ligne. Au huitième, on repart de
      // quatre : le tableau respire sans jamais changer de hauteur,
      // celle-ci étant figée en CSS sur huit lignes.
      if (rows >= ROWS_MAX) setRows(ROWS_MIN);
      // Le montant est posé AVANT l'affichage de la capture, sinon on
      // verrait l'ancien pendant la transition d'opacité.
      const montant = amountFor(rows + 1);
      if (amountEl && montant) amountEl.textContent = montant;

      // Capture 1 : on saisit le numéro, puis on appuie sur Payer. Le
      // bouton porte le montant de la ligne qui va s'ajouter, comme la
      // capture 2 sur desktop - les deux écrans annoncent donc la même
      // somme que celle qu'on verra atterrir dans le tableau.
      if (typeEl) {
        typeEl.textContent = "";
        typeEl.classList.remove("xpf-type--done");
      }
      if (payBtn) {
        payBtn.classList.remove("xpf-paybtn--press");
        payBtn.textContent = montant ? `Payer ${montant}` : "Payer";
      }
      scene.dataset.xpfStep = "stripe";
      await wait(450);
      if (stopped()) return;

      for (let i = 1; i <= CARD.length; i++) {
        if (stopped()) return;
        if (typeEl) typeEl.textContent = CARD.slice(0, i);
        await wait(55);
      }
      if (typeEl) typeEl.classList.add("xpf-type--done");
      await wait(350);
      if (stopped()) return;
      if (payBtn) payBtn.classList.add("xpf-paybtn--press");
      await wait(400);
      if (stopped()) return;

      scene.dataset.xpfStep = "pending";
      await wait(2200);
      if (stopped()) return;

      scene.dataset.xpfStep = "paid";
      await wait(800);
      if (stopped()) return;
      scene.dataset.xpfStep = "done";
      setRows(rows + 1);
      await wait(2600);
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
