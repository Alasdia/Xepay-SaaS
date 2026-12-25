"""rapport d'activité : taux de retrait persisté + numérotation

Deux manques bloquaient le remplacement du rapport PDF par le modèle
« rapport-premium » (voir maquettes/rapport-premium, et le plan posé dans
la conversation du 2026-12-25) :

1. `USD_RATE = 577.325` est une CONSTANTE DE MODULE dans routes/payout.py,
   jamais écrite sur le retrait. Aucun retrait passé ne sait à quel taux
   il s'est fait : le rapport ne peut pas honnêtement afficher une colonne
   « Taux appliqué » sans la stocker au moment du retrait. D'où les deux
   colonnes ajoutées à `withdrawals`, nullables : les retraits antérieurs
   à cette migration resteront "—" dans le rapport, ceux d'après seront
   renseignés par routes/payout.py.

2. Le modèle affiche un numéro de rapport (« Rapport XP-2026-11-0042 »).
   Un numéro régénéré à chaque appel ne voudrait rien dire ; la table
   `report_sequences` assigne un numéro UNE fois par (workspace, période)
   et le réutilise si le même rapport est redemandé.

Revision ID: 4a03cf1d84f0
Revises: a3f1c70d9e24
Create Date: 2026-12-25 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '4a03cf1d84f0'
down_revision: Union[str, Sequence[str], None] = 'a3f1c70d9e24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("withdrawals", sa.Column("rate_applied", sa.Numeric(18, 6), nullable=True))
    op.add_column("withdrawals", sa.Column("amount_usd", sa.Numeric(18, 2), nullable=True))

    op.create_table(
        "report_sequences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workspace_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("debut", sa.Date(), nullable=False),
        sa.Column("fin", sa.Date(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_report_sequences_workspace_id", "report_sequences", ["workspace_id"])
    # Un seul numéro par workspace et par période exacte : redemander le
    # même rapport doit rendre le même numéro, jamais en émettre un second.
    op.create_unique_constraint(
        "uq_report_sequences_workspace_periode", "report_sequences",
        ["workspace_id", "debut", "fin"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_report_sequences_workspace_periode", "report_sequences", type_="unique")
    op.drop_index("ix_report_sequences_workspace_id", table_name="report_sequences")
    op.drop_table("report_sequences")
    op.drop_column("withdrawals", "amount_usd")
    op.drop_column("withdrawals", "rate_applied")
