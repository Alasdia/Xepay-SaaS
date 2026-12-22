export const title = "Xepay — Tarifs";

export function render() {
  return `
<section class="page-hero reveal">
  <div class="eyebrow">Tarifs transparents</div>
  <h1>Simple. <mark>Transparent</mark>.</h1>
  <p>Une commission Xepay unique et dégressive sur les paiements réussis, et les frais Stripe affichés en toute transparence, séparément.</p>
</section>

<div class="arch-flow reveal">
  <div class="arch-node"><div class="arch-icon">🏪</div><div class="arch-name">MARCHAND</div><div class="arch-desc">Vous — votre business, vos clients</div></div>
  <div class="arch-arrow">→</div>
  <div class="arch-node highlight"><div class="arch-icon">⚡</div><div class="arch-name">XEPAY</div><div class="arch-desc">Dashboard · Liens · Commerce · Webhooks</div></div>
  <div class="arch-arrow">→</div>
  <div class="arch-node"><div class="arch-icon">🔷</div><div class="arch-name">STRIPE CONNECT</div><div class="arch-desc">Votre compte individuel — fonds non détenus par Xepay</div></div>
  <div class="arch-arrow">→</div>
  <div class="arch-node"><div class="arch-icon">🌍</div><div class="arch-name">PAIEMENTS</div><div class="arch-desc">USD · EUR · XOF · 140+ pays</div></div>
</div>

<div class="disclaimer-strip reveal">
  <div>ℹ️</div>
  <div><strong>Xepay n'est pas une banque et ne détient aucun fonds.</strong>Chaque marchand dispose de son propre compte Stripe Connect. Xepay est une couche SaaS qui centralise la gestion, le monitoring et l'automatisation de vos opérations — les paiements sont intégralement traités et sécurisés par Stripe.</div>
</div>

<section class="commission-section reveal">
  <div class="commission-card">
    <div class="comm-rate">3% → 1,5%</div>
    <div class="comm-rate-label">Commission Xepay dégressive selon votre volume</div>
    <h3>Plus vous encaissez, <mark>moins vous payez</mark>.</h3>
    <p>Notre commission baisse automatiquement avec votre volume encaissé chaque mois — 3% pour démarrer, jusqu'à 1,5% sur les plus gros volumes. Vous ne payez que lorsqu'un paiement est encaissé. Les frais de traitement Stripe (voir ci-dessous) sont prélevés séparément, directement sur votre compte Stripe Connect — ils ne sont pas inclus dans cette commission.</p>
    <div class="comm-breakdown">
      <div class="cb-row"><div class="cb-dot" style="background:#6366f1"></div><div class="cb-label">0 – 5 000 $ encaissés / mois</div><div class="cb-value" style="color:#6366f1">3%</div></div>
      <div class="cb-row"><div class="cb-dot" style="background:var(--gold)"></div><div class="cb-label">5 000 – 20 000 $ / mois</div><div class="cb-value" style="color:var(--gold-deep)">2,5%</div></div>
      <div class="cb-row"><div class="cb-dot" style="background:#f59e0b"></div><div class="cb-label">20 000 – 75 000 $ / mois</div><div class="cb-value" style="color:#b45309">2%</div></div>
      <div class="cb-row" style="border-bottom:none"><div class="cb-dot" style="background:var(--green)"></div><div class="cb-label">75 000 $+ / mois</div><div class="cb-value" style="color:var(--green)">1,5%</div></div>
    </div>
    <p style="font-size:12px;">Palier par palier, comme une tranche d'impôt : seul le montant au-dessus d'un seuil profite du taux inférieur — jamais de recalcul rétroactif sur ce qui est déjà encaissé.</p>
  </div>
</section>

<section class="commission-section reveal">
  <div class="commission-card">
    <h3>Les frais Stripe, <mark>prélevés séparément</mark>.</h3>
    <p>En plus de la commission Xepay ci-dessus, Stripe prélève ses propres frais de traitement directement sur votre compte Stripe Connect — Xepay ne les fixe pas et ne les encaisse pas. Ils varient selon le moyen de paiement utilisé par votre client et l'outil que vous utilisez pour encaisser :</p>
    <div class="comm-breakdown">
      <div class="cb-row"><div class="cb-dot" style="background:#6366f1"></div><div class="cb-label">Carte bancaire (paiement en ligne)</div><div class="cb-value" style="color:#6366f1">2,9% + 0,30 $</div></div>
      <div class="cb-row"><div class="cb-dot" style="background:var(--gold)"></div><div class="cb-label">Carte internationale (en plus du tarif carte)</div><div class="cb-value" style="color:var(--gold-deep)">+1,5%</div></div>
      <div class="cb-row"><div class="cb-dot" style="background:#f59e0b"></div><div class="cb-label">Conversion de devise (en plus du tarif carte)</div><div class="cb-value" style="color:#b45309">+1%</div></div>
      <div class="cb-row"><div class="cb-dot" style="background:var(--green)"></div><div class="cb-label">Lien de paiement</div><div class="cb-value" style="color:var(--green)">Rien de plus que le tarif carte</div></div>
      <div class="cb-row"><div class="cb-dot" style="background:#6366f1"></div><div class="cb-label">Abonnement (en plus du tarif carte)</div><div class="cb-value" style="color:#6366f1">+0,7%</div></div>
      <div class="cb-row" style="border-bottom:none"><div class="cb-dot" style="background:var(--gold)"></div><div class="cb-label">Facture (en plus du tarif carte)</div><div class="cb-value" style="color:var(--gold-deep)">+0,4%</div></div>
    </div>
    <p style="font-size:12px;">Tarifs publics Stripe (hors négociation particulière). D'autres moyens de paiement (virement, portefeuilles électroniques...) ont leurs propres tarifs, généralement différents du tarif carte ci-dessus.</p>
  </div>
</section>

<section class="faq-section reveal">
  <div class="section-tag">FAQ</div>
  <details class="faq-item" open>
    <summary>Est-ce que Xepay détient mes fonds ?</summary>
    <p>Non. Xepay ne détient aucun fonds. Chaque marchand dispose de son propre compte Stripe Connect. Les paiements sont traités et conservés par Stripe directement. Xepay intervient uniquement comme couche de gestion et d'automatisation au-dessus de Stripe.</p>
  </details>
  <details class="faq-item">
    <summary>Que couvre la commission Xepay, et pourquoi baisse-t-elle ?</summary>
    <p>Elle couvre l'accès à la plateforme Xepay : dashboard, liens de paiement, automatisations, gestion d'équipe et support. Elle commence à 3% puis baisse automatiquement avec votre volume encaissé chaque mois, palier par palier comme une tranche d'impôt. Les frais de traitement Stripe (carte, abonnement, facture...) sont distincts et prélevés séparément par Stripe.</p>
  </details>
  <details class="faq-item">
    <summary>Les frais Stripe sont-ils les mêmes pour tous les paiements ?</summary>
    <p>Non. Le tarif de base (2,9% + 0,30 $) s'applique aux cartes domestiques en ligne. Une carte internationale ou une conversion de devise ajoutent chacune leur propre supplément, et Stripe facture un peu plus pour un abonnement ou une facture qu'un simple lien de paiement — voir le détail ci-dessus.</p>
  </details>
  <details class="faq-item">
    <summary>Qu'est-ce qu'un compte Stripe Connect ?</summary>
    <p>Stripe Connect est l'infrastructure de paiement de Stripe dédiée aux plateformes. Chaque marchand Xepay possède son propre compte Stripe Connect individuel, certifié PCI DSS, capable de recevoir des paiements dans 140+ pays en USD, EUR, XOF.</p>
  </details>
</section>

<section class="cta-section reveal">
  <div class="cta-inner">
    <h2>Démarrez <mark>sans risque</mark>.</h2>
    <p>Aucun abonnement, aucun frais fixe. Vous ne payez que lorsque vous encaissez.</p>
    <div class="cta-actions">
      <a href="/signup" class="btn-primary">Créer un compte gratuit</a>
      <a href="/fonctionnalite" class="btn-ghost">Voir les fonctionnalités →</a>
    </div>
  </div>
</section>
`;
}
