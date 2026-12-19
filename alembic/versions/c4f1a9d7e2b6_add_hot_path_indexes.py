"""index sur les colonnes chaudes (lectures + FK non indexées)

Audit du 2026-12-19 : 26 index manquants sur les chemins de lecture les
plus fréquents. PostgreSQL n'indexe PAS automatiquement les clés
étrangères (contrairement à MySQL/InnoDB) - la moitié des FK du schéma
n'avaient donc aucun index, ce qui coûte deux fois : un Seq Scan sur
chaque lecture filtrée par la FK, ET un Seq Scan sur l'enfant à chaque
DELETE du parent (vérification de l'intégrité référentielle).

Le cas le plus grave : workspace_users n'avait AUCUN index. Or
get_membership (middleware/authorization.py) fait
"WHERE user_id = ? AND workspace_id = ?" sur CHAQUE requête authentifiée
de l'API - un Seq Scan complet par appel.

Forme dominante des requêtes : "WHERE <colonne propriétaire> = ?" suivi
de "ORDER BY created_at DESC LIMIT n" (listes du dashboard, historiques,
exports). D'où des index composites (owner, created_at) plutôt que des
index simples : à coût d'écriture identique, ils servent à la fois le
filtre et le tri, ce qui supprime l'étape de tri du plan.

created_at est volontairement en ASC : PostgreSQL parcourt un index en
sens inverse aussi efficacement qu'en sens direct (Backward Index Scan),
un DESC explicite n'apporterait rien tant que le tri porte sur une seule
colonne. Ne pas "corriger" en ajoutant DESC.

idx_notifications_workspace_unread est PARTIEL (WHERE read_at IS NULL) :
le badge de la cloche interroge "workspace_id = ? AND read_at IS NULL"
en permanence (polling), et un index partiel ne contient que les lignes
non lues - quelques entrées par workspace au lieu de tout l'historique.

CONCURRENTLY : un CREATE INDEX ordinaire prend un verrou SHARE qui
bloque toutes les écritures de la table pendant la construction. Sur
payments/wallet_transactions en production, c'est une interruption de
service. CONCURRENTLY ne bloque pas les écritures, mais interdit toute
transaction englobante - or Alembic en ouvre une par défaut ("Will assume
transactional DDL").

Sortie de transaction : op.get_context().autocommit_block(), et SURTOUT
PAS op.execute("COMMIT"). Le COMMIT brut est le réflexe hérité de
psycopg2/SQLAlchemy 1.x ; il ÉCHOUE ici (vérifié en production le
2026-12-19, run GitHub Actions 50527309700) parce que SQLAlchemy 2.x
rouvre immédiatement une transaction au statement suivant - le CREATE
INDEX CONCURRENTLY retombe donc dans un bloc transactionnel et PostgreSQL
le rejette avec "CREATE INDEX CONCURRENTLY cannot run inside a
transaction block". autocommit_block() est l'API Alembic prévue pour ça :
elle sort réellement du mode transactionnel pour la durée du bloc.

Ce piège n'est PAS détectable par `alembic upgrade --sql` : le mode
offline rend le COMMIT littéralement, sans jamais exécuter la séquence
contre un vrai serveur. Toute modification de ce fichier doit être
validée contre une base réelle, pas seulement par le rendu SQL.

IF NOT EXISTS rend la migration rejouable : un CONCURRENTLY interrompu
laisse derrière lui un index INVALID qu'il faut supprimer à la main avant
de relancer (voir pg_index.indisvalid).

Ce lot supprime aussi 8 index REDONDANTS (voir REDUNDANT ci-dessous) :
en PostgreSQL une contrainte UNIQUE *est* implémentée par un index, donc
déclarer unique=True ET index=True (ou un Index() explicite) sur la même
colonne construit deux structures identiques - chaque écriture en
maintient deux au lieu d'une, pour zéro gain en lecture. Même logique
pour un index simple dont la colonne est déjà la colonne de TÊTE d'un
index composite : PostgreSQL utilise un préfixe d'index composite comme
s'il s'agissait d'un index dédié, le simple ne sert plus à rien.

Aucune de ces 8 n'adosse une contrainte (vérifié : les contraintes UNIQUE
portent des noms distincts, générés par PostgreSQL ou explicites -
uq_profiles_verto_company_id, refresh_tokens_token_hash_key...), donc leur
suppression ne touche à aucune garantie d'unicité.

Volontairement NON indexé (colonnes froides) :
  - api_logs : table déclarée mais jamais écrite ni lue (aucune
    référence hors models.py).
  - buildness_webhook_logs : seulement interrogée par event_id, déjà
    unique (donc déjà indexé).
  - Link.deleted / archived / max_uses, Payment.amount / currency /
    card_brand : filtres à faible cardinalité ou en ILIKE, toujours
    appliqués APRÈS la réduction par la colonne propriétaire, sur un
    ensemble déjà petit.

Revision ID: c4f1a9d7e2b6
Revises: b7e4c0a51f83
Create Date: 2026-12-19 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c4f1a9d7e2b6'
down_revision: Union[str, Sequence[str], None] = 'b7e4c0a51f83'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (nom, table, définition des colonnes, clause WHERE partielle)
INDEXES: list[tuple[str, str, str, str]] = [
    # Chemin le plus chaud du projet : une requête par appel API authentifié.
    ("idx_workspace_users_user_workspace", "workspace_users", "user_id, workspace_id", ""),
    ("idx_workspace_users_workspace", "workspace_users", "workspace_id", ""),

    ("idx_payments_user_created", "payments", "user_id, created_at", ""),
    ("idx_payments_link_status", "payments", "link_id, status", ""),

    ("idx_links_user_created", "links", "user_id, created_at", ""),

    ("idx_notifications_workspace_created", "notifications", "workspace_id, created_at", ""),
    ("idx_notifications_workspace_unread", "notifications", "workspace_id", "read_at IS NULL"),

    ("idx_security_events_workspace_created", "security_events", "workspace_id, created_at", ""),

    ("idx_withdrawals_user_created", "withdrawals", "user_id, created_at", ""),
    ("idx_withdrawals_wallet", "withdrawals", "wallet_id", ""),

    ("idx_wallet_tx_user_created", "wallet_transactions", "user_id, created_at", ""),
    ("idx_wallet_tx_wallet", "wallet_transactions", "wallet_id", ""),
    ("idx_wallet_tx_related_user", "wallet_transactions", "related_user_id", ""),

    ("idx_webhooks_user", "webhooks", "user_id", ""),
    # webhook_id porte ON DELETE CASCADE : sans index, chaque suppression
    # d'un webhook scanne tout le journal de livraisons.
    ("idx_webhook_logs_user_created", "webhook_delivery_logs", "user_id, created_at", ""),
    ("idx_webhook_logs_webhook", "webhook_delivery_logs", "webhook_id", ""),

    ("idx_shopify_shops_merchant", "shopify_shops", "merchant_id", ""),
    ("idx_shopify_order_payments_link", "shopify_order_payments", "link_id", ""),
    ("idx_shopify_order_payments_merchant", "shopify_order_payments", "merchant_id", ""),
    ("idx_shopify_draft_payments_link", "shopify_draft_order_payments", "link_id", ""),
    ("idx_shopify_draft_payments_merchant", "shopify_draft_order_payments", "merchant_id", ""),
    ("idx_shopify_store_requests_workspace_created", "shopify_store_requests", "workspace_id, created_at", ""),

    ("idx_buildness_companies_customer", "buildness_companies", "customer_id", ""),
    ("idx_buildness_credits_workspace_created", "buildness_llc_credits", "workspace_id, created_at", ""),
    ("idx_buildness_credits_company", "buildness_llc_credits", "buildness_company_id", ""),
    ("idx_buildness_corrections_workspace_created", "buildness_correction_requests", "workspace_id, created_at", ""),
    ("idx_buildness_corrections_company", "buildness_correction_requests", "company_id", ""),
]


# Index redondants supprimés (nom, table, définition - la définition sert au
# downgrade). La plupart ont été créés par Base.metadata.create_all(), que
# backend/main.py appelle à chaque démarrage : d'où des noms auto-générés par
# SQLAlchemy (ix_<table>_<colonne>) absents de l'historique Alembic.
REDUNDANT: list[tuple[str, str, str]] = [
    # Colonne de tête d'un composite créé ci-dessus.
    ("ix_links_user_id", "links", "user_id"),
    ("ix_notifications_workspace_id", "notifications", "workspace_id"),
    ("ix_security_events_workspace_id", "security_events", "workspace_id"),
    # Colonne déjà couverte par une contrainte UNIQUE.
    ("ix_profiles_verto_company_id", "profiles", "verto_company_id"),
    ("idx_refresh_token_hash", "refresh_tokens", "token_hash"),
    ("idx_invite_token", "workspace_invites", "token_hash"),
    # Colonne de tête d'un UNIQUE composite.
    ("ix_shopify_order_payments_shop_domain", "shopify_order_payments", "shop_domain"),
    ("ix_shopify_draft_order_payments_shop_domain", "shopify_draft_order_payments", "shop_domain"),
]


def upgrade() -> None:
    # autocommit_block() et PAS op.execute("COMMIT") : voir la note
    # "Sortie de transaction" dans le docstring.
    with op.get_context().autocommit_block():
        for name, table, columns, where in INDEXES:
            clause = f" WHERE {where}" if where else ""
            op.execute(
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} "
                f"ON {table} ({columns}){clause}"
            )

        # Après les créations, jamais avant : si la migration s'interrompt
        # en cours de route, le schéma garde un index en TROP (inoffensif)
        # plutôt qu'il n'en manque un (régression de performance).
        for name, _table, _columns in REDUNDANT:
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        for name, table, columns in REDUNDANT:
            op.execute(
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {table} ({columns})"
            )
        for name, _table, _columns, _where in reversed(INDEXES):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
