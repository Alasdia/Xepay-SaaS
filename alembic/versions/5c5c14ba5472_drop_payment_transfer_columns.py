"""supprime les colonnes transfer_* de payments (mortes)

Ces 6 colonnes décrivaient le modèle "destination charge" : Stripe
réglait d'abord la plateforme, qui créait ensuite un objet Transfer
explicite pour faire parvenir les fonds au compte connecté. Depuis la
bascule en direct charge (Xepay configurée en SaaS Connect strict, voir
stripe_service.create_merchant_account), Stripe règle le compte connecté
directement - il n'y a plus jamais de Transfer à enregistrer.

Vérifié avant suppression (2026-12-22) : AUCUN des deux points de
création de Payment (process_checkout_session_payment,
process_invoice_paid_event) ne renseigne ces colonnes, et aucune lecture
ne s'y fie dans le backend ni le frontend en dehors de leur sérialisation
API, elle-même retirée dans ce même changement (routes/payments.py).

AUCUNE vérification n'a été faite sur les lignes de PRODUCTION
antérieures à la bascule direct charge : si des paiements créés sous
l'ancien modèle "destination" portent encore des valeurs réelles dans
ces colonnes, elles sont perdues de façon irréversible après ce
downgrade/upgrade - le downgrade restaure le SCHÉMA, jamais la donnée.
Confirmer `SELECT count(*) FROM payments WHERE transfer_id IS NOT NULL`
avant d'appliquer en production si le moindre doute existe.

Revision ID: 5c5c14ba5472
Revises: b8e1f4c72a09
Create Date: 2026-12-22 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5c5c14ba5472'
down_revision: Union[str, Sequence[str], None] = 'b8e1f4c72a09'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_column("transfer_id")
        batch_op.drop_column("transfer_amount")
        batch_op.drop_column("transfer_destination")
        batch_op.drop_column("transfer_reversed")
        batch_op.drop_column("transfer_amount_reversed")
        batch_op.drop_column("transfer_created_at")


def downgrade() -> None:
    # Restaure le SCHÉMA (colonnes vides, nullable) - pas la donnée
    # éventuellement perdue à l'upgrade, qu'Alembic ne peut pas recréer.
    with op.batch_alter_table("payments") as batch_op:
        batch_op.add_column(sa.Column("transfer_id", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("transfer_amount", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("transfer_destination", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("transfer_reversed", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("transfer_amount_reversed", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("transfer_created_at", sa.DateTime(timezone=True), nullable=True))
