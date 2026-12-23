// Fond animé de la section "Le monde paie..." — grille fine + cellules qui
// flashent au hasard + particules reliées par des traits, en doré (--gold),
// borné au canvas de cette section plutôt qu'au viewport entier.
//
// Le même rendu sert aux marges latérales des vues marketing, mais SANS la
// grille ni les cellules (option grid:false) : là-bas, seuls les points
// reliés qui bougent sont voulus — voir mountGutterBg en bas de fichier.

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
  // Grille + cellules qui flashent : gardées pour le fond de la section
  // "Le monde paie...", retirées des marges latérales (demande du
  // 2026-12-23 : "retire les truc carré, je veux voir les truc de points
  // reliés traits fin bougé"). Seuls les points reliés subsistent alors.
  const showGrid = options.grid !== false;
  // Rendu des points et des liaisons, réglable par instance. Les valeurs
  // d'origine (doré clair --gold, rayon ~1px, liaisons à 0,5px et 40%
  // d'opacité max) sont calibrées pour une LARGE section où la grille
  // porte l'essentiel de la présence visuelle. Seules, sur fond blanc,
  // elles ne se voient pas : #f59e0b est une couleur claire, à 40%
  // d'opacité sur du blanc il n'en reste presque rien. D'où un doré
  // profond (#b45309, le --gold-deep du site) et des traits plus francs
  // pour les marges, où il n'y a plus que ça à regarder.
  const pointRgb = options.pointRgb || GOLD_RGB;
  const pointRadiusMin = options.pointRadiusMin || 0.35;
  const pointRadiusSpread = options.pointRadiusSpread || 1.3;
  const linkWidth = options.linkWidth || 0.5;
  const linkAlpha = options.linkAlpha || 0.4;
  // Vitesse de dérive. La valeur d'origine (0,3) donne au plus 9 px par
  // seconde : dans une bande étroite, c'est sous le seuil de perception,
  // l'animation paraît figée. Réglable pour pouvoir la rendre lisible
  // là où elle doit l'être sans toucher au fond de la section.
  const speed = options.speed || 0.3;
  // Dérive horizontale dissociable de la verticale. Dans une bande de
  // 20px de large, un point à 0,5 px/image la traverse en 0,7 s et se
  // téléporte au bord opposé : à cette fréquence le rebouclage se lit
  // comme un scintillement, pas comme une dérive. On ralentit donc l'axe
  // X sans toucher à l'axe Y, le seul où une bande verticale laisse
  // vraiment de la place pour avancer.
  const speedX = options.speedX || speed;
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
  // Déclaré avant resize(), qui le replace à chaque changement de taille :
  // un const déclaré plus bas serait dans sa zone morte temporelle au
  // premier appel, et même `typeof` y lève une ReferenceError.
  let points = [];

  function rebuildGrid() {
    const cols = Math.round(cw / gridCell);
    const rows = Math.round(ch / gridCell);
    gridCols = Number.isFinite(cols) && cols > 0 ? cols : 1;
    gridRows = Number.isFinite(rows) && rows > 0 ? rows : 1;
    flashes = showGrid ? Array.from({ length: gridCols * gridRows }, () => 0) : [];
  }

  function resize() {
    const prevW = cw;
    const prevH = ch;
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
    rescalePoints(prevW, prevH);
    if (reduceMotion) renderStatic();
  }

  // Replace les points proportionnellement quand le canvas change de
  // taille. points n'existe pas encore au premier appel de resize()
  // (déclaré plus bas) : le garde-fou sur `points` couvre ce cas.
  function rescalePoints(prevW, prevH) {
    if (!points.length || !prevW || !prevH) return;
    if (prevW === cw && prevH === ch) return;
    points.forEach((p) => {
      p.x = (p.x / prevW) * cw;
      p.y = (p.y / prevH) * ch;
    });
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  resize();

  // pointArea : un point pour N pixels carrés, avec un plancher de 12 -
  // une bande étroite doit rester peuplée. Sans cette option, on garde
  // le compte fixe d'origine.
  // pointMax : plafond indispensable, car la recherche de liaisons est en
  // O(n²). Sur un écran de 1920 la marge fait 340px de large, soit 510
  // points à raison d'un pour 600 px² - donc 130 000 calculs de distance
  // par image et par marge, les deux marges tournant en parallèle. Le
  // plafond ramène ça à 24 000.
  const pointCount = pointArea
    ? Math.min(options.pointMax || Infinity, Math.max(12, Math.round((cw * ch) / pointArea)))
    : POINT_COUNT;
  points = Array.from({ length: pointCount }, () => ({
    x: Math.random() * cw,
    y: Math.random() * ch,
    vx: (Math.random() - 0.5) * speedX,
    vy: (Math.random() - 0.5) * speed,
    r: Math.random() * pointRadiusSpread + pointRadiusMin,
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
    ctx.fillStyle = `rgba(${pointRgb},${p.o})`;
    ctx.fill();
  }

  function renderStatic() {
    ctx.clearRect(0, 0, cw, ch);
    if (showGrid) drawGrid();
    points.forEach(drawPoint);
  }

  function renderFrame() {
    ctx.clearRect(0, 0, cw, ch);
    if (showGrid) drawGrid();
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
          ctx.strokeStyle = `rgba(${pointRgb},${(1 - d / linkDist) * linkAlpha})`;
          ctx.lineWidth = linkWidth;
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
    if (showGrid && flashTimeoutId === null) scheduleFlash();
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

// Marges latérales des vues marketing : les points reliés du fond de la
// section "Le monde paie...", de part et d'autre des traits verticaux
// (demande du 2026-12-22), sans sa grille (2026-12-23). Les deux canvas vivent dans marketing.html,
// pas dans une vue : montés une fois au chargement, ils survivent donc
// aux changements de route sans être remontés à chaque navigation.
export function mountGutterBg(root = document) {
  const cleanups = ["left", "right"].map((side) =>
    mountGlobeBg(root, {
      canvasSelector: `[data-gutter-bg="${side}"]`,
      sectionSelector: null,
      // Pas de grille ici : seulement les points reliés qui bougent
      // (2026-12-23). gridCell/gridAlpha n'ont donc plus d'objet.
      grid: false,
      // Doré PROFOND (#b45309, --gold-deep) et non le doré clair de la
      // section : #f59e0b ne contraste qu'à 2,15:1 sur blanc contre
      // 5,02:1 pour le profond, et c'est la couleur de base qui décide
      // de ce qu'il reste une fois l'opacité appliquée.
      pointRgb: "180,83,9",
      // Réglé pour un décor que l'on ne remarque QU'EN s'y attardant
      // (demande du 2026-12-23 : "je veux pas que cette animation soit
      // au centre de l'attention"). Aux opacités retenues, #b45309 sur
      // blanc donne un contraste effectif de 1,16:1 à 1,58:1 pour les
      // points et d'au plus 1,25:1 pour les liaisons - présent, mais
      // sous le seuil de ce qui attire l'oeil. Un premier essai à
      // 45-95% d'opacité avec des points de 2,5px était trop frappant.
      // Baissé une seconde fois le 2026-12-23 : 7-20% d'opacité pour les
      // points (1,10:1 à 1,31:1) et 10% pour les liaisons.
      pointRadiusMin: 0.5,
      pointRadiusSpread: 0.9,
      pointAlphaBase: 0.07,
      pointAlphaSpread: 0.13,
      linkWidth: 0.6,
      linkAlpha: 0.1,
      // En revanche la dérive est franchement accélérée : à 0,3 les
      // points avançaient de 9 px/s au plus, ce qui se lit comme une
      // image fixe. À 1,0 ils parcourent jusqu'à 60 px en deux secondes
      // d'observation - donc une animation bien vivante POUR QUI la
      // regarde, sans rien gagner en présence puisque l'opacité, elle,
      // a baissé. Relevée une seconde fois à 1,8 le 2026-12-23, en même
      // temps que l'opacité baissait encore : 108 px en deux secondes.
      speed: 1.8,
      speedX: 0.12,
      // Portée de liaison et densité calibrées pour que le maillage reste
      // continu dans une bande d'une vingtaine de pixels de large (la
      // marge vaut (largeur fenêtre - 1240) / 2 : 20px sur un écran de
      // 1280, 100px sur 1440).
      linkDist: 80,
      pointArea: 600,
      pointMax: 220,
    })
  );
  return function cleanup() {
    cleanups.forEach((fn) => fn());
  };
}
