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
// Klarna et Affirm n'y sont pas : aucune trace dans le backend, rien ne les
// active, et leur tarif publié ne vaut que s'ils le sont.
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

// Taux de change USD -> XOF, LU À UN SEUL ENDROIT.
//
// Alignée sur la constante USD_RATE de backend/routes/payout.py. Les deux
// sont figées : aucune source externe n'est encore branchée, ni ici ni côté
// backend. Le site n'affiche plus de mention signalant qu'il s'agit d'un
// ordre de grandeur - il faut donc brancher le taux réel AVANT le
// lancement. Voir AVANT-LANCEMENT.md, section 4.
// Quand l'API Verto fournira un taux ou un devis, c'est cette constante
// qu'il faudra remplacer - et elle seule, côté site.
export const TAUX_XOF = { valeur: 577.325 };

/** Convertit des dollars en francs CFA au taux ci-dessus. */
export function enXOF(usd) {
  return Math.round(usd * TAUX_XOF.valeur);
}
