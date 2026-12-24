import { mountCheckoutFlow } from "/marketing/checkoutFlow.js";
import { mountTxnFlow } from "/marketing/txnFlow.js";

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
    <p class="feature-desc">Xepay ne restreint pas la liste : ce que Stripe propose à vos clients, vous le décidez depuis la sous-vue Moyens de paiement de votre tableau de bord. Voici ceux que votre compte reconnaît.</p>
    <div class="pm-logos">
      <div class="pm-logo"><img src="/assets/carte.svg" alt="" loading="lazy"><span>Carte bancaire</span></div>
      <div class="pm-logo"><img src="/assets/apple-pay.svg" alt="" loading="lazy"><span>Apple Pay</span></div>
      <div class="pm-logo"><img src="/assets/google-pay.svg" alt="" loading="lazy"><span>Google Pay</span></div>
      <div class="pm-logo"><img src="/assets/link.svg" alt="" loading="lazy"><span>Link</span></div>
      <div class="pm-logo"><img src="/assets/cashapp.svg" alt="" loading="lazy"><span>Cash App Pay</span></div>
      <div class="pm-logo"><img src="/assets/klarna-logo.svg" alt="" loading="lazy"><span>Klarna</span></div>
      <div class="pm-logo"><img src="/assets/affirm.svg" alt="" loading="lazy"><span>Affirm</span></div>
      <div class="pm-logo"><img src="/assets/ideal.svg" alt="" loading="lazy"><span>iDEAL</span></div>
      <div class="pm-logo"><img src="/assets/bancontact.svg" alt="" loading="lazy"><span>Bancontact</span></div>
      <div class="pm-logo"><img src="/assets/eps.svg" alt="" loading="lazy"><span>EPS</span></div>
      <div class="pm-logo"><img src="/assets/blik-logo.svg" alt="" loading="lazy"><span>BLIK</span></div>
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
      <li>Factures ponctuelles, relances et échéances suivies</li>
      <li>Moyens de paiement et gestion du risque, par compte</li>
    </ul>
  </div>
</section>

<section id="shopify" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Shopify</h2>
    <p class="feature-desc">Votre boutique Shopify et Xepay parlent la même langue. Produits, commandes et clients sont synchronisés dans les deux sens, et chaque commande payée remonte automatiquement dans vos transactions.</p>
    <ul class="fc-list">
      <li>Synchronisation des produits, commandes et clients</li>
      <li>Commandes marquées payées automatiquement à l'encaissement</li>
      <li>Pas encore de boutique ? Demandez-en une prête à l'emploi depuis Xepay</li>
    </ul>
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
  </div>
</section>

<section id="solde-retraits" class="feature-block alt reveal">
  <div class="feature-inner">
    <h2>Solde &amp; retraits</h2>
    <p class="feature-desc">Votre solde disponible, votre solde en attente, et un seul bouton pour retirer. Aucun virement automatique : c'est vous qui décidez quand l'argent part, et vous pouvez annuler tant qu'il n'est pas finalisé.</p>
    <ul class="fc-list">
      <li>Retrait local vers votre banque en zone UEMOA, via notre partenaire agréé Verto</li>
      <li>Ou retrait vers un compte bancaire US/EU, si vous en disposez déjà</li>
      <li>Historique complet de chaque retrait, quelle que soit la destination</li>
    </ul>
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
        <tr data-xtr-st="paid" style="--i:0"><td class="xtr-cli"><span class="xtr-mail">awa@example.com</span></td><td class="xtr-moy"><img src="../assets/visa.svg" alt="" loading="lazy">Visa</td><td>Lien</td><td class="xtr-num">58,00 USD</td><td class="xtr-num">2,44 USD</td><td class="xtr-num">1,00 USD</td><td class="xtr-num">1,44 USD</td><td class="xtr-num xtr-net">55,56 USD</td><td class="xtr-dat">24 déc. 2026 14:32</td><td class="xtr-dat">26 déc. 2026 14:32</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:1"><td class="xtr-cli"><span class="xtr-mail">koffi@example.com</span></td><td class="xtr-moy"><img src="../assets/mastercard.svg" alt="" loading="lazy">Mastercard</td><td>Facture</td><td class="xtr-num">25,00 USD</td><td class="xtr-num">1,33 USD</td><td class="xtr-num">0,50 USD</td><td class="xtr-num">0,83 USD</td><td class="xtr-num xtr-net">23,67 USD</td><td class="xtr-dat">24 déc. 2026 11:08</td><td class="xtr-dat">26 déc. 2026 11:08</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="expired" style="--i:2"><td class="xtr-cli"><span class="xtr-mail">yao@example.com</span></td><td class="xtr-moy"><img src="../assets/mastercard.svg" alt="" loading="lazy">Mastercard</td><td>Abonnement</td><td class="xtr-num">72,00 USD</td><td class="xtr-num">2,98 USD</td><td class="xtr-num">1,20 USD</td><td class="xtr-num">1,78 USD</td><td class="xtr-num xtr-net">69,02 USD</td><td class="xtr-dat">23 déc. 2026 19:51</td><td class="xtr-dat">-</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ko">Échoué</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="refunded" style="--i:3"><td class="xtr-cli"><span class="xtr-mail">ines@example.com</span></td><td class="xtr-moy"><img src="../assets/apple-pay.svg" alt="" loading="lazy">Apple Pay</td><td>Lien</td><td class="xtr-num">33,00 USD</td><td class="xtr-num">1,66 USD</td><td class="xtr-num">0,66 USD</td><td class="xtr-num">1,00 USD</td><td class="xtr-num xtr-net">31,34 USD</td><td class="xtr-dat">23 déc. 2026 16:20</td><td class="xtr-dat">25 déc. 2026 16:20</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ko">Remboursé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:4"><td class="xtr-cli"><span class="xtr-mail">omar@example.com</span></td><td class="xtr-moy"><img src="../assets/link.svg" alt="" loading="lazy">Link</td><td>Facture</td><td class="xtr-num">34,00 USD</td><td class="xtr-num">1,70 USD</td><td class="xtr-num">0,68 USD</td><td class="xtr-num">1,02 USD</td><td class="xtr-num xtr-net">32,30 USD</td><td class="xtr-dat">23 déc. 2026 09:44</td><td class="xtr-dat">25 déc. 2026 09:44</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="pending" style="--i:5"><td class="xtr-cli"><span class="xtr-mail">fatou@example.com</span></td><td class="xtr-moy"><img src="../assets/cashapp.svg" alt="" loading="lazy">Cash App</td><td>Lien</td><td class="xtr-num">120,00 USD</td><td class="xtr-num">4,78 USD</td><td class="xtr-num">2,40 USD</td><td class="xtr-num">2,38 USD</td><td class="xtr-num xtr-net">115,22 USD</td><td class="xtr-dat">22 déc. 2026 21:13</td><td class="xtr-dat">-</td><td class="xtr-st"><span class="xtr-pill xtr-pill--wa">En attente</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:6"><td class="xtr-cli"><span class="xtr-mail">mariam@example.com</span></td><td class="xtr-moy"><img src="../assets/visa.svg" alt="" loading="lazy">Visa</td><td>Abonnement</td><td class="xtr-num">49,00 USD</td><td class="xtr-num">2,11 USD</td><td class="xtr-num">0,98 USD</td><td class="xtr-num">1,13 USD</td><td class="xtr-num xtr-net">46,89 USD</td><td class="xtr-dat">22 déc. 2026 15:02</td><td class="xtr-dat">24 déc. 2026 15:02</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:7"><td class="xtr-cli"><span class="xtr-mail">ibrahim@example.com</span></td><td class="xtr-moy"><img src="../assets/google-pay.svg" alt="" loading="lazy">Google Pay</td><td>Lien</td><td class="xtr-num">16,50 USD</td><td class="xtr-num">0,96 USD</td><td class="xtr-num">0,33 USD</td><td class="xtr-num">0,63 USD</td><td class="xtr-num xtr-net">15,54 USD</td><td class="xtr-dat">22 déc. 2026 10:37</td><td class="xtr-dat">24 déc. 2026 10:37</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:8"><td class="xtr-cli"><span class="xtr-mail">adjoa@example.com</span></td><td class="xtr-moy"><img src="../assets/mastercard.svg" alt="" loading="lazy">Mastercard</td><td>Facture</td><td class="xtr-num">210,00 USD</td><td class="xtr-num">8,05 USD</td><td class="xtr-num">4,20 USD</td><td class="xtr-num">3,85 USD</td><td class="xtr-num xtr-net">201,95 USD</td><td class="xtr-dat">21 déc. 2026 18:26</td><td class="xtr-dat">23 déc. 2026 18:26</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:9"><td class="xtr-cli"><span class="xtr-mail">seydou@example.com</span></td><td class="xtr-moy"><img src="../assets/visa.svg" alt="" loading="lazy">Visa</td><td>Lien</td><td class="xtr-num">87,40 USD</td><td class="xtr-num">3,57 USD</td><td class="xtr-num">1,75 USD</td><td class="xtr-num">1,82 USD</td><td class="xtr-num xtr-net">83,83 USD</td><td class="xtr-dat">21 déc. 2026 13:19</td><td class="xtr-dat">23 déc. 2026 13:19</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:10"><td class="xtr-cli"><span class="xtr-mail">nafi@example.com</span></td><td class="xtr-moy"><img src="../assets/link.svg" alt="" loading="lazy">Link</td><td>Abonnement</td><td class="xtr-num">42,00 USD</td><td class="xtr-num">1,90 USD</td><td class="xtr-num">0,84 USD</td><td class="xtr-num">1,06 USD</td><td class="xtr-num xtr-net">40,10 USD</td><td class="xtr-dat">20 déc. 2026 20:05</td><td class="xtr-dat">22 déc. 2026 20:05</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
        <tr data-xtr-st="paid" style="--i:11"><td class="xtr-cli"><span class="xtr-mail">boubacar@example.com</span></td><td class="xtr-moy"><img src="../assets/apple-pay.svg" alt="" loading="lazy">Apple Pay</td><td>Facture</td><td class="xtr-num">64,75 USD</td><td class="xtr-num">2,70 USD</td><td class="xtr-num">1,30 USD</td><td class="xtr-num">1,40 USD</td><td class="xtr-num xtr-net">62,05 USD</td><td class="xtr-dat">20 déc. 2026 08:48</td><td class="xtr-dat">22 déc. 2026 08:48</td><td class="xtr-st"><span class="xtr-pill xtr-pill--ok">Payé</span></td><td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td></tr>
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
  const arrets = [mountCheckoutFlow(root), mountTxnFlow(root)];
  return () => arrets.forEach((arret) => arret());
}
