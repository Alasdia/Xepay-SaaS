"""cache du taux USD->XOF affiché sur le site public

Chantier Marketing uniquement. Table DISTINCTE de `exchange_rates`, qui
est lue par routes/webhook/paiement.py et routes/webhook/stripe.py pour
créditer les soldes marchands : y écrire le taux marketing changerait le
montant réellement crédité, ce qui sort de ce chantier. Voir
services/taux_marketing.py et AVANT-LANCEMENT.md §11.6.

Revision ID: a3f1c70d9e24
Revises: 485ab179f175
Create Date: 2026-12-25 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3f1c70d9e24'
down_revision: Union[str, Sequence[str], None] = '485ab179f175'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "marketing_fx_rates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("paire", sa.String(), nullable=False),
        sa.Column("taux", sa.Numeric(18, 8), nullable=False),
        sa.Column("eur_usd", sa.Numeric(18, 8), nullable=False),
        sa.Column("date_bce", sa.Date(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("recupere_le", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_marketing_fx_rates_paire", "marketing_fx_rates", ["paire"])
    op.create_index("ix_marketing_fx_rates_date_bce", "marketing_fx_rates", ["date_bce"])
    # Un seul taux retenu par jour de publication et par paire : le
    # rafraîchissement met à jour la ligne du jour au lieu d'en empiler.
    op.create_unique_constraint(
        "uq_marketing_fx_rates_paire_jour", "marketing_fx_rates", ["paire", "date_bce"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_marketing_fx_rates_paire_jour", "marketing_fx_rates", type_="unique")
    op.drop_index("ix_marketing_fx_rates_date_bce", table_name="marketing_fx_rates")
    op.drop_index("ix_marketing_fx_rates_paire", table_name="marketing_fx_rates")
    op.drop_table("marketing_fx_rates")
