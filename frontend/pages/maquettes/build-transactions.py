#!/usr/bin/env python3
"""Construit l'aperçu de la maquette "Suivez chaque paiement" (panneau).

Rien n'est intégré au site : cette maquette ne vit que dans apercu.html
tant qu'elle n'est pas validée.

Les douze lignes sont fictives (example.com) mais les colonnes, leur
ordre, leurs intitulés, les statuts, les filtres et les formats viennent
tous de frontend/pages/spa/views/transactions.js - relus avant écriture,
jamais reconstitués de mémoire.

Usage : python3 frontend/pages/maquettes/build-transactions.py
"""
import pathlib
import re

ICI = pathlib.Path(__file__).resolve().parent
PAGES = ICI.parent

# Les 12 colonnes réelles du mode Paiements : updateTableHead(),
# branche currentType === "payment" (transactions.js, vers la ligne 372).
# L'ordre et les intitulés sont repris au mot près.
COLONNES = [
    ("Client", "cli"),
    ("Moyen de paiement", "moy"),
    ("Type", "typ"),
    ("Montant brut", "num"),
    ("Commission globale", "num"),
    ("Commission Xepay", "num"),
    ("Frais Stripe", "num"),
    ("Montant net marchand", "num"),
    ("Créé le", "dat"),
    ("Disponible le", "dat"),
    ("Statut", "st"),
    ("Actions", "act"),
]

# Les chips de statut du produit (transactions.js, vers la ligne 81). Le
# libellé et la valeur sont ceux du balisage réel. Pas de "Remboursés" ni
# de "En échec" : ce sont les KPI cliquables, une autre rangée.
FILTRES = [("", "Tous"), ("paid", "Réussi"), ("pending", "En attente"), ("expired", "Échoué")]

# statusMap (transactions.js:314) : seule source des libellés affichés.
STATUTS = {"paid": "Payé", "pending": "En attente", "expired": "Échoué", "refunded": "Remboursé"}
# statusBadgeClass() : paid -> succès, pending -> avertissement, le reste -> danger.
TON = {"paid": "ok", "pending": "wa", "expired": "ko", "refunded": "ko"}

# client, moyen (fichier svg), moyen (libellé), type, brut, commission
# globale, part Xepay, frais Stripe, créé le, disponible le, statut.
# Tout est en USD : formatMontant() convertit CHAQUE montant dans la
# devise d'affichage unique de l'utilisateur (core/currency.js), le
# produit ne mélange jamais deux devises dans une colonne de montants.
LIGNES = [
    ("awa@example.com",      "visa",       "Visa",       "Lien",        58.00, 2.44, 1.00, 1.44, "24 déc. 2026 14:32", "26 déc. 2026 14:32", "paid"),
    ("koffi@example.com",    "mastercard", "Mastercard", "Facture",     25.00, 1.33, 0.50, 0.83, "24 déc. 2026 11:08", "26 déc. 2026 11:08", "paid"),
    ("yao@example.com",      "mastercard", "Mastercard", "Abonnement",  72.00, 2.98, 1.20, 1.78, "23 déc. 2026 19:51", None,                 "expired"),
    ("ines@example.com",     "apple-pay",  "Apple Pay",  "Lien",        33.00, 1.66, 0.66, 1.00, "23 déc. 2026 16:20", "25 déc. 2026 16:20", "refunded"),
    ("omar@example.com",     "link",       "Link",       "Facture",     34.00, 1.70, 0.68, 1.02, "23 déc. 2026 09:44", "25 déc. 2026 09:44", "paid"),
    ("fatou@example.com",    "cashapp",    "Cash App",   "Lien",       120.00, 4.78, 2.40, 2.38, "22 déc. 2026 21:13", None,                 "pending"),
    ("mariam@example.com",   "visa",       "Visa",       "Abonnement",  49.00, 2.11, 0.98, 1.13, "22 déc. 2026 15:02", "24 déc. 2026 15:02", "paid"),
    ("ibrahim@example.com",  "google-pay", "Google Pay", "Lien",        16.50, 0.96, 0.33, 0.63, "22 déc. 2026 10:37", "24 déc. 2026 10:37", "paid"),
    ("adjoa@example.com",    "mastercard", "Mastercard", "Facture",    210.00, 8.05, 4.20, 3.85, "21 déc. 2026 18:26", "23 déc. 2026 18:26", "paid"),
    ("seydou@example.com",   "visa",       "Visa",       "Lien",        87.40, 3.57, 1.75, 1.82, "21 déc. 2026 13:19", "23 déc. 2026 13:19", "paid"),
    ("nafi@example.com",     "link",       "Link",       "Abonnement",  42.00, 1.90, 0.84, 1.06, "20 déc. 2026 20:05", "22 déc. 2026 20:05", "paid"),
    ("boubacar@example.com", "apple-pay",  "Apple Pay",  "Facture",     64.75, 2.70, 1.30, 1.40, "20 déc. 2026 08:48", "22 déc. 2026 08:48", "paid"),
]

DEVISE = "USD"


def montant(v):
    """formatMoney() de core/currency.js : fr-FR, deux décimales, code de
    la devise en suffixe. L'espace des milliers est une fine insécable et
    celle d'avant le code une insécable, comme le rend toLocaleString."""
    return f"{v:,.2f}".replace(",", " ").replace(".", ",") + " " + DEVISE


def verifier():
    """La cohérence arithmétique de chaque ligne, et la répartition des
    statuts demandée : surtout Payé, un de chaque pour le reste."""
    for l in LIGNES:
        brut, glob, xep, fee = l[4], l[5], l[6], l[7]
        assert abs(xep + fee - glob) < 0.005, f"{l[0]} : {xep} + {fee} != {glob}"
        assert brut > glob, l[0]
    compte = {s: sum(1 for l in LIGNES if l[10] == s) for s in STATUTS}
    assert compte == {"paid": 9, "pending": 1, "expired": 1, "refunded": 1}, compte
    # "Disponible le" est vide exactement là où le produit le laisse vide :
    # aucune date de mise à disposition sur un paiement non abouti.
    assert {l[10] for l in LIGNES if l[9] is None} == {"expired", "pending"}
    # Les moyens de paiement doivent exister dans paymentMethodIcon().
    src = (PAGES / "spa" / "views" / "transactions.js").read_text(encoding="utf-8")
    for l in LIGNES:
        assert f'/assets/{l[1]}.svg' in src, f"{l[1]} absent de paymentMethodIcon()"
        assert (PAGES / "assets" / f"{l[1]}.svg").exists(), f"{l[1]}.svg manquant"
    # Les types viennent de paymentSourceLabel.
    for l in LIGNES:
        assert f'"{l[3]}"' in src, f"type {l[3]} absent de paymentSourceLabel"
    return compte


def lignes_html():
    out = []
    for i, l in enumerate(LIGNES):
        cli, svg, moy, typ, brut, glob, xep, fee, cree, dispo, st = l
        net = round(brut - glob, 2)
        cells = [
            f'<td class="xtr-cli"><span class="xtr-mail">{cli}</span></td>',
            f'<td class="xtr-moy"><img src="../assets/{svg}.svg" alt="" loading="lazy">{moy}</td>',
            f'<td>{typ}</td>',
            f'<td class="xtr-num">{montant(brut)}</td>',
            f'<td class="xtr-num">{montant(glob)}</td>',
            f'<td class="xtr-num">{montant(xep)}</td>',
            f'<td class="xtr-num">{montant(fee)}</td>',
            f'<td class="xtr-num xtr-net">{montant(net)}</td>',
            f'<td class="xtr-dat">{cree}</td>',
            f'<td class="xtr-dat">{dispo if dispo else "-"}</td>',
            f'<td class="xtr-st"><span class="xtr-pill xtr-pill--{TON[st]}">{STATUTS[st]}</span></td>',
            '<td class="xtr-act"><span class="xtr-dots" aria-hidden="true">···</span></td>',
        ]
        out.append(f'<tr data-xtr-st="{st}" style="--i:{i}">' + "".join(cells) + "</tr>")
    return "\n        ".join(out)


def main():
    compte = verifier()
    tokens = re.search(r":root\s*\{(.*?)\}", (PAGES / "marketing.css").read_text(encoding="utf-8"), re.S).group(1)

    thead = "".join(
        f'<th class="xtr-{k}">{nom}</th>' if k in ("cli", "st", "act", "num") else f'<th>{nom}</th>'
        for nom, k in COLONNES
    )
    chips = "".join(
        f'<button class="xtr-chip{" is-on" if v == "" else ""}" data-xtr-chip="{v}">{lab}</button>'
        for v, lab in FILTRES
    )
    # Les lignes se révèlent une à une : une règle par rang, pour que
    # l'état SANS JavaScript reste le tableau complet.
    reveal = "\n".join(
        f'.xtr[data-xtr-rows="{n}"] tbody tr:nth-child(-n+{n}) {{ opacity: 1; transform: none; }}'
        for n in range(1, len(LIGNES) + 1)
    )

    scene = SCENE
    for cle, val in (("__THEAD__", thead), ("__CHIPS__", chips),
                     ("__ROWS__", lignes_html()), ("__NROWS__", str(len(LIGNES)))):
        assert cle in scene, cle
        scene = scene.replace(cle, val)

    page = (TEMPLATE.replace("__SCENE__", scene)
                    .replace("__MODULE__", MODULE)
                    .replace("__STYLE__", STYLE_MAQUETTE))
    for cle, val in (
        ("__TOKENS__", tokens.strip()),
        ("__REVEAL__", reveal),
        ("__NROWS__", str(len(LIGNES))),
    ):
        assert cle in page, cle
        page = page.replace(cle, val)

    sortie = ICI / "apercu.html"
    sortie.write_text(page, encoding="utf-8")

    rendu = sortie.read_text(encoding="utf-8")
    assert rendu.count("<tr data-xtr-st=") == 2 * len(LIGNES), rendu.count("<tr data-xtr-st=")
    # "<thead>" commence lui aussi par "<th" : on exige le délimiteur,
    # sinon le compte est faussé de deux et le contrôle ne prouve rien.
    entetes = re.findall(r"<th[ >]", rendu)
    assert len(entetes) == 2 * len(COLONNES), len(entetes)
    # Les trois éléments supprimés ne doivent plus exister NULLE PART, mais
    # le mot "orange" apparaît légitimement dans un commentaire qui dit
    # justement qu'il n'y en a plus : on contrôle le code, pas la prose.
    code = re.sub(r"/\*.*?\*/", "", rendu, flags=re.S)
    code = re.sub(r"(?m)^\s*//.*$", "", code)
    for interdit in ("laptop", "xqt-", "xpf-", "linear-gradient(205deg", "#7c3907"):
        assert interdit not in code, f"reste de l'ancienne maquette : {interdit}"
    for mot in ("en direct", "temps réel"):
        assert mot not in rendu.lower(), mot
    print(f"apercu.html — {len(rendu) // 1024} Ko")
    print(f"  {len(COLONNES)} colonnes : {', '.join(n for n, _ in COLONNES)}")
    print(f"  {len(LIGNES)} lignes, statuts {compte}, tout en {DEVISE}")
    print(f"  filtres : {', '.join(lab for _, lab in FILTRES)}")

    for nom, taille in integrer(scene, MODULE, reveal):
        print(f"  site -> {nom} ({taille} o)")


SCENE = r"""<div class="xtr" data-xtr-scene data-xtr-rows="__NROWS__" role="img"
     aria-label="Tableau des paiements Xepay : douze paiements apparaissent l'un après l'autre, puis la liste est filtrée sur les paiements échoués, avant de revenir à tous les paiements. Les colonnes Client et Statut restent visibles pendant que les colonnes du milieu défilent.">
  <div class="xtr-stagewrap">
    <svg class="xtr-cursor" viewBox="0 0 17 17" aria-hidden="true"><path d="M1.5 1.2 14 8.6l-5.3.9-2.4 5z" fill="#0f1115" stroke="#fff" stroke-width="1.3" stroke-linejoin="round"/></svg>
    <div class="xtr-panel">
      <div class="xtr-top">
        <div>
          <div class="xtr-title">Transactions</div>
          <div class="xtr-sub">Historique de tous vos paiements</div>
        </div>
        <div class="xtr-tools">
          <span class="xtr-icbtn" aria-hidden="true"><svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M14 8a6 6 0 1 1-1.8-4.3"/><path d="M14 2v3.4h-3.4"/></svg></span>
          <span class="xtr-btn"><svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2v8"/><path d="M4.7 7 8 10.3 11.3 7"/><path d="M2.5 13.5h11"/></svg>Export</span>
        </div>
      </div>
      <div class="xtr-chips">__CHIPS__</div>
      <div class="xtr-scroll" data-xtr-scroll>
        <table class="xtr-table">
          <thead><tr>__THEAD__</tr></thead>
          <tbody>
        __ROWS__
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>"""


MODULE = r"""// Animation de la maquette. Discrète et bornée : les lignes arrivent, le
// curseur clique un filtre, le milieu du tableau défile, puis ça reprend.
//
// L'état posé dans le balisage est l'état FINAL - douze lignes, filtre
// "Tous". La classe .is-anim n'est ajoutée que si l'animation va vraiment
// jouer, donc sans JavaScript ou en animations réduites, le tableau
// s'affiche complet et figé.
function monterTableau(scene) {
  const N = parseInt(scene.dataset.xtrRows, 10);
  const chips = [...scene.querySelectorAll('[data-xtr-chip]')];
  const lignes = [...scene.querySelectorAll('tbody tr')];
  const scroll = scene.querySelector('[data-xtr-scroll]');
  const curseur = scene.querySelector('.xtr-cursor');
  const calme = matchMedia('(prefers-reduced-motion: reduce)');
  if (calme.matches) return () => {};

  const attendre = (ms) => new Promise((r) => setTimeout(r, ms));
  let id = 0, visible = false;

  const poser = (filtre) => {
    scene.dataset.xtrFilter = filtre || 'tous';
    chips.forEach((c) => c.classList.toggle('is-on', c.dataset.xtrChip === filtre));
    // Un vrai filtre retire les lignes ; la hauteur du panneau ne bouge
    // pas pour autant, elle est figée sur .xtr-scroll.
    lignes.forEach((l) => { l.hidden = Boolean(filtre) && l.dataset.xtrSt !== filtre; });
  };

  const viser = async (el, arrete) => {
    const a = scene.getBoundingClientRect(), b = el.getBoundingClientRect();
    curseur.style.opacity = '1';
    curseur.style.transform = `translate(${b.left - a.left + b.width / 2}px, ${b.top - a.top + b.height / 2}px)`;
    await attendre(620);
    if (arrete()) return;
    curseur.classList.add('is-click');
    await attendre(80);
    curseur.classList.remove('is-click');
  };

  // arrete : le test de sortie de la boucle appelante. Sans lui, cette
  // animation de défilement poursuivait ses requestAnimationFrame APRÈS
  // la sortie de l'écran - les await de jouer() se gardent tout seuls,
  // mais pas une boucle rAF imbriquée.
  const glisser = async (vers, duree, arrete) => {
    const depart = scroll.scrollLeft, delta = vers - depart, t0 = performance.now();
    return new Promise((fin) => {
      const pas = (t) => {
        if (arrete()) return fin();
        const k = Math.min(1, (t - t0) / duree);
        scroll.scrollLeft = depart + delta * (k < .5 ? 2 * k * k : 1 - 2 * (1 - k) * (1 - k));
        k < 1 ? requestAnimationFrame(pas) : fin();
      };
      requestAnimationFrame(pas);
    });
  };

  async function jouer() {
    const moi = ++id;
    const arrete = () => moi !== id;
    scene.classList.add('is-anim');

    while (!arrete()) {
      poser('');
      scroll.scrollLeft = 0;
      scene.dataset.xtrRows = '0';
      curseur.style.opacity = '0';
      await attendre(500);
      if (arrete()) return;

      // 1. les lignes apparaissent l'une après l'autre
      for (let n = 1; n <= N; n++) {
        scene.dataset.xtrRows = String(n);
        await attendre(110);
        if (arrete()) return;
      }
      await attendre(700);
      if (arrete()) return;

      // 2. le curseur passe sur CHAQUE filtre, dans l'ordre du balisage,
      //    et le tableau se filtre réellement à chacun. La liste est lue
      //    dans le DOM : en ajouter ou en retirer un ne demande pas de
      //    retoucher l'animation.
      for (const chip of chips.slice(1)) {
        await viser(chip, arrete);
        if (arrete()) return;
        poser(chip.dataset.xtrChip);
        await attendre(1400);
        if (arrete()) return;
      }

      // 3. il revient sur tous les paiements
      const tous = chips[0];
      if (tous) {
        await viser(tous, arrete);
        if (arrete()) return;
        poser(tous.dataset.xtrChip);
      }
      curseur.style.opacity = '0';
      await attendre(500);
      if (arrete()) return;

      // puis les colonnes du milieu défilent un peu, et la boucle reprend
      const course = Math.max(0, scroll.scrollWidth - scroll.clientWidth);
      if (course > 8) {
        await glisser(Math.min(course, course * .72), 1500, arrete);
        if (arrete()) return;
        await attendre(900);
        if (arrete()) return;
        await glisser(0, 1100, arrete);
      }
      await attendre(900);
    }
  }

  // jouer() est asynchrone : sans ce garde-fou, la moindre exception
  // devient une promesse rejetée que personne n'écoute et la maquette se
  // fige sur son état de départ, sans le moindre message.
  const lancer = () => { jouer().catch((e) => console.error('[maquette transactions]', e)); };

  const io = new IntersectionObserver((entries) => {
    const vu = entries.some((e) => e.isIntersecting);
    if (vu === visible) return;
    visible = vu;
    // Incrémenter id suffit à sortir de la boucle : chaque await vérifie
    // au réveil, donc aucun minuteur ne survit à la sortie de l'écran.
    if (vu) lancer(); else id++;
  }, { threshold: .15 });
  io.observe(scene);

  return () => {
    id++;
    io.disconnect();
    scene.classList.remove('is-anim');
    poser('');
    scene.dataset.xtrRows = String(N);
  };
}
"""



# ── Intégration au site ──────────────────────────────────────────────
DEBUT_CSS = "/* >>> MAQUETTE TRANSACTIONS — généré par maquettes/build-transactions.py */"
FIN_CSS = "/* <<< MAQUETTE TRANSACTIONS */"
DEBUT_HTML = "<!-- >>> MAQUETTE TRANSACTIONS — généré par maquettes/build-transactions.py -->"
FIN_HTML = "<!-- <<< MAQUETTE TRANSACTIONS -->"


def style_site(reveal):
    """Le bloc .xtr- de l'aperçu, plus ce que seul le site requiert : la
    maquette y vit dans .feature-inner, plafonné à 760 px, trop étroit
    pour douze colonnes - elle déborde donc des deux côtés au-delà de
    1240 px de fenêtre, comme les autres maquettes de la vue."""
    bloc = STYLE_MAQUETTE.replace("__REVEAL__", reveal).strip()
    return f"""{DEBUT_CSS}
{bloc}

/* Dans la vue, la maquette est enfermée dans .feature-inner (760 px). Au
   delà de 1240 px de fenêtre elle déborde de 170 px de chaque côté, comme
   les maquettes voisines : douze colonnes denses n'ont rien à faire dans
   760 px. En dessous, le panneau prend la largeur disponible et c'est le
   tableau qui défile. */
.xtr {{ margin-top: 26px; text-align: left; }}
@media (min-width: 1240px) {{ .xtr {{ margin-inline: -170px; }} }}
{FIN_CSS}"""


def integrer(scene, module, reveal):
    remplacements = []

    # 1. la feuille de style
    css_path = PAGES / "marketing.css"
    css = css_path.read_text(encoding="utf-8")
    neuf = style_site(reveal)
    if DEBUT_CSS in css:
        i, j = css.index(DEBUT_CSS), css.index(FIN_CSS) + len(FIN_CSS)
        css = css[:i] + neuf + css[j:]
    else:
        css = css.rstrip() + "\n\n" + neuf + "\n"
    css_path.write_text(css, encoding="utf-8")
    remplacements.append(("marketing.css", len(neuf)))

    # 2. le balisage de la vue
    vue_path = PAGES / "marketing" / "views" / "fonctionnalite.js"
    vue = vue_path.read_text(encoding="utf-8")
    bloc = DEBUT_HTML + "\n" + scene.strip() + "\n" + FIN_HTML
    assert DEBUT_HTML in vue, (
        "bornes absentes de fonctionnalite.js : poser "
        f"{DEBUT_HTML} et {FIN_HTML} dans #transactions-en-direct"
    )
    i, j = vue.index(DEBUT_HTML), vue.index(FIN_HTML) + len(FIN_HTML)
    vue = vue[:i] + bloc + vue[j:]
    vue_path.write_text(vue, encoding="utf-8")
    # Le gabarit de la vue doit rester littéral, sinon generate-seo-pages.py
    # ne sait plus le synchroniser.
    gab = re.search(r"return `(.*)`;", vue, re.S).group(1)
    assert "${" not in gab, "interpolation introduite dans le gabarit de la vue"
    remplacements.append(("views/fonctionnalite.js", len(bloc)))

    # 3. le module
    mod_path = PAGES / "marketing" / "txnFlow.js"
    mod_path.write_text(
        "// Généré par maquettes/build-transactions.py — ne pas modifier à la main.\n"
        "// Toute retouche se fait dans le script, qui réécrit aussi l'aperçu local,\n"
        "// pour que les deux copies ne puissent pas diverger.\n"
        + module.strip().replace("function monterTableau(", "export function mountTxnFlow(")
        + "\n",
        encoding="utf-8",
    )
    remplacements.append(("marketing/txnFlow.js", mod_path.stat().st_size))
    return remplacements

STYLE_MAQUETTE = r"""/* ── MAQUETTE "SUIVEZ CHAQUE PAIEMENT" ──────────────────────────────
   Un panneau, pas un appareil : pas de cadre d'ordinateur, pas de
   téléphone, pas de fond orange. Le panneau est posé sur le fond clair
   de la page avec une ombre large et douce.
   Cuivre (--gold-deep) UNIQUEMENT sur le filtre actif et les liens. */
.xtr { container-type: inline-size; font-family: var(--font-body); color: var(--text); }
.xtr-panel { border-radius: 14px; background: var(--bg); box-shadow: 0 40px 80px -36px rgba(15,17,21,.28), 0 2px 6px rgba(15,17,21,.04); overflow: hidden; }

.xtr-top { display: flex; align-items: center; gap: 14px; padding: 18px 20px 14px; }
.xtr-title { font-size: 17px; font-weight: 800; letter-spacing: -.02em; }
.xtr-sub { font-size: 12.5px; color: var(--muted); }
.xtr-tools { margin-left: auto; display: flex; align-items: center; gap: 8px; }
/* "Actualiser" est une icône seule dans le produit, sans libellé. */
.xtr-icbtn { width: 32px; height: 32px; display: grid; place-items: center; border: 1px solid var(--border); border-radius: 8px; background: var(--bg); color: var(--muted); }
.xtr-btn { display: inline-flex; align-items: center; gap: 6px; height: 32px; padding: 0 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg); font-size: 12.5px; font-weight: 700; color: var(--text); }
.xtr-btn svg, .xtr-icbtn svg { display: block; }

.xtr-chips { display: flex; gap: 6px; padding: 0 20px 14px; flex-wrap: wrap; }
.xtr-chip { padding: 5px 12px; border: 1px solid var(--border); border-radius: 999px; background: var(--bg); font-family: inherit; font-size: 12px; font-weight: 600; color: var(--muted); white-space: nowrap; transition: background .25s, color .25s, border-color .25s; }
.xtr-chip.is-on { background: var(--gold-deep); border-color: var(--gold-deep); color: #fff; }

/* Hauteur FIGÉE : les lignes se révèlent dans une place déjà réservée,
   et le filtre en retire sans que le panneau change de taille. */
.xtr-scroll { height: 476px; overflow-x: auto; overflow-y: hidden; border-top: 1px solid var(--border); }
.xtr-table { width: 100%; min-width: 1180px; border-collapse: separate; border-spacing: 0; font-size: 12.5px; }
.xtr-table th, .xtr-table td { height: 37px; padding: 0 12px; text-align: left; border-bottom: 1px solid var(--border); border-right: 1px solid var(--border); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; background: var(--bg); }
.xtr-table th:last-child, .xtr-table td:last-child { border-right: 0; }
.xtr-table th { height: 32px; font-size: 10.5px; font-weight: 700; color: var(--muted2); text-transform: uppercase; letter-spacing: .05em; background: var(--bg-soft); }
.xtr-num { text-align: right; font-variant-numeric: tabular-nums; }
.xtr-table th.xtr-num { text-align: right; }
.xtr-net { font-weight: 700; }
.xtr-dat { color: var(--muted); }
.xtr-moy img { height: 13px; width: auto; max-width: 26px; object-fit: contain; vertical-align: -2px; margin-right: 7px; }
.xtr-mail { color: var(--gold-deep); font-weight: 600; }
.xtr-dots { color: var(--muted2); letter-spacing: 1px; }

/* Client figée à gauche, Statut et Actions figées à droite. L'ombre ne
   vit que sur leur bord intérieur, pour qu'on voie le milieu passer
   dessous. Les en-têtes se figent aux mêmes positions. */
.xtr-table th.xtr-cli, .xtr-table td.xtr-cli { position: sticky; left: 0; z-index: 2; box-shadow: 10px 0 10px -10px rgba(15,17,21,.22); }
.xtr-table th.xtr-st,  .xtr-table td.xtr-st  { position: sticky; right: 54px; z-index: 2; box-shadow: -10px 0 10px -10px rgba(15,17,21,.22); }
.xtr-table th.xtr-act, .xtr-table td.xtr-act { position: sticky; right: 0; z-index: 2; width: 54px; min-width: 54px; text-align: center; padding: 0; }
.xtr-table th.xtr-cli, .xtr-table th.xtr-st, .xtr-table th.xtr-act { z-index: 3; }

.xtr-pill { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; }
.xtr-pill--ok { background: #e8f6ec; color: #15803d; }
.xtr-pill--wa { background: #fdf2dc; color: #a16207; }
.xtr-pill--ko { background: #fdeaea; color: var(--red); }

/* État de départ = tableau complet. Le module pose .is-anim pour jouer,
   donc sans JavaScript, ou en animations réduites, les douze lignes sont
   là, filtre sur "Tous". */
.xtr.is-anim tbody tr { opacity: 0; transform: translateY(-4px); transition: opacity .3s, transform .3s; }
__REVEAL__
.xtr tbody tr[hidden] { display: none; }

/* Le curseur de la démonstration. Il ne sert qu'à montrer le clic. */
.xtr-cursor { position: absolute; top: 0; left: 0; width: 17px; height: 17px; margin: -2px 0 0 -2px; opacity: 0; pointer-events: none; z-index: 20; transition: transform .55s cubic-bezier(.3,.7,.2,1), opacity .25s; }
.xtr-cursor::after { content: ""; position: absolute; inset: -9px; border-radius: 50%; border: 2px solid var(--gold-deep); opacity: 0; transform: scale(.4); }
.xtr-cursor.is-click::after { animation: xtr-ping .45s ease-out; }
@keyframes xtr-ping { from { opacity: .55; transform: scale(.4); } to { opacity: 0; transform: scale(1.1); } }
.xtr-stagewrap { position: relative; }

@container (max-width: 560px) {
  /* 360 px : Client et Statut restent visibles, le milieu défile au
     doigt. Le panneau ne déborde jamais - c'est .xtr-scroll qui défile,
     pas la page. */
  .xtr-top { flex-wrap: wrap; padding: 14px 14px 10px; }
  .xtr-title { font-size: 15px; }
  .xtr-sub { display: none; }
  .xtr-chips { padding: 0 14px 12px; }
  .xtr-chip { padding: 4px 9px; font-size: 11px; }
  .xtr-scroll { height: 452px; -webkit-overflow-scrolling: touch; }
  .xtr-table { font-size: 11.5px; }
  .xtr-table th, .xtr-table td { padding: 0 9px; }
  .xtr-table th.xtr-st, .xtr-table td.xtr-st { right: 0; }
  /* Actions sort du champ : à 360 px, trois colonnes figées ne laissent
     plus rien à faire défiler au milieu. */
  .xtr-table th.xtr-act, .xtr-table td.xtr-act { display: none; }
}

@media (prefers-reduced-motion: reduce) {
  .xtr *, .xtr *::before, .xtr *::after { animation: none !important; transition: none !important; }
}
"""


TEMPLATE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aperçu — Suivez chaque paiement</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
:root { __TOKENS__ }
* { box-sizing: border-box; }
body { margin: 0; font-family: var(--font-body); background: var(--bg-soft); color: var(--text); -webkit-font-smoothing: antialiased; }
header { position: sticky; top: 0; z-index: 90; padding: 14px 22px; background: #fff; border-bottom: 1px solid var(--border); }
header b { color: var(--gold-deep); }
header p { margin: 5px 0 0; font-size: 13px; color: var(--muted); }
#diag { margin-top: 8px; font-size: 12px; display: flex; gap: 18px; flex-wrap: wrap; }
#diag b { color: var(--muted); font-weight: 600; }
#etat { margin-top: 5px; font-size: 12px; font-weight: 700; color: var(--gold-deep); font-variant-numeric: tabular-nums; }
.ap-h { margin: 26px 22px 0; font-size: 12px; font-weight: 800; letter-spacing: .08em; color: var(--muted2); }
.ap-frame { margin: 10px 22px 26px; width: max-content; max-width: calc(100vw - 44px); border: 1px solid var(--border); border-radius: 12px; background: var(--bg-soft); overflow: hidden; }
.ap-w { overflow-x: hidden; padding: 30px 22px; }
.ap-w--d { width: 1200px; }
.ap-w--m { width: 360px; padding: 18px 14px; }

__STYLE__
</style></head>
<body>
<header><b>Aperçu local — rien n'est intégré au site, rien n'est poussé.</b>
<p>Deux largeurs. La ligne d'état suit l'animation ; toute erreur JavaScript y apparaît.</p>
<div id="diag"></div><div id="etat">…</div>
</header>

<h2 class="ap-h">DESKTOP — 1200 px</h2>
<div class="ap-frame"><div class="ap-w ap-w--d">__SCENE__</div></div>

<h2 class="ap-h">MOBILE — 360 px</h2>
<div class="ap-frame"><div class="ap-w ap-w--m">__SCENE__</div></div>

<script type="module">
__MODULE__

const scenes = [...document.querySelectorAll('[data-xtr-scene]')];
const arrets = scenes.map((s) => monterTableau(s));

const erreurs = [];
addEventListener('error', (e) => erreurs.push(e.message));
addEventListener('unhandledrejection', (e) => erreurs.push('promesse rejetée : ' + e.reason));

document.getElementById('diag').innerHTML = [
  ['Réduire les animations', matchMedia('(prefers-reduced-motion: reduce)').matches ? 'ACTIF — tableau fixe attendu' : 'inactif'],
  ['débordement horizontal de la page', document.documentElement.scrollWidth > document.documentElement.clientWidth ? 'OUI' : 'non'],
  ['colonnes', document.querySelectorAll('.ap-w--d thead th').length],
  ['lignes', document.querySelectorAll('.ap-w--d tbody tr').length],
].map(([k, v]) => `<div><b>${k}</b> : ${v}</div>`).join('');

setInterval(() => {
  document.getElementById('etat').textContent = scenes.map((s, i) => {
    const f = s.dataset.xtrFilter || 'tous';
    const vis = [...s.querySelectorAll('tbody tr')].filter((r) => !r.hidden).length;
    return `${i ? 'mobile' : 'desktop'} : ${s.dataset.xtrRows}/__NROWS__ lignes · filtre ${f} · ${vis} visibles`;
  }).join('   |   ') + (erreurs.length ? '   ⚠ ' + erreurs[0] : '');
}, 200);
</script>
</body></html>"""

if __name__ == "__main__":
    main()
