export const title = "Xepay — Blog";

export function render() {
  return `
<section class="page-hero reveal">
  <div class="eyebrow">Blog</div>
  <h1>Bientôt <mark>disponible</mark>.</h1>
  <p>Nous préparons des contenus utiles sur les paiements internationaux, la zone UEMOA et les coulisses de Xepay. Rien à lire encore, mais ça arrive.</p>
</section>

<!-- ─── LIGNES LATÉRALES : mêmes repères que les vues Accueil, Tarif et
     Fonctionnalités (page-rails, tracées au bord du conteneur 1240px du
     site). Les intitulés encadrés (.sec-rule) sont calés sur le même
     conteneur, donc leurs extrémités tombent exactement sur ces deux
     traits. ─── -->
<div class="page-rails">

<div class="sec-rule reveal"><span>Bientôt ici</span></div>

<section class="cta-section reveal">
  <div class="cta-inner">
    <h2>En attendant, <mark>explorez Xepay</mark>.</h2>
    <p>Découvrez ce que la plateforme peut faire pour vous dès aujourd'hui.</p>
    <div class="cta-actions">
      <a href="/fonctionnalite" class="btn-primary">Voir les fonctionnalités →</a>
      <a href="/tarif" class="btn-ghost">Voir les tarifs →</a>
    </div>
  </div>
</section>
</div>
`;
}
