"""Thread-safe event bus with WebSocket fan-out.

Modules publish typed events (metric ticks, simulation progress, audit,
notifications). A background relay delivers them to connected WebSocket
clients, keeping the platform real-time. All delivery happens on a
dedicated background asyncio loop so events can be raised from sync
endpoints (which run in worker threads) without deadlocks.
In production this can be swapped for Redis pub/sub with zero interface change.
"""
from __future__ import annotations

import asyncio
import threading
from collections import defaultdict
from typing import Any

_subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)

_background_loop: asyncio.AbstractEventLoop | None = None
_loop_lock = threading.Lock()


def get_background_loop() -> asyncio.AbstractEventLoop:
    """Return a long-lived event loop running on a dedicated daemon thread.

    Background tasks (simulations, model training, metric ticks) are
    scheduled here so they keep running regardless of which thread the
    request that started them executes on.
    """
    global _background_loop
    if _background_loop is None or _background_loop.is_closed():
        with _loop_lock:
            if _background_loop is None or _background_loop.is_closed():
                _background_loop = asyncio.new_event_loop()
                thread = threading.Thread(
                    target=_background_loop.run_forever,
                    daemon=True,
                    name="cloudpilot-events",
                )
                thread.start()
    return _background_loop


async def publish(event_type: str, payload: dict[str, Any]) -> None:
    """Publish an event to all subscribers of the given type (and 'all')."""
    message = {"type": event_type, "data": payload}
    loop = get_background_loop()
    targets = list(_subscribers.get(event_type, [])) + list(_subscribers.get("*", []))
    for queue in targets:
        try:
            loop.call_soon_threadsafe(queue.put_nowait, message)
        except Exception:
            pass


async def subscribe(event_type: str = "*", maxsize: int = 256) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=maxsize)
    _subscribers[event_type].append(queue)
    return queue


def unsubscribe(event_type: str, queue: asyncio.Queue) -> None:
    try:
        _subscribers.get(event_type, []).remove(queue)
    except ValueError:
        pass


async def enqueue_ws_message(queue: asyncio.Queue, message: dict) -> None:
    loop = get_background_loop()
    try:
        loop.call_soon_threadsafe(queue.put_nowait, message)
    except Exception:
        pass
