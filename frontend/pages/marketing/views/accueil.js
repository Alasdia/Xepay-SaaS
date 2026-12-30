import { mountGlobe } from "/marketing/globe.js";
import { mountArchitecture, mountTrajetTheme } from "/marketing/architecture.js";
import { mountSimulateur } from "/marketing/simulateur.js";
import { mountConfiance } from "/marketing/confiance.js";
import { mountDevises } from "/marketing/devises.js";
import { mountPayments } from "/marketing/payments.js";
import { mountTransactions } from "/marketing/transactions.js";
import { mountCta, ctaSectionHtml } from "/marketing/cta.js";

export const title = "Xepay — Paiements fintech, de l'Afrique de l'Ouest au monde";

export function render() {
  return `
<!-- ─── HERO ─── -->
<section class="hero">
  <div class="hero-inner">
    <!-- TEXT -->
    <div class="hero-text reveal">
      <div class="hero-eyebrow">Pour les entrepreneurs d'Afrique de l'Ouest</div>
      <h1>
        Faites-vous payer par le monde entier.<br>
        Retirez en <mark>francs CFA</mark>.
      </h1>
      <p class="hero-desc">
        Encaissez vos clients par carte, en euros ou en dollars, où
        qu'ils soient — grâce à un compte Stripe Connect adossé à une
        société américaine que Xepay forme pour vous. Puis retirez vers
        votre banque locale, dans les huit pays de l'UEMOA, quand vous
        le décidez.
      </p>
      <div class="hero-actions">
        <a href="/signup" class="btn-primary">Ouvrir mon compte</a>
        <a href="/fonctionnalite" class="btn-ghost">▷ Voir comment ça marche</a>
      </div>
      <div class="hero-stats">

        <div class="hero-stat">
          <div class="label">Encaissement par carte en EUR et USD</div>
        </div>

        <div class="hero-stat">
          <div class="label">Retrait vers les 8 pays de l'UEMOA</div>
        </div>

        <div class="hero-stat">
          <div class="label">Aucun abonnement</div>
        </div>

      </div>
    </div>

  </div>
</section>

<!-- ─── PRODUITS (maquettes/produits/index.html, intégré à l'identique) ─── -->
<section class="xpr" id="xpr"><header><p class="e">Une seule plateforme</p><h2>Encaissez, suivez, retirez.</h2><p>Tout ce qu'il faut pour être payé et recevoir votre argent sur votre banque locale, au même endroit.</p></header><ul><li><a class="xpr-card xpr-k0" style="--i:0" href="/fonctionnalite#solde-retraits"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M15.5 12.5h5.5M3 9.5h18"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">Compte USD</span><span class="xpr-d">Votre solde en dollars, toujours sous les yeux.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w" style="left:42px;top:14px;width:416px;height:660px"><span class="bar"><svg viewBox="21 22 583 775" aria-hidden="true"><path fill-rule="evenodd" d="M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"/></svg><b>xepay</b><i>Rechercher</i></span><span class="nav"><span class=""><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11l9-7 9 7v9h-6v-6H9v6H3z"/></svg>Accueil</span><span class="on"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M15.5 12.5h5.5M3 9.5h18"/></svg>Solde</span><span class=""><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M2.5 9.5h19M6 15h4"/></svg>Transactions</span><span class=""><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>Liens</span><span class=""><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h8l5 5v13H6zM14 3v5h5M9 13h7M9 17h5"/></svg>Factures</span><span class=""><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 4.5l-3 15"/></svg>API</span></span><span class="main"><span class="xpr-l"><span data-t="h4">Solde</span><u class="bt sm">Retirer</u></span><span class="tl"><span><small>Disponible</small><b class="n"><s id="xpr-so">12 480,00</s></b></span><span><small>Verrouillé</small><b class="n">860,00</b></span></span><svg class="gr" viewBox="0 0 280 84" preserveAspectRatio="none"><path d="M0 70C30 66 40 50 66 54S110 62 132 40S176 46 200 26S250 24 280 8V84H0Z" fill="#cd8a5633"/><path d="M0 70C30 66 40 50 66 54S110 62 132 40S176 46 200 26S250 24 280 8" stroke="#9e5419" stroke-width="2.6"/></svg><small class="hd">Derniers mouvements</small><span class="new"><span class="row"><span>Léa Martin</span><b>+ 640,00</b><span class="q">Visa 4242</span><em>Payé</em></span></span><span class="row"><span>Sam Diallo</span><b>+ 120,00</b><span class="q">Mastercard</span><em>Payé</em></span><span class="row"><span>Omar Ba</span><b>+ 86,00</b><span class="q">Cash App</span><em>Payé</em></span><span class="row"><span>Inès Roy</span><b>+ 340,00</b><span class="q">Visa 1881</span><em>Payé</em></span><span class="row"><span>Tom Berg</span><b>+ 45,00</b><span class="q">Apple Pay</span><em>Payé</em></span></span></span>
<span class="ph" style="left:12px;top:232px"><span class="ec"><span class="xpr-l"><b class="mq"><svg viewBox="21 22 583 775" aria-hidden="true"><path fill-rule="evenodd" d="M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"/></svg>Compte USD</b></span><small>Disponible</small><b class="n big">12 480,00</b></span></span></span></span></a></li><li><a class="xpr-card xpr-k1" style="--i:1" href="/fonctionnalite#paiement-en-ligne"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M2.5 9.5h19M6 15h4"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">Encaissements</span><span class="xpr-d">Vos clients paient par carte, en euros ou en dollars.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w ck" style="left:22px;top:20px;width:432px;height:660px"><span class="l"><span class="ko"><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M20 4C9 10 6 22 9 34h22c3-12 0-24-11-30z"/><path d="M12 19h16M10.5 26.5h19" class="z"/></svg></span><b class="nm">Atelier Koura</b><small class="pa">Total à payer</small><b class="n big">86,00 <i>USD</i></b><span class="it"><svg class="th" viewBox="0 0 60 60" aria-hidden="true"><rect width="60" height="60" fill="#f3dfcb"/><path d="M14 27H46L42 47H18Z" fill="#b5692f"/><path d="M16 33H44M17 40H43" stroke="#efc297" stroke-width="2.6" stroke-dasharray="5 4"/><path d="M20 27C20 10 40 10 40 27" stroke="#7d3f12" stroke-width="3.4"/></svg><span>Panier tressé<b>48,00</b></span></span><span class="it"><svg class="th" viewBox="0 0 60 60" aria-hidden="true"><rect width="60" height="60" fill="#2b1c14"/><path d="M0 15l15-15 15 15 15-15 15 15M0 35l15-15 15 15 15-15 15 15M0 55l15-15 15 15 15-15 15 15" stroke="#e0a26c" stroke-width="4"/></svg><span>Tissu imprimé<b>38,00</b></span></span><span class="xpr-hr"></span><span class="xpr-l"><span>Sous-total</span><span>86,00</span></span><span class="xpr-l"><span>Livraison</span><span>0,00</span></span></span><span class="r"><span class="two wl"><u class="bk">Apple Pay</u><u class="bk lk">Link</u></span><span data-t="h5">Coordonnées</span><small>E-mail</small><span class="fd">lea@example.com</span><span data-t="h5">Moyens de paiement</span><span class="bo"><span class="cbk"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M2.5 9.5h19M6 15h4"/></svg>Carte bancaire</span><small>Informations de la carte</small><span class="gp"><span>4242 4242 4242 4242<em class="vi">VISA</em></span><span>09 / 28</span><span>•••</span></span><small>Nom du titulaire</small><span class="fd">Léa Martin</span><small>Pays</small><span class="fd">Belgique<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"/></svg></span></span><u class="bt py"><span class="a">Payer</span><span class="b"><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>Paiement réussi</span></u></span></span><span class="tag" style="left:8px;top:508px"><span class="sw"><s></s><s></s><s></s></span><span><b>Votre marque</b><small>logo et couleurs</small></span></span></span></span></a></li><li><a class="xpr-card xpr-k2" style="--i:2" href="/fonctionnalite#retraits"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h15M15 5l4 4-4 4M20 16H5M9 12l-4 4 4 4"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">Virements</span><span class="xpr-d">De vos dollars à votre banque locale.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w pd" style="left:22px;top:16px;width:286px;height:470px"><span data-t="h4">Nouveau virement</span><small>Montant</small><span class="fd on"><b class="n">1 000,00</b><b>USD</b></span><span class="ar"><span><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h15M15 5l4 4-4 4M20 16H5M9 12l-4 4 4 4"/></svg></span></span><small>Vers votre banque locale</small><span class="fd"><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#00853f" d="M0 0h10v20h-10z"/><path fill="#fdef42" d="M10 0h10v20h-10z"/><path fill="#e31b23" d="M20 0h10v20h-10z"/><path fill="#00853f" d="M15.0 6.4L15.8 8.8L18.4 8.9L16.4 10.4L17.1 12.9L15.0 11.4L12.9 12.9L13.6 10.4L11.6 8.9L14.2 8.8z"/></svg></span><span style="flex:1">•••• 4417</span></span><small>Vous recevez en</small><span class="fd"><b>F CFA</b><span class="q">au retrait</span></span><u class="bt">Confirmer</u></span>
<span class="w pd" style="right:16px;top:214px;width:232px;height:300px"><span class="xpr-l"><span data-t="h4">Suivi</span><span class="xpr-st"><span class="a">En attente</span><span class="b"><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>Crédité</span></span></span><span class="sp"><span class="ok"><s></s><b>Demandé</b><small>29 déc., 14:02</small></span><span class="ok"><s></s><b>En attente</b><small>29 déc., 14:03</small></span><span class="fi"><s></s><b>Crédité</b><small>sur votre banque locale</small></span></span></span>
<span class="w pd" style="left:44px;right:36px;top:452px;height:240px"><span class="xpr-l"><span data-t="h5">Zone UEMOA</span><small>8 pays</small></span><span class="fgs"><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#fcd116" d="M0 0h30v10h-30z"/><path fill="#e8112d" d="M0 10h30v10h-30z"/><path fill="#008751" d="M0 0h12v20h-12z"/></svg></span><small>Bénin</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#ef2b2d" d="M0 0h30v10h-30z"/><path fill="#009e49" d="M0 10h30v10h-30z"/><path fill="#fcd116" d="M15.0 5.8L16.0 8.6L19.0 8.7L16.6 10.5L17.5 13.4L15.0 11.7L12.5 13.4L13.4 10.5L11.0 8.7L14.0 8.6z"/></svg></span><small>Burkina Faso</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#f77f00" d="M0 0h10v20h-10z"/><path fill="#fff" d="M10 0h10v20h-10z"/><path fill="#009e60" d="M20 0h10v20h-10z"/></svg></span><small>Côte d'Ivoire</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#fcd116" d="M0 0h30v10h-30z"/><path fill="#009e49" d="M0 10h30v10h-30z"/><path fill="#ce1126" d="M0 0h10v20h-10z"/><path fill="#000" d="M5.0 6.6L5.8 8.9L8.2 8.9L6.3 10.4L7.0 12.8L5.0 11.4L3.0 12.8L3.7 10.4L1.8 8.9L4.2 8.9z"/></svg></span><small>Guinée-Bissau</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#14b53a" d="M0 0h10v20h-10z"/><path fill="#fcd116" d="M10 0h10v20h-10z"/><path fill="#ce1126" d="M20 0h10v20h-10z"/></svg></span><small>Mali</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#e05206" d="M0 0h30v7h-30z"/><path fill="#fff" d="M0 6.6h30v7h-30z"/><path fill="#0db02b" d="M0 13.3h30v7h-30z"/><circle cx="15" cy="10" r="2.6" fill="#e05206"/></svg></span><small>Niger</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#00853f" d="M0 0h10v20h-10z"/><path fill="#fdef42" d="M10 0h10v20h-10z"/><path fill="#e31b23" d="M20 0h10v20h-10z"/><path fill="#00853f" d="M15.0 6.4L15.8 8.8L18.4 8.9L16.4 10.4L17.1 12.9L15.0 11.4L12.9 12.9L13.6 10.4L11.6 8.9L14.2 8.8z"/></svg></span><small>Sénégal</small></span><span><span class="fg"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#006a4e" d="M0 0h30v20h-30z"/><path fill="#ffce00" d="M0 4h30v4h-30z"/><path fill="#ffce00" d="M0 12h30v4h-30z"/><path fill="#d21034" d="M0 0h12v12h-12z"/></svg></span><small>Togo</small></span></span></span></span></span></a></li><li><a class="xpr-card xpr-k3" style="--i:3" href="/fonctionnalite#commerce"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h8l5 5v13H6zM14 3v5h5M9 13h7M9 17h5"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">Facturation</span><span class="xpr-d">Facturez une fois, ou chaque mois.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w pd" style="right:14px;top:14px;width:250px;height:190px;padding:20px 12px 0 74px"><span data-t="h5">Ce mois</span><span class="an"><svg viewBox="0 0 60 60"><circle cx="30" cy="30" r="23" stroke="#efe3d8" stroke-width="9"/><circle cx="30" cy="30" r="23" stroke="#9e5419" stroke-width="9" pathLength="100" stroke-dasharray="80 100" transform="rotate(-90 30 30)"/></svg><span><b class="n">12</b><small>payées sur 15</small></span></span></span>
<span class="w pd" style="right:26px;top:222px;width:260px;height:460px;padding-left:92px"><span data-t="h5">Fréquence</span><span class="ch">Une fois</span><span class="ch on" style="margin-top:8px">Chaque mois</span><span class="xpr-hr"></span><small>Montant</small><b>49,00 USD</b><small style="margin-top:8px">Prochaine</small><b>28 janvier</b></span>
<span class="w iv" style="left:20px;top:58px;width:252px;height:640px"><span class="hb"><span class="ko"><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M20 4C9 10 6 22 9 34h22c3-12 0-24-11-30z"/><path d="M12 19h16M10.5 26.5h19" class="z"/></svg></span><span><b class="nm">Atelier Koura</b><small>Facture 2026-318</small></span></span><span class="in"><span class="xpr-l"><small>Facturé à</small><small>Échéance</small></span><span class="xpr-l"><b>Studio Lumen</b><b>15 janv.</b></span><span class="xpr-hr"></span><span class="xpr-l"><span>Création de site</span><b>480,00</b></span><span class="xpr-l"><span>Maintenance</span><b>160,00</b></span><span class="xpr-hr"></span><small>Total</small><b class="n big">640,00 <i>USD</i></b><u class="bt">Payer la facture</u><span class="fo"><span class="xpr-st"><span class="a">Envoyée</span><span class="b"><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>Payée</span></span></span></span></span><span class="tag" style="left:36px;top:572px"><span class="sw"><s></s><s></s><s></s></span><span><b>Votre marque</b><small>logo et couleurs</small></span></span></span></span></a></li><li><a class="xpr-card xpr-k4" style="--i:4" href="/fonctionnalite#multi-devises"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 0 1 14-5.3M20 4v4h-4"/><path d="M20 12a8 8 0 0 1-14 5.3M4 20v-4h4"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">FX temps réel</span><span class="xpr-d">Le taux du jour, à la seconde près.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w pd" style="left:50px;top:70px;width:280px;height:190px"><small>1 USD aujourd’hui</small><b class="n big">606,353 <i>F CFA</i></b><svg viewBox="0 0 220 40" preserveAspectRatio="none" aria-hidden="true" style="display:block;width:100%;height:40px;margin-top:10px"><path d="M4 30L46 20L88 24L130 12L172 16L216 6" fill="none" stroke="#9e5419" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="216" cy="6" r="3" fill="#9e5419"/></svg><small>Mis à jour à l’instant</small></span></span></span></a></li><li><a class="xpr-card xpr-k5" style="--i:5" href="/fonctionnalite#entreprise"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l7 3v6c0 5-3 8-7 9-4-1-7-4-7-9V6z"/><path d="M9 12l2 2 4-4"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">Compte Stripe</span><span class="xpr-d">Votre société, vérifiée et connectée.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w pd" style="left:40px;top:50px;width:300px;height:230px"><span data-t="h5">Compte Stripe</span><span class="xpr-l"><span>Société formée</span><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span><span class="xpr-l"><span>Identité vérifiée</span><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span><span class="xpr-l"><span>Paiements actifs</span><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span></span></span></span></a></li><li><a class="xpr-card xpr-k6" style="--i:6" href="/fonctionnalite#shopify"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9.5 12 6l8 3.5V18a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M4 9.5 12 13l8-3.5M12 13v6"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">Boutique Shopify</span><span class="xpr-d">Commandes et paiements manuels, synchronisés.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w pd" style="left:40px;top:60px;width:300px;height:210px"><span data-t="h5">Commandes</span><span class="xpr-l"><span>#1042 · Panier tressé</span><b style="color:#1f7a48">Payée</b></span><span class="xpr-hr"></span><span class="xpr-l"><span>#1041 · Lien manuel</span><b>Envoyé</b></span></span></span></span></a></li><li><a class="xpr-card xpr-k7" style="--i:7" href="/fonctionnalite#api"><span class="xpr-bg"></span><svg class="xpr-im2" viewBox="0 0 1240 540" preserveAspectRatio="none" aria-hidden="true"><path class="g" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/><path class="p" pathLength="100" d="M-24.8 404.1 L-2.9 396.2 L18.9 388.2 L40.8 380.0 L62.6 371.7 L84.5 363.4 L106.3 355.0 L128.2 346.7 L150.1 338.4 L171.9 330.2 L193.8 322.2 L215.6 314.4 L237.5 306.7 L259.3 299.4 L281.2 292.4 L303.1 285.7 L324.9 279.4 L346.8 273.4 L368.6 267.9 L390.5 262.9 L412.4 258.4 L434.2 254.3 L456.1 250.8 L477.9 247.8 L499.8 245.4 L521.6 243.5 L543.5 242.2 L565.4 241.5 L587.2 241.3 L609.1 241.8 L630.9 242.8 L652.8 244.4 L674.6 246.5 L696.5 249.1 L718.4 252.3 L740.2 256.0 L762.1 260.1 L783.9 264.7 L805.8 269.8 L827.6 275.2 L849.5 281.0 L871.4 287.1 L893.2 293.6 L915.1 300.3 L936.9 307.2 L958.8 314.3 L980.7 321.5 L1002.5 328.9 L1024.4 336.3 L1046.2 343.7 L1068.1 351.1 L1089.9 358.4 L1111.8 365.6 L1133.7 372.7 L1155.5 379.6 L1177.4 386.2 L1199.2 392.6 L1221.1 398.7 L1242.9 404.4 L1264.8 409.8"/></svg><span class="xpr-tx"><span class="xpr-hd"><svg class="xpr-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 4.5l-3 15"/></svg><svg class="xpr-ar" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></span><span class="xpr-h">API</span><span class="xpr-d">Reliez Xepay à votre propre application.</span></span><span class="xpr-mk" aria-hidden="true"><span class="xpr-z"><span class="w cd" style="left:26px;top:18px;width:470px;height:660px"><span class="tb"><s></s><s></s><s></s><span>serveur.js</span></span><span data-t="pre"><i> 1</i> <span class="cq">// Xepay prévient votre serveur</span>
<i> 2</i> app.<span class="ct">post</span>(<span class="cv">"/webhooks/xepay"</span>,
<i> 3</i>   <span class="ck2">async</span> (req, res) => {
<i> 4</i>
<i> 5</i>   <span class="ck2">const</span> { event, data } = req.body;
<i> 6</i>
<i> 7</i>   <span class="ck2">if</span> (event === <span class="cv">"payment.success"</span>
<i> 8</i>     && data.status === <span class="cv">"paid"</span>) {
<i> 9</i>     <span class="ck2">await</span> commande.<span class="ct">valider</span>(
<i>10</i>       data.reference, data.amount
<i>11</i>     );
<i>12</i>   }
<i>13</i>
<i>14</i>   res.<span class="ck2">sendStatus</span>(<span class="cv">200</span>);
<i>15</i> });
<i>16</i>
<i>17</i> <span class="cq">// En attente du paiement…</span></span></span>
<span class="ph" style="right:16px;top:268px"><span class="ec"><b class="mq"><svg viewBox="21 22 583 775" aria-hidden="true"><path fill-rule="evenodd" d="M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"/></svg>Votre application</b></span><span class="hero"></span><small>Commande 1842</small><b class="n big">86,00</b><span class="xpr-st"><span class="a">En attente</span><span class="b"><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>Payée</span></span><span class="xpr-hr"></span><span class="xpr-l"><span>Panier tressé</span></span><span class="xpr-l"><span>Tissu imprimé</span></span></span></span><span class="to"><svg class="xpr-ok" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg><span><b>Webhook reçu</b><small>86,00 USD, payé</small></span></span></span></span></a></li></ul></section>

<!-- ─── STATS BAR ─── -->
<div class="stats-bar">
  <div class="stats-inner">
    <div class="stat-item">
      <div class="stat-num">Stripe <span class="accent">Connect</span></div>
      <div class="stat-label">Infrastructure paiements</div>
    </div>

    <div class="stat-item">
      <div class="stat-num">KYC <span class="accent">Automatisé</span></div>
      <div class="stat-label">Vérification intégrée</div>
    </div>

    <div class="stat-item">
      <div class="stat-num">Exports <span class="accent">Comptables</span></div>
      <div class="stat-label">CSV / PDF</div>
    </div>

    <div class="stat-item">
      <div class="stat-num">Support <span class="accent">International</span></div>
      <div class="stat-label">Paiements globaux</div>
    </div>
  </div>

  <!-- Moyens de paiement acceptés - défilement décoratif, icônes réelles (/assets) -->
  <div class="payment-marquee" aria-hidden="true">
    <div class="payment-marquee-track">
      <span class="payment-chip"><img src="/assets/visa.svg" alt="">Visa</span>
      <span class="payment-chip"><img src="/assets/mastercard.svg" alt="">Mastercard</span>
      <span class="payment-chip"><img src="/assets/apple-pay.svg" alt="">Apple Pay</span>
      <span class="payment-chip"><img src="/assets/google-pay.svg" alt="">Google Pay</span>
      <span class="payment-chip"><img src="/assets/cashapp.svg" alt="">Cash App</span>
      <span class="payment-chip"><img src="/assets/affirm.svg" alt="">Affirm</span>
      <span class="payment-chip"><img src="/assets/link.svg" alt="">Link</span>
      <span class="payment-chip"><img src="/assets/bancontact.svg" alt="">Bancontact</span>
      <span class="payment-chip"><img src="/assets/visa.svg" alt="">Visa</span>
      <span class="payment-chip"><img src="/assets/mastercard.svg" alt="">Mastercard</span>
      <span class="payment-chip"><img src="/assets/apple-pay.svg" alt="">Apple Pay</span>
      <span class="payment-chip"><img src="/assets/google-pay.svg" alt="">Google Pay</span>
      <span class="payment-chip"><img src="/assets/cashapp.svg" alt="">Cash App</span>
      <span class="payment-chip"><img src="/assets/affirm.svg" alt="">Affirm</span>
      <span class="payment-chip"><img src="/assets/link.svg" alt="">Link</span>
      <span class="payment-chip"><img src="/assets/bancontact.svg" alt="">Bancontact</span>
    </div>
  </div>
</div>

<!-- ─── LIGNES LATÉRALES : du bas de la barre de paiement jusqu'à la fin du contenu de la page ─── -->
<div class="page-rails">

<div class="sec-rule reveal"><span>Encaisser depuis le monde entier</span></div>
<!-- ─── GLOBE ─── -->
<section class="globe-section reveal">
  <div class="globe-section-inner">
    <div class="globe-text">
      <h2>Le monde paie.<br>L'Afrique de l'Ouest encaisse.</h2>
      <p>Vos clients vous paient par carte en euros ou en dollars, depuis n'importe quel pays. L'argent arrive sur votre compte Xepay, puis repart en francs CFA vers votre banque locale.</p>
    </div>
  </div>
  <div class="globe-visual">
    <canvas class="globe-dust" aria-hidden="true"></canvas>
    <canvas class="globe-canvas" aria-hidden="true"></canvas>
  </div>
  <div class="globe-labels" aria-hidden="true"></div>
</section>

<!-- ─── GRILLE : clients/paiements en bloc horizontal, 3 blocs verticaux ─── -->
<section class="grid-features-section reveal">
  <div class="gf-grid">
    <!-- Bloc 1 : la soie porte le tableau et le reçu. TOUT le contenu est
         écrit ici : le script ne fait que remplacer des textes existants.
         Sans lui, les cinq lignes et le reçu sont déjà complets. -->
    <!-- Bloc 1 : fenêtre du tableau de bord posée sur un décor de fils, avec
         un reçu qui mord sur son bord gauche. Les neuf lignes, le reçu et le
         menu sont écrits ici : le script ne fait que remplacer des textes et
         remonter une ligne qui existe déjà. Sans lui, rien n est vide.
         Colonne Net calculée avec la règle du code : commission Xepay (taux
         du palier + 0,05 $) et frais de paiement Stripe (2,9 % + 0,30 $). -->
    <div class="gf-block gf-wide">
      <div class="xp-bloc" data-xp-b1>
        <img class="xp-decor" src="/assets/decor-fils.svg" alt="" aria-hidden="true" loading="lazy" decoding="async">
        <h2 class="xp-bloc-titre">Recevez les paiements de vos clients.</h2>
        <div class="xp-fen" aria-hidden="true">
          <div class="xp-bar"><span>dashboard.xepay.finance</span></div>
          <div class="xp-int">
            <div class="xp-nav">
              <img class="xp-nav-logo" src="/assets/xepay-logo.svg" alt="Xepay">
              <span>Accueil</span>
              <span>Solde</span>
              <span class="xp-nav-on">Transactions</span>
              <span>Liens de paiement</span>
              <span>Commerce</span>
              <span>Gestion</span>
            </div>
            <div class="xp-lst">
              <h4>Transactions</h4>
              <div class="xp-lg xp-lg-h"><span>Client</span><span>Moyen</span><span>Brut (USD)</span><span>Net (USD)</span><span>Statut</span></div>
              <div class="xp-lv" data-xp-corps>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#f3c9a0;color:#3a1a17">HS</i><span>Haruto Sato</span></span><span class="xp-mo"><img src="/assets/visa.svg" alt="Visa" loading="lazy"></span><span class="xp-num">980,00 $</span><span class="xp-num xp-nt">921,83 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#d98a55;color:#3a1a17">AD</i><span>Awa Diop</span></span><span class="xp-mo"><img src="/assets/apple-pay.svg" alt="Apple Pay" loading="lazy"></span><span class="xp-num">95,00 $</span><span class="xp-num xp-nt">89,04 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#8e4630;color:#ffffff">LB</i><span>Lukas Becker</span></span><span class="xp-mo"><img src="/assets/mastercard.svg" alt="Mastercard" loading="lazy"></span><span class="xp-num">640,00 $</span><span class="xp-num xp-nt">601,89 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#e9b27f;color:#3a1a17">SW</i><span>Sarah Williams</span></span><span class="xp-mo"><img src="/assets/link.svg" alt="Link" loading="lazy"></span><span class="xp-num">150,00 $</span><span class="xp-num xp-nt">140,80 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#5a2a22;color:#ffffff">MN</i><span>Moussa Ndiaye</span></span><span class="xp-mo"><img src="/assets/visa.svg" alt="Visa" loading="lazy"></span><span class="xp-num">1 240,00 $</span><span class="xp-num xp-nt">1 166,49 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#f3c9a0;color:#3a1a17">NV</i><span>Noor Van Dijck</span></span><span class="xp-mo"><img src="/assets/mastercard.svg" alt="Mastercard" loading="lazy"></span><span class="xp-num">210,00 $</span><span class="xp-num xp-nt">197,26 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#d98a55;color:#3a1a17">AD</i><span>Aminata Diallo</span></span><span class="xp-mo"><img src="/assets/google-pay.svg" alt="Google Pay" loading="lazy"></span><span class="xp-num">540,00 $</span><span class="xp-num xp-nt">507,79 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#8e4630;color:#ffffff">JW</i><span>John Walker</span></span><span class="xp-mo"><img src="/assets/visa.svg" alt="Visa" loading="lazy"></span><span class="xp-num">275,00 $</span><span class="xp-num xp-nt">258,42 $</span><span class="xp-st">Réussi</span></div>
                <div class="xp-lg"><span class="xp-cl"><i style="background:#e9b27f;color:#3a1a17">FC</i><span>Fatou Camara</span></span><span class="xp-mo"><img src="/assets/link.svg" alt="Link" loading="lazy"></span><span class="xp-num">680,00 $</span><span class="xp-num xp-nt">639,53 $</span><span class="xp-st">Réussi</span></div>
              </div>
            </div>
          </div>
        </div>
        <div class="xp-rc" aria-hidden="true" data-xp-recu>
          <div class="xp-q"><i data-xp-ri style="background:#f3c9a0;color:#3a1a17">HS</i><span data-xp-rq>Haruto Sato</span></div>
          <p>Merci !<br>Votre paiement a bien été reçu.</p>
          <dl>
            <dt>Commande</dt><dd data-xp-ro>#10651</dd>
            <dt>Date</dt><dd data-xp-rd>24 novembre</dd>
            <dt>Moyen de paiement</dt><dd class="xp-rm" data-xp-rm><img src="/assets/visa.svg" alt="Visa" loading="lazy"></dd>
            <dt class="xp-tot">Total</dt><dd class="xp-num xp-tot" data-xp-rn>980,00 $</dd>
          </dl>
        </div>
        <svg class="xp-fil" aria-hidden="true" data-xp-fil-svg>
          <defs>
            <mask id="xp-fil-masque" maskUnits="userSpaceOnUse" x="-20%" y="-20%" width="140%" height="140%">
              <path class="xp-fil-m" data-xp-fil-m pathLength="1"></path>
            </mask>
          </defs>
          <path class="xp-fil-t" data-xp-fil pathLength="1" mask="url(#xp-fil-masque)"></path>
        </svg>
        <span class="xp-jeton xp-num" aria-hidden="true" data-xp-jeton></span>
      </div>
    </div>

    <!-- Cards verticales. Titre, sous-titre, fond decoratif et composant
         vivent dans UNE SEULE card : le titre n'est plus a l'exterieur.
         Le fond n'apparait qu'en fondu vers le bas (mask-image), donc le
         texte du haut repose toujours sur du blanc pur.
         Tout le contenu est ecrit ici ; le script ne fait que remplacer des
         textes deja presents. -->
    <div class="xp-carte" data-xp-carte-net>
      <header>
        <h3>Suivez toutes vos transactions au même endroit.</h3>
        <p>Voyez ce que le client paie et ce que vous gardez.</p>
      </header>
      <div class="xp-scene xp-calc" aria-hidden="true">
        <div class="xp-pan">
          <div class="xp-qui">
            <i data-xp-ni>FC</i>
            <div><b data-xp-nc>Fatou Camara</b><span data-xp-nm>Mastercard, 24 nov. 2026</span></div>
          </div>
          <div class="xp-li"><span>Montant brut</span><span class="xp-num" data-xp-n0>680,00 USD</span></div>
          <div class="xp-li"><span>Commission Xepay<small>3 % + 0,05 $</small></span><span class="xp-num" data-xp-n1>− 20,45 USD</span></div>
          <div class="xp-li"><span>Frais de paiement<small>2,9 % + 0,30 $</small></span><span class="xp-num" data-xp-n2>− 20,02 USD</span></div>
        </div>
        <div class="xp-pan">
          <span>Vous gardez</span>
          <div class="xp-garde xp-num" data-xp-n3>639,53 USD</div>
          <div class="xp-barre" data-xp-nb><i style="flex:639.53"></i><i style="flex:20.45"></i><i style="flex:20.02"></i></div>
          <div class="xp-leg"><span class="xp-leg1">Net</span><span class="xp-leg2">Commission</span><span class="xp-leg3">Frais</span></div>
        </div>
      </div>
    </div>

    <div class="xp-carte xp-carte-doc">
      <header>
        <h3>Consultez vos rapports financiers.</h3>
        <p>Encaissements, frais, net et retraits du mois, dans un PDF prêt à partager.</p>
      </header>
      <div class="xp-scene xp-doc">
        <div class="xr-vig" role="img" aria-label="Rapport mensuel Xepay : net conservé, répartition des frais et encaissé cumulé sur le mois">
<div class="xr">
  <div class="xr-hd">
    <span class="xr-lg"><svg viewBox="21 22 583 775"><path fill-rule="evenodd" d="M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"/></svg>xepay</span>
    <span class="xr-id"><b>Boutique Exemple LLC</b><span>Rapport XP-2026-11-0042</span><span class="xr-per">Du 1er au 30 novembre 2026, en USD</span></span>
  </div>
  <div class="xr-h">
    <div><h3>En novembre, vous gardez</h3><div class="xr-n"><span>4 469,96</span><small>USD</small></div></div>
    <p>Vos 38 paiements ont rapporté 4 860,00 USD, soit 14 % de plus qu'en octobre. Sur chaque dollar encaissé, 92 centimes vous reviennent.</p>
  </div>
  <div class="xr-bar"><i style="flex:4469.96 0 0;background:#bb875e"></i><i style="flex:152.34 0 0;background:#d2ae93"></i><i style="flex:147.7 0 0;background:#e4cfbf"></i><i style="flex:90 0 0;background:#0f1115"></i></div>
  <div class="xr-leg">
    <div><span><i style="background:#bb875e"></i>Vous gardez</span><b>4 469,96</b><em>92,0 %</em></div>
    <div><span><i style="background:#d2ae93"></i>Frais de paiement</span><b>152,34</b><em>3,1 %</em></div>
    <div><span><i style="background:#e4cfbf"></i>Commission Xepay</span><b>147,70</b><em>3,0 %</em></div>
    <div><span><i style="background:#0f1115"></i>Remboursements</span><b>90,00</b><em>1,9 %</em></div>
  </div>
  <section class="xr-ch">
    <h4>Encaissé depuis le début du mois <span>cumul, en USD</span></h4>
    <div><svg viewBox="0 0 700 196" width="100%" aria-hidden="true"><defs><linearGradient id="xrg" x2="0" y2="1"><stop stop-color="#bb875e" stop-opacity=".26"/><stop offset="1" stop-color="#bb875e" stop-opacity="0"/></linearGradient></defs><line x1="0" x2="586" y1="172.0" y2="172.0" stroke="#0f1115" stroke-opacity="0.45" stroke-width=".8"/><line x1="0" x2="586" y1="140.4" y2="140.4" stroke="#0f1115" stroke-opacity="0.09" stroke-width=".8"/><line x1="0" x2="586" y1="108.8" y2="108.8" stroke="#0f1115" stroke-opacity="0.09" stroke-width=".8"/><line x1="0" x2="586" y1="77.2" y2="77.2" stroke="#0f1115" stroke-opacity="0.09" stroke-width=".8"/><line x1="0" x2="586" y1="45.6" y2="45.6" stroke="#0f1115" stroke-opacity="0.09" stroke-width=".8"/><line x1="0" x2="586" y1="14.0" y2="14.0" stroke="#0f1115" stroke-opacity="0.09" stroke-width=".8"/><path d="M0.0 165.1L20.2 158.9L40.4 153.0L60.6 147.2L80.8 141.6L101.0 136.1L121.2 130.6L141.4 125.2L161.7 119.8L181.9 114.5L202.1 109.2L222.3 104.0L242.5 98.8L262.7 93.6L282.9 88.5L303.1 83.4L323.3 78.3L343.5 73.2L363.7 68.2L383.9 63.2L404.1 58.2L424.3 53.2L444.6 48.3L464.8 43.3L485.0 38.4L505.2 33.5L525.4 28.6L545.6 23.7L565.8 18.9L586.0 14.0L586.0 172L0 172z" fill="url(#xrg)"/><path d="M0.0 166.7L20.2 161.7L40.4 156.8L60.6 152.0L80.8 147.2L101.0 142.4L121.2 137.7L141.4 133.0L161.7 128.4L181.9 123.7L202.1 119.1L222.3 114.5L242.5 109.9L262.7 105.3L282.9 100.8L303.1 96.2L323.3 91.7L343.5 87.1L363.7 82.6L383.9 78.1L404.1 73.6L424.3 69.1L444.6 64.6L464.8 60.1L485.0 55.7L505.2 51.2L525.4 46.7L545.6 42.3L565.8 37.8L586.0 33.4" fill="none" stroke="#0f1115" stroke-opacity=".38" stroke-width="1.3" stroke-dasharray="3 3.5"/><path d="M0.0 165.1L20.2 158.9L40.4 153.0L60.6 147.2L80.8 141.6L101.0 136.1L121.2 130.6L141.4 125.2L161.7 119.8L181.9 114.5L202.1 109.2L222.3 104.0L242.5 98.8L262.7 93.6L282.9 88.5L303.1 83.4L323.3 78.3L343.5 73.2L363.7 68.2L383.9 63.2L404.1 58.2L424.3 53.2L444.6 48.3L464.8 43.3L485.0 38.4L505.2 33.5L525.4 28.6L545.6 23.7L565.8 18.9L586.0 14.0" fill="none" stroke="#bb875e" stroke-width="2.6" stroke-linejoin="round"/><circle cx="586.0" cy="14.0" r="6" fill="#bb875e" stroke="#fff" stroke-width="2.5"/><text x="590" y="16.0" font-size="19" font-weight="600">4 860,00</text><text x="590" y="34.0" font-size="14" fill="#5b6270">novembre</text><text x="590" y="71.4" font-size="19" fill="#5b6270">4 263,00</text><text x="590" y="89.4" font-size="14" fill="#5b6270">octobre</text><text x="0.0" y="191" text-anchor="start" font-size="15" fill="#5b6270">1</text><text x="80.8" y="191" text-anchor="middle" font-size="15" fill="#5b6270">5</text><text x="181.9" y="191" text-anchor="middle" font-size="15" fill="#5b6270">10</text><text x="282.9" y="191" text-anchor="middle" font-size="15" fill="#5b6270">15</text><text x="383.9" y="191" text-anchor="middle" font-size="15" fill="#5b6270">20</text><text x="485.0" y="191" text-anchor="middle" font-size="15" fill="#5b6270">25</text><text x="586.0" y="191" text-anchor="middle" font-size="15" fill="#5b6270">30</text></svg></div>
  </section>
</div>
      </div>
      </div>
    </div>
    </div>
        </div>
      </div>
    </div>
  </div>
</section>

<!-- Modal d'aperçu des rapports (données fictives : on affiche, on ne télécharge pas) -->
<div class="xp-report-modal" data-xp-report-modal hidden>
  <div class="xp-report-modal-backdrop" data-xp-report-modal-close></div>
  <div class="xp-report-modal-panel" role="dialog" aria-modal="true" aria-label="Aperçu du rapport">
    <div class="xp-report-modal-bar">
      <span class="xp-report-modal-title" data-xp-report-modal-title>Rapport</span>
      <button type="button" class="xp-report-modal-close" data-xp-report-modal-close aria-label="Fermer l'aperçu">✕</button>
    </div>
    <iframe class="xp-report-modal-frame" data-xp-report-modal-frame title="Aperçu PDF du rapport"></iframe>
  </div>
</div>

<!-- ─── ARCHITECTURE : schéma en 4 niveaux (Stripe / types de traitement / Xepay / Marchand) ─── -->
<div class="sec-rule reveal"><span>Comment ça marche</span></div>

<!-- Schema du trajet d'un paiement, version Nuit du modele
     maquettes/schema-flux. La section occupe toute la largeur de l'ecran :
     ni fond rose, ni card. Les noms des moyens de paiement sont remplaces
     par nos logos, toutes puces au meme gabarit, sur fond blanc. Les six
     retenus ont une trace produit ; Klarna, qui n'en a aucune, n'y figure
     pas. Le symbole au centre est le notre.
     « 3 % a 1,5 % selon le volume » : verifie contre COMMISSION_TIERS
     (backend/services/commission_service.py), qui va bien de 3 % a 1,5 %. -->
<section class="xp-trajet reveal" data-xp-trajet>
  <svg class="xf-defs" width="0" height="0" aria-hidden="true" focusable="false"><defs><linearGradient id="hub" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#c99f7d"/><stop offset="1" stop-color="#bb875e"/></linearGradient><radialGradient id="halo"><stop offset=".45" stop-color="#9e5419" stop-opacity=".26"/><stop offset="1" stop-color="#9e5419" stop-opacity="0"/></radialGradient></defs></svg>
  <div class="xp-tete">
    <h2><span><b>Derrière chaque paiement, une confiance qui se construit.</b> Suivez votre argent, de la carte de votre client jusqu'à votre banque locale.</span></h2>
    <button type="button" class="xp-bascule" role="switch" aria-checked="true" data-xp-bascule>
      <span class="xp-bascule-txt">Thème sombre</span>
      <span class="xp-bascule-piste" aria-hidden="true">
        <svg class="xp-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6"/></svg>
        <svg class="xp-ic" viewBox="0 0 24 24" fill="currentColor"><path d="M20.3 14.4A8.4 8.4 0 0 1 9.6 3.7a8.4 8.4 0 1 0 10.7 10.7z"/></svg>
        <span class="xp-bascule-rond"></span>
      </span>
    </button>
  </div>
  <form class="xp-sim-reglages" data-xp-sim-form>
    <div class="xp-sim-champ">
      <label for="xp-sim-montant">Montant en USD</label>
      <input type="number" id="xp-sim-montant" name="montant" value="275" min="1" max="100000" step="1" inputmode="numeric" data-xp-sim-montant>
    </div>
    <div class="xp-sim-champ">
      <label for="xp-sim-carte">Carte du client</label>
      <select id="xp-sim-carte" name="carte" data-xp-sim-carte>
        <option value="us" selected>États-Unis</option>
        <option value="autre">Autre pays</option>
      </select>
    </div>
    <div class="xp-sim-champ">
      <label for="xp-sim-devise">Il paie en</label>
      <select id="xp-sim-devise" name="devise" data-xp-sim-devise>
        <option value="usd" selected>Dollars</option>
        <option value="eur">Euros convertis en dollars</option>
      </select>
    </div>
    <div class="xp-sim-champ">
      <label for="xp-sim-volume">Déjà encaissé ce mois</label>
      <select id="xp-sim-volume" name="volume" data-xp-sim-volume>
        <option value="0" selected>0 $</option>
        <option value="5000">5 000 $</option>
        <option value="20000">20 000 $</option>
        <option value="75000">75 000 $</option>
      </select>
    </div>
    <button type="submit" class="xp-sim-go" data-xp-sim-go>Lancer le paiement</button>
  </form>
  <svg class="xf-flux xf-grand" viewBox="0 0 1200 500" role="img" aria-label="Trajet d'un paiement : le client paie par carte via un lien, un abonnement ou une facture ; Stripe traite le paiement ; Xepay retire sa commission ; le marchand voit son solde et le retire en francs CFA vers sa banque locale."><path class="xf-w" d="M230 250 C275 250 275 158 318 158"/><path class="xf-f" pathLength="100" style="--d:0.0s" d="M230 250 C275 250 275 158 318 158"/><path class="xf-w" d="M482 158 C530 158 520 250 566 250"/><path class="xf-f" pathLength="100" style="--d:0.7s" d="M482 158 C530 158 520 250 566 250"/><path class="xf-w" d="M230 250 C275 250 275 250 318 250"/><path class="xf-f" pathLength="100" style="--d:0.35s" d="M230 250 C275 250 275 250 318 250"/><path class="xf-w" d="M482 250 C530 250 520 250 566 250"/><path class="xf-f" pathLength="100" style="--d:1.0499999999999998s" d="M482 250 C530 250 520 250 566 250"/><path class="xf-w" d="M230 250 C275 250 275 342 318 342"/><path class="xf-f" pathLength="100" style="--d:0.7s" d="M230 250 C275 250 275 342 318 342"/><path class="xf-w" d="M482 342 C530 342 520 250 566 250"/><path class="xf-f" pathLength="100" style="--d:1.4s" d="M482 342 C530 342 520 250 566 250"/><path class="xf-w" d="M642 100 V174"/><path class="xf-w" d="M642 326 V404"/><path class="xf-w" d="M718 250 H796"/><path class="xf-f" pathLength="100" style="--d:1.9s" d="M718 250 H796"/><path class="xf-w" d="M960 250 H1064"/><path class="xf-f" pathLength="100" style="--d:2.7s" d="M960 250 H1064"/><rect class="xf-g" x="0" y="146" width="230" height="208" rx="20"/><rect class="xf-c" x="16" y="162" width="94" height="52" rx="10"/><image href="/assets/visa.svg" x="29" y="172" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="visa" tabindex="0" role="button" aria-label="Choisir Visa"><title>Visa</title></image><rect class="xf-c" x="120" y="162" width="94" height="52" rx="10"/><image href="/assets/mastercard.svg" x="133" y="172" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="mastercard" tabindex="0" role="button" aria-label="Choisir Mastercard"><title>Mastercard</title></image><rect class="xf-c" x="16" y="224" width="94" height="52" rx="10"/><image href="/assets/apple-pay.svg" x="29" y="234" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="apple-pay" tabindex="0" role="button" aria-label="Choisir Apple Pay"><title>Apple Pay</title></image><rect class="xf-c" x="120" y="224" width="94" height="52" rx="10"/><image href="/assets/google-pay.svg" x="129.5" y="232.5" width="75" height="35" preserveAspectRatio="xMidYMid meet" data-xp-moyen="google-pay" tabindex="0" role="button" aria-label="Choisir Google Pay"><title>Google Pay</title></image><rect class="xf-c" x="16" y="286" width="94" height="52" rx="10"/><image href="/assets/link.svg" x="29" y="296" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="link" tabindex="0" role="button" aria-label="Choisir Link"><title>Link</title></image><rect class="xf-c" x="120" y="286" width="94" height="52" rx="10"/><image href="/assets/cashapp.svg" x="133" y="296" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="cashapp" tabindex="0" role="button" aria-label="Choisir Cash App"><title>Cash App</title></image><text class="xf-b" x="115" y="384" text-anchor="middle">Votre client paie</text><text class="xf-s" x="115" y="406" text-anchor="middle">par carte, en EUR ou USD</text><g class="xf-mode" data-xp-mode="lien" tabindex="0" role="button" aria-pressed="false" aria-label="Encaisser par Liens de paiement"><rect class="xf-n" x="318" y="133" width="164" height="50" rx="14"/><text class="xf-a" x="400" y="164" text-anchor="middle">Liens de paiement</text></g><g class="xf-mode" data-xp-mode="abonnement" tabindex="0" role="button" aria-pressed="false" aria-label="Encaisser par Abonnements"><rect class="xf-n" x="318" y="225" width="164" height="50" rx="14"/><text class="xf-a" x="400" y="256" text-anchor="middle">Abonnements</text></g><g class="xf-mode" data-xp-mode="facture" tabindex="0" role="button" aria-pressed="false" aria-label="Encaisser par Factures"><rect class="xf-n" x="318" y="317" width="164" height="50" rx="14"/><text class="xf-a" x="400" y="348" text-anchor="middle">Factures</text></g><circle class="xf-halo" cx="642.0" cy="250.0" r="139.84"/><rect class="xf-hub" x="566" y="174" width="152" height="152" rx="33.44"/><path class="xf-sym" fill-rule="evenodd" transform="translate(610.13 208.24) scale(0.1020)" d="M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"/><rect class="xf-n" x="547" y="10" width="190" height="90" rx="14"/><text class="xf-b" x="642" y="36" text-anchor="middle">Frais Stripe</text><text class="xf-k xf-val" x="642" y="66" text-anchor="middle" data-xp-sim="stripe-montant">8,28 USD</text><text class="xf-s" x="642" y="88" text-anchor="middle" data-xp-sim="stripe-taux">2,9 % + 0,30 $</text><rect class="xf-n" x="529" y="404" width="226" height="104" rx="14"/><text class="xf-b" x="642" y="430" text-anchor="middle">Commission Xepay</text><text class="xf-k xf-val" x="642" y="460" text-anchor="middle" data-xp-sim="xepay-montant">8,30 USD</text><text class="xf-s" x="642" y="482" text-anchor="middle" data-xp-sim="xepay-taux">275 $ à 3 %</text><text class="xf-s" x="642" y="499" text-anchor="middle" data-xp-sim="xepay-taux2">+ 0,05 $</text><rect class="xf-n" x="796" y="198" width="164" height="104" rx="18"/><text class="xf-s" x="878" y="230" text-anchor="middle">Votre solde</text><text class="xf-k" x="878" y="260" text-anchor="middle" data-xp-sim="net">258,42 USD</text><text class="xf-s" x="878" y="284" text-anchor="middle">disponible</text><rect class="xf-btn" x="974" y="231" width="76" height="38" rx="19"/><text class="xf-m" x="1012" y="255" text-anchor="middle">Retirer</text><text class="xf-s" x="1012" y="294" text-anchor="middle">quand vous</text><text class="xf-s" x="1012" y="312" text-anchor="middle">le décidez</text><rect class="xf-fin" x="1064" y="198" width="136" height="104" rx="18"/><text class="xf-s2" x="1132" y="230" text-anchor="middle">Banque locale</text><text class="xf-k xf-k2" x="1132" y="260" text-anchor="middle">F CFA</text><text class="xf-s2" x="1132" y="284" text-anchor="middle">zone UEMOA</text></svg>
  <svg class="xf-flux xf-petit" viewBox="0 0 340 850" role="img" aria-label="Trajet d'un paiement, du client à la banque locale en francs CFA."><path class="xf-w" d="M170 174 C170 204 58 194 58 222"/><path class="xf-f" pathLength="100" style="--d:0.0s" d="M170 174 C170 204 58 194 58 222"/><path class="xf-w" d="M58 268 C58 304 170 288 170 322"/><path class="xf-f" pathLength="100" style="--d:0.7s" d="M58 268 C58 304 170 288 170 322"/><path class="xf-w" d="M170 174 C170 204 170 194 170 222"/><path class="xf-f" pathLength="100" style="--d:0.35s" d="M170 174 C170 204 170 194 170 222"/><path class="xf-w" d="M170 268 C170 304 170 288 170 322"/><path class="xf-f" pathLength="100" style="--d:1.0499999999999998s" d="M170 268 C170 304 170 288 170 322"/><path class="xf-w" d="M170 174 C170 204 282 194 282 222"/><path class="xf-f" pathLength="100" style="--d:0.7s" d="M170 174 C170 204 282 194 282 222"/><path class="xf-w" d="M282 268 C282 304 170 288 170 322"/><path class="xf-f" pathLength="100" style="--d:1.4s" d="M282 268 C282 304 170 288 170 322"/><path class="xf-w" d="M92 382 H110 M230 382 H248"/><path class="xf-w" d="M170 442 V502"/><path class="xf-f" pathLength="100" style="--d:1.9s" d="M170 442 V502"/><path class="xf-w" d="M170 602 V728"/><path class="xf-f" pathLength="100" style="--d:2.7s" d="M170 602 V728"/><rect class="xf-g" x="10" y="34" width="320" height="140" rx="20"/><text class="xf-b" x="170" y="18" text-anchor="middle">Votre client paie, en EUR ou USD</text><rect class="xf-c" x="22" y="46" width="94" height="54" rx="10"/><image href="/assets/visa.svg" x="35" y="57" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="visa" tabindex="0" role="button" aria-label="Choisir Visa"><title>Visa</title></image><rect class="xf-c" x="123" y="46" width="94" height="54" rx="10"/><image href="/assets/mastercard.svg" x="136" y="57" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="mastercard" tabindex="0" role="button" aria-label="Choisir Mastercard"><title>Mastercard</title></image><rect class="xf-c" x="224" y="46" width="94" height="54" rx="10"/><image href="/assets/apple-pay.svg" x="237" y="57" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="apple-pay" tabindex="0" role="button" aria-label="Choisir Apple Pay"><title>Apple Pay</title></image><rect class="xf-c" x="22" y="107" width="94" height="54" rx="10"/><image href="/assets/google-pay.svg" x="31.5" y="116.5" width="75" height="35" preserveAspectRatio="xMidYMid meet" data-xp-moyen="google-pay" tabindex="0" role="button" aria-label="Choisir Google Pay"><title>Google Pay</title></image><rect class="xf-c" x="123" y="107" width="94" height="54" rx="10"/><image href="/assets/link.svg" x="136" y="118" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="link" tabindex="0" role="button" aria-label="Choisir Link"><title>Link</title></image><rect class="xf-c" x="224" y="107" width="94" height="54" rx="10"/><image href="/assets/cashapp.svg" x="237" y="118" width="68" height="32" preserveAspectRatio="xMidYMid meet" data-xp-moyen="cashapp" tabindex="0" role="button" aria-label="Choisir Cash App"><title>Cash App</title></image><g class="xf-mode" data-xp-mode="lien" tabindex="0" role="button" aria-pressed="false" aria-label="Encaisser par Liens de paiement"><rect class="xf-n" x="4" y="222" width="108" height="46" rx="14"/><text class="xf-m" x="58" y="250" text-anchor="middle">Liens</text></g><g class="xf-mode" data-xp-mode="abonnement" tabindex="0" role="button" aria-pressed="false" aria-label="Encaisser par Abonnements"><rect class="xf-n" x="116" y="222" width="108" height="46" rx="14"/><text class="xf-m" x="170" y="250" text-anchor="middle">Abonnements</text></g><g class="xf-mode" data-xp-mode="facture" tabindex="0" role="button" aria-pressed="false" aria-label="Encaisser par Factures"><rect class="xf-n" x="228" y="222" width="108" height="46" rx="14"/><text class="xf-m" x="282" y="250" text-anchor="middle">Factures</text></g><circle class="xf-halo" cx="170.0" cy="382.0" r="110.4"/><rect class="xf-hub" x="110" y="322" width="120" height="120" rx="26.4"/><path class="xf-sym" fill-rule="evenodd" transform="translate(144.84 349.03) scale(0.0805)" d="M538.5 25.2L532.5 22.8L527.2 22.8L523.8 26.0L520.2 30.8L507.5 49.8L480.2 92.0L478.5 95.2L370.0 264.5L365.8 270.8L362.8 274.0L358.2 277.5L354.8 279.2L342.0 283.0L339.0 283.2L336.2 284.2L326.0 286.0L323.0 287.0L321.2 287.0L317.5 288.0L307.5 289.5L302.8 289.8L298.5 290.8L294.2 290.8L290.2 291.5L264.2 293.0L245.5 293.0L220.0 291.5L216.2 290.8L210.2 290.5L207.8 289.8L203.8 289.5L200.8 288.8L194.0 288.0L190.8 287.0L189.0 287.0L186.2 286.0L178.2 284.5L155.5 278.5L150.5 277.8L148.5 277.0L145.0 276.8L143.0 276.0L133.8 274.2L131.8 274.2L128.5 273.2L125.0 273.0L114.5 270.8L111.5 270.5L108.2 269.5L106.5 269.5L84.5 264.0L83.2 263.2L82.2 263.2L74.0 260.5L67.5 257.8L60.2 253.8L54.8 249.5L51.0 245.5L47.5 239.2L45.5 232.2L45.2 228.2L44.0 224.5L42.0 222.2L40.5 221.8L37.2 221.8L34.8 222.8L31.5 225.5L28.5 230.0L26.0 235.8L23.0 246.5L23.0 248.5L22.0 251.8L20.8 266.5L20.8 276.2L21.8 289.0L23.0 294.8L23.0 296.8L25.8 307.5L26.5 308.8L28.0 313.8L32.2 322.8L38.2 331.5L44.0 337.0L50.5 341.5L58.8 345.5L66.5 348.2L80.0 351.8L90.5 353.5L94.0 354.5L96.2 354.5L99.0 355.2L108.0 356.2L111.0 357.0L117.2 357.2L120.2 358.0L142.5 359.2L162.2 359.2L185.5 358.0L188.0 357.2L194.5 357.0L197.5 356.2L207.0 355.2L209.5 354.5L213.5 354.2L215.5 353.5L226.5 351.8L233.8 349.8L235.2 349.8L261.5 342.8L279.8 336.8L294.0 331.5L320.0 320.8L326.2 319.5L328.5 320.0L329.8 322.0L329.5 325.8L328.0 329.2L316.2 348.5L95.2 693.2L71.0 731.8L63.2 745.2L63.2 751.5L63.8 752.5L69.2 757.5L91.2 772.0L129.8 796.0L133.5 797.5L137.2 797.5L141.0 795.8L145.2 791.5L217.5 679.2L243.8 637.8L249.2 629.8L250.0 628.0L382.5 421.2L387.2 414.2L390.8 410.8L393.8 408.8L397.0 407.5L403.0 406.5L413.5 406.5L419.8 407.2L427.0 407.5L429.2 408.2L434.8 408.5L437.2 409.2L448.2 411.0L458.0 413.8L464.8 416.5L473.8 421.8L478.5 426.2L481.0 429.8L482.5 432.8L484.0 437.5L484.0 446.5L483.0 449.2L483.0 450.8L481.5 455.2L477.5 463.8L471.0 474.0L465.0 482.0L455.8 491.0L452.2 493.8L439.2 502.0L399.8 522.8L388.2 529.2L378.5 535.5L370.5 541.5L356.2 554.5L348.5 560.0L334.2 569.0L327.0 574.2L317.5 582.5L311.0 589.8L306.8 596.2L304.5 601.0L303.0 605.5L302.0 610.5L302.0 620.8L304.8 631.8L308.0 639.8L314.2 651.2L319.5 658.8L323.2 663.2L333.0 672.8L343.5 680.2L353.2 685.5L360.0 688.2L367.8 690.8L381.0 693.5L395.2 694.5L411.0 693.2L424.0 690.8L425.5 690.0L432.5 688.2L442.8 684.5L454.0 679.2L468.5 671.5L477.5 668.2L490.8 664.2L500.5 660.2L507.2 656.8L519.5 648.5L540.0 630.2L548.0 625.0L556.8 620.0L565.2 614.0L570.2 609.0L571.8 606.8L573.0 603.8L573.5 601.2L573.2 596.5L571.8 591.8L565.2 580.2L555.5 566.8L547.8 558.2L543.5 555.8L538.8 555.5L534.5 557.5L532.0 560.8L531.5 563.2L531.8 574.5L530.8 579.5L530.8 582.0L529.2 587.5L526.5 594.8L520.5 606.2L515.8 613.2L510.8 619.5L505.8 624.0L500.2 626.5L497.0 627.2L492.5 627.8L483.2 627.2L472.5 624.8L460.2 620.2L449.0 614.0L438.2 605.8L430.2 597.8L422.8 587.8L418.0 579.2L416.2 575.2L414.0 568.2L413.2 563.5L412.5 561.5L412.2 550.2L413.5 546.2L415.8 542.2L421.0 537.0L429.5 531.2L450.5 520.0L460.8 514.0L478.2 502.8L491.2 493.5L515.2 474.5L529.5 464.8L541.0 456.2L554.2 445.5L562.5 438.0L575.0 424.8L583.5 413.5L588.2 405.2L590.5 400.2L593.5 390.8L593.5 388.0L594.2 384.5L594.2 380.5L593.5 377.2L593.5 375.0L591.8 369.2L590.2 366.0L587.8 362.2L583.8 358.2L578.2 354.5L569.2 350.2L557.0 346.2L550.2 344.8L547.2 344.5L544.0 343.5L528.8 341.8L525.8 341.0L517.5 340.8L512.8 340.0L496.5 340.0L489.8 341.0L485.8 341.0L469.8 343.8L459.0 346.2L442.5 351.0L437.8 351.5L434.2 351.0L432.5 348.8L432.8 344.8L438.2 334.5L583.8 107.2L598.2 84.0L602.0 77.5L603.5 74.0L603.2 68.8L602.5 67.5L598.5 63.8L582.2 52.8Z"/><rect class="xf-n" x="0" y="336" width="96" height="94" rx="14"/><text class="xf-m" x="48" y="360" text-anchor="middle">Frais Stripe</text><text class="xf-b xf-val" x="48" y="390" text-anchor="middle" data-xp-sim="stripe-montant-m">8,28</text><text class="xf-s" x="48" y="414" text-anchor="middle" data-xp-sim="stripe-taux-m">2,9 %</text><rect class="xf-n" x="232" y="330" width="108" height="106" rx="14"/><text class="xf-m" x="286" y="354" text-anchor="middle">Comm. Xepay</text><text class="xf-b xf-val" x="286" y="384" text-anchor="middle" data-xp-sim="xepay-montant-m">8,30</text><text class="xf-s" x="286" y="406" text-anchor="middle" data-xp-sim="xepay-taux-m">275 $ à 3 %</text><text class="xf-s" x="286" y="423" text-anchor="middle" data-xp-sim="xepay-taux2-m">+ 0,05 $</text><rect class="xf-n" x="70" y="502" width="200" height="100" rx="18"/><text class="xf-s" x="170" y="532" text-anchor="middle">Votre solde</text><text class="xf-k" x="170" y="562" text-anchor="middle" data-xp-sim="net-m">258,42 USD</text><text class="xf-s" x="170" y="585" text-anchor="middle">disponible</text><rect class="xf-btn" x="126" y="628" width="88" height="40" rx="20"/><text class="xf-m" x="170" y="653" text-anchor="middle">Retirer</text><text class="xf-s xf-h" x="170" y="694" text-anchor="middle">quand vous le décidez</text><rect class="xf-fin" x="70" y="728" width="200" height="100" rx="18"/><text class="xf-s2" x="170" y="758" text-anchor="middle">Banque locale</text><text class="xf-k xf-k2" x="170" y="788" text-anchor="middle">F CFA</text><text class="xf-s2" x="170" y="811" text-anchor="middle">zone UEMOA</text></svg>
  <div class="xp-sim-resultat" data-xp-sim-resultat>
    <div class="xp-sim-garde">
      <span>Vous gardez</span>
      <strong data-xp-sim="garde">258,42 USD</strong>
      <em data-xp-sim="part">94,0 % du montant</em>
    </div>
    <div class="xp-sim-barre" data-xp-sim-barre>
      <i class="xp-sim-b1" style="flex:258.42"></i><i class="xp-sim-b2" style="flex:8.28"></i><i class="xp-sim-b3" style="flex:8.30"></i>
    </div>
    <ul class="xp-sim-leg">
      <li class="xp-sim-l1"><span>Vous</span><b data-xp-sim="leg-net">258,42 USD</b><small data-xp-sim="leg-net-d">94,0 % du montant</small></li>
      <li class="xp-sim-l2"><span>Stripe</span><b data-xp-sim="leg-stripe">8,28 USD</b><small data-xp-sim="leg-stripe-d">2,9 % + 0,30 $</small></li>
      <li class="xp-sim-l3"><span>Xepay</span><b data-xp-sim="leg-xepay">8,30 USD</b><small data-xp-sim="leg-xepay-d">3 % + 0,05 $</small></li>
    </ul>
    <p class="xp-sim-note">Estimation selon les tarifs publiés. Taux de change du retrait non inclus.</p>
  </div>
</section>
<!-- Vos devises. Quatre composants separes poses sur les fils, relies
     par des traces CALCULES sur leur position reelle (traces() dans
     devises.js) : justes a toutes les tailles, et bascules en vertical
     des que les composants s empilent.
     Classes et identifiants prefixes xd- : ceux du modele entreraient
     en collision partout ailleurs.
     Le taux de base vient de TAUX_XOF (marketing/tarifs.js), lu a un
     seul endroit et alimente par la route publique
     /api/public/taux/usd-xof ; chaque retrait applique sa propre
     variation. Les valeurs ecrites ici sont celles du repli : elles
     s affichent tant que la route n a pas repondu, et restent en place
     si elle est injoignable.
     Tout le contenu, drapeaux compris, est ecrit ici. -->
<section class="xd-dev reveal" data-xd-dev>
  <div class="xd-card">
    <div class="xd-txt">
      <h2><span>Retirez vos dollars</span><span>en francs CFA.</span></h2>
      <p><b>Votre argent reste en dollars jusqu'à votre décision.</b> Choisissez un montant et lancez le retrait depuis votre tableau de bord.</p>
      <p>Vous voyez le débit, la conversion et le virement, jusqu'au crédit sur votre banque locale, dans la zone UEMOA.</p>
      <div class="xd-bt">
        <a href="/signup" class="btn-primary">Ouvrir mon compte</a>
        <a href="/fonctionnalite" class="btn-ghost">Voir comment ça marche</a>
      </div>
    </div>
    <div class="xd-sc" id="xd-sc" aria-hidden="true">
      <svg class="xd-li">
        <defs><marker id="xd-fleche" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.5" markerHeight="4.5" orient="auto-start-reverse"><path d="M1 1.5L8 5 1 8.5" fill="none" stroke="#9E5419" stroke-opacity="0.5" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>
        <g id="xd-l1"><path class="xd-d" marker-end="url(#xd-fleche)"></path><path class="xd-p" pathLength="1"></path></g>
        <g id="xd-l2"><path class="xd-d" marker-end="url(#xd-fleche)"></path><path class="xd-p" pathLength="1"></path></g>
        <g id="xd-l3"><path class="xd-d" marker-end="url(#xd-fleche)"></path><path class="xd-p" pathLength="1"></path></g>
      </svg>
      <div class="xd-co xd-a" id="xd-A">
        <h3>Solde principal</h3>
        <div class="xd-gr xd-num"><span id="xd-so">12 480,00</span> <i>USD</i></div>
        <div class="xd-mini">
          <div class="xd-mini-l"><span>Disponible</span><b class="xd-num" id="xd-dispo">11 480,00</b></div>
          <div class="xd-mini-j"><i id="xd-jauge" style="width:92%"></i></div>
          <div class="xd-mini-l xd-mini-s"><span>Verrouillé</span><b class="xd-num">1 000,00</b></div>
        </div>
        <button class="xd-go" id="xd-go" type="button">Retirer des fonds</button>
        <div class="xd-pop" id="xd-pop">
          <span class="xd-pop-t">Montant à retirer</span>
          <div class="xd-pop-s"><b class="xd-num" id="xd-saisie">1 000</b><i>USD</i><span class="xd-caret"></span></div>
          <div class="xd-pop-b"><span class="xd-pop-x">Annuler</span><span class="xd-pop-ok" id="xd-ok">Confirmer</span></div>
        </div>
      </div>
      <div class="xd-co xd-b" id="xd-B">
        <h3>Conversion <span class="xd-tend" id="xd-tend">▲</span></h3>
        <div class="xd-lg"><span>USD</span><b class="xd-num" id="xd-us">1 000,00</b></div>
        <div class="xd-sep"><div class="xd-rot" id="xd-ro"><svg viewBox="0 0 24 24"><path d="M8 4v15M4.5 15.5L8 19l3.5-3.5M16 20V5M12.5 8.5L16 5l3.5 3.5"/></svg></div></div>
        <div class="xd-lg"><span>F CFA</span><b class="xd-num" id="xd-xo">606 353</b></div>
        <svg class="xd-spark" viewBox="0 0 220 34" preserveAspectRatio="none"><path id="xd-sparkl" d="M4.0 30.0L46.4 13.4L88.8 7.2L131.2 22.5L173.6 18.0L216.0 4.0" fill="none" stroke="#bb875e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path><circle id="xd-sparkp" cx="216.0" cy="4.0" r="3" fill="#9e5419"></circle></svg>
        <small>1 USD = <b class="xd-num" id="xd-tx">606,353</b> F CFA</small>
        <small class="xd-tx-date" data-taux-date>Taux indicatif du 24 décembre 2026</small>
      </div>
      <div class="xd-co xd-v" id="xd-V">
        <h3>Virement, zone UEMOA</h3>
        <div class="xd-co-l"><span>Titulaire</span><b id="xd-tit">Aminata Diallo</b></div>
        <div class="xd-co-l"><span>BIC</span><b class="xd-num" id="xd-bic">XPAYCIAB</b></div>
        <div class="xd-co-l"><span>IBAN</span><b class="xd-num" id="xd-ib">CI •••• 4417</b></div>
        <div class="xd-co-l"><span>Guichet</span><b class="xd-num" id="xd-gui">00812</b></div>
        <div class="xd-ue" id="xd-ue"><span class="xd-fl" role="img" aria-label="Bénin" data-xd-n="Bénin"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#fcd116" d="M0 0h30v10h-30z"/><path fill="#e8112d" d="M0 10h30v10h-30z"/><path fill="#008751" d="M0 0h12v20h-12z"/></svg></span><span class="xd-fl" role="img" aria-label="Burkina Faso" data-xd-n="Burkina Faso"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#ef2b2d" d="M0 0h30v10h-30z"/><path fill="#009e49" d="M0 10h30v10h-30z"/><path fill="#fcd116" d="M15.0 5.8L16.0 8.6L19.0 8.7L16.6 10.5L17.5 13.4L15.0 11.7L12.5 13.4L13.4 10.5L11.0 8.7L14.0 8.6z"/></svg></span><span class="xd-fl" role="img" aria-label="Côte d'Ivoire" data-xd-n="Côte d'Ivoire"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#f77f00" d="M0 0h10v20h-10z"/><path fill="#fff" d="M10 0h10v20h-10z"/><path fill="#009e60" d="M20 0h10v20h-10z"/></svg></span><span class="xd-fl" role="img" aria-label="Guinée-Bissau" data-xd-n="Guinée-Bissau"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#fcd116" d="M0 0h30v10h-30z"/><path fill="#009e49" d="M0 10h30v10h-30z"/><path fill="#ce1126" d="M0 0h10v20h-10z"/><path fill="#000" d="M5.0 6.6L5.8 8.9L8.2 8.9L6.3 10.4L7.0 12.8L5.0 11.4L3.0 12.8L3.7 10.4L1.8 8.9L4.2 8.9z"/></svg></span><span class="xd-fl" role="img" aria-label="Mali" data-xd-n="Mali"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#14b53a" d="M0 0h10v20h-10z"/><path fill="#fcd116" d="M10 0h10v20h-10z"/><path fill="#ce1126" d="M20 0h10v20h-10z"/></svg></span><span class="xd-fl" role="img" aria-label="Niger" data-xd-n="Niger"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#e05206" d="M0 0h30v7h-30z"/><path fill="#fff" d="M0 6.6h30v7h-30z"/><path fill="#0db02b" d="M0 13.3h30v7h-30z"/><circle cx="15" cy="10" r="2.6" fill="#e05206"/></svg></span><span class="xd-fl" role="img" aria-label="Sénégal" data-xd-n="Sénégal"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#00853f" d="M0 0h10v20h-10z"/><path fill="#fdef42" d="M10 0h10v20h-10z"/><path fill="#e31b23" d="M20 0h10v20h-10z"/><path fill="#00853f" d="M15.0 6.4L15.8 8.8L18.4 8.9L16.4 10.4L17.1 12.9L15.0 11.4L12.9 12.9L13.6 10.4L11.6 8.9L14.2 8.8z"/></svg></span><span class="xd-fl" role="img" aria-label="Togo" data-xd-n="Togo"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#006a4e" d="M0 0h30v20h-30z"/><path fill="#ffce00" d="M0 4h30v4h-30z"/><path fill="#ffce00" d="M0 12h30v4h-30z"/><path fill="#d21034" d="M0 0h12v12h-12z"/><path fill="#fff" d="M6.0 2.0L6.9 4.7L9.8 4.8L7.5 6.5L8.4 9.2L6.0 7.6L3.6 9.2L4.5 6.5L2.2 4.8L5.1 4.7z"/></svg></span></div>
      </div>
      <div class="xd-co xd-c" id="xd-C">
        <h3><span class="xd-lb"><span class="xd-fl" id="xd-dr"><svg viewBox="0 0 30 20" preserveAspectRatio="none"><path fill="#f77f00" d="M0 0h10v20h-10z"/><path fill="#fff" d="M10 0h10v20h-10z"/><path fill="#009e60" d="M20 0h10v20h-10z"/></svg></span><span id="xd-pa">Banque, Côte d'Ivoire</span></span></h3>
        <div class="xd-gr xd-num"><span id="xd-ba">1 786 905</span> <i>F CFA</i></div>
        <div class="xd-notif xd-ouv" id="xd-notif">
          <span class="xd-notif-ic">
            <svg class="xd-notif-fl" viewBox="0 0 24 24"><path d="M12 4.5v10m-4.2-4.2L12 14.7l4.2-4.4M5 19h14"/></svg>
            <svg class="xd-notif-ok" viewBox="0 0 24 24"><path d="M5 13l4.5 4.5L19 7"/></svg>
          </span>
          <span class="xd-notif-c">
            <span class="xd-notif-h">Votre banque<em id="xd-et">Crédité</em></span>
            <b class="xd-num xd-notif-m" id="xd-cd">+ 582 405 F CFA</b>
            <small>Vers <span class="xd-num" id="xd-ni">CI •••• 4417</span></small>
          </span>
        </div>
      </div>
      <div class="xd-jt xd-num" id="xd-j"></div>
      <svg class="xd-cu" id="xd-cu" viewBox="0 0 24 24"><path d="M5 2.5l14.5 11-6.700 1-3.600 6.200z" fill="#0f1115" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>
    </div>
  </div>
</section>

<!-- ─── FEATURE 3 : SOLDE & RETRAITS ─── -->
<div class="sec-rule reveal"><span>Votre tableau de bord</span></div>

<section class="feature-section reveal">
  <div class="feature-text">
    <h2>Pilotez votre solde depuis <mark>votre tableau de bord</mark>.</h2>
    <p>
      Visualisez vos fonds disponibles et verrouillés, détaillés par
      source de paiement, et retirez-les vers votre compte bancaire
      quand vous le décidez.
    </p>
    <ul class="feature-checklist">
      <li>Détail par source : liens, abonnements, factures</li>
      <li>Montant verrouillé vs disponible, en un coup d'œil</li>
      <li>Retrait à la demande vers votre banque locale en zone UEMOA (via Verto) ou vers un compte Europe/US</li>
      <li>Historique complet de chaque retrait</li>
    </ul>
    <a href="/signup" class="btn-primary" style="display:inline-flex">Voir mon solde →</a>
  </div>
  <div class="feature-mockup">
    <div class="feature-mockup-inner">
      <div class="fmock-header">
        <div class="fmock-title">SOLDE</div>
        <div class="fmock-status">USD</div>
      </div>
      <div class="fmock-body">
        <div class="bal-sources">
          <div class="bal-source-row active"><span>Solde principal</span><strong>1 847,30 $US</strong></div>
          <div class="bal-source-row"><span>Paiements par liens</span><strong>1 240,00 $US</strong></div>
          <div class="bal-source-row"><span>Abonnements</span><strong>512,50 $US</strong></div>
          <div class="bal-source-row"><span>Factures</span><strong>94,80 $US</strong></div>
        </div>
        <div class="bal-main">
          <div class="bal-amount">1 847,30 $US</div>
          <div class="bal-bar"><div class="bal-bar-available" style="width:78%"></div><div class="bal-bar-locked" style="width:22%"></div></div>
          <div class="bal-row"><span><span class="bal-dot bal-dot-locked"></span>Montant verrouillé</span><strong>406,40 $US</strong></div>
          <div class="bal-row"><span><span class="bal-dot bal-dot-available"></span>Montant disponible</span><strong>1 440,90 $US</strong></div>
          <button class="bal-withdraw-btn">Retirer des fonds</button>
        </div>
      </div>
    </div>
  </div>
</section>

<div class="section-glow"></div>

<!-- ─── GRILLE FONCTIONNALITÉS ─── -->
<div class="sec-rule reveal"><span>Ce qu'il faut savoir</span></div>

<!-- Cinq cards de confiance, a defilement horizontal natif. Tout le
     contenu est ecrit ici : le script n anime que ce qui est deja la.
     Verifications du 2026-12-24, card par card, dans le code produit.
     La card 5 est MASQUEE : webhook/verto.py:146 et :171 avalent les
     deux cas d echec du virement local (bénéficiaire absent, appel
     Verto en erreur) sur un logger, sans passer le retrait a failed ni
     prevenir le marchand. Promettre un suivi complet serait faux. -->
<section class="xp-conf reveal" data-xp-conf>
  <div class="xp-conf-tete">
    <h2>Votre argent est protégé, à chaque étape.</h2>
    <div class="xp-conf-fleches">
      <button type="button" class="xp-conf-fl" data-xp-conf-prec aria-label="Cards précédentes" disabled>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>
      </button>
      <button type="button" class="xp-conf-fl" data-xp-conf-suiv aria-label="Cards suivantes">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>
      </button>
    </div>
  </div>
  <div class="xp-conf-piste" data-xp-conf-piste tabindex="0" role="group" aria-label="Cinq garanties, faites défiler horizontalement">
    <article class="xp-cc xp-cc-1">
      <header><h3>Vous savez où est votre argent.</h3><p>Montant disponible et montant verrouillé, séparés et toujours visibles.</p></header>
      <div class="xp-cc-scene">
        <div class="xp-cc-pan">
          <span class="xp-cc-k">Solde principal</span>
          <strong class="xp-cc-total xp-num">1 847,30 USD</strong>
          <div class="xp-cc-duo">
            <div><span class="xp-cc-k">Montant disponible</span><b class="xp-num" data-xp-cc-dispo>1 440,90 USD</b></div>
            <div><span class="xp-cc-k">Montant verrouillé</span><b class="xp-num" data-xp-cc-verr>406,40 USD</b></div>
          </div>
          <div class="xp-cc-jauge" aria-hidden="true"><i data-xp-cc-jauge style="width:78%"></i></div>
          <span class="xp-cc-btn">Retirer des fonds</span>
        </div>
      </div>
    </article>
    <article class="xp-cc xp-cc-2">
      <header><h3>Chaque paiement par carte est contrôlé.</h3><p>Stripe Radar analyse le risque, et 3D Secure vérifie le client si nécessaire.</p></header>
      <div class="xp-cc-scene">
        <div class="xp-cc-pan xp-cc-flux">
          <div class="xp-cc-et" data-xp-cc-et="0"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>Paiement par carte</b><small>Le client règle sur la page Stripe</small></span></div>
          <div class="xp-cc-et" data-xp-cc-et="1"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>3D Secure</b><small>Vérification du client, si nécessaire</small></span></div>
          <div class="xp-cc-et" data-xp-cc-et="2"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>Analyse Stripe Radar</b><small>Évaluation du risque sur la charge</small></span></div>
          <div class="xp-cc-et" data-xp-cc-et="3"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>Payé</b><small>Statut réel du produit</small></span></div>
        </div>
      </div>
    </article>
    <article class="xp-cc xp-cc-3">
      <header><h3>Vous seul ouvrez votre compte.</h3><p>Clé d'accès, double authentification ou connexion Google.</p></header>
      <div class="xp-cc-scene xp-cc-tel-scene">
        <div class="xp-cc-tel">
          <div class="xp-cc-tel-ec">
            <img class="xp-cc-tel-logo" src="/assets/xepay-logo.svg" alt="Xepay">
            <span class="xp-cc-tel-t">Connexion</span>
            <span class="xp-cc-tel-b xp-cc-tel-b1" data-xp-cc-passkey>Continuer avec une clé d'accès</span>
            <span class="xp-cc-tel-ou">ou</span>
            <span class="xp-cc-tel-b">Continuer avec Google</span>
            <span class="xp-cc-tel-b">Code à usage unique</span>
          </div>
        </div>
      </div>
    </article>
    <article class="xp-cc xp-cc-4">
      <header><h3>Déléguez sans donner toutes les clés.</h3><p>De lecteur à administrateur, chacun voit et fait ce que vous autorisez.</p></header>
      <div class="xp-cc-scene">
        <div class="xp-cc-pan">
          <div class="xp-cc-eq-tete"><span>Équipe</span><span class="xp-cc-eq-inv">+ Inviter</span></div>
          <div class="xp-cc-eq-h"><span>Membre</span><span>Rôle</span></div>
          <div class="xp-cc-eq"><span class="xp-cc-eq-n"><i>A</i>Aminata D.</span><span class="xp-cc-eq-r">Owner</span></div>
          <div class="xp-cc-eq"><span class="xp-cc-eq-n"><i>K</i>Kwame A.</span><span class="xp-cc-eq-r" data-xp-cc-role>Manager</span></div>
          <div class="xp-cc-eq"><span class="xp-cc-eq-n"><i>S</i>Sophie L.</span><span class="xp-cc-eq-r">Lecteur</span></div>
        </div>
      </div>
    </article>
    <article class="xp-cc xp-cc-5" hidden data-xp-cc-masquee>
      <header><h3>Suivez chaque retrait.</h3><p>De votre solde à votre banque locale, avec l'historique complet.</p></header>
      <div class="xp-cc-scene">
        <div class="xp-cc-pan xp-cc-flux">
          <div class="xp-cc-et"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>Solde</b><small>Montant disponible</small></span></div>
          <div class="xp-cc-et"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>Retrait demandé</b><small>processing</small></span></div>
          <div class="xp-cc-et"><span class="xp-cc-pt" aria-hidden="true"></span><span><b>Banque locale</b><small>F CFA, zone UEMOA</small></span></div>
        </div>
      </div>
    </article>
  </div>
  <div class="xp-conf-doola">
    <h3>Pas encore de société américaine ? On vous accompagne.</h3>
    <p>C'est le point de passage obligatoire pour encaisser et retirer sur Xepay. Formez votre LLC via doola, notre partenaire, directement depuis vos paramètres Xepay.</p>
  </div>
</section>

<!-- ─── CTA finale (marketing/cta.js, maquettes/cta/index.html) ─── -->
${ctaSectionHtml()}
</div>
`;
}

// Étoffe de cuivre derrière la hero (marketing/heroEtoffe.js). Chargée en
// import DYNAMIQUE et seulement après le premier rendu : le module compile
// deux shaders et construit un maillage de 31 265 sommets, et le titre de
// la hero n'a pas à attendre ça. Sans WebGL2, monterEtoffe rend une
// fonction vide et la hero reste exactement comme avant.
function mountEtoffeHero(root) {
  const hero = root.querySelector(".hero");
  const blocTexte = root.querySelector(".hero-text");
  if (!hero || !blocTexte) return () => {};

  let arreter = null;
  let annule = false;
  requestAnimationFrame(() => {
    import("/marketing/heroEtoffe.js")
      .then(({ monterEtoffe }) => {
        // La route a pu changer pendant le chargement du module : sans ce
        // garde-fou, le canvas serait créé dans une section déjà détachée
        // et aucun cleanup ne viendrait jamais le retirer.
        if (annule) return;
        arreter = monterEtoffe(hero, blocTexte);
      })
      .catch((err) => console.error("[heroEtoffe] non chargée :", err));
  });

  return function cleanup() {
    annule = true;
    if (arreter) arreter();
    arreter = null;
  };
}

// Produits (maquettes/produits/index.html) : le HTML montre déjà l'état
// final de chaque carte, ce bloc fait seulement circuler l'impulsion
// d'une carte à l'autre pendant que la section est visible - portage à
// l'identique du <script> de la maquette autonome, juste scopé à `root`
// (pas à `document`) et avec un cleanup qui invalide la boucle en cours
// (jeton `tour`) au lieu de laisser un setTimeout orphelin courir après
// un changement de route.
function mountProduits(root) {
  const S = root.querySelector("#xpr");
  if (!S) return () => {};
  const K = [...S.querySelectorAll(".xpr-card")];
  const so = S.querySelector("#xpr-so");
  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  const att = (ms) => new Promise((r) => setTimeout(r, ms));
  const f = (v) => v.toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+,)/g, " ") + " USD";
  const c = (x) => Math.round((x + 1e-9) * 100) / 100;
  let tour = 0;
  let vu = false;
  const D = 5200;
  const P = (i) => D * (0.02 + (i + 0.5) / K.length * 0.96);

  async function arrive(i, ok) {
    await att(P(i));
    if (!ok()) return;
    const k = K[i];
    k.classList.add("xpr-tap");
    await att(170);
    k.classList.remove("xpr-tap");
    if (!ok()) return;
    k.classList.remove("xpr-av");
    if (i === 0 && so) {
      for (let n = 1; n <= 22 && ok(); n++) {
        so.textContent = f(11840 + 640 * (1 - (1 - n / 22) ** 3));
        await att(30);
      }
    }
  }

  async function joue() {
    const moi = ++tour;
    const ok = () => moi === tour;
    K.forEach((k) => k.classList.add("xpr-av"));
    if (so) so.textContent = f(11840);
    await att(700);
    if (!ok()) return;
    S.querySelectorAll(".xpr-im2 path").forEach((p) =>
      p.animate(
        [{ strokeDashoffset: 6, opacity: 1 }, { strokeDashoffset: -101, opacity: 1 }],
        { duration: D, easing: "linear" }
      )
    );
    K.forEach((_, i) => arrive(i, ok));
    await att(D + 4200);
    if (ok() && vu) joue();
  }

  function fin() {
    tour++;
    K.forEach((k) => k.classList.remove("xpr-av", "xpr-tap"));
    if (so) so.textContent = f(12480);
    S.querySelectorAll(".xpr-im2 path").forEach((p) => p.getAnimations().forEach((a) => a.cancel()));
  }

  const io = new IntersectionObserver(
    (e) => {
      const v = e[e.length - 1].isIntersecting;
      if (v === vu) return;
      vu = v;
      if (calme.matches) return;
      v ? joue() : fin();
    },
    { threshold: 0.2 }
  );
  io.observe(S);

  return function cleanup() {
    tour++;
    vu = false;
    io.disconnect();
  };
}

export function mount(root) {
  const cleanupProduits = mountProduits(root);
  const cleanupEtoffe = mountEtoffeHero(root);
  const cleanupGlobe = mountGlobe(root);
  const cleanupArchitecture = mountArchitecture(root);
  const cleanupTheme = mountTrajetTheme(root);
  const cleanupSim = mountSimulateur(root);
  const cleanupConf = mountConfiance(root);
  const cleanupDev = mountDevises(root);
  const cleanupPayments = mountPayments(root);
  const cleanupTransactions = mountTransactions(root);
  const cleanupCta = mountCta(root);
  return function cleanupAll() {
    cleanupProduits();
    cleanupEtoffe();
    cleanupGlobe();
    cleanupArchitecture();
    cleanupTheme();
    cleanupSim();
    cleanupConf();
    cleanupDev();
    cleanupPayments();
    cleanupTransactions();
    cleanupCta();
  };
}
