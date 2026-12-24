#!/usr/bin/env python3
"""Met à jour, pour chaque route marketing listée dans ROUTES, sa page
statique (frontend/pages/seo/<route>.html, ou le fichier indiqué par
out_path_for pour les quatre routes servies ailleurs) : les balises
<title>, <meta name="description">, <link rel="canonical"> et le trio
Open Graph (og:title, og:description, og:url) du <head>, et le contenu de
<main id="marketing-view">, resynchronisé depuis la vue correspondante
(pages/marketing/views/<route>.js).

Ces pages sont réellement servies : pages/vercel.json réécrit /tarif vers
/seo/tarif.html, etc. Leur contenu est donc indexé par les moteurs ET vu
par un visiteur au premier chargement, avant que router.js ne remplisse
#marketing-view. Il doit donc correspondre à la vue, sans quoi on publie
une information périmée - c'est exactement ce qui était arrivé à
seo/tarif.html, resté sur un barème de commission à 6%-3% et sur des
abonnements Free/Pro/Business retirés depuis.

ATTENTION, changement de comportement (2026-12-23) : ce script recopiait
auparavant marketing.html en ne changeant que les trois balises du <head>.
Or le <main> de marketing.html contient le contenu de l'ACCUEIL : le
relancer aurait remplacé le contenu propre de chaque page SEO par celui
de l'accueil. Il part donc désormais du fichier existant et n'en remplace
que le <head> et le <main>, marketing.html ne servant plus que de gabarit
pour créer une page SEO qui n'existe pas encore.

Les corps de vue sont des littéraux de gabarit. Ceux sans interpolation
(${...}) sont du HTML pur, recopié tel quel. Les autres - documentation.js
construit ses guides depuis un tableau - demanderaient d'exécuter le JS :
leur corps est laissé intact et le script le signale.

Les titres/descriptions ci-dessous doivent rester identiques à l'objet SEO
de pages/marketing/router.js (updateSeo), pour que le <head> statique et
ce que le JS écrit ensuite ne divergent jamais.

Usage : python3 frontend/scripts/generate-seo-pages.py
Script à relancer à la main après toute modification d'une vue marketing
ou des métadonnées d'une route - il n'est pas exécuté par Vercel au
déploiement (pas de build step dans ce projet), seulement en local avant
de committer les fichiers mis à jour.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent  # frontend/
TEMPLATE_PATH = ROOT / "pages" / "marketing.html"
OUT_DIR = ROOT / "pages" / "seo"

BASE_URL = "https://www.xepay.finance"

# Mêmes titres/descriptions que l'objet SEO côté client dans
# marketing/router.js (updateSeo) - gardés identiques pour que le <head>
# statique et ce que le JS écrit ensuite ne divergent jamais.
ROUTES = {
    # Servie par marketing.html lui-même (voir out_path_for) : c'est la
    # page d'accueil, pas une copie statique.
    "accueil": {
        "title": "Xepay — Paiements fintech, de l'Afrique de l'Ouest au monde",
        "description": "Encaissez vos clients du monde entier par carte, en euros ou en dollars, puis retirez en francs CFA vers votre banque locale dans les huit pays de l'UEMOA.",
    },
    # Servies depuis la racine et non depuis seo/ (voir out_path_for).
    "carrieres": {
        "title": "Carrières | Xepay",
        "description": "Découvrez les opportunités pour rejoindre Alasdia Technologies LLC, l'entreprise derrière Xepay.",
    },
    "blog": {
        "title": "Blog | Xepay",
        "description": "Contenus à venir sur les paiements internationaux, la zone UEMOA et les coulisses de Xepay.",
    },
    "statut": {
        "title": "Statut de la plateforme | Xepay",
        "description": "Comment rester informé de la disponibilité des services Xepay : API, dashboard et paiements.",
    },
    "fonctionnalite": {
        "title": "Fonctionnalités — Paiement en ligne, liens et factures | Xepay",
        "description": "Liens de paiement, encaissement par carte en euros et en dollars, abonnements, factures et retrait en francs CFA vers votre banque locale UEMOA.",
    },
    "tarif": {
        "title": "Tarifs — Commission de 3% à 1,5% | Xepay",
        "description": "Commission Xepay dégressive de 3% à 1,5% selon votre volume mensuel, plus 0,05 $ par transaction. Frais Stripe détaillés par moyen d'encaissement.",
    },
    "api": {
        "title": "API de paiement et webhooks | Xepay",
        "description": "Connectez Xepay à votre site ou application avec des clés API et des webhooks pour intégrer vos flux de paiement.",
    },
    "a-propos": {
        "title": "À propos de Xepay | Paiements fintech en Afrique de l'Ouest",
        "description": "Découvrez Xepay et sa mission : simplifier l'encaissement des paiements internationaux pour les entrepreneurs et entreprises de la zone UEMOA.",
    },
    "documentation": {
        "title": "Documentation et guides | Xepay",
        "description": "Consultez les guides Xepay pour créer des liens de paiement, encaisser vos clients et gérer vos opérations.",
    },
    "centre-aide": {
        "title": "Centre d'aide Xepay | Questions fréquentes",
        "description": "Trouvez des réponses sur votre compte Xepay, les paiements, les liens de paiement et l'utilisation de la plateforme.",
    },
    "securite": {
        "title": "Sécurité des paiements et des données | Xepay",
        "description": "En savoir plus sur les principes de sécurité de Xepay et la protection des paiements et des données.",
    },
    "mentions-legales": {
        "title": "Mentions légales | Xepay",
        "description": "Informations légales relatives au site Xepay et à son éditeur, Alasdia Technologies LLC.",
    },
    "cookies": {
        "title": "Politique de cookies | Xepay",
        "description": "Consultez les informations de Xepay sur l'utilisation des cookies.",
    },
    # Absent de l'objet SEO côté client (marketing/router.js) - pas dans le
    # scope de cette correction, uniquement le <head> statique ici.
    "presse": {
        "title": "Presse et kit média | Xepay",
        "description": "Ressources presse Xepay : présentation de la plateforme, contact presse et kit média pour les journalistes et créateurs de contenu.",
    },
}

VIEWS_DIR = ROOT / "pages" / "marketing" / "views"

# Toutes les pages marketing ne sont pas servies depuis seo/ : voir les
# réécritures de pages/vercel.json. L'accueil EST marketing.html, et
# carrieres/blog/statut ont chacune leur fichier à la racine. Ces quatre
# routes n'étaient pas couvertes par ce script, d'où deux défauts corrigés
# le 2026-12-23 : le <main> de marketing.html annonçait encore un barème
# de commission à 6/5/4/3 % là où accueil.js dit 3/2,5/2/1,5 %, et son
# <title>/<meta description> divergeaient de l'objet SEO de router.js
# (c'est la version statique, déjà indexée et mieux calibrée, qui a été
# retenue des deux côtés).
#
# Les constantes OLD_TITLE/OLD_DESC/OLD_CANONICAL de la version
# précédente, qui repéraient les balises par égalité exacte avec celles de
# l'accueil, ont disparu : la substitution se fait par expression
# régulière, sans dépendre de la valeur courante de ces balises - sans
# quoi synchroniser l'accueil aurait cassé le gabarit.
def out_path_for(route):
    if route == "accueil":
        return ROOT / "pages" / "marketing.html"
    if route in {"carrieres", "blog", "statut"}:
        return ROOT / "pages" / f"{route}.html"
    return OUT_DIR / f"{route}.html"


TITLE_RE = re.compile(r"<title>.*?</title>", re.S)
DESC_RE = re.compile(r'<meta name="description" content=".*?">', re.S)
CANONICAL_RE = re.compile(r'<link rel="canonical" href=".*?">', re.S)
# Open Graph, ajouté le 2026-12-23 : ces trois balises n'étaient pas gérées,
# donc chaque page portait l'og:title, l'og:description et l'og:url de
# l'ACCUEIL, recopiés tels quels au moment de sa création. Tout partage sur
# un réseau social affichait donc le titre de la page d'accueil, quelle que
# soit la page partagée - en plus d'y laisser un barème de devises faux.
OG_TITLE_RE = re.compile(r'<meta property="og:title" content=".*?">', re.S)
OG_DESC_RE = re.compile(r'<meta property="og:description" content=".*?">', re.S)
OG_URL_RE = re.compile(r'<meta property="og:url" content=".*?">', re.S)
MAIN_RE = re.compile(r'(<main id="marketing-view">)(.*?)(</main>)', re.S)
# Le corps d'une vue : le littéral de gabarit retourné par render().
RENDER_RE = re.compile(r"export function render\(\)\s*\{\s*return `(.*?)`;\s*\}", re.S)


def view_body(route):
    """Corps HTML d'une vue, ou None si impossible à extraire sans exécuter le JS.

    Les vues sont des littéraux de gabarit. Celles qui ne contiennent
    aucune interpolation (${...}) sont du HTML pur, recopiable tel quel.
    Les autres (documentation.js construit ses guides depuis un tableau)
    demanderaient d'exécuter le JS : leur corps est laissé intact.
    """
    path = VIEWS_DIR / f"{route}.js"
    if not path.exists():
        return None
    match = RENDER_RE.search(path.read_text(encoding="utf-8"))
    if not match:
        return None
    body = match.group(1)
    if "${" in body:
        return None
    return body


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    for route, meta in ROUTES.items():
        out_path = out_path_for(route)

        if out_path.exists():
            # Cas normal : on ne régénère PAS depuis marketing.html, dont le
            # <main> contient le contenu de l'accueil - le recopier ici
            # remplacerait le contenu propre de la page par celui de
            # l'accueil. C'était le comportement de la version précédente de
            # ce script, devenue destructrice depuis que ces fichiers portent
            # chacun le contenu de leur route.
            html = out_path.read_text(encoding="utf-8")
        else:
            html = template
            print(f"  (nouveau fichier, créé depuis marketing.html : {route})")

        html = TITLE_RE.sub(lambda _: f"<title>{meta['title']}</title>", html, count=1)
        html = DESC_RE.sub(
            lambda _: f'<meta name="description" content="{meta["description"]}">',
            html,
            count=1,
        )
        html = CANONICAL_RE.sub(
            lambda _: f'<link rel="canonical" href="{BASE_URL}/{route}">',
            html,
            count=1,
        )
        html = OG_TITLE_RE.sub(
            lambda _: f'<meta property="og:title" content="{meta["title"]}">',
            html,
            count=1,
        )
        html = OG_DESC_RE.sub(
            lambda _: f'<meta property="og:description" content="{meta["description"]}">',
            html,
            count=1,
        )
        html = OG_URL_RE.sub(
            lambda _: f'<meta property="og:url" content="{BASE_URL}/{route}">',
            html,
            count=1,
        )

        body = view_body(route)
        if body is None:
            synced = "corps inchangé (vue dynamique ou absente)"
        else:
            html, n = MAIN_RE.subn(lambda m: m.group(1) + body + m.group(3), html, count=1)
            assert n == 1, f"<main id=\"marketing-view\"> introuvable dans {out_path.name}"
            synced = "corps resynchronisé depuis la vue"

        out_path.write_text(html, encoding="utf-8")
        print(f"wrote {out_path.relative_to(ROOT.parent)} — {synced}")


if __name__ == "__main__":
    main()
