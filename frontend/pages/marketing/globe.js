// Globe animé de la section "Le monde paie." sur l'accueil.
//
// Canvas 2D, aucune dépendance. Trois choix de rendu méritent d'être dits :
//
// 1. Les terres ne sont plus une grille (spirale de Fibonacci) mais une
//    POUSSIÈRE : échantillonnage aléatoire par rejet sur la sphère, gardé
//    quand le point tombe sur un polygone de continent. La répartition est
//    donc irrégulière par construction, et un léger bruit déplace chaque
//    point retenu, ce qui diffuse les côtes sans qu'aucun contour ne soit
//    dessiné.
//
// 2. Les points sont écrits directement dans un ImageData, pas tracés en
//    arc() un par un. À 18 000 points, 18 000 beginPath/arc/fill par image
//    ne tiennent pas 60 im/s ; un tampon de pixels est en O(n) sans le
//    moindre changement d'état du contexte. Le tampon est en Uint8ClampedArray,
//    donc l'accumulation additive des points qui se superposent est bornée à
//    255 par le type lui-même - c'est ce qui donne la densité lumineuse des
//    zones serrées et du bord supérieur.
//
// 3. La densité de pixels est plafonnée à 1,5 pour ce canvas. Le globe fait
//    70 % de 1240 px, soit 868 px : à dpr 2 le tampon ferait 3,0 Mpx et le
//    putImageData par image deviendrait le poste le plus cher du rendu. Une
//    poussière douce ne perd rien à 1,5, contrairement à du texte.

const TAU = Math.PI * 2;
const toRad = (deg) => (deg * Math.PI) / 180;

// Polygones lat/lon simplifiés par masse continentale (coordonnées [lon, lat]),
// détaillés juste assez pour que les points retenus dessinent des silhouettes
// de continents reconnaissables plutôt que des blobs.
const LANDMASSES = [
  // Afrique
  [[-9, 35.7], [-5.5, 36], [10, 37], [19, 32.5], [25, 31.5], [34, 31.5], [35, 27], [43, 13], [51, 12], [51, 10],
   [45, 2], [41, -2], [40, -10], [35, -18], [35, -24], [32, -29], [27, -33.5], [20, -34.8], [18, -34.4], [13, -27],
   [12, -18], [12, -5], [9, 2], [8.5, 4.5], [3, 6.5], [-1, 5], [-3, 5], [-7.5, 4.5], [-11, 7], [-13, 9],
   [-16.5, 12.5], [-17.5, 14.7], [-17, 21], [-13, 27.5]],
  // Europe continentale
  [[-9, 37], [-9, 43], [-1, 49], [3, 51], [9, 54], [9, 57], [10, 63], [16, 68], [25, 70], [30, 70], [35, 66],
   [40, 56], [38, 48], [34, 45], [28, 41], [23, 37], [17, 40], [12, 38], [15, 41], [9, 41], [9, 38], [2, 41],
   [-5, 36]],
  // Îles britanniques
  [[-10, 50], [-6, 50], [-3, 56], [-6, 58], [-9, 54]],
  // Asie
  [[35, 38], [45, 40], [48, 42], [55, 42], [60, 45], [60, 55], [65, 68], [75, 72], [90, 73], [110, 73], [140, 73],
   [160, 68], [163, 60], [155, 52], [142, 45], [132, 42], [128, 38], [122, 34], [122, 30], [117, 24], [109, 18],
   [106, 10], [103, 2], [97, 5], [92, 15], [88, 22], [80, 18], [77, 8], [73, 16], [68, 24], [61, 25], [57, 27],
   [55, 27], [50, 15], [44, 12], [42, 16], [35, 28], [34, 32]],
  // Japon
  [[130, 31], [132, 34], [137, 35], [140, 36], [141, 40], [143, 43], [141, 45], [139, 41], [135, 35]],
  // Indonésie / péninsule malaise (bloc simplifié)
  [[95, 5], [106, -6], [115, -8], [119, -3], [117, 1], [109, 2], [99, 3]],
  // Philippines
  [[120, 18], [122, 14], [126, 9], [122, 6], [119, 10]],
  // Australie
  [[113, -22], [122, -18], [130, -12], [137, -12], [142, -11], [145, -16], [146, -19], [153, -28], [150, -34],
   [147, -38], [140, -38], [136, -35], [132, -32], [129, -31], [122, -34], [115, -34], [113, -28]],
  // Amérique du Nord
  [[-168, 66], [-165, 70], [-150, 70], [-130, 70], [-110, 68], [-95, 68], [-85, 62], [-80, 55], [-65, 50],
   [-60, 47], [-67, 45], [-70, 42], [-74, 40], [-76, 36], [-80, 32], [-81, 25], [-83, 25], [-88, 30], [-90, 29],
   [-94, 29], [-97, 26], [-97, 20], [-91, 16], [-93, 16], [-105, 21], [-110, 24], [-115, 28], [-117, 32],
   [-122, 37], [-124, 40], [-124, 46], [-124, 48], [-130, 55], [-140, 60], [-152, 60], [-162, 60]],
  // Groenland
  [[-45, 60], [-20, 70], [-20, 82], [-55, 82], [-73, 78], [-55, 60]],
  // Amérique du Sud
  [[-77, 8], [-72, 11], [-66, 10], [-62, 10], [-58, 7], [-51, 0], [-48, -5], [-35, -5], [-35, -10], [-38, -13],
   [-39, -17], [-41, -20], [-43, -23], [-48, -26], [-53, -29], [-57, -34], [-62, -39], [-65, -43], [-68, -49],
   [-70, -52], [-73, -53], [-72, -48], [-71, -45], [-71, -39], [-71, -33], [-71, -25], [-75, -15], [-78, -8],
   [-80, -5], [-79, -2]],
  // Madagascar
  [[43, -12], [50, -16], [47, -25], [44, -22]],
];

function pointInPolygon(lon, lat, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

// Boîte englobante par polygone. L'échantillonnage par rejet teste des
// dizaines de milliers de points candidats : sans ce pré-filtre, chacun
// serait confronté aux 13 polygones et à leurs ~35 sommets. La boîte élimine
// la quasi-totalité des polygones en deux comparaisons.
const LAND_BOXES = LANDMASSES.map((poly) => {
  let lonMin = Infinity, lonMax = -Infinity, latMin = Infinity, latMax = -Infinity;
  for (const [lon, lat] of poly) {
    if (lon < lonMin) lonMin = lon;
    if (lon > lonMax) lonMax = lon;
    if (lat < latMin) latMin = lat;
    if (lat > latMax) latMax = lat;
  }
  return { poly, lonMin, lonMax, latMin, latMax };
});

function isLandFast(lon, lat) {
  for (const b of LAND_BOXES) {
    if (lon < b.lonMin || lon > b.lonMax || lat < b.latMin || lat > b.latMax) continue;
    if (pointInPolygon(lon, lat, b.poly)) return true;
  }
  return false;
}

function latLonToVec3(lat, lon) {
  const latR = toRad(lat);
  const lonR = toRad(lon);
  return [Math.cos(latR) * Math.sin(lonR), Math.sin(latR), Math.cos(latR) * Math.cos(lonR)];
}

// Rotation vue : yaw amène `lonDeg` face caméra, pitch amène `latDeg` face caméra.
function rotateVec([x, y, z], lonDeg, latDeg) {
  const a = -toRad(lonDeg);
  const b = toRad(latDeg);
  const x1 = x * Math.cos(a) + z * Math.sin(a);
  const z1 = -x * Math.sin(a) + z * Math.cos(a);
  const y2 = y * Math.cos(b) - z1 * Math.sin(b);
  const z2 = y * Math.sin(b) + z1 * Math.cos(b);
  return [x1, y2, z2];
}

function slerp(v0, v1, t) {
  const dot = Math.max(-1, Math.min(1, v0[0] * v1[0] + v0[1] * v1[1] + v0[2] * v1[2]));
  const omega = Math.acos(dot);
  if (omega < 1e-6) return v0;
  const s0 = Math.sin((1 - t) * omega) / Math.sin(omega);
  const s1 = Math.sin(t * omega) / Math.sin(omega);
  return [v0[0] * s0 + v1[0] * s1, v0[1] * s0 + v1[1] * s1, v0[2] * s0 + v1[2] * s1];
}

function hexToRgb(hex) {
  const n = parseInt(hex.replace("#", ""), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function rgba([r, g, b], a) {
  return `rgba(${r | 0},${g | 0},${b | 0},${a})`;
}

// Bruit de valeur bon marché sur une maille de 6°, pour que la densité de la
// poussière varie d'une région à l'autre au lieu d'être uniforme.
function densityNoise(lon, lat) {
  const i = Math.floor((lon + 180) / 6);
  const j = Math.floor((lat + 90) / 6);
  let h = i * 374761393 + j * 668265263;
  h = (h ^ (h >> 13)) * 1274126177;
  return ((h ^ (h >> 16)) >>> 0) / 4294967295;
}

// Normale réduite centrée, pour déplacer légèrement un point retenu.
function jitter(amp) {
  return (Math.random() + Math.random() + Math.random() - 1.5) * amp;
}

const DESTINATIONS = {
  abidjan: { lat: 5.3, lon: -4.0 },
  dakar: { lat: 14.7, lon: -17.4 },
  bamako: { lat: 12.65, lon: -8.0 },
  ouaga: { lat: 12.37, lon: -1.52 },
  cotonou: { lat: 6.37, lon: 2.43 },
  lome: { lat: 6.13, lon: 1.22 },
  niamey: { lat: 13.51, lon: 2.13 },
};

// Icônes réelles (/assets), toutes présentes dans paymentMethodIcon() du
// produit : aucun moyen de paiement qui ne soit réellement accepté.
const PAYMENT_METHODS = ["visa", "mastercard", "apple-pay", "google-pay", "cashapp"];

// Le monde entier paie (origines USD + EUR, tous continents), l'Afrique de
// l'Ouest encaisse (les 7 destinations déjà définies ci-dessus) : un flux
// dense plutôt que quelques routes isolées.
const ORIGINS = [
  // Amérique du Nord (USA + Canada + Mexique) — USD
  { lat: 40.7, lon: -74.0, currency: "USD" },
  { lat: 34.05, lon: -118.24, currency: "USD" },
  { lat: 41.88, lon: -87.63, currency: "USD" },
  { lat: 29.76, lon: -95.37, currency: "USD" },
  { lat: 47.6, lon: -122.33, currency: "USD" },
  { lat: 25.76, lon: -80.19, currency: "USD" },
  { lat: 42.36, lon: -71.06, currency: "USD" },
  { lat: 38.9, lon: -77.04, currency: "USD" },
  { lat: 43.7, lon: -79.4, currency: "USD" },
  { lat: 45.5, lon: -73.6, currency: "USD" },
  { lat: 49.28, lon: -123.12, currency: "USD" },
  { lat: 19.4, lon: -99.13, currency: "USD" },
  // Amérique du Sud — USD
  { lat: -23.55, lon: -46.63, currency: "USD" },
  { lat: -34.6, lon: -58.4, currency: "USD" },
  { lat: 4.71, lon: -74.07, currency: "USD" },
  { lat: -12.05, lon: -77.04, currency: "USD" },
  { lat: -33.45, lon: -70.67, currency: "USD" },
  // Europe — EUR
  { lat: 51.5, lon: -0.1, currency: "EUR" },
  { lat: 48.85, lon: 2.35, currency: "EUR" },
  { lat: 52.52, lon: 13.4, currency: "EUR" },
  { lat: 40.42, lon: -3.7, currency: "EUR" },
  { lat: 41.9, lon: 12.5, currency: "EUR" },
  { lat: 52.37, lon: 4.9, currency: "EUR" },
  { lat: 50.85, lon: 4.35, currency: "EUR" },
  { lat: 47.37, lon: 8.55, currency: "EUR" },
  { lat: 38.72, lon: -9.14, currency: "EUR" },
  { lat: 48.21, lon: 16.37, currency: "EUR" },
  { lat: 59.33, lon: 18.06, currency: "EUR" },
  { lat: 52.23, lon: 21.01, currency: "EUR" },
  { lat: 53.35, lon: -6.26, currency: "EUR" },
  { lat: 55.68, lon: 12.57, currency: "EUR" },
  // Asie — USD
  { lat: 25.2, lon: 55.3, currency: "USD" },
  { lat: 1.35, lon: 103.82, currency: "USD" },
  { lat: 35.68, lon: 139.7, currency: "USD" },
  { lat: 22.3, lon: 114.17, currency: "USD" },
  { lat: 19.08, lon: 72.88, currency: "USD" },
  { lat: 37.57, lon: 127.0, currency: "USD" },
  { lat: 13.76, lon: 100.5, currency: "USD" },
  { lat: 31.23, lon: 121.47, currency: "USD" },
  { lat: 39.9, lon: 116.4, currency: "USD" },
  { lat: -6.2, lon: 106.85, currency: "USD" },
  { lat: 14.6, lon: 120.98, currency: "USD" },
  // Océanie — USD (peu visible sous cet angle de caméra, gardé malgré tout)
  { lat: -33.87, lon: 151.2, currency: "USD" },
];

const ARC_AMOUNTS = [
  720, 540, 310, 980, 450, 275, 615, 890, 360, 725, 195, 830, 410, 560, 920,
  680, 250, 770, 505, 640, 385, 860, 295, 705, 470,
];

const DESTINATION_LIST = Object.values(DESTINATIONS);

const ARC_ROUTES = ORIGINS.map((origin, i) => ({
  lat: origin.lat,
  lon: origin.lon,
  to: DESTINATION_LIST[i % DESTINATION_LIST.length],
  // "890 USD", jamais "$890 USD" : le symbole et le code disaient deux fois
  // la même chose.
  amount: `${ARC_AMOUNTS[i % ARC_AMOUNTS.length]} ${origin.currency}`,
}));

// Point de vue. Il ne vise PAS l'Afrique de l'Ouest : viser 10 N / 6 O la
// placerait au centre du disque, donc à 62 % / 74 % de la partie réellement
// affichée, puisque le globe déborde à droite et en bas. Le point de vue est
// décalé pour qu'elle remonte vers le centre du visible, sans toucher au
// cadrage que le brief fixe.
const CENTER_LON = 4;
const CENTER_LAT = -8;

// Balancement, pas de tour complet : l'Afrique de l'Ouest ne doit jamais
// passer derrière.
const SWING_LON = 25;
const SWING_LAT = 4;
const SWING_LON_MS = 15000;
const SWING_LAT_MS = 11000;

const DRAW_MS = 2600;
const HOLD_MS = 700;
const FADE_MS = 900;
const SPAWN_MS = 1100;
const MAX_CONCURRENT_ARCS = 3;

// Budgets de points. Le brief demande 15 000 à 20 000 sur ordinateur et
// 6 000 au maximum sur mobile.
const BUDGETS = {
  desktop: { land: 20000, ocean: 2200, halo: 1300 },
  mobile: { land: 6000, ocean: 900, halo: 420 },
};

// putImageData coûte 10,4 ms pour 1302x1302 sur un Iris Plus 645, contre
// 1,25 ms pour la boucle de 18 000 points : c'est le téléversement du tampon
// qui fixe la cadence, pas le calcul. On borne donc le tampon en NOMBRE DE
// PIXELS plutôt qu'en densité, ce qui donne du 1,0 au grand globe de bureau
// et du 1,5 au petit globe mobile, au lieu d'un compromis unique.
const DUST_BUDGET = 700000;
const DUST_DPR_MIN = 1;
const DUST_DPR_MAX = 1.5;

// Tirage uniforme sur la sphère : z uniforme puis longitude uniforme. Tirer
// la latitude uniformément entasserait les points aux pôles.
function randomLatLon() {
  const z = 1 - 2 * Math.random();
  const lat = (Math.asin(z) * 180) / Math.PI;
  const lon = 360 * Math.random() - 180;
  return [lon, lat];
}

function buildLandDust(count) {
  const pts = [];
  // Les terres couvrent moins du tiers de la sphère et les polygones sont
  // simplifiés : il faut compter environ quatre tirages par point retenu.
  const maxTries = count * 18;
  for (let t = 0; t < maxTries && pts.length < count; t++) {
    const [lon, lat] = randomLatLon();
    if (!isLandFast(lon, lat)) continue;
    // Densité irrégulière d'une région à l'autre.
    if (densityNoise(lon, lat) < 0.16) continue;
    // Le déplacement fait baver les côtes : un point tout au bord sort
    // parfois de la terre, ce qui diffuse le trait sans qu'aucun contour ne
    // soit tracé.
    const jLat = lat + jitter(0.85);
    const jLon = lon + jitter(0.85 / Math.max(0.2, Math.cos(toRad(lat))));
    pts.push({
      vec: latLonToVec3(jLat, jLon),
      size: 0.8 + Math.random() * 0.8,
      alpha: 0.42 + Math.random() * 0.46,
    });
  }
  return pts;
}

function buildOceanDust(count) {
  const pts = [];
  const maxTries = count * 6;
  for (let t = 0; t < maxTries && pts.length < count; t++) {
    const [lon, lat] = randomLatLon();
    if (isLandFast(lon, lat)) continue;
    pts.push({
      vec: latLonToVec3(lat === 0 ? 0.01 : lat, lon),
      size: 0.8 + Math.random() * 0.3,
      alpha: 0.07 + Math.random() * 0.09,
    });
  }
  return pts;
}

// Poussière du bord supérieur. Elle vit en coordonnées ÉCRAN, pas sur la
// sphère : l'effet de lumière doit rester en haut quel que soit le
// balancement, donc ces points ne tournent pas avec le globe.
function buildHalo(count) {
  const pts = [];
  for (let i = 0; i < count; i++) {
    // Arc du haut, d'un bord à l'autre en passant par le sommet.
    const a = (Math.random() - 0.5) * toRad(190);
    // Bande large sous le limbe, et non un anneau fin : un anneau se lirait
    // comme un trait de contour, ce que le brief exclut.
    const r = 1 - Math.pow(Math.random(), 1.5) * 0.3;
    // Au plus fort au sommet, éteint sur les côtés.
    const versLeHaut = Math.max(0, Math.cos(a * 0.95));
    pts.push({
      x: Math.sin(a) * r,
      y: -Math.cos(a) * r,
      size: 0.8 + Math.random() * 0.6,
      alpha: (0.05 + Math.random() * 0.17) * versLeHaut,
    });
  }
  return pts;
}

export function mountGlobe(root) {
  const canvas = root.querySelector(".globe-canvas");
  const labelsEl = root.querySelector(".globe-labels");
  if (!canvas || !labelsEl) return () => {};

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Même borne que la bascule de disposition dans la feuille de style.
  const mqMobile = window.matchMedia("(max-width: 960px)");
  const dustCanvas = root.querySelector(".globe-dust");
  if (!dustCanvas) return () => {};
  const ctx = canvas.getContext("2d");
  const dctx = dustCanvas.getContext("2d");
  const css = getComputedStyle(document.documentElement);
  const pick = (name, fallback) => hexToRgb(css.getPropertyValue(name).trim() || fallback);
  // Dégradé vertical continu : abricot en haut, cuivre au milieu,
  // brun-argile en bas. Trois variables du projet, aucune couleur inventée.
  const ABRICOT = pick("--gold-light", "#fbbf24");
  const CUIVRE = pick("--gold-deep", "#b45309");
  const ARGILE = pick("--clay", "#6d3410");
  const OR = pick("--gold", "#f59e0b");

  let land = [];
  let ocean = [];
  let halo = [];
  let profil = "";

  function buildDust(next) {
    if (next === profil) return;
    profil = next;
    const b = BUDGETS[next];
    land = buildLandDust(b.land);
    ocean = buildOceanDust(b.ocean);
    halo = buildHalo(b.halo);
  }

  let rafId = null, running = false;
  // renderFrame() lit une quinzaine de variables déclarées plus bas. Les
  // `let` ont une zone morte temporelle : y toucher depuis le premier
  // resize() lève une ReferenceError, avalée par l'observateur. En mode
  // normal la boucle redessinait aussitôt et masquait la panne ; en
  // animations réduites, il n'y a pas de boucle et le globe restait vide.
  let pret = false;
  let cssWidth = 0, cssHeight = 0, dpr = 1, ddpr = 1;
  let bw = 0, bh = 0, img = null, data = null;
  let cxDev = 0, cyDev = 0, radiusDev = 0;
  let cxCss = 0, cyCss = 0, radiusCss = 0;
  // Décalage du canvas dans le conteneur d'étiquettes : celui-ci couvre
  // toute la section, pour qu'une étiquette ne soit jamais coupée par le
  // cadre du globe (qui, lui, déborde volontairement).
  let offX = 0, offY = 0, labW = 0, labH = 0, labMinX = 4;

  function resize() {
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    cssWidth = rect.width;
    cssHeight = rect.height;
    dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(cssWidth * dpr);
    canvas.height = Math.round(cssHeight * dpr);
    // Densité du tampon de poussière, déduite du budget de pixels.
    const vise = Math.sqrt(DUST_BUDGET / Math.max(1, cssWidth * cssHeight));
    ddpr = Math.max(DUST_DPR_MIN, Math.min(DUST_DPR_MAX, Math.min(dpr, vise)));
    dustCanvas.width = bw = Math.round(cssWidth * ddpr);
    dustCanvas.height = bh = Math.round(cssHeight * ddpr);
    img = dctx.createImageData(bw, bh);
    data = img.data;
    cxCss = cssWidth / 2;
    cyCss = cssHeight / 2;
    // Le cadre EST la sphère : les pourcentages de la feuille de style
    // décrivent donc directement le diamètre voulu, sans facteur caché.
    radiusCss = Math.min(cssWidth, cssHeight) / 2;
    cxDev = cxCss * ddpr;
    cyDev = cyCss * ddpr;
    radiusDev = radiusCss * ddpr;

    const lrect = labelsEl.getBoundingClientRect();
    offX = rect.left - lrect.left;
    offY = rect.top - lrect.top;
    labW = lrect.width;
    labH = lrect.height;
    // Le texte occupe la moitié gauche : sur ordinateur, aucune étiquette
    // ne descend sous 46 % de la largeur, donc aucune ne le recouvre.
    labMinX = mqMobile.matches ? 4 : labW * 0.46;

    buildDust(mqMobile.matches ? "mobile" : "desktop");

    // Sans boucle en cours (animations réduites, ou globe hors écran), c'est
    // le seul moment où l'image fixe peut être produite.
    if (pret && !running) renderFrame(performance.now());
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  resizeObserver.observe(labelsEl);
  resize();

  // ── Souris : inclinaison au survol + rotation au glisser, qui revient
  //    ensuite en douceur à zéro (le globe ne doit pas rester de travers).
  let dragLon = 0, isDragging = false, lastX = 0;
  let hoverLon = 0, hoverLat = 0, hoverTargetLon = 0, hoverTargetLat = 0;
  const MAX_HOVER_LON = 18;
  const MAX_HOVER_LAT = 9;

  function onPointerDown(e) {
    isDragging = true;
    lastX = e.clientX;
    hoverTargetLon = hoverTargetLat = hoverLon = hoverLat = 0;
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add("is-dragging");
  }
  function onPointerMove(e) {
    if (isDragging) {
      dragLon += (e.clientX - lastX) * 0.25;
      lastX = e.clientX;
      // Borné : même tiré à la souris, le globe ne fait pas un tour complet.
      dragLon = Math.max(-70, Math.min(70, dragLon));
    } else {
      const r = canvas.getBoundingClientRect();
      const rx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2);
      const ry = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
      hoverTargetLon = Math.max(-1, Math.min(1, rx)) * MAX_HOVER_LON;
      hoverTargetLat = -Math.max(-1, Math.min(1, ry)) * MAX_HOVER_LAT;
    }
    if (reduceMotion) {
      if (!isDragging) { hoverLon = hoverTargetLon; hoverLat = hoverTargetLat; }
      renderFrame(performance.now());
    }
  }
  function onPointerUp(e) {
    isDragging = false;
    canvas.classList.remove("is-dragging");
    try { canvas.releasePointerCapture(e.pointerId); } catch { /* noop */ }
  }
  function onPointerLeave() {
    hoverTargetLon = hoverTargetLat = 0;
    if (reduceMotion) renderFrame(performance.now());
  }

  canvas.addEventListener("pointerdown", onPointerDown);
  canvas.addEventListener("pointermove", onPointerMove);
  canvas.addEventListener("pointerup", onPointerUp);
  canvas.addEventListener("pointercancel", onPointerUp);
  canvas.addEventListener("pointerleave", onPointerLeave);

  // ── Arcs et étiquettes
  let nextRouteIndex = 0;
  let lastSpawn = -Infinity;
  const activeArcs = [];
  // Une seule étiquette à la fois : elle paraît, suit son arc, et disparaît
  // avant que la suivante ne paraisse. Deux ne peuvent donc pas se
  // chevaucher, ce qui est la garantie demandée.
  let labelBusy = false;

  function createLabel(methodIndex) {
    const method = PAYMENT_METHODS[methodIndex % PAYMENT_METHODS.length];
    const el = document.createElement("div");
    el.className = "globe-label";
    el.innerHTML = `<img src="/assets/${method}.svg" alt="" class="globe-label-icon"><span class="globe-label-amount"></span>`;
    el.style.opacity = "0";
    labelsEl.appendChild(el);
    return { el, amountEl: el.querySelector(".globe-label-amount") };
  }

  function mesurerLabel(arc) {
    // Une seule lecture de mise en page par étiquette, au lieu d'une par
    // image : offsetWidth force la synchronisation du calque, et sur cette
    // page complète c'était le second poste de coût après putImageData.
    arc.w = arc.el.offsetWidth;
    arc.h = arc.el.offsetHeight;
  }

  function visible(lat0, lon0, lon, lat) {
    const [, , z] = rotateVec(latLonToVec3(lat0, lon0), lon, lat);
    return z > 0.2;
  }

  function spawnArc(now, lon, lat) {
    // On avance jusqu'à une route dont les DEUX extrémités sont face à la
    // caméra, sinon l'anneau de départ serait impossible à dessiner.
    let route = null;
    for (let k = 0; k < ARC_ROUTES.length; k++) {
      const essai = ARC_ROUTES[(nextRouteIndex + k) % ARC_ROUTES.length];
      if (visible(essai.lat, essai.lon, lon, lat) && visible(essai.to.lat, essai.to.lon, lon, lat)) {
        route = essai;
        nextRouteIndex += k;
        break;
      }
    }
    if (!route) return;
    const withLabel = !labelBusy;
    const arc = { route, phase: "drawing", phaseStart: now, el: null, amountEl: null };
    if (withLabel) {
      const l = createLabel(nextRouteIndex);
      arc.el = l.el;
      arc.amountEl = l.amountEl;
      arc.amountEl.textContent = route.amount;
      mesurerLabel(arc);
      labelBusy = true;
    }
    nextRouteIndex++;
    activeArcs.push(arc);
  }

  function arcPoint(route, t) {
    const v0 = latLonToVec3(route.lat, route.lon);
    const v1 = latLonToVec3(route.to.lat, route.to.lon);
    const dir = slerp(v0, v1, t);
    const lift = 1 + 0.11 * Math.sin(Math.PI * t);
    return [dir[0] * lift, dir[1] * lift, dir[2] * lift];
  }

  function project(vec, lon, lat) {
    const [x, y, z] = rotateVec(vec, lon, lat);
    return { x: cxCss + x * radiusCss, y: cyCss - y * radiusCss, z };
  }

  function ring(x, y, r, alpha) {
    ctx.beginPath();
    ctx.strokeStyle = rgba(OR, alpha);
    ctx.lineWidth = 1;
    ctx.arc(x, y, r, 0, TAU);
    ctx.stroke();
  }

  // ── Rendu
  // La rotation est développée à la main dans la boucle : rotateVec() rend
  // un tableau, soit 18 000 allocations par image et le ramasse-miettes qui
  // se déclenche en plein balancement.
  function renderFrame(now) {
    if (!data) return;
    if (!reduceMotion) {
      hoverLon += (hoverTargetLon - hoverLon) * 0.08;
      hoverLat += (hoverTargetLat - hoverLat) * 0.08;
      // Retour en douceur après un glisser.
      if (!isDragging) dragLon *= 0.965;
    }
    const swingLon = reduceMotion ? 0 : Math.sin(now / SWING_LON_MS) * SWING_LON;
    const swingLat = reduceMotion ? 0 : Math.sin(now / SWING_LAT_MS + 1) * SWING_LAT;
    const lon = CENTER_LON + dragLon + hoverLon + swingLon;
    const lat = CENTER_LAT + hoverLat + swingLat;

    const a = -toRad(lon), b = toRad(lat);
    const ca = Math.cos(a), sa = Math.sin(a);
    const cb = Math.cos(b), sb = Math.sin(b);

    data.fill(0);

    const plot = (sx, sy, r, g, bl, alpha, px) => {
      if (px <= 1.25) {
        // Sous le pixel : on atténue au lieu d'agrandir, c'est ce qui donne
        // les points de 0,8 px annoncés.
        const xi = sx | 0, yi = sy | 0;
        if (xi < 0 || yi < 0 || xi >= bw || yi >= bh) return;
        const i = (yi * bw + xi) << 2;
        data[i] = r; data[i + 1] = g; data[i + 2] = bl;
        data[i + 3] += 255 * alpha * px;
        return;
      }
      const s = px > 2.2 ? 3 : 2;
      const x0 = (sx - s / 2) | 0, y0 = (sy - s / 2) | 0;
      for (let dy = 0; dy < s; dy++) {
        const yi = y0 + dy;
        if (yi < 0 || yi >= bh) continue;
        for (let dx = 0; dx < s; dx++) {
          const xi = x0 + dx;
          if (xi < 0 || xi >= bw) continue;
          const i = (yi * bw + xi) << 2;
          data[i] = r; data[i + 1] = g; data[i + 2] = bl;
          // L'opacité s'accumule, la couleur non : les zones serrées
          // gagnent en densité sans que la teinte ne dérive vers le blanc.
          data[i + 3] += 255 * alpha;
        }
      }
    };

    // Terres
    for (let k = 0; k < land.length; k++) {
      const p = land[k];
      const v = p.vec;
      const x1 = v[0] * ca + v[2] * sa;
      const z1 = -v[0] * sa + v[2] * ca;
      const y2 = v[1] * cb - z1 * sb;
      const z2 = v[1] * sb + z1 * cb;
      if (z2 <= 0) continue;

      // Dégradé vertical continu, calculé sur la hauteur à l'écran.
      const tv = (1 - y2) * 0.5;
      let r, g, bl;
      if (tv < 0.5) {
        const t = tv * 2;
        r = ABRICOT[0] + (CUIVRE[0] - ABRICOT[0]) * t;
        g = ABRICOT[1] + (CUIVRE[1] - ABRICOT[1]) * t;
        bl = ABRICOT[2] + (CUIVRE[2] - ABRICOT[2]) * t;
      } else {
        const t = (tv - 0.5) * 2;
        r = CUIVRE[0] + (ARGILE[0] - CUIVRE[0]) * t;
        g = CUIVRE[1] + (ARGILE[1] - CUIVRE[1]) * t;
        bl = CUIVRE[2] + (ARGILE[2] - CUIVRE[2]) * t;
      }

      // Bord supérieur : plus serré (le halo s'en charge) et plus coloré.
      let rim = 0;
      if (y2 > 0.25) {
        const rho = Math.sqrt(x1 * x1 + y2 * y2);
        const d = (rho - 0.62) / 0.38;
        if (d > 0) rim = Math.min(1, d) * Math.min(1, (y2 - 0.25) / 0.45);
      }
      if (rim > 0) {
        const m = rim * 0.6;
        r += (ABRICOT[0] - r) * m;
        g += (ABRICOT[1] - g) * m;
        bl += (ABRICOT[2] - bl) * m;
      }

      const alpha = Math.min(1, p.alpha * z2 * (1 + 1.1 * rim));
      plot(cxDev + x1 * radiusDev, cyDev - y2 * radiusDev, r, g, bl, alpha, p.size * ddpr * (1 + 0.3 * rim));
    }

    // Océans : juste de quoi sentir la sphère.
    for (let k = 0; k < ocean.length; k++) {
      const p = ocean[k];
      const v = p.vec;
      const x1 = v[0] * ca + v[2] * sa;
      const z1 = -v[0] * sa + v[2] * ca;
      const y2 = v[1] * cb - z1 * sb;
      const z2 = v[1] * sb + z1 * cb;
      if (z2 <= 0) continue;
      const tv = (1 - y2) * 0.5;
      const t = Math.min(1, tv * 1.6);
      const r = ABRICOT[0] + (CUIVRE[0] - ABRICOT[0]) * t;
      const g = ABRICOT[1] + (CUIVRE[1] - ABRICOT[1]) * t;
      const bl = ABRICOT[2] + (CUIVRE[2] - ABRICOT[2]) * t;
      plot(cxDev + x1 * radiusDev, cyDev - y2 * radiusDev, r, g, bl, p.alpha * z2 * z2, p.size * ddpr);
    }

    // Halo du bord supérieur, en coordonnées écran : il ne tourne pas.
    for (let k = 0; k < halo.length; k++) {
      const p = halo[k];
      plot(cxDev + p.x * radiusDev, cyDev + p.y * radiusDev, ABRICOT[0], ABRICOT[1], ABRICOT[2], p.alpha, p.size * ddpr);
    }

    // putImageData remplace les pixels : il passe donc AVANT les arcs, qui
    // sont tracés par-dessus au contexte normal.
    dctx.putImageData(img, 0, 0);

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    if (reduceMotion) return;

    if (now - lastSpawn >= SPAWN_MS && activeArcs.length < MAX_CONCURRENT_ARCS) {
      spawnArc(now, lon, lat);
      lastSpawn = now;
    }

    for (let i = activeArcs.length - 1; i >= 0; i--) {
      const arc = activeArcs[i];
      const elapsed = now - arc.phaseStart;
      let progress = 0, arcAlpha = 0, labelT = 0, done = false;

      if (arc.phase === "drawing") {
        progress = Math.min(1, elapsed / DRAW_MS);
        arcAlpha = Math.min(1, progress * 6);
        labelT = Math.min(progress, 0.985);
        if (elapsed >= DRAW_MS) { arc.phase = "hold"; arc.phaseStart = now; }
      } else if (arc.phase === "hold") {
        progress = 1; arcAlpha = 1; labelT = 1;
        if (elapsed >= HOLD_MS) { arc.phase = "fading"; arc.phaseStart = now; }
      } else {
        progress = 1; labelT = 1;
        arcAlpha = Math.max(0, 1 - elapsed / FADE_MS);
        if (elapsed >= FADE_MS) done = true;
      }

      if (progress > 0 && arcAlpha > 0) {
        ctx.beginPath();
        let started = false;
        const steps = 56;
        const maxStep = Math.round(steps * progress);
        for (let s = 0; s <= maxStep; s++) {
          const { x, y, z } = project(arcPoint(arc.route, s / steps), lon, lat);
          if (z <= 0.02) { started = false; continue; }
          if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = rgba(OR, arcAlpha * 0.8);
        ctx.lineWidth = 1;
        ctx.lineCap = "round";
        ctx.stroke();

        // Petit anneau à chaque extrémité.
        const depart = project(latLonToVec3(arc.route.lat, arc.route.lon), lon, lat);
        const arrivee = project(latLonToVec3(arc.route.to.lat, arc.route.to.lon), lon, lat);
        if (depart.z > 0) ring(depart.x, depart.y, 3, arcAlpha * 0.75);
        if (arrivee.z > 0) ring(arrivee.x, arrivee.y, 3.5, arcAlpha * (0.45 + 0.5 * progress));

        if (arc.el) {
          // Fondu propre à l'étiquette : pleine opacité presque tout du long,
          // puis extinction sur les 320 dernières millisecondes.
          const opacite = arc.phase === "fading"
            ? Math.max(0, Math.min(1, (FADE_MS - elapsed) / 320))
            : Math.min(1, progress * 8);
          const pos = labelT >= 1 ? arrivee : project(arcPoint(arc.route, labelT), lon, lat);
          if (pos.z > 0) {
            // Les étiquettes vivent dans un conteneur qui couvre toute la
            // section, et sont ramenées dans ses bords : le globe déborde,
            // elles non.
            const w = arc.w, h = arc.h;
            const x = Math.max(labMinX, Math.min(labW - w - 4, offX + pos.x - w / 2));
            const y = Math.max(4, Math.min(labH - h - 4, offY + pos.y - h / 2));
            arc.el.style.transform = `translate3d(${x}px, ${y}px, 0)`;
            arc.el.style.opacity = String(opacite);
          } else {
            arc.el.style.opacity = "0";
          }
        }
      }

      if (done) {
        if (arc.el) { arc.el.remove(); labelBusy = false; }
        activeArcs.splice(i, 1);
      }
    }
  }

  function loop(now) {
    try { renderFrame(now); } catch (err) { console.error("globe render error", err); }
    if (running) rafId = requestAnimationFrame(loop);
  }
  function start() {
    if (running || reduceMotion) return;
    running = true;
    lastSpawn = -Infinity;
    rafId = requestAnimationFrame(loop);
  }
  function stop() {
    running = false;
    if (rafId !== null) cancelAnimationFrame(rafId);
    rafId = null;
    for (const arc of activeArcs) if (arc.el) arc.el.remove();
    activeArcs.length = 0;
    labelBusy = false;
  }

  pret = true;
  renderFrame(performance.now());

  const sectionEl = canvas.closest(".globe-section") || canvas;
  const initialRect = sectionEl.getBoundingClientRect();
  if (initialRect.bottom > 0 && initialRect.top < window.innerHeight) start();

  const intersectionObserver = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) start(); else stop();
  }, { threshold: 0.1 });
  intersectionObserver.observe(sectionEl);

  return function cleanup() {
    stop();
    resizeObserver.disconnect();
    intersectionObserver.disconnect();
    canvas.removeEventListener("pointerdown", onPointerDown);
    canvas.removeEventListener("pointermove", onPointerMove);
    canvas.removeEventListener("pointerup", onPointerUp);
    canvas.removeEventListener("pointercancel", onPointerUp);
    canvas.removeEventListener("pointerleave", onPointerLeave);
    labelsEl.innerHTML = "";
  };
}
