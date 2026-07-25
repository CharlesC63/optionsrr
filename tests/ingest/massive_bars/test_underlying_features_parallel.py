"""Concurrency tests for the underlying_features Pass-3 publish fan-out.

These accompany the ``--publish-workers`` parallelization (ticker-major
ThreadPoolExecutor, main-thread merge barrier, R4 HALT via ``.result()``
re-raise). They pin the load-bearing rails:

* **Byte-identity** — ``publish_workers=8`` produces byte-for-byte the same lake
  as the serial ``publish_workers=1`` oracle (T1). This is a hash-pinned
  research dataset; concurrency may not change one output byte.
* **Actual concurrency** (the non-vacuity floor, T2) — a ``threading.Barrier``
  proves the publish path really overlaps; if ``--publish-workers`` shipped as a
  no-op every other parallel assertion here would be vacuous, and T2 is the test
  that fails loudly in that case.
* **R4 budget HALT never degrades** under concurrency (T3), and a worker
  exception (R3' ``DerivationVersionError``) propagates OUT of ``run_derivation``
  rather than being silently swallowed in a Future (T3b — the ``.result()``
  re-raise rail).
* **Mid-run HALT resumes byte-identical** (T4), the universe-manifest merge stays
  a single main-thread writer (T5), the byte-comparison helpers are themselves
  non-vacuous (T6), and the dedicated derivation client's pool scales (T7).

The fake-S3 contract is single-sourced from ``test_underlying_features`` so the
two suites can never drift. ``_FakeS3``'s ``*_keys`` lists are order-
nondeterministic under threads, so every assertion here uses sets / ``Counter``
/ sorted views, never raw list order.
"""

from __future__ import annotations

import hashlib
import io
import json
import threading
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.ingest.massive_bars import underlying_features as uf
from optionsr.ingest.massive_bars.underlying_features import (
    UNDERLYING_FEATURES_MANIFEST_KEY,
    DerivationVersionError,
)
from optionsr.ingest.orats.paths import MonthPartition
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

from .test_underlying_features import (
    _FakeS3,
    _run,
    _write_bars,
    _write_corpactions,
)

# Three months so Pass 3 has real cross-ticker work to interleave (each ticker
# publishes 3 partitions == 3 data PUTs + 3 manifest-json PUTs).
_MONTHS = [(2024, 1), (2024, 2), (2024, 3)]


def _wide_lake(bars_root: Path, n_extra: int = 11) -> list[str]:
    """SPY + AAA..AAK (12 names) over the Jan-Mar 2024 bdays (~63 rows).

    Distinct per-ticker price/volume paths so ``dollar_vol_pctile_21d`` (cross-
    sectional) and the per-ticker columns produce real, non-degenerate bytes.
    ``idio``/``correl`` stay warm-up NaN (< 126 pairs) — still real published
    bytes, exercised through the parquet + manifest round trip.
    """
    dates = pd.bdate_range("2024-01-01", "2024-03-29", name="trade_date")
    n = len(dates)
    _write_bars(bars_root, "SPY", dates, 400.0 + np.arange(n), 10_000.0)
    tickers = [f"AA{chr(ord('A') + i)}" for i in range(n_extra)]  # AAA..AAK
    for j, tk in enumerate(tickers):
        close = 100.0 * (1.0 + 0.0005 * (j + 1)) ** np.arange(n)
        _write_bars(bars_root, tk, dates, close, 1_000.0 * (j + 1))
    _write_corpactions(bars_root)
    return ["SPY", *tickers]


# --------------------------------------------------------------------------
# Byte-comparison helpers (F4 trap — a blanket objects == objects would fail
# 100% of the time on the per-partition manifest's wall-clock timestamp and get
# "fixed" into vacuity).
# --------------------------------------------------------------------------


def _assert_manifest_sha_consistent(objs: dict[str, bytes]) -> None:
    """Every per-partition ``*.manifest.json`` must carry the sha256 of the
    sibling data parquet that is ACTUALLY present in the same object store."""
    for key, blob in objs.items():
        if key.endswith(".manifest.json"):
            man = json.loads(blob)
            sibling = key.replace(".manifest.json", ".parquet")
            assert sibling in objs, f"manifest {key} has no sibling data blob"
            assert (
                man["parquet_sha256"] == hashlib.sha256(objs[sibling]).hexdigest()
            ), f"manifest {key} parquet_sha256 is stale vs its sibling data blob"


def assert_objects_equivalent(got: dict[str, bytes], oracle: dict[str, bytes]) -> None:
    """Two published object stores are equivalent iff:

    * key **sets** are equal;
    * every ``*.parquet`` (data partitions AND the universe manifest) is
      **byte-identical**;
    * every ``*.manifest.json`` is equal after popping ``written_at_utc`` (the
      only nondeterministic field — a wall-clock stamp);
    * the ``got`` side is internally sha-consistent (every manifest's
      ``parquet_sha256`` matches its sibling data blob).
    """
    assert set(got) == set(oracle), (
        f"object key sets differ: only-got={sorted(set(got) - set(oracle))!r} "
        f"only-oracle={sorted(set(oracle) - set(got))!r}"
    )
    _assert_manifest_sha_consistent(got)
    for key in oracle:
        if key.endswith(".manifest.json"):
            g = json.loads(got[key])
            o = json.loads(oracle[key])
            g.pop("written_at_utc", None)
            o.pop("written_at_utc", None)
            assert g == o, f"manifest {key} differs (ex-timestamp)"
        else:
            assert got[key] == oracle[key], f"parquet bytes differ for {key}"


def _big_budget() -> S3Budget:
    return S3Budget(max_requests=100_000, max_bytes=10**9)


# --------------------------------------------------------------------------
# T1 — byte-identity: workers=1 oracle vs workers=8
# --------------------------------------------------------------------------


def test_parallel_publish_is_byte_identical_to_sequential(tmp_path: Path) -> None:
    bars = tmp_path / "bars"
    roster = _wide_lake(bars)

    oracle_fake = _FakeS3()
    oracle_budget = _big_budget()
    oracle_totals = _run(
        oracle_fake,
        bars,
        tmp_path / "s_oracle",
        budget=oracle_budget,
        months=_MONTHS,
        publish_workers=1,
    )
    oracle_reqs = oracle_budget.snapshot()["requests"]

    par_fake = _FakeS3()
    par_budget = _big_budget()
    par_totals = _run(
        par_fake,
        bars,
        tmp_path / "s_par",
        budget=par_budget,
        months=_MONTHS,
        publish_workers=8,
    )

    # Output bytes identical (the hash-pinned rail).
    assert_objects_equivalent(par_fake.objects, oracle_fake.objects)
    # Same PUT multiset (order-free) and NO extra requests charged.
    assert Counter(par_fake.put_keys) == Counter(oracle_fake.put_keys)
    assert par_budget.snapshot()["requests"] == oracle_reqs
    # Same tallies.
    assert par_totals == oracle_totals
    assert par_totals["published"] == len(roster) * len(_MONTHS)
    assert par_totals["tickers"] == len(roster)
    # Only legal GET is the coverage manifest.
    assert set(par_fake.get_keys) <= {UNDERLYING_FEATURES_MANIFEST_KEY}
    # No partition double-published.
    non_manifest = [k for k in par_fake.put_keys if k != UNDERLYING_FEATURES_MANIFEST_KEY]
    assert len(non_manifest) == len(set(non_manifest))
    # Each staging done-record byte-identical to the oracle's.
    par_records = sorted((tmp_path / "s_par").glob("*.json"))
    assert {p.name for p in par_records} == {p.name for p in (tmp_path / "s_oracle").glob("*.json")}
    for p in par_records:
        assert p.read_text() == (tmp_path / "s_oracle" / p.name).read_text()


# --------------------------------------------------------------------------
# T2 — the publish path is ACTUALLY concurrent (non-vacuity floor)
# --------------------------------------------------------------------------


class _ConcurrencyProbeS3(_FakeS3):
    """Records the max number of data-partition PUTs simultaneously in flight.

    A ``threading.Barrier`` forces genuine overlap: a truly concurrent publish
    path parks >= ``parties`` threads in ``put_object`` at once; a serial impl
    can never assemble the rendezvous, so the barrier times out (swallowed) and
    ``max_in_flight`` stays 1 — the signal T2 asserts against.
    """

    def __init__(self, parties: int = 2, timeout: float = 3.0) -> None:
        super().__init__()
        self._cl = threading.Lock()
        self.in_flight = 0
        self.max_in_flight = 0
        self._barrier = threading.Barrier(parties, timeout=timeout)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        # The universe-manifest merge is a single main-thread writer — never gate
        # it (it would deadlock the barrier and it is not the path under test).
        if Key == UNDERLYING_FEATURES_MANIFEST_KEY:
            return super().put_object(Bucket=Bucket, Key=Key, Body=Body)
        with self._cl:
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            self._barrier.wait()
        except threading.BrokenBarrierError:
            pass  # serial impl (or the tail) never assembles the rendezvous
        try:
            return super().put_object(Bucket=Bucket, Key=Key, Body=Body)
        finally:
            with self._cl:
                self.in_flight -= 1


def test_publish_path_is_actually_concurrent(tmp_path: Path) -> None:
    bars = tmp_path / "bars"
    _wide_lake(bars)
    fake = _ConcurrencyProbeS3(parties=2, timeout=3.0)
    _run(fake, bars, tmp_path / "staging", budget=_big_budget(), months=_MONTHS, publish_workers=4)
    assert fake.max_in_flight >= 2, (
        "publish path ran sequentially — every parallel assertion is vacuous "
        f"(max_in_flight={fake.max_in_flight})"
    )


# --------------------------------------------------------------------------
# T3 — R4 budget HALT fires at the ceiling under concurrency
# --------------------------------------------------------------------------


def test_budget_halt_fires_at_the_ceiling_under_concurrency(tmp_path: Path) -> None:
    bars = tmp_path / "bars"
    _wide_lake(bars)

    oracle_fake = _FakeS3()
    oracle_budget = _big_budget()
    _run(
        oracle_fake,
        bars,
        tmp_path / "s_oracle",
        budget=oracle_budget,
        months=_MONTHS,
        publish_workers=1,
    )
    oracle_reqs = oracle_budget.snapshot()["requests"]
    oracle_nobj = len(oracle_fake.objects)

    halt_fake = _FakeS3()
    halt_budget = S3Budget(max_requests=oracle_reqs // 2, max_bytes=10**9)
    with pytest.raises(S3BudgetExceededError, match="HALTED"):
        _run(
            halt_fake,
            bars,
            tmp_path / "s_halt",
            budget=halt_budget,
            months=_MONTHS,
            publish_workers=8,
        )

    snap = halt_budget.snapshot()
    # The ceiling is NEVER exceeded, even with 8 charges racing (R4 lock).
    assert snap["requests"] <= snap["max_requests"]
    observed = len(halt_fake.get_keys) + len(halt_fake.head_keys) + len(halt_fake.put_keys)
    assert observed <= snap["max_requests"]
    # The ceiling ACTUALLY bit (else the assertion above is vacuous).
    assert len(halt_fake.objects) < oracle_nobj


def test_version_conflict_propagates_out_under_concurrency(tmp_path: Path) -> None:
    """R3'/`.result()` rail: a worker's DerivationVersionError must propagate OUT
    of run_derivation, not vanish inside a discarded Future. The universe-manifest
    merge can never raise this error, so a completed (non-raising) run would mean
    the worker exception was silently swallowed."""
    bars = tmp_path / "bars"
    _wide_lake(bars)

    # Publish once (populates the bucket + coverage manifest at version 2).
    seed_fake = _FakeS3()
    _run(
        seed_fake,
        bars,
        tmp_path / "s_seed",
        budget=_big_budget(),
        months=_MONTHS,
        publish_workers=1,
    )

    # The bars history changes -> different bytes at the SAME version 2 -> R3' halt.
    dates = pd.bdate_range("2024-01-01", "2024-03-29", name="trade_date")
    _write_bars(bars, "AAC", dates, 100.0 * 1.03 ** np.arange(len(dates)), 5_000.0)

    with pytest.raises(DerivationVersionError, match="different bytes"):
        _run(
            seed_fake,
            bars,
            tmp_path / "s_conflict",
            budget=_big_budget(),
            months=_MONTHS,
            publish_workers=8,
        )


# --------------------------------------------------------------------------
# T4 — mid-run HALT resumes byte-identical (R3' + resume)
# --------------------------------------------------------------------------


def test_mid_run_halt_resumes_byte_identical(tmp_path: Path) -> None:
    bars = tmp_path / "bars"
    _wide_lake(bars)

    oracle_fake = _FakeS3()
    oracle_budget = _big_budget()
    _run(
        oracle_fake,
        bars,
        tmp_path / "s_oracle",
        budget=oracle_budget,
        months=_MONTHS,
        publish_workers=1,
    )
    oracle_reqs = oracle_budget.snapshot()["requests"]

    resume_fake = _FakeS3()
    staging = tmp_path / "s_resume"
    # Halt mid-run at 8 workers.
    with pytest.raises(S3BudgetExceededError):
        _run(
            resume_fake,
            bars,
            staging,
            budget=S3Budget(oracle_reqs // 2, 10**9),
            months=_MONTHS,
            publish_workers=8,
        )

    # Resume the SAME bucket + staging with a generous budget: NO exception, NO
    # DerivationVersionError, and the finished lake is byte-identical to oracle.
    resume_budget = _big_budget()
    _run(resume_fake, bars, staging, budget=resume_budget, months=_MONTHS, publish_workers=8)

    assert_objects_equivalent(resume_fake.objects, oracle_fake.objects)

    # Every universe-manifest row has both its data + manifest keys present.
    uni = pd.read_parquet(io.BytesIO(resume_fake.objects[UNDERLYING_FEATURES_MANIFEST_KEY]))
    assert len(uni) > 0
    for t, y, m in zip(uni["ticker"], uni["yyyy"], uni["mm"], strict=True):
        part = MonthPartition(
            ticker=str(t), source="underlying_features", year=int(y), month=int(m)
        )
        assert part.s3_key("historical") in resume_fake.objects
        assert part.s3_key("historical", manifest=True) in resume_fake.objects


# --------------------------------------------------------------------------
# T5 — the universe-manifest merge stays a single main-thread writer
# --------------------------------------------------------------------------


class _ThreadRecordingS3(_FakeS3):
    """Records the thread name of every op touching the universe-manifest key."""

    def __init__(self) -> None:
        super().__init__()
        self.manifest_threads: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        if Key == UNDERLYING_FEATURES_MANIFEST_KEY:
            self.manifest_threads.append(threading.current_thread().name)
        return super().get_object(Bucket=Bucket, Key=Key)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        if Key == UNDERLYING_FEATURES_MANIFEST_KEY:
            self.manifest_threads.append(threading.current_thread().name)
        return super().put_object(Bucket=Bucket, Key=Key, Body=Body)


def test_universe_manifest_merge_stays_single_writer(tmp_path: Path) -> None:
    bars = tmp_path / "bars"
    _wide_lake(bars)

    oracle_fake = _FakeS3()
    _run(
        oracle_fake,
        bars,
        tmp_path / "s_oracle",
        budget=_big_budget(),
        months=_MONTHS,
        publish_workers=1,
    )

    par_fake = _ThreadRecordingS3()
    _run(
        par_fake, bars, tmp_path / "s_par", budget=_big_budget(), months=_MONTHS, publish_workers=8
    )

    assert par_fake.manifest_threads, "no manifest op recorded — merge never ran"
    assert set(par_fake.manifest_threads) == {
        "MainThread"
    }, f"universe manifest touched off the main thread: {set(par_fake.manifest_threads)!r}"
    # Same number of manifest PUTs as the serial oracle (merge cadence unchanged).
    assert (
        Counter(par_fake.put_keys)[UNDERLYING_FEATURES_MANIFEST_KEY]
        == Counter(oracle_fake.put_keys)[UNDERLYING_FEATURES_MANIFEST_KEY]
    )


# --------------------------------------------------------------------------
# T6 — the byte-comparison helpers are themselves non-vacuous; the HALT is
# load-bearing (planted-defect companions).
# --------------------------------------------------------------------------


def test_parallel_assertions_are_non_vacuous(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bars = tmp_path / "bars"
    _wide_lake(bars)
    good = _FakeS3()
    _run(good, bars, tmp_path / "s_good", budget=_big_budget(), months=_MONTHS, publish_workers=1)
    oracle = dict(good.objects)

    data_key = next(k for k in oracle if k.endswith(".parquet") and "underlying_features/" in k)
    man_key = next(k for k in oracle if k.endswith(".manifest.json"))

    # (a) one parquet byte flipped -> REJECT.
    flipped = dict(oracle)
    b = bytearray(flipped[data_key])
    b[len(b) // 2] ^= 0x01
    flipped[data_key] = bytes(b)
    with pytest.raises(AssertionError, match="parquet bytes differ|stale"):
        assert_objects_equivalent(flipped, oracle)

    # (b) a sibling data blob missing -> REJECT (sha-consistency of the got side).
    missing = dict(oracle)
    missing.pop(man_key.replace(".manifest.json", ".parquet"))
    with pytest.raises(AssertionError, match="key sets differ|no sibling"):
        assert_objects_equivalent(missing, oracle)
    with pytest.raises(AssertionError, match="no sibling"):
        _assert_manifest_sha_consistent(missing)

    # (c) a manifest with a stale parquet_sha256 -> REJECT.
    stale = dict(oracle)
    m = json.loads(stale[man_key])
    m["parquet_sha256"] = "0" * 64
    stale[man_key] = json.dumps(m).encode()
    with pytest.raises(AssertionError, match="stale|differs"):
        assert_objects_equivalent(stale, oracle)
    with pytest.raises(AssertionError, match="stale"):
        _assert_manifest_sha_consistent(stale)

    # (d) ONLY written_at_utc differs -> ACCEPT (the timestamp is the sole
    # nondeterministic field; over-rejecting it would make T1/T4 impossible).
    ts_only = dict(oracle)
    m2 = json.loads(ts_only[man_key])
    m2["written_at_utc"] = "1999-12-31T23:59:59Z"
    ts_only[man_key] = json.dumps(m2).encode()
    assert_objects_equivalent(ts_only, oracle)  # must NOT raise

    # (e) live "best-effort" mutant: disable the R4 HALT (charge never raises) and
    # the halving-budget run that T3 relies on completes WITHOUT raising —
    # proving T3's pytest.raises is non-vacuous.
    probe = _FakeS3()
    probe_budget = _big_budget()
    _run(probe, bars, tmp_path / "s_probe", budget=probe_budget, months=_MONTHS, publish_workers=1)
    oracle_reqs = probe_budget.snapshot()["requests"]

    monkeypatch.setattr(S3Budget, "charge", lambda self, *, requests=1, nbytes=0: None)
    mut = _FakeS3()
    # A budget that WOULD halt (half the real request count) — but with charge
    # neutered it must run to completion, no HALT. If the ceiling were still
    # load-bearing here, this would raise (and T3 would be tautological).
    mut_totals = _run(
        mut,
        bars,
        tmp_path / "s_mut",
        budget=S3Budget(oracle_reqs // 2, 10**9),
        months=_MONTHS,
        publish_workers=8,
    )
    assert mut_totals["tickers"] == 12  # SPY + AAA..AAK all processed, no HALT


# --------------------------------------------------------------------------
# T7 — the dedicated derivation client's pool + retries scale (pins §2.3)
# --------------------------------------------------------------------------


def test_default_client_factory_pool_scales(monkeypatch: pytest.MonkeyPatch) -> None:
    """`_default_client_factory` must build a botocore Config with the requested
    pool size and standard/5 retries. Hermetic: the boto3 Session is stubbed so
    the test never needs an ``optionsrr`` AWS profile or the network."""
    captured: dict[str, object] = {}

    class _StubSession:
        def __init__(self, *a: object, **k: object) -> None:
            pass

        def client(self, *a: object, **k: object) -> object:
            captured["config"] = k["config"]
            return object()

    monkeypatch.setattr("boto3.Session", _StubSession)
    uf._default_client_factory(max_pool_connections=32)
    cfg = captured["config"]
    assert cfg.max_pool_connections == 32  # type: ignore[attr-defined]
    assert cfg.retries["max_attempts"] == 5  # type: ignore[attr-defined]
    assert cfg.retries["mode"] == "standard"  # type: ignore[attr-defined]
    assert cfg.connect_timeout == 10  # type: ignore[attr-defined]
    assert cfg.read_timeout == 60  # type: ignore[attr-defined]
