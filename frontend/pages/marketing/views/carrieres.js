export const title = "Xepay — Carrières";

export function render() {
  return `
<section class="page-hero reveal">
  <div class="eyebrow">Carrières</div>
  <h1>Aucun poste ouvert <mark>pour l'instant</mark>.</h1>
  <p>Xepay est une équipe restreinte qui grandit progressivement. Nous n'avons pas de poste à pourvoir aujourd'hui, mais ça peut changer — et votre profil nous intéresse peut-être avant même que l'annonce existe.</p>
</section>

<!-- ─── LIGNES LATÉRALES : mêmes repères que les vues Accueil, Tarif et
     Fonctionnalités (page-rails, tracées au bord du conteneur 1240px du
     site). Les intitulés encadrés (.sec-rule) sont calés sur le même
     conteneur, donc leurs extrémités tombent exactement sur ces deux
     traits. ─── -->
<div class="page-rails">

<div class="sec-rule reveal"><span>Nous rejoindre</span></div>

<div class="disclaimer-strip reveal">
  <div>✉️</div>
  <div><strong>Envie de nous écrire quand même ?</strong> Envoyez-nous votre profil à <a href="mailto:support@alasdia.com">support@alasdia.com</a> — nous le gardons de côté et revenons vers vous dès qu'une opportunité correspond.</div>
</div>

<section class="cta-section reveal">
  <div class="cta-inner">
    <h2>Restons <mark>en contact</mark>.</h2>
    <p>Suivez l'évolution de Xepay, ou revenez simplement jeter un œil ici de temps en temps.</p>
    <div class="cta-actions">
      <a href="/a-propos" class="btn-ghost">Découvrir Xepay →</a>
    </div>
  </div>
</section>
</div>
`;
}
