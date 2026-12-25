// SOURCE UNIQUE DES TARIFS.
//
// Tout ce qui chiffre un paiement sur le site marketing lit ce fichier :
// la page Tarifs, le simulateur du schéma de flux, les maquettes. Aucun taux
// ne doit être recopié ailleurs — c'est exactement ainsi qu'on se retrouve
// avec un 6 % oublié sur l'accueil six semaines après l'avoir abandonné.
//
// ── Frais Stripe ──────────────────────────────────────────────────────
// Taux publiés sur stripe.com/pricing pour un compte américain, ceux que la
// page Tarifs annonce. Stripe les prélève DIRECTEMENT sur le compte connecté
// depuis fees_collector="stripe" : ils ne transitent pas par nous.
//
// ── Commission Xepay ──────────────────────────────────────────────────
// Paliers de backend/services/commission_service.py.
//
// ATTENTION, DIVERGENCE CONNUE : ce module calcule PAR TRANCHES, comme la
// docstring du service le promet ("jamais par seuil-cliquet : seuls les
// euros au-dessus d'un palier profitent du taux de ce palier"). Le code de
// ce même service, lui, applique UN SEUL taux à la totalité de la
// transaction. Sur 6 000 $ à volume nul : 175,05 $ par tranches contre
// 180,05 $ facturés. Le simulateur annonce donc 5 $ de moins que la
// facture réelle tant que compute_application_fee_cents n'est pas aligné
// sur sa propre documentation.

export const STRIPE = {
  // Carte et portefeuilles adossés à la carte (Apple Pay, Google Pay, Link,
  // Cash App Pay) : même tarif de base.
  base: { taux: 0.029, fixe: 0.30 },
  supplements: {
    abonnement: 0.007,     // + 0,7 % sur un abonnement
    facture: 0.004,        // + 0,4 % sur une facture
    international: 0.015,  // + 1,5 % carte émise hors du pays du compte
    conversion: 0.01,      // + 1 % conversion de devise
  },
};

export const XEPAY = {
  paliers: [
    [0, 0.03],
    [5000, 0.025],
    [20000, 0.02],
    [75000, 0.015],
  ],
  fixe: 0.05,
};

export const MODES = {
  lien: { libelle: "Liens de paiement", supplement: 0 },
  abonnement: { libelle: "Abonnements", supplement: STRIPE.supplements.abonnement },
  facture: { libelle: "Factures", supplement: STRIPE.supplements.facture },
};

// Les six moyens du schéma. Tous adossés à la carte, donc même taux de base.
// Klarna et Affirm n'y figurent pas pour une autre raison que prévu ici à
// l'origine : vérifié le 2026-12-26 directement sur Stripe (stripe.
// PaymentMethodConfiguration.list), les deux sont bien available=True sur
// un compte connecté réel - ce n'est donc plus "aucune trace dans le
// backend". Absents du schéma simplement parce que leur tarif Stripe
// publié (taux additionnel, pas le taux carte de base) n'est pas encore
// documenté ici - à ajouter si ce schéma doit les couvrir un jour.
export const MOYENS = [
  { cle: "visa", libelle: "Visa" },
  { cle: "mastercard", libelle: "Mastercard" },
  { cle: "apple-pay", libelle: "Apple Pay" },
  { cle: "google-pay", libelle: "Google Pay" },
  { cle: "link", libelle: "Link" },
  { cle: "cashapp", libelle: "Cash App" },
];

const c2 = (x) => Math.round((x + 1e-9) * 100) / 100;

/** Frais Stripe retenus sur ce paiement, et le taux correspondant. */
export function fraisStripe({ montant, mode = "lien", international = false, conversion = false }) {
  const s = STRIPE.supplements;
  let taux = STRIPE.base.taux + (MODES[mode]?.supplement ?? 0);
  if (international) taux += s.international;
  if (conversion) taux += s.conversion;
  return { taux, fixe: STRIPE.base.fixe, montant: c2(montant * taux + STRIPE.base.fixe) };
}

/**
 * Commission Xepay PAR TRANCHES : seule la part du paiement qui dépasse un
 * seuil profite du taux de ce seuil. `volumeMois` est ce qui a déjà été
 * encaissé ce mois-ci AVANT ce paiement.
 */
export function commissionXepay({ montant, volumeMois = 0 }) {
  const p = XEPAY.paliers;
  let total = 0;
  // La RÉPARTITION, et pas seulement le total : un paiement à cheval sur
  // deux paliers n'a pas « un » taux. Afficher sa moyenne produisait des
  // « 2,99 % » qui ne figurent dans aucun palier publié, et masquait le
  // franchissement du seuil derrière un arrondi (5 001 $ s'affichait 3 %).
  const tranches = [];
  for (let i = 0; i < p.length; i++) {
    const bas = Math.max(volumeMois, p[i][0]);
    const haut = i + 1 < p.length ? p[i + 1][0] : Infinity;
    const part = Math.min(volumeMois + montant, haut) - bas;
    if (part > 0) {
      total += part * p[i][1];
      tranches.push({ part, taux: p[i][1] });
    }
  }
  // Taux moyen conservé pour les usages qui n'ont la place que d'un
  // chiffre - mais il ne doit jamais être présenté comme un palier.
  const tauxMoyen = montant > 0 ? total / montant : 0;
  return { taux: tauxMoyen, tranches, fixe: XEPAY.fixe, montant: c2(total + XEPAY.fixe) };
}

/** Le paiement complet : ce que Stripe prend, ce que nous prenons, le reste. */
export function simuler({ montant, mode = "lien", international = false, conversion = false, volumeMois = 0 }) {
  const stripe = fraisStripe({ montant, mode, international, conversion });
  const xepay = commissionXepay({ montant, volumeMois });
  const net = c2(montant - stripe.montant - xepay.montant);
  return {
    montant, stripe, xepay, net,
    partNet: montant > 0 ? net / montant : 0,
  };
}

// Taux de change USD -> XOF du SITE PUBLIC, LU À UN SEUL ENDROIT.
//
// Alimenté par une seule route du backend, qui calcule 655,957 (parité
// fixe XOF/EUR) / cours EUR/USD publié par la BCE, le garde en cache et
// le rafraîchit chaque jour ouvré. Le navigateur n'appelle jamais un
// service externe. Voir backend/services/taux_marketing.py.
//
// La route sert un taux NET : la référence BCE moins le coût de la
// conversion (MARGE_CHANGE, backend/services/taux_marketing.py). Le site
// n'affiche jamais la composition, seulement ce taux.
//
// `valeur` est la valeur de repli : celle que le site affiche tant que
// chargerTaux() n'a pas répondu, et celle qu'il garde si la route est
// injoignable. Jamais 0, jamais de case vide.
//
// `eurUsd` est le cours de marché EUR/USD, pour montrer qu'un paiement
// en euros devient des dollars au règlement. Cette jambe est faite par
// Stripe : elle ne porte pas notre marge.
//
// ATTENTION, ce taux est INDICATIF et sert UNIQUEMENT à l'affichage.
// Le retrait réel doit passer par un devis Verto, pas par celui-ci :
// voir AVANT-LANCEMENT.md §11.
export const TAUX_XOF = { valeur: 601.064, eurUsd: 1.0695, date: "2026-12-24", repli: true };

const MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
                 "août", "septembre", "octobre", "novembre", "décembre"];

/** « 24 décembre 2026 » à partir de « 2026-12-24 ». */
export function dateTauxFr(iso = TAUX_XOF.date) {
  const [a, m, j] = String(iso).split("-");
  return MOIS_FR[+m - 1] ? `${+j} ${MOIS_FR[+m - 1]} ${a}` : String(iso);
}

let _promesse = null;

/**
 * Remplit TAUX_XOF depuis la route publique. Appelable autant de fois
 * qu'on veut : un seul appel réseau par chargement de page. N'échoue
 * jamais - en cas de panne, le repli ci-dessus reste en place.
 */
export function chargerTaux() {
  if (_promesse) return _promesse;
  // Base ABSOLUE : le site est servi depuis www.xepay.finance, l'API
  // depuis api.xepay.finance. Un chemin relatif tomberait sur l'hôte
  // statique et renverrait un 404. Même constante que spa/core/apiClient.js.
  _promesse = fetch("https://api.xepay.finance/api/public/taux/usd-xof",
                    { headers: { accept: "application/json" } })
    .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
    .then((d) => {
      const v = Number(d.taux);
      if (!Number.isFinite(v) || v <= 0) throw new Error("taux inexploitable");
      TAUX_XOF.valeur = v;
      const eu = Number(d.eur_usd);
      if (Number.isFinite(eu) && eu > 0) TAUX_XOF.eurUsd = eu;
      TAUX_XOF.date = String(d.date || TAUX_XOF.date);
      TAUX_XOF.repli = Boolean(d.repli);
    })
    .catch(() => { TAUX_XOF.repli = true; })
    .then(() => {
      // Toute page peut poser l'élément, il se remplit tout seul.
      document.querySelectorAll("[data-taux-date]").forEach((e) => {
        e.textContent = `Taux indicatif du ${dateTauxFr()}`;
      });
      return TAUX_XOF;
    });
  return _promesse;
}

/** Convertit des dollars en francs CFA au taux ci-dessus. */
export function enXOF(usd) {
  return Math.round(usd * TAUX_XOF.valeur);
}
