import { mountCheckoutFlow } from "/marketing/checkoutFlow.js";
import { mountTxnFlow } from "/marketing/txnFlow.js";
import { mountBlocsFonctionnalites } from "/marketing/blocsFonctionnalites.js";

export const title = "Xepay — Fonctionnalités";

export function render() {
  return `
<section class="page-hero reveal">
  <div class="eyebrow">Toutes les fonctionnalités</div>
  <h1>Né en Afrique de l'Ouest, <mark>connecté au monde</mark>.</h1>
  <p>Encaissez le monde entier par carte, retirez en francs CFA dans les huit pays de l'UEMOA. Une seule plateforme, d'un bout à l'autre.</p>
  <div class="flag-row" aria-hidden="true">
    <span class="flag-cell">🇸🇳</span>
    <span class="flag-cell">🇨🇮</span>
    <span class="flag-cell">🇧🇯</span>
    <span class="flag-cell">🇧🇫</span>
    <span class="flag-cell">🇳🇪</span>
    <span class="flag-cell">🇹🇬</span>
    <span class="flag-cell">🇬🇼</span>
    <span class="flag-cell">🇲🇱</span>
  </div>
</section>

<!-- ─── LIGNES LATÉRALES : mêmes repères que les vues Accueil et Tarif
     (page-rails, tracées au bord du conteneur 1240px du site). Les
     intitulés encadrés ci-dessous (.sec-rule) sont calés sur le même
     conteneur, donc leurs extrémités tombent exactement sur ces deux
     traits. ─── -->
<div class="page-rails">

<div class="sec-rule reveal"><span>Avant de commencer</span></div>

<section id="entreprise" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Votre société américaine</h2>
    <p class="feature-desc">C'est le point de passage obligatoire, et Xepay ne vous laisse pas le franchir seul. Stripe exige une entité qu'il reconnaît pour ouvrir votre compte : dans les faits, une LLC américaine. Si vous n'en avez pas, vous la créez depuis vos paramètres, avec notre partenaire doola — sans quitter Xepay, sans intermédiaire à démarcher.</p>
    <ul class="fc-list">
      <li>Création de LLC depuis la section Entreprise de vos paramètres</li>
      <li>Vous avez déjà une société reconnue par Stripe ? Vous sautez cette étape</li>
      <li>Raison sociale, représentant légal et documents gérés ensuite dans Xepay</li>
    </ul>
  </div>
</section>

<div class="sec-rule reveal"><span>Encaisser</span></div>

<section id="liens-de-paiement" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Liens de paiement</h2>
    <p class="feature-desc">Pas de site web ? Pas besoin. Créez un lien, partagez-le où vous voulez — WhatsApp, email, réseaux sociaux — et votre client paie par carte, sans compte ni application. Six formats, parce qu'un acompte de freelance et une billetterie n'ont pas les mêmes règles.</p>
    <div class="link-matrix">
      <div class="lm-head"></div>
      <div class="lm-head">Montant fixe</div>
      <div class="lm-head">Montant libre</div>

      <div class="lm-row-head">Usage unique</div>
      <div class="lm-cell">
        <strong>Facture, acompte, vente ponctuelle</strong>
        Le lien se désactive dès le premier paiement réussi. Aucun risque de double règlement.
      </div>
      <div class="lm-cell">
        <strong>Don unique, prestation sur devis</strong>
        Le client fixe lui-même le montant. Inutilisable après le premier paiement.
      </div>

      <div class="lm-row-head">Quota</div>
      <div class="lm-cell">
        <strong>Billetterie, édition limitée</strong>
        Vous choisissez combien de paiements le lien accepte avant de s'arrêter seul.
      </div>
      <div class="lm-cell">
        <strong>Collecte plafonnée, pré-vente</strong>
        Nombre de participants limité, montant libre pour chacun.
      </div>

      <div class="lm-row-head">Illimité</div>
      <div class="lm-cell">
        <strong>Lien boutique</strong>
        Produit ou service à prix fixe, partagé publiquement, payable autant de fois que nécessaire.
      </div>
      <div class="lm-cell">
        <strong>Pot de dons, soutien libre</strong>
        Chacun paie ce qu'il veut, sans limite de montant ni de nombre.
      </div>
    </div>
    <ul class="fc-list">
      <li>Encaissement en euros ou en dollars, au choix</li>
      <li>Suivi du statut en temps réel : en attente · payé · expiré</li>
      <li>Copie et partage du lien en un clic</li>
    </ul>
  </div>
</section>

<section id="paiement-en-ligne" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Paiement en ligne</h2>
    <p class="feature-desc">Encaissez directement sur votre propre site ou application. L'ensemble du parcours de paiement est traité et sécurisé par l'infrastructure Stripe, pendant que vous gardez le contrôle total de l'expérience d'achat.</p>
    <ul class="fc-list">
      <li>Page de paiement hébergée, reliée à votre site</li>
      <li>Page de paiement hébergée pour les montants libres, prête à l'emploi</li>
      <li>Aucune donnée bancaire qui transite ou ne reste chez Xepay</li>
    </ul>
    <!-- Illustration marketing (pas une capture) : données fictives,
         interface simplifiée, temps condensé. L'état posé ici est l'état
         FINAL - c'est lui qui s'affiche sans JavaScript et sous
         prefers-reduced-motion. L'animation vit dans marketing/checkoutFlow.js.
         Deux points sur lesquels la mise en scène ne triche PAS : la page
         de paiement est une page Stripe neutre, distincte du site du
         marchand et sans son logo ni ses couleurs (le branding marchand
         ne sort qu'en direct charge, voir services/stripe_branding_service.py),
         et le statut affiché est "Payé", le libellé réel de la colonne
         (statusMap, spa/views/transactions.js). -->
    <div class="xpf" data-xpf-scene data-xpf-step="done" data-xpf-rows="8" role="img"
         aria-label="Une cliente paie 39,00 USD par carte sur une page sécurisée par Stripe, sans logo ni couleurs du marchand, puis le paiement apparaît avec le statut Payé dans le tableau de bord Xepay du marchand.">
      <div class="xpf-stage">

        <div class="xpf-phone" aria-hidden="true">
          <div class="xpf-screen">
            <div class="xpf-notch"></div>
            <div class="xpf-status">
              <span class="xpf-time">14:32</span>
              <span class="xpf-icons">
                <svg viewBox="0 0 18 12" width="17" height="11" fill="currentColor"><rect x="0" y="8" width="3" height="4" rx="1"/><rect x="5" y="5.5" width="3" height="6.5" rx="1"/><rect x="10" y="3" width="3" height="9" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1"/></svg>
                <svg viewBox="0 0 16 12" width="15" height="11" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M1 4.2a10.5 10.5 0 0 1 14 0"/><path d="M3.6 7a6.8 6.8 0 0 1 8.8 0"/><circle cx="8" cy="10.2" r="1.1" fill="currentColor" stroke="none"/></svg>
                <svg viewBox="0 0 26 12" width="24" height="11" fill="none"><rect x="0.6" y="0.6" width="21" height="10.8" rx="3" stroke="currentColor" stroke-opacity=".45" stroke-width="1.2"/><rect x="2.2" y="2.2" width="15" height="7.6" rx="1.8" fill="currentColor"/><path d="M23.4 4.2v3.6a2.6 2.6 0 0 0 0-3.6z" fill="currentColor" fill-opacity=".45"/></svg>
              </span>
            </div>

            <!-- Page de paiement : capture du vrai checkout Xepay en mode
                 test. Les champs se remplissent par-dessus, sur un calque
                 calé au pixel près (voir .xpf-layer dans marketing.css). -->
            <img class="xpf-shot xpf-shot--a" src="/assets/checkout-carte.png" alt="" loading="lazy" width="452" height="664">
            <span class="xpf-layer" aria-hidden="true">
              <span class="xpf-type xpf-type--mail" data-xpf-f="mail"></span>
              <span class="xpf-type xpf-type--card" data-xpf-f="card"></span>
              <span class="xpf-type xpf-type--exp" data-xpf-f="exp"></span>
              <span class="xpf-type xpf-type--cvc" data-xpf-f="cvc"></span>
              <span class="xpf-paybtn" data-xpf-paybtn>Payer</span>
            </span>

            <div class="xpf-face xpf-face--ok">
              <span class="xpf-ok-mark">&#10003;</span>
              <div class="xpf-ok-title">Paiement réussi</div>
              <div class="xpf-ok-sub" data-xpf-ok-amount>18,00 USD</div>
            </div>
          </div>
        </div>

        <div class="xpf-dash" aria-hidden="true">
          <div class="xpf-dash-head">
            <img class="xpf-dash-logo" src="/assets/xepay-logo-full.png" alt="">
            <span class="xpf-dash-word">xepay</span>
          </div>
          <div class="xpf-kpis">
            <div class="xpf-kpi xpf-kpi--on"><span>Réussis</span><b data-xpf-count>8</b></div>
            <div class="xpf-kpi"><span>Remboursés</span><b>0</b></div>
            <div class="xpf-kpi"><span>En échec</span><b>0</b></div>
          </div>
          <div class="xpf-table">
            <div class="xpf-row xpf-row--head"><span>Client</span><span class="xpf-col-pm">Moyen</span><span class="xpf-col-type">Type</span><span>Montant</span><span class="xpf-col-date">Créé le</span><span class="xpf-col-date">Disponible le</span><span>Statut</span></div>
            <div class="xpf-row xpf-row--swap"><span>awa@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/visa.svg" alt="" loading="lazy">4242</span><span class="xpf-col-type">Lien</span><span class="xpf-amt">39,00 USD</span><span class="xpf-col-date">18 déc.</span><span class="xpf-col-date">25 déc.</span><span class="xpf-ok">Payé</span></div>
            <div class="xpf-row"><span>omar@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/mastercard.svg" alt="" loading="lazy">4444</span><span class="xpf-col-type">Abonnement</span><span class="xpf-amt">34,00 USD</span><span class="xpf-col-date">19 déc.</span><span class="xpf-col-date">26 déc.</span><span class="xpf-ok">Payé</span></div>
            <div class="xpf-row"><span>sarah@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/cashapp.svg" alt="" loading="lazy">Cash App</span><span class="xpf-col-type">Lien</span><span class="xpf-amt">46,00 USD</span><span class="xpf-col-date">20 déc.</span><span class="xpf-col-date">27 déc.</span><span class="xpf-ok">Payé</span></div>
            <div class="xpf-row"><span>koffi@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/apple-pay.svg" alt="" loading="lazy">Apple Pay</span><span class="xpf-col-type">Facture</span><span class="xpf-amt">25,00 USD</span><span class="xpf-col-date">21 déc.</span><span class="xpf-col-date">28 déc.</span><span class="xpf-ok">Payé</span></div>
            <div data-xpf-row-amount="58,00 EUR" class="xpf-row xpf-row--r5"><span>mariam@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/link.svg" alt="" loading="lazy">Link</span><span class="xpf-col-type">Lien</span><span class="xpf-amt">58,00 EUR</span><span class="xpf-col-date">21 déc.</span><span class="xpf-col-date">28 déc.</span><span class="xpf-ok">Payé</span></div>
            <div data-xpf-row-amount="29,00 USD" class="xpf-row xpf-row--r6"><span>ibrahim@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/google-pay.svg" alt="" loading="lazy">Google Pay</span><span class="xpf-col-type">Abonnement</span><span class="xpf-amt">29,00 USD</span><span class="xpf-col-date">22 déc.</span><span class="xpf-col-date">29 déc.</span><span class="xpf-ok">Payé</span></div>
            <div data-xpf-row-amount="72,00 USD" class="xpf-row xpf-row--r7"><span>fatou@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/visa.svg" alt="" loading="lazy">1881</span><span class="xpf-col-type">Lien</span><span class="xpf-amt">72,00 USD</span><span class="xpf-col-date">23 déc.</span><span class="xpf-col-date">30 déc.</span><span class="xpf-ok">Payé</span></div>
            <div data-xpf-row-amount="18,00 USD" class="xpf-row xpf-row--r8"><span>adama@example.com</span><span class="xpf-col-pm"><img class="xpf-pm" src="/assets/mastercard.svg" alt="" loading="lazy">8210</span><span class="xpf-col-type">Facture</span><span class="xpf-amt">18,00 USD</span><span class="xpf-col-date">24 déc.</span><span class="xpf-col-date">31 déc.</span><span class="xpf-ok">Payé</span></div>
          </div>
        </div>

      </div>
    </div>
  </div>
</section>

<section id="mode-de-paiement" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Moyens de paiement</h2>
    <p class="feature-desc">Vos clients voient les moyens de paiement adaptés à leur pays et à leur devise. Vous retrouvez la liste complète dans votre tableau de bord.</p>
    <div class="pm-logos">
      <div class="pm-logo"><img src="/assets/carte.svg" alt="" loading="lazy"><span>Carte bancaire</span></div>
      <div class="pm-logo"><img src="/assets/apple-pay.svg" alt="" loading="lazy"><span>Apple Pay</span></div>
      <div class="pm-logo"><img src="/assets/google-pay.svg" alt="" loading="lazy"><span>Google Pay</span></div>
      <div class="pm-logo"><img src="/assets/link.svg" alt="" loading="lazy"><span>Link</span></div>
      <div class="pm-logo"><img src="/assets/cashapp.svg" alt="" loading="lazy"><span>Cash App Pay</span></div>
      <div class="pm-logo"><img src="/assets/klarna-logo.svg" alt="" loading="lazy"><span>Klarna</span></div>
      <div class="pm-logo"><img src="/assets/affirm.svg" alt="" loading="lazy"><span>Affirm</span></div>
      <div class="pm-logo"><img src="/assets/ideal.svg" alt="" loading="lazy"><span>iDEAL | Wero</span></div>
      <div class="pm-logo"><img src="/assets/bancontact.svg" alt="" loading="lazy"><span>Bancontact</span></div>
      <div class="pm-logo"><img src="/assets/eps.svg" alt="" loading="lazy"><span>EPS</span></div>
    </div>
  
    <div class="xb">
<div class="p1-sc" id="p1-sc">
    <div class="p1-prod">
      <span class="p1-eti">Ce que vous mettez en place</span>
      <div class="p1-ar">
        <span class="p1-vi"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 12h18l-2.2 14.5a2 2 0 0 1-2 1.5H11.2a2 2 0 0 1-2-1.5z" fill="#cd8a56"/><path d="M11.5 12a4.5 4.5 0 0 1 9 0" fill="none" stroke="#171310" stroke-width="2" stroke-linecap="round"/><path d="M9.6 17.5h12.8M10.3 22h11.4" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity=".75"/></svg></span>
        <span><b>Panier tressé, moyen</b><small>Un lien par devise</small></span>
        <span class="p1-dev" id="p1-dev"><span class="num on" data-dev="USD">58,00 USD</span><span class="num" data-dev="EUR">54,00 EUR</span></span>
      </div>
    </div>

    <p class="p1-vers"><svg viewBox="0 0 15 22" aria-hidden="true"><path d="M7.5 1v17M2.5 14l5 6 5-6"/></svg>Chaque client voit les moyens de paiement de son pays et de sa devise.</p>

    <div class="ca p1-pay act" id="p1-pay">
      <div class="p1-cli">
        <span class="fl" id="p1-fl" role="img" aria-label="États-Unis"></span>
        <span class="p1-who"><b id="p1-mail">emma@example.com</b><span id="p1-loc">États-Unis</span></span>
        <span class="p1-mt num" id="p1-mt">58,00<i> USD</i></span>
      </div>
      <div class="p1-moy" id="p1-moy">
        <div class="p1-m"><span class="p1-r"></span>Carte bancaire<span class="p1-ic"><img src="/assets/carte-xepay.svg" alt="" style="--z:1.12"></span></div>
        <div class="p1-m"><span class="p1-r"></span>Cash App Pay<span class="p1-ic"><img src="/assets/cashapp.svg" alt="" style="--z:.86"></span></div>
        <div class="p1-m"><span class="p1-r"></span>Affirm<span class="p1-ic"><img src="/assets/affirm.svg" alt="" style="--z:.78"></span></div>
      </div>
      <div class="p1-btn num" id="p1-btn">Payer 58,00 USD</div>
    </div>

    <div class="p1-flags" id="p1-flags" aria-hidden="true"></div>
  </div>
    </div>
  </div>
</section>

<div class="sec-rule reveal"><span>Gérer vos clients</span></div>

<section id="commerce" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Clients, produits, abonnements et factures</h2>
    <p class="feature-desc">Si votre activité repose sur des paiements récurrents ou sur facturation, vous avez un back-office complet, pas un simple bouton. Vos clients, votre catalogue, vos abonnements et vos factures vivent dans Xepay — et les prélèvements à échéance se font tout seuls.</p>
    <ul class="fc-list">
      <li>Fiches clients et catalogue produits</li>
      <li>Abonnements récurrents, prélevés automatiquement à échéance</li>
      <li>Factures ponctuelles et échéances suivies</li>
      <li>Moyens de paiement et gestion du risque, par compte</li>
    </ul>
  
    <div class="xb">
<div class="p2-sc" id="p2-sc">
    <div class="ca" id="p2-cl">
      <div class="p2-id"><span class="p2-av">AD</span><span><b>Aminata Diallo</b><span>aminata@example.com</span></span></div>
      <div class="p2-meta"><span>Cliente depuis<b>mars 2026</b></span><span>Abonnements<b>2 actifs</b></span><span>Factures<b>7 réglées</b></span></div>
    </div>
    <div class="ca" id="p2-ab">
      <h3>Abonnement<span class="pil pil--ok" id="p2-pab">Prélevé</span></h3>
      <div class="gr num" style="margin-top:3px">49,00 <i>USD / mois</i></div>
      <div class="p2-ech"><span>Formule Atelier</span><b class="num" id="p2-dat" style="font-weight:500;color:var(--ink)">Prélevé aujourd'hui</b></div>
      <div class="p2-bar"><i id="p2-bari" style="width:100%"></i></div>
    </div>
    <div class="ca" id="p2-fa">
      <h3>Facture F-2026-318<span class="pil pil--ok" id="p2-pfa">Payé</span></h3>
      <div class="gr num" style="margin-top:3px">49,00 <i>USD</i></div>
      <div class="p2-fl"><span>Échéance</span><span style="display:flex;align-items:center;gap:8px"><b class="num" id="p2-tot">Réglée le 28 décembre</b><svg class="p2-ok vu" id="p2-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 13l4.5 4.5L19 7"/></svg></span></div>
    </div>
  </div>
    </div>
  </div>
</section>

<section id="shopify" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Shopify</h2>
    <p class="feature-desc">Votre boutique Shopify et Xepay parlent la même langue. Produits, commandes et clients sont synchronisés dans les deux sens, et chaque commande payée remonte automatiquement dans vos transactions.</p>
    <ul class="fc-list">
      <li>Synchronisation des produits, commandes et clients</li>
      <li>Commandes marquées payées automatiquement à l'encaissement</li>
          </ul>
  
    <div class="xb">
<div class="p3-sc" id="p3-sc">
    <svg class="li" aria-hidden="true"><defs><marker id="p3-ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.2" markerHeight="5.2" orient="auto-start-reverse"><path class="ar" d="M0 1.5L9 5L0 8.5z"/></marker></defs>
      <g id="p3-lh"><path class="w"/><path class="d"/><path class="p" pathLength="1" marker-end="url(#p3-ar)"/></g>
      <g id="p3-lb"><path class="w"/><path class="d"/><path class="p" pathLength="1" marker-end="url(#p3-ar)"/></g>
    </svg>
    <div class="ca act" id="p3-bo">
      <div class="p3-h"><span class="p3-shop" data-logo="shopify">Shopify</span><b>Commande #1042</b></div>
      <div class="p3-art">
        <div class="p3-a"><span class="p3-vi"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 12h18l-2.2 14.5a2 2 0 0 1-2 1.5H11.2a2 2 0 0 1-2-1.5z" fill="#cd8a56"/><path d="M11.5 12a4.5 4.5 0 0 1 9 0" fill="none" stroke="#171310" stroke-width="2" stroke-linecap="round"/><path d="M9.6 17.5h12.8M10.3 22h11.4" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity=".75"/></svg></span><span>Panier tressé, moyen</span><b class="num">48,00</b></div>
        <div class="p3-a"><span class="p3-vi"><svg viewBox="0 0 32 32" aria-hidden="true"><rect x="5" y="7" width="22" height="18" rx="3" fill="#dcab86"/><path d="M5 12c3.7 0 3.7 3 7.3 3s3.7-3 7.4-3 3.6 3 7.3 3M5 18c3.7 0 3.7 3 7.3 3s3.7-3 7.4-3 3.6 3 7.3 3" fill="none" stroke="#171310" stroke-width="1.7" stroke-linecap="round" opacity=".8"/></svg></span><span>Tissu imprimé, 3 m</span><b class="num">38,00</b></div>
      </div>
      <div class="p3-tot"><span>Total de la commande</span><b class="num">86,00 USD</b></div>
      <div class="p3-st paye" id="p3-st"><span>Statut côté boutique</span><span class="pil pil--ok" id="p3-pil">Payée</span></div>
    </div>
    <div class="ca act" id="p3-xp">
      <h3>Transaction Xepay<span class="pil pil--ok" id="p3-xst">Encaissé</span></h3>
      <div class="gr num" style="margin-top:3px"><span id="p3-xmt">86,00</span> <i>USD</i></div>
      <div class="p3-li">
        <div><span>Commission Xepay</span><b class="num" id="p3-xco">− 2,63 USD</b></div>
        <div><span>Frais Stripe</span><b class="num" id="p3-xfr">− 2,79 USD</b></div>
        <div class="net"><span>Net marchand</span><b class="num" id="p3-xnt">80,58 USD</b></div>
      </div>
    </div>
    <span class="jt num" id="p3-ja">Commande #1042</span>
    <span class="jt num" id="p3-jr">Payée</span>
  </div>
    </div>
  </div>
</section>

<div class="sec-rule reveal"><span>Recevoir votre argent</span></div>

<section id="multi-devises" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Deux devises à l'encaissement, une à l'arrivée</h2>
    <p class="feature-desc">Votre client paie en euros ou en dollars, selon ce qui lui parle. Vous, vous retirez en francs CFA sur votre banque locale, dans l'un des huit pays de l'UEMOA. C'est toute la chaîne Xepay, résumée en une ligne.</p>
    <div class="country-grid">
      <div class="country-item"><span class="country-flag">🇸🇳</span><div class="country-name">SÉNÉGAL</div></div>
      <div class="country-item"><span class="country-flag">🇨🇮</span><div class="country-name">CÔTE D'IVOIRE</div></div>
      <div class="country-item"><span class="country-flag">🇧🇯</span><div class="country-name">BÉNIN</div></div>
      <div class="country-item"><span class="country-flag">🇧🇫</span><div class="country-name">BURKINA</div></div>
      <div class="country-item"><span class="country-flag">🇲🇱</span><div class="country-name">MALI</div></div>
      <div class="country-item"><span class="country-flag">🇳🇪</span><div class="country-name">NIGER</div></div>
      <div class="country-item"><span class="country-flag">🇹🇬</span><div class="country-name">TOGO</div></div>
      <div class="country-item"><span class="country-flag">🇬🇼</span><div class="country-name">GUINÉE-B.</div></div>
    </div>
  
    <div class="xb">
<div class="p4-sc" id="p4-sc">
    <svg class="li" aria-hidden="true"><g id="p4-l1"><path class="w"/><path class="d"/><path class="p" pathLength="1"/></g><g id="p4-l2"><path class="w"/><path class="d"/><path class="p" pathLength="1"/></g><g id="p4-l3"><path class="w"/><path class="d"/><path class="p" pathLength="1"/></g></svg>
    <div class="p4-dev">
      <div class="p4-d act" id="p4-eur"><span>Client en Belgique</span><b class="num">380,00 €</b></div>
      <div class="p4-d act" id="p4-usd"><span>Client aux États-Unis</span><b class="num">1 120,00 $</b></div>
    </div>
    <div class="ca p4-wal" id="p4-wal"><span>Votre solde Xepay</span><b class="num"><span id="p4-wus">1 526,41</span><i> USD</i></b></div>
    <div class="p4-map" id="p4-map">
      <svg class="carte" viewBox="0 0 640 500" role="img" aria-label="Carte des huit pays de la zone UEMOA"><g><path class="pays" id="p4-BEN" d="M364.9 415.1L364.7 414.5L367.8 413.6L367.1 411.2L364.4 407.7L364.1 402.7L363.2 400.5L364.9 400.5L364.5 361.8L360.5 356.0L359.4 344.0L349.2 337.1L349.3 330.4L351.4 325.1L353.0 323.5L354.8 323.5L356.0 320.2L359.2 319.3L361.2 316.5L363.7 316.4L364.4 317.3L369.2 316.5L371.5 317.0L376.2 313.0L378.7 309.0L379.6 306.0L378.7 301.7L386.9 298.6L388.3 298.9L396.1 307.3L398.9 308.8L401.6 311.7L399.7 315.5L399.6 317.4L403.9 323.4L404.6 329.3L406.1 332.4L404.9 336.0L402.6 336.2L401.3 338.4L402.6 340.9L400.9 345.7L397.1 347.4L396.7 350.2L393.1 354.3L393.3 356.7L391.4 361.2L386.3 361.9L384.7 384.0L385.3 388.8L386.5 391.5L385.3 400.8L386.3 405.8L385.1 412.2L364.9 415.1Z"><title>Bénin</title></path><path class="pays" id="p4-BFA" d="M351.4 325.1L343.8 325.8L343.7 325.1L329.1 321.8L328.2 323.3L326.6 323.2L323.0 326.3L321.6 325.2L315.2 324.8L281.9 325.0L280.3 332.7L282.7 336.3L282.1 337.0L283.1 339.4L282.9 348.7L284.4 353.7L283.1 354.8L282.2 354.7L279.0 349.8L274.6 345.9L264.0 345.5L255.2 348.8L253.9 350.6L250.3 349.1L248.5 349.3L242.1 345.2L239.6 339.3L236.6 337.8L234.4 338.0L231.8 335.8L233.0 329.3L232.4 324.1L235.0 322.5L236.8 317.8L237.2 315.0L236.1 312.0L236.1 309.2L239.5 306.6L247.1 304.5L252.1 299.5L252.3 294.9L251.2 293.1L255.9 290.8L254.0 284.6L257.3 281.0L261.1 279.2L268.9 283.4L273.1 281.5L274.1 274.3L279.7 274.5L281.1 268.7L286.5 263.3L288.9 262.4L295.3 264.5L296.3 264.0L297.9 258.9L303.1 257.9L315.1 251.9L320.5 247.5L322.2 247.1L324.7 247.0L327.1 248.2L330.3 247.3L338.7 250.2L337.7 258.2L341.8 263.0L341.3 265.0L342.6 268.2L346.2 273.4L351.4 275.2L353.6 277.9L357.0 280.0L356.5 280.6L353.1 279.9L353.0 286.1L355.1 286.8L363.8 293.8L368.0 294.3L371.1 292.5L373.3 292.3L375.8 295.7L376.0 297.8L373.0 299.1L379.1 307.9L377.3 311.8L371.5 317.0L369.2 316.5L364.4 317.3L363.7 316.4L361.2 316.5L359.2 319.3L356.0 320.2L354.8 323.5L353.0 323.5L351.4 325.1Z"><title>Burkina Faso</title></path><path class="pays" id="p4-CIV" d="M277.1 435.5L276.6 436.2L274.2 435.7L274.8 435.1L277.1 435.5ZM185.8 340.8L189.1 339.4L191.9 335.8L195.0 335.6L197.1 337.5L197.5 339.0L202.3 340.0L203.9 341.2L204.8 340.6L204.4 339.1L205.2 337.4L210.0 337.3L210.7 331.5L212.4 332.8L215.0 333.3L214.9 331.2L218.0 330.2L219.3 336.3L218.4 338.9L220.7 340.1L222.2 340.2L225.8 336.5L231.1 335.6L234.4 338.0L236.6 337.8L239.6 339.3L242.1 345.2L248.5 349.3L250.3 349.1L253.9 350.6L255.2 348.8L264.0 345.5L274.6 345.9L279.0 349.8L282.2 354.7L284.4 353.7L284.8 357.5L283.5 361.9L284.5 362.3L286.2 366.5L288.0 377.7L286.0 378.8L286.0 380.7L282.7 382.9L279.5 391.9L279.0 396.6L274.4 404.0L274.2 407.0L275.0 412.6L278.8 424.6L279.5 425.8L282.6 426.6L283.3 429.8L282.2 435.0L279.7 435.6L275.6 434.1L275.9 431.4L275.0 431.2L272.3 435.4L262.5 433.7L260.4 432.4L257.9 432.1L249.8 432.6L248.8 433.5L258.0 433.0L259.4 433.6L243.4 435.3L241.1 434.1L236.2 433.9L234.7 435.0L240.4 435.4L224.5 437.7L207.1 444.0L194.1 450.0L193.2 441.2L193.7 436.4L194.8 435.8L196.2 431.8L196.8 427.6L195.8 422.1L189.4 419.6L187.7 414.8L186.0 413.8L180.3 413.2L177.2 410.5L174.4 409.6L179.4 404.1L180.0 400.8L177.5 390.7L176.6 389.9L177.6 389.1L181.3 390.0L185.4 380.1L184.7 378.4L180.9 376.8L181.2 373.0L184.7 372.3L188.9 372.8L190.5 374.6L191.6 373.9L190.8 369.5L189.6 368.1L186.5 366.8L186.8 363.2L189.8 361.3L187.2 359.2L187.6 354.9L185.0 355.3L183.1 353.4L182.7 344.4L185.8 340.8Z"><title>Côte d'Ivoire</title></path><path class="pays" id="p4-GNB" d="M23.3 299.2L26.9 299.3L33.9 297.2L39.6 297.6L44.5 296.6L51.6 293.0L78.9 293.1L79.9 296.8L79.3 300.0L74.8 301.8L74.8 302.5L78.7 305.8L78.8 311.0L74.7 312.3L68.9 312.4L65.4 314.4L61.1 315.3L54.4 326.1L53.5 324.7L54.2 322.3L51.1 324.4L51.2 322.0L49.3 322.1L47.9 320.8L48.6 317.4L46.3 317.2L47.2 315.5L53.9 313.6L53.0 312.4L50.9 311.9L47.5 313.3L45.9 311.2L46.5 308.9L51.3 308.4L53.3 307.6L53.8 306.5L51.7 307.3L47.1 307.0L40.0 310.4L37.7 310.0L38.1 307.1L34.0 307.5L30.5 305.0L32.0 301.4L28.5 302.1L23.3 299.2ZM34.5 323.8L33.0 324.1L32.2 322.8L35.4 321.2L35.6 322.7L34.5 323.8ZM38.5 323.4L37.3 323.8L37.8 321.3L38.5 323.4ZM41.7 320.9L41.7 321.6L40.7 321.3L41.9 319.2L43.0 319.5L41.7 320.9ZM44.9 314.8L43.7 314.8L46.2 312.9L46.2 314.2L44.9 314.8ZM38.4 316.1L37.6 316.7L36.2 315.9L37.3 313.6L38.2 313.8L38.4 316.1ZM36.9 308.2L35.9 310.5L34.7 310.3L33.8 308.3L36.9 308.2Z"><title>Guinée-Bissau</title></path><path class="pays" id="p4-MLI" d="M122.5 298.2L122.6 296.8L121.3 295.3L122.5 288.0L117.9 279.8L115.6 279.3L114.3 280.8L110.1 274.7L111.8 270.1L110.7 268.2L110.8 263.7L106.9 258.9L107.6 255.2L105.9 252.1L109.2 253.4L112.2 250.6L113.5 248.6L115.6 240.3L120.4 236.2L130.7 245.5L131.7 245.6L135.4 240.3L140.7 240.0L149.5 241.3L158.7 239.6L159.1 236.4L160.5 235.4L160.7 238.3L163.7 238.9L232.0 238.9L234.8 223.6L229.8 218.1L211.8 50.0L244.8 50.0L356.0 128.8L356.4 134.5L364.6 139.7L366.0 143.3L367.3 144.2L376.0 145.9L379.5 149.5L393.0 153.7L394.3 154.9L394.3 159.5L395.3 162.4L392.5 167.6L392.8 168.5L397.2 170.8L413.4 167.7L413.5 209.8L412.5 217.8L406.9 233.9L400.2 239.1L399.9 241.6L391.6 240.2L390.7 240.6L390.5 241.9L358.9 243.2L352.3 248.8L340.0 248.8L338.7 250.2L330.3 247.3L327.1 248.2L324.7 247.0L322.2 247.1L320.5 247.5L315.1 251.9L303.1 257.9L297.9 258.9L296.3 264.0L295.3 264.5L288.9 262.4L286.5 263.3L281.1 268.7L279.7 274.5L274.1 274.3L273.1 281.5L268.9 283.4L261.1 279.2L259.2 279.5L254.0 284.6L255.9 290.8L251.2 293.1L252.3 294.9L252.1 299.5L247.1 304.5L239.5 306.6L236.1 309.2L236.1 312.0L237.2 315.0L236.8 317.8L235.0 322.5L232.4 324.1L233.0 329.3L231.8 335.8L225.8 336.5L222.2 340.2L218.4 338.9L219.3 336.3L218.0 330.2L214.9 331.2L215.0 333.3L212.4 332.8L210.7 331.5L210.0 337.3L205.2 337.4L204.4 339.1L204.8 340.6L203.9 341.2L202.3 340.0L197.5 339.0L197.1 337.5L195.0 335.6L191.9 335.8L189.1 339.4L185.8 340.8L185.5 337.8L180.7 334.7L179.3 325.1L176.8 324.0L174.3 325.2L173.2 324.8L178.2 318.0L173.2 315.2L172.4 313.2L170.3 312.2L170.4 307.4L167.0 299.4L164.8 297.4L161.4 296.6L159.6 297.1L160.8 299.8L160.3 301.1L154.7 303.2L153.7 305.1L151.7 305.1L143.3 301.9L139.7 303.3L136.8 307.1L135.2 307.9L131.0 302.0L128.5 302.7L125.8 305.5L124.1 305.6L120.4 302.2L122.5 298.2Z"><title>Mali</title></path><path class="pays" id="p4-NER" d="M588.1 273.4L582.8 274.0L580.4 275.9L574.4 278.3L570.4 280.6L566.8 285.1L560.4 285.1L558.0 283.2L547.2 280.1L538.8 279.8L529.8 280.5L521.8 282.9L513.8 290.5L506.0 290.3L497.6 288.6L485.4 281.3L480.5 280.3L471.7 284.8L468.3 285.2L466.1 286.9L463.9 286.7L461.4 284.8L457.4 279.0L452.0 274.3L436.9 270.1L432.3 272.4L421.5 272.8L417.0 274.5L411.9 278.1L409.9 288.1L408.2 291.2L402.6 295.8L401.9 308.1L402.9 310.5L401.6 311.7L398.9 308.8L396.1 307.3L388.3 298.9L386.9 298.6L378.7 301.7L379.6 306.0L379.1 307.9L373.3 300.0L373.2 298.7L375.7 298.1L376.1 297.1L373.8 292.6L371.1 292.5L368.0 294.3L363.8 293.8L355.1 286.8L353.4 286.4L353.1 279.9L356.5 280.6L357.0 280.0L353.6 277.9L351.4 275.2L346.2 273.4L341.6 266.2L341.8 263.0L337.7 258.2L338.9 249.2L352.3 248.8L358.9 243.2L390.5 241.9L390.7 240.6L391.6 240.2L399.9 241.6L400.2 239.1L406.9 233.9L412.5 217.8L413.5 209.8L413.4 167.7L443.4 161.1L474.0 133.4L557.6 80.2L585.8 87.1L599.4 98.4L613.7 90.8L617.3 112.4L617.4 120.4L625.4 131.8L624.1 133.4L625.0 136.2L632.0 143.9L627.8 152.7L622.9 211.5L602.3 234.0L585.2 260.4L588.1 273.4Z"><title>Niger</title></path><path class="pays ici" id="p4-SEN" d="M105.9 252.1L107.6 255.2L106.9 258.9L110.8 263.7L110.7 268.2L111.8 270.1L110.1 274.7L114.3 280.8L115.6 279.3L117.9 279.8L122.5 288.0L121.3 295.3L122.6 296.8L122.5 298.2L110.3 298.4L105.7 299.7L96.3 297.3L93.8 295.8L91.3 296.6L90.9 293.9L51.6 293.0L44.5 296.6L39.6 297.6L33.9 297.2L26.9 299.3L23.3 299.2L22.0 296.9L22.4 295.9L28.4 294.3L25.5 292.3L23.5 294.4L22.7 294.8L22.3 294.0L22.4 285.6L24.5 283.9L39.7 283.9L40.1 280.6L49.9 279.3L52.4 276.2L65.7 281.7L69.3 282.4L76.7 280.4L77.1 279.1L76.6 277.7L74.3 276.5L66.3 277.2L56.4 271.8L53.2 271.3L47.3 272.9L45.7 275.6L26.1 275.6L25.7 273.7L22.3 269.5L25.1 266.9L21.9 267.6L21.7 265.9L18.5 260.0L16.5 258.4L14.8 255.4L11.5 253.7L10.2 253.8L9.7 255.2L8.0 253.2L15.2 250.0L20.9 242.8L26.0 234.3L28.4 225.2L32.2 218.8L40.9 219.7L53.0 217.4L53.5 216.4L56.0 216.0L63.9 216.4L68.3 217.9L74.3 223.1L76.3 226.3L83.0 226.5L86.0 229.6L88.6 236.6L93.8 239.7L95.1 243.8L105.9 252.1Z"><title>Sénégal</title></path><path class="pays" id="p4-TGO" d="M351.4 325.1L349.3 330.4L348.9 336.6L359.4 344.0L360.5 356.0L364.5 361.8L364.9 400.5L363.2 400.5L364.1 402.7L364.4 407.7L367.1 411.2L367.8 413.6L356.8 417.5L356.7 416.4L354.2 415.4L353.0 413.2L348.4 410.7L344.4 403.2L346.5 393.8L344.1 392.2L344.0 390.1L345.9 386.7L345.8 377.7L347.5 375.9L346.1 372.6L342.4 369.3L341.6 367.3L343.8 365.6L343.3 360.6L344.4 355.3L342.2 353.5L339.5 354.7L339.0 354.0L339.8 352.0L341.0 351.4L339.6 350.6L340.7 349.8L341.7 338.4L333.6 332.0L333.0 330.3L334.8 324.6L333.4 322.8L343.7 325.1L343.8 325.8L351.4 325.1Z"><title>Togo</title></path></g></svg>
      <span class="p4-bul vu" id="p4-bul" style="left:calc(10.2% + 14px);top:calc(52.1% - 44px)"><span class="fl" id="p4-bfl" aria-hidden="true"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#00853f" d="M0 0h10v20h-10z"/><path fill="#fdef42" d="M10 0h10v20h-10z"/><path fill="#e31b23" d="M20 0h10v20h-10z"/><path fill="#00853f" d="M15.0 6.4L15.8 8.8L18.4 8.9L16.4 10.4L17.1 12.9L15.0 11.4L12.9 12.9L13.6 10.4L11.6 8.9L14.2 8.8z"/></svg></span><span id="p4-bnm">Banque, Sénégal</span><i class="num" id="p4-bmt">908 479 F</i></span>
    </div>
    <span class="jt num" id="p4-j1"></span><span class="jt num" id="p4-j2"></span><span class="jt num" id="p4-j3"></span>
    <div class="p4-pied">
      <span class="p4-tot"><span>Reçu sur votre banque</span><b class="num" id="p4-tot">908 479 F</b></span>
      <span class="p4-tx">1 USD = <b id="p4-txv">595,174</b> F CFA
        <svg class="p4-spark" viewBox="0 0 120 26" preserveAspectRatio="none" aria-hidden="true"><path id="p4-sparkl" d="M4.0 22.0L26.4 10.5L48.8 6.2L71.2 16.8L93.6 13.7L116.0 4.0" fill="none" stroke="#bb875e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path><circle id="p4-sparkp" cx="116.0" cy="4.0" r="3" fill="#9e5419"></circle></svg></span>
    </div>
  </div>
    </div>
  </div>
</section>

<section id="solde-retraits" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Solde &amp; retraits</h2>
    <p class="feature-desc">Votre solde disponible, votre solde en attente, et un seul bouton pour retirer. Aucun virement automatique : c'est vous qui décidez quand l'argent part, et vous pouvez annuler tant qu'il n'est pas finalisé.</p>
    <ul class="fc-list">
      <li>Retrait local vers votre banque en zone UEMOA, via notre partenaire agréé Verto</li>
      <li>Historique complet de chaque retrait</li>
    </ul>
  
    <div class="xb">
<div class="p5-sc" id="p5-sc">
    <div class="p5-ph"><div class="p5-scr">
      <span class="p5-notch" aria-hidden="true"></span>
      <div class="p5-sb"><span class="num">9:41</span>
        <span class="p5-sb-r" aria-hidden="true">
          <svg viewBox="0 0 18 12"><path d="M1 9h2v3H1zM5 6.5h2V12H5zM9 4h2v8H9zM13 1.5h2V12h-2z"/></svg>
          <svg viewBox="0 0 16 12"><path d="M8 10.4a1.1 1.1 0 1 1 0 .1zM4.6 7.3a4.9 4.9 0 0 1 6.8 0l1.4-1.5a6.9 6.9 0 0 0-9.6 0zM1.2 4a9.7 9.7 0 0 1 13.6 0l1.2-1.4a11.7 11.7 0 0 0-16 0z"/></svg>
          <i></i></span></div>
      <div class="p5-hd"><h4>Solde</h4><span class="p5-av">AD</span></div>
      <div class="p5-sol">
        <span>Solde disponible</span><b class="num"><span id="p5-dis">1 480,00</span><i> USD</i></b>
        <div class="p5-bar" aria-hidden="true"><span class="dispo" id="p5-bd" style="width:82.2%"></span><span class="att" id="p5-ba" style="width:17.8%"></span></div>
        <div class="p5-leg">
          <div><u class="dispo"></u>Disponible<b class="num" id="p5-ld">1 480,00 USD</b></div>
          <div><u class="att"></u>En attente<b class="num" id="p5-la">320,00 USD</b></div>
        </div>
      </div>
      <button class="p5-go" id="p5-go" type="button"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v12M7 11l5 5 5-5M5 20h14"/></svg>Retirer des fonds</button>
      <div class="p5-hi">
        <h5>Historique des retraits</h5>
        <div id="p5-list">
          <div class="p5-li"><span class="p5-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span><span class="p5-am num">601 064 F</span><br><span class="p5-dt">Aujourd'hui, 14:02</span></span><span class="pil pil--ok">Crédité</span></div>
          <div class="p5-li"><span class="p5-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span><span class="p5-am num">450 798 F</span><br><span class="p5-dt">18 décembre</span></span><span class="pil pil--ok">Crédité</span></div>
          <div class="p5-li"><span class="p5-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span><span class="p5-am num">721 277 F</span><br><span class="p5-dt">4 décembre</span></span><span class="pil pil--ok">Crédité</span></div>
          <div class="p5-li"><span class="p5-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span><span class="p5-am num">360 639 F</span><br><span class="p5-dt">21 novembre</span></span><span class="pil pil--ok">Crédité</span></div>
        </div>
      </div>
      <nav class="p5-tabs" aria-hidden="true">
        <span class="p5-tab"><svg viewBox="0 0 24 24"><path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/></svg>Accueil</span>
        <span class="p5-tab ici"><svg viewBox="0 0 24 24"><path d="M3 7h18v12H3zM3 7l2-3h14l2 3M8 13h8"/></svg>Solde</span>
        <span class="p5-tab"><svg viewBox="0 0 24 24"><path d="M4 18V9M10 18V5M16 18v-6M20 18V8"/></svg>Transactions</span>
        <span class="p5-tab"><svg viewBox="0 0 24 24"><circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/></svg>Plus</span>
      </nav>
      <div class="p5-sh" id="p5-sh"><i class="poig" aria-hidden="true"></i>
        <h6>Montant à retirer</h6><p>Disponible : <span id="p5-dsp">2 480,00 USD</span></p>
        <div class="p5-ch"><span>USD</span><b class="num" id="p5-sai">1 000,00</b><u aria-hidden="true"></u></div>
        <div class="p5-cf">Confirmer le retrait</div>
      </div>
      <span class="p5-tap" id="p5-tap" aria-hidden="true"></span>
      <span class="p5-home" aria-hidden="true"></span>
    </div></div>
  </div>
    </div>
  </div>
</section>

<div class="sec-rule reveal"><span>Suivre votre activité</span></div>

<section id="transactions-en-direct" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Suivez chaque paiement</h2>
    <p class="feature-desc">Chaque paiement entrant apparaît en temps réel — filtrez par devise, statut ou date, ouvrez le détail d'une opération, retrouvez l'historique complet. Vous êtes aussi notifié par email à chaque moment qui compte, sans avoir à garder l'œil sur l'écran.</p>
    <ul class="fc-list">
      <li>Vue détaillée par paiement et par retrait</li>
      <li>Emails à l'encaissement, à l'échec, au remboursement, au retrait</li>
    </ul>
    <!-- Illustration marketing : clients et montants fictifs
         (example.com), interface simplifiée, temps condensé. L'état posé
         ici est l'état FINAL - c'est lui qui s'affiche sans JavaScript et
         sous prefers-reduced-motion. Animation : marketing/txnFlow.js.
         Les libellés sont ceux du produit : la colonne Statut dit "Payé",
         "Remboursé", "Échoué" (statusMap, spa/views/transactions.js) et
         les filtres sont les KPI réels de la vue Paiements - sans "En
         attente", qui n'y figure pas. -->
    <!-- >>> MAQUETTE TRANSACTIONS — généré par maquettes/build-transactions.py -->
<div class="xtr" data-xtr-scene data-xtr-rows="12" role="img"
     aria-label="Tableau des paiements Xepay : douze paiements apparaissent l'un après l'autre, puis la liste est filtrée sur les paiements échoués, avant de revenir à tous les paiements. Les colonnes Client et Statut restent visibles pendant que les colonnes du milieu défilent.">
  <div class="xtr-stagewrap">
    <svg class="xtr-cursor" viewBox="0 0 17 17" aria-hidden="true"><path d="M1.5 1.2 14 8.6l-5.3.9-2.4 5z" fill="#0f1115" stroke="#fff" stroke-width="1.3" stroke-linejoin="round"/></svg>
    <div class="xtr-panel">
      <div class="xtr-top">
        <div>
          <div class="xtr-title">Transactions</div>
          <div class="xtr-sub">Historique de tous vos paiements</div>
        </div>
        <div class="xtr-tools">
          <span class="xtr-icbtn" aria-hidden="true"><svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M14 8a6 6 0 1 1-1.8-4.3"/><path d="M14 2v3.4h-3.4"/></svg></span>
          <span class="xtr-btn"><svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2v8"/><path d="M4.7 7 8 10.3 11.3 7"/><path d="M2.5 13.5h11"/></svg>Export</span>
        </div>
      </div>
      <div class="xtr-chips"><button class="xtr-chip is-on" data-xtr-chip="">Tous</button><button class="xtr-chip" data-xtr-chip="paid">Réussi</button><button class="xtr-chip" data-xtr-chip="pending">En attente</button><button class="xtr-chip" data-xtr-chip="expired">Échoué</button></div>
      <div class="xtr-scroll" data-xtr-scroll>
        <table class="xtr-table">
          <thead><tr><th class="xtr-cli">Client</th><th>Moyen de paiement</th><th>Type</th><th class="xtr-num">Montant brut</th><th class="xtr-num">Commission globale</th><th class="xtr-num">Commission Xepay</th><th class="xtr-num">Frais Stripe</th><th class="xtr-num">Montant net marchand</th><th>Créé le</th><th>Disponible le</th><th class="xtr-st">Statut</th><th class="xtr-act">Actions</th></tr></thead>
          <tbody>
        <tr data-xtr-st="paid" style="--i:0"><td class="xtr-cli"><span class="xtr-mail">awa@example.com</span></td><td class="xtr-moy"><img src="../assets/visa.svg" alt="" loading="lazy">Visa</td><td>Lien</td><td class="xtr-num">58,00 USD</td><td class="xtr-num">3,77 USD</td><td class="xtr-num">1,79 USD</td><td class="xtr-num">1,98 USD</td><td class="xtr-num xtr-net">54,23 USD</td><td class="xtr-dat">24 déc. 2026 14:32</td><td class="xtr-dat">26 déc. 2026 14:32</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:1"><td class="xtr-cli"><span class="xtr-mail">koffi@example.com</span></td><td class="xtr-moy"><img src="../assets/mastercard.svg" alt="" loading="lazy">Mastercard</td><td>Facture</td><td class="xtr-num">25,00 USD</td><td class="xtr-num">1,93 USD</td><td class="xtr-num">0,80 USD</td><td class="xtr-num">1,13 USD</td><td class="xtr-num xtr-net">23,07 USD</td><td class="xtr-dat">24 déc. 2026 11:08</td><td class="xtr-dat">26 déc. 2026 11:08</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="expired" style="--i:2"><td class="xtr-cli"><span class="xtr-mail">yao@example.com</span></td><td class="xtr-moy"><img src="../assets/mastercard.svg" alt="" loading="lazy">Mastercard</td><td>Abonnement</td><td class="xtr-num">72,00 USD</td><td class="xtr-num">5,10 USD</td><td class="xtr-num">2,21 USD</td><td class="xtr-num">2,89 USD</td><td class="xtr-num xtr-net">66,90 USD</td><td class="xtr-dat">23 déc. 2026 19:51</td><td class="xtr-dat">-</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ko">Échoué</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="refunded" style="--i:3"><td class="xtr-cli"><span class="xtr-mail">ines@example.com</span></td><td class="xtr-moy"><img src="../assets/apple-pay.svg" alt="" loading="lazy">Apple Pay</td><td>Lien</td><td class="xtr-num">33,00 USD</td><td class="xtr-num">2,30 USD</td><td class="xtr-num">1,04 USD</td><td class="xtr-num">1,26 USD</td><td class="xtr-num xtr-net">30,70 USD</td><td class="xtr-dat">23 déc. 2026 16:20</td><td class="xtr-dat">25 déc. 2026 16:20</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ko">Remboursé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:4"><td class="xtr-cli"><span class="xtr-mail">omar@example.com</span></td><td class="xtr-moy"><img src="../assets/link.svg" alt="" loading="lazy">Link</td><td>Facture</td><td class="xtr-num">34,00 USD</td><td class="xtr-num">2,49 USD</td><td class="xtr-num">1,07 USD</td><td class="xtr-num">1,42 USD</td><td class="xtr-num xtr-net">31,51 USD</td><td class="xtr-dat">23 déc. 2026 09:44</td><td class="xtr-dat">25 déc. 2026 09:44</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="pending" style="--i:5"><td class="xtr-cli"><span class="xtr-mail">fatou@example.com</span></td><td class="xtr-moy"><img src="../assets/cashapp.svg" alt="" loading="lazy">Cash App</td><td>Lien</td><td class="xtr-num">120,00 USD</td><td class="xtr-num">7,43 USD</td><td class="xtr-num">3,65 USD</td><td class="xtr-num">3,78 USD</td><td class="xtr-num xtr-net">112,57 USD</td><td class="xtr-dat">22 déc. 2026 21:13</td><td class="xtr-dat">-</td><td class="xtr-st"><span class="xtr-pill xtr-pill--wa">En attente</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:6"><td class="xtr-cli"><span class="xtr-mail">mariam@example.com</span></td><td class="xtr-moy"><img src="../assets/visa.svg" alt="" loading="lazy">Visa</td><td>Abonnement</td><td class="xtr-num">49,00 USD</td><td class="xtr-num">3,58 USD</td><td class="xtr-num">1,52 USD</td><td class="xtr-num">2,06 USD</td><td class="xtr-num xtr-net">45,42 USD</td><td class="xtr-dat">22 déc. 2026 15:02</td><td class="xtr-dat">24 déc. 2026 15:02</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:7"><td class="xtr-cli"><span class="xtr-mail">ibrahim@example.com</span></td><td class="xtr-moy"><img src="../assets/google-pay.svg" alt="" loading="lazy">Google Pay</td><td>Lien</td><td class="xtr-num">16,50 USD</td><td class="xtr-num">1,33 USD</td><td class="xtr-num">0,55 USD</td><td class="xtr-num">0,78 USD</td><td class="xtr-num xtr-net">15,17 USD</td><td class="xtr-dat">22 déc. 2026 10:37</td><td class="xtr-dat">24 déc. 2026 10:37</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:8"><td class="xtr-cli"><span class="xtr-mail">adjoa@example.com</span></td><td class="xtr-moy"><img src="../assets/mastercard.svg" alt="" loading="lazy">Mastercard</td><td>Facture</td><td class="xtr-num">210,00 USD</td><td class="xtr-num">13,58 USD</td><td class="xtr-num">6,35 USD</td><td class="xtr-num">7,23 USD</td><td class="xtr-num xtr-net">196,42 USD</td><td class="xtr-dat">21 déc. 2026 18:26</td><td class="xtr-dat">23 déc. 2026 18:26</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:9"><td class="xtr-cli"><span class="xtr-mail">seydou@example.com</span></td><td class="xtr-moy"><img src="../assets/visa.svg" alt="" loading="lazy">Visa</td><td>Lien</td><td class="xtr-num">87,40 USD</td><td class="xtr-num">5,50 USD</td><td class="xtr-num">2,67 USD</td><td class="xtr-num">2,83 USD</td><td class="xtr-num xtr-net">81,90 USD</td><td class="xtr-dat">21 déc. 2026 13:19</td><td class="xtr-dat">23 déc. 2026 13:19</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:10"><td class="xtr-cli"><span class="xtr-mail">nafi@example.com</span></td><td class="xtr-moy"><img src="../assets/link.svg" alt="" loading="lazy">Link</td><td>Abonnement</td><td class="xtr-num">42,00 USD</td><td class="xtr-num">3,12 USD</td><td class="xtr-num">1,31 USD</td><td class="xtr-num">1,81 USD</td><td class="xtr-num xtr-net">38,88 USD</td><td class="xtr-dat">20 déc. 2026 20:05</td><td class="xtr-dat">22 déc. 2026 20:05</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:11"><td class="xtr-cli"><span class="xtr-mail">boubacar@example.com</span></td><td class="xtr-moy"><img src="../assets/apple-pay.svg" alt="" loading="lazy">Apple Pay</td><td>Facture</td><td class="xtr-num">64,75 USD</td><td class="xtr-num">4,43 USD</td><td class="xtr-num">1,99 USD</td><td class="xtr-num">2,44 USD</td><td class="xtr-num xtr-net">60,32 USD</td><td class="xtr-dat">20 déc. 2026 08:48</td><td class="xtr-dat">22 déc. 2026 08:48</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>
<!-- <<< MAQUETTE TRANSACTIONS -->
</section>

<section id="rapports-financiers" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Rapports financiers</h2>
    <p class="feature-desc">Votre activité méritait mieux qu'un export brut. Générez des rapports clairs de vos encaissements, filtrables par période ou par devise, prêts à partager avec votre comptable ou vos associés.</p>
    <ul class="fc-list">
      <li>Export CSV et PDF</li>
      <li>Rapport de solde Stripe consultable depuis le dashboard</li>
    </ul>
  
    <div class="xb">
<div class="p6-sc" id="p6-sc">
    <div class="ca p6-pan" id="p6-pan">
      <div class="p6-ct">
        <span class="p6-u"><span class="p6-lab">Période</span>
        <span class="p6-grp" id="p6-per"><button class="p6-c" type="button">7 jours</button><button class="p6-c on" type="button">30 jours</button><button class="p6-c" type="button">Trimestre</button><button class="p6-c" type="button">Année</button></span></span>
        <span class="p6-u"><span class="p6-lab">Devise</span>
        <span class="p6-grp" id="p6-dev"><button class="p6-c on" type="button">USD</button><button class="p6-c" type="button">EUR</button></span></span>
      </div>
      <div class="p6-kpi">
        <span><span>Encaissé</span><b class="num" id="p6-k1">4 860,00<i> USD</i></b></span>
        <span><span>Remboursé</span><b class="num" id="p6-k4">90,00<i> USD</i></b></span>
        <span><span>Total des frais</span><b class="num" id="p6-k2">300,04<i> USD</i></b></span>
        <span><span>Montant net</span><b class="num" id="p6-k3">4 469,96<i> USD</i></b></span>
      </div>
      <div class="p6-ch"><svg viewBox="0 0 640 168" id="p6-svg" role="img" aria-label="Encaissé par jour sur la période choisie"><line x1="0" x2="640" y1="134" y2="134" stroke="#33373f" stroke-opacity=".3"></line><rect class="bar" x="3.8" y="98.4" width="13.7" height="35.6" rx="2"></rect><text class="ax" x="10.7" y="152">1</text><rect class="bar" x="25.2" y="58.5" width="13.7" height="75.5" rx="2"></rect><rect class="bar" x="46.5" y="45.6" width="13.7" height="88.4" rx="2"></rect><rect class="bar" x="67.8" y="45.6" width="13.7" height="88.4" rx="2"></rect><rect class="bar" x="89.2" y="76.3" width="13.7" height="57.7" rx="2"></rect><text class="ax" x="96.0" y="152">5</text><rect class="bar" x="110.5" y="98.9" width="13.7" height="35.1" rx="2"></rect><rect class="bar" x="131.8" y="56.2" width="13.7" height="77.8" rx="2"></rect><rect class="bar" x="153.2" y="72.6" width="13.7" height="61.4" rx="2"></rect><rect class="bar" x="174.5" y="50.0" width="13.7" height="84.0" rx="2"></rect><rect class="bar" x="195.8" y="91.1" width="13.7" height="42.9" rx="2"></rect><text class="ax" x="202.7" y="152">10</text><rect class="bar top" x="217.2" y="16.0" width="13.7" height="118.0" rx="2"></rect><rect class="bar" x="238.5" y="78.4" width="13.7" height="55.6" rx="2"></rect><rect class="bar" x="259.8" y="21.6" width="13.7" height="112.4" rx="2"></rect><rect class="bar" x="281.2" y="95.7" width="13.7" height="38.3" rx="2"></rect><rect class="bar" x="302.5" y="77.2" width="13.7" height="56.8" rx="2"></rect><text class="ax" x="309.3" y="152">15</text><rect class="bar" x="323.8" y="73.3" width="13.7" height="60.7" rx="2"></rect><rect class="bar" x="345.2" y="33.9" width="13.7" height="100.1" rx="2"></rect><rect class="bar" x="366.5" y="57.0" width="13.7" height="77.0" rx="2"></rect><rect class="bar" x="387.8" y="37.8" width="13.7" height="96.2" rx="2"></rect><rect class="bar" x="409.2" y="67.6" width="13.7" height="66.4" rx="2"></rect><text class="ax" x="416.0" y="152">20</text><rect class="bar" x="430.5" y="73.5" width="13.7" height="60.5" rx="2"></rect><rect class="bar" x="451.8" y="62.7" width="13.7" height="71.3" rx="2"></rect><rect class="bar" x="473.2" y="50.4" width="13.7" height="83.6" rx="2"></rect><rect class="bar" x="494.5" y="42.8" width="13.7" height="91.2" rx="2"></rect><rect class="bar" x="515.8" y="70.5" width="13.7" height="63.5" rx="2"></rect><text class="ax" x="522.7" y="152">25</text><rect class="bar" x="537.2" y="82.0" width="13.7" height="52.0" rx="2"></rect><rect class="bar" x="558.5" y="30.1" width="13.7" height="103.9" rx="2"></rect><rect class="bar" x="579.8" y="65.4" width="13.7" height="68.6" rx="2"></rect><rect class="bar" x="601.2" y="16.9" width="13.7" height="117.1" rx="2"></rect><rect class="bar" x="622.5" y="50.3" width="13.7" height="83.7" rx="2"></rect><text class="ax" x="629.3" y="152">30</text></svg></div>
    </div>
    <div class="p6-doc vu" id="p6-doc">
      <div class="p6-pdf">
        <span class="xp">xepay</span>
        <h6>Rapport <em id="p6-ptit">mensuel</em></h6>
        <p class="so"><span id="p6-pso">1 au 30 novembre 2026, montants en USD</span><br>Boutique Exemple</p>
        <div class="hh">Encaissements et frais</div>
        <div class="bx"><div><b class="num" id="p6-pe">4 860,00</b><span>Encaissé</span></div><div><b class="num" id="p6-pf">300,04</b><span>Total des frais</span></div><div><b class="num" id="p6-pr">90,00</b><span>Remboursé</span></div></div>
        <div class="net"><span>Vous gardez</span><b class="num" id="p6-pn">4 469,96 USD</b></div>
        <table>
          <tr><td>Paiements reçus</td><td class="num" id="p6-t1">4 860,00</td></tr>
          <tr><td>Remboursements</td><td class="num" id="p6-t2">− 90,00</td></tr>
          <tr><td>Commission Xepay</td><td class="num" id="p6-t3">− 147,70</td></tr>
          <tr><td>Frais de paiement</td><td class="num" id="p6-t4">− 152,34</td></tr>
          <tr class="t"><td>Montant net</td><td class="num" id="p6-t5">4 469,96</td></tr>
        </table>
        <div class="mini" id="p6-mini" aria-hidden="true"><i style="height:30%"></i><i style="height:63%"></i><i style="height:74%"></i><i style="height:74%"></i><i style="height:48%"></i><i style="height:29%"></i><i style="height:65%"></i><i style="height:51%"></i><i style="height:70%"></i><i style="height:36%"></i><i style="height:98%"></i><i style="height:46%"></i><i style="height:94%"></i><i style="height:32%"></i><i style="height:47%"></i><i style="height:51%"></i><i style="height:83%"></i><i style="height:64%"></i><i style="height:80%"></i><i style="height:55%"></i><i style="height:50%"></i><i style="height:59%"></i><i style="height:70%"></i><i style="height:76%"></i><i style="height:53%"></i><i style="height:43%"></i><i style="height:87%"></i><i style="height:57%"></i><i style="height:98%"></i><i style="height:70%"></i></div>
        <footer><span>Rapport Xepay</span><span>page 1 sur 1</span></footer>
      </div>
      <p class="p6-dl">Rapport PDF généré</p>
    </div>
  </div>
    </div>
  </div>
</section>

<section id="assistant" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Alhu, votre assistant intégré</h2>
    <p class="feature-desc">Une question sur votre solde, une transaction que vous ne retrouvez pas, un doute sur l'état de votre compte Stripe ? Alhu vit dans votre tableau de bord et lit vos données réelles pour vous répondre — pas un chatbot de documentation.</p>
    <ul class="fc-list">
      <li>Solde, transactions, état du compte Stripe, permissions de votre équipe</li>
      <li>Répond sur vos données, pas sur des généralités</li>
    </ul>
  </div>
</section>

<div class="sec-rule reveal"><span>Votre compte</span></div>

<section id="equipe-roles" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Équipe &amp; rôles</h2>
    <p class="feature-desc">Votre activité grandit, votre équipe aussi. Invitez vos collaborateurs avec des rôles distincts et des permissions définies précisément — qui peut voir les paiements, qui peut déclencher un retrait, qui n'a accès qu'en lecture — sans jamais partager vos identifiants personnels.</p>
    <ul class="fc-list">
      <li>Cinq rôles — Propriétaire, Admin, Manager, Membre, Lecteur — inclus sur tout compte</li>
      <li>Quatorze capacités réglables une par une par le propriétaire</li>
      <li>Chaque membre garde ses propres identifiants</li>
    </ul>
  </div>
</section>

<section id="securite-compte" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Accès à votre compte</h2>
    <p class="feature-desc">Votre compte Xepay donne accès à votre argent : il se protège comme tel. Double authentification, clés de sécurité, connexion Google — et une alerte email dès qu'une nouvelle connexion a lieu.</p>
    <ul class="fc-list">
      <li>2FA par application d'authentification</li>
      <li>Clés de sécurité (passkeys)</li>
      <li>Connexion Google, et alerte email à chaque connexion</li>
    </ul>
  </div>
</section>

<section id="api" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>API &amp; webhooks</h2>
    <p class="feature-desc">Branchez Xepay à votre propre site, à votre application ou à vos outils internes. Générez vos clés, recevez les événements en temps réel, et vérifiez ce qui est parti.</p>
    <ul class="fc-list">
      <li>Clés API publique et secrète, générées depuis le dashboard</li>
      <li>Webhooks sortants, avec journal des envois</li>
    </ul>
  </div>
</section>

<section id="commission" class="feature-block reveal">
  <div class="feature-inner">
    <h2>Commission dégressive, visible en permanence</h2>
    <p class="feature-desc">Plus vous encaissez, moins vous payez : de 3% à 1,5% selon votre volume mensuel, plus 0,05 $ par transaction. Votre palier actuel et celui qui suit sont affichés dans vos paramètres.</p>
    <ul class="fc-list">
      <li>Aucun abonnement, aucun frais fixe</li>
      <li>Palier courant et seuil suivant visibles dans le dashboard</li>
    </ul>
  </div>
</section>

<section class="cta-section reveal">
  <div class="cta-inner">
    <h2>Lancez-vous <mark>sans frais initiaux</mark>.</h2>
    <p>Aucun abonnement, aucun frais fixe : vous ne payez qu'une commission sur ce que vous encaissez réellement. Aucune carte bancaire requise pour commencer.</p>
    <div class="cta-actions">
      <a href="/signup" class="btn-primary">Créer un compte gratuit</a>
      <a href="/tarif" class="btn-ghost">Voir les tarifs →</a>
    </div>
  </div>
</section>
</div>
`;
}

// Cette vue n'avait aucun mount() jusqu'ici. Le routeur marketing appelle
// mount(root) après avoir injecté le rendu, et conserve la fonction
// retournée pour la rappeler au changement de route (voir router.js:128).
export function mount(root) {
  // Chaque maquette rend sa propre fonction d'arrêt. Le routeur n'en appelle
  // qu'une, donc on les enchaîne : sans cela, l'observateur de la seconde
  // maquette survivrait au changement de route.
  const arrets = [mountCheckoutFlow(root), mountTxnFlow(root), mountBlocsFonctionnalites(root)];
  return () => arrets.forEach((arret) => arret());
}
