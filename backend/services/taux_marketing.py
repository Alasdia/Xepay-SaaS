"""Taux USD -> F CFA affiché sur le SITE PUBLIC (chantier Marketing).

PÉRIMÈTRE. Ce module ne sert QUE l'affichage marketing : « Vos devises »
sur l'accueil, le bloc « Deux devises » et le simulateur de tarifs. Il
n'intervient ni dans le crédit du solde marchand (qui lit la table
`exchange_rates`, voir routes/webhook/paiement.py:466) ni dans le retrait
(routes/payout.py, voir AVANT-LANCEMENT.md §11). D'où une table dédiée,
`marketing_fx_rates` : écrire dans `exchange_rates` changerait le montant
réellement crédité aux marchands, ce qui sort de ce chantier.

CALCUL. Le franc CFA est arrimé à l'euro à une parité FIXE de 655,957
XOF pour 1 EUR. On n'a donc besoin que du cours EUR/USD, publié chaque
jour ouvré par la Banque centrale européenne :

    USD -> XOF (référence)  =  655,957 / (USD pour 1 EUR)

MARGE. Ce taux de référence n'est pas celui que le marchand reçoit : la
conversion a un coût. On sert donc un taux NET, référence moins
MARGE_CHANGE. Une seule valeur, ici, pour tout le site - c'est le bouton
à tourner. La réponse ne la nomme ni ne la détaille : le site n'affiche
qu'un taux, jamais sa composition.

ATTENTION, ce taux est INDICATIF et sert UNIQUEMENT à l'affichage
marketing. Un vrai retrait doit passer par un devis Verto, jamais par
celui-ci (AVANT-LANCEMENT.md §11).

SOURCE. Le flux de référence de la BCE, public et sans clé :
https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml
(~1,5 ko, publié vers 16 h CET les jours ouvrés). Seul le backend
l'appelle : le navigateur ne contacte jamais un service externe.

GARDE-FOUS.
- Écart de plus de 5 % avec le dernier taux retenu : la valeur est
  refusée, on conserve l'ancienne et on journalise l'alerte.
- Panne, délai dépassé, XML illisible : on sert le dernier taux connu
  AVEC sa date, en marquant repli=True. Jamais 0, jamais de vide.
- Aucune valeur n'est jamais calculée en float : Decimal de bout en bout.
"""
import logging
import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from xml.etree import ElementTree

import requests
from sqlalchemy.orm import Session

from backend.models import MarketingFxRate

logger = logging.getLogger(__name__)

# Parité fixe XOF/EUR, fixée par traité - ce n'est pas un taux de marché.
PARITE_XOF_EUR = Decimal("655.957")

BCE_URL = os.getenv(
    "BCE_EUROFXREF_URL",
    "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml",
)
BCE_TIMEOUT = float(os.getenv("BCE_TIMEOUT_SECONDS", "8"))

# Au-delà, on soupçonne une valeur aberrante plutôt qu'un vrai mouvement.
ECART_MAX = Decimal("0.05")

# Coût de la conversion, retranché du taux de référence avant affichage.
# Appliqué à la seule jambe USD -> XOF : la jambe EUR -> USD est faite
# par Stripe au règlement, ce n'est pas notre conversion.
MARGE_CHANGE = Decimal(os.getenv("MARGE_CHANGE_XOF", "0.02"))

# Repli de tout dernier recours : utilisé UNIQUEMENT si la table est vide
# ET que la BCE est injoignable (premier démarrage sans réseau). Relevé
# sur le flux BCE du 2026-12-24 (EUR/USD = 1,0695).
TAUX_PLANCHER = Decimal("613.331")
DATE_PLANCHER = date(2026, 12, 24)

PAIRE = "USD_XOF"


def _net(reference: Decimal) -> Decimal:
    """Taux servi au site : référence moins la marge de conversion."""
    return _centimes(reference * (Decimal(1) - MARGE_CHANGE))


def _centimes(x: Decimal) -> Decimal:
    """Trois décimales : c'est la précision avec laquelle le site affiche
    le taux (« 613,331 F CFA »), pas celle d'un calcul monétaire."""
    return x.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def lire_bce() -> tuple[Decimal, date]:
    """Renvoie (cours EUR/USD, date de publication). Lève en cas d'échec."""
    reponse = requests.get(BCE_URL, timeout=BCE_TIMEOUT)
    reponse.raise_for_status()
    racine = ElementTree.fromstring(reponse.content)
    # Le flux est namespacé ; on ne présume pas du préfixe.
    jour = usd = None
    for noeud in racine.iter():
        attrs = noeud.attrib
        if "time" in attrs:
            jour = date.fromisoformat(attrs["time"])
        if attrs.get("currency") == "USD" and "rate" in attrs:
            usd = Decimal(attrs["rate"])
    if usd is None or jour is None:
        raise ValueError("flux BCE sans cours USD ou sans date")
    if usd <= 0:
        raise ValueError(f"cours EUR/USD inexploitable : {usd}")
    return usd, jour


def _dernier(db: Session) -> MarketingFxRate | None:
    return (
        db.query(MarketingFxRate)
        .filter(MarketingFxRate.paire == PAIRE)
        .order_by(MarketingFxRate.date_bce.desc(), MarketingFxRate.id.desc())
        .first()
    )


def _a_rafraichir(dernier: MarketingFxRate | None) -> bool:
    """Un seul appel réseau par jour ouvré. La BCE publie vers 16 h CET ;
    on laisse une marge et on ne redemande rien avant le lendemain."""
    if dernier is None:
        return True
    age = datetime.now(timezone.utc) - dernier.recupere_le.replace(
        tzinfo=dernier.recupere_le.tzinfo or timezone.utc
    )
    return age >= timedelta(hours=12)


def rafraichir(db: Session) -> MarketingFxRate | None:
    """Interroge la BCE et enregistre le taux s'il passe les garde-fous.
    Ne lève jamais : un échec laisse simplement le dernier taux en place."""
    dernier = _dernier(db)
    try:
        eur_usd, jour = lire_bce()
    except Exception as exc:
        logger.warning("taux marketing : BCE injoignable (%s)", exc)
        return dernier

    taux = _centimes(PARITE_XOF_EUR / eur_usd)

    if dernier is not None and dernier.taux > 0:
        ecart = abs(taux - dernier.taux) / dernier.taux
        if ecart > ECART_MAX:
            logger.error(
                "taux marketing REFUSÉ : %s (BCE %s) s'écarte de %.1f %% du "
                "dernier retenu %s (%s). On conserve l'ancien.",
                taux, jour, ecart * 100, dernier.taux, dernier.date_bce,
            )
            return dernier

    if dernier is not None and dernier.date_bce == jour:
        dernier.recupere_le = datetime.now(timezone.utc)
        db.commit()
        return dernier

    ligne = MarketingFxRate(
        paire=PAIRE,
        taux=taux,
        eur_usd=eur_usd,
        date_bce=jour,
        source="BCE",
        recupere_le=datetime.now(timezone.utc),
    )
    db.add(ligne)
    db.commit()
    db.refresh(ligne)
    logger.info("taux marketing : %s au %s (EUR/USD %s)", taux, jour, eur_usd)
    return ligne


def taux_courant(db: Session) -> dict:
    """Ce que sert la route publique. Toujours un taux et une date."""
    dernier = _dernier(db)
    if _a_rafraichir(dernier):
        dernier = rafraichir(db)

    if dernier is None:
        # Table vide ET BCE injoignable : on sert quand même quelque chose.
        return {
            "taux": float(_net(TAUX_PLANCHER)),
            "eur_usd": float(_centimes(PARITE_XOF_EUR / TAUX_PLANCHER)),
            "date": DATE_PLANCHER.isoformat(),
            "source": "BCE",
            "repli": True,
        }

    frais = datetime.now(timezone.utc) - dernier.recupere_le.replace(
        tzinfo=dernier.recupere_le.tzinfo or timezone.utc
    ) < timedelta(hours=36)
    return {
        # Taux NET, celui que le site affiche. La référence reste en base
        # (colonne `taux`) pour l'audit, elle n'est jamais servie telle quelle.
        "taux": float(_net(dernier.taux)),
        # Cours de marché EUR/USD : nécessaire pour montrer qu'un paiement
        # en euros devient des dollars chez Stripe. Cette jambe-là ne porte
        # pas notre marge.
        "eur_usd": float(dernier.eur_usd),
        "date": dernier.date_bce.isoformat(),
        "source": dernier.source,
        "repli": not frais,
    }
