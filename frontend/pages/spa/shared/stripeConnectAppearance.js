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
// d'opacité, demandée explicitement - UNIQUEMENT les boutons "primary"
// (les boutons "secondary", déjà gris par défaut Stripe, ne sont PAS
// touchés : demande explicite de les laisser tels quels).
// PAS de rgba()/alpha ici (retour confirmé le 2026-12-22 : le 1er essai
// en rgba(180, 83, 9, 0.5) n'a rien changé visuellement) - la doc Stripe
// liste "hex values or RGB/HSL strings" pour CETTE variable précise,
// sans RGBA, contrairement à d'autres (colorBorder, overlayBackdropColor,
// etc.) qui listent explicitement "RGB/RGBA/HSL" : l'alpha semble donc
// délibérément exclu pour un remplissage de bouton plein (cohérent avec
// un design system qui veut des boutons opaques/lisibles), pas juste une
// doc incomplète - d'où le rgba silencieusement ignoré.
// #daa984 = #b45309 mélangé à 50% sur fond BLANC (colorBackground par
// défaut des composants, non modifié) - équivalent visuel exact d'une
// "vraie" opacité de 50% dans ce cas précis, en une couleur plate
// garantie acceptée (un hex simple, sans ambiguïté de format).
// buttonPrimaryColorText repassé en foncé (#111827, même gris foncé que
// le reste du site) : le blanc par défaut de Stripe n'offre plus assez
// de contraste sur ce fond clair (~2.1:1, sous le minimum lisible).
export const STRIPE_CONNECT_APPEARANCE = {
  overlays: "dialog",
  variables: {
    fontFamily: "'DM Sans', sans-serif",
    buttonPrimaryColorBackground: "#daa984",
    buttonPrimaryColorText: "#111827",
  },
};
