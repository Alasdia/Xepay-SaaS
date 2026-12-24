#!/usr/bin/env python3
"""Reconstruit apercu.html DEPUIS LES SOURCES, à chaque fois.

Pourquoi un script plutôt qu'un rafraîchissement à la main : l'aperçu a
été régénéré une dizaine de fois par substitutions ponctuelles, et l'une
d'elles a fini par ne plus correspondre. re.sub renvoie alors la chaîne
inchangée SANS RIEN SIGNALER - la copie desktop est restée bloquée sur
une version à trois champs de saisie pendant que la copie mobile en
avait quatre, ce qui s'est présenté comme un bug de la maquette alors
que le code du site était juste.

Ici tout est reconstruit, et les deux copies sont comparées avant
écriture : elles doivent être identiques au nom de leur id près.

Usage : python3 frontend/pages/maquettes/build-apercu.py
"""
import pathlib
import re

ICI = pathlib.Path(__file__).resolve().parent
PAGES = ICI.parent

BLOC = "paiement-en-ligne"


def source_section() -> str:
    """Le bloc de la vue, avec des chemins utilisables en file://."""
    vue = (PAGES / "marketing" / "views" / "fonctionnalite.js").read_text(encoding="utf-8")
    gabarit = re.search(r"return `(.*)`;", vue, re.S)
    assert gabarit, "gabarit de la vue introuvable"
    sec = re.search(rf'<section id="{BLOC}".*?</section>', gabarit.group(1), re.S)
    assert sec, f"section #{BLOC} introuvable"
    return sec.group(0).replace('src="/assets/', 'src="../assets/')


def main():
    sec = source_section()
    css = (PAGES / "marketing.css").read_text(encoding="utf-8")
    js = (PAGES / "marketing" / "checkoutFlow.js").read_text(encoding="utf-8")
    js = js.replace("export function", "function")

    desktop = sec.replace(f'id="{BLOC}"', 'id="ap-sec-d"')
    mobile = sec.replace(f'id="{BLOC}"', 'id="ap-sec-m"')
    # Les deux copies doivent être le MÊME balisage : c'est exactement ce
    # qui avait divergé.
    assert desktop.replace("ap-sec-d", "X") == mobile.replace("ap-sec-m", "X"), \
        "les deux copies diffèrent"

    page = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aperçu — Paiement en ligne</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
{css}
</style>
<style>
body {{ margin:0; font-family:'DM Sans',sans-serif; background:#f9fafb; color:#0f1115; }}
header {{ padding:14px 22px; background:#fff; border-bottom:1px solid #e7e9ee; position:sticky; top:0; z-index:50; }}
header b {{ color:#b45309; }}
header p {{ margin:5px 0 0; font-size:13px; color:#5b6472; }}
#diag {{ margin-top:8px; font-size:12px; display:flex; gap:18px; flex-wrap:wrap; }}
#diag b {{ color:#5b6472; font-weight:600; }}
#etat {{ margin-top:5px; font-size:12px; font-weight:700; color:#b45309; font-variant-numeric:tabular-nums; }}
.ap-frames {{ display:flex; gap:26px; padding:26px 22px; align-items:flex-start; flex-wrap:wrap; }}
.ap-frame {{ background:#fff; border:1px solid #e7e9ee; border-radius:12px; overflow:hidden; box-shadow:0 10px 26px -18px rgba(15,17,21,.4); }}
.ap-tag {{ padding:9px 13px; font-size:11px; font-weight:700; letter-spacing:.04em; color:#8a93a3; background:#f9fafb; border-bottom:1px solid #e7e9ee; }}
.ap-w {{ overflow:hidden; }}
.ap-w--desktop {{ width:1200px; }}
.ap-w--mobile {{ width:360px; }}
.ap-w--mobile .feature-block {{ padding:28px 20px; }}
.ap-w .feature-block {{ border-top:0; }}
.ap-w .reveal {{ opacity:1; transform:none; }}
/* Le site élargit la maquette hors du plafond de 760px de .feature-inner
   par une MEDIA query, qui regarde la fenêtre. Ici les deux copies la
   partagent : on reproduit l'élargissement sur la seule copie desktop. */
.ap-w--desktop .feature-inner {{ max-width: 1100px; }}
.ap-w--desktop .xpf {{ margin-inline: 0; }}
.ap-w--desktop .feature-inner > :not(.xpf) {{ max-width: 760px; margin-inline: auto; }}
.ap-w--mobile .xpf {{ margin-inline: 0 !important; }}
@media (prefers-reduced-motion: reduce) {{
  .xpf *, .xpf *::before, .xpf *::after {{ animation: revert !important; transition: revert !important; }}
}}
</style></head>
<body>
<header><b>Aperçu local — rien n'est déployé.</b>
<p>La ligne d'état change toutes les 2 s si l'animation tourne. Toute erreur JavaScript y apparaît aussi.</p>
<div id="diag"></div><div id="etat">…</div>
</header>
<div class="ap-frames">
  <div class="ap-frame"><div class="ap-tag">DESKTOP — 1200 px</div>
    <div class="ap-w ap-w--desktop" id="ap-d">{desktop}</div></div>
  <div class="ap-frame"><div class="ap-tag">MOBILE — 360 px</div>
    <div class="ap-w ap-w--mobile" id="ap-m">{mobile}</div></div>
</div>
<script>
// APERÇU UNIQUEMENT : si "Réduire les animations" est actif, le module
// rend la main sans rien jouer - comportement voulu sur le site, mais
// alors on ne peut pas juger la maquette. On neutralise ici.
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (RM) {{
  const vrai = window.matchMedia.bind(window);
  window.matchMedia = (q) => q.includes('prefers-reduced-motion')
    ? {{ matches: false, addEventListener() {{}}, removeEventListener() {{}} }} : vrai(q);
}}
const erreurs = [];
window.addEventListener('error', (e) => erreurs.push(e.message));
window.addEventListener('unhandledrejection', (e) => erreurs.push('promesse rejetée : ' + e.reason));

{js}

mountCheckoutFlow(document.getElementById('ap-d'));
mountCheckoutFlow(document.getElementById('ap-m'));

(function () {{
  const scenes = document.querySelectorAll('[data-xpf-scene]');
  const d = document.querySelector('#ap-d .xpf'), m = document.querySelector('#ap-m .xpf');
  const champs = (sel) => [...document.querySelectorAll(sel + ' [data-xpf-f]')].map((e) => e.dataset.xpfF).join(',');
  document.getElementById('diag').innerHTML = [
    ['Réduire les animations', RM ? 'ACTIF — neutralisé ici' : 'inactif'],
    ['champs desktop', champs('#ap-d')],
    ['champs mobile', champs('#ap-m')],
    ['largeur .xpf', (d ? Math.round(d.getBoundingClientRect().width) : '?') + ' / ' + (m ? Math.round(m.getBoundingClientRect().width) : '?') + ' px'],
  ].map(([k, v]) => `<div><b>${{k}}</b> : ${{v}}</div>`).join('');
  const etat = document.getElementById('etat');
  setInterval(() => {{
    etat.textContent = [...scenes].map((s, i) =>
      `${{i ? 'mobile' : 'desktop'}} : ${{s.dataset.xpfStep}} / ${{s.dataset.xpfRows}} lignes`).join('    |    ')
      + (erreurs.length ? '    ⚠ ' + erreurs[0] : '');
  }}, 200);
}})();
</script>
</body></html>"""

    sortie = ICI / "apercu.html"
    sortie.write_text(page, encoding="utf-8")

    # Contrôles APRÈS écriture : ce que le fichier contient vraiment.
    rendu = sortie.read_text(encoding="utf-8")
    corps = rendu[rendu.index("<body>"):]
    bloc_d = re.search(r'id="ap-d">(.*?)<div class="ap-frame">', corps, re.S).group(1)
    bloc_m = re.search(r'id="ap-m">(.*)', corps, re.S).group(1)
    champs_d = re.findall(r'data-xpf-f="(\w+)"', bloc_d)
    champs_m = re.findall(r'data-xpf-f="(\w+)"', bloc_m)
    assert champs_d == champs_m, f"copies divergentes : {champs_d} vs {champs_m}"
    assert rendu.count("<iframe") == 0, "une iframe ne se charge pas en file://"
    print(f"apercu.html reconstruit — {len(rendu) // 1024} Ko")
    print(f"  champs saisis, identiques des deux côtés : {', '.join(champs_d)}")
    print(f"  scènes : {corps.count('data-xpf-scene')}")


if __name__ == "__main__":
    main()
