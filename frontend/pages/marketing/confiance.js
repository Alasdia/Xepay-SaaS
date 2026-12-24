// Bloc « Ce qu'il faut savoir » : cinq cards de confiance, à défilement
// horizontal natif.
//
// Le défilement est assuré par overflow-x + scroll-snap, donc la souris, le
// trackpad, le doigt et les flèches du clavier fonctionnent sans qu'on
// réimplémente quoi que ce soit. Ce module ne fait que deux choses :
//   1. activer/désactiver les deux boutons selon la position,
//   2. jouer une petite animation par card, seulement quand elle est visible.
//
// Tout le contenu est écrit dans le balisage : sans ce script, les cinq
// cards sont complètes et lisibles, simplement immobiles.

const PAS_MS = 2600;

export function mountConfiance(root) {
  const section = root.querySelector("[data-xp-conf]");
  const piste = root.querySelector("[data-xp-conf-piste]");
  if (!section || !piste) return () => {};

  const prec = root.querySelector("[data-xp-conf-prec]");
  const suiv = root.querySelector("[data-xp-conf-suiv]");
  const cards = [...piste.querySelectorAll(".xp-cc")].filter((c) => !c.hidden);
  const calme = matchMedia("(prefers-reduced-motion: reduce)");

  // ── Boutons : desactives au debut et a la fin
  const majBoutons = () => {
    const max = piste.scrollWidth - piste.clientWidth;
    // Le scroll-snap cale la premiere card sur le retrait gauche de la
    // piste : au depart scrollLeft vaut ce retrait, pas zero. On lit donc
    // le padding plutot que de poser une tolerance au jugé.
    const debut = parseFloat(getComputedStyle(piste).paddingLeft) || 0;
    if (prec) prec.disabled = piste.scrollLeft <= debut + 1;
    if (suiv) suiv.disabled = piste.scrollLeft >= max - 1;
  };

  const pas = () => {
    const premiere = cards[0];
    if (!premiere) return 400;
    // Largeur d'une card plus l'espace : on avance d'une card a la fois.
    return premiere.getBoundingClientRect().width + 20;
  };
  const allerPrec = () => piste.scrollBy({ left: -pas(), behavior: calme.matches ? "auto" : "smooth" });
  const allerSuiv = () => piste.scrollBy({ left: pas(), behavior: calme.matches ? "auto" : "smooth" });

  if (prec) prec.addEventListener("click", allerPrec);
  if (suiv) suiv.addEventListener("click", allerSuiv);
  piste.addEventListener("scroll", majBoutons, { passive: true });
  majBoutons();

  // La piste est focalisable : les fleches du clavier doivent la faire
  // defiler d'une card, pas de quelques pixels.
  const auClavier = (e) => {
    if (e.key === "ArrowRight") { e.preventDefault(); allerSuiv(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); allerPrec(); }
  };
  piste.addEventListener("keydown", auClavier);

  // ── Animations, une par card, seulement quand elle est visible
  const minuteurs = new Map();

  function animer(card) {
    if (calme.matches) {
      // Animations reduites : l'etat final est pose d'emblee.
      card.classList.add("xp-vu");
      card.querySelectorAll(".xp-cc-et").forEach((e) => e.classList.add("xp-on"));
      return;
    }
    card.classList.add("xp-vu");
    if (minuteurs.has(card)) return;

    const etapes = [...card.querySelectorAll(".xp-cc-et")];
    const role = card.querySelector("[data-xp-cc-role]");
    const jauge = card.querySelector("[data-xp-cc-jauge]");
    let i = 0;

    const tour = () => {
      if (etapes.length) {
        // Le schema s'allume etape par etape, puis repart.
        etapes.forEach((e, k) => e.classList.toggle("xp-on", k <= i % (etapes.length + 1)));
        i++;
      }
      if (role) {
        // Manager -> Lecteur, les deux roles existent dans le produit
        // (permission_service.ROLE_ORDER).
        const vers = role.textContent.trim() === "Manager" ? "Lecteur" : "Manager";
        role.textContent = vers;
        role.classList.add("xp-chg");
        setTimeout(() => role.classList.remove("xp-chg"), 900);
      }
      if (jauge) {
        jauge.style.width = jauge.style.width === "78%" ? "61%" : "78%";
      }
    };
    tour();
    minuteurs.set(card, setInterval(tour, PAS_MS));
  }

  function stopper(card) {
    const t = minuteurs.get(card);
    if (t) clearInterval(t);
    minuteurs.delete(card);
  }

  const io = new IntersectionObserver((entrees) => {
    entrees.forEach((e) => {
      if (e.isIntersecting) animer(e.target);
      else stopper(e.target);
    });
  }, { threshold: 0.4 });
  cards.forEach((c) => io.observe(c));

  return () => {
    io.disconnect();
    minuteurs.forEach((t) => clearInterval(t));
    minuteurs.clear();
    if (prec) prec.removeEventListener("click", allerPrec);
    if (suiv) suiv.removeEventListener("click", allerSuiv);
    piste.removeEventListener("scroll", majBoutons);
    piste.removeEventListener("keydown", auClavier);
    cards.forEach((c) => c.classList.remove("xp-vu"));
  };
}
