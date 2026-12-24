// Card "Suivez toutes vos transactions" : le calcul d'un paiement.
//
// Les deux panneaux et leurs libellés sont écrits dans le balisage. Ce
// script ne fait que remplacer des textes existants et la proportion des
// trois segments de la barre : sans lui, la card est complète et figée.
//
// Le calcul est partagé avec payments.js, qui porte la règle du backend.
// Les deux prélèvements restent séparés parce qu'ils ont deux origines
// distinctes : la commission Xepay (taux du palier + 0,05 $) et les frais
// que Stripe prend directement sur le compte connecté (2,9 % + 0,30 $).
import { calculer, f } from "/marketing/payments.js";

const EXEMPLES = [
  ["David Osei", "Apple Pay", 320],
  ["John Walker", "Visa", 275],
  ["Fatou Camara", "Mastercard", 680],
];

const PAS_MS = 5000;
const DATE = "24 nov. 2026";

export function mountTransactions(root) {
  const carte = root.querySelector("[data-xp-carte-net]");
  if (!carte) return () => {};
  const q = (n) => root.querySelector(`[data-xp-${n}]`);
  const ni = q("ni"), nc = q("nc"), nm = q("nm");
  const n0 = q("n0"), n1 = q("n1"), n2 = q("n2"), n3 = q("n3"), nb = q("nb");
  if (!ni || !nc || !nm || !n0 || !n1 || !n2 || !n3 || !nb) return () => {};

  const usd = (x) => `${f(x)} USD`;
  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  let i = 0, minuteur = null;

  function poser() {
    const [nom, moyen, brut] = EXEMPLES[i++ % EXEMPLES.length];
    const k = calculer(brut);
    ni.textContent = nom.split(" ").map((m) => m[0]).join("");
    nc.textContent = nom;
    nm.textContent = `${moyen}, ${DATE}`;
    n0.textContent = usd(brut);
    n1.textContent = `− ${usd(k.xepay)}`;
    n2.textContent = `− ${usd(k.stripe)}`;
    n3.textContent = usd(k.net);
    [k.net, k.xepay, k.stripe].forEach((v, j) => {
      const seg = nb.children[j];
      if (seg) seg.style.flex = String(v);
    });
  }

  const arreter = () => { if (minuteur) clearInterval(minuteur); minuteur = null; };

  const io = new IntersectionObserver((e) => {
    arreter();
    if (e.some((x) => x.isIntersecting) && !calme.matches) minuteur = setInterval(poser, PAS_MS);
  }, { threshold: 0.35 });
  io.observe(carte);

  return () => { arreter(); io.disconnect(); };
}
