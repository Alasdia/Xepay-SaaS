#!/usr/bin/env python3
"""Reconstruit apercu.html DEPUIS LES SOURCES, à chaque fois.

Pourquoi un script plutôt qu'un rafraîchissement à la main : l'aperçu a
été régénéré une dizaine de fois par substitutions ponctuelles, et l'une
d'elles a fini par ne plus correspondre. re.sub renvoie alors la chaîne
inchangée SANS RIEN SIGNALER - la copie desktop est restée bloquée sur
une version à trois champs de saisie pendant que la copie mobile en
avait quatre, ce qui s'est présenté comme un bug de la maquette alors
que le code du site était juste.

Ici tout est reconstruit, et les deux copies de chaque maquette sont
comparées avant écriture : elles doivent être identiques au nom de leur
id près.

Usage : python3 frontend/pages/maquettes/build-apercu.py
"""
import pathlib
import re

ICI = pathlib.Path(__file__).resolve().parent
PAGES = ICI.parent

# Une entrée par maquette : la section de la vue, son module, et le
# préfixe de ses classes et attributs data-*.
MAQUETTES = [
    {
        "bloc": "paiement-en-ligne",
        "titre": "Paiement en ligne",
        "module": "checkoutFlow.js",
        "mount": "mountCheckoutFlow",
        "prefixe": "xpf",
        # Lu à chaque tick pour la ligne d'état de l'aperçu.
        "etat": "`${s.dataset.xpfStep} / ${s.dataset.xpfRows} lignes`",
    },
    {
        "bloc": "transactions-en-direct",
        "titre": "Suivez chaque paiement",
        "module": "txnFlow.js",
        "mount": "mountTxnFlow",
        "prefixe": "xqt",
        "etat": "`${s.dataset.xqtRows} lignes / filtre ${s.dataset.xqtFilter}`",
    },
]


def gabarit() -> str:
    vue = (PAGES / "marketing" / "views" / "fonctionnalite.js").read_text(encoding="utf-8")
    trouve = re.search(r"return `(.*)`;", vue, re.S)
    assert trouve, "gabarit de la vue introuvable"
    return trouve.group(1)


def section(html: str, bloc: str) -> str:
    """Le bloc de la vue, avec des chemins utilisables en file://."""
    sec = re.search(rf'<section id="{bloc}".*?</section>', html, re.S)
    assert sec, f"section #{bloc} introuvable"
    return sec.group(0).replace('src="/assets/', 'src="../assets/')


def main():
    html = gabarit()
    css = (PAGES / "marketing.css").read_text(encoding="utf-8")

    modules, cadres, montages, diagnostics = [], [], [], []
    for i, m in enumerate(MAQUETTES):
        js = (PAGES / "marketing" / m["module"]).read_text(encoding="utf-8")
        modules.append(js.replace("export function", "function"))

        sec = section(html, m["bloc"])
        d_id, m_id = f"ap-d{i}", f"ap-m{i}"
        desktop = sec.replace(f'id="{m["bloc"]}"', f'id="ap-sec-d{i}"')
        mobile = sec.replace(f'id="{m["bloc"]}"', f'id="ap-sec-m{i}"')
        # Les deux copies doivent être le MÊME balisage : c'est exactement
        # ce qui avait divergé.
        assert desktop.replace(f"ap-sec-d{i}", "X") == mobile.replace(f"ap-sec-m{i}", "X"), \
            f"les deux copies de {m['bloc']} diffèrent"

        cadres.append(
            f'<h2 class="ap-h">{m["titre"]}</h2>\n'
            f'<div class="ap-frames">\n'
            f'  <div class="ap-frame"><div class="ap-tag">DESKTOP — 1200 px</div>\n'
            f'    <div class="ap-w ap-w--desktop" id="{d_id}">{desktop}</div></div>\n'
            f'  <div class="ap-frame"><div class="ap-tag">MOBILE — 360 px</div>\n'
            f'    <div class="ap-w ap-w--mobile" id="{m_id}">{mobile}</div></div>\n'
            f'</div>'
        )
        montages.append(f"{m['mount']}(document.getElementById('{d_id}'));")
        montages.append(f"{m['mount']}(document.getElementById('{m_id}'));")
        diagnostics.append(
            "{ titre: %r, prefixe: %r, etat: (s) => %s }"
            % (m["titre"], m["prefixe"], m["etat"])
        )

    page = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aperçu — maquettes Fonctionnalités</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
__CSS__
</style>
<style>
body { margin:0; font-family:'DM Sans',sans-serif; background:#f9fafb; color:#0f1115; }
header { padding:14px 22px; background:#fff; border-bottom:1px solid #e7e9ee; position:sticky; top:0; z-index:50; }
header b { color:#b45309; }
header p { margin:5px 0 0; font-size:13px; color:#5b6472; }
#diag { margin-top:8px; font-size:12px; display:flex; gap:18px; flex-wrap:wrap; }
#diag b { color:#5b6472; font-weight:600; }
#etat { margin-top:5px; font-size:12px; font-weight:700; color:#b45309; font-variant-numeric:tabular-nums; }
.ap-h { margin:30px 22px 0; font-size:13px; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:#8a93a3; }
.ap-frames { display:flex; gap:26px; padding:14px 22px 26px; align-items:flex-start; flex-wrap:wrap; }
.ap-frame { background:#fff; border:1px solid #e7e9ee; border-radius:12px; overflow:hidden; box-shadow:0 10px 26px -18px rgba(15,17,21,.4); }
.ap-tag { padding:9px 13px; font-size:11px; font-weight:700; letter-spacing:.04em; color:#8a93a3; background:#f9fafb; border-bottom:1px solid #e7e9ee; }
.ap-w { overflow:hidden; }
.ap-w--desktop { width:1200px; }
.ap-w--mobile { width:360px; }
.ap-w--mobile .feature-block { padding:28px 20px; }
.ap-w .feature-block { border-top:0; }
.ap-w .reveal { opacity:1; transform:none; }
/* Le site élargit les maquettes hors du plafond de 760px de .feature-inner
   par une MEDIA query, qui regarde la fenêtre. Ici les deux copies la
   partagent : on reproduit l'élargissement sur la seule copie desktop. */
.ap-w--desktop .feature-inner { max-width: 1100px; }
.ap-w--desktop .xpf, .ap-w--desktop .xqt { margin-inline: 0; }
.ap-w--desktop .feature-inner > :not(.xpf):not(.xqt) { max-width: 760px; margin-inline: auto; }
.ap-w--mobile .xpf, .ap-w--mobile .xqt { margin-inline: 0 !important; }
@media (prefers-reduced-motion: reduce) {
  .xpf *, .xpf *::before, .xpf *::after,
  .xqt *, .xqt *::before, .xqt *::after { animation: revert !important; transition: revert !important; }
}
</style></head>
<body>
<header><b>Aperçu local — rien n'est déployé.</b>
<p>La ligne d'état change en continu si les animations tournent. Toute erreur JavaScript y apparaît aussi.</p>
<div id="diag"></div><div id="etat">…</div>
</header>
__CADRES__
<script>
// APERÇU UNIQUEMENT : si "Réduire les animations" est actif, les modules
// rendent la main sans rien jouer - comportement voulu sur le site, mais
// alors on ne peut pas juger les maquettes. On neutralise ici.
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (RM) {
  const vrai = window.matchMedia.bind(window);
  window.matchMedia = (q) => q.includes('prefers-reduced-motion')
    ? { matches: false, addEventListener() {}, removeEventListener() {} } : vrai(q);
}
const erreurs = [];
window.addEventListener('error', (e) => erreurs.push(e.message));
window.addEventListener('unhandledrejection', (e) => erreurs.push('promesse rejetée : ' + e.reason));

__MODULES__

__MONTAGES__

(function () {
  const maquettes = [__DIAG__];
  const diag = [['Réduire les animations', RM ? 'ACTIF — neutralisé ici' : 'inactif']];
  for (const m of maquettes) {
    const d = document.querySelector('#ap-d' + maquettes.indexOf(m) + ' .' + m.prefixe);
    const mo = document.querySelector('#ap-m' + maquettes.indexOf(m) + ' .' + m.prefixe);
    diag.push([m.titre + ' — largeur', (d ? Math.round(d.getBoundingClientRect().width) : '?')
      + ' / ' + (mo ? Math.round(mo.getBoundingClientRect().width) : '?') + ' px']);
  }
  const champs = (sel) => [...document.querySelectorAll(sel + ' [data-xpf-f]')].map((e) => e.dataset.xpfF).join(',');
  diag.push(['champs desktop', champs('#ap-d0')], ['champs mobile', champs('#ap-m0')]);
  document.getElementById('diag').innerHTML = diag.map(([k, v]) => '<div><b>' + k + '</b> : ' + v + '</div>').join('');

  const etat = document.getElementById('etat');
  setInterval(() => {
    const lignes = maquettes.map((m, i) => {
      const s = document.querySelector('#ap-d' + i + ' [data-' + m.prefixe + '-scene]');
      const s2 = document.querySelector('#ap-m' + i + ' [data-' + m.prefixe + '-scene]');
      return m.titre + ' — desktop : ' + (s ? m.etat(s) : '?') + '  |  mobile : ' + (s2 ? m.etat(s2) : '?');
    });
    etat.innerHTML = lignes.join('<br>') + (erreurs.length ? '<br>⚠ ' + erreurs[0] : '');
  }, 200);
})();
</script>
</body></html>"""

    page = (page
            .replace("__CSS__", css)
            .replace("__CADRES__", "\n".join(cadres))
            .replace("__MODULES__", "\n".join(modules))
            .replace("__MONTAGES__", "\n".join(montages))
            .replace("__DIAG__", ", ".join(diagnostics)))

    sortie = ICI / "apercu.html"
    sortie.write_text(page, encoding="utf-8")

    # Contrôles APRÈS écriture : ce que le fichier contient vraiment.
    rendu = sortie.read_text(encoding="utf-8")
    corps = rendu[rendu.index("<body>"):]
    for i, m in enumerate(MAQUETTES):
        bloc_d = re.search(rf'id="ap-d{i}">(.*?)<div class="ap-frame">', corps, re.S).group(1)
        suite = corps[corps.index(f'id="ap-m{i}">'):]
        bloc_m = suite[:suite.index("</div></div>")]
        for attr in ("data-xpf-f", "data-xqt-st", "data-xqt-chip"):
            a = re.findall(rf'{attr}="([\w@.]+)"', bloc_d)
            b = re.findall(rf'{attr}="([\w@.]+)"', bloc_m)
            assert a == b, f"{m['bloc']} : copies divergentes sur {attr} — {a} vs {b}"
        # Au moins un attribut de la maquette doit avoir été trouvé, sinon
        # la comparaison ci-dessus compare deux listes vides.
        assert re.search(rf'data-{m["prefixe"]}-[\w-]+="', bloc_d), \
            f"{m['bloc']} : aucun attribut data-{m['prefixe']}-* dans la copie desktop"
        assert f"data-{m['prefixe']}-scene" in bloc_d and f"data-{m['prefixe']}-scene" in bloc_m, \
            f"{m['bloc']} : scène manquante"
    assert rendu.count("<iframe") == 0, "une iframe ne se charge pas en file://"
    print(f"apercu.html reconstruit — {len(rendu) // 1024} Ko")
    # Les modules sont inlinés plus bas dans la page et contiennent eux
    # aussi le nom de l'attribut : on ne compte que la zone des cadres.
    cadres_seuls = corps[:corps.index("<script>")]
    for m in MAQUETTES:
        n = cadres_seuls.count(f"data-{m['prefixe']}-scene")
        assert n == 2, f"{m['bloc']} : {n} scènes rendues au lieu de 2"
        print(f"  {m['titre']} : {n} scènes (desktop + mobile), module {m['module']}")


if __name__ == "__main__":
    main()
