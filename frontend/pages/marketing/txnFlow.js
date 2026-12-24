// Généré par maquettes/build-transactions.py — ne pas modifier à la main.
// Toute retouche se fait dans le script, qui réécrit aussi l'aperçu local,
// pour que les deux copies ne puissent pas diverger.
// Animation de la maquette. Discrète et bornée : les lignes arrivent, le
// curseur clique un filtre, le milieu du tableau défile, puis ça reprend.
//
// L'état posé dans le balisage est l'état FINAL - douze lignes, filtre
// "Tous". La classe .is-anim n'est ajoutée que si l'animation va vraiment
// jouer, donc sans JavaScript ou en animations réduites, le tableau
// s'affiche complet et figé.
export function mountTxnFlow(scene) {
  const N = parseInt(scene.dataset.xtrRows, 10);
  const chips = [...scene.querySelectorAll('[data-xtr-chip]')];
  const lignes = [...scene.querySelectorAll('tbody tr')];
  const scroll = scene.querySelector('[data-xtr-scroll]');
  const curseur = scene.querySelector('.xtr-cursor');
  const calme = matchMedia('(prefers-reduced-motion: reduce)');
  if (calme.matches) return () => {};

  const attendre = (ms) => new Promise((r) => setTimeout(r, ms));
  let id = 0, visible = false;

  const poser = (filtre) => {
    scene.dataset.xtrFilter = filtre || 'tous';
    chips.forEach((c) => c.classList.toggle('is-on', c.dataset.xtrChip === filtre));
    // Un vrai filtre retire les lignes ; la hauteur du panneau ne bouge
    // pas pour autant, elle est figée sur .xtr-scroll.
    lignes.forEach((l) => { l.hidden = Boolean(filtre) && l.dataset.xtrSt !== filtre; });
  };

  const viser = async (el, arrete) => {
    const a = scene.getBoundingClientRect(), b = el.getBoundingClientRect();
    curseur.style.opacity = '1';
    curseur.style.transform = `translate(${b.left - a.left + b.width / 2}px, ${b.top - a.top + b.height / 2}px)`;
    await attendre(620);
    if (arrete()) return;
    curseur.classList.add('is-click');
    await attendre(80);
    curseur.classList.remove('is-click');
  };

  // arrete : le test de sortie de la boucle appelante. Sans lui, cette
  // animation de défilement poursuivait ses requestAnimationFrame APRÈS
  // la sortie de l'écran - les await de jouer() se gardent tout seuls,
  // mais pas une boucle rAF imbriquée.
  const glisser = async (vers, duree, arrete) => {
    const depart = scroll.scrollLeft, delta = vers - depart, t0 = performance.now();
    return new Promise((fin) => {
      const pas = (t) => {
        if (arrete()) return fin();
        const k = Math.min(1, (t - t0) / duree);
        scroll.scrollLeft = depart + delta * (k < .5 ? 2 * k * k : 1 - 2 * (1 - k) * (1 - k));
        k < 1 ? requestAnimationFrame(pas) : fin();
      };
      requestAnimationFrame(pas);
    });
  };

  async function jouer() {
    const moi = ++id;
    const arrete = () => moi !== id;
    scene.classList.add('is-anim');

    while (!arrete()) {
      poser('');
      scroll.scrollLeft = 0;
      scene.dataset.xtrRows = '0';
      curseur.style.opacity = '0';
      await attendre(500);
      if (arrete()) return;

      // 1. les lignes apparaissent l'une après l'autre
      for (let n = 1; n <= N; n++) {
        scene.dataset.xtrRows = String(n);
        await attendre(110);
        if (arrete()) return;
      }
      await attendre(700);
      if (arrete()) return;

      // 2. le curseur passe sur CHAQUE filtre, dans l'ordre du balisage,
      //    et le tableau se filtre réellement à chacun. La liste est lue
      //    dans le DOM : en ajouter ou en retirer un ne demande pas de
      //    retoucher l'animation.
      for (const chip of chips.slice(1)) {
        await viser(chip, arrete);
        if (arrete()) return;
        poser(chip.dataset.xtrChip);
        await attendre(1400);
        if (arrete()) return;
      }

      // 3. il revient sur tous les paiements
      const tous = chips[0];
      if (tous) {
        await viser(tous, arrete);
        if (arrete()) return;
        poser(tous.dataset.xtrChip);
      }
      curseur.style.opacity = '0';
      await attendre(500);
      if (arrete()) return;

      // puis les colonnes du milieu défilent un peu, et la boucle reprend
      const course = Math.max(0, scroll.scrollWidth - scroll.clientWidth);
      if (course > 8) {
        await glisser(Math.min(course, course * .72), 1500, arrete);
        if (arrete()) return;
        await attendre(900);
        if (arrete()) return;
        await glisser(0, 1100, arrete);
      }
      await attendre(900);
    }
  }

  // jouer() est asynchrone : sans ce garde-fou, la moindre exception
  // devient une promesse rejetée que personne n'écoute et la maquette se
  // fige sur son état de départ, sans le moindre message.
  const lancer = () => { jouer().catch((e) => console.error('[maquette transactions]', e)); };

  const io = new IntersectionObserver((entries) => {
    const vu = entries.some((e) => e.isIntersecting);
    if (vu === visible) return;
    visible = vu;
    // Incrémenter id suffit à sortir de la boucle : chaque await vérifie
    // au réveil, donc aucun minuteur ne survit à la sortie de l'écran.
    if (vu) lancer(); else id++;
  }, { threshold: .15 });
  io.observe(scene);

  return () => {
    id++;
    io.disconnect();
    scene.classList.remove('is-anim');
    poser('');
    scene.dataset.xtrRows = String(N);
  };
}
