"""
gui/bridge.py
Мост между GUI и асинхронным core.

evaluate_js() в pywebview потокобезопасен — можно вызывать из любого потока.
Поэтому on_success/on_error вызываются прямо в done_callback,
без проброса через app.after().
"""
from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from typing import Any

from loguru import logger


class AsyncBridge:
    """Менеджер фонового event loop. Создаётся один раз при старте."""

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        def _run() -> None:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._loop.run_forever()

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()

        while self._loop is None:
            pass

        logger.debug("AsyncBridge started")

    def stop(self) -> None:
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)

    def run(
        self,
        coro,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        app=None,  # оставлен для совместимости, не используется
    ) -> None:
        """
        Запускает корутину в фоновом loop.
        on_success / on_error вызываются в том же фоновом потоке —
        это нормально, т.к. evaluate_js() pywebview потокобезопасен.
        """
        if self._loop is None:
            raise RuntimeError("AsyncBridge не запущен. Вызовите .start() сначала.")

        def _done(future: asyncio.Future) -> None:
            exc = future.exception()
            if exc:
                logger.error(f"AsyncBridge error: {exc}")
                if on_error:
                    try:
                        on_error(exc)
                    except Exception as e:
                        logger.error(f"on_error callback failed: {e}")
            else:
                if on_success:
                    try:
                        on_success(future.result())
                    except Exception as e:
                        logger.error(f"on_success callback failed: {e}")

        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        future.add_done_callback(_done)