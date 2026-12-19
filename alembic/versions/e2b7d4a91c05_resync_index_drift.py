"""resynchronise les index : supprime les redondants, crée les manquants

Trois écarts modèle/prod constatés le 2026-12-19 en interrogeant
directement la base (sudo -u postgres psql -d xepay_aws), après que
l'audit de c4f1a9d7e2b6 se soit appuyé sur les seules métadonnées ORM -
qui ne décrivent PAS le schéma réel, puisque la plupart des tables ont
été créées par Base.metadata.create_all() (backend/main.py) et que
create_all() n'ajoute jamais un index à une table déjà existante.

1. Doublon réel : wallet_transactions portait DEUX index uniques sur
   `reference` (ix_wallet_transactions_reference, déclaré par le modèle,
   et ux_wallet_transactions_reference, créé hors ORM). Chaque écriture
   en maintenait deux pour une seule garantie d'unicité.

2. Index déclaré mais jamais créé : le modèle pose index=True sur
   payments.stripe_invoice_id (nécessaire pour retrouver l'Invoice d'un
   paiement au moment d'émettre une Credit Note, voir
   webhook/paiement.py), mais ix_payments_stripe_invoice_id est absent de
   la prod - create_all() ne l'a jamais ajouté à une table `payments`
   déjà en place.

3. alembic/env.py IGNORED_INDEXES était périmé DANS LES DEUX SENS : il
   déclarait "présents en prod, absents du modèle" sept index
   (ix_workspace_users_user_workspace, ix_payments_user_id...) qui
   n'existent pas, et "jamais créés en prod" deux index
   (ix_users_stripe_customer_id, ix_users_stripe_subscription_id) qui y
   sont bien. Corrigé dans le même lot que cette migration.

Pourquoi cette migration INTROSPECTE au lieu de lister des noms en dur :
l'inventaire réel des index n'est pas connaissable depuis le dépôt (la
base n'est joignable que depuis le VPC), et c'est précisément en se
fiant à une liste écrite à la main que l'écart n°3 est passé inaperçu
pendant deux mois. Le critère de suppression est donc vérifié À
L'EXÉCUTION contre pg_index, et chaque décision est tracée dans la
sortie du déploiement.

Critère, volontairement étroit : un index est supprimé seulement si ses
colonnes sont un PRÉFIXE de celles d'un autre index de la même table.
PostgreSQL sait utiliser un préfixe d'index composite comme s'il
s'agissait d'un index dédié, donc le plus étroit n'apporte rien. S'y
ajoutent deux garde-fous : ne jamais toucher un index DONT DÉPEND une
contrainte (pg_constraint.conindid - vrai aussi bien pour la contrainte
UNIQUE/PK qu'il implémente que pour les clés étrangères qui s'y
réfèrent ; le DROP échouerait, et la contrainte est la source de vérité),
ni un index partiel (sa clause WHERE le rend non comparable).

Le critère générique n'accepte QUE deux formes, toutes deux incapables de
produire une couverture mutuelle :
  - préfixe STRICT (le couvreur a plus de colonnes) : un index plus court
    ne peut pas couvrir en retour un index plus long ;
  - colonnes identiques MAIS couvreur adossé à une contrainte : celui-ci
    est exclu des candidats, donc ne peut pas être condamné à son tour.
    C'est le cas des `ix_<table>_id` qui doublonnent `<table>_pkey`.

Deux index strictement équivalents (mêmes colonnes, aucun adossé à une
contrainte) sont EXCLUS du critère générique et traités par la liste
EXACT_DUPLICATES ci-dessous, qui nomme lequel garder. Raison : ils se
couvrent l'un l'autre, et une règle automatique les supprimerait tous les
deux - vérifié sur base réelle avant correction, l'unicité de
wallet_transactions.reference aurait purement disparu.

downgrade() ne recrée PAS les index supprimés, et c'est délibéré :
aucun plan de requête ne perd de couverture (c'est la définition même du
critère ci-dessus), donc les restaurer ne rétablirait que du surcoût
d'écriture. Seule la création du point 2 est réversible.

CONCURRENTLY + autocommit_block() : mêmes raisons qu'en c4f1a9d7e2b6,
voir son docstring (op.execute("COMMIT") ne suffit pas sous
SQLAlchemy 2.x).

Revision ID: e2b7d4a91c05
Revises: c4f1a9d7e2b6
Create Date: 2026-12-19 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e2b7d4a91c05'
down_revision: Union[str, Sequence[str], None] = 'c4f1a9d7e2b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Index déclaré par le modèle mais absent de la prod (écart n°2).
MISSING = [
    ("ix_payments_stripe_invoice_id", "payments", "stripe_invoice_id"),
]

# Paires strictement équivalentes (mêmes colonnes, aucune contrainte
# adossée) : (à supprimer, à garder). Elles ne peuvent pas être déduites
# automatiquement sans risquer de supprimer les deux - voir le docstring.
# On garde systématiquement le nom que déclare backend/models.py, pour que
# le modèle reste la source de vérité et qu'autogenerate ne reparte pas en
# boucle. Le garde-fou d'unicité est vérifié à l'exécution.
EXACT_DUPLICATES = [
    # unique=True + index=True sur WalletTransaction.reference produit
    # ix_wallet_transactions_reference ; ux_... a été créé hors ORM.
    ("ux_wallet_transactions_reference", "ix_wallet_transactions_reference"),
]

# Inventaire des index du schéma public, avec tout ce qui sert à décider :
# colonnes ordonnées, unicité, caractère partiel, et la contrainte
# éventuellement adossée.
_INVENTORY = sa.text("""
    SELECT i.indexrelid::regclass::text AS name,
           i.indrelid::regclass::text   AS tbl,
           i.indisunique                AS uniq,
           (i.indpred IS NOT NULL)      AS partial,
           EXISTS (SELECT 1 FROM pg_constraint c
                    WHERE c.conindid = i.indexrelid) AS constrained,
           (SELECT array_agg(a.attname ORDER BY k.ord)
              FROM unnest(i.indkey) WITH ORDINALITY AS k(attnum, ord)
              JOIN pg_attribute a
                ON a.attrelid = i.indrelid AND a.attnum = k.attnum) AS cols
      FROM pg_index i
      JOIN pg_class cl     ON cl.oid = i.indexrelid
      JOIN pg_namespace n  ON n.oid  = cl.relnamespace
     WHERE n.nspname = 'public'
""")


def _redundant(rows):
    """Index dont les colonnes sont un préfixe de celles d'un autre index
    de la même table. Rend des couples (index, son couvreur).

    Ne retient que les formes sans couverture mutuelle possible : préfixe
    strict, ou colonnes identiques quand le couvreur adosse une contrainte
    (donc n'est pas lui-même candidat). Voir le docstring du module."""
    by_table: dict[str, list] = {}
    for r in rows:
        by_table.setdefault(r.tbl, []).append(r)

    found = []
    for candidates in by_table.values():
        for a in sorted(candidates, key=lambda r: r.name):
            # Jamais un index qui adosse une contrainte : le DROP échouerait,
            # et la contrainte est la source de vérité, pas l'index.
            if a.constrained or a.partial or not a.cols:
                continue
            for b in sorted(candidates, key=lambda r: r.name):
                if b.name == a.name or b.partial or not b.cols:
                    continue
                if len(b.cols) < len(a.cols) or b.cols[:len(a.cols)] != list(a.cols):
                    continue
                strict_prefix = len(b.cols) > len(a.cols)
                if not strict_prefix and not b.constrained:
                    # Équivalence stricte entre deux index supprimables :
                    # hors périmètre ici, sinon les deux disparaissent.
                    continue
                # Un index unique ne cède la place qu'à un couvreur unique,
                # sinon l'unicité ne serait plus garantie par rien.
                if a.uniq and not b.uniq:
                    continue
                found.append((a, b))
                break
    return found


def upgrade() -> None:
    rows = op.get_bind().execute(_INVENTORY).fetchall()
    by_name = {r.name: r for r in rows}

    to_drop: list[str] = []

    for a, b in _redundant(rows):
        print(
            f"[index-drift] redondant: {a.tbl}.{a.name} "
            f"({','.join(a.cols)}{', UNIQUE' if a.uniq else ''}) "
            f"-> couvert par {b.name} ({','.join(b.cols)})"
        )
        to_drop.append(a.name)

    for dead, keep in EXACT_DUPLICATES:
        d, k = by_name.get(dead), by_name.get(keep)
        if d is None:
            print(f"[index-drift] doublon {dead} absent, rien a faire")
            continue
        if k is None or list(k.cols) != list(d.cols):
            print(f"[index-drift] IGNORE {dead} : {keep} absent ou colonnes differentes")
            continue
        if d.uniq and not k.uniq:
            print(f"[index-drift] IGNORE {dead} : unique, et {keep} ne l'est pas")
            continue
        print(f"[index-drift] doublon exact: {d.tbl}.{dead} -> {keep} conserve")
        to_drop.append(dead)

    if not to_drop:
        print("[index-drift] aucun index a supprimer")

    with op.get_context().autocommit_block():
        for name, table, column in MISSING:
            if name in by_name:
                print(f"[index-drift] {name} deja present, rien a creer")
                continue
            print(f"[index-drift] creation: {name} ON {table} ({column})")
            op.execute(
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} "
                f"ON {table} ({column})"
            )

        for name in to_drop:
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")


def downgrade() -> None:
    # Voir le docstring : les index redondants ne sont pas recréés.
    with op.get_context().autocommit_block():
        for name, _table, _column in MISSING:
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
