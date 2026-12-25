"""Rendu du rapport d'activité, repris de la maquette
frontend/pages/maquettes/rapport-mensuel.

Dessiné en ReportLab plutôt que rendu depuis le HTML : seuls reportlab et
jinja2 sont déployés (requirements.txt), et faire tourner un navigateur en
production pour imprimer une page n'en vaut pas le coût.

Toutes les coordonnées sont celles de la maquette, en PIXELS CSS (page de
794 × 1122, soit A4 à 96 dpi) — _pt() les convertit en points et retourne
l'axe Y. Garder les chiffres de la maquette tels quels est ce qui rend les
deux versions comparables à l'œil.

La typo est DM Sans, la même que le site, en instances statiques générées
depuis la variable Google Fonts (backend/assets/fonts, licence OFL jointe).
DM Sans n'a pas de fonctionnalité `tnum` : ses chiffres sont proportionnels
dans le navigateur comme ici, donc le `tabular-nums` de la maquette ne
change rien et il n'y a rien à reproduire de ce côté.
"""
import os
import re
from datetime import date
from decimal import Decimal

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

PAGE_L, PAGE_H = 794.0, 1122.0           # pixels CSS
ECH = A4[0] / PAGE_L                     # 0,75 : 96 dpi -> 72 pt
MARGE = 48.0

CUIVRE = HexColor("#bb875e")
ENCRE = HexColor("#0f1115")
GRIS = HexColor("#5b6270")
BORD = HexColor("#e7e9ee")
CREME = HexColor("#f8f3ef")
SEPARATEUR = HexColor("#e2ccba")
NET_TEXTE = HexColor("#171310")
PARTS = [HexColor(c) for c in ("#bb875e", "#cba383", "#d8bba3", "#e4cfbf", "#efe2d8")]

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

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
MILLE = " "


def _montant(v: Decimal) -> str:
    """4860.5 -> « 4 860,50 »."""
    s = f"{abs(Decimal(v)):,.2f}".replace(",", MILLE).replace(".", ",")
    return ("− " if Decimal(v) < 0 else "") + s


def _entier(v) -> str:
    return f"{int(round(float(v))):,}".replace(",", MILLE)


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
        un objet texte : setCharSpace n'existe pas sur le canvas, et les
        gros titres de la maquette sont resserrés (-0,035 em)."""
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

    def cadre(self, x, y, l, h, fond=None, trait=None, rayon=0, epaisseur=1.0, coins=(1, 1, 1, 1)):
        """coins = (hg, hd, bd, bg) : 1 = arrondi. La maquette arrondit le
        haut de l'en-tête et le bas de la carte, jamais les deux."""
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

    def ligne(self, x1, y1, x2, y2, couleur=BORD, epaisseur=1.0):
        self.c.setStrokeColor(couleur)
        self.c.setLineWidth(epaisseur * ECH)
        self.c.line(*_pt(x1, y1), *_pt(x2, y2))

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


def _entete(p, d):
    mot = "xepay"
    lm = p.largeur(mot, "Light", 44, -0.045)
    sigle = 56 * 583 / 775          # rapport du viewBox du sigle
    p.logo(746 - lm - 11 - sigle, 44, 56)
    p.texte(746, 88, mot, "Light", 44, CUIVRE, align="d", interlettre=-0.045)
    titre, suite = "Rapport ", "d'activité"
    p.texte(48, 86, titre, "SemiBold", 36, ENCRE, interlettre=-0.035)
    p.texte(48 + p.largeur(titre, "SemiBold", 36, -0.035), 86, suite, "SemiBold", 36, CUIVRE, interlettre=-0.035)
    p.texte(48, 114, f"{_periode(d['debut'], d['fin'])}, montants en {d['devise']}", "Regular", 15, GRIS)
    if d["titulaire"]:
        p.texte(48, 134, d["titulaire"], "Regular", 15, GRIS)


def _bandeau(p, x, y, l, titre):
    p.cadre(x, y, l, 36, fond=CUIVRE, rayon=12, coins=(1, 1, 0, 0))
    p.texte(x + 18, y + 24, titre, "SemiBold", 15, ENCRE)
    return y + 36


def _somme_devise(p, x, y, valeur, devise, police, taille, couleur, align="d"):
    """Le montant, puis la devise en plus petit — le `.de` de la maquette."""
    suffixe = f" {devise}"
    ld = p.largeur(suffixe, "Medium", taille * 0.68)
    if align == "d":
        p.texte(x, y, suffixe, "Medium", taille * 0.68, couleur, align="d")
        p.texte(x - ld, y, valeur, police, taille, couleur, align="d")
    else:
        lv = p.largeur(valeur, police, taille)
        p.texte(x, y, valeur, police, taille, couleur)
        p.texte(x + lv, y, suffixe, "Medium", taille * 0.68, couleur)
    return ld


def _kpis(p, d, y):
    L, H = 492, 112
    bas = _bandeau(p, 48, y, L, "Encaissements et frais")
    p.cadre(48, bas, L, H - 36, fond=CREME, rayon=12, coins=(0, 0, 1, 1))
    # 164 px de colonne : le libellé doit tenir, sinon il déborde sur la
    # case voisine. La comparaison porte sur la période précédente de
    # même durée, explicitée en pied de page.
    sous = "Encaissé" if d["variation"] is None else f"Encaissé, {d['variation']:+.0f} %"
    cases = [
        (_montant(d["brut"]), sous),
        (_montant(d["commission"] + d["frais"]), "Total des frais"),
        (_montant(d["rembourse"]), "Remboursé"),
    ]
    col = L / 3
    for i, (valeur, libelle) in enumerate(cases):
        x = 48 + i * col + 18
        if i:
            p.ligne(48 + i * col, bas + 12, 48 + i * col, bas + H - 48, SEPARATEUR)
        _somme_devise(p, x, bas + 32, valeur, d["devise"], "SemiBold", 23, ENCRE, align="g")
        p.texte(x, bas + 54, libelle, "Regular", 13, GRIS)
    return y + H


def _carte_net(p, d, y):
    x, L, H = 558, 188, 112
    p.cadre(x, y, L, H, fond=CUIVRE, rayon=12)
    p.texte(x + 18, y + 34, "Vous gardez", "Medium", 14, NET_TEXTE)
    _somme_devise(p, x + 18, y + 86, _montant(d["net"]), d["devise"], "SemiBold", 27, NET_TEXTE, align="g")


def _brut_au_net(p, d, y):
    L = 334
    bas = _bandeau(p, 48, y, L, "Du brut au net")
    lignes = [
        ("Paiements reçus", d["brut"], False),
        ("Remboursements", -d["rembourse"], False),
        ("Commission Xepay", -d["commission"], False),
        ("Frais de paiement", -d["frais"], False),
        ("Montant net", d["net"], True),
    ]
    hl = 36
    p.cadre(48, bas, L, hl * len(lignes), trait=BORD, rayon=12, coins=(0, 0, 1, 1))
    for i, (libelle, valeur, total) in enumerate(lignes):
        ly = bas + i * hl
        if total:
            p.cadre(48, ly, L, hl, fond=CREME, rayon=12, coins=(0, 0, 1, 1))
        else:
            p.ligne(48, ly + hl, 48 + L, ly + hl, BORD)
        police = "SemiBold" if total else "Regular"
        p.texte(48 + 18, ly + 23, libelle, police, 14, ENCRE)
        _somme_devise(p, 48 + L - 18, ly + 23, _montant(valeur), d["devise"], police, 14, ENCRE)
    return bas + hl * len(lignes)


def _titre2(p, x, l, y, titre, note=""):
    p.texte(x, y + 17, titre, "SemiBold", 17, ENCRE, interlettre=-0.02)
    if note:
        p.texte(x + l, y + 17, note, "Regular", 13, GRIS, align="d")
    p.ligne(x, y + 25, x + l, y + 25, CUIVRE, 1.5)
    return y + 25


def _moyens(p, d, y):
    x, L = 416, 330
    bas = _titre2(p, x, L, y, "Moyens de paiement", "part du montant")
    moyens = d["moyens"][:5]
    cy, r, ri = bas + 16 + 52, 52, 32
    if moyens:
        angle = 90.0
        for i, (_, _, part) in enumerate(moyens):
            delta = -360.0 * part / 100.0
            p.c.saveState()
            p.c.setFillColor(PARTS[i % len(PARTS)])
            chemin = p.c.beginPath()
            px, py = _pt(x + r, cy)
            chemin.moveTo(px, py)
            chemin.arcTo(px - r * ECH, py - r * ECH, px + r * ECH, py + r * ECH, angle, delta)
            chemin.close()
            p.c.drawPath(chemin, stroke=0, fill=1)
            p.c.restoreState()
            angle += delta
        p.c.setFillColorRGB(1, 1, 1)
        p.c.circle(*_pt(x + r, cy), ri * ECH, stroke=0, fill=1)
        p.texte(x + r, cy - 2, str(d["nb_paiements"]), "SemiBold", 19, ENCRE, align="c")
        p.texte(x + r, cy + 14, "paiements" if d["nb_paiements"] > 1 else "paiement", "Regular", 10, GRIS, align="c")
    xl = x + 2 * r + 22
    for i, (nom, _, part) in enumerate(moyens):
        ly = bas + 16 + 11 + i * 20
        p.c.setFillColor(PARTS[i % len(PARTS)])
        p.cadre(xl, ly - 8, 11, 11, fond=PARTS[i % len(PARTS)], rayon=3)
        p.texte(xl + 20, ly, nom, "Regular", 14, ENCRE)
        p.texte(x + L, ly, f"{part:.0f} %", "SemiBold", 14, ENCRE, align="d")
    if not moyens:
        p.texte(x, bas + 40, "Aucun paiement sur la période.", "Regular", 14, GRIS)
    return bas + 16 + 2 * r


def _par_jour(p, d, y):
    L, H = 698, 150
    note = ""
    if d["meilleur_jour"]:
        j, m = d["meilleur_jour"]
        note = f"meilleur jour : {j.day} {MOIS[j.month - 1]}, {_montant(m)} {d['devise']}"
    bas = _titre2(p, 48, L, y, "Encaissé par jour", note) + 14
    jours = d["jours"]
    maxi = max((m for _, m in jours), default=Decimal("0"))
    axe = bas + H - 18
    # Gouttière à gauche pour les graduations, sinon elles se posent sur
    # la première barre.
    gx, gl = 48 + 46, L - 46
    # Graduations : trois intervalles dont le PAS est rond (1, 2, 2,5 ou 5
    # fois une puissance de dix), sinon on affiche des 833 et des 1 667.
    if maxi > 0:
        brut = maxi / 3
        ordre = Decimal(10) ** (len(str(int(brut))) - 1) if brut >= 1 else Decimal("0.1")
        pas = next(Decimal(str(k)) * ordre for k in (1, 2, 2.5, 5, 10)
                   if Decimal(str(k)) * ordre >= brut)
        haut = pas * 3
        for k in range(4):
            v = haut * k / 3
            gy = axe - (axe - bas) * k / 3
            p.ligne(gx, gy, gx + gl, gy, BORD)
            p.texte(gx - 8, gy + 3, _entier(v), "Regular", 9, GRIS, align="d")
    else:
        haut = Decimal("1")
        p.ligne(gx, axe, gx + gl, axe, BORD)
    larg = gl / max(len(jours), 1)
    for i, (jour, montant) in enumerate(jours):
        if montant > 0:
            h = float((axe - bas) * float(montant) / float(haut))
            bx = gx + i * larg + larg * 0.22
            p.cadre(bx, axe - h, larg * 0.56, h, fond=CUIVRE, rayon=min(2.5, larg * 0.28))
        if len(jours) <= 31 and (jour.day == 1 or jour.day % 5 == 0):
            p.texte(gx + i * larg + larg / 2, axe + 12, str(jour.day), "Regular", 9, GRIS, align="c")
    return bas + H


def _clients(p, d, y):
    L = 440
    bas = _bandeau(p, 48, y, L, "Meilleurs clients")
    clients = d["clients"]
    hl = 36
    n = max(len(clients), 1)
    p.cadre(48, bas, L, hl * n, trait=BORD, rayon=12, coins=(0, 0, 1, 1))
    if not clients:
        p.texte(48 + 18, bas + 23, "Aucun paiement sur la période.", "Regular", 14, GRIS)
    for i, (email, nb, montant) in enumerate(clients):
        ly = bas + i * hl
        if i < len(clients) - 1:
            p.ligne(48, ly + hl, 48 + L, ly + hl, BORD)
        nom = email if len(email) <= 28 else email[:27] + "…"
        p.texte(48 + 18, ly + 23, nom, "Regular", 14, ENCRE)
        p.texte(48 + 250, ly + 23, f"{nb} paiement{'s' if nb > 1 else ''}", "Regular", 14, GRIS)
        _somme_devise(p, 48 + L - 18, ly + 23, _montant(montant), d["devise"], "SemiBold", 14, ENCRE)
    return bas + hl * n


def _retraits(p, d, y, hauteur):
    """Les retraits sont enregistrés en francs CFA : affichés tels quels,
    jamais convertis — une conversion passerait par un taux figé."""
    x, L = 516, 230
    p.cadre(x, y, L, hauteur, trait=BORD, rayon=12)
    p.texte(x + L / 2, y + 28, "Retiré sur la période", "SemiBold", 17, ENCRE, align="c", interlettre=-0.02)
    p.texte(x + L / 2, y + 70, _entier(d["retire_xof"]), "SemiBold", 27, ENCRE, align="c", interlettre=-0.04)
    p.texte(x + L / 2, y + 90, "F CFA", "Medium", 13, GRIS, align="c")
    p.texte(x + L / 2, y + 118, "Les retraits sont convertis", "Regular", 12, GRIS, align="c")
    p.texte(x + L / 2, y + 134, "à l'arrivée du virement.", "Regular", 12, GRIS, align="c")


def _pied(p, d):
    y = 1074
    p.ligne(48, y - 14, 746, y - 14, BORD)
    notes = ["Établi par Xepay à partir des paiements encaissés sur la période."]
    if d["variation"] is not None:
        jours = (d["fin"] - d["debut"]).days + 1
        notes.append(f"Comparaison : les {jours} jours précédents.")
    if d["partiels"]:
        n = d["partiels"]
        notes.append(f"{n} paiement{'s' if n > 1 else ''} remboursé{'s' if n > 1 else ''} "
                     "partiellement, montant non déduit.")
    # Les retraits (F CFA) ne sont JAMAIS réconciliés avec Stripe - aucune
    # catégorie Stripe n'y correspond, c'est un objet Verto distinct.
    notes.append("Retraits non réconciliés avec Stripe.")
    p.texte(48, y, "  ·  ".join(notes), "Regular", 11, GRIS)
    p.texte(746, y, "xepay.finance", "Regular", 11, GRIS, align="d")


def rendre(d: dict) -> bytes:
    _polices()
    import io
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Rapport d'activité Xepay, {_periode(d['debut'], d['fin'])}")
    p = _Page(c)

    _entete(p, d)
    # Le document n'est rendu QUE si la route l'a déjà vérifié contre
    # Stripe (brut/commission/frais/remboursé/net) - voir routes/reports.py,
    # qui refuse de le servir sinon. Rien à signaler ici.
    y = _kpis(p, d, 168)
    _carte_net(p, d, 168)
    y += 20
    bas_table = _brut_au_net(p, d, y)
    bas_moyens = _moyens(p, d, y)
    y = max(bas_table, bas_moyens) + 24
    y = _par_jour(p, d, y) + 24
    bas_clients = _clients(p, d, y)
    _retraits(p, d, y, bas_clients - y)
    _pied(p, d)

    c.showPage()
    c.save()
    return buf.getvalue()
