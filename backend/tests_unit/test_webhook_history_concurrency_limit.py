"""Testes unitários do limite de concorrência (máx. 10 conexões) em GET /history."""

import os
import sys
import threading
from unittest.mock import patch

import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from routers.webhooks import history as history_router


def test_history_semaphore_permite_ate_10_e_libera_no_finally():
    assert history_router.HISTORY_MAX_CONCURRENT_QUERIES == 10

    generators = []
    try:
        # Ocupa os 10 slots simultaneamente
        for _ in range(10):
            gen = history_router._acquire_history_query_slot()
            next(gen)
            generators.append(gen)

        # 11ª tentativa simultânea não deve conseguir adquirir sem esperar
        assert history_router._HISTORY_QUERY_SEMAPHORE.acquire(blocking=False) is False
    finally:
        for gen in generators:
            try:
                next(gen)
            except StopIteration:
                pass

    # Após liberar todos, o semáforo volta a aceitar novas aquisições normalmente
    gen_after = history_router._acquire_history_query_slot()
    next(gen_after)
    try:
        next(gen_after)
    except StopIteration:
        pass


def test_history_semaphore_retorna_429_quando_lotado_sem_estourar_pool():
    sem = threading.BoundedSemaphore(1)
    assert sem.acquire(blocking=False) is True

    try:
        with patch.object(history_router, "_HISTORY_QUERY_SEMAPHORE", sem):
            with patch.object(sem, "acquire", return_value=False):
                gen = history_router._acquire_history_query_slot()
                with pytest.raises(HTTPException) as exc_info:
                    next(gen)
                assert exc_info.value.status_code == 429
    finally:
        sem.release()
