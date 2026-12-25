"""Rendu du rapport d'activité, repris du modèle
frontend/pages/maquettes/rapport-premium/rapport-premium.html.

Dessiné en ReportLab plutôt que rendu depuis le HTML : seuls reportlab et
jinja2 sont déployés (requirements.txt), et faire tourner un navigateur en
production pour imprimer une page n'en vaut pas le coût.

Toutes les coordonnées sont en PIXELS CSS (page de 794 × 1122, soit A4 à
96 dpi) — _pt() les convertit en points et retourne l'axe Y.

Les hauteurs des sections de la page 1 (HERO_H, CHART_H, DEUX_H) sont des
CONSTANTES, pas des mesures du contenu réel : la pagination du tableau des
retraits (voir _capacites) est calculée À L'AVANCE, avant de rien dessiner,
pour connaître le nombre total de pages dès la première. Une section dont
la hauteur dépendrait du contenu casserait ce calcul.

La typo est DM Sans, la même que le site, en instances statiques générées
depuis la variable Google Fonts (backend/assets/fonts, licence OFL jointe).
DM Sans n'a pas de fonctionnalité `tnum` : ses chiffres sont proportionnels
dans le navigateur comme ici, donc le `tabular-nums` de la maquette ne
change rien et il n'y a rien à reproduire de ce côté.
"""
import math
import os
import re
from datetime import date
from decimal import Decimal

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

PAGE_L, PAGE_H = 794.0, 1122.0           # pixels CSS
ECH = A4[0] / PAGE_L                     # 0,75 : 96 dpi -> 72 pt
MARGE = 48.0
L = 746.0 - MARGE                        # largeur de contenu : 698 px

CUIVRE = HexColor("#bb875e")
CUIVRE_CLAIR = HexColor("#d2ae93")
CUIVRE_PALE = HexColor("#e4cfbf")
ENCRE = HexColor("#0f1115")
GRIS = HexColor("#5b6270")
BORD = HexColor("#e7e9ee")
CREME = HexColor("#f8f3ef")
SEPARATEUR = HexColor("#e2ccba")
NET_TEXTE = HexColor("#171310")
PARTS = [HexColor(c) for c in ("#bb875e", "#cba383", "#d8bba3", "#e4cfbf", "#efe2d8")]
# Les 4 postes de la barre "vous gardez", mêmes teintes que le composant
# marketing .xr (frontend/pages/marketing.css) : même identité visuelle
# des deux côtés du produit.
BARRE = [CUIVRE, CUIVRE_CLAIR, CUIVRE_PALE, ENCRE]

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

# Hauteurs FIXES des sections de la page 1 (voir docstring du module).
Y_ENTETE = 140.0
HERO_H = 230.0
CHART_H = 190.0
DEUX_H = 200.0
GOUTTIERE = 20.0
BAS_PAGE = 1032.0                        # dernière ordonnée utilisable avant le pied -
                                          # marge pour que ses notes puissent envelopper
                                          # sur 2 lignes sans toucher la dernière ligne
BANDEAU_H = 36.0
ENTETE_TABLE_H = 26.0
LIGNE_H = 30.0
LIGNE_H_PLEINE_PAGE = 30.0

_polices_chargees = False


def _polices():
    global _polices_chargees
    if _polices_chargees:
        return
    for nom in ("Light", "Regular", "Medium", "SemiBold"):
        chemin = os.path.join(ASSETS, "fonts", f"DMSans-{nom}.ttf")
        pdfmetrics.registerFont(TTFont(f"DMSans-{nom}", chemin))
    _polices_chargees = True


def _pt(x, y):
    """Pixel CSS (origine en haut à gauche) -> point PDF (origine en bas)."""
    return x * ECH, (PAGE_H - y) * ECH


# DM Sans n'a pas U+202F (espace fine insécable) : elle sortirait en
# carré. U+00A0 est présente et ne coupe pas le nombre en fin de ligne.
MILLE = " "


def _montant(v: Decimal) -> str:
    """4860.5 -> « 4 860,50 »."""
    s = f"{abs(Decimal(v)):,.2f}".replace(",", MILLE).replace(".", ",")
    return ("− " if Decimal(v) < 0 else "") + s


def _entier(v) -> str:
    return f"{int(round(float(v))):,}".replace(",", MILLE)


def _taux(v: Decimal) -> str:
    """577.325 -> « 577,325 » : 3 décimales, c'est la précision à laquelle
    le site affiche déjà un taux (voir services/taux_marketing.py)."""
    return f"{Decimal(v):,.3f}".replace(",", MILLE).replace(".", ",")


def _jour_mois(j: date) -> str:
    return f"{j.day} {MOIS[j.month - 1]}"


def _de_mois(mois: str) -> str:
    """« de novembre » mais « d'octobre » - l'élision devant une voyelle."""
    return f"d'{mois}" if mois[0] in "aeiouyh" else f"de {mois}"


def _periode(debut: date, fin: date) -> str:
    if (debut.month, debut.year) == (fin.month, fin.year):
        return f"{debut.day} au {fin.day} {MOIS[fin.month - 1]} {fin.year}"
    if debut.year == fin.year:
        return f"{debut.day} {MOIS[debut.month - 1]} au {fin.day} {MOIS[fin.month - 1]} {fin.year}"
    return (f"{debut.day} {MOIS[debut.month - 1]} {debut.year} "
            f"au {fin.day} {MOIS[fin.month - 1]} {fin.year}")


class _Page:
    """Petite couche au-dessus du canvas : tout en pixels maquette."""

    def __init__(self, c):
        self.c = c

    def texte(self, x, y, s, police="Regular", taille=14, couleur=ENCRE, align="g", interlettre=0.0):
        """y = LIGNE DE BASE, en pixels maquette. L'interlettrage passe par
        un objet texte : setCharSpace n'existe pas sur le canvas."""
        px, py = _pt(x, y)
        if align != "g":
            l = self.largeur(s, police, taille, interlettre) * ECH
            px -= l if align == "d" else l / 2
        t = self.c.beginText(px, py)
        t.setFont(f"DMSans-{police}", taille * ECH)
        t.setFillColor(couleur)
        if interlettre:
            t.setCharSpace(interlettre * taille * ECH)
        t.textOut(s)
        self.c.drawText(t)

    def largeur(self, s, police="Regular", taille=14, interlettre=0.0):
        return (pdfmetrics.stringWidth(s, f"DMSans-{police}", taille * ECH) + interlettre * taille * ECH * len(s)) / ECH

    def lignes(self, texte, police, taille, largeur_max):
        """Découpe GREEDY par mot - canvas ne sait pas envelopper seul."""
        mots, lignes, courante = texte.split(" "), [], ""
        for mot in mots:
            essai = (courante + " " + mot).strip()
            if self.largeur(essai, police, taille) <= largeur_max or not courante:
                courante = essai
            else:
                lignes.append(courante)
                courante = mot
        if courante:
            lignes.append(courante)
        return lignes

    def cadre(self, x, y, l, h, fond=None, trait=None, rayon=0, epaisseur=1.0, coins=(1, 1, 1, 1)):
        """coins = (hg, hd, bd, bg) : 1 = arrondi."""
        px, py = _pt(x, y + h)
        l, h, r = l * ECH, h * ECH, rayon * ECH
        c = self.c
        c.saveState()
        if fond is not None:
            c.setFillColor(fond)
        if trait is not None:
            c.setStrokeColor(trait)
            c.setLineWidth(epaisseur * ECH)
        p = c.beginPath()
        hg, hd, bd, bg = (r if k else 0 for k in coins)
        p.moveTo(px + hg, py + h)
        p.lineTo(px + l - hd, py + h)
        if hd:
            p.curveTo(px + l, py + h, px + l, py + h, px + l, py + h - hd)
        p.lineTo(px + l, py + bd)
        if bd:
            p.curveTo(px + l, py, px + l, py, px + l - bd, py)
        p.lineTo(px + bg, py)
        if bg:
            p.curveTo(px, py, px, py, px, py + bg)
        p.lineTo(px, py + h - hg)
        if hg:
            p.curveTo(px, py + h, px, py + h, px + hg, py + h)
        p.close()
        c.drawPath(p, stroke=trait is not None, fill=fond is not None)
        c.restoreState()

    def ligne(self, x1, y1, x2, y2, couleur=BORD, epaisseur=1.0, tirets=None):
        self.c.saveState()
        self.c.setStrokeColor(couleur)
        self.c.setLineWidth(epaisseur * ECH)
        if tirets:
            self.c.setDash([t * ECH for t in tirets])
        self.c.line(*_pt(x1, y1), *_pt(x2, y2))
        self.c.restoreState()

    def chemin(self, points, couleur=CUIVRE, epaisseur=2.0, tirets=None, remplir=None):
        """points = [(x, y), ...] en pixels maquette. remplir, si posé,
        est un chemin FERMÉ (le dernier point doit déjà clore la forme)."""
        if len(points) < 2:
            return
        c = self.c
        c.saveState()
        p = c.beginPath()
        px, py = _pt(*points[0])
        p.moveTo(px, py)
        for x, y in points[1:]:
            px, py = _pt(x, y)
            p.lineTo(px, py)
        if remplir is not None:
            c.setFillColor(remplir)
            c.drawPath(p, stroke=0, fill=1)
        if couleur is not None:
            c.setStrokeColor(couleur)
            c.setLineWidth(epaisseur * ECH)
            if tirets:
                c.setDash([t * ECH for t in tirets])
            c.drawPath(p, stroke=1, fill=0)
        c.restoreState()

    def cercle(self, x, y, r, fond=None, trait=None, epaisseur=1.5):
        px, py = _pt(x, y)
        self.c.saveState()
        if fond is not None:
            self.c.setFillColor(fond)
        if trait is not None:
            self.c.setStrokeColor(trait)
            self.c.setLineWidth(epaisseur * ECH)
        self.c.circle(px, py, r * ECH, stroke=trait is not None, fill=fond is not None)
        self.c.restoreState()

    def logo(self, x, y, hauteur):
        """Le sigle Xepay : un tracé en segments droits (backend/assets/
        logo-xepay.svg), donc transposable tel quel."""
        svg = open(os.path.join(ASSETS, "logo-xepay.svg"), encoding="utf-8").read()
        vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
        d = re.search(r'\sd="([^"]+)"', svg).group(1)
        k = hauteur / vb[3]
        c = self.c
        c.saveState()
        c.setFillColor(CUIVRE)
        p = c.beginPath()
        for cmd, sx, sy in re.findall(r"([ML])\s*(-?[\d.]+)[\s,]+(-?[\d.]+)", d):
            px, py = _pt(x + (float(sx) - vb[0]) * k, y + (float(sy) - vb[1]) * k)
            (p.moveTo if cmd == "M" else p.lineTo)(px, py)
        p.close()
        c.drawPath(p, stroke=0, fill=1)
        c.restoreState()


def _somme_devise(p, x, y, valeur, devise, police, taille, couleur, align="d"):
    """Le montant, puis la devise en plus petit, séparés par un ESPACE FIXE
    en pixels - jamais un caractère espace, dont la chasse dépend de la
    taille de police et s'écrase à rien une fois la devise réduite."""
    ESPACE = 5.0
    tp = taille * 0.56
    ld = p.largeur(devise, "Medium", tp)
    if align == "d":
        p.texte(x, y, devise, "Medium", tp, couleur, align="d")
        p.texte(x - ld - ESPACE, y, valeur, police, taille, couleur, align="d")
    else:
        lv = p.largeur(valeur, police, taille)
        p.texte(x, y, valeur, police, taille, couleur)
        p.texte(x + lv + ESPACE, y, devise, "Medium", tp, couleur)
    return ld + ESPACE


def _bandeau(p, x, y, l, titre):
    p.cadre(x, y, l, BANDEAU_H, fond=CUIVRE, rayon=12, coins=(1, 1, 0, 0))
    p.texte(x + 18, y + 24, titre, "SemiBold", 15, ENCRE)
    return y + BANDEAU_H


# ─────────────────────────────────────────────────────────────────────
# Page 1 : en-tête, hero, courbe, deux colonnes
# ─────────────────────────────────────────────────────────────────────

def _entete(p, d):
    """Logo à gauche, identité du rapport à droite - voir rapport-premium :
    boutique/titulaire, numéro, période et devise."""
    sigle = 32 * 583 / 775
    p.logo(MARGE, 40, 32)
    p.texte(MARGE + sigle + 10, 64, "xepay", "Light", 24, CUIVRE, interlettre=-0.03)

    droite = MARGE + L
    nom = d["titulaire"] or "Votre compte Xepay"
    p.texte(droite, 56, nom, "SemiBold", 15, ENCRE, align="d")
    p.texte(droite, 74, f"Rapport {d['numero']}", "Regular", 13, GRIS, align="d")
    p.texte(droite, 92, f"{_periode(d['debut'], d['fin'])}, en {d['devise']}", "Regular", 13, GRIS, align="d")
    p.ligne(MARGE, 116, droite, 116, BORD)
    return Y_ENTETE


def _titre_hero(d) -> str:
    sujet = f"en {d['nom_mois']}" if d["nom_mois"] else "sur cette période"
    if d["nb_paiements"] == 0:
        return f"Pas d'encaissement {sujet}"
    return f"{sujet[0].upper() + sujet[1:]}, vous gardez"


def _phrase_hero(d) -> str:
    if d["nb_paiements"] == 0:
        return "Aucun paiement n'a été encaissé sur cette période."
    s = d["nb_paiements"]
    base = (f"Vos {s} paiement{'s' if s > 1 else ''} ont rapporté "
            f"{_montant(d['brut'])} {d['devise']}")
    if d["variation"] is not None:
        mot = "de plus" if d["variation"] >= 0 else "de moins"
        cmp = f"qu'en {d['nom_mois_precedent']}" if d["nom_mois_precedent"] else "que sur la période précédente"
        base += f", soit {abs(round(d['variation']))} % {mot} {cmp}."
    else:
        base += "."
    if d["brut"] > 0:
        mot_devise = "dollar" if d["devise"] == "USD" else "euro" if d["devise"] == "EUR" else d["devise"].lower()
        centimes = round(float(d["net"] / d["brut"] * 100))
        base += f" Sur chaque {mot_devise} encaissé, {centimes} centimes vous reviennent."
    return base


def _hero(p, d, y):
    p.texte(MARGE, y + 16, _titre_hero(d), "SemiBold", 16, ENCRE, interlettre=-0.02)

    if d["nb_paiements"] == 0:
        for i, ligne in enumerate(p.lignes(_phrase_hero(d), "Regular", 13, L)):
            p.texte(MARGE, y + 46 + i * 19, ligne, "Regular", 13, GRIS)
        return y + HERO_H

    p.texte(MARGE, y + 86, _montant(d["net"]), "SemiBold", 56, ENCRE)
    lv = p.largeur(_montant(d["net"]), "SemiBold", 56)
    p.texte(MARGE + lv + 10, y + 86, d["devise"], "Medium", 22, GRIS)

    yp = y + 118
    for i, ligne in enumerate(p.lignes(_phrase_hero(d), "Regular", 13, L)):
        p.texte(MARGE, yp + i * 19, ligne, "Regular", 13, GRIS)

    postes = [
        ("Vous gardez", d["net"], BARRE[0]),
        ("Frais de paiement", d["frais"], BARRE[1]),
        ("Commission Xepay", d["commission"], BARRE[2]),
        ("Remboursements", d["rembourse"], BARRE[3]),
    ]
    total = sum(max(v, Decimal("0")) for _, v, _ in postes) or Decimal("1")

    yb = y + HERO_H - 44
    xb = MARGE
    for _, valeur, couleur in postes:
        larg = float(max(valeur, Decimal("0")) / total) * L
        if larg > 0:
            p.cadre(xb, yb, larg, 8, fond=couleur, rayon=1)
        xb += larg

    yl = y + HERO_H - 22
    for i, (nom, valeur, couleur) in enumerate(postes):
        col, lig = i % 2, i // 2
        x = MARGE + col * (L / 2)
        ly = yl + lig * 20
        p.cadre(x, ly - 9, 8, 8, fond=couleur, rayon=2)
        pct = float(valeur / total * 100) if total else 0.0
        p.texte(x + 14, ly, nom, "Regular", 11, GRIS)
        lp = p.largeur(nom, "Regular", 11) + 14
        p.texte(x + lp + 8, ly, _montant(valeur), "SemiBold", 11, ENCRE)
        lv = p.largeur(_montant(valeur), "SemiBold", 11)
        p.texte(x + lp + 8 + lv + 6, ly, f"{pct:.1f}".replace(".", ",") + " %", "Regular", 10, GRIS)
    return y + HERO_H


def _courbe(p, d, y):
    cumul, prec = d["cumul"], d["cumul_precedent"]
    titre = f"Encaissé depuis le début {_de_mois(d['nom_mois']) if d['nom_mois'] else 'de la période'}"
    p.texte(MARGE, y + 17, titre, "SemiBold", 14, ENCRE, interlettre=-0.01)
    p.texte(MARGE + L, y + 17, f"cumul, en {d['devise']}", "Regular", 11, GRIS, align="d")

    maxi = max([cumul[-1] if cumul else Decimal("0"), prec[-1] if prec else Decimal("0"), Decimal("1")])
    if d["nb_paiements"] == 0 and not any(prec):
        p.texte(MARGE + L / 2, y + 100, "Aucun encaissement à représenter sur cette période.",
                "Regular", 13, GRIS, align="c")
        return y + CHART_H

    px0, pw = MARGE, L - 96
    haut, bas = y + 42, y + 42 + 112
    for k in range(4):
        gy = bas - (bas - haut) * k / 3
        p.ligne(px0, gy, px0 + pw, gy, BORD)

    n, n_prec = len(cumul), len(prec)
    denom = max(n - 1, n_prec - 1, 1)

    def pts(serie):
        return [(px0 + i / denom * pw, bas - (bas - haut) * float(v) / float(maxi))
                for i, v in enumerate(serie)]

    if prec:
        p.chemin(pts(prec), couleur=GRIS, epaisseur=1.3, tirets=(3, 3.5))
    if cumul:
        courbe_pts = pts(cumul)
        p.chemin(courbe_pts, couleur=CUIVRE, epaisseur=2.2)
        fx, fy = courbe_pts[-1]
        p.cercle(fx, fy, 3.5, fond=CUIVRE, trait=Color(1, 1, 1), epaisseur=1.5)
        p.texte(fx + 8, fy - 2, _montant(d["brut"]), "SemiBold", 11, ENCRE)
        p.texte(fx + 8, fy + 11, d["nom_mois"] or "période", "Regular", 10, GRIS)
    if prec:
        px, py = pts(prec)[-1]
        p.texte(px + 8, py + 24, _montant(prec[-1]), "SemiBold", 11, GRIS)
        p.texte(px + 8, py + 37, d["nom_mois_precedent"] or "période précédente", "Regular", 10, GRIS)

    # repères de jours sur l'axe des x - un sur cinq pour ne pas tasser.
    jours_pas = max(1, n // 6)
    for i in range(0, n, jours_pas):
        p.texte(px0 + i / denom * pw, bas + 14, str(i + 1), "Regular", 9, GRIS, align="c")
    return y + CHART_H


# ─────────────────────────────────────────────────────────────────────
# Moyens de paiement / meilleurs clients (deux colonnes)
# ─────────────────────────────────────────────────────────────────────

def _titre2(p, x, l, y, titre, note=""):
    p.texte(x, y + 17, titre, "SemiBold", 15, ENCRE, interlettre=-0.01)
    if note:
        p.texte(x + l, y + 17, note, "Regular", 11, GRIS, align="d")
    return y + 30


def _moyens(p, d, y):
    x, l = MARGE, L / 2 - 14
    bas = _titre2(p, x, l, y, "Moyens de paiement", "part du montant")
    moyens = d["moyens"][:5]
    if not moyens:
        p.texte(x, bas + 24, "Aucun paiement sur la période.", "Regular", 13, GRIS)
        return y + DEUX_H
    for i, (nom, _, part) in enumerate(moyens):
        ly = bas + 10 + i * 28
        p.texte(x, ly, nom, "Regular", 12, ENCRE)
        p.texte(x + l, ly, f"{part:.0f} %", "SemiBold", 12, ENCRE, align="d")
        p.cadre(x, ly + 6, l, 5, fond=BORD, rayon=2.5)
        p.cadre(x, ly + 6, l * part / 100, 5, fond=PARTS[i % len(PARTS)], rayon=2.5)
    return y + DEUX_H


def _clients(p, d, y):
    x, l = MARGE + L / 2 + 14, L / 2 - 14
    bas = _titre2(p, x, l, y, "Meilleurs clients", f"en {d['devise']}")
    clients = d["clients"]
    if not clients:
        p.texte(x, bas + 24, "Aucun paiement sur la période.", "Regular", 13, GRIS)
        return y + DEUX_H
    for i, (email, nb, montant) in enumerate(clients):
        ly = bas + 10 + i * 28
        nom = email if len(email) <= 24 else email[:23] + "…"
        p.texte(x, ly, nom, "Regular", 12, ENCRE)
        p.texte(x, ly + 13, f"{nb} paiement{'s' if nb > 1 else ''}", "Regular", 10, GRIS)
        _somme_devise(p, x + l, ly, _montant(montant), d["devise"], "SemiBold", 12, ENCRE)
    return y + DEUX_H


# ─────────────────────────────────────────────────────────────────────
# Retraits : seule section qui peut déborder sur plusieurs pages.
# ─────────────────────────────────────────────────────────────────────

COLONNES = [
    ("Date", 0.0, "g"),
    ("Référence", 0.22, "g"),
    ("Montant, F CFA", 0.46, "d"),
    ("Taux appliqué", 0.70, "d"),
    ("Montant, USD", 1.0, "d"),
]


def _entete_table(p, x, y, l):
    for libelle, part, align in COLONNES:
        cx = x + part * l
        p.texte(cx, y + 18, libelle, "Medium", 10.5, GRIS, align=align)
    p.ligne(x, y + ENTETE_TABLE_H, x + l, y + ENTETE_TABLE_H, BORD)
    return y + ENTETE_TABLE_H


def _ligne_retrait(p, x, y, l, r):
    taux = _taux(r["taux"]) if r["taux"] is not None else "—"
    usd = _montant(r["montant_usd"]) if r["montant_usd"] is not None else "—"
    valeurs = [
        _jour_mois(r["date"]),
        r["reference"],
        _entier(r["montant_xof"]),
        taux,
        usd,
    ]
    for (libelle, part, align), val in zip(COLONNES, valeurs):
        cx = x + part * l
        police = "SemiBold" if libelle == "Montant, F CFA" else "Regular"
        p.texte(cx, y + 20, val, police, 12, ENCRE, align=align)
    p.ligne(x, y + LIGNE_H, x + l, y + LIGNE_H, BORD)


def _capacites(y_debut_page1: float) -> tuple[int, int]:
    """(lignes qui tiennent sur la page 1, lignes par page pleine) - un
    calcul PUREMENT ARITHMÉTIQUE, posé avant tout dessin, pour connaître
    le nombre total de pages dès l'en-tête de la première (« page 1 / N »)."""
    y_table_p1 = y_debut_page1 + BANDEAU_H + ENTETE_TABLE_H
    cap_p1 = max(0, int((BAS_PAGE - y_table_p1) // LIGNE_H))
    y_table_pleine = Y_ENTETE_SUITE + BANDEAU_H + ENTETE_TABLE_H
    cap_pleine = max(1, int((BAS_PAGE - y_table_pleine) // LIGNE_H_PLEINE_PAGE))
    return cap_p1, cap_pleine


def _nb_pages(nb_retraits: int, y_debut_page1: float) -> int:
    cap_p1, cap_pleine = _capacites(y_debut_page1)
    if nb_retraits <= cap_p1:
        return 1
    reste = nb_retraits - cap_p1
    return 1 + math.ceil(reste / cap_pleine)


Y_ENTETE_SUITE = 104.0


def _entete_suite(p, d, page, total):
    """En-tête condensé des pages 2+ : juste de quoi situer la suite."""
    p.logo(MARGE, 40, 22)
    p.texte(MARGE + 22 * 583 / 775 + 8, 58, "xepay", "Light", 17, CUIVRE, interlettre=-0.03)
    p.texte(MARGE + L, 58, f"Rapport {d['numero']} — suite ({page}/{total})",
            "Regular", 12, GRIS, align="d")
    p.ligne(MARGE, 80, MARGE + L, 80, BORD)
    return Y_ENTETE_SUITE


def _pied(p, d, page, total):
    """Les notes de gauche sont enveloppées dans la largeur qui leur reste
    APRÈS avoir réservé celle du bloc de droite - sinon, dès qu'elles sont
    un peu longues, elles débordent dessus (voir xepay.finance/page)."""
    y = 1074
    droite = f"xepay.finance   ·   page {page} / {total}"
    largeur_droite = p.largeur(droite, "Regular", 10.5) + 28

    notes = ["Établi par Xepay à partir des paiements encaissés sur la période."]
    if d["variation"] is not None:
        cmp = f"le mois de {d['nom_mois_precedent']}" if d["nom_mois_precedent"] else "les jours précédents"
        notes.append(f"Comparaison : {cmp}.")
    if d["partiels"]:
        n = d["partiels"]
        notes.append(f"{n} paiement{'s' if n > 1 else ''} remboursé{'s' if n > 1 else ''} "
                      "partiellement, montant non déduit.")
    notes.append("Retraits non réconciliés avec Stripe.")
    if any(r["taux"] is None for r in d["retraits"]):
        notes.append("Taux « — » : retrait antérieur au suivi du taux appliqué.")

    lignes = p.lignes("  ·  ".join(notes), "Regular", 10.5, L - largeur_droite)
    p.ligne(MARGE, y - (len(lignes) - 1) * 13 - 14, MARGE + L, y - (len(lignes) - 1) * 13 - 14, BORD)
    for i, ligne in enumerate(lignes):
        p.texte(MARGE, y - (len(lignes) - 1 - i) * 13, ligne, "Regular", 10.5, GRIS)
    p.texte(MARGE + L, y, droite, "Regular", 10.5, GRIS, align="d")


def rendre(d: dict) -> bytes:
    _polices()
    import io
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Rapport d'activité Xepay, {_periode(d['debut'], d['fin'])}")
    p = _Page(c)

    y = _entete(p, d)
    y = _hero(p, d, y) + GOUTTIERE
    y = _courbe(p, d, y) + GOUTTIERE
    bas_moyens = _moyens(p, d, y)
    bas_clients = _clients(p, d, y)
    y_table_p1 = max(bas_moyens, bas_clients) + GOUTTIERE

    retraits = d["retraits"]
    total_pages = _nb_pages(len(retraits), y_table_p1)
    cap_p1, cap_pleine = _capacites(y_table_p1)

    page = 1
    y = _bandeau(p, MARGE, y_table_p1, L, "Retraits vers votre banque")
    y = _entete_table(p, MARGE, y, L)
    if not retraits:
        p.texte(MARGE, y + 24, "Aucun retrait sur la période.", "Regular", 13, GRIS)

    i = 0
    while i < len(retraits):
        capacite = cap_p1 if page == 1 else cap_pleine
        lot = retraits[i:i + capacite]
        for r in lot:
            _ligne_retrait(p, MARGE, y, L, r)
            y += LIGNE_H
        i += len(lot)
        if i >= len(retraits):
            break
        _pied(p, d, page, total_pages)
        c.showPage()
        page += 1
        y = _entete_suite(p, d, page, total_pages)
        y = _bandeau(p, MARGE, y, L, "Retraits vers votre banque (suite)")
        y = _entete_table(p, MARGE, y, L)

    _pied(p, d, page, total_pages)
    c.showPage()
    c.save()
    return buf.getvalue()
