"""ajoute profiles.llc_self_declared

Depuis le retrait de Buildness (f5d093ae4b21), Xepay ne forme plus de
société américaine et n'a donc plus AUCUNE source de vérité sur le fait
qu'un marchand en possède une - là où buildness_companies.status le
disait. Le bandeau "une société américaine est nécessaire" ne pouvait
donc plus que rester affiché indéfiniment.

Cette colonne porte la DÉCLARATION du marchand ("J'ai déjà une société",
bouton de fermeture du bandeau, voir spa/shared/llcBanner.js). C'est une
déclaration, jamais une preuve : Xepay n'a aucun moyen de la vérifier -
d'où un booléen et non un statut de dossier.

Persistée en base plutôt qu'en localStorage, parce qu'il s'agit d'une
affirmation sur l'entité juridique du workspace, pas d'un réglage
d'affichage : en localStorage elle serait perdue au prochain appareil ou
vidage de cache, et le bandeau réapparaîtrait comme si rien n'avait été
déclaré.

NOT NULL + server_default=false : les lignes existantes passent à false,
c'est-à-dire l'état "n'a rien déclaré" - exactement ce qu'on veut, le
bandeau reste affiché tant que le marchand ne s'est pas prononcé. Le
server_default est volontairement CONSERVÉ après la migration (pas
retiré dans un second temps) : backend/main.py appelle create_all() au
démarrage, qui ne modifie jamais une table existante - un INSERT fait par
une version du code ignorant cette colonne doit continuer à fonctionner.

Conséquence voulue côté SPA : une fois déclarée, llcStatus renvoie
"completed", ce qui masque le bandeau LLC et révèle celui des étapes
d'activation (compte USD Verto, onboarding Stripe Connect, bénéficiaire
UEMOA) - les deux restent mutuellement exclusifs sans logique
supplémentaire.

Revision ID: b8e1f4c72a09
Revises: f5d093ae4b21
Create Date: 2026-12-19 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8e1f4c72a09'
down_revision: Union[str, Sequence[str], None] = 'f5d093ae4b21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "profiles",
        sa.Column(
            "llc_self_declared",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("profiles", "llc_self_declared")
