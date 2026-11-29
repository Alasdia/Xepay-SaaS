"""add payment stripe_invoice_id

Nécessaire pour émettre une Credit Note Stripe (et son PDF, voir
webhook/paiement.py, create_refund_credit_note_pdf) quand un paiement est
remboursé : une Credit Note est toujours rattachée à une Invoice
(credit_notes.invoice, obligatoire côté Stripe), jamais directement à un
Charge/PaymentIntent. L'Invoice elle-même est créée par invoice_creation
sur la Checkout Session (voir stripe_service.create_checkout_session) et
son id était jusqu'ici seulement lu en mémoire (session_dict["invoice"])
pour aller chercher invoice_pdf, jamais persisté - impossible de le
retrouver plus tard au moment du remboursement sans ça.

Revision ID: f3c8a1d9b274
Revises: 55a50883e113
Create Date: 2026-11-29 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3c8a1d9b274'
down_revision: Union[str, Sequence[str], None] = '55a50883e113'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("payments", sa.Column("stripe_invoice_id", sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("payments", "stripe_invoice_id")
