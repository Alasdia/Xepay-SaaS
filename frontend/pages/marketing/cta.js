// Section finale (maquettes/cta/index.html), partagée par l'Accueil et
// Fonctionnalités - un seul endroit pour son HTML et pour le lien du
// bouton principal, au lieu de dupliquer les deux dans chaque vue.
//
// CTA_HREF : mailto temporaire (2026-12-29, demande explicite) - à
// remplacer par /signup au lancement. Un seul endroit à changer alors.
export const CTA_LABEL = "Demander un accès";
export const CTA_HREF = "mailto:support@alasdia.com?subject=Demande%20d%27acc%C3%A8s%20%C3%A0%20Xepay";
export const CONTACT_HREF = "mailto:support@alasdia.com";

export function ctaSectionHtml() {
  return `
<section class="xpc" id="xpc"><div class="xpc-p"><h2>Votre prochain paiement mérite un chemin plus court.</h2><p class="xpc-t">Encaissez, suivez et retirez vers votre banque locale, depuis une seule plateforme.</p>
<div class="xpc-b"><div class="xpc-f" aria-hidden="true"><svg class="l" viewBox="0 0 960 640"><path class="g" pathLength="100" d="M988.8 170.0 L968.6 170.0 L948.4 170.3 L928.3 172.0 L908.1 175.3 L887.9 180.0 L867.7 186.0 L847.5 193.1 L827.4 201.4 L807.2 210.6 L787.0 220.8 L766.8 231.6 L746.6 243.1 L726.5 255.1 L706.3 267.6 L686.1 280.4 L665.9 293.4 L645.7 306.5 L625.6 319.5 L605.4 332.5 L585.2 345.2 L565.0 357.6 L544.8 369.5 L524.7 380.9 L504.5 391.6 L484.3 401.5 L464.1 410.5 L444.0 418.6 L423.8 425.5 L403.6 431.2 L383.4 435.6 L363.2 438.5 L343.1 439.9 L322.9 440.0 L302.7 440.0 L282.5 440.0 L262.3 440.0 L242.2 440.0 L222.0 440.0 L201.8 440.0 L181.6 440.0 L161.4 440.0 L141.3 440.0 L121.1 440.0 L100.9 440.0 L80.7 440.0 L60.5 440.0 L40.4 440.0 L20.2 440.0 L0.0 440.0"/><path class="p" pathLength="100" d="M988.8 170.0 L968.6 170.0 L948.4 170.3 L928.3 172.0 L908.1 175.3 L887.9 180.0 L867.7 186.0 L847.5 193.1 L827.4 201.4 L807.2 210.6 L787.0 220.8 L766.8 231.6 L746.6 243.1 L726.5 255.1 L706.3 267.6 L686.1 280.4 L665.9 293.4 L645.7 306.5 L625.6 319.5 L605.4 332.5 L585.2 345.2 L565.0 357.6 L544.8 369.5 L524.7 380.9 L504.5 391.6 L484.3 401.5 L464.1 410.5 L444.0 418.6 L423.8 425.5 L403.6 431.2 L383.4 435.6 L363.2 438.5 L343.1 439.9 L322.9 440.0 L302.7 440.0 L282.5 440.0 L262.3 440.0 L242.2 440.0 L222.0 440.0 L201.8 440.0 L181.6 440.0 L161.4 440.0 L141.3 440.0 L121.1 440.0 L100.9 440.0 L80.7 440.0 L60.5 440.0 L40.4 440.0 L20.2 440.0 L0.0 440.0"/></svg><span class="xpc-ch" data-k="0" style="left:806px;top:211px"><i class="ok"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></i><span><small>Paiement reçu</small><b>86,00 USD</b></span></span><span class="xpc-ch" data-k="1" style="left:638px;top:311px"><i class="so"><svg viewBox='0 0 24 24' aria-hidden='true'><rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M15.5 12.5H21M3 9.5h18"/></svg></i><span><small>Solde disponible</small><b>12 480,00 USD</b></span></span><span class="xpc-ch" data-k="2" style="left:456px;top:414px"><i class="ba"><svg viewBox='0 0 24 24' aria-hidden='true'><path d="M3 9.5L12 4l9 5.5zM6 10v7M12 10v7M18 10v7M3 20h18"/></svg></i><span><small>Retrait demandé</small><b>Banque locale</b></span></span></div><a class="xpc-a" href="${CTA_HREF}">${CTA_LABEL}</a></div>
<p class="xpc-n">Bientôt disponible. Une LLC américaine est nécessaire.<br><a href="${CONTACT_HREF}">Nous écrire</a></p></div></section>`;
}

// Le HTML montre l'état final ; ce bloc fait seulement voyager la
// lumière jusqu'au bouton pendant que la section est visible - portage
// à l'identique du <script> de la maquette autonome (maquettes/cta/
// index.html), scopé à `root` et avec un cleanup qui invalide la boucle
// en cours (jeton `tour`) et coupe l'observateur au changement de route,
// même principe que mountProduits (accueil.js).
export function mountCta(root) {
  const S = root.querySelector("#xpc");
  if (!S) return () => {};
  const ch = [...S.querySelectorAll(".xpc-ch")];
  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  const att = (ms) => new Promise((r) => setTimeout(r, ms));
  let tour = 0;
  let vu = false;
  const D = 3400;

  async function joue() {
    const moi = ++tour;
    const ok = () => moi === tour;
    S.classList.add("xpc-av");
    S.classList.remove("xpc-go");
    ch.forEach((c) => c.classList.remove("on"));
    await att(500);
    if (!ok()) return;
    S.querySelectorAll(".l path").forEach((p) =>
      p.animate(
        [{ strokeDashoffset: 8, opacity: 1 }, { strokeDashoffset: -100, opacity: 1 }],
        { duration: D, easing: "linear" }
      )
    );
    [0.19, 0.36, 0.54].forEach(async (t, i) => {
      await att(D * t);
      if (ok()) ch[i].classList.add("on");
    });
    await att(D * 0.96);
    if (!ok()) return;
    S.classList.add("xpc-go");
    await att(5600);
    if (ok() && vu) joue();
  }

  function fin() {
    tour++;
    S.classList.remove("xpc-av", "xpc-go");
    S.querySelectorAll(".l path").forEach((p) => p.getAnimations().forEach((a) => a.cancel()));
  }

  const io = new IntersectionObserver(
    (e) => {
      const v = e[e.length - 1].isIntersecting;
      if (v === vu) return;
      vu = v;
      if (calme.matches) return;
      v ? joue() : fin();
    },
    { threshold: 0.35 }
  );
  io.observe(S);

  return function cleanup() {
    tour++;
    vu = false;
    io.disconnect();
  };
}
