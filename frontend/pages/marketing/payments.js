// Blocs "Recevez les paiements" et "Suivez toutes vos transactions".
//
// TOUT le contenu est dans le balisage (views/accueil.js). Ces fonctions ne
// font que remplacer des textes déjà présents et déplacer des lignes qui
// existent déjà : sans ce script, rien n'est vide. C'est la correction du
// défaut précédent, où les lignes étaient fabriquées en innerHTML et où le
// moindre accroc du script ne laissait que les en-têtes.
//
// Règle de calcul, recopiée du backend :
//   commission Xepay = taux du palier x brut + 0,05 $   (commission_service,
//                      COMMISSION_TIERS + FIXED_FEE_CENTS)
//   frais de paiement = 2,9 % x brut + 0,30 $           (webhook/paiement.py,
//                      _estimate_stripe_fee_amount, carte domestique US)
// Les deux sont prélevés séparément : depuis fees_collector="stripe", Stripe
// prend les siens directement sur le compte connecté, en plus de la nôtre.

const PALIERS = [[0, 0.03], [5000, 0.025], [20000, 0.02], [75000, 0.015]];
const PART_FIXE = 0.05;
const STRIPE_TAUX = 0.029;
const STRIPE_FIXE = 0.30;

const c2 = (x) => Math.round((x + 1e-9) * 100) / 100;

export function tauxDuPalier(volumeAvant) {
  let t = PALIERS[0][1];
  for (const [seuil, taux] of PALIERS) if (volumeAvant >= seuil) t = taux;
  return t;
}

export function calculer(brut, volumeAvant = 0) {
  const xepay = c2(brut * tauxDuPalier(volumeAvant) + PART_FIXE);
  const stripe = c2(brut * STRIPE_TAUX + STRIPE_FIXE);
  return { xepay, stripe, frais: c2(xepay + stripe), net: c2(brut - xepay - stripe) };
}

// Espace fine insécable entre les milliers, comme toLocaleString("fr-FR").
export function f(x) {
  return Math.abs(x).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+,)/g, " ");
}

// Ventes fictives. Les moyens retenus sont ceux dont le produit a une
// trace : cartes, portefeuilles adossés à la carte, et Link.
const VENTES = [
  ["Leona Bravo", "visa", "Visa", 180],
  ["Noor Van Dijck", "link", "Link", 210],
  ["David Osei", "apple-pay", "Apple Pay", 320],
  ["Fatou Camara", "mastercard", "Mastercard", 680],
  ["Haruto Sato", "visa", "Visa", 980],
  ["Awa Diop", "google-pay", "Google Pay", 95],
];

const TEINTES = ["#f3c9a0", "#d98a55", "#e9b27f"];
const PAS_B1_MS = 4200;
// Delai avant la toute premiere vente : sans lui, le bloc restait fige
// pendant un intervalle entier apres etre entre dans l'ecran, et un visiteur
// qui passe n'y voyait aucune animation.
const PREMIER_MS = 700;
const HAUTEUR_LIGNE = 50;

export function mountPayments(root) {
  const bloc = root.querySelector("[data-xp-b1]");
  const corps = root.querySelector("[data-xp-corps]");
  const recu = root.querySelector("[data-xp-recu]");
  if (!bloc || !corps || !recu) return () => {};

  const q = (n) => root.querySelector(`[data-xp-${n}]`);
  const ri = q("ri"), rq = q("rq"), ro = q("ro"), rm = q("rm"), rn = q("rn");
  const fil = q("fil"), filM = q("fil-m"), filSvg = q("fil-svg"), jeton = q("jeton");
  if (!ri || !rq || !ro || !rm || !rn) return () => {};

  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  let i = 0, no = 10652, minuteur = null;
  const differes = new Set();
  const plusTard = (fn, ms) => {
    const t = setTimeout(() => { differes.delete(t); fn(); }, ms);
    differes.add(t);
    return t;
  };

  const initiales = (nom) => nom.split(" ").map((m) => m[0]).join("").slice(0, 2);

  function vente() {
    const [nom, icone, moyen, brut] = VENTES[i % VENTES.length];
    const k = calculer(brut);
    const ini = initiales(nom);
    const teinte = TEINTES[i++ % TEINTES.length];

    // 1. le reçu se renouvelle
    recu.classList.add("xp-off");
    plusTard(() => {
      ri.textContent = ini;
      ri.style.background = teinte;
      rq.textContent = nom;
      ro.textContent = `#${no++}`;
      rm.innerHTML = `<img src="/assets/${icone}.svg" alt="${moyen}" loading="lazy">`;
      rn.textContent = `${f(brut)} $`;
      recu.classList.remove("xp-off");
    }, 450);

    // 2. un trait part du reçu et le montant le suit jusqu'au tableau
    plusTard(() => {
      if (!fil || !filM || !filSvg || !jeton || !filM.animate) return;
      const B = bloc.getBoundingClientRect();
      const R = recu.getBoundingClientRect();
      const C = corps.getBoundingClientRect();
      const x0 = R.left - B.left + R.width * 0.42;
      const y0 = R.top - B.top;
      const x1 = C.left - B.left - 8;
      const y1 = C.top - B.top + 25;
      const d = `M${x0} ${y0} V${y1 + 14} Q${x0} ${y1} ${x0 + 14} ${y1} H${x1}`;
      // Le MEME chemin sur les deux : le masque decouvre, le trait pointille
      // apparait derriere lui.
      fil.setAttribute("d", d);
      filM.setAttribute("d", d);
      const o = { duration: 1500, easing: "cubic-bezier(.5,0,.2,1)" };
      filM.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0, offset: 0.75 }, { strokeDashoffset: 0 }], o);
      filSvg.animate([{ opacity: 1 }, { opacity: 1, offset: 0.75 }, { opacity: 0 }], o);
      jeton.textContent = `${f(brut)} $`;
      jeton.style.offsetPath = `path("${d}")`;
      jeton.style.offsetRotate = "0deg";
      jeton.animate([
        { offsetDistance: "0%", opacity: 0 },
        { offsetDistance: "12%", opacity: 1, offset: 0.15 },
        { offsetDistance: "92%", opacity: 1, offset: 0.78 },
        { offsetDistance: "100%", opacity: 0 },
      ], o);
    }, 1150);

    // 3. la ligne arrive en tête, en surbrillance. La DERNIÈRE ligne est
    //    réutilisée, jamais recréée : le tableau garde ses neuf lignes même
    //    si le script s'arrête en cours de route.
    plusTard(() => {
      const ligne = corps.lastElementChild;
      if (!ligne) return;
      const cel = ligne.children;
      const pastille = cel[0].children[0];
      pastille.textContent = ini;
      pastille.style.background = teinte;
      pastille.style.color = "#3a1a17";
      cel[0].children[1].textContent = nom;
      cel[1].innerHTML = `<img src="/assets/${icone}.svg" alt="${moyen}" loading="lazy">`;
      cel[2].textContent = `${f(brut)} $`;
      cel[3].textContent = `${f(k.net)} $`;

      corps.prepend(ligne);
      const toutes = [...corps.children];
      toutes.forEach((x) => { x.style.transition = "none"; x.style.transform = `translateY(-${HAUTEUR_LIGNE}px)`; });
      ligne.style.opacity = "0";
      ligne.classList.add("xp-neuf");
      void ligne.offsetHeight;
      toutes.forEach((x) => { x.style.transition = ""; x.style.transform = ""; });
      ligne.style.opacity = "";
      plusTard(() => ligne.classList.remove("xp-neuf"), 1700);
    }, 2300);
  }

  const arreter = () => {
    if (minuteur) clearInterval(minuteur);
    minuteur = null;
    differes.forEach(clearTimeout);
    differes.clear();
  };

  const io = new IntersectionObserver((e) => {
    arreter();
    if (!e.some((x) => x.isIntersecting) || calme.matches) return;
    plusTard(() => {
      vente();
      minuteur = setInterval(vente, PAS_B1_MS);
    }, PREMIER_MS);
  }, { threshold: 0.2 });
  io.observe(bloc);

  return () => {
    arreter();
    io.disconnect();
    recu.classList.remove("xp-off");
    [...corps.children].forEach((x) => {
      x.style.transition = ""; x.style.transform = ""; x.style.opacity = "";
      x.classList.remove("xp-neuf");
    });
  };
}
