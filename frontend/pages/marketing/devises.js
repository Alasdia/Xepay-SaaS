// Section « Vos devises » : le trajet d'un retrait, du solde à la banque.
//
// Quatre composants séparés posés sur les fils, reliés par des tracés
// CALCULÉS sur leur position réelle — c'est ce calcul qui rend les liaisons
// justes à toutes les tailles, et qui bascule tout seul en vertical quand
// les composants s'empilent.
//
// Le taux de référence vient de TAUX_XOF (marketing/tarifs.js), lu à un
// seul endroit. Chaque retrait applique son propre écart autour de cette
// référence : le franc CFA est arrimé à l'euro, donc le taux USD → F CFA
// bouge avec l'euro-dollar, et un retrait ne tombe pas sur le même taux
// que le précédent. La courbe du composant de conversion montre ces
// derniers taux, le plus récent à droite.
//
// Le balisage montre déjà l'état FINAL du trajet : sans ce script, les
// quatre composants sont complets et lisibles.
import { TAUX_XOF, chargerTaux } from "/marketing/tarifs.js";

const SOLDE = 12480;          // solde principal
const BLOQUE = 1000;          // part verrouillée, hors retrait

// [pays, montant USD, solde bancaire avant crédit, titulaire,
//  IBAN masqué, BIC, guichet, écart de taux]
const TOURS = [
  ["Côte d'Ivoire", 1000, 1204500, "Aminata Diallo", "CI •••• 4417", "XPAYCIAB", "00812", +0.0042],
  ["Sénégal", 640, 842000, "Ousmane Fall", "SN •••• 2086", "XPAYSNDA", "01147", -0.0061],
  ["Bénin", 1500, 365200, "Chantal Hounkpè", "BJ •••• 7730", "XPAYBJCO", "00390", +0.0118],
  ["Togo", 320, 518750, "Kossi Amegan", "TG •••• 5284", "XPAYTGLO", "02065", -0.0035],
  ["Mali", 900, 276400, "Fatoumata Traoré", "ML •••• 3961", "XPAYMLBA", "01728", +0.0074],
];

// Les taux déjà passés, affichés sous la conversion. Ils sont dérivés de la
// référence, jamais écrits à la main : la courbe ne peut pas en diverger.
const PASSES = [-0.0098, +0.0021, +0.0065, -0.0044, -0.0012, +0.0088];

const g = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
const us = (x) => { const [a, b] = x.toFixed(2).split("."); return `${g(a)},${b}`; };
const tx3 = (x) => x.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });

export function mountDevises(root) {
  const section = root.querySelector("[data-xd-dev]");
  if (!section) return () => {};
  const $ = (id) => section.querySelector(`#xd-${id}`);
  const sc = $("sc"), go = $("go"), pop = $("pop");
  if (!sc || !go || !pop) return () => {};

  // Le taux vient de la route publique (backend/services/taux_marketing.py).
  // On démarre sur la valeur de repli pour que le bloc ne soit jamais vide,
  // puis on recale la série dès que la vraie valeur arrive. Mise à jour EN
  // PLACE : courbe() et la boucle d'animation gardent la même référence.
  let base = TAUX_XOF.valeur;
  const serie = PASSES.map((e) => base * (1 + e));

  const drapeaux = [...section.querySelectorAll("[data-xd-n]")];
  const pays = (nom) => {
    const pa = $("pa"), dr = $("dr");
    if (pa) pa.textContent = `Banque, ${nom}`;
    const src = drapeaux.find((f) => f.dataset.xdN === nom);
    if (dr && src) dr.innerHTML = src.innerHTML;
    drapeaux.forEach((f) => f.classList.toggle("xd-ici", f.dataset.xdN === nom));
  };

  // ── La courbe des taux : 220 × 34 dans le viewBox, marges comprises, et
  // un point sur la dernière valeur. L'échelle se recalcule à chaque ajout,
  // sinon une variation de 1 % resterait invisible.
  function courbe() {
    const l = $("sparkl"), pt = $("sparkp");
    if (!l || !pt) return;
    const lo = Math.min(...serie), hi = Math.max(...serie), ec = hi - lo || 1;
    const pts = serie.map((v, i) => [
      4 + (212 * i) / (serie.length - 1),
      30 - (26 * (v - lo)) / ec,
    ]);
    l.setAttribute("d", pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(""));
    const [x, y] = pts[pts.length - 1];
    pt.setAttribute("cx", x.toFixed(1));
    pt.setAttribute("cy", y.toFixed(1));
  }
  courbe();
  const tx = $("tx");
  if (tx) tx.textContent = tx3(serie[serie.length - 1]);

  chargerTaux().then(() => {
    base = TAUX_XOF.valeur;
    PASSES.forEach((e, i) => { serie[i] = base * (1 + e); });
    courbe();
    if (tx) tx.textContent = tx3(serie[serie.length - 1]);
  });

  // ── Tracés calculés sur la vraie position des composants.
  function traces() {
    const [a, b, v, c] = ["A", "B", "V", "C"].map((i) => {
      const e = $(i);
      return { t: e.offsetTop, l: e.offsetLeft, r: e.offsetLeft + e.offsetWidth,
               b: e.offsetTop + e.offsetHeight, x: e.offsetLeft + e.offsetWidth / 2 };
    });
    // Empilés (mobile) : des traits verticaux, sinon le tracé en L.
    const pile = b.l < a.r;
    const y = a.t + 52, z = v.t + 62;
    const D = pile
      ? [`M${a.x} ${a.b}V${b.t}`, `M${b.x} ${b.b}V${v.t}`, `M${v.x} ${v.b}V${c.t}`]
      : [`M${a.r} ${y}H${b.x - 26}Q${b.x} ${y} ${b.x} ${y + 26}V${b.t}`,
         `M${b.x} ${b.b}V${v.t}`,
         `M${v.l} ${z}H${c.r}`];
    D.forEach((d, i) => $(`l${i + 1}`).querySelectorAll("path").forEach((p) => p.setAttribute("d", d)));
  }
  const ro = new ResizeObserver(traces);
  ro.observe(sc);
  traces();
  if (document.fonts) document.fonts.ready.then(traces).catch(() => {});

  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  let vu = false, k = 0, tour = 0;
  const differes = new Set();
  const plusTard = (ms) => new Promise((r) => {
    const t = setTimeout(() => { differes.delete(t); r(); }, ms);
    differes.add(t);
  });

  const compte = async (id, a, b, f, ms, ok) => {
    const n = Math.round(ms / 30);
    for (let i = 1; i <= n && ok(); i++) {
      $(id).textContent = f(a + (b - a) * (1 - (1 - i / n) ** 3));
      await plusTard(30);
    }
  };
  const act = (i) => ["A", "B", "V", "C"].forEach((x) => $(x).classList.toggle("xd-act", x === i));
  const vide = (l) => $(l).querySelector(".xd-p").animate(
    [{ strokeDashoffset: 1 }, { strokeDashoffset: 1 }], { duration: 1, fill: "forwards" });

  // Le curseur se pose au centre d'un élément de la scène, en partant d'en bas
  // à droite pour que le déplacement se voie.
  const versCible = (el, ms) => {
    const B = el.getBoundingClientRect(), S = sc.getBoundingClientRect();
    const cx = B.left - S.left + B.width * 0.62, cy = B.top - S.top + B.height * 0.52;
    const cu = $("cu");
    cu.animate([{ transform: `translate(${cx + 90}px,${cy + 80}px)`, opacity: Number(getComputedStyle(cu).opacity) },
                { opacity: 1, offset: 0.3 },
                { transform: `translate(${cx}px,${cy}px)`, opacity: 1 }],
               { duration: ms, easing: "cubic-bezier(.3,0,.1,1)", fill: "forwards" });
    return plusTard(ms + 120);
  };
  const glisse = (el, ms) => {
    const B = el.getBoundingClientRect(), S = sc.getBoundingClientRect();
    const cx = B.left - S.left + B.width * 0.5, cy = B.top - S.top + B.height * 0.55;
    $("cu").animate([{ transform: `translate(${cx}px,${cy}px)`, opacity: 1 }],
                    { duration: ms, easing: "cubic-bezier(.4,0,.2,1)", fill: "forwards" });
    return plusTard(ms + 100);
  };

  // Un seul montant parcourt le fil pendant que le trait se remplit.
  const passe = (l, txt, ms) => {
    const p = $(l).querySelector(".xd-p"), j = $("j");
    const o = { duration: ms, easing: "cubic-bezier(.45,0,.25,1)", fill: "forwards" };
    p.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], o);
    j.textContent = txt;
    j.style.offsetPath = `path("${p.getAttribute("d")}")`;
    j.animate([{ offsetDistance: "0%", opacity: 0 }, { opacity: 1, offset: 0.12 },
               { opacity: 1, offset: 0.86 }, { offsetDistance: "100%", opacity: 0 }],
              { ...o, fill: "none" });
    return plusTard(ms + 180);
  };

  async function joue(clicVrai) {
    const moi = ++tour, ok = () => moi === tour;
    const [nom, m, b0, tit, ib, bic, gui, ecart] = TOURS[k++ % TOURS.length];
    const taux = base * (1 + ecart);
    const x = Math.round(m * taux);
    const dispo = SOLDE - BLOQUE;

    act("");
    ["l1", "l2", "l3"].forEach(vide);
    pop.classList.remove("xd-ouv");
    $("notif").classList.remove("xd-ouv");
    $("tit").textContent = tit;
    $("ib").textContent = ib;
    $("bic").textContent = bic;
    $("gui").textContent = gui;
    pays(nom);
    $("so").textContent = us(SOLDE);
    $("dispo").textContent = us(dispo);
    $("jauge").style.width = `${(dispo / SOLDE) * 100}%`;
    $("saisie").textContent = "0";
    $("us").textContent = "0,00";
    $("xo").textContent = "0";
    $("ba").textContent = g(b0);
    $("cd").textContent = `+ ${g(x)} F CFA`;
    $("et").textContent = "En attente";
    $("ni").textContent = ib;

    if (!clicVrai) {
      await plusTard(500);
      if (!ok()) return;
      await versCible(go, 900);
      if (!ok()) return;
    }

    // ── 1. Le clic ouvre le popup, puis le montant se saisit chiffre à chiffre.
    act("A");
    go.classList.add("xd-ap");
    await plusTard(200);
    go.classList.remove("xd-ap");
    pop.classList.add("xd-ouv");
    await plusTard(420);
    if (!ok()) return;

    const chiffres = String(m);
    for (let i = 1; i <= chiffres.length; i++) {
      if (!ok()) return;
      $("saisie").textContent = g(chiffres.slice(0, i));
      await plusTard(190);
    }
    await plusTard(300);
    if (!ok()) return;

    // ── 2. « Confirmer » : le popup se ferme et le solde baisse.
    await glisse($("ok"), 520);
    if (!ok()) return;
    $("ok").classList.add("xd-ap");
    await plusTard(190);
    $("ok").classList.remove("xd-ap");
    pop.classList.remove("xd-ouv");
    compte("so", SOLDE, SOLDE - m, us, 760, ok);
    compte("dispo", dispo, dispo - m, us, 760, ok);
    $("jauge").style.width = `${((dispo - m) / (SOLDE - m)) * 100}%`;
    await plusTard(460);
    $("cu").animate([{ opacity: Number(getComputedStyle($("cu")).opacity) }, { opacity: 0 }],
                    { duration: 250, fill: "forwards" });
    if (!ok()) return;

    // ── 3. Le montant part vers la conversion.
    await passe("l1", `${us(m)} USD`, 1900);
    if (!ok()) return;
    act("B");
    $("us").textContent = us(m);
    serie.push(taux);
    serie.shift();
    courbe();
    const monte = serie[serie.length - 1] >= serie[serie.length - 2];
    $("tend").textContent = monte ? "▲" : "▼";
    $("tend").classList.toggle("xd-bas", !monte);
    await compte("tx", serie[serie.length - 2], taux, tx3, 620, ok);
    if (!ok()) return;
    $("ro").style.transform = `rotate(${180 * k}deg)`;
    await compte("xo", 0, x, g, 950, ok);
    await plusTard(340);
    if (!ok()) return;

    // ── 4. Le virement, puis le crédit sur la banque locale.
    await passe("l2", `${g(x)} F CFA`, 1500);
    if (!ok()) return;
    act("V");
    await plusTard(600);
    if (!ok()) return;
    await passe("l3", `${g(x)} F CFA`, 1700);
    if (!ok()) return;
    act("C");
    $("notif").classList.add("xd-ouv");
    $("et").textContent = "Crédité";
    await compte("ba", b0, b0 + x, g, 950, ok);
    if (!ok()) return;
    await plusTard(3400);
    if (ok() && vu) joue();
  }

  const auClic = () => { if (!calme.matches) joue(true); };
  go.addEventListener("click", auClic);

  const io = new IntersectionObserver((e) => {
    const v = e[e.length - 1].isIntersecting;
    if (v === vu) return;
    vu = v;
    if (calme.matches) return;
    if (v) joue().catch((err) => console.error("[devises]", err));
    else tour++;            // sort de la boucle au prochain réveil
  }, { threshold: 0.25 });
  io.observe(sc);

  // Arrêt au changement de page : le minuteur en vol et l'observateur
  // doivent partir avec la vue, sinon ils survivent à la navigation.
  return () => {
    tour++;
    vu = false;
    differes.forEach(clearTimeout);
    differes.clear();
    io.disconnect();
    ro.disconnect();
    go.removeEventListener("click", auClic);
  };
}
