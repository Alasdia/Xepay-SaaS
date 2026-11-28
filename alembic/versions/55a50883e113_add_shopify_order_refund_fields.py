"""add shopify order refund fields

Le remboursement Xepay (routes/payout.py, webhook/paiement.py) ne
touchait jusqu'ici jamais Shopify - ajoute ce qu'il faut pour
répercuter un remboursement via refundCreate (services/
shopify_order_sync_service.py::sync_order_refund_with_shopify/
sync_draft_order_refund_with_shopify) :
- shopify_transaction_id/shopify_transaction_gateway (les 2 tables) :
  référence de la transaction d'ORIGINE (orderMarkAsPaid/
  draftOrderComplete), requise par refundCreate.transactions[].parentId.
- refunded_at (les 2 tables) : marqueur de synchronisation, même
  principe que marked_paid_at/completed_at.
- shopify_order_gid (shopify_draft_order_payments uniquement) :
  draft_order_gid devient obsolète une fois le brouillon complété (il
  devient une vraie Order, avec son PROPRE gid) - sans cette colonne,
  impossible de retrouver la commande pour la rembourser.

Revision ID: 55a50883e113
Revises: ec0a44a4c2af
Create Date: 2026-11-28 18:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '55a50883e113'
down_revision: Union[str, Sequence[str], None] = 'ec0a44a4c2af'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("shopify_order_payments", sa.Column("shopify_transaction_id", sa.String(), nullable=True))
    op.add_column("shopify_order_payments", sa.Column("shopify_transaction_gateway", sa.String(), nullable=True))
    op.add_column("shopify_order_payments", sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("shopify_draft_order_payments", sa.Column("shopify_order_gid", sa.String(), nullable=True))
    op.add_column("shopify_draft_order_payments", sa.Column("shopify_transaction_id", sa.String(), nullable=True))
    op.add_column("shopify_draft_order_payments", sa.Column("shopify_transaction_gateway", sa.String(), nullable=True))
    op.add_column("shopify_draft_order_payments", sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("shopify_draft_order_payments", "refunded_at")
    op.drop_column("shopify_draft_order_payments", "shopify_transaction_gateway")
    op.drop_column("shopify_draft_order_payments", "shopify_transaction_id")
    op.drop_column("shopify_draft_order_payments", "shopify_order_gid")

    op.drop_column("shopify_order_payments", "refunded_at")
    op.drop_column("shopify_order_payments", "shopify_transaction_gateway")
    op.drop_column("shopify_order_payments", "shopify_transaction_id")
