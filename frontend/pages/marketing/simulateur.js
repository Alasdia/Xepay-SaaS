// Simulateur du schéma de flux.
//
// Tous les taux viennent de marketing/tarifs.js, la source unique : aucun
// chiffre n'est recopié ici.
//
// Le balisage porte déjà des valeurs cohérentes (275 $ par lien, carte
// américaine, volume nul). Ce module ne fait que les recalculer et animer
// le parcours : sans lui, le schéma reste lisible et juste.
import { simuler, MODES } from "/marketing/tarifs.js";

const f2 = (x) => x.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+,)/g, " ");
const usd = (x) => `${f2(x)} USD`;
const pct = (x) => `${(x * 100).toFixed(1).replace(".", ",")} %`;
// Les taux affichés viennent du calcul, jamais d'une chaîne écrite à la main.
const pctCourt = (t) => `${(t * 100).toFixed(2).replace(/[.,]?0+$/, "").replace(".", ",")} %`;
const tauxTxt = (taux, fixe) => `${pctCourt(taux)} + ${f2(fixe)} $`;
// Montant arrondi sans decimales quand il est entier : « 5 000 $ a 3 % »
// se lit mieux que « 5 000,00 $ a 3 % ».
const montantCourt = (x) =>
  (Number.isInteger(x) ? String(x) : x.toFixed(2).replace(".", ",")).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
// La REPARTITION, pas un taux moyen : un paiement a cheval sur deux paliers
// n'a pas « un » taux, et en afficher la moyenne produit des pourcentages
// absents de la grille publiee.
const tranchesTxt = (tranches) =>
  tranches.map((t) => `${montantCourt(t.part)} $ à ${pctCourt(t.taux)}`);
// Le taux affiché avant retrait (3 décimales) : même convention que la
// courbe de .xd-dev (marketing/devises.js, tx3()).
const tauxTx3 = (x) => x.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
// Taux de démo du panneau de retrait : indépendant du vrai taux du jour
// (marketing/tarifs.js, ~607 au moment d'écrire ceci) - fourchette fixée
// explicitement entre 570 et 590, tirée au sort à chaque ouverture du
// panneau pour donner un effet de marché qui bouge d'un retrait à
// l'autre (demandé le 2027-01-03).
const tauxAleatoire = () => 570 + Math.random() * 20;

const ETAPES = ["client", "mode", "hub", "stripe", "xepay", "solde"];

export function mountSimulateur(root) {
  const section = root.querySelector("[data-xp-trajet]");
  const form = root.querySelector("[data-xp-sim-form]");
  if (!section || !form) return () => {};

  const q = (n) => section.querySelector(`[data-xp-sim="${n}"]`);
  const champ = (n) => section.querySelector(`[data-xp-sim-${n}]`);
  const montantEl = champ("montant"), carteEl = champ("carte"),
        deviseEl = champ("devise"), volumeEl = champ("volume");
  const barre = section.querySelector("[data-xp-sim-barre]");
  if (!montantEl || !carteEl || !deviseEl || !volumeEl || !barre) return () => {};

  const logos = [...section.querySelectorAll("[data-xp-moyen]")];
  const modes = [...section.querySelectorAll("[data-xp-mode]")];
  const retirerBtn = section.querySelector("[data-xp-retirer]");
  const annulerEl = section.querySelector("[data-xp-annuler]");
  const confirmerEl = section.querySelector("[data-xp-confirmer]");
  const saisieInput = section.querySelector('input[data-xp-sim="retrait-saisie"]');

  const poser = (n, v) => { const el = q(n); if (el) el.textContent = v; };

  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  let moyen = "visa", mode = "lien", jeton = 0;

  function lire() {
    let montant = Number(montantEl.value);
    if (!Number.isFinite(montant)) montant = 1;
    montant = Math.min(100000, Math.max(1, montant));
    // Payer en euros impose une carte hors des États-Unis : une carte
    // américaine n'émet pas en euros, la combinaison n'existe pas.
    const euros = deviseEl.value === "eur";
    if (euros && carteEl.value !== "autre") carteEl.value = "autre";
    carteEl.disabled = euros;
    return {
      montant, mode,
      international: carteEl.value === "autre",
      conversion: euros,
      volumeMois: Number(volumeEl.value) || 0,
    };
  }

  function peindre() {
    const e = lire();
    const r = simuler(e);

    poser("stripe-montant", usd(r.stripe.montant));
    poser("stripe-montant-m", f2(r.stripe.montant));
    poser("stripe-taux", tauxTxt(r.stripe.taux, r.stripe.fixe));
    poser("stripe-taux-m", `${(r.stripe.taux * 100).toFixed(1).replace(".", ",")} %`);
    poser("xepay-montant", usd(r.xepay.montant));
    poser("xepay-montant-m", f2(r.xepay.montant));
    const parts = tranchesTxt(r.xepay.tranches);
    // Une tranche par ligne, la part fixe sur la derniere.
    poser("xepay-taux", parts[0] || "");
    poser("xepay-taux2", parts.length > 1 ? `${parts[1]} · + ${f2(r.xepay.fixe)} $` : `+ ${f2(r.xepay.fixe)} $`);
    poser("xepay-taux-m", parts[0] || "");
    poser("xepay-taux2-m", parts.length > 1 ? `${parts[1]} · + ${f2(r.xepay.fixe)} $` : `+ ${f2(r.xepay.fixe)} $`);
    poser("net", usd(r.net));
    poser("net-m", usd(r.net));
    poser("garde", usd(r.net));
    poser("part", `${pct(r.partNet)} du montant`);
    poser("leg-net", usd(r.net));
    poser("leg-net-d", `${pct(r.partNet)} du montant`);
    poser("leg-stripe", usd(r.stripe.montant));
    poser("leg-stripe-d", tauxTxt(r.stripe.taux, r.stripe.fixe));
    poser("leg-xepay", usd(r.xepay.montant));
    poser("leg-xepay-d", `${parts.join(" · ")} · + ${f2(r.xepay.fixe)} $`);

    [r.net, r.stripe.montant, r.xepay.montant].forEach((v, i) => {
      const seg = barre.children[i];
      if (seg) seg.style.flex = String(Math.max(v, 0.01));
    });

    logos.forEach((l) => l.classList.toggle("xf-on", l.dataset.xpMoyen === moyen));
    modes.forEach((m) => {
      const actif = m.dataset.xpMode === mode;
      m.classList.toggle("xf-on", actif);
      m.setAttribute("aria-pressed", String(actif));
    });
    section.dataset.xpMode = mode;
  }

  // ── Parcours de la lumière, étape par étape
  const attendre = (ms) => new Promise((r) => setTimeout(r, ms));

  function eteindre() {
    jeton++;
    ETAPES.forEach((e) => section.classList.remove(`xf-vu-${e}`));
    section.classList.remove("xf-retrait", "xf-pret");
  }

  async function lancer() {
    eteindre();
    const moi = ++jeton;
    if (calme.matches) {
      // Animations réduites : le résultat est affiché directement.
      ETAPES.forEach((e) => section.classList.add(`xf-vu-${e}`));
      section.classList.add("xf-pret");
      return;
    }
    for (const etape of ETAPES) {
      if (moi !== jeton) return;
      section.classList.add(`xf-vu-${etape}`);
      await attendre(620);
    }
    if (moi !== jeton) return;
    section.classList.add("xf-pret");
  }

  // ── Retrait : bouton "Retirer des fonds" -> saisie LIBRE du montant
  // (montant net pré-rempli, pas figé) -> crédit de la banque
  // (notification). Avant confirmation, le montant en F CFA et le taux
  // utilisé sont affichés (retrait-xof/retrait-taux), recalculés à chaque
  // frappe. Taux de démo tiré au sort entre 570 et 590 à CHAQUE OUVERTURE
  // du panneau (tauxAleatoire()) - volontairement indépendant du vrai taux
  // du jour (marketing/tarifs.js), pour donner un effet de marché qui
  // bouge d'un retrait à l'autre. Fixé une fois par ouverture (pas à
  // chaque frappe) : le taux ne doit pas sauter pendant que le montant se
  // tape, seul le montant saisi doit bouger la conversion affichée.
  let etapeRetrait = "defaut"; // "defaut" | "saisie" | "fait"
  let jetonRetrait = 0;
  let tauxRetraitCourant = tauxAleatoire();

  function netCourant() {
    return simuler(lire()).net;
  }

  function montantSaisi() {
    if (!saisieInput) return 0;
    const v = Number(saisieInput.value);
    return Number.isFinite(v) && v > 0 ? v : 0;
  }

  function majConversion() {
    poser("retrait-xof", `≈ ${montantCourt(Math.round(montantSaisi() * tauxRetraitCourant))} F CFA`);
    poser("retrait-taux", `1 USD = ${tauxTx3(tauxRetraitCourant)} F CFA`);
  }

  function ouvrirSaisie() {
    if (etapeRetrait !== "defaut") return;
    etapeRetrait = "saisie";
    tauxRetraitCourant = tauxAleatoire();
    const net = netCourant();
    if (saisieInput) {
      saisieInput.value = net.toFixed(2);
      saisieInput.max = net.toFixed(2);
    }
    majConversion();
    section.classList.add("xf-saisie-active");
  }

  function annulerSaisie() {
    if (etapeRetrait !== "saisie") return;
    etapeRetrait = "defaut";
    section.classList.remove("xf-saisie-active");
  }

  async function confirmerSaisie() {
    if (etapeRetrait !== "saisie") return;
    const montant = montantSaisi();
    if (montant <= 0) return;
    const moi = ++jetonRetrait;
    const xof = Math.round(montant * tauxRetraitCourant);
    section.classList.remove("xf-saisie-active");
    etapeRetrait = "en-cours";
    poser("retrait-etat", "Virement en cours…");
    await attendre(calme.matches ? 0 : 700);
    if (moi !== jetonRetrait) return;
    poser("retrait-montant", `+ ${montantCourt(xof)} F CFA`);
    poser("retrait-etat", "Crédité · zone UEMOA");
    section.classList.add("xf-credite");
    etapeRetrait = "fait";
    await attendre(4000);
    if (moi !== jetonRetrait) return;
    section.classList.remove("xf-credite");
    poser("retrait-montant", "—");
    poser("retrait-etat", "En attente de retrait");
    etapeRetrait = "defaut";
  }

  // ── Écoutes
  const auChangement = () => { eteindre(); peindre(); };
  [montantEl, carteEl, deviseEl, volumeEl].forEach((el) => {
    el.addEventListener("input", auChangement);
    el.addEventListener("change", auChangement);
  });

  const auSubmit = (e) => { e.preventDefault(); peindre(); lancer(); };
  form.addEventListener("submit", auSubmit);

  const choisir = (el, champ2, valeur) => {
    if (champ2 === "moyen") moyen = valeur; else mode = valeur;
    eteindre();
    peindre();
  };
  const clics = [];
  const brancher = (el, type, valeur) => {
    const clic = () => choisir(el, type, valeur);
    const touche = (ev) => {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); clic(); }
    };
    el.addEventListener("click", clic);
    el.addEventListener("keydown", touche);
    clics.push([el, clic, touche]);
  };
  logos.forEach((l) => brancher(l, "moyen", l.dataset.xpMoyen));
  modes.forEach((m) => brancher(m, "mode", m.dataset.xpMode));

  const retraitClics = [];
  const toucheActivation = (fn) => (ev) => {
    if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); fn(); }
  };
  const brancherRetrait = (el, fn) => {
    if (!el) return;
    const touche = toucheActivation(fn);
    el.addEventListener("click", fn);
    el.addEventListener("keydown", touche);
    el.setAttribute("tabindex", "0");
    el.setAttribute("role", "button");
    retraitClics.push([el, fn, touche]);
  };
  brancherRetrait(retirerBtn, ouvrirSaisie);
  brancherRetrait(annulerEl, annulerSaisie);
  brancherRetrait(confirmerEl, confirmerSaisie);

  const onSaisieInput = () => majConversion();
  if (saisieInput) saisieInput.addEventListener("input", onSaisieInput);

  peindre();

  return () => {
    jeton++;
    jetonRetrait++;
    form.removeEventListener("submit", auSubmit);
    [montantEl, carteEl, deviseEl, volumeEl].forEach((el) => {
      el.removeEventListener("input", auChangement);
      el.removeEventListener("change", auChangement);
    });
    clics.forEach(([el, c, t]) => { el.removeEventListener("click", c); el.removeEventListener("keydown", t); });
    retraitClics.forEach(([el, c, t]) => { el.removeEventListener("click", c); el.removeEventListener("keydown", t); });
    if (saisieInput) saisieInput.removeEventListener("input", onSaisieInput);
    eteindre();
  };
}
