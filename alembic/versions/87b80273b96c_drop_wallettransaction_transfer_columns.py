"""supprime les colonnes transfer_* de wallet_transactions (mortes)

Même constat que PR #263 (5c5c14ba5472, colonnes transfer_* de
payments), appliqué à wallet_transactions.transfer_id/transfer_amount.

Vérifié avant suppression (2026-12-22) : les TROIS points de création
d'un WalletTransaction (services/wallet_service.py,
routes/webhook/paiement.py, routes/webhook/stripe.py) omettent ces deux
colonnes. Aucune lecture ne s'y fie nulle part - ni ailleurs dans le
backend, ni côté frontend, pas même dans une réponse API (contrairement
à Payment.transfer_amount, qui était au moins sérialisé avant d'être
retiré en #263) : ces deux colonnes n'ont jamais eu le moindre
consommateur depuis leur création.

AUCUNE vérification n'a été faite sur les lignes de PRODUCTION
antérieures à la bascule direct charge - même réserve que pour la
migration 5c5c14ba5472. Confirmer
`SELECT count(*) FROM wallet_transactions WHERE transfer_id IS NOT NULL`
avant d'appliquer en production si le moindre doute existe.

Revision ID: 87b80273b96c
Revises: 5c5c14ba5472
Create Date: 2026-12-22 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '87b80273b96c'
down_revision: Union[str, Sequence[str], None] = '5c5c14ba5472'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("wallet_transactions") as batch_op:
        batch_op.drop_column("transfer_id")
        batch_op.drop_column("transfer_amount")


def downgrade() -> None:
    # Restaure le SCHÉMA (colonnes vides, nullable) - pas la donnée
    # éventuellement perdue à l'upgrade, qu'Alembic ne peut pas recréer.
    with op.batch_alter_table("wallet_transactions") as batch_op:
        batch_op.add_column(sa.Column("transfer_id", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("transfer_amount", sa.Float(), nullable=True))
