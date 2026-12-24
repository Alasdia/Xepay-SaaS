// Maquette animée du bloc "Paiement en ligne" de la vue Fonctionnalités.
//
// Illustration marketing composée : le tableau de bord est dessiné et
// fictif (example.com), tandis que l'écran du téléphone est une CAPTURE
// du vrai checkout Xepay en mode test, dont les champs se remplissent
// par-dessus, suivie d'un écran de confirmation. Le temps est condensé, et le raccourci de mise en scène
// assumé est la ligne qui apparaît dans le tableau de bord juste après
// le paiement - dans le produit, le marchand actualise pour la voir.
//
// Ce sur quoi la mise en scène ne triche PAS, vérifié dans le code :
// - la page de paiement est une page Stripe DISTINCTE du site du
//   marchand : c'est une capture du vrai checkout Xepay en mode test.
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
  // Les quatre champs du formulaire, remplis l'un après l'autre par-
  // dessus la capture, dans l'ordre réel du parcours : e-mail, puis
  // numéro, expiration et CVC. Valeurs fictives (example.com) et carte
  // de TEST publique de Stripe, aucune donnée réelle.
  const fields = ["mail", "card", "exp", "cvc"].map((k) => scene.querySelector(`[data-xpf-f="${k}"]`));
  const CARD_VALUES = ["4242 4242 4242 4242", "05 / 29", "123"];
  const payBtn = scene.querySelector("[data-xpf-paybtn]");
  const okAmount = scene.querySelector("[data-xpf-ok-amount]");

  // Montant de la ligne qui va s'ajouter : chaque ligne révélable le
  // porte en data-xpf-row-amount. Le bouton de paiement et l'écran de
  // confirmation annoncent donc la somme qu'on verra atterrir juste
  // après dans le tableau.
  const rowFor = (n) => scene.querySelector(`.xpf-row--r${n}[data-xpf-row-amount]`);
  const amountFor = (n) => {
    const row = rowFor(n);
    return row ? row.dataset.xpfRowAmount : "";
  };
  // L'e-mail saisi est celui de la ligne qui va s'ajouter, lu dans sa
  // première cellule : on ne peut donc pas taper une adresse et en voir
  // atterrir une autre dans le tableau.
  const mailFor = (n) => {
    const row = rowFor(n);
    const cell = row && row.querySelector("span");
    return cell ? cell.textContent.trim() : "";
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
      const montant = amountFor(rows + 1);

      // Capture : on remplit e-mail, numéro, MM/AA puis CVC, et on appuie sur
      // Payer. Le bouton porte le montant de la ligne qui va s'ajouter,
      // donc l'écran annonce la somme qu'on verra atterrir juste après.
      fields.forEach((f) => {
        if (!f) return;
        f.textContent = "";
        f.classList.remove("xpf-type--on");
      });
      if (payBtn) {
        payBtn.className = "xpf-paybtn";
        payBtn.textContent = montant ? `Payer ${montant}` : "Payer";
      }
      scene.dataset.xpfStep = "stripe";
      await wait(420);
      if (stopped()) return;

      const valeurs = [mailFor(rows + 1) || "client@example.com", ...CARD_VALUES];
      for (let i = 0; i < fields.length; i++) {
        const f = fields[i];
        if (!f) continue;
        f.classList.add("xpf-type--on");
        for (let c = 1; c <= valeurs[i].length; c++) {
          if (stopped()) return;
          f.textContent = valeurs[i].slice(0, c);
          await wait(45);
        }
        f.classList.remove("xpf-type--on");
        await wait(150);
        if (stopped()) return;
      }

      if (payBtn) payBtn.classList.add("xpf-paybtn--press");
      await wait(260);
      if (stopped()) return;

      scene.dataset.xpfStep = "pending";
      if (payBtn) payBtn.classList.add("xpf-paybtn--wait");
      await wait(1200);
      if (stopped()) return;

      scene.dataset.xpfStep = "paid";
      // La confirmation reprend le montant du paiement qui vient d'être
      // joué, et non une valeur figée dans le balisage.
      if (okAmount && montant) okAmount.textContent = montant;
      await wait(800);
      if (stopped()) return;
      scene.dataset.xpfStep = "done";
      setRows(rows + 1);
      await wait(2600);
    }
  }

  // play() est asynchrone : sans ce garde-fou, la moindre exception
  // devient une promesse rejetée que personne n'écoute, et la maquette
  // se fige sur son état de départ sans le moindre message. C'est
  // exactement ce qui est arrivé le 2026-12-24 quand amountFor a été
  // supprimée par erreur alors que la boucle l'appelait encore.
  function run() {
    play().catch((err) => {
      console.error("[checkoutFlow] animation interrompue :", err);
    });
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
      if (visible) run();
      else runId++;
    },
    { threshold: 0.15 }
  );
  observer.observe(scene);

  return function cleanup() {
    runId++;
    observer.disconnect();
  };
}
