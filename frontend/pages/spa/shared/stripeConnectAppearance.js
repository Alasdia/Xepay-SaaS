// Identité Xepay sur TOUS les composants Stripe Connect embarqués de
// l'app (2026-12-22, demande explicite : "sur tous les composants Stripe
// que j'ai sur mon app") - centralisé ici plutôt que dupliqué dans
// chaque StripeConnect.init() (transactions.js: balance-report ;
// parametres.js: account-onboarding, account-management,
// notification-banner) pour qu'un futur ajustement de couleur/police ne
// se fasse qu'à un seul endroit.
//
// Vérifié auprès de la doc Stripe avant implémentation (pas une
// supposition) : docs.stripe.com/connect/embedded-appearance-options et
// docs.stripe.com/connect/get-started-connect-embedded-components -
// "These options are the only way to change styles in Connect embedded
// components. You can't override their styles with CSS selectors or
// other mechanisms." Donc pas de CSS classique possible ici, seul le
// paramètre `appearance` passé à StripeConnect.init() fonctionne.
//
// fontFamily seul ne suffit pas : sans lister "fonts", Connect.js ne
// charge jamais la feuille Google Fonts elle-même dans son propre
// contexte de rendu, même si la page hôte l'a déjà chargée pour elle-
// même. Même URL que le <link> du <head> de chaque page (voir
// transactions.css --font-d: "DM Sans", sans-serif).
export const STRIPE_CONNECT_FONTS = [{
  cssSrc: "https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&display=swap",
}];

// buttonPrimaryColorBackground : couleur de marque Xepay (#b45309) à 50%
// d'opacité, demandée explicitement. Point d'attention non vérifiable
// sans navigateur : la doc Stripe ne confirme le support RGBA QUE sur
// certaines variables (colorBorder, overlayBackdropColor, etc.), pas
// explicitement sur celle-ci ("hex values or RGB/HSL strings" seulement)
// - devrait fonctionner (même syntaxe fonctionnelle), à confirmer
// visuellement une fois déployé.
export const STRIPE_CONNECT_APPEARANCE = {
  overlays: "dialog",
  variables: {
    fontFamily: "'DM Sans', sans-serif",
    buttonPrimaryColorBackground: "rgba(180, 83, 9, 0.5)",
  },
};
