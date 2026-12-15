"""Background computation: one computation at a time for every session, cache by key, cancellation, timeout,
errors reported, warm-up while idle, and a real simulation of the fake country in a separate process.
Taken from the tests of ``ceq-tunisie-shiny/src/app/calcul_fond.py``."""

import asyncio
import os
import time

import pytest

from openfisca_policy_app.engine import simulate
from openfisca_policy_app.engine.background import Cancelled, ComputationFailed, Timeout, Worker
from tests.fake_country import FakeCountry


def slow(duration, value):
    start = time.time()
    time.sleep(duration)
    return {"value": value, "start": start, "end": time.time(), "pid": os.getpid()}


class DatasetMissing(Exception):
    pass


def failing(*_):
    raise DatasetMissing("no dataset")


def dying(*_):
    os._exit(3)


class SlowCountry:
    """Stands for a country whose import takes time (≈ 19 s for Tunisia)."""

    def __init__(self):
        time.sleep(1.0)

    def reference_system(self):
        return None


def _worker(target=slow, **kw):
    return Worker(target=target, context="fork", **kw)


def test_one_computation_at_a_time_for_several_sessions():
    w = _worker()

    async def scenario():
        tasks = [asyncio.create_task(w.run(f"s{i}", f"k{i}", 0.4, i)) for i in range(3)]
        await asyncio.sleep(0.15)
        states = [w.state(f"s{i}") for i in range(3)]
        return await asyncio.gather(*tasks), states

    results, states = asyncio.run(scenario())
    assert [s["phase"] for s in states] == ["computing", "waiting", "waiting"]
    assert [s["ahead"] for s in states] == [0, 1, 2]
    r = sorted((x for x, _ in results), key=lambda d: d["start"])
    assert all(a["end"] <= b["start"] for a, b in zip(r, r[1:], strict=False)), "two computations overlapped"
    assert len({x["pid"] for x in r}) == 3 and not any(cached for _, cached in results)
    assert w.state("s0") is None


def test_cache_shared_between_sessions_and_bounded():
    w = _worker(cache_size=2)

    async def scenario():
        a = await w.run("A", "same", 0.1, "x")
        b = await w.run("B", "same", 5, "y")          # from the cache, without waiting 5 s
        for i in range(3):
            await w.run("A", f"k{i}", 0, i)
        return a, b

    t0 = time.monotonic()
    (ra, ca), (rb, cb) = asyncio.run(scenario())
    assert not ca and cb and ra is rb and time.monotonic() - t0 < 3
    assert w.cached("k0") is None and w.cached("k2") is not None


def test_waiting_duplicate_served_as_soon_as_the_key_is_computed():
    w = _worker()

    async def scenario():
        a = asyncio.create_task(w.run("A", "k", 0.3, "a"))
        await asyncio.sleep(0.05)
        b = asyncio.create_task(w.run("B", "other", 2.0, "b"))
        await asyncio.sleep(0.05)
        t0 = time.monotonic()
        rc, cc = await w.run("C", "k", 5, "c")
        duration = time.monotonic() - t0
        await b
        await a
        return rc, cc, duration

    rc, cc, duration = asyncio.run(scenario())
    assert cc and rc["value"] == "a" and duration < 1.5, duration
    assert [e["outcome"] for e in w.journal] == ["computed", "cache_after_wait", "computed"]


def test_cancellation_kills_the_process_and_frees_the_queue():
    w = _worker()

    async def scenario():
        t = asyncio.create_task(w.run("A", "k", 30, 0))
        await asyncio.sleep(0.3)
        t.cancel()
        with pytest.raises(Cancelled):
            await t
        b = asyncio.create_task(w.run("B", "k1", 0.4, 1))
        await asyncio.sleep(0.05)
        c = asyncio.create_task(w.run("C", "k2", 0.1, 2))
        d = asyncio.create_task(w.run("D", "k3", 0.1, 3))
        await asyncio.sleep(0.05)
        c.cancel()
        return await asyncio.gather(b, c, d, return_exceptions=True), w._lock.locked()

    res, locked = asyncio.run(scenario())
    assert isinstance(res[1], Cancelled) and res[2][0]["value"] == 3 and not locked
    assert w.cached("k") is None


def test_timeout_errors_and_dead_process():
    with pytest.raises(Timeout):
        asyncio.run(_worker(timeout=0.5).run("A", "k", 30, 0))
    with pytest.raises(ComputationFailed) as e:
        asyncio.run(_worker(failing).run("A", "k"))
    assert e.value.type == "DatasetMissing" and "no dataset" in e.value.message
    with pytest.raises(ComputationFailed) as e:
        asyncio.run(_worker(dying).run("A", "k"))
    assert "exit code 3" in e.value.message


def test_warm_up_while_idle_and_during_the_computation():
    """The process of the next request is started in advance: its warm-up (1 s here, 19 s for Tunisia)
    is not added to the request, nor to the next one in the queue."""
    w = _worker(country_factory=SlowCountry)
    w.prepare()
    time.sleep(1.5)

    async def scenario():
        t0 = time.monotonic()
        a = asyncio.create_task(w.run("A", "k1", 1.2, 1))
        await asyncio.sleep(0.05)
        await w.run("B", "k2", 0, 2)
        await a
        return time.monotonic() - t0

    total = asyncio.run(scenario())
    alive = w._ready is not None and w._ready[0].is_alive()
    w.stop()
    computed = {e["key"]: e for e in w.journal}
    assert computed["k2"]["compute"] < 0.6, computed
    assert total < 2.4 and alive


def test_simulation_of_the_fake_country_in_a_spawned_process(country):
    """Default target and ``spawn`` context of the server: same result as :func:`simulate` in process."""
    w = Worker(country_factory=FakeCountry, timeout=120)
    changes = {"taxes.vat.rate": 0.2}
    try:
        result, cached = asyncio.run(w.simulate("A", "vat", country, country.default_options(), changes))
    finally:
        w.stop()
    expected = simulate(country, country.default_options(), changes)
    assert not cached and result.country is country
    assert result.aggregates_reform == pytest.approx(expected.aggregates_reform)
    assert result.cache_key == expected.cache_key
