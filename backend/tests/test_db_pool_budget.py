"""Le pool de connexions DB doit rester sous max_connections.

Chaque worker uvicorn est un processus séparé avec SON PROPRE pool
SQLAlchemy : le total réellement ouvert vers PostgreSQL est
workers × (pool_size + max_overflow). Dépasser max_connections ne
dégrade pas les performances, ça provoque des "FATAL: too many
connections" - donc une panne, pas un ralentissement.

Ce test fige l'arithmétique vérifiée le 2026-12-06 (max_connections=100
sur l'instance, --workers 2 dans l'unité systemd xepay-backend) pour
qu'une augmentation du pool ne puisse pas la dépasser silencieusement.

Il ne peut PAS lire le nombre de workers réel (il vit dans le fichier
systemd, sur le serveur) : si --workers change, c'est BACKEND_WORKERS
ci-dessous qu'il faut mettre à jour en même temps que database.py.
"""
import importlib
import os
import unittest
from unittest.mock import patch

import backend.database as database

# Constatés sur l'instance de production le 2026-12-06.
POSTGRES_MAX_CONNECTIONS = 100
BACKEND_WORKERS = 2

# Places non disponibles pour le pool applicatif : superuser_reserved_
# connections (3 par défaut), les connexions système, et une marge pour
# une migration Alembic, une session psql d'admin et le monitoring.
RESERVED_CONNECTIONS = 15
APP_CONNECTION_BUDGET = POSTGRES_MAX_CONNECTIONS - RESERVED_CONNECTIONS


class TestPoolFitsWithinMaxConnections(unittest.TestCase):
    def test_all_workers_together_stay_within_budget(self):
        per_worker = database.DB_POOL_SIZE + database.DB_MAX_OVERFLOW
        total = BACKEND_WORKERS * per_worker

        self.assertLessEqual(
            total, APP_CONNECTION_BUDGET,
            f"{BACKEND_WORKERS} workers × {per_worker} connexions = {total}, "
            f"au-delà des {APP_CONNECTION_BUDGET} places disponibles sur "
            f"max_connections={POSTGRES_MAX_CONNECTIONS} : PostgreSQL "
            "refusera les connexions excédentaires (FATAL: too many connections)",
        )

    def test_the_pool_is_not_smaller_than_it_was(self):
        """Garde-fou inverse : le calibrage du 2026-12-06 monte le total
        de 60 à 80 connexions. Le faire redescendre sous l'ancien total
        serait une régression silencieuse."""
        total = BACKEND_WORKERS * (database.DB_POOL_SIZE + database.DB_MAX_OVERFLOW)
        self.assertGreaterEqual(total, 60)

    def test_the_engine_actually_uses_the_configured_size(self):
        """Les constantes ne servent à rien si create_engine ne les
        reçoit pas."""
        self.assertEqual(database.engine.pool.size(), database.DB_POOL_SIZE)


class TestPoolIsTunableWithoutACodeDeploy(unittest.TestCase):
    def test_env_vars_override_the_defaults(self):
        """Recalibrer après un changement de --workers ne doit pas
        exiger un déploiement de code."""
        # Le module est un singleton partagé avec les autres tests du
        # run : la restauration doit avoir lieu APRÈS la sortie du
        # patch.dict (sinon elle relit les valeurs patchées), et même si
        # une assertion échoue - d'où addCleanup plutôt qu'un finally.
        self.addCleanup(importlib.reload, database)

        with patch.dict(os.environ, {"DB_POOL_SIZE": "7", "DB_MAX_OVERFLOW": "9"}):
            reloaded = importlib.reload(database)
            configured = (reloaded.DB_POOL_SIZE, reloaded.DB_MAX_OVERFLOW)

        self.assertEqual(configured, (7, 9))


if __name__ == "__main__":
    unittest.main()
