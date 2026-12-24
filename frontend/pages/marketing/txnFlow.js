// Maquette animée du bloc "Suivez chaque paiement" de la vue Fonctionnalités.
//
// Illustration marketing : tableau dessiné, clients et montants fictifs
// (example.com), interface simplifiée. Le temps est condensé - trois
// paiements en une dizaine de secondes - et c'est le seul raccourci.
//
// Ce que la mise en scène ne s'autorise PAS, vérifié dans le code :
// - les statuts sont ceux de statusMap (spa/views/transactions.js) :
//   Payé, Remboursé, Échoué. Pas d'invention.
// - les filtres sont les KPI réels de la vue Paiements (transactions.js,
//   autour de la ligne 718) : Tous, Réussis, Remboursés, En échec. Il n'y
//   a pas de filtre "En attente" dans le produit, donc il n'y en a pas ici.
// - rien n'est écrit "en direct" ni "en temps réel" : l'arrivée des lignes
//   est une condensation de la mise en page, pas une promesse de produit.
//   Le marchand actualise pour voir ses nouveaux paiements.
// - les e-mails illustrés partent AU MARCHAND : le webhook les adresse à
//   user.email (routes/webhook/paiement.py), et leurs objets sont ceux
//   qu'envoie backend/services/email_service.py, au mot près.
// - chaque filtre écarte vraiment les lignes qui ne le concernent pas,
//   d'après le statut porté par la ligne elle-même : aucun chip n'est
//   décoratif.
//
// L'animation ne tourne que lorsque la maquette est visible, et
// prefers-reduced-motion la laisse sur l'état posé dans le balisage :
// six lignes, filtre "Tous", les trois e-mails affichés.

export function mountTxnFlow(root = document) {
  const scene = root.querySelector("[data-xqt-scene]");
  if (!scene) return () => {};

  // Trois lignes toujours là, trois qui arrivent. Les bornes viennent du
  // balisage pour que l'état sans JavaScript soit exactement celui que le
  // cycle atteint à la fin.
  const ROWS_MIN = 3;
  const ROWS_MAX = parseInt(scene.dataset.xqtRows, 10) || 6;

  const setRows = (n) => { scene.dataset.xqtRows = String(n); };
  const setFilter = (f) => { scene.dataset.xqtFilter = f; };

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  let runId = 0;
  let playing = false;

  async function play() {
    const id = ++runId;
    const stopped = () => id !== runId;

    while (!stopped()) {
      // Reprise du cycle : on revient à trois lignes, filtre sur "Tous".
      setFilter("tous");
      setRows(ROWS_MIN);
      await wait(900);
      if (stopped()) return;

      // Les paiements arrivent un par un, chacun avec son e-mail.
      for (let n = ROWS_MIN + 1; n <= ROWS_MAX; n++) {
        setRows(n);
        await wait(1500);
        if (stopped()) return;
      }

      // Puis le marchand passe d'un filtre à l'autre. Les lignes écartées
      // s'effacent sans quitter la grille, donc la hauteur ne bouge pas, et
      // le chip actif suit. L'ordre vient du balisage : si un filtre y est
      // ajouté ou retiré un jour, l'animation suit sans être retouchée.
      const filtres = [...scene.querySelectorAll("[data-xqt-chip]")]
        .map((chip) => chip.dataset.xqtChip)
        .filter((f) => f !== "tous");
      for (const filtre of filtres) {
        await wait(700);
        if (stopped()) return;
        setFilter(filtre);
        await wait(1900);
        if (stopped()) return;
      }
      await wait(700);
    }
  }

  // play() est asynchrone : sans ce garde-fou une exception devient une
  // promesse rejetée que personne n'écoute, et la maquette se fige sur son
  // état de départ sans le moindre message. Voir checkoutFlow.js.
  function run() {
    play().catch((err) => {
      console.error("[txnFlow] animation interrompue :", err);
    });
  }

  if (reduceMotion) return () => {};

  const observer = new IntersectionObserver(
    (entries) => {
      const visible = entries.some((e) => e.isIntersecting);
      if (visible === playing) return;
      playing = visible;
      // Incrémenter runId suffit à sortir de la boucle : chaque await
      // vérifie stopped() au réveil, donc aucun timer ne survit à la sortie
      // de l'écran ni au changement de route.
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
