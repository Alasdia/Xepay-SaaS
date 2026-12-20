// Bandeau "il faut une LLC" — étendu à TOUTES les vues/sous-vues le
// 2026-11-27 (demande explicite, remplace la version précédente limitée
// à la vue Accueil, voir git history de spa/views/dashboard.js) : monté
// UNE SEULE FOIS par app.js (comme la sidebar/le widget Alhu), survit à
// toute navigation interne - jamais recréé par une vue individuelle,
// qui écrase #main-content à chaque montage.
//
// Fixé en position, juste sous #top-banner (5vh) - décale dynamiquement
// #sidebar (top/height) et #main-content (margin-top) de sa propre
// hauteur réelle (mesurée, jamais supposée) pour ne jamais les
// recouvrir. Voir shared/topBannerStack.js (extrait le 2026-11-27 lors
// de l'ajout du bandeau postLlcOnboardingBanner.js, mutuellement exclusif
// avec celui-ci - jamais visibles en même temps, mais chacun recalcule le
// total à partir de TOUS les bandeaux empilés, pas seulement le sien).
//
// FERMABLE depuis le 2026-12-19, et c'est un revirement assumé : la
// version précédente le rendait volontairement non fermable ("trop
// important pour dépendre d'un marchand qui le fermerait une fois et
// l'oublierait"), ce qui tenait tant que Xepay formait lui-même la
// société et savait donc où en était le dossier. Depuis le retrait de
// Buildness, Xepay n'en sait plus rien : un marchand qui possède DÉJÀ
// une société verrait sinon ce bandeau indéfiniment, sans aucun moyen
// de s'en défaire.
//
// D'où deux issues, et aucune n'est un simple masquage : soit il déclare
// posséder une société (persisté en base, voir llcStatus.setLlcDeclared),
// soit il clique sur "Créer ma société" - c'est ce bouton qui ouvrira
// l'iFrame doola. Le bandeau des coordonnées Verto, lui, reste non
// fermable : il signale que le retrait est impossible, pas une
// information qu'on écarte.
//
// L'état vient de shared/llcStatus.js - c'est là que l'iFrame doola se
// branchera.
import { fetchLlcStatus, setLlcDeclared } from "./llcStatus.js";
import { refreshPostLlcOnboardingBanner } from "./postLlcOnboardingBanner.js";
import { showToast } from "./toast.js";
import { navigate } from "../core/router.js";
import { getWorkspaceId } from "../core/state.js";
import { applyTopStackOffset, initTopStackResizeListener } from "./topBannerStack.js";

export async function initLlcBanner() {
  if (document.getElementById("llc-required-banner")) return;

  document.body.insertAdjacentHTML(
    "afterbegin",
    `<div id="llc-required-banner" class="top-stack-banner" style="display:none;"></div>`
  );
  initTopStackResizeListener();

  let data;
  try {
    data = await fetchLlcStatus();
  } catch (err) {
    applyTopStackOffset(); // Pas de bandeau, mais #sidebar/#main-content doivent quand même être calés sous #top-banner seul.
    return;
  }
  if (data.status === "completed") {
    applyTopStackOffset();
    return;
  }

  const el = document.getElementById("llc-required-banner");
  el.style.display = "flex";

  // Deux rendus successifs dans le MÊME bandeau : l'alerte, puis la
  // confirmation si le marchand clique la croix. Extraits en fonctions
  // pour que "Annuler" puisse revenir à l'alerte sans dupliquer son
  // markup ni recréer l'élément.
  function renderAlert() {
    el.innerHTML = `
      <div id="llc-required-banner-icon"><i class="fa-solid fa-building-circle-exclamation"></i></div>
      <div id="llc-required-banner-body">
        <div id="llc-required-banner-title">Une société américaine (LLC) est nécessaire pour encaisser et retirer vos fonds</div>
        <p id="llc-required-banner-sub">Xepay s'appuie sur Stripe Connect, qui exige une société américaine (LLC) et son EIN pour tout marchand non-résident. Sans cette étape, vous ne pourrez ni recevoir de paiements, ni effectuer de retrait.</p>
      </div>
      <button type="button" id="llc-required-banner-cta">Créer ma société</button>
      <button type="button" id="llc-required-banner-close" aria-label="J'ai déjà une société">&times;</button>
    `;
    el.querySelector("#llc-required-banner-cta").addEventListener("click", () => {
      navigate(`/dash/workspace/${encodeURIComponent(getWorkspaceId())}/parametres/entreprise`);
    });
    el.querySelector("#llc-required-banner-close").addEventListener("click", renderConfirm);
    applyTopStackOffset();
  }

  // La croix ne ferme pas : elle DÉCLARE que le marchand possède déjà une
  // société, et c'est persisté (profiles.llc_self_declared). D'où cette
  // confirmation - une croix invite au geste réflexe, or celui-ci engage
  // sur l'entité juridique du workspace et débloque les étapes
  // d'activation qui suivent.
  //
  // Posée DANS le bandeau plutôt que dans une modale : deux issues, une
  // ligne de texte - une modale serait disproportionnée.
  function renderConfirm() {
    el.innerHTML = `
      <div id="llc-required-banner-icon"><i class="fa-solid fa-circle-question"></i></div>
      <div id="llc-required-banner-body">
        <div id="llc-required-banner-title">Confirmez-vous posséder déjà une société américaine ?</div>
        <p id="llc-required-banner-sub">Cette alerte ne réapparaîtra plus. Les étapes d'activation de vos encaissements et de vos retraits prendront le relais.</p>
      </div>
      <button type="button" id="llc-required-banner-cta">Oui, j'en ai une</button>
      <button type="button" id="llc-required-banner-cancel">Annuler</button>
    `;
    const confirmBtn = el.querySelector("#llc-required-banner-cta");
    const cancelBtn = el.querySelector("#llc-required-banner-cancel");

    confirmBtn.addEventListener("click", async () => {
      confirmBtn.disabled = true;
      cancelBtn.disabled = true;
      try {
        await setLlcDeclared();
      } catch (err) {
        confirmBtn.disabled = false;
        cancelBtn.disabled = false;
        showToast("Déclaration non enregistrée - réessayez.", "error");
        return;
      }
      // Masqué seulement APRÈS réponse du serveur : le masquer avant
      // laisserait croire que c'est enregistré alors que non.
      el.style.display = "none";
      applyTopStackOffset();
      // La déclaration débloque les étapes d'activation : ce bandeau-là a
      // désormais quelque chose à afficher, il faut le réévaluer.
      refreshPostLlcOnboardingBanner();
    });

    cancelBtn.addEventListener("click", renderAlert);
    applyTopStackOffset();
  }

  renderAlert();
}
