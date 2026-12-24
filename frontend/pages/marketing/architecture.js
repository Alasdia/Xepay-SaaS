// Section "Comment ça marche" : le trajet d'un paiement.
//
// Le schéma est entièrement en SVG dans le balisage et ses flux sont animés
// en CSS. Ce module ne fait qu'une chose : mettre l'animation en PAUSE quand
// la section sort de l'écran. Une animation CSS continue sinon de tourner
// indéfiniment, même invisible.
//
// En animations réduites, la feuille de style coupe déjà l'animation
// (@media prefers-reduced-motion) : le schéma reste une image fixe, et ce
// module n'a alors rien à faire.

export function mountArchitecture(root) {
  const section = root.querySelector("[data-xp-trajet]");
  if (!section) return () => {};

  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  if (calme.matches) return () => {};

  // Au montage, la section est presque toujours hors écran : on la met en
  // pause tout de suite plutôt que d'attendre le premier appel de
  // l'observateur, qui est asynchrone.
  section.classList.add("xp-arret");

  const io = new IntersectionObserver((entrees) => {
    section.classList.toggle("xp-arret", !entrees.some((e) => e.isIntersecting));
  }, { threshold: 0.1 });
  io.observe(section);

  return () => {
    io.disconnect();
    section.classList.remove("xp-arret");
  };
}

// ── Interrupteur nuit / clair ───────────────────────────────────────────
// Il ne touche QUE cette section : la classe est posee sur elle, jamais sur
// <html> ni <body>. Le choix est garde dans localStorage, dont la lecture
// peut lever (navigation privee, stockage bloque) - d'ou les gardes.
const CLE = "xepay-trajet-theme";

function litChoix() {
  try { return localStorage.getItem(CLE); } catch { return null; }
}
function ecritChoix(v) {
  try { localStorage.setItem(CLE, v); } catch { /* sans effet */ }
}

export function mountTrajetTheme(root) {
  const section = root.querySelector("[data-xp-trajet]");
  const bouton = root.querySelector("[data-xp-bascule]");
  if (!section || !bouton) return () => {};

  const txt = bouton.querySelector(".xp-bascule-txt");

  const poser = (nuit) => {
    section.classList.toggle("xp-clair", !nuit);
    bouton.setAttribute("aria-checked", String(nuit));
    if (txt) txt.textContent = nuit ? "Thème sombre" : "Thème clair";
  };

  // Nuit par defaut : seul un choix explicite "clair" bascule.
  poser(litChoix() !== "clair");

  const auClic = () => {
    const nuit = bouton.getAttribute("aria-checked") !== "true";
    poser(nuit);
    ecritChoix(nuit ? "nuit" : "clair");
  };
  bouton.addEventListener("click", auClic);

  return () => {
    bouton.removeEventListener("click", auClic);
    section.classList.remove("xp-clair");
  };
}
