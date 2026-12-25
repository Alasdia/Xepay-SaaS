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
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from backend.models import Payment, Profile, Withdrawal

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

    # Même période, juste avant : « +14 % sur le mois dernier » n'a de sens
    # que comparé à une durée identique.
    duree = fin - debut
    p_debut = debut - duree - timedelta(days=1)
    precedent = _brut(_paiements(db, workspace_id, devise, p_debut, debut - timedelta(days=1)))
    variation = float((brut - precedent) / precedent * 100) if precedent else None

    par_moyen = defaultdict(Decimal)
    for p in paiements:
        par_moyen[_moyen(p)] += _d(p.amount)
    moyens = sorted(par_moyen.items(), key=lambda kv: kv[1], reverse=True)
    moyens = [(nom, montant, float(montant / brut * 100) if brut else 0.0) for nom, montant in moyens]

    par_jour = defaultdict(Decimal)
    for p in paiements:
        par_jour[p.created_at.date()] += _d(p.amount)
    jours = [(debut + timedelta(days=i), par_jour.get(debut + timedelta(days=i), Decimal("0")))
             for i in range((fin - debut).days + 1)]
    meilleur = max(jours, key=lambda kv: kv[1]) if jours else None
    if meilleur and meilleur[1] == 0:
        meilleur = None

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
    # jamais convertis — la conversion passerait par un taux figé.
    d0, d1 = _bornes(debut, fin)
    retire_xof = sum(
        (_d(w.amount) for w in db.query(Withdrawal).filter(
            Withdrawal.user_id == workspace_id,
            Withdrawal.status != "failed",
            Withdrawal.created_at >= d0,
            Withdrawal.created_at <= d1,
        ).all()),
        Decimal("0"),
    )

    profil = db.query(Profile).filter(Profile.user_id == workspace_id).first()

    return {
        "debut": debut,
        "fin": fin,
        "devise": devise,
        "titulaire": (profil.full_name if profil and profil.full_name else None),
        "brut": brut,
        "rembourse": rembourse,
        "partiels": partiels,
        "commission": commission,
        "frais": frais,
        "net": net,
        "nb_paiements": len(paiements),
        "variation": variation,
        "moyens": moyens,
        "jours": jours,
        "meilleur_jour": meilleur,
        "clients": clients,
        "retire_xof": retire_xof,
    }
