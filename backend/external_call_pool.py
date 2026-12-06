"""Pool de threads DÉDIÉ aux appels bloquants vers des services externes.

Problème résolu : Starlette exécute tout code synchrone (une route
déclarée `def` plutôt que `async def`, ou une fonction passée à
BackgroundTasks) dans UN SEUL pool de threads partagé, limité par
défaut à 40 places (`anyio.to_thread.current_default_thread_limiter()`).
Ce pool est le même pour les ~160 routes synchrones de l'app.

Or une poignée de fonctions attendent un service externe
(Stripe/Shopify) pendant des DIZAINES de secondes - retries avec
backoff, polling d'un rapport Stripe, timeouts HTTP vers l'URL webhook
choisie par le marchand. Pendant toute cette attente, elles gèlent une
place du pool sans rien calculer. Assez de ces attentes simultanées
(panne Shopify, endpoints webhook marchands injoignables) et le pool
sature : une requête purement interne, qui ne dépend d'AUCUN service
externe (lire ses transactions en base, changer un paramètre), se
retrouve à faire la queue derrière des attentes réseau qui ne la
concernent pas.

Ce limiteur est un pool SÉPARÉ et ADDITIONNEL : il ne prélève pas de
places sur les 40 par défaut, qui restent intégralement disponibles
pour tout le reste. Les fonctions lentes y sont confinées et ne peuvent
plus affamer les actions internes, quel que soit l'état de Stripe ou
Shopify.

Ce que ce pool ne fait PAS : accélérer les fonctions concernées (leur
durée dépend du service externe, pas de nous), ni augmenter la capacité
totale du serveur. C'est une cloison, pas un accélérateur.
"""
import functools
import os

import anyio

# Dimensionné pour de l'ATTENTE réseau, pas du calcul : ces threads
# dorment la quasi-totalité de leur vie. 12 permet une douzaine de
# synchronisations/livraisons webhook simultanées, tout en gardant une
# borne nette (au-delà, mieux vaut une vraie file de tâches durable
# qu'un pool plus gros). Ajustable sans redéploiement de code.
EXTERNAL_CALL_POOL_THREADS = int(os.getenv("EXTERNAL_CALL_POOL_THREADS", "12"))

# Créé au niveau module, hors boucle d'événements : vérifié comme
# supporté par anyio 4.x, et réutilisable entre plusieurs boucles.
external_call_limiter = anyio.CapacityLimiter(EXTERNAL_CALL_POOL_THREADS)


async def run_isolated(func, *args, **kwargs):
    """Exécute `func` (synchrone, bloquante) dans le pool dédié.

    À utiliser depuis un contexte async - une route `async def`, ou une
    fonction passée à BackgroundTasks qui est elle-même `async def`
    (Starlette await alors la coroutine sur la boucle, sans consommer de
    thread du pool par défaut).

    À NE PAS utiliser depuis une fonction déjà exécutée dans ce pool :
    appeler directement la fonction bloquante y est le comportement
    correct (elle occupe déjà une place, en redemander une seconde pour
    le même travail ne sert à rien et peut se bloquer elle-même si le
    pool est plein).
    """
    return await anyio.to_thread.run_sync(
        functools.partial(func, *args, **kwargs),
        limiter=external_call_limiter,
    )
