"""Background computation: each simulation runs in a process of its own (taken from the Tunisian app,
``ceq-tunisie-shiny/src/app/calcul_fond.py``, in production since 04/12/2026).

- The interface stays responsive during a computation (19 s for the Tunisian baseline, 16/12/2026).
- One heavy computation at a time for the whole server (memory): a lock shared by every session; later
  requests wait their turn, in order of arrival.
- Cancellation and timeout kill the process (a thread cannot be killed); the memory of a computation is given
  back to the system when its process ends.
- Results are cached by key: a request already computed, by any session, is served without computing; a
  request waiting for a key another session is computing gets it as soon as it is ready.
- The process of the next request is started in advance (*warm*): it imports the country and builds its
  reference system while idle, or during the current computation (two processes of the model at most).

The target runs in the child: :func:`simulate_in_worker` (default) calls
:func:`openfisca_policy_app.engine.simulate` on the country built by the warm-up. The :class:`Result` crosses
the process boundary without its country (the parent puts its own back): see :meth:`Worker.simulate`.

Not here (Tunisian app only, for now): extended warm-up of the options of the last request, journal file.
"""

from __future__ import annotations

import asyncio
import dataclasses
import multiprocessing as mp
import time
import traceback
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass

from openfisca_policy_app.engine.simulation import Result, simulate


class Cancelled(Exception):
    """Computation cancelled (process killed)."""


class Timeout(Exception):
    """Computation stopped after the time limit (process killed)."""


class ComputationFailed(Exception):
    """Exception raised in the computing process, or process dead without an answer."""

    def __init__(self, type_: str, message: str, trace: str = ""):
        super().__init__(f"{type_}: {message}")
        self.type, self.message, self.trace = type_, message, trace


#: Country built by the warm-up of the computing process (one per process).
_COUNTRY = None


def warm_up(country_factory: Callable[[], object]):
    """Warm-up of a computing process: builds the country and its reference system."""
    global _COUNTRY
    _COUNTRY = country_factory()
    _COUNTRY.reference_system()


def simulate_in_worker(options, changes) -> Result:
    """Default target: :func:`simulate` on the country of the warm-up, returned without its country."""
    if _COUNTRY is None:
        raise RuntimeError("computing process not warmed up (no country)")
    return dataclasses.replace(simulate(_COUNTRY, options, changes), country=None)


def worker(connection, warm):
    """Computing process: warms up BEFORE being asked, waits for ONE request ``(target, args)``, sends back
    ``("ok", result)`` or ``("error", type, message, trace)``, then ends."""
    try:
        if warm is not None:
            warm()
        target, args = connection.recv()
        connection.send(("ok", target(*args)))
    except EOFError:            # dropped before any request
        pass
    except BaseException as exc:  # noqa: BLE001 -- everything is reported to the main process
        connection.send(("error", type(exc).__name__, str(exc), traceback.format_exc()))
    finally:
        connection.close()


@dataclass
class State:
    phase: str          # "waiting" or "computing"
    since: float        # time.monotonic() at the start of the phase


class Worker:
    """Single computing queue shared by every session of the server.

    ``country_factory``: picklable callable building the country in the child (a class, or
    ``functools.partial(load_country, name, language=...)``); ``None`` with a ``target`` needing no country.
    """

    def __init__(self, country_factory=None, target=simulate_in_worker, cache_size: int = 8,
                 timeout: float = 900.0, context: str = "spawn"):
        self._target, self._cache_size, self.timeout = target, cache_size, timeout
        self._warm = None if country_factory is None else _Warm(country_factory)
        self._ready = None                  # warm (process, connection) waiting for a request
        self._context = mp.get_context(context)
        self._lock: asyncio.Lock | None = None
        self._cache: OrderedDict[str, object] = OrderedDict()
        self._queue: list[str] = []         # tokens in order of arrival (the running computation first)
        self._states: dict[str, State] = {}
        self.last_duration: float | None = None
        self.journal: deque[dict] = deque(maxlen=200)

    # --- state --------------------------------------------------------------------------------
    def cached(self, key: str):
        return self._cache.get(key)

    def state(self, token: str) -> dict | None:
        """``{"phase", "elapsed", "ahead"}`` of the request of ``token``; ``None`` if none."""
        s = self._states.get(token)
        if s is None:
            return None
        ahead = self._queue.index(token) if token in self._queue else 0
        return {"phase": s.phase, "elapsed": time.monotonic() - s.since, "ahead": ahead}

    def _note(self, key, outcome, arrival, start, ahead):
        end = time.monotonic()
        self.journal.append({"key": key, "outcome": outcome,
                             "wait": round((start if start is not None else end) - arrival, 2),
                             "compute": None if start is None else round(end - start, 2), "ahead": ahead})

    # --- computation --------------------------------------------------------------------------
    async def simulate(self, token: str, key: str, country, options, changes) -> tuple[Result, bool]:
        """:class:`Result` of ``options`` and ``changes`` with ``country`` put back, and ``True`` if cached."""
        result, cached = await self.run(token, key, options, changes)
        return dataclasses.replace(result, country=country), cached

    async def run(self, token: str, key: str, *args) -> tuple[object, bool]:
        """Result of the request ``key`` (``args`` passed to the target) and ``True`` if it comes from the cache.

        One request per token at a time (the token is the session). Raises :class:`Cancelled` (task
        cancelled), :class:`Timeout` or :class:`ComputationFailed`."""
        if key in self._cache:
            self._cache.move_to_end(key)
            self._note(key, "cache", time.monotonic(), None, 0)
            return self._cache[key], True
        if self._lock is None:              # created in the loop of the server, not at import
            self._lock, self._signal = asyncio.Lock(), asyncio.Event()
        ahead = len(self._queue)
        self._queue.append(token)
        arrival = time.monotonic()
        self._states[token] = State("waiting", arrival)
        start, released = None, False
        taken = asyncio.ensure_future(self._lock.acquire())   # place in the queue, kept until the turn
        try:
            # Wait for the turn OR for the same key computed by another session.
            while not taken.done():
                if key in self._cache:
                    self._cache.move_to_end(key)
                    self._note(key, "cache_after_wait", arrival, None, ahead)
                    return self._cache[key], True
                signal = asyncio.ensure_future(self._signal.wait())
                try:
                    await asyncio.wait({taken, signal}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    signal.cancel()
            try:
                if key in self._cache:
                    self._cache.move_to_end(key)
                    self._note(key, "cache_after_wait", arrival, None, ahead)
                    return self._cache[key], True
                start = time.monotonic()
                self._states[token] = State("computing", start)
                result = await self._in_a_process(*args)
                self.last_duration = time.monotonic() - start
                self._note(key, "computed", arrival, start, ahead)
                self._cache[key] = result
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
                self._signal.set()          # wakes the requests waiting for the same key
                self._signal = asyncio.Event()
                return result, False
            finally:
                self._lock.release()
                released = True
        except asyncio.CancelledError as exc:
            self._note(key, "cancelled", arrival, start, ahead)
            raise Cancelled("computation cancelled") from exc
        except (Timeout, ComputationFailed) as exc:
            self._note(key, "timeout" if isinstance(exc, Timeout) else "failed", arrival, start, ahead)
            raise
        finally:
            if not taken.done():
                taken.cancel()              # place given back (cancellation or answer from the cache)
            elif not taken.cancelled() and taken.exception() is None and not released:
                self._lock.release()        # turn obtained at the very moment of a cancellation
            if token in self._queue:
                self._queue.remove(token)
            self._states.pop(token, None)

    def prepare(self):
        """Starts in advance the process of the next request (warm-up while idle)."""
        if self._ready is None or not self._ready[0].is_alive():
            connection, other_end = self._context.Pipe()
            process = self._context.Process(target=worker, args=(other_end, self._warm), daemon=True)
            process.start()
            other_end.close()
            self._ready = (process, connection)

    def stop(self):
        """Stops the warm process (end of the server, tests)."""
        if self._ready is not None:
            process, connection = self._ready
            self._ready = None
            if process.is_alive():
                process.kill()
            process.join(5)
            connection.close()

    async def _in_a_process(self, *args):
        self.prepare()
        process, connection = self._ready
        self._ready = None
        t0 = time.monotonic()
        try:
            try:
                connection.send((self._target, args))
            except (BrokenPipeError, OSError):  # warm-up failed: its message is read below
                pass
            self.prepare()                  # the next process warms up DURING this computation
            while True:
                dead = False
                if connection.poll():
                    try:
                        message = connection.recv()
                        break
                    except (EOFError, ConnectionResetError):  # pipe closed without a message: process dead
                        process.join(5)
                        dead = True
                if dead or not process.is_alive() and not connection.poll():
                    raise ComputationFailed("ProcessInterrupted",
                                            f"the computation stopped without answering (exit code {process.exitcode})")
                if time.monotonic() - t0 > self.timeout:
                    raise Timeout(f"computation stopped after {self.timeout:.0f} s")
                await asyncio.sleep(0.25)
        finally:
            if process.is_alive():
                process.kill()
            process.join(10)
            connection.close()
            self.prepare()
        if message[0] == "ok":
            return message[1]
        _, type_, text, trace = message
        raise ComputationFailed(type_, text, trace)


@dataclass(frozen=True)
class _Warm:
    """Picklable warm-up of a computing process (``spawn`` pickles the target of the process)."""

    country_factory: Callable[[], object]

    def __call__(self):
        warm_up(self.country_factory)
