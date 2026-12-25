"""Route publique du taux USD -> F CFA affiché sur le site marketing.

Une seule source pour tout le site : « Vos devises » sur l'accueil, le
bloc « Deux devises » et le simulateur de tarifs lisent CETTE route. Le
navigateur ne contacte jamais la BCE ni aucun autre service externe.

Elle ne touche à rien du parcours d'argent : ni crédit de solde
(`exchange_rates`), ni retrait (`payout.py`). Voir
services/taux_marketing.py pour le calcul et les garde-fous.
"""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.services import taux_marketing

router = APIRouter()


@router.get("/api/public/taux/usd-xof")
def taux_usd_xof(reponse: Response, db: Session = Depends(get_db)):
    """{ "taux": 601.064, "eur_usd": 1.0695, "date": "2026-12-24",
        "source": "BCE", "repli": false }

    `taux` est le taux NET, celui que le site affiche : référence BCE
    moins le coût de la conversion (MARGE_CHANGE, services/
    taux_marketing.py). On ne sert ni la référence ni la marge : le site
    montre un taux, jamais sa composition.

    `eur_usd` est le cours de marché publié par la BCE, utilisé pour
    montrer qu'un paiement en euros devient des dollars au règlement.
    Cette jambe est faite par Stripe, elle ne porte pas notre marge.

    `repli` à True signale un taux qui n'a pas pu être rafraîchi : il
    reste exploitable et daté, le site l'affiche tel quel. On ne renvoie
    jamais 0, jamais de champ vide, et jamais d'erreur : une page
    marketing ne doit pas se casser parce que la BCE ne répond pas.
    """
    donnees = taux_marketing.taux_courant(db)
    # Une heure de cache navigateur/CDN : le taux ne bouge qu'une fois
    # par jour ouvré, inutile de rappeler le backend à chaque page.
    reponse.headers["Cache-Control"] = "public, max-age=3600"
    return donnees
