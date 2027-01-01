import { mountCta, ctaSectionHtml } from "/marketing/cta.js";

export const title = "Xepay — Tarifs";

export function render() {
  return `
<section class="page-hero reveal">
  <div class="eyebrow">Tarifs</div>
  <h1>Vous payez <mark>quand vous encaissez</mark>. Jamais avant.</h1>
  <p>Pas d'abonnement, pas de frais d'ouverture, pas d'engagement de durée. Deux lignes seulement sur chaque paiement — la commission Xepay et les frais de traitement Stripe. Les voici en entier, y compris celles que nous ne touchons pas.</p>
</section>

<!-- ─── LIGNES LATÉRALES : mêmes repères que la vue Accueil (page-rails,
     tracées au bord du conteneur 1240px du site) - les sections de cette
     page étaient à 1000px, d'où l'impression de contenu resserré au
     centre. ─── -->
<div class="page-rails">

<section class="pricing-model reveal">
  <div class="pm-card">
    <div class="pm-label">Ce que Xepay prélève</div>
    <div class="pm-rate">3% → 1,5%<span class="pm-plus">+ 0,05 $</span></div>
    <p class="pm-desc">Dégressif selon votre volume encaissé dans le mois, plus une part fixe de 0,05 $ par transaction. C'est notre <strong>seule</strong> source de revenus : aucun abonnement, aucun frais de dossier, aucune facturation à la fonctionnalité.</p>
  </div>
  <div class="pm-card pm-card-alt">
    <div class="pm-label">Ce que Stripe prélève</div>
    <div class="pm-rate">2,9%<span class="pm-plus">+ 0,30 $</span></div>
    <p class="pm-desc">Tarif d'un paiement par <strong>carte</strong>, retenu par Stripe directement sur votre compte connecté — nous ne l'encaissons pas et nous ne le margeons pas. Il change selon le moyen de paiement utilisé par votre client, la provenance de sa carte et l'outil d'encaissement : tout est détaillé plus bas.</p>
  </div>
</section>

<div class="disclaimer-strip reveal">
  <div>ℹ️</div>
  <div><strong>Xepay n'est pas une banque et ne détient aucun fonds.</strong>Chaque marchand dispose de son propre compte Stripe Connect, à son nom. Les paiements sont traités, sécurisés et conservés par Stripe. Xepay est la couche de gestion au-dessus : dashboard, liens, facturation, équipe, automatisations.</div>
</div>

<div class="sec-rule reveal"><span>Commission Xepay</span></div>

<section class="commission-section reveal">
  <h2 class="sec-title">Votre taux baisse pendant que vous grandissez.</h2>
  <p class="sec-sub">Quatre paliers, franchis automatiquement, sans contrat à renégocier ni palier à demander. Le taux change dans le mois, dès que le volume est atteint.</p>

  <div class="tier-list">
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">3%</div>
        <div class="tier-range">0 – 5 000 $ encaissés dans le mois</div>
      </div>
      <p class="tier-story">Vos premières ventes. Le taux de départ s'applique sans condition : pas de volume minimum à justifier, pas de validation à obtenir, pas de carte bancaire à déposer pour ouvrir le compte.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">2,5%</div>
        <div class="tier-range">5 000 – 20 000 $</div>
      </div>
      <p class="tier-story">Votre activité est lancée et vos encaissements deviennent réguliers. Le palier bascule le mois même où vous franchissez les 5 000 $ — rien à signaler, rien à activer.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">2%</div>
        <div class="tier-range">20 000 – 75 000 $</div>
      </div>
      <p class="tier-story">Plus de 240 000 $ par an. À ce niveau chaque demi-point se compte en salaires : passer de 2,5% à 2% sur 20 000 $, c'est 100 $ récupérés chaque mois.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">1,5%</div>
        <div class="tier-range">75 000 $ et plus</div>
      </div>
      <p class="tier-story">Notre taux plancher : la moitié du taux de départ. Atteint par le volume seul, sans engagement annuel et sans passer par un commercial.</p>
    </div>
  </div>

  <p class="sec-note">Les paliers fonctionnent comme des tranches d'impôt. Si vous encaissez 25 000 $ ce mois-ci, les 5 000 premiers restent à 3%, les 15 000 suivants à 2,5%, et seuls les 5 000 derniers passent à 2%. Jamais de recalcul rétroactif sur ce qui est déjà encaissé, et le compteur repart à zéro le 1<sup>er</sup> de chaque mois.</p>
</section>

<section class="calc-section reveal">
  <div class="calc-card">
    <div class="calc-head">Un paiement de 1 000 $ par carte, encaissé via un lien, au taux de départ</div>
    <div class="calc-line"><span>Frais Stripe <em>2,9% + 0,30 $</em></span><strong>− 29,30 $</strong></div>
    <div class="calc-line"><span>Commission Xepay <em>3% + 0,05 $</em></span><strong>− 30,05 $</strong></div>
    <div class="calc-line total"><span>Vous recevez</span><strong>940,65 $</strong></div>
    <div class="calc-foot">Le même paiement, une fois au palier 1,5% : <strong>955,65 $</strong>. Seul le taux Xepay bouge — les frais Stripe, eux, ne dépendent pas de votre volume.</div>
  </div>
</section>

<section class="method-section reveal">
  <div class="method-block">
    <div class="mb-main">
      <div class="mb-top">
        <div class="mb-titles">
          <div class="mb-tag">Lien de paiement</div>
          <h2>Le moins cher, et le plus rapide à mettre en place.</h2>
        </div>
        <div class="mb-rate">2,9% + 0,30 $<span>aucun supplément Stripe</span></div>
      </div>
      <div class="mb-body">
        <div class="mb-inner">
          <p>Vous créez le lien, vous l'envoyez, le client paie. Il n'a ni compte à créer, ni application à installer. Stripe ne facture ici que son tarif de traitement : rien de plus pour le lien lui-même, parce qu'il n'y a aucune mécanique à faire tourner derrière — pas d'échéancier, pas de relance, pas de document à produire.</p>
          <ul class="fc-list">
            <li>Vente ponctuelle, acompte, commande reçue par WhatsApp ou Instagram</li>
            <li>Montant fixe ou libre, expiration configurable</li>
            <li>Sur 1 000 $ encaissés : 29,30 $ de frais Stripe</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="mb-side"><div class="mb-inner">
      <div class="mb-preview">
        <div class="mb-preview-head"><span class="mb-preview-dot"></span>xepay.link/atelier-koura</div>
        <div class="mb-preview-body">
          <div class="mb-preview-row"><span>Commande #482</span><b>1 000,00 $</b></div>
          <div class="mb-preview-hr"></div>
          <div class="mb-preview-total"><span>Total</span><b>1 000,00 $</b></div>
          <div class="mb-preview-btn">Payer</div>
        </div>
      </div>
    </div></div>
  </div>

  <div class="method-block">
    <div class="mb-main">
      <div class="mb-top">
        <div class="mb-titles">
          <div class="mb-tag">Abonnement</div>
          <h2>0,7% de plus, pour ne plus jamais relancer un client.</h2>
        </div>
        <div class="mb-rate">2,9% + 0,30 $<span>+ 0,7%</span></div>
      </div>
      <div class="mb-body">
        <div class="mb-inner">
          <p>Stripe facture ce supplément parce qu'il prend en charge toute la récurrence à votre place : prélèvement au bon jour, nouvelle tentative après un échec de carte, relance des cartes qui arrivent à expiration, prorata quand un client change de formule en cours de mois. Sans ça, il faudrait courir après chaque échéance à la main.</p>
          <ul class="fc-list">
            <li>Forfait mensuel ou annuel, maintenance, service récurrent</li>
            <li>Sur un abonnement de 100 $ : 3,90 $ de frais Stripe, contre 3,20 $ pour un lien</li>
            <li>Le supplément ne porte que sur les paiements d'abonnement, pas sur le reste de votre activité</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="mb-side"><div class="mb-inner">
      <div class="mb-preview">
        <div class="mb-preview-head"><span class="mb-preview-dot"></span>Atelier Koura · Forfait Studio</div>
        <div class="mb-preview-body">
          <div class="mb-preview-plan"><span>Abonnement mensuel</span><span class="mb-preview-badge">Actif</span></div>
          <div class="mb-preview-row"><span>Montant</span><b>100,00 $ / mois</b></div>
          <div class="mb-preview-row"><span>Prochain prélèvement</span><b>15 fév.</b></div>
        </div>
      </div>
    </div></div>
  </div>

  <div class="method-block">
    <div class="mb-main">
      <div class="mb-top">
        <div class="mb-titles">
          <div class="mb-tag">Facture</div>
          <h2>0,4% de plus, pour un document qui tient devant un comptable.</h2>
        </div>
        <div class="mb-rate">2,9% + 0,30 $<span>+ 0,4%</span></div>
      </div>
      <div class="mb-body">
        <div class="mb-inner">
          <p>C'est l'outil du B2B : numérotation séquentielle, PDF conforme, page de paiement hébergée, statut payée / en retard suivi pour vous. Votre client professionnel reçoit un document opposable et paie à 30 jours — vous, vous savez exactement où en est chaque facture.</p>
          <ul class="fc-list">
            <li>Prestation sur devis, client professionnel, paiement à échéance</li>
            <li>Sur une facture de 2 500 $ : 82,80 $ de frais Stripe</li>
            <li>Moins cher qu'un abonnement (0,4% contre 0,7%) : il n'y a pas de cycle à gérer dans la durée</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="mb-side"><div class="mb-inner">
      <div class="mb-preview">
        <div class="mb-preview-head"><span class="mb-preview-dot"></span>Facture · Atelier Koura</div>
        <div class="mb-preview-body">
          <div class="mb-preview-plan"><span>Studio Lumen</span><span class="mb-preview-badge mb-preview-badge-muted">Payée</span></div>
          <div class="mb-preview-total"><span>Total</span><b>2 500,00 $</b></div>
        </div>
      </div>
    </div></div>
  </div>
</section>

<div class="sec-rule reveal"><span>Carte de votre client</span></div>

<section class="commission-section reveal">
  <h2 class="sec-title">Deux suppléments ne dépendent ni de nous, ni de Stripe.</h2>
  <p class="sec-sub">Le tarif de 2,9% + 0,30 $ vaut pour une carte émise dans le même pays que votre compte. Au-delà, ce sont les réseaux bancaires qui facturent — Stripe ne fait que répercuter.</p>

  <div class="tier-list">
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">+1,5%</div>
        <div class="tier-range">Carte internationale</div>
      </div>
      <p class="tier-story">La banque émettrice étrangère facture plus cher l'autorisation et porte un risque de fraude plus élevé. Ce supplément est le même chez tous les prestataires de paiement sérieux — personne ne l'absorbe.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">+1%</div>
        <div class="tier-range">Conversion de devise</div>
      </div>
      <p class="tier-story">Votre client paie dans une devise, votre compte est réglé dans une autre. Le taux appliqué est le taux du marché au moment du paiement, ce 1% étant le coût de l'opération de change elle-même.</p>
    </div>
  </div>

  <p class="sec-note">Concrètement : une carte américaine sur un compte américain, c'est 2,9% + 0,30 $. La même somme payée par une carte européenne en euros, convertie en dollars, c'est 2,9% + 1,5% + 1% + 0,30 $ — soit 5,4% + 0,30 $ sur ce paiement précis. Un détail qui compte quand une partie de votre clientèle est à l'étranger.</p>
</section>

<div class="sec-rule reveal"><span>Autres moyens de paiement</span></div>

<section class="commission-section reveal">
  <h2 class="sec-title">La carte n'est pas le moyen le plus cher. Ni le moins cher.</h2>
  <p class="sec-sub">Vos clients ne paient pas tous par carte. Chaque moyen activé sur votre compte a son propre tarif Stripe, et les écarts sont considérables — du simple forfait de 0,80 $ au paiement fractionné à 6%. Savoir lequel privilégier sur une grosse facture change réellement ce que vous encaissez.</p>

  <div class="tier-list">
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">0,80 $</div>
        <div class="tier-range">iDEAL / Wero — Pays-Bas</div>
      </div>
      <p class="tier-story">Un forfait fixe, sans aucun pourcentage : le tarif ne bouge pas, que la facture soit de 50 $ ou de 50 000 $. De loin le moyen le plus avantageux sur les gros montants — à proposer en priorité à un client néerlandais.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">1,4% + 0,30 $</div>
        <div class="tier-range">Bancontact — Belgique</div>
      </div>
      <p class="tier-story">Moitié moins cher que la carte. C'est le moyen de paiement dominant en Belgique : le proposer n'est pas seulement une question de confort client, c'est aussi une économie sur chaque encaissement.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">1,6% + 0,30 $</div>
        <div class="tier-range">EPS — Autriche</div>
      </div>
      <p class="tier-story">Virement bancaire instantané autrichien, également moins cher que la carte. Paiement confirmé immédiatement, sans risque d'impayé ultérieur comme sur un prélèvement.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">1,9% + 0,30 $</div>
        <div class="tier-range">BLIK — Pologne</div>
      </div>
      <p class="tier-story">Paiement par code à usage unique généré dans l'application bancaire du client. Toujours en dessous du tarif carte, et très largement utilisé en Pologne.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">2,9% + 0,30 $</div>
        <div class="tier-range">Carte, Link, Cash App Pay</div>
      </div>
      <p class="tier-story">Le tarif de référence. Link réutilise une carte déjà enregistrée chez Stripe et Cash App Pay s'adresse au marché américain : dans les deux cas, le coût reste celui d'un paiement par carte.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">5,99% + 0,30 $</div>
        <div class="tier-range">Klarna — paiement en plusieurs fois</div>
      </div>
      <p class="tier-story">Le client règle en trois ou quatre fois, vous êtes payé immédiatement et en totalité : Stripe et Klarna portent le risque d'impayé à votre place, et c'est ce que ce tarif achète. À noter, il tombe à 2,99% + 0,45 $ pour un compte en zone euro.</p>
    </div>
    <div class="tier-row">
      <div class="tier-main">
        <div class="tier-rate">6% + 0,30 $</div>
        <div class="tier-range">Affirm — paiement fractionné</div>
      </div>
      <p class="tier-story">Même principe que Klarna, sur le marché américain, pour des paniers généralement plus élevés. C'est le moyen le plus cher de la liste : à réserver aux ventes qui ne se feraient pas sans facilité de paiement.</p>
    </div>
  </div>

  <p class="sec-note">La même facture de <strong>2 500 $</strong> ne vous coûte pas du tout la même chose selon le moyen utilisé : <strong>0,80 $</strong> en iDEAL, <strong>35,30 $</strong> en Bancontact, <strong>72,80 $</strong> par carte, <strong>150,30 $</strong> en Affirm. Soit un écart de 1 à 188 entre les deux extrêmes, sur un encaissement identique. PayNow (Singapour) et PromptPay (Thaïlande), également activés, n'ont pas de tarif publié par Stripe — il faut le leur demander directement.</p>
</section>

<div class="sec-rule reveal"><span>Questions fréquentes</span></div>

<section class="faq-section reveal">
  <details class="faq-item" open>
    <summary>Pourquoi deux lignes de frais plutôt qu'un seul taux global ?</summary>
    <p>Parce que nous ne prélevons pas les frais Stripe à votre place : Stripe les retient directement sur votre compte connecté, nous n'y touchons pas. Annoncer un taux unique nous obligerait à prendre une marge de sécurité sur des frais que nous ne contrôlons pas (une carte internationale coûte 1,5% de plus, une conversion 1% de plus) — et c'est vous qui paieriez cette marge, sur chaque paiement, y compris ceux qui n'en relèvent pas.</p>
  </details>
  <details class="faq-item">
    <summary>Est-ce que Xepay détient mes fonds ?</summary>
    <p>Non, à aucun moment. Chaque marchand dispose de son propre compte Stripe Connect, ouvert à son nom. Les paiements sont traités et conservés par Stripe, et vos retraits partent de ce compte vers votre banque. Xepay n'a jamais la main sur l'argent — uniquement sur la gestion, le suivi et l'automatisation au-dessus.</p>
  </details>
  <details class="faq-item">
    <summary>Que se passe-t-il quand je franchis un palier en cours de mois ?</summary>
    <p>Le taux bascule immédiatement pour la suite du mois, sans action de votre part. Les paiements déjà encaissés au palier précédent ne sont pas recalculés — ni en votre faveur, ni en la nôtre. Le compteur de volume repart à zéro le 1<sup>er</sup> de chaque mois, et vous repartez donc au taux de départ, puis redescendez au fil de vos encaissements.</p>
  </details>
  <details class="faq-item">
    <summary>Et sur un remboursement ?</summary>
    <p>Stripe ne restitue pas ses frais de traitement sur un paiement remboursé, et la commission Xepay n'est pas rendue non plus — elle porte sur l'encaissement, qui a bien eu lieu. Au moment de rembourser, vous choisissez explicitement : rendre le montant brut (votre solde absorbe alors la commission non restituée) ou rendre le net réellement reçu. Rien n'est décidé à votre place.</p>
  </details>
  <details class="faq-item">
    <summary>Les frais Stripe sont-ils identiques pour tous les moyens de paiement ?</summary>
    <p>Non, et les écarts sont importants : de 0,80 $ forfaitaires en iDEAL à 6% + 0,30 $ en Affirm, en passant par 1,4% + 0,30 $ en Bancontact. Le détail de chaque moyen activé sur votre compte est listé plus haut. Un virement bancaire américain (ACH) est par ailleurs à 0,8%, plafonné à 5 $. Le montant exact prélevé apparaît de toute façon sur chaque transaction dans votre dashboard.</p>
  </details>
  <details class="faq-item">
    <summary>Qu'est-ce qu'un compte Stripe Connect ?</summary>
    <p>C'est l'infrastructure de paiement que Stripe réserve aux plateformes. Chaque marchand Xepay possède son propre compte individuel, certifié PCI DSS, capable d'encaisser par carte en euros et en dollars partout où Stripe accepte les paiements. C'est ce qui permet à Xepay de gérer vos opérations sans jamais devenir l'intermédiaire financier de vos fonds.</p>
  </details>
</section>

${ctaSectionHtml()}
</div>
`;
}

export function mount(root) {
  return mountCta(root);
}
