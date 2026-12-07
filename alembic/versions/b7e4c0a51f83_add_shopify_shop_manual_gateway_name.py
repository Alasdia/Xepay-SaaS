"""add shopify shop manual_gateway_name

Nom de la méthode de paiement manuelle du marchand, configurable PAR
BOUTIQUE (PATCH /shopify/settings, routes/shopify.py). Cette valeur
était globale à toute la plateforme (SHOPIFY_MANUAL_GATEWAY_NAME,
services/shopify_service.py, "Xepay") : un marchand ayant nommé sa
méthode autrement voyait ses commandes ignorées silencieusement.

NULL = le défaut de la plateforme, donc aucune boutique existante ne
change de comportement après cette migration.

Revision ID: b7e4c0a51f83
Revises: f3c8a1d9b274
Create Date: 2026-12-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e4c0a51f83'
down_revision: Union[str, Sequence[str], None] = 'f3c8a1d9b274'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("shopify_shops", sa.Column("manual_gateway_name", sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("shopify_shops", "manual_gateway_name")
