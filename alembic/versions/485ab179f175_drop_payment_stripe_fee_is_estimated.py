"""supprime payments.stripe_fee_is_estimated

Ajoutée par f3a9c2e81b6d (2026-11-18) pour distinguer un stripe_fee_amount
réel d'une estimation (compte resté en fees_collector="application", où
Stripe ne porte le frais sur aucune BalanceTransaction par transaction -
voir _resolve_stripe_fee_amount, routes/webhook/paiement.py).

Retirée le 2026-12-25, à la demande explicite : le flag avait fini par
casser plus qu'il ne protégeait. process_invoice_paid_event (routes/
webhook/stripe.py) le posait à True SANS CONDITION sur tout paiement
d'abonnement/facture - y compris sur les comptes fees_collector="stripe"
d'aujourd'hui, où le vrai frais est pourtant lisible sur fee_details.
Conséquence en cascade, vérifiée sur un compte réel (acct_1UiCht1BNrgAuQCJ) :
le frontend (xepayShare/commissionGlobale, transactions.js), qui lisait ce
flag pour décider s'il fallait additionner le frais Stripe à la commission
Xepay, affichait une "Commission Xepay" NÉGATIVE et une "Commission
globale" amputée du frais Stripe sur ces deux paiements.

_compute_balance_transaction_net soustrayait aussi stripe_fee_amount
UNIQUEMENT quand ce flag valait False - désormais toujours soustrait,
configuration SaaS stricte oblige (fees_collector="stripe" : Stripe
prélève son frais séparément, en plus de la commission, sur TOUS les
comptes actuels).

Un seul compte connu reste sur l'ancien modèle (fees_collector=
"application", acct_1Ud9Pg..., voir routes/reports.py) : pour lui
seulement, stripe_fee_amount - estimé, déjà inclus dans la commission
réglée - se retrouve désormais soustrait une seconde fois de
balance_transaction_net. Pas d'autre compte identifié dans ce cas à ce
jour ; à surveiller si ce compte doit être exclu ou migré.

Revision ID: 485ab179f175
Revises: 87b80273b96c
Create Date: 2026-12-25 05:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '485ab179f175'
down_revision: Union[str, Sequence[str], None] = '87b80273b96c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_column("stripe_fee_is_estimated")


def downgrade() -> None:
    # Restaure le SCHÉMA (colonne vide, nullable) - pas la donnée perdue à
    # l'upgrade, qu'Alembic ne peut pas recréer.
    with op.batch_alter_table("payments") as batch_op:
        batch_op.add_column(sa.Column("stripe_fee_is_estimated", sa.Boolean(), nullable=True))
