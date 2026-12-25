/* Les six scenes animees de la page Fonctionnalites.
 *
 * Le balisage de la vue porte deja l'etat FINAL de chaque bloc : sans ce
 * module, et sous prefers-reduced-motion, les six scenes restent completes
 * et lisibles. Ce fichier ne fait que rejouer le trajet.
 *
 * Tout est scope sous .xb cote CSS (voir marketing.css). Les identifiants
 * p1-* a p6-* sont uniques dans la page.
 */
import { TAUX_XOF, chargerTaux } from "/marketing/tarifs.js";

export function mountBlocsFonctionnalites(root) {
  if (!root || !root.querySelector("#p1-sc")) return () => {};
  const arrets = [];
  /* ── socle commun ────────────────────────────────────────────────────
     Le HTML porte déjà l'état final de chaque bloc : ce script ne fait
     que rejouer le trajet. Chaque bloc expose une boucle async pilotée
     par piloter(), qui l'arrête hors écran, au changement d'onglet et
     quand les animations sont réduites. */
  const $ = i => document.getElementById(i);
  const att = ms => new Promise(r => setTimeout(r, ms));
  const g  = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  const us = x => { const [a, b] = Math.abs(x).toFixed(2).split('.'); return (x < 0 ? '−' : '') + g(a) + ',' + b; };
  const CALME = matchMedia('(prefers-reduced-motion: reduce)');

  /* Le taux vient de tarifs.js, source unique du site : un seul appel
     reseau par chargement de page, deja memoise la-bas. On ne refetche
     rien ici. TAUX garde la meme forme que dans la maquette pour que le
     code des blocs n'ait pas a changer. */
  const TAUX = TAUX_XOF;
  const tauxPret = chargerTaux();

  function piloter(el, boucle){
    if (!el) return () => {};
    let gen = 0, dedans = false, onglet = !document.hidden;
    const marche = () => dedans && onglet && !CALME.matches;
    const sync = () => { if (marche()) { const moi = ++gen; boucle(() => moi === gen && marche()); } else gen++; };
    const io = new IntersectionObserver(e => {
      const v = e[e.length - 1].isIntersecting;
      if (v !== dedans) { dedans = v; sync(); }
    }, { threshold: .2 });
    io.observe(el);
    const vis = () => { const v = !document.hidden; if (v !== onglet) { onglet = v; sync(); } };
    document.addEventListener('visibilitychange', vis);
    CALME.addEventListener?.('change', sync);
    const arret = () => { io.disconnect(); document.removeEventListener('visibilitychange', vis); gen++; };
    arrets.push(arret);
    return arret;
  }

  /* compteur chiffré, interrompu dès que ok() devient faux */
  async function compte(el, a, b, f, ms, ok){   // écrit du TEXTE : f ne doit jamais renvoyer de balisage
    const n = Math.max(1, Math.round(ms / 30));
    for (let i = 1; i <= n && ok(); i++){ el.textContent = f(a + (b - a) * (1 - (1 - i / n) ** 3)); await att(30); }
  }

  /* drapeaux : même fabrique que la maquette « Vos devises » */
  const sv = x => `<svg viewBox="0 0 30 20" preserveAspectRatio="none">${x}</svg>`;
  const R  = (c, x, y, w, h) => `<path fill="${c}" d="M${x} ${y}h${w}v${h}h-${w}z"/>`;
  const V  = (a, b, c) => R(a, 0, 0, 10, 20) + R(b, 10, 0, 10, 20) + R(c, 20, 0, 10, 20);
  const Hz = (a, b, c) => R(a, 0, 0, 30, 6.67) + R(b, 0, 6.67, 30, 6.67) + R(c, 0, 13.33, 30, 6.67);
  const E  = (x, y, r, c) => `<path fill="${c}" d="M${[...Array(10)].map((_, i) => {
    const a = -Math.PI / 2 + i * Math.PI / 5, k = i % 2 ? r * .4 : r;
    return (x + k * Math.cos(a)).toFixed(1) + ' ' + (y + k * Math.sin(a)).toFixed(1); }).join('L')}z"/>`;
  const US = (() => { let d = R('#b22234', 0, 0, 30, 20);
    for (let i = 1; i < 13; i += 2) d += R('#fff', 0, i * 20 / 13, 30, 20 / 13);
    d += R('#3c3b6e', 0, 0, 13, 20 * 7 / 13);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) d += E(1.9 + c * 3.1 + (r % 2) * 1.55, 1.7 + r * 2.6, .85, '#fff');
    return d; })();
  const DR = {
    "États-Unis": US, "Belgique": V('#000', '#fdda24', '#ef3340'),
    "Pays-Bas": Hz('#ae1c28', '#fff', '#21468b'), "Autriche": Hz('#ed2939', '#fff', '#ed2939'),
    "Bénin": R('#fcd116', 0, 0, 30, 10) + R('#e8112d', 0, 10, 30, 10) + R('#008751', 0, 0, 12, 20),
    "Burkina Faso": R('#ef2b2d', 0, 0, 30, 10) + R('#009e49', 0, 10, 30, 10) + E(15, 10, 4.2, '#fcd116'),
    "Côte d'Ivoire": V('#f77f00', '#fff', '#009e60'),
    "Guinée-Bissau": R('#fcd116', 0, 0, 30, 10) + R('#009e49', 0, 10, 30, 10) + R('#ce1126', 0, 0, 10, 20) + E(5, 10, 3.4, '#000'),
    "Mali": V('#14b53a', '#fcd116', '#ce1126'),
    "Niger": R('#e05206', 0, 0, 30, 7) + R('#fff', 0, 6.6, 30, 7) + R('#0db02b', 0, 13.3, 30, 7) + '<circle cx="15" cy="10" r="2.6" fill="#e05206"/>',
    "Sénégal": V('#00853f', '#fdef42', '#e31b23') + E(15, 10, 3.6, '#00853f'),
    "Togo": R('#006a4e', 0, 0, 30, 20) + R('#ffce00', 0, 4, 30, 4) + R('#ffce00', 0, 12, 30, 4) + R('#d21034', 0, 0, 12, 12) + E(6, 6, 4, '#fff')
  };
  const pose = (el, pays) => { el.innerHTML = sv(DR[pays]); el.setAttribute('aria-label', pays); };

  /* géométrie des liaisons, recalculée sur la vraie position des cartes */
  function boite(id){ const e = $(id); return { t: e.offsetTop, l: e.offsetLeft, r: e.offsetLeft + e.offsetWidth,
    b: e.offsetTop + e.offsetHeight, x: e.offsetLeft + e.offsetWidth / 2, y: e.offsetTop + e.offsetHeight / 2 }; }
  function relie(a, b){                       // même rangée → trait droit ; sinon, un S
    if (b.l >= a.r - 2 && b.t < a.b && b.b > a.t) return `M${a.r + 4} ${a.y}H${b.l - 8}`;
    const m = (a.b + b.t) / 2, s = Math.sign(b.x - a.x);
    if (!s) return `M${a.x} ${a.b + 4}V${b.t - 8}`;
    return `M${a.x} ${a.b + 4}V${m - 12}Q${a.x} ${m} ${a.x + s * 12} ${m}H${b.x - s * 12}Q${b.x} ${m} ${b.x} ${m + 12}V${b.t - 8}`;
  }
  const trace = (id, d) => $(id).querySelectorAll('path').forEach(p => p.setAttribute('d', d));
  const vide  = id => $(id).querySelector('.p').animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 1 }], { duration: 1, fill: 'forwards' });
  /* un jeton voyage sur la liaison pendant que le tracé se dessine */
  function passe(id, jeton, txt, ms){
    const p = $(id).querySelector('.p'), o = { duration: ms, easing: 'cubic-bezier(.45,0,.25,1)', fill: 'forwards' };
    jeton.textContent = txt;
    jeton.style.offsetPath = `path("${p.getAttribute('d')}")`;
    p.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], o);
    jeton.animate([{ offsetDistance: '0%', opacity: 0 }, { opacity: 1, offset: .24 },
                   { opacity: 1, offset: .8 }, { offsetDistance: '100%', opacity: 0 }], { ...o, fill: 'none' });
    return att(ms - 50);
  }
  const actifs = (ids, ici) => ids.forEach(i => $(i).classList.toggle('act', i === ici));

  /* ── BLOC 1 · un produit, quatre clients ─────────────────────────────
     Combinaisons vérifiées sur docs.stripe.com : les trois pages
     bancontact / ideal / eps listent bien US dans « Business location »,
     le client devant être respectivement en Belgique, aux Pays-Bas ou en
     Autriche et payer en EUR. Cash App Pay et Affirm exigent un client aux
     États-Unis payant en USD. BLIK (PLN seulement) est exclu.
     La carte du haut ne bouge jamais : c'est le propos du bloc. */
  {
  const CLI = [
    { mail: 'emma@example.com',  pays: 'États-Unis', dev: 'USD', mt: 58,
      moy: [['Carte bancaire', 'carte', 1.12], ['Cash App Pay', 'cashapp', .86], ['Affirm', 'affirm', .78]] },
    { mail: 'lucas@example.com', pays: 'Belgique',   dev: 'EUR', mt: 54,
      moy: [['Carte bancaire', 'carte', 1.12], ['Bancontact', 'bancontact', 1.45]] },
    { mail: 'sanne@example.com', pays: 'Pays-Bas',   dev: 'EUR', mt: 54,
      moy: [['Carte bancaire', 'carte', 1.12], ['iDEAL | Wero', 'ideal', 1.45]] },
    { mail: 'jonas@example.com', pays: 'Autriche',   dev: 'EUR', mt: 54,
      moy: [['Carte bancaire', 'carte', 1.12], ['EPS', 'eps', 1.45]] }
  ];
  const SYM = { USD: '$', EUR: '€' };
  const devises = [...$('p1-dev').children];

  // Les quatre drapeaux remplacent les points : ils disent « quatre
  // clients », pas « quatre diapositives ».
  $('p1-flags').innerHTML = CLI.map(c =>
    `<span class="fl" role="img" aria-label="${c.pays}">${sv(DR[c.pays])}</span>`).join('');
  const drapeaux = [...$('p1-flags').children];

  function montre(i){
    const c = CLI[i];
    $('p1-mail').textContent = c.mail;
    $('p1-loc').textContent  = c.pays;
    $('p1-mt').innerHTML     = us(c.mt) + '<i> ' + c.dev + '</i>';
    $('p1-btn').textContent  = 'Payer ' + us(c.mt) + ' ' + c.dev;
    pose($('p1-fl'), c.pays);
    // La devise du client s'allume sur la carte du marchand : c'est le lien
    // entre ce qu'il a installé et ce que son client voit.
    devises.forEach(d => d.classList.toggle('on', d.dataset.dev === c.dev));
    $('p1-moy').innerHTML = c.moy.map(([nom, cle, z], k) =>
      `<div class="p1-m" style="animation-delay:${k * 70}ms"><span class="p1-r"></span>${nom}` +
      `<span class="p1-ic"><img src="${cle === 'carte' ? '/assets/carte-xepay.svg' : '/assets/' + cle + '.svg'}" alt="" style="--z:${z}"></span></div>`).join('');
    drapeaux.forEach((d, k) => d.classList.toggle('ici', k === i));
  }
  let k1 = 0;
  piloter($('p1-sc'), async ok => {
    while (ok()){ montre(k1++ % CLI.length); await att(3100); }
  });
  }


  /* ── BLOC 2 · l'échéance arrive, le prélèvement passe ──────────────── */
  {
  const ids = ['p2-cl', 'p2-ab', 'p2-fa'];
  piloter($('p2-sc'), async ok => {
    while (ok()){
      // remise à l'état « avant »
      actifs(ids, '');
      $('p2-dat').textContent = 'Échéance le 28 décembre';
      $('p2-pab').textContent = 'Programmé'; $('p2-pab').className = 'pil';
      $('p2-pfa').textContent = 'À payer';   $('p2-pfa').className = 'pil pil--at';
      $('p2-bari').style.width = '0%';
      $('p2-ok').classList.remove('vu');
      $('p2-tot').textContent = '28 décembre 2026';
      await att(1100); if (!ok()) return;

      actifs(ids, 'p2-cl'); await att(900); if (!ok()) return;
      actifs(ids, 'p2-ab');
      $('p2-dat').textContent = "Échéance aujourd'hui";
      await att(700); if (!ok()) return;
      $('p2-bari').style.width = '100%';
      $('p2-pab').textContent = 'Prélèvement…';
      await att(1000); if (!ok()) return;
      $('p2-pab').textContent = 'Prélevé'; $('p2-pab').className = 'pil pil--ok';
      $('p2-dat').textContent = "Prélevé aujourd'hui";
      await att(600); if (!ok()) return;

      actifs(ids, 'p2-fa');
      $('p2-pfa').textContent = 'Payé'; $('p2-pfa').className = 'pil pil--ok';
      $('p2-ok').classList.add('vu');
      $('p2-tot').textContent = 'Réglée le 28 décembre';
      await att(3200);
    }
  });
  }

  /* ── BLOC 3 · la boucle boutique ⇄ Xepay ──────────────────────────
     Deux liaisons, pas une file d'étapes : la commande monte par le haut,
     le statut « Payée » redescend par le bas et change la carte de gauche
     sous nos yeux. */
  {
  const N = ['p3-bo', 'p3-xp'], sc = $('p3-sc');
  function traces(){
    const b = boite('p3-bo'), x = boite('p3-xp');
    if (x.l >= b.r - 2){                       // côte à côte : boucle horizontale
      const y = (b.y + x.y) / 2, cx = (b.r + x.l) / 2, f = Math.min(78, (x.l - b.r) * .42 + 30);
      trace('p3-lh', `M${b.r + 8} ${y - 18}Q${cx} ${y - 18 - f} ${x.l - 12} ${y - 18}`);
      trace('p3-lb', `M${x.l - 8} ${y + 18}Q${cx} ${y + 18 + f} ${b.r + 12} ${y + 18}`);
    } else {                                   // empilé : boucle verticale
      const my = (b.b + x.t) / 2, d = 38;
      trace('p3-lh', `M${b.x - d} ${b.b + 8}Q${Math.min(b.l, x.l) - 14} ${my} ${x.x - d} ${x.t - 12}`);
      trace('p3-lb', `M${x.x + d} ${x.t - 12}Q${Math.max(b.r, x.r) + 14} ${my} ${b.x + d} ${b.b + 8}`);
    }
  }
  new ResizeObserver(traces).observe(sc);
  traces(); document.fonts?.ready.then(traces);
  piloter(sc, async ok => {
    while (ok()){
      actifs(N, ''); vide('p3-lh'); vide('p3-lb');
      $('p3-pil').textContent = 'En attente de paiement'; $('p3-pil').className = 'pil pil--at';
      $('p3-st').classList.remove('paye');
      // Rien n'est encore encaissé : la carte de droite ne doit annoncer
      // ni statut ni montant tant que la commande n'est pas arrivée.
      $('p3-xst').textContent = 'En attente'; $('p3-xst').className = 'pil';
      $('p3-xmt').textContent = '—'; $('p3-xmt').classList.add('p3-vide');
      ['p3-xco', 'p3-xfr', 'p3-xnt'].forEach(i => { $(i).textContent = '—'; $(i).classList.add('p3-vide'); });
      await att(1100); if (!ok()) return;
      actifs(N, 'p3-bo'); await att(800); if (!ok()) return;
      await passe('p3-lh', $('p3-ja'), 'Commande #1042', 1450); if (!ok()) return;
      actifs(N, 'p3-xp');
      // La commande est arrivée : la transaction existe, les chiffres aussi.
      $('p3-xst').textContent = 'Encaissé'; $('p3-xst').className = 'pil pil--ok';
      $('p3-xmt').textContent = '86,00'; $('p3-xmt').classList.remove('p3-vide');
      [['p3-xco', '− 2,63 USD'], ['p3-xfr', '− 2,79 USD'], ['p3-xnt', '80,58 USD']]
        .forEach(([i, v]) => { $(i).textContent = v; $(i).classList.remove('p3-vide'); });
      await att(1000); if (!ok()) return;
      await passe('p3-lb', $('p3-jr'), 'Payée', 1450); if (!ok()) return;
      actifs(N, 'p3-bo');
      $('p3-pil').textContent = 'Payée'; $('p3-pil').className = 'pil pil--ok';
      $('p3-st').classList.add('paye');
      await att(3000);
    }
  });
  }

  /* ── BLOC 4 · deux devises, un solde en dollars, la banque en F CFA ──
     Trajet réel, vérifié dans le code : un paiement en EUR est converti en
     USD par Stripe au règlement (balance_transaction.amount, routes/webhook/
     paiement.py) et les fonds RESTENT en dollars sur le compte connecté -
     stripe.Balance.retrieve() et Payout.create(currency="usd") dans
     routes/payout.py. Les francs CFA n'apparaissent qu'à l'arrivée du
     virement sur la banque locale. La ligne Wallet.balance stocke bien un
     chiffre en XOF, mais c'est l'écriture interne de Xepay, pas l'endroit
     où l'argent se trouve.
     Le taux varie à chaque virement autour du taux du jour : le franc CFA
     est arrimé à l'euro, donc USD -> F CFA bouge avec l'euro-dollar. */
  {
  const PAYS = [["SEN", "Sénégal", 380, 1120], ["CIV", "Côte d'Ivoire", 420, 1250],
                ["BEN", "Bénin", 260, 740], ["TGO", "Togo", 150, 410],
                ["MLI", "Mali", 510, 1640], ["BFA", "Burkina Faso", 295, 880],
                ["NER", "Niger", 180, 520], ["GNB", "Guinée-Bissau", 120, 340]];
  // Écarts appliqués au taux du jour, un par virement. Dérivés, jamais
  // écrits à la main dans le balisage : la courbe ne peut pas en diverger.
  const ECARTS = [-0.0098, 0.0021, 0.0065, -0.0044, -0.0012, 0.0088, -0.0071, 0.0036];
  const CENT = {"BEN": [378.0, 350.5], "BFA": [302.0, 300.7], "CIV": [230.9, 388.5], "GNB": [56.7, 304.7], "MLI": [269.1, 201.0], "NER": [510.0, 200.3], "SEN": [65.0, 260.5], "TGO": [352.6, 371.6]}, VBW = 640, VBH = 500;
  const sc = $('p4-sc'), carte = sc.querySelector('svg.carte'), bul = $('p4-bul');
  const dans = el => { const a = el.getBoundingClientRect(), b = sc.getBoundingClientRect();
    return { l: a.left - b.left, t: a.top - b.top, w: a.width, h: a.height }; };
  const tx3 = x => x.toLocaleString('fr-FR', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  // L'euro passe en dollars chez Stripe, au cours de marché : cette
  // jambe-là n'est pas la nôtre. Le taux servi par la route, lui, est déjà
  // net du coût de conversion.
  const enUSD = (eur, usd) => eur * TAUX.eurUsd + usd;
  const enXOF = (dollars, t) => Math.round(dollars * t);

  let k4 = 0, cible = CENT[PAYS[0][0]];
  const taux = i => TAUX.valeur * (1 + ECARTS[i % ECARTS.length]);
  let serie = ECARTS.slice(0, 6).map((_, i) => taux(i));
  let tot = enXOF(enUSD(PAYS[0][2], PAYS[0][3]), taux(0));

  function courbe(){
    const l = $('p4-sparkl'), pt = $('p4-sparkp');
    if (!l || !pt) return;
    const lo = Math.min(...serie), hi = Math.max(...serie), ec = hi - lo || 1;
    const pts = serie.map((v, i) => [4 + (112 * i) / (serie.length - 1), 22 - (18 * (v - lo)) / ec]);
    l.setAttribute('d', pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(''));
    const [x, y] = pts[pts.length - 1];
    pt.setAttribute('cx', x.toFixed(1)); pt.setAttribute('cy', y.toFixed(1));
  }

  function traces(){
    const e = boite('p4-eur'), u = boite('p4-usd'), m = dans(carte);
    // Le wallet occupe sa propre colonne : c'est lui, le point de jonction.
    // Les deux courbes y entrent, une seule en repart vers la banque.
    const w = boite('p4-wal');
    const cx = m.l + cible[0] * m.w / VBW, cy = m.t + cible[1] * m.h / VBH;
    // Empilé = le wallet n'est PAS à droite des cartes. Tester la
    // verticale était faux : en trois colonnes il est centré entre
    // les deux cartes, donc son haut passe sous le bas de la première.
    if (w.l < e.r - 2){
      // Empilé : tout descend. Sans cette branche, les tracés horizontaux
      // traversaient la carte en diagonale.
      const my = (e.b + w.t) / 2, lg = w.r - w.l;
      const x1 = w.l + lg * .3, x2 = w.l + lg * .7;
      trace('p4-l1', `M${e.x} ${e.b + 6}C${e.x} ${my} ${x1} ${my} ${x1} ${w.t - 8}`);
      trace('p4-l2', `M${u.x} ${u.b + 6}C${u.x} ${my} ${x2} ${my} ${x2} ${w.t - 8}`);
      const mz = (w.b + cy) / 2;
      trace('p4-l3', `M${w.x} ${w.b + 6}C${w.x} ${mz.toFixed(1)} ${cx.toFixed(1)} ${mz.toFixed(1)} ${cx.toFixed(1)} ${cy.toFixed(1)}`);
    } else {
      const vers = a => `M${a.r + 22} ${a.y}C${a.r + 54} ${a.y} ${w.l - 30} ${w.y} ${w.l - 6} ${w.y}`;
      trace('p4-l1', vers(e)); trace('p4-l2', vers(u));
      const d = Math.max(40, cx - w.r);
      trace('p4-l3', `M${w.r + 6} ${w.y}C${(w.r + d * .55).toFixed(1)} ${w.y} ${(cx - d * .45).toFixed(1)} ${cy.toFixed(1)} ${cx.toFixed(1)} ${cy.toFixed(1)}`);
    }
    const pm = bul.offsetParent.getBoundingClientRect(), mc = carte.getBoundingClientRect();
    const bx = mc.left - pm.left + cible[0] * mc.width / VBW;
    const by = mc.top - pm.top + cible[1] * mc.height / VBH;
    const aGauche = cible[0] / VBW > .5;
    bul.classList.toggle('gauche', aGauche);
    bul.style.left = (bx + (aGauche ? -14 : 14)).toFixed(1) + 'px';
    bul.style.top  = (by - 44).toFixed(1) + 'px';
  }
  new ResizeObserver(traces).observe(sc);
  traces(); document.fonts?.ready.then(traces);

  piloter(sc, async ok => {
    await tauxPret;                      // on n'affiche jamais avant d'avoir un taux
    if (!ok()) return;
    serie = ECARTS.slice(0, 6).map((_, i) => taux(i));
    courbe();
    while (ok()){
      const i = k4++ % PAYS.length, [iso, nom, eur, usd] = PAYS[i];
      const t = taux(i), dollars = enUSD(eur, usd), somme = enXOF(dollars, t);
      cible = CENT[iso]; traces();
      carte.querySelectorAll('.pays').forEach(q => q.classList.remove('ici'));
      bul.classList.remove('vu');
      ['p4-l1', 'p4-l2', 'p4-l3'].forEach(vide);
      $('p4-eur').classList.remove('act'); $('p4-usd').classList.remove('act');
      $('p4-eur').querySelector('b').textContent = us(eur) + ' €';
      $('p4-usd').querySelector('b').textContent = us(usd) + ' $';
      await att(850); if (!ok()) return;
      $('p4-eur').classList.add('act'); $('p4-usd').classList.add('act');
      await att(420); if (!ok()) return;
      await Promise.all([ passe('p4-l1', $('p4-j1'), us(eur) + ' €', 1350),
                          passe('p4-l2', $('p4-j2'), us(usd) + ' $', 1350) ]);
      if (!ok()) return;
      // Les deux paiements se rejoignent sur le solde, en dollars.
      await compte($('p4-wus'), 0, dollars, us, 700, ok); if (!ok()) return;
      // Le taux du virement s'affiche AVANT le dernier kilomètre.
      $('p4-txv').textContent = tx3(t);
      serie.push(t); serie.shift(); courbe();
      await att(320); if (!ok()) return;
      // Dernier kilomètre : la conversion se fait là, sur la banque locale.
      await passe('p4-l3', $('p4-j3'), g(somme) + ' F', 1400); if (!ok()) return;
      carte.querySelector('#p4-' + iso)?.classList.add('ici');
      pose($('p4-bfl'), nom); $('p4-bnm').textContent = 'Banque, ' + nom;
      $('p4-bmt').textContent = g(somme) + ' F';
      bul.classList.add('vu');
      await compte($('p4-tot'), tot, somme, x => g(x) + ' F', 850, ok);
      tot = somme;
      if (!ok()) return;
      await att(2300);
    }
  });
  }

  /* ── BLOC 5 · retrait depuis le mobile ──────────────────────────────
     Chaque tour est un vrai retrait : son propre montant, sa propre heure,
     sa propre ligne d'historique. La liste ne se réinitialise pas, elle
     s'empile - les anciennes lignes descendent et sortent par le bas, et
     quand la journée est finie, « Aujourd'hui » devient « Hier ». */
  {
  // dispo / attente / retrait : trois valeurs cohérentes entre elles, le
  // retrait ne dépasse jamais le disponible du tour.
  const TOURS = [
    { dispo: 2480, attente: 320, retrait: 1000 },
    { dispo: 1960, attente: 540, retrait:  640 },
    { dispo: 3150, attente: 275, retrait: 1480 },
    { dispo:  870, attente: 190, retrait:  325 },
    { dispo: 2240, attente: 610, retrait:  920 },
  ];
  const MAXI = 5;                    // lignes gardées à l'écran
  const DEBUT = 9 * 60 + 12, FIN = 18 * 60, PAS = 83;
  const liste = $('p5-list');
  // On retire la ligne du jour écrite dans le HTML : elle y est pour l'état
  // sans script, la boucle repart d'un historique nu et le remplit.
  const graine = liste.innerHTML.replace(/<div class="p5-li">[\s\S]*?<\/div>\s*(?=<div class="p5-li">)/, '');
  let k5 = 0, minutes = DEBUT, amorce = false, attente = TOURS[0].attente;

  const hhmm = m => String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0');

  // Le rond de pression se cale sur son offsetParent (l'écran), pas sur la
  // scène : sinon il atterrit à côté du téléphone.
  function tape(el){
    const t = $('p5-tap'), a = el.getBoundingClientRect(), b = t.offsetParent.getBoundingClientRect();
    t.style.left = (a.left - b.left + a.width / 2) + 'px';
    t.style.top  = (a.top - b.top + a.height / 2) + 'px';
    t.classList.remove('ap'); void t.offsetWidth; t.classList.add('ap');
  }

  /* Le nombre, la légende et la barre segmentée décrivent le MÊME solde :
     ils doivent bouger ensemble, sinon la carte se contredit pendant le
     décompte. D'où cette boucle locale plutôt que compte(). */
  async function majSolde(de, vers, ms, ok){
    const n = Math.max(1, Math.round(ms / 30));
    for (let i = 1; i <= n && ok(); i++){
      const v = de + (vers - de) * (1 - (1 - i / n) ** 3), total = v + attente;
      $('p5-dis').textContent = us(v);
      $('p5-ld').textContent = us(v) + ' USD';
      $('p5-la').textContent = us(attente) + ' USD';
      $('p5-bd').style.width = (v / total * 100).toFixed(1) + '%';
      $('p5-ba').style.width = (attente / total * 100).toFixed(1) + '%';
      await att(30);
    }
  }

  // « En attente » : le retrait est parti, encore libellé en dollars.
  // « Crédité » : la banque locale a reçu, le montant passe en francs CFA.
  const ligne = (usd, quand) => `<div class="p5-li neuf" data-usd="${usd}">` +
    `<span class="p5-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span>` +
    `<span><span class="p5-am num" id="p5-mt">${us(usd)} USD</span><br>` +
    `<span class="p5-dt">${quand}</span></span>` +
    `<span class="pil pil--at" id="p5-pil">En attente</span></div>`;

  function ajouter(usd){
    liste.querySelectorAll('.p5-li').forEach(r => {
      r.classList.remove('neuf');
      // Le visiteur a pu quitter le bloc en plein virement : une ligne
      // restée « En attente » se régularise ici, au lieu de rester figée.
      const p = r.querySelector('.pil'), m = r.querySelector('.p5-am');
      if (p && p.textContent === 'En attente' && r.dataset.usd){
        p.textContent = 'Crédité'; p.className = 'pil pil--ok';
        if (m) m.textContent = g(Math.round(Number(r.dataset.usd) * TAUX.valeur)) + ' F';
      }
    });
    liste.querySelectorAll('#p5-mt, #p5-pil').forEach(e => e.removeAttribute('id'));
    minutes += PAS;
    if (minutes > FIN){               // la journée est passée : on redate
      minutes = DEBUT;
      liste.querySelectorAll('.p5-dt').forEach(e => {
        e.textContent = e.textContent.replace("Aujourd'hui", 'Hier');
      });
    }
    liste.insertAdjacentHTML('afterbegin', ligne(usd, "Aujourd'hui, " + hhmm(minutes)));
    [...liste.querySelectorAll('.p5-li')].slice(MAXI).forEach(e => e.remove());
  }

  // La saisie épelle le vrai montant, chiffre après chiffre.
  const frappe = m => {
    const ent = String(Math.round(m));
    const pas = [...ent].map((_, i) => g(Number(ent.slice(0, i + 1))));
    pas.push(g(m) + ',0', us(m));
    return pas;
  };

  piloter($('p5-sc'), async ok => {
    await tauxPret; if (!ok()) return;
    while (ok()){
      const t = TOURS[k5++ % TOURS.length];
      attente = t.attente;
      if (!amorce){ liste.innerHTML = graine; amorce = true; }
      await majSolde(t.dispo, t.dispo, 1, ok);   // nombre, légende et barre d'un coup
      $('p5-sai').textContent = '0,00';
      $('p5-dsp').textContent = us(t.dispo) + ' USD';
      $('p5-sh').classList.remove('vu');
      await att(1200); if (!ok()) return;
      tape($('p5-go')); $('p5-go').classList.add('ap');
      await att(220); $('p5-go').classList.remove('ap'); if (!ok()) return;
      $('p5-sh').classList.add('vu'); await att(620); if (!ok()) return;
      for (const v of frappe(t.retrait)){
        if (!ok()) return; $('p5-sai').textContent = v; await att(165);
      }
      await att(500); if (!ok()) return;
      tape($('p5-sh').querySelector('.p5-cf')); await att(420); if (!ok()) return;
      $('p5-sh').classList.remove('vu'); await att(420); if (!ok()) return;
      ajouter(t.retrait);
      majSolde(t.dispo, t.dispo - t.retrait, 900, ok);
      const crediter = () => {
        const p = $('p5-pil'), m = $('p5-mt');
        if (p){ p.textContent = 'Crédité'; p.className = 'pil pil--ok'; }
        if (m) m.textContent = g(Math.round(t.retrait * TAUX.valeur)) + ' F';
      };
      await att(2400); if (!ok()) return; crediter();
      await att(3200);
    }
  });
  }


  /* ── BLOC 6 · la période change, le graphique ET le PDF suivent ─────
     Le document n'est pas une image figée : il relit la même période et la
     même devise que le tableau, sinon il raconterait autre chose. */
  {
  const PER = [
    { n: '7 jours',   b: 7,  enc: 1142.00,  rem: 45.00,  com: 35.86,   str: 37.00,
      nb: 9, prec: 1038.00, num: 'XP-2026-12-0051',
      per: 'Du 19 au 25 décembre 2026', tit: 'Sur ces 7 jours, vous gardez',
      cmp: 'que la semaine précédente', cum: 'Encaissé depuis le début de la semaine',
      lab: 'cette semaine', labPrec: 'semaine passée',
      ax: ['19', '20', '21', '22', '23', '24', '25'] },
    { n: '30 jours',  b: 30, enc: 4860.00,  rem: 90.00,  com: 147.70,  str: 152.34,
      nb: 38, prec: 4263.00, num: 'XP-2026-11-0042',
      per: 'Du 1er au 30 novembre 2026', tit: 'En novembre, vous gardez',
      cmp: "qu'en octobre", cum: 'Encaissé depuis le début du mois',
      lab: 'novembre', labPrec: 'octobre',
      ax: ['1', , , , '5', , , , , '10', , , , , '15', , , , , '20', , , , , '25', , , , , '30'] },
    { n: 'Trimestre', b: 13, enc: 13920.00, rem: 240.00, com: 414.50,  str: 427.60,
      nb: 104, prec: 12180.00, num: 'XP-2026-T4-0012',
      per: 'Du 1er octobre au 31 décembre 2026', tit: 'Au 4e trimestre, vous gardez',
      cmp: "qu'au trimestre précédent",
      cum: 'Encaissé depuis le début du trimestre',
      lab: 'T4 2026', labPrec: 'T3 2026',
      ax: ['S1', , , 'S4', , , 'S7', , , 'S10', , , 'S13'] },
    { n: 'Année',     b: 12, enc: 52640.00, rem: 910.00, com: 1535.00, str: 1583.40,
      nb: 392, prec: 41300.00, num: 'XP-2026-A-0004',
      per: 'Du 1er janvier au 31 décembre 2026', tit: 'En 2026, vous gardez',
      cmp: "qu'en 2025", cum: "Encaissé depuis le début de l'année",
      lab: '2026', labPrec: '2025',
      ax: ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'] }
  ];
  const NS = 'http://www.w3.org/2000/svg';
  const svgEl = $('p6-svg'), perB = [...$('p6-per').children], devB = [...$('p6-dev').children];
  const serie = n => { let s = (n * 97 + 13) % 2147483647; return [...Array(n)].map(() => (s = s * 16807 % 2147483647) / 2147483647 * .72 + .28); };
  function dessine(p){
    svgEl.querySelectorAll('rect, text').forEach(e => e.remove());
    const v = serie(p.b), max = Math.max(...v), pas = 640 / p.b, w = Math.max(6, pas * .64);
    v.forEach((x, i) => {
      const h = (x / max) * 118, r = document.createElementNS(NS, 'rect');
      r.setAttribute('class', 'bar' + (x === max ? ' top' : ''));
      r.setAttribute('x', (i * pas + (pas - w) / 2).toFixed(1));
      r.setAttribute('width', w.toFixed(1)); r.setAttribute('rx', '2');
      r.setAttribute('y', '134'); r.setAttribute('height', '0');
      svgEl.appendChild(r);
      requestAnimationFrame(() => { r.setAttribute('y', (134 - h).toFixed(1)); r.setAttribute('height', h.toFixed(1)); });
      const lab = p.ax[i];
      if (lab){ const t = document.createElementNS(NS, 'text');
        t.setAttribute('class', 'ax'); t.setAttribute('x', (i * pas + pas / 2).toFixed(1));
        t.setAttribute('y', '152'); t.textContent = lab; svgEl.appendChild(t); }
    });
  }
  /* ── le document ─────────────────────────────────────────────────
     Ce n'est plus une vignette décorative : c'est le haut du rapport
     tel qu'il sort en PDF, recomposé à la taille de la colonne. Il doit
     donc dire exactement la période et la devise choisies dans le
     tableau — en-tête, phrase, barre, légende et courbe comprises. */
  const MOT = { USD: 'dollar', EUR: 'euro' };

  /* courbe cumulée de la période, avec le même tracé pour la période
     précédente, mis à l'échelle de son total. 586 x 158 dans un
     viewBox de 682 x 196 : la marge droite porte les deux étiquettes. */
  function courbe(p, enc, prec){
    const v = serie(p.b), tot = v.reduce((a, b) => a + b, 0);
    let c = 0; const cum = v.map(x => (c += x) / tot);
    const n = cum.length;
    const X = i => i / (n - 1) * 586, Y = u => 172 - u * 158;
    const ligne = f => cum.map((u, i) => X(i).toFixed(1) + ' ' + Y(u * f).toFixed(1)).join('L');
    const f2 = prec / enc, d1 = 'M' + ligne(1), d2 = 'M' + ligne(f2);
    const yA = Y(1), yB = Y(f2);
    let g6 = '';
    for (let k = 0; k < 6; k++){ const y = (172 - k * 31.6).toFixed(1);
      g6 += `<line x1="0" x2="586" y1="${y}" y2="${y}" stroke="#0f1115" stroke-opacity="${k ? 0.09 : 0.45}" stroke-width=".8"/>`; }
    const axe = p.ax.map((l, i) => l
      ? `<text x="${X(i).toFixed(1)}" y="191" text-anchor="${i ? 'middle' : 'start'}" font-size="15" fill="#5b6270">${l}</text>`
      : '').join('');
    return `<svg viewBox="0 0 700 196" width="100%" aria-hidden="true">`
      + `<defs><linearGradient id="p6-rg" x2="0" y2="1">`
      + `<stop stop-color="#bb875e" stop-opacity=".26"/><stop offset="1" stop-color="#bb875e" stop-opacity="0"/>`
      + `</linearGradient></defs>${g6}`
      + `<path d="${d1}L586.0 172L0 172z" fill="url(#p6-rg)"/>`
      + `<path d="${d2}" fill="none" stroke="#0f1115" stroke-opacity=".38" stroke-width="1.3" stroke-dasharray="3 3.5"/>`
      + `<path d="${d1}" fill="none" stroke="#bb875e" stroke-width="2.6" stroke-linejoin="round"/>`
      + `<circle cx="586.0" cy="${yA.toFixed(1)}" r="6" fill="#bb875e" stroke="#fff" stroke-width="2.5"/>`
      + `<text x="590" y="${(yA + 2).toFixed(1)}" font-size="19" font-weight="600">${us(enc)}</text>`
      + `<text x="590" y="${(yA + 20).toFixed(1)}" font-size="14" fill="#5b6270">${p.lab}</text>`
      + `<text x="590" y="${(yB + 38).toFixed(1)}" font-size="19" fill="#5b6270">${us(prec)}</text>`
      + `<text x="590" y="${(yB + 56).toFixed(1)}" font-size="14" fill="#5b6270">${p.labPrec}</text>`
      + `${axe}</svg>`;
  }

  function chiffres(p, dev){
    const t = dev === 'EUR' ? .92 : 1, c = x => Math.round(x * t * 100) / 100;
    const enc = c(p.enc), rem = c(p.rem), com = c(p.com), str = c(p.str);
    const fr = Math.round((com + str) * 100) / 100, net = Math.round((enc - rem - fr) * 100) / 100;
    const d = '<i> ' + dev + '</i>';
    $('p6-k1').innerHTML = us(enc) + d; $('p6-k4').innerHTML = us(rem) + d;
    $('p6-k2').innerHTML = us(fr) + d;  $('p6-k3').innerHTML = us(net) + d;

    // le document reprend exactement les mêmes chiffres et la même devise
    const prec = c(p.prec), pct = x => (x / enc * 100).toFixed(1).replace('.', ',') + ' %';
    $('p6-rnum').textContent = 'Rapport ' + p.num;
    $('p6-rper').textContent = p.per + ', en ' + dev;
    $('p6-rtit').textContent = p.tit;
    $('p6-rnet').textContent = us(net);
    $('p6-rdev').textContent = dev;
    $('p6-rph').textContent = `Vos ${p.nb} paiements ont rapporté ${us(enc)} ${dev}, `
      + `soit ${Math.round((enc - prec) / prec * 100)} % de plus ${p.cmp}. `
      + `Sur chaque ${MOT[dev]} encaissé, ${Math.round(net / enc * 100)} centimes vous reviennent.`;
    const POSTES = [['Vous gardez', net, '#bb875e'], ['Frais de paiement', str, '#d2ae93'],
                    ['Commission Xepay', com, '#e4cfbf'], ['Remboursements', rem, '#0f1115']];
    $('p6-rbar').innerHTML = POSTES.map(([, v, k]) => `<i style="flex:${v} 0 0;background:${k}"></i>`).join('');
    $('p6-rleg').innerHTML = POSTES.map(([n, v, k]) =>
      `<div><span><i style="background:${k}"></i>${n}</span><b>${us(v)}</b><em>${pct(v)}</em></div>`).join('');
    $('p6-rcum').innerHTML = `${p.cum} <span>cumul, en ${dev}</span>`;
    $('p6-rsvg').innerHTML = courbe(p, enc, prec);
  }
  let k6 = 0;
  piloter($('p6-sc'), async ok => {
    while (ok()){
      const i = k6 % PER.length, dev = k6 % 8 < 4 ? 'USD' : 'EUR'; k6++;
      $('p6-doc').classList.remove('vu');
      perB.forEach((b, k) => b.classList.toggle('on', k === i));
      devB.forEach(b => b.classList.toggle('on', b.textContent === dev));
      dessine(PER[i]); chiffres(PER[i], dev);
      await att(1500); if (!ok()) return;
      $('p6-doc').classList.add('vu');
      await att(3100);
    }
  });
  }

  return () => { arrets.forEach((f) => f()); arrets.length = 0; };
}
