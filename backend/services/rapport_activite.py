"""Agrégats du rapport d'activité (le PDF dessiné, pas le récap Stripe).

Séparé du rendu pour être testable sans produire de PDF : tout ce que
rapport_pdf.py dessine sort d'ici, et rien n'est recalculé à l'affichage.

Conventions de montants, en configuration SaaS (fees_collector="stripe",
voir services/stripe_service.create_merchant_account) :

- Payment.application_fee_requested ne porte QUE la marge Xepay. Stripe
  prélève son propre frais directement sur le compte connecté, il n'est
  donc pas inclus dedans.
- Payment.stripe_fee_amount est le frais Stripe réel de la charge, lu sur
  balance_tx.fee_details.
- D'où la table du rapport, qui s'additionne à la main :
      brut − remboursements − commission − frais = net

La commission Xepay n'est JAMAIS remboursée (politique du 2026-11-12, voir
routes/payout.py) : elle est donc comptée sur les paiements remboursés
aussi, exactement comme elle l'a été en vrai.
"""
import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.models import Payment, Profile, ReportSequence, Withdrawal

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

# Encaissé : le paiement a bien eu lieu, même s'il a été remboursé ensuite.
STATUTS_ENCAISSES = ("paid", "refunded", "partially_refunded")

# Libellés des moyens de paiement. payment_method_type résout déjà le
# portefeuille (apple_pay/google_pay/link) avant de retomber sur le type
# Stripe — voir routes/webhook/paiement.py. card_brand sert de précision
# pour les cartes nues.
PORTEFEUILLES = {
    "apple_pay": "Apple Pay",
    "google_pay": "Google Pay",
    "link": "Link",
    "samsung_pay": "Samsung Pay",
    "amazon_pay": "Amazon Pay",
    "cashapp": "Cash App",
}
MARQUES = {
    "visa": "Visa",
    "mastercard": "Mastercard",
    "amex": "American Express",
    "discover": "Discover",
    "jcb": "JCB",
    "diners": "Diners Club",
    "unionpay": "UnionPay",
}


def _d(x) -> Decimal:
    return Decimal(str(x)) if x is not None else Decimal("0")


def _bornes(debut: date, fin: date):
    """La date de fin est INCLUSE : un rapport « du 1er au 30 » doit
    contenir le 30 en entier, pas s'arrêter à minuit."""
    d0 = datetime.combine(debut, datetime.min.time(), tzinfo=timezone.utc)
    d1 = datetime.combine(fin, datetime.max.time(), tzinfo=timezone.utc)
    return d0, d1


def _moyen(p: Payment) -> str:
    t = (p.payment_method_type or "").lower()
    if t in PORTEFEUILLES:
        return PORTEFEUILLES[t]
    marque = (p.card_brand or "").lower()
    if marque in MARQUES:
        return MARQUES[marque]
    if marque:
        return marque.title()
    if t == "card":
        return "Carte"
    return t.replace("_", " ").title() if t else "Autre"


def _paiements(db, workspace_id: str, devise: str, debut: date, fin: date):
    d0, d1 = _bornes(debut, fin)
    return (
        db.query(Payment)
        .filter(
            Payment.user_id == workspace_id,
            Payment.currency == devise,
            Payment.status.in_(STATUTS_ENCAISSES),
            Payment.created_at >= d0,
            Payment.created_at <= d1,
        )
        .order_by(Payment.created_at)
        .all()
    )


def _brut(paiements) -> Decimal:
    return sum((_d(p.amount) for p in paiements), Decimal("0"))


def _dernier_jour(annee: int, mois: int) -> int:
    return calendar.monthrange(annee, mois)[1]


def _est_mois_civil(debut: date, fin: date) -> bool:
    """Un rapport « du 1er au 30 » est un mois civil entier. Un rapport sur
    une autre plage (7 jours glissants, trimestre arbitraire...) n'en est
    pas un : la comparaison « qu'en octobre » n'aurait alors aucun sens,
    et on retombe sur la période précédente de même durée."""
    return (
        debut.day == 1
        and (debut.year, debut.month) == (fin.year, fin.month)
        and fin.day == _dernier_jour(fin.year, fin.month)
    )


def _mois_precedent(debut: date) -> tuple[date, date]:
    annee, mois = (debut.year - 1, 12) if debut.month == 1 else (debut.year, debut.month - 1)
    return date(annee, mois, 1), date(annee, mois, _dernier_jour(annee, mois))


def numero_rapport(db, workspace_id: str, debut: date, fin: date) -> str:
    """« Rapport XP-2026-11-0042 » : un numéro par (workspace, période)
    EXACTE, assigné une seule fois (voir models.ReportSequence) — le même
    rapport redemandé renvoie toujours le même numéro."""
    ligne = (
        db.query(ReportSequence)
        .filter(ReportSequence.workspace_id == workspace_id,
                ReportSequence.debut == debut, ReportSequence.fin == fin)
        .first()
    )
    if ligne is None:
        suivant = (db.query(func.max(ReportSequence.numero))
                   .filter(ReportSequence.workspace_id == workspace_id).scalar() or 0) + 1
        ligne = ReportSequence(workspace_id=workspace_id, debut=debut, fin=fin, numero=suivant)
        db.add(ligne)
        try:
            db.commit()
        except IntegrityError:
            # Deux requêtes concurrentes pour LA MÊME période : l'une perd
            # la course sur la contrainte unique — on relit celle qui a
            # gagné plutôt que d'échouer ou d'en émettre un second numéro.
            db.rollback()
            ligne = (
                db.query(ReportSequence)
                .filter(ReportSequence.workspace_id == workspace_id,
                        ReportSequence.debut == debut, ReportSequence.fin == fin)
                .first()
            )
    return f"XP-{fin.year}-{fin.month:02d}-{ligne.numero:04d}"


def collecter(db, workspace_id: str, debut: date, fin: date, devise: str = "USD") -> dict:
    paiements = _paiements(db, workspace_id, devise, debut, fin)

    brut = _brut(paiements)
    # Seuls les remboursements TOTAUX ont un montant connu : Stripe ne nous
    # renvoie pas le partiel par transaction et rien ne le stocke. Les
    # partiels sont donc comptés à part et signalés sur le document plutôt
    # que devinés — sans quoi la table ne s'additionnerait plus.
    rembourse = sum((_d(p.amount) for p in paiements if p.status == "refunded"), Decimal("0"))
    partiels = sum(1 for p in paiements if p.status == "partially_refunded")

    commission = sum(
        (_d(p.application_fee_requested if p.application_fee_requested is not None else p.fee_amount)
         for p in paiements),
        Decimal("0"),
    )
    frais = sum((_d(p.stripe_fee_amount) for p in paiements), Decimal("0"))
    net = brut - rembourse - commission - frais

    # Mois civil entier -> comparé au VRAI mois précédent (longueur propre,
    # pas glissante) : « 14 % de plus qu'en octobre » doit comparer à
    # octobre, pas aux 30 jours avant le 1er novembre (ce qui inclut 2
    # jours d'octobre en trop et en exclut 2 de la fin). Sinon, on retombe
    # sur une période précédente de même durée, sans nom de mois.
    if _est_mois_civil(debut, fin):
        p_debut, p_fin = _mois_precedent(debut)
        nom_mois, nom_mois_precedent = MOIS[fin.month - 1], MOIS[p_debut.month - 1]
    else:
        duree = fin - debut
        p_debut, p_fin = debut - duree - timedelta(days=1), debut - timedelta(days=1)
        nom_mois = nom_mois_precedent = None

    paiements_precedents = _paiements(db, workspace_id, devise, p_debut, p_fin)
    precedent = _brut(paiements_precedents)
    variation = float((brut - precedent) / precedent * 100) if precedent else None

    # Courbe cumulée de la période, et son équivalent sur la période
    # précédente (même position relative, jour par jour) — c'est la ligne
    # pointillée de comparaison du modèle « rapport-premium ». Si le mois
    # précédent est plus court (ex. février), la série s'arrête net plutôt
    # que d'inventer des jours.
    par_jour = defaultdict(Decimal)
    for p in paiements:
        par_jour[p.created_at.date()] += _d(p.amount)
    n = (fin - debut).days + 1
    jours = [(debut + timedelta(days=i), par_jour.get(debut + timedelta(days=i), Decimal("0")))
             for i in range(n)]
    cumul, c = [], Decimal("0")
    for _, montant in jours:
        c += montant
        cumul.append(c)

    # Bornée par SA PROPRE longueur, pas par n : un mois de 31 jours comparé
    # à un mois de 30 (ou l'inverse) ne doit perdre ni son premier ni son
    # dernier jour. cumul_precedent peut donc être plus long ou plus court
    # que cumul — au rendu, les deux partagent seulement leurs n premiers
    # jours ; au-delà, le dernier point de la série la plus longue se lit
    # à part (comme le fait le modèle avec l'étiquette « 4 263,00 »).
    par_jour_prec = defaultdict(Decimal)
    for p in paiements_precedents:
        par_jour_prec[p.created_at.date()] += _d(p.amount)
    n_prec = (p_fin - p_debut).days + 1
    cumul_precedent, c = [], Decimal("0")
    for i in range(n_prec):
        c += par_jour_prec.get(p_debut + timedelta(days=i), Decimal("0"))
        cumul_precedent.append(c)

    meilleur = max(jours, key=lambda kv: kv[1]) if jours else None
    if meilleur and meilleur[1] == 0:
        meilleur = None

    par_moyen = defaultdict(Decimal)
    for p in paiements:
        par_moyen[_moyen(p)] += _d(p.amount)
    moyens = sorted(par_moyen.items(), key=lambda kv: kv[1], reverse=True)
    moyens = [(nom, montant, float(montant / brut * 100) if brut else 0.0) for nom, montant in moyens]

    par_client = defaultdict(lambda: [0, Decimal("0")])
    for p in paiements:
        c = par_client[p.client_email or "—"]
        c[0] += 1
        c[1] += _d(p.amount)
    clients = sorted(
        ((email, nb, montant) for email, (nb, montant) in par_client.items()),
        key=lambda t: t[2], reverse=True,
    )[:5]

    # Les retraits sont enregistrés en francs CFA (le wallet est crédité en
    # amount_local, voir routes/webhook/paiement.py) : affichés tels quels,
    # jamais convertis — la conversion passerait par un taux figé. Le taux
    # et le montant USD ne sont connus QUE pour les retraits exécutés
    # depuis la migration 4a03cf1d84f0 (routes/payout.py) ; avant, ils
    # valent None et le document l'affiche comme « — », jamais une valeur
    # recalculée après coup au taux d'aujourd'hui.
    d0, d1 = _bornes(debut, fin)
    retraits_db = (
        db.query(Withdrawal)
        .filter(
            Withdrawal.user_id == workspace_id,
            Withdrawal.status != "failed",
            Withdrawal.created_at >= d0,
            Withdrawal.created_at <= d1,
        )
        .order_by(Withdrawal.created_at)
        .all()
    )
    retraits = [
        {
            "date": w.created_at.date(),
            "reference": w.reference,
            "montant_xof": _d(w.amount),
            "taux": Decimal(str(w.rate_applied)) if w.rate_applied is not None else None,
            "montant_usd": Decimal(str(w.amount_usd)) if w.amount_usd is not None else None,
        }
        for w in retraits_db
    ]
    retire_xof = sum((r["montant_xof"] for r in retraits), Decimal("0"))

    profil = db.query(Profile).filter(Profile.user_id == workspace_id).first()

    return {
        "debut": debut,
        "fin": fin,
        "devise": devise,
        "numero": numero_rapport(db, workspace_id, debut, fin),
        "titulaire": (profil.full_name if profil and profil.full_name else None),
        "brut": brut,
        "rembourse": rembourse,
        "partiels": partiels,
        "commission": commission,
        "frais": frais,
        "net": net,
        "nb_paiements": len(paiements),
        "variation": variation,
        "nom_mois": nom_mois,
        "nom_mois_precedent": nom_mois_precedent,
        "cumul": cumul,
        "cumul_precedent": cumul_precedent,
        "moyens": moyens,
        "jours": jours,
        "meilleur_jour": meilleur,
        "clients": clients,
        "retraits": retraits,
        "retire_xof": retire_xof,
    }
