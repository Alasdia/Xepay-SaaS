// Pluie « Xepay Finance » dans les marges gauche et droite des pages
// marketing (maquettes/pluie/index.html, maquettes/pluie/pluie-xepay.js)
// - remplace les points reliés (mountGutterBg, marketing/globe-bg.js),
// retirés. Porté à l'identique : même rendu (symbole/nom/mot/texte
// entier en dégradé de doré), même physique de chute (frein anti-
// collision, dérive sinusoïdale, répulsion au passage de la souris,
// élan au défilement), même pause sous prefers-reduced-motion (une
// seule image fixe) et même absence sous 900px de large.
//
// Deux chiffres recalés sur le vrai gabarit du site plutôt que celui
// de la maquette autonome (demande explicite : "sans changer l'effet",
// donc uniquement la géométrie, jamais le rendu ni la physique) :
// - la largeur de contenu de référence (920 dans la maquette, calibrée
//   sur son <main> de 760px) devient 1240, le même chiffre que
//   .page-gutter-bg dans marketing.css (calc(50% - 620px)) ;
// - le plancher de 80px de la maquette est retiré : à 1280px la marge
//   réelle du site ne fait que 20px, et un plancher de 80 ferait
//   déborder la pluie de 60px sur le contenu. .page-gutter-bg n'a
//   jamais eu ce plancher non plus.
export function lancerPluie() {

  const SYM=new Path2D("M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"); // tracé du symbole Xepay, cadre 21 22 583 775
  const TONS=["#9e5419","#b8692f","#cd8a56"],calme=matchMedia("(prefers-reduced-motion: reduce)"),dpr=Math.min(devicePixelRatio||1,2);
  const h=(a,b)=>a+Math.random()*(b-a);let cotes=[],raf=0,avant=0,elan=0,scrollY0=scrollY,souris={x:-999,y:-999},fini=false;

  // Chaque goutte est dessinée une seule fois, puis seulement déplacée : léger pour la machine.
  function image(type,taille,ton,flou){
    const c=document.createElement("canvas"),g=c.getContext("2d"),police=`600 ${taille}px "DM Sans",system-ui,sans-serif`,sym=type!=="mot",hs=taille*(type==="sym"?1.9:1.12),ls=hs*583/775;
    g.font=police;const txt=type==="sym"?"":type==="mot"?"Finance":type==="nom"?"Xepay":"Xepay Finance",m=6+flou*3,lt=txt?g.measureText(txt).width:0,L=(sym?ls:0)+(sym&&txt?taille*.28:0)+lt+m*2,H=Math.max(hs,taille*1.3)+m*2;
    c.width=Math.ceil(L*dpr);c.height=Math.ceil(H*dpr);g.scale(dpr,dpr);if(flou)g.filter=`blur(${flou}px)`;g.fillStyle=ton;
    if(sym){g.save();g.translate(m,(H-hs)/2);g.scale(hs/775,hs/775);g.translate(-21,-22);g.fill(SYM,"evenodd");g.restore()}
    if(txt){g.font=police;g.textBaseline="middle";g.fillText(txt,m+(sym?ls+taille*.28:0),H/2)}
    return{c,L,H}
  }
  function goutte(cote,place){
    const z=Math.random(),large=cote.l,tirage=Math.random(),type=tirage<.34?"sym":tirage<.56?"nom":tirage<.7?"mot":"tout",max=type==="tout"?large/9.2:type==="sym"?30:large/4.6;
    const taille=Math.min(max,10+z*13)*.5,im=image(type,taille,TONS[Math.random()*3|0],z>.88?1.6:0);
    const derive=h(4,Math.min(16,large*.08)),demi=Math.min(im.L/2+derive,large/2); // le mot entier reste dans la marge
    return{im,z,x:h(demi,Math.max(demi,large-demi*.8)),y:place===undefined?-im.L*.6-h(0,60):place,v:20+z*30,frein:1,a:h(-.45,.45),amp:h(.10,.32),rythme:h(.35,.9),ph:h(0,6.28),derive,px:0,o:z>.88?.30:.20+z*.42}
  }
  function preparer(){
    cotes.forEach(c=>c.el.remove());cotes=[];const libre=(innerWidth-1240)/2;if(innerWidth<900)return;
    const l=Math.min(250,Math.max(0,libre)),H=innerHeight;
    for(const s of["left","right"]){
      const el=document.createElement("canvas"),bord=s==="left"?"to right":"to left";el.setAttribute("aria-hidden","true");el.className="xp-pluie";
      el.style.cssText=`position:fixed;top:0;${s}:0;width:${l}px;height:${H}px;z-index:0;pointer-events:none;-webkit-mask-image:linear-gradient(${bord},#000 55%,transparent);mask-image:linear-gradient(${bord},#000 55%,transparent)`;
      el.width=l*dpr;el.height=H*dpr;document.body.prepend(el);const c={el,g:el.getContext("2d"),l,h:H,x0:s==="left"?0:innerWidth-l};c.g.scale(dpr,dpr);
      c.d=(n=>Array.from({length:n},(_,i)=>goutte(c,(i+h(.2,.8))/n*H)))(Math.round(H/Math.max(34,58-l*.1)));cotes.push(c)
    }
  }
  function dessiner(t,dt){
    for(const c of cotes){const g=c.g;g.clearRect(0,0,c.l,c.h);
      c.d.forEach((d,i)=>{
        // une goutte ralentit quand elle en rattrape une autre : pas de mots superposés
        const gene=c.d.some(e=>e!==d&&e.y>=d.y&&e.y-d.y<38&&Math.abs(e.x-d.x)<(e.im.L+d.im.L)*.46);d.frein+=((gene?.25:1)-d.frein)*Math.min(1,dt*4);
        d.y+=(d.v*d.frein+elan*.6)*dt;const x=d.x+Math.sin(t*d.rythme*.7+d.ph)*d.derive,dx=c.x0+x+d.px-souris.x,dy=d.y-souris.y,dist=Math.hypot(dx,dy);
        d.px+=((dist<110?Math.sign(dx||1)*(110-dist)*.7:0)-d.px)*Math.min(1,dt*5); // la souris écarte les gouttes
        if(d.y-d.im.L>c.h){c.d[i]=goutte(c,false);return}if(d.y<-d.im.L*2)d.y=-d.im.L;
        const bord=Math.max(0,Math.min(1,d.y/90+.2,(c.h-d.y)/130));g.save();g.globalAlpha=d.o*bord;g.translate(x+d.px,d.y);g.rotate(d.a+Math.sin(t*d.rythme+d.ph)*d.amp);g.drawImage(d.im.c,-d.im.L/2,-d.im.H/2,d.im.L,d.im.H);g.restore()
      })}
  }
  function boucle(ms){const t=ms/1000,dt=Math.min(.05,t-avant||.016);avant=t;elan*=Math.pow(.04,dt);dessiner(t,dt);raf=requestAnimationFrame(boucle)}
  function etat(){cancelAnimationFrame(raf);if(fini||!cotes.length)return;if(calme.matches)dessiner(1,0);else if(!document.hidden)raf=requestAnimationFrame(boucle)}
  const surScroll=()=>{const d=scrollY-scrollY0;scrollY0=scrollY;elan=Math.max(-60,Math.min(260,elan+d*1.2))},surSouris=e=>{souris={x:e.clientX,y:e.clientY}};
  let attente=0;const surTaille=()=>{clearTimeout(attente);attente=setTimeout(()=>{preparer();etat()},200)};
  addEventListener("scroll",surScroll,{passive:true});addEventListener("pointermove",surSouris,{passive:true});addEventListener("resize",surTaille);document.addEventListener("visibilitychange",etat);calme.addEventListener("change",etat);
  (document.fonts?document.fonts.load('600 16px "DM Sans"').catch(()=>{}):Promise.resolve()).then(()=>{if(!fini){preparer();etat()}});
  return()=>{fini=true;cancelAnimationFrame(raf);clearTimeout(attente);cotes.forEach(c=>c.el.remove());cotes=[];removeEventListener("scroll",surScroll);removeEventListener("pointermove",surSouris);removeEventListener("resize",surTaille);document.removeEventListener("visibilitychange",etat);calme.removeEventListener("change",etat)};
}
