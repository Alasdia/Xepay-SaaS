/* Étoffe de cuivre animée pour la hero de Xepay. WebGL2, sans dépendance.
   Usage : const arreter = monterEtoffe(hero, blocTexte);
   hero      : la section (position:relative; overflow:hidden; isolation:isolate)
   blocTexte : l'élément qui contient titre, sous-titre et boutons (l'étoffe pâlit derrière)
   arreter() : à appeler quand la vue est quittée. */
const VS = `#version 300 es
precision highp float;
layout(location=0) in vec2 g;
uniform float T,A,K; uniform vec2 M;
out vec2 q; out vec3 n,p;
// ligne centrale : du bas à gauche vers le haut à droite
vec2 C(float s){
  float large=smoothstep(.7,1.6,A);
  float y=mix(-.12+.55*s,-.14+.60*s+.10*sin(s*2.6),large);
  return vec2(s*A,y+.035*sin(s*3.-T*.5+K*1.7)-K*.03);}
vec3 S(float u,float v){
  float s=(2.*u-1.)*1.7, large=smoothstep(.7,1.6,A);
  vec2 c0=C(s),d=normalize(C(s+.01)-c0),N=vec2(-d.y,d.x);
  float w=mix(.26,.34,large)+.02*sin(s*4.-T*.45+K);
  float th=s*1.3+.55*sin(s*2.6-T*.42+K*1.3)+K*.55+.25;
  float pli=(.036*sin(v*5.5+s*7.-T*.75+K*2.)+.006*sin(v*12.+s*9.-T*.6))*min(1.,w/.24);
  float c=v*w;
  vec3 r=vec3(c0,0.)+vec3(N*cos(th)*c,sin(th)*c*1.25);
  r.xy-=N*pli*sin(th)*1.25; r.z+=pli*cos(th)*1.6-K*.12;
  r.xy+=M*.02*(1.+r.z);
  return r;}
void main(){
  float e=.004; vec3 P=S(g.x,g.y);
  n=cross(S(g.x+e,g.y)-P,S(g.x,g.y+e*2.)-P); p=P; q=g;
  float z=3.2-P.z;
  gl_Position=vec4(P.x*3.2/A,P.y*3.2,(z-3.2)*.4*z,z);
}`;
const FS = `#version 300 es
precision highp float;
in vec2 q; in vec3 n,p; uniform float T,K,A; uniform vec2 H; out vec4 o;
vec3 pal(float t){
  // Les cinq teintes sont désormais les cuivres RÉELS du projet, et non
  // des valeurs relevées sur une photo d'écran :
  //   a #fff7e6 --gold-wash   b #f59e0b --gold   c #b45309 --gold-deep
  //   d #7c3907 (fond des maquettes)  e #3b1607 (ombres portées)
  // b et c sont les deux variables demandées ; a, d et e prolongent la
  // même rampe vers le clair et vers le sombre, en restant des couleurs
  // que le site emploie déjà ailleurs.
  vec3 a=vec3(1.,.969,.902),b=vec3(.961,.620,.043),c=vec3(.706,.325,.035),d=vec3(.486,.224,.027),e=vec3(.231,.086,.027);
  t=clamp(t,0.,1.)*4.;
  return t<1.?mix(a,b,t):t<2.?mix(b,c,t-1.):t<3.?mix(c,d,t-2.):mix(d,e,t-3.);}
void main(){
  vec3 N=normalize(n); if(N.z<0.)N=-N;
  vec3 L=normalize(vec3(-.45,.8,.75)),V=vec3(0,0,1);
  float dif=max(dot(N,L),0.), rim=pow(1.-N.z,2.2);
  float ton=.40+.24*q.y+.20*sin(q.x*10.+q.y*1.6+K*1.9-T*.35)-.42*(dif-.55)+(K<.5?.0:K<1.5?-.20:.24);
  vec3 c=pal(ton);
  // fils tissés, estompés quand ils deviennent plus fins qu'un pixel
  float f=q.y*95.+.6*sin(q.x*40.), w=fwidth(f), fil=.5+.5*cos(f*6.2832);
  c*=1.+(fil-.5)*.20*(1.-smoothstep(.25,.7,w));
  float f2=q.y*17., fil2=.5+.5*cos(f2*6.2832+sin(q.x*9.)*2.);
  c*=1.+(fil2-.5)*.07*(1.-smoothstep(.25,.7,fwidth(f2)));
  // lustre de soie
  float sp=pow(max(dot(N,normalize(L+V)),0.),26.);
  c+=vec3(1.,.86,.66)*sp*.34;
  c=mix(c,vec3(1.,.83,.60),rim*.38);
  // l'étoffe pâlit derrière les textes
  vec2 e=vec2(p.x/A/H.x,(p.y-H.y)/.72); float m=1.-smoothstep(.62,1.35,length(e*e));
  c=mix(c,vec3(1.,.969,.902),m*.6);
  c=mix(c,vec3(1.,1.,1.),m*.86);
  o=vec4(c,1.);
}`;

export function monterEtoffe(hero, blocTexte) {
  const cv = document.createElement('canvas');
  cv.setAttribute('aria-hidden', 'true');
  cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;z-index:-1;display:block;pointer-events:none;-webkit-mask-image:linear-gradient(#000 76%,transparent);mask-image:linear-gradient(#000 76%,transparent)';
  const gl = cv.getContext('webgl2', { antialias: true, alpha: true });
  if (!gl) return () => {};            // sans WebGL2 : la hero reste comme avant

  const pr = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src); gl.compileShader(sh);
    // Sans ce contrôle, une erreur de compilation ne remonte que comme un
    // échec de link, dont le journal est souvent vide : on verrait la hero
    // sans étoffe et sans la moindre indication de la cause.
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      console.error('etoffe : shader refusé\n' + gl.getShaderInfoLog(sh));
      return () => {};
    }
    gl.attachShader(pr, sh);
  }
  gl.linkProgram(pr);
  if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) { console.error('etoffe', gl.getProgramInfoLog(pr)); return () => {}; }
  gl.useProgram(pr);
  hero.prepend(cv);

  const X = 480, Y = 64, pts = [], ix = [];
  for (let j = 0; j <= Y; j++) for (let i = 0; i <= X; i++) pts.push(i / X, j / Y * 2 - 1);
  for (let j = 0; j < Y; j++) for (let i = 0; i < X; i++) { const a = j * (X + 1) + i, b = a + X + 1; ix.push(a, a + 1, b, b, a + 1, b + 1); }
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(pts), gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(ix), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  gl.enable(gl.DEPTH_TEST);

  const U = n => gl.getUniformLocation(pr, n), uT = U('T'), uA = U('A'), uK = U('K'), uM = U('M'), uH = U('H');
  const calme = matchMedia('(prefers-reduced-motion: reduce)');
  let mx = 0, my = 0, cx = 0, cy = 0, H = [.7, 0], vu = true, fini = false, raf = 0, t = 6, der = 0;

  const dessine = () => {
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform1f(uT, t); gl.uniform1f(uA, cv.width / cv.height);
    gl.uniform2f(uM, cx, cy); gl.uniform2f(uH, ...H);
    for (const k of [2, 1, 0]) {       // trois couches, de l'arrière vers l'avant
      gl.clear(gl.DEPTH_BUFFER_BIT); gl.uniform1f(uK, k);
      gl.drawElements(gl.TRIANGLES, ix.length, gl.UNSIGNED_SHORT, 0);
    }
  };
  const lance = () => { if (!raf && vu && !fini && !calme.matches) raf = requestAnimationFrame(boucle); };
  const boucle = n => {
    raf = 0; t += Math.min(.05, (n - der) / 1000); der = n;
    cx += (mx - cx) * .04; cy += (my - cy) * .04;
    dessine(); lance();
  };
  const taille = () => {
    if (fini) return;
    const r = Math.min(devicePixelRatio || 1, 2), h = hero.getBoundingClientRect(), b = blocTexte.getBoundingClientRect();
    if (!h.width || !h.height) return;
    cv.width = h.width * r; cv.height = h.height * r;
    gl.viewport(0, 0, cv.width, cv.height);
    const y = v => 1 - 2 * (v - h.top) / h.height;
    H = [b.width / h.width + .12, (y(b.top) + y(b.bottom)) / 2];
    dessine();
  };
  const souris = e => { mx = e.clientX / innerWidth * 2 - 1; my = 1 - e.clientY / innerHeight * 2; };

  const ro = new ResizeObserver(taille); ro.observe(hero); ro.observe(blocTexte);
  const io = new IntersectionObserver(e => { vu = e[e.length - 1].isIntersecting; lance(); }); io.observe(hero);
  calme.addEventListener('change', lance);
  hero.addEventListener('pointermove', souris);

  return () => {
    fini = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect();
    calme.removeEventListener('change', lance); hero.removeEventListener('pointermove', souris);
    gl.getExtension('WEBGL_lose_context')?.loseContext(); cv.remove();
  };
}