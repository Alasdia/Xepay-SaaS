"""add unique index on wallet_transactions.reference

IMPORTANT - lire avant de lancer cette migration en prod :

wallet_transactions n'apparaît dans AUCUNE migration Alembic existante
(grep sur tout alembic/versions/) - la table a été créée hors d'Alembic
(Base.metadata.create_all(), probablement avant l'introduction d'Alembic
dans ce projet). Le modèle Python (backend/models.py) déclare
`reference = Column(String, unique=True, index=True)` depuis longtemps,
mais create_all() ne modifie JAMAIS une table déjà existante - si cette
table existait avant que `unique=True` soit ajouté au modèle, la
contrainte n'a jamais été posée en base, malgré ce que dit le code
Python. C'est très probablement le cas : un double crédit du wallet sur
un même reference a été constaté en prod le 2026-11-29 (incident
process_checkout_session_payment / invoice.paid, voir commits du jour),
ce qu'une vraie contrainte UNIQUE aurait rendu impossible.

Cette migration pose donc, pour de vrai, l'index UNIQUE qui aurait dû
exister - filet de sécurité pour process_checkout_session_payment
(webhook/paiement.py), qui attrape désormais IntegrityError sur ce même
commit et abandonne proprement sans recréditer.

AVANT DE LANCER EN PROD : si des doublons existent déjà sur `reference`
(ce qui est probable vu l'incident ci-dessus), cette migration ÉCHOUE
intentionnellement avec un message listant les références concernées -
elle ne supprime et ne fusionne JAMAIS de lignes elle-même (correction
financière = décision humaine, pas automatisable ici). Dédupliquer/
corriger ces lignes manuellement, puis relancer `alembic upgrade head`.

CREATE INDEX ... CONCURRENTLY (via autocommit_block) : ne verrouille pas
la table en écriture pendant la création - nécessaire, cette table reçoit
des écritures en continu en prod.

Revision ID: a7c21f9b4e06
Revises: f3c8a1d9b274
Create Date: 2026-11-29 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c21f9b4e06'
down_revision: Union[str, Sequence[str], None] = 'f3c8a1d9b274'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX_NAME = "ux_wallet_transactions_reference"


def upgrade() -> None:
    """Upgrade schema."""
    conn = op.get_bind()
    duplicates = conn.execute(sa.text("""
        SELECT reference, COUNT(*) AS c
        FROM wallet_transactions
        WHERE reference IS NOT NULL
        GROUP BY reference
        HAVING COUNT(*) > 1
        ORDER BY c DESC
        LIMIT 20
    """)).fetchall()
    if duplicates:
        refs = ", ".join(f"{row.reference} (x{row.c})" for row in duplicates)
        raise RuntimeError(
            "Migration a7c21f9b4e06 interrompue : des doublons existent déjà "
            f"sur wallet_transactions.reference ({refs}"
            + (", ..." if len(duplicates) == 20 else "")
            + "). Impossible de poser une contrainte UNIQUE tant que ces "
            "lignes n'ont pas été corrigées/dédupliquées manuellement "
            "(correction financière - voir incident du 2026-11-29). "
            "Relancer `alembic upgrade head` une fois nettoyé."
        )
    with op.get_context().autocommit_block():
        op.create_index(
            INDEX_NAME,
            "wallet_transactions",
            ["reference"],
            unique=True,
            postgresql_concurrently=True,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.get_context().autocommit_block():
        op.drop_index(
            INDEX_NAME,
            table_name="wallet_transactions",
            postgresql_concurrently=True,
        )
