// Fond animé de la section "Le monde paie..." — même principe que le fond
// de login.js/signup.js (grille fine + cellules qui flashent au hasard +
// particules reliées par des traits), recoloré en doré (--gold) au lieu
// du cyan, et borné au canvas de cette section plutôt qu'au viewport entier.

const GOLD_RGB = "245,158,11";
const GRID_RGB = "15,17,21"; // --text, très atténué : fond clair ici, pas sombre comme sur login/signup
const GRID_CELL = 60;
const POINT_COUNT = 70;
const LINK_DIST = 100;
const GRID_ALPHA = 0.09;
const POINT_ALPHA_BASE = 0.3;
const POINT_ALPHA_SPREAD = 0.45;

// Généralisé le 2026-12-22 : la même animation est aussi demandée dans
// les marges latérales de toutes les vues marketing (de part et d'autre
// des traits verticaux) - voir mountGutterBg plus bas. D'où les
// sélecteurs passés en paramètres plutôt qu'écrits en dur, pour ne pas
// dupliquer les ~150 lignes de rendu.
export function mountGlobeBg(root, options = {}) {
  const canvasSelector = options.canvasSelector || "[data-globe-bg-canvas]";
  const sectionSelector = options.sectionSelector || ".globe-section";
  // Réglages de densité par instance : les valeurs d'origine sont
  // calibrées pour une large section. Dans une bande étroite (les marges
  // font (largeur fenêtre - 1240) / 2, soit une vingtaine de pixels sur
  // un écran de 1280), une maille de 60px ne produit qu'UNE colonne de
  // grille à 9% d'opacité - donc rien de visible. D'où une maille, une
  // portée de liaison et des opacités réglables, et un nombre de points
  // déduit de l'aire réelle plutôt que fixé à 70.
  const gridCell = options.gridCell || GRID_CELL;
  const linkDist = options.linkDist || LINK_DIST;
  const gridAlpha = options.gridAlpha || GRID_ALPHA;
  const pointAlphaBase = options.pointAlphaBase || POINT_ALPHA_BASE;
  const pointAlphaSpread = options.pointAlphaSpread || POINT_ALPHA_SPREAD;
  const pointArea = options.pointArea || 0;
  const canvas = root.querySelector(canvasSelector);
  // L'élément observé pour savoir s'il faut animer : la section pour le
  // fond du globe, le canvas lui-même pour les marges (qui n'ont pas de
  // section à surveiller).
  const section = sectionSelector ? root.querySelector(sectionSelector) : canvas;
  if (!canvas || !section) return () => {};

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ctx = canvas.getContext("2d");

  let cw = 0;
  let ch = 0;
  let gridCols = 1;
  let gridRows = 1;
  let flashes = [];

  function rebuildGrid() {
    const cols = Math.round(cw / gridCell);
    const rows = Math.round(ch / gridCell);
    gridCols = Number.isFinite(cols) && cols > 0 ? cols : 1;
    gridRows = Number.isFinite(rows) && rows > 0 ? rows : 1;
    flashes = Array.from({ length: gridCols * gridRows }, () => 0);
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    // Math.max(1, NaN) === NaN (Math.max propage NaN au lieu de l'ignorer) :
    // on garde une valeur finie et positive quoi qu'il arrive, plutôt que
    // de se fier à Math.max comme garde-fou.
    const w = Math.round(rect.width);
    const h = Math.round(rect.height);
    cw = Number.isFinite(w) && w > 0 ? w : 1;
    ch = Number.isFinite(h) && h > 0 ? h : 1;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(cw * dpr);
    canvas.height = Math.round(ch * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    rebuildGrid();
    if (reduceMotion) renderStatic();
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  resize();

  // pointArea : un point pour N pixels carrés, avec un plancher de 12 -
  // une bande étroite doit rester peuplée. Sans cette option, on garde
  // le compte fixe d'origine.
  const pointCount = pointArea
    ? Math.max(12, Math.round((cw * ch) / pointArea))
    : POINT_COUNT;
  const points = Array.from({ length: pointCount }, () => ({
    x: Math.random() * cw,
    y: Math.random() * ch,
    vx: (Math.random() - 0.5) * 0.3,
    vy: (Math.random() - 0.5) * 0.3,
    r: Math.random() * 1.3 + 0.35,
    o: Math.random() * pointAlphaSpread + pointAlphaBase,
  }));

  function drawGrid() {
    const cellW = cw / gridCols;
    const cellH = ch / gridRows;
    ctx.strokeStyle = `rgba(${GRID_RGB},${gridAlpha})`;
    ctx.lineWidth = 0.5;
    for (let c = 0; c <= gridCols; c++) {
      ctx.beginPath();
      ctx.moveTo(c * cellW, 0);
      ctx.lineTo(c * cellW, ch);
      ctx.stroke();
    }
    for (let r = 0; r <= gridRows; r++) {
      ctx.beginPath();
      ctx.moveTo(0, r * cellH);
      ctx.lineTo(cw, r * cellH);
      ctx.stroke();
    }
    for (let i = 0; i < flashes.length; i++) {
      flashes[i] = Math.max(0, flashes[i] - 0.016);
      if (flashes[i] > 0) {
        ctx.fillStyle = `rgba(${GOLD_RGB},${flashes[i] * 0.18})`;
        ctx.fillRect((i % gridCols) * cellW, Math.floor(i / gridCols) * cellH, cellW, cellH);
      }
    }
  }

  function drawPoint(p) {
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
    ctx.fillStyle = `rgba(${GOLD_RGB},${p.o})`;
    ctx.fill();
  }

  function renderStatic() {
    ctx.clearRect(0, 0, cw, ch);
    drawGrid();
    points.forEach(drawPoint);
  }

  function renderFrame() {
    ctx.clearRect(0, 0, cw, ch);
    drawGrid();
    points.forEach((p) => {
      p.x += p.vx;
      p.y += p.vy;
      if (p.x < 0) p.x = cw;
      if (p.x > cw) p.x = 0;
      if (p.y < 0) p.y = ch;
      if (p.y > ch) p.y = 0;
      drawPoint(p);
    });
    for (let i = 0; i < points.length; i++) {
      for (let j = i + 1; j < points.length; j++) {
        const dx = points[i].x - points[j].x;
        const dy = points[i].y - points[j].y;
        const d = Math.sqrt(dx * dx + dy * dy);
        if (d < linkDist) {
          ctx.beginPath();
          ctx.moveTo(points[i].x, points[i].y);
          ctx.lineTo(points[j].x, points[j].y);
          ctx.strokeStyle = `rgba(${GOLD_RGB},${(1 - d / linkDist) * 0.4})`;
          ctx.lineWidth = 0.5;
          ctx.stroke();
        }
      }
    }
  }

  let flashTimeoutId = null;
  function scheduleFlash() {
    if (flashes.length) flashes[Math.floor(Math.random() * flashes.length)] = 1;
    flashTimeoutId = setTimeout(scheduleFlash, Math.random() * 700 + 150);
  }

  let rafId = null;
  let running = false;
  function loop() {
    renderFrame();
    if (running) rafId = requestAnimationFrame(loop);
  }
  function start() {
    if (running || reduceMotion) return;
    running = true;
    if (flashTimeoutId === null) scheduleFlash();
    rafId = requestAnimationFrame(loop);
  }
  function stop() {
    running = false;
    if (rafId !== null) cancelAnimationFrame(rafId);
    rafId = null;
  }

  if (reduceMotion) {
    renderStatic();
  } else {
    const initialRect = section.getBoundingClientRect();
    const initiallyVisible = initialRect.bottom > 0 && initialRect.top < window.innerHeight;
    if (initiallyVisible) start();
  }

  const intersectionObserver = new IntersectionObserver((entries) => {
    const visible = entries.some((entry) => entry.isIntersecting);
    if (visible && !reduceMotion) start();
    else stop();
  }, { threshold: 0.1 });
  intersectionObserver.observe(section);

  return function cleanup() {
    stop();
    if (flashTimeoutId !== null) clearTimeout(flashTimeoutId);
    resizeObserver.disconnect();
    intersectionObserver.disconnect();
  };
}

// Marges latérales des vues marketing : même animation que le fond de la
// section "Le monde paie...", de part et d'autre des traits verticaux
// (demande du 2026-12-22). Les deux canvas vivent dans marketing.html,
// pas dans une vue : montés une fois au chargement, ils survivent donc
// aux changements de route sans être remontés à chaque navigation.
export function mountGutterBg(root = document) {
  const cleanups = ["left", "right"].map((side) =>
    mountGlobeBg(root, {
      canvasSelector: `[data-gutter-bg="${side}"]`,
      sectionSelector: null,
      // Calibré pour une bande étroite : maille et portée de liaison
      // resserrées, densité déduite de l'aire, opacités relevées pour
      // rester lisible sur fond blanc.
      gridCell: 22,
      linkDist: 58,
      gridAlpha: 0.16,
      pointAlphaBase: 0.4,
      pointAlphaSpread: 0.45,
      pointArea: 900,
    })
  );
  return function cleanup() {
    cleanups.forEach((fn) => fn());
  };
}
