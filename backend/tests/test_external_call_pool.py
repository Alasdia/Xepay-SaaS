"""Isolation des appels bloquants externes dans un pool de threads dédié.

Le problème corrigé : Starlette exécute tout code synchrone (route
déclarée `def`, ou fonction passée à BackgroundTasks) dans UN pool
partagé de 40 threads, le même pour les ~160 routes synchrones de l'app.
Une poignée de fonctions y attendaient Stripe/Shopify pendant des
dizaines de secondes (retries avec backoff, polling de rapport,
timeouts HTTP vers l'URL webhook du marchand) : assez d'attentes
simultanées et le pool saturait, faisant ralentir des requêtes
PUREMENT INTERNES (lire ses transactions, changer un paramètre) qui ne
dépendent d'aucun service externe.

Le test central ici est test_saturating_the_dedicated_pool_leaves_the_
default_pool_usable : c'est la garantie réelle attendue du correctif.

Les tests de forme (`async def` sur les points d'entrée convertis) ne
sont pas cosmétiques : une route redéclarée `def` repart
SILENCIEUSEMENT dans le pool par défaut de 40, et l'isolation est
perdue sans qu'aucun autre test ne s'en aperçoive.
"""
import inspect
import threading
import unittest

import anyio

import backend.database as _database
from backend.external_call_pool import (
    EXTERNAL_CALL_POOL_THREADS,
    external_call_limiter,
    run_isolated,
)


class _NullConnection:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *args, **kwargs):
        return None


_real_engine_connect = _database.engine.connect
_database.engine.connect = lambda *a, **kw: _NullConnection()
try:
    from backend.routes import payout, reports, shopify
    from backend.routes.webhook import paiement
    from backend.routes.webhook import shopify as shopify_webhook
    from backend.services.webhook_service import (
        send_webhook_event,
        send_webhook_event_blocking,
    )
finally:
    _database.engine.connect = _real_engine_connect


class TestRunIsolated(unittest.TestCase):
    def test_runs_in_a_worker_thread_not_on_the_event_loop(self):
        async def main():
            loop_thread = threading.get_ident()
            worker_thread = await run_isolated(threading.get_ident)
            return loop_thread, worker_thread

        loop_thread, worker_thread = anyio.run(main)
        self.assertNotEqual(
            loop_thread, worker_thread,
            "la fonction bloquante a tourné sur la boucle d'événements - elle y gèlerait tout le worker",
        )

    def test_borrows_from_the_dedicated_limiter_never_the_default_one(self):
        release = threading.Event()
        self.addCleanup(release.set)

        def hog():
            release.wait(10)

        async def main():
            # Les compteurs se lisent depuis la BOUCLE (current_default_
            # thread_limiter() lève hors contexte async), pendant que la
            # fonction bloquante occupe une place.
            async with anyio.create_task_group() as tg:
                tg.start_soon(run_isolated, hog)
                with anyio.fail_after(10):
                    while external_call_limiter.borrowed_tokens < 1:
                        await anyio.sleep(0.01)
                counts = (
                    external_call_limiter.borrowed_tokens,
                    anyio.to_thread.current_default_thread_limiter().borrowed_tokens,
                )
                release.set()
                return counts

        dedicated, default = anyio.run(main)
        self.assertEqual(dedicated, 1)
        self.assertEqual(
            default, 0,
            "l'appel a consommé une place du pool par défaut partagé avec les routes internes",
        )

    def test_forwards_args_and_kwargs(self):
        def concat(a, b, sep="-"):
            return f"{a}{sep}{b}"

        self.assertEqual(anyio.run(lambda: run_isolated(concat, "x", "y")), "x-y")
        self.assertEqual(anyio.run(lambda: run_isolated(concat, "x", "y", sep="+")), "x+y")

    def test_exceptions_propagate_to_the_caller(self):
        """Les helpers `..._blocking` des routes lèvent HTTPException
        depuis le thread dédié - si l'exception était avalée, FastAPI
        renverrait 200 au lieu du 404/502 attendu."""
        def boom():
            raise ValueError("échec métier")

        with self.assertRaises(ValueError):
            anyio.run(lambda: run_isolated(boom))


class TestPoolIsolationUnderSaturation(unittest.TestCase):
    def test_saturating_the_dedicated_pool_leaves_the_default_pool_usable(self):
        """LA garantie du correctif : même avec TOUTES les places du pool
        dédié occupées par des attentes Stripe/Shopify, une opération
        interne (pool par défaut) continue de passer immédiatement."""
        release = threading.Event()
        self.addCleanup(release.set)

        def hog():
            release.wait(10)

        def internal_operation():
            return "répondu"

        async def main():
            async with anyio.create_task_group() as tg:
                for _ in range(EXTERNAL_CALL_POOL_THREADS):
                    tg.start_soon(run_isolated, hog)

                # Attendre que le pool dédié soit RÉELLEMENT saturé.
                with anyio.fail_after(10):
                    while external_call_limiter.borrowed_tokens < EXTERNAL_CALL_POOL_THREADS:
                        await anyio.sleep(0.01)

                saturated = external_call_limiter.borrowed_tokens
                # Le pool par défaut (routes internes) doit répondre tout
                # de suite : s'il était contaminé, on timeout ici.
                with anyio.fail_after(5):
                    answer = await anyio.to_thread.run_sync(internal_operation)

                release.set()
                return saturated, answer

        saturated, answer = anyio.run(main)
        self.assertEqual(saturated, EXTERNAL_CALL_POOL_THREADS)
        self.assertEqual(answer, "répondu")

    def test_the_default_pool_keeps_its_full_capacity(self):
        """Le pool dédié s'AJOUTE aux 40 par défaut, il n'en prélève pas :
        réserver des places sur les 40 aurait juste déplacé la contention
        vers les ~160 routes internes."""
        async def default_capacity():
            return anyio.to_thread.current_default_thread_limiter().total_tokens

        self.assertEqual(anyio.run(default_capacity), 40)
        self.assertGreater(EXTERNAL_CALL_POOL_THREADS, 0)


class TestBlockingEntryPointsStayIsolated(unittest.TestCase):
    """Garde-fou de forme : chacun de ces points d'entrée a été converti
    en `async def` EXPRÈS pour reprendre le contrôle du pool utilisé.
    Le redéclarer `def` le renvoie silencieusement dans les 40 par
    défaut."""

    def test_converted_routes_are_async(self):
        for label, fn in [
            ("GET /reports/csv", reports.download_csv),
            ("GET /reports/pdf", reports.download_pdf),
            ("POST /payments/{id}/refund", payout.refund_payment),
            ("POST /shopify/resync", shopify.resync_shopify_payments),
        ]:
            with self.subTest(route=label):
                self.assertTrue(
                    inspect.iscoroutinefunction(fn),
                    f"{label} est redevenue une route `def` : elle repart dans le pool par défaut",
                )

    def test_their_blocking_bodies_stay_synchronous(self):
        """Le corps reste `def` : c'est lui qu'on dispatche dans le pool
        dédié. Le passer `async def` sans réécrire ses appels Stripe/DB
        en async les ferait tourner SUR la boucle d'événements - le pire
        des deux mondes."""
        for label, fn in [
            ("reports_csv", reports._download_csv_blocking),
            ("reports_pdf", reports._download_pdf_blocking),
            ("payout", payout._refund_payment_blocking),
            ("shopify", shopify._resync_shopify_payments_blocking),
            ("checkout", paiement.process_checkout_session_payment),
            ("webhook_event", send_webhook_event_blocking),
        ]:
            with self.subTest(body=label):
                self.assertFalse(inspect.iscoroutinefunction(fn))

    def test_send_webhook_event_entry_point_is_a_coroutine(self):
        """Les 8 call sites la passent à background_tasks.add_task :
        Starlette await une coroutine SUR la boucle (sans prendre de
        thread du pool par défaut), et l'attente réelle a lieu dans le
        pool dédié. Redevenue `def`, elle serait dispatchée par Starlette
        dans les 40 par défaut."""
        self.assertTrue(inspect.iscoroutinefunction(send_webhook_event))

    def test_event_loop_handlers_never_call_the_blocking_sync_directly(self):
        """Ces 2 handlers sont `async def` : un appel DIRECT y exécuterait
        la fonction bloquante sur la boucle d'événements, gelant tout le
        worker (et pas une place sur 40) le temps d'une panne Shopify.

        Analyse AST et non textuelle : la MÊME fonction appelée depuis un
        helper synchrone (lui-même déjà dispatché dans le pool dédié) est
        parfaitement correcte - seul l'appel direct depuis un `async def`
        est le défaut qu'on traque."""
        import ast
        import pathlib

        cases = [
            (pathlib.Path(shopify.__file__), "reconcile_unsynced_shopify_payments"),
            (pathlib.Path(shopify_webhook.__file__), "sync_shopify_initiated_refund"),
        ]
        for path, func_name in cases:
            with self.subTest(module=path.name):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                offenders = [
                    f"{node.name}() ligne {call.lineno}"
                    for node in ast.walk(tree)
                    if isinstance(node, ast.AsyncFunctionDef)
                    for call in ast.walk(node)
                    if isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == func_name
                ]
                self.assertEqual(
                    offenders, [],
                    f"{path.name} : {func_name} est appelée DIRECTEMENT depuis un "
                    f"`async def` ({offenders}) - elle bloquerait la boucle "
                    "d'événements au lieu de passer par run_isolated",
                )


if __name__ == "__main__":
    unittest.main()
