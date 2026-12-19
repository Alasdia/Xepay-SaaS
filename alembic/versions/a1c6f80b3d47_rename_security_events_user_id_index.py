"""aligne le nom de l'index security_events.user_id sur la convention ORM

La prod porte idx_security_events_user_id, le modèle déclare index=True sur
SecurityEvent.user_id - donc SQLAlchemy attend ix_security_events_user_id.
Mêmes colonnes, même unicité : l'index EXISTE et couvre la requête, seul
son nom diverge. Aucun gain de performance ici.

Pourquoi le corriger quand même : c'est cette divergence de préfixe
(idx_ posé à la main sur une table déjà existante, là où create_all()
aurait posé ix_) qui a rendu silencieusement inopérants plusieurs
DROP INDEX IF EXISTS de c4f1a9d7e2b6 - ils visaient des noms en ix_ que
la prod n'a jamais portés. Et tant que l'écart subsiste, `alembic check`
proposera indéfiniment de créer ix_ puis de supprimer idx_ : or c'est
devenu le seul mécanisme de détection de dérive depuis que
IGNORED_INDEXES a été vidé (voir e2b7d4a91c05). Un faux positif permanent
dedans, et il redevient du bruit qu'on apprend à ignorer.

ALTER INDEX ... RENAME ne touche que le catalogue : pas de
reconstruction, pas de réécriture, le verrou est pris le temps de la mise
à jour d'une ligne de pg_class. Rien à voir avec un CREATE INDEX, donc ni
CONCURRENTLY ni autocommit_block() ici - la migration tourne dans la
transaction Alembic habituelle.

Le renommage est conditionnel : sur une base créée de zéro par
create_all() l'index s'appelle déjà ix_..., auquel cas il n'y a rien à
faire. Les deux cas sont tracés dans la sortie du déploiement.

Les trois écarts restants (idx_buildness_companies_customer_id en double,
idx_bncorr_workspace_status inutilisé, idx_bnllccr_workspace_status absent
du modèle) ne sont VOLONTAIREMENT pas corrigés : ils portent tous sur des
tables Buildness, vouées à être supprimées (décision du 2026-12-19).
`alembic check` les signalera donc jusqu'au retrait de ce produit.

Revision ID: a1c6f80b3d47
Revises: e2b7d4a91c05
Create Date: 2026-12-19 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1c6f80b3d47'
down_revision: Union[str, Sequence[str], None] = 'e2b7d4a91c05'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_NAME = "idx_security_events_user_id"
NEW_NAME = "ix_security_events_user_id"

_EXISTS = sa.text("""
    SELECT 1 FROM pg_class c
      JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname = 'public' AND c.relkind = 'i' AND c.relname = :name
""")


def _rename(frm: str, to: str) -> None:
    conn = op.get_bind()
    if conn.execute(_EXISTS, {"name": to}).first():
        print(f"[rename-index] {to} existe deja, rien a faire")
        return
    if not conn.execute(_EXISTS, {"name": frm}).first():
        print(f"[rename-index] {frm} introuvable, rien a renommer")
        return
    print(f"[rename-index] {frm} -> {to}")
    op.execute(f"ALTER INDEX {frm} RENAME TO {to}")


def upgrade() -> None:
    _rename(OLD_NAME, NEW_NAME)


def downgrade() -> None:
    _rename(NEW_NAME, OLD_NAME)
