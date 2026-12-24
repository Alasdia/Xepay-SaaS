// Controles de marketing/tarifs.js, la source unique des tarifs.
// A rejouer apres toute modification des taux :
//   jsc --module-file=frontend/pages/marketing/tests/tarifs.test.mjs
// Les six cas viennent de la consigne du 2026-12-24.
import { simuler, fraisStripe, commissionXepay, STRIPE } from "../tarifs.js";
const e = (v) => v.toFixed(2);
let ko = 0;
const t = (nom, obtenu, attendu) => {
  const bon = obtenu === attendu;
  if (!bon) ko++;
  print(`  ${bon ? "OK  " : "ECHEC"} ${nom.padEnd(42)} ${obtenu}${bon ? "" : "   attendu " + attendu}`);
};

let r = simuler({ montant: 275, mode: "lien" });
t("275 $ Visa, lien — Stripe", e(r.stripe.montant), "8.28");
t("275 $ Visa, lien — Xepay", e(r.xepay.montant), "8.30");
t("275 $ Visa, lien — net", e(r.net), "258.42");

r = simuler({ montant: 1000, mode: "lien" });
t("1 000 $, lien — Stripe", e(r.stripe.montant), "29.30");
t("1 000 $, lien — Xepay", e(r.xepay.montant), "30.05");
t("1 000 $, lien — net", e(r.net), "940.65");

r = simuler({ montant: 1000, mode: "lien", volumeMois: 75000 });
t("1 000 $, 75 000 deja encaisses — net", e(r.net), "955.65");

r = simuler({ montant: 2500, mode: "facture" });
t("2 500 $, facture — Stripe", e(r.stripe.montant), "82.80");

t("6 000 $, volume 0 — Xepay par tranches",
  e(commissionXepay({ montant: 6000, volumeMois: 0 }).montant), "175.05");

const f = fraisStripe({ montant: 100, international: true, conversion: true });
t("carte europeenne en euros — taux", (f.taux * 100).toFixed(1) + " %", "5.4 %");
t("carte europeenne en euros — fixe", f.fixe.toFixed(2), "0.30");

print(ko === 0 ? "\n  les 10 controles passent" : `\n  ${ko} ECHEC(S)`);
