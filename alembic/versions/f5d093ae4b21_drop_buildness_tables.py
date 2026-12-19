"""supprime les tables du produit Buildness

Retrait complet du produit Buildness (formation de LLC US + EIN via le
partenaire doola) : modèles, routes, services, UI et tables. Décidé le
2026-12-19, cohérent avec le fait que doola exige un capital minimum que
Alasdia Technologies LLC n'atteint pas - l'intégration ne pouvait pas
partir en production telle quelle. L'alerte "il vous faut une LLC"
(spa/shared/llcBanner.js) est CONSERVÉE : elle sera rebranchée sur un
iFrame doola, et lit en attendant spa/shared/llcStatus.js.

Ordre de suppression imposé par les clés étrangères (l'enfant avant le
parent, sinon PostgreSQL refuse) :
  buildness_correction_requests -> buildness_companies
  buildness_llc_credits         -> buildness_companies
  buildness_companies           -> buildness_customers
  buildness_webhook_logs        (indépendante, aucune FK)

Les 5 tables contenaient des données de TEST uniquement (confirmé par
l'utilisateur le 2026-12-19 : environnement de test, aucun client réel) -
d'où un DROP franc plutôt qu'un export préalable. Les lignes de
buildness_llc_credits traçaient des paiements Stripe de 500 USD, qui
auraient exigé une conservation comptable s'il y avait eu de vrais
marchands derrière.

downgrade() recrée les tables VIDES, à l'identique du schéma supprimé.
Il rétablit la structure, jamais les données : une fois le DROP passé,
les lignes ne sont récupérables que depuis une sauvegarde de la base.

Les migrations Buildness antérieures (549773bc35bc, a3f1c9e02b7d,
d62dabcd6fd0, 5b7c36e20af4, 19a2f7d59273) ne sont PAS supprimées :
l'historique Alembic est immuable, retirer un fichier de révision
casserait la chaîne pour toute base pas encore à jour.

Les 3 index Buildness constatés en prod hors ORM
(idx_buildness_companies_customer_id en double, idx_bncorr_workspace_
status, idx_bnllccr_workspace_status) disparaissent avec leurs tables -
inutile de les traiter séparément, contrairement à ce que prévoyait
e2b7d4a91c05.

Revision ID: f5d093ae4b21
Revises: a1c6f80b3d47
Create Date: 2026-12-19 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f5d093ae4b21'
down_revision: Union[str, Sequence[str], None] = 'a1c6f80b3d47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Enfants d'abord, parents ensuite.
TABLES = [
    "buildness_correction_requests",
    "buildness_llc_credits",
    "buildness_companies",
    "buildness_customers",
    "buildness_webhook_logs",
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")


def downgrade() -> None:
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
