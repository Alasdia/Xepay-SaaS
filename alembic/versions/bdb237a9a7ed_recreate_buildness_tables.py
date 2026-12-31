"""recree les tables du produit Buildness

Le produit Buildness (formation de LLC US + EIN via doola) est réintégré
au code (retrait du 2026-12-19 revenu en arrière) - mais f5d093ae4b21
(le DROP du 2026-12-19) N'EST PAS supprimée : l'historique Alembic est
immuable, et cette table a de toute façon déjà été réellement droppée en
prod par cette migration (déployée via deploy-ec2.yml) - en annuler le
fichier ne recrée rien côté base réelle. Cette migration refait donc en
avant ce que f5d093ae4b21.downgrade() aurait fait, à l'identique du
schéma qu'elle a supprimé : les 5 tables repartent VIDES, aucune donnée
n'est récupérable (f5d093ae4b21 ne gardait que des données de test, déjà
perdues au DROP).

Revision ID: bdb237a9a7ed
Revises: 4a03cf1d84f0
Create Date: 2026-12-31 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bdb237a9a7ed'
down_revision: Union[str, Sequence[str], None] = '4a03cf1d84f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Parents d'abord, enfants ensuite (inverse de l'ordre de suppression de
# f5d093ae4b21, imposé par les clés étrangères).
TABLES = [
    "buildness_customers",
    "buildness_companies",
    "buildness_llc_credits",
    "buildness_webhook_logs",
    "buildness_correction_requests",
]


def upgrade() -> None:
    op.create_table(
        "buildness_customers",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("xepay_merchant_id", sa.String(), sa.ForeignKey("users.id"), unique=True, nullable=False),
        sa.Column("doola_customer_id", sa.String(), unique=True, nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("first_name", sa.String(), nullable=False),
        sa.Column("last_name", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "buildness_companies",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("customer_id", sa.String(), sa.ForeignKey("buildness_customers.id"), nullable=False),
        sa.Column("doola_company_id", sa.String(), unique=True, nullable=True),
        sa.Column("company_name", sa.String(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="draft"),
        sa.Column("last_successful_step", sa.String(), nullable=True, server_default="draft"),
        sa.Column("ein_number", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_buildness_companies_customer", "buildness_companies", ["customer_id"])
    op.create_table(
        "buildness_llc_credits",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("workspace_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("stripe_checkout_session_id", sa.String(), unique=True, nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="paid_unused"),
        sa.Column("buildness_company_id", sa.String(), sa.ForeignKey("buildness_companies.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_buildness_credits_workspace_created", "buildness_llc_credits", ["workspace_id", "created_at"])
    op.create_index("idx_buildness_credits_company", "buildness_llc_credits", ["buildness_company_id"])
    op.create_table(
        "buildness_webhook_logs",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("event_id", sa.String(), unique=True, nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "buildness_correction_requests",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("workspace_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("company_id", sa.String(), sa.ForeignKey("buildness_companies.id"), nullable=False),
        sa.Column("field_label", sa.String(), nullable=False),
        sa.Column("requested_value", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_buildness_corrections_workspace_created", "buildness_correction_requests", ["workspace_id", "created_at"])
    op.create_index("idx_buildness_corrections_company", "buildness_correction_requests", ["company_id"])


def downgrade() -> None:
    # Enfants d'abord, parents ensuite.
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
