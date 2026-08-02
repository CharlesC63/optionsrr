"""Concurrency tests for the iv_surface v2 publish fan-out (``publish_workers``).

Port of the PROVEN underlying_features parallel-publish mechanism (commit
9bc874a / branch ``df-3-parallel-publish``; test suite
``tests/ingest/massive_bars/test_underlying_features_parallel.py``): a
ticker-major ThreadPoolExecutor over the per-ticker publish loop, a
main-thread ``merge_universe_manifest_v2`` barrier at the ``merge_every``
cadence, ONE shared thread-safe :class:`S3Budget` (aggregate spend is a single
counter — the sum of all workers' spend provably never exceeds the ceiling),
and R4 HALT propagation via ``Future.result()``. They pin the load-bearing
rails:

* **Byte-identity** — ``publish_workers=4`` produces byte-for-byte the same
  lake as the serial ``publish_workers=1`` oracle (T1), including the coverage
  manifest and the done-record sidecars. Concurrency may not change one byte.
* **Actual concurrency** (the non-vacuity floor, T2) — a ``threading.Barrier``
  proves the publish path really overlaps; a serial no-op implementation makes
  every other parallel assertion here vacuous, and T2 fails loudly then.
* **R4 aggregate budget** — the shared budget HALTs at the ceiling under
  concurrency and can NEVER be exceeded even when every worker maxes out
  (T3/T3a); the am-002/am-003 Condition 2 ceilings still refuse oversized
  budgets under fan-out (T3c).
* **v2 containment semantics unchanged** — an R3' orphan probe
  (``DerivationVersionError``) stays CONTAINED per-ticker under fan-out (the
  #320 fix), while an R4 HALT still propagates (T3b).
* **Mid-run serial HALT resumes byte-identical under fan-out** (T4) — the
  operator's serial->parallel switchover path: sidecars skip done tickers, the
  ETag guard republishes incomplete ones byte-identically.
* The coverage-manifest merge stays a single MAIN-THREAD writer at an
  unchanged cadence (T5); the byte-comparison helpers are themselves
  non-vacuous (T6); the dedicated pool-sized client factory scales (T7); the
  mirror-off seam is respected under fan-out (T8); the supervisor script's
  operator seams hold (T9).

The fake-S3 contract is single-sourced from ``test_iv_surface_v2`` so the two
suites can never drift. ``_FakeS3``'s ``*_keys`` lists are order-
nondeterministic under threads, so every assertion here uses sets / ``Counter``
/ sorted views, never raw list order.
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import threading
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from optionsr.ingest.orats import iv_surface_v2 as ivs2
from optionsr.ingest.orats.iv_surface import IV_SURFACE_MANIFEST_KEY
from optionsr.ingest.orats.iv_surface_v2 import run_derivation_v2
from optionsr.ingest.orats.paths import MonthPartition
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

from .test_iv_surface_v2 import _chain, _FakeS3, _write_strikes_partition

_BUCKET = "test-bucket"

#: Three months so the publish has real cross-ticker work to interleave (each
#: ticker publishes 3 partitions == 3 data PUTs + 3 sidecar-json PUTs) and the
#: per-ticker trailing state actually crosses months.
_MONTHS = [(2024, 1), (2024, 2), (2024, 3)]

_SUPERVISOR = (
    Path(__file__).resolve().parents[3] / "scripts" / "ingest" / "resume_iv_surface_v2_parallel.sh"
)


def _month_frame(ticker: str, year: int, month: int, iv_shift: float) -> pd.DataFrame:
    """Two trade days in (year, month), one expiry ~35 days out, shifted IVs."""
    d1 = f"{year:04d}-{month:02d}-02"
    d2 = f"{year:04d}-{month:02d}-03"
    expir = f"{year:04d}-{month + 1:02d}-06"  # ~35 dte, >= MIN_BRACKET_DTE
    legs = [
        ("C", 0.60, 0.22 + iv_shift, 95.0, 0.05, 10),
        ("C", 0.40, 0.18 + iv_shift, 100.0, 0.05, 10),
        ("C", 0.25, 0.16 + iv_shift, 105.0, 0.04, 10),
        ("P", -0.25, 0.19 + iv_shift, 95.0, 0.05, 10),
        ("P", -0.50, 0.21 + iv_shift, 100.0, 0.05, 10),
    ]
    return pd.concat(
        [_chain(d1, ticker, expir, legs), _chain(d2, ticker, expir, legs)],
        ignore_index=True,
    )


def _wide_lake(lake: Path, n: int = 12) -> list[str]:
    """AAA..AAL (12 names) x Jan-Mar 2024, distinct per-ticker IV paths."""
    tickers = [f"AA{chr(ord('A') + i)}" for i in range(n)]
    for j, ticker in enumerate(tickers):
        for year, month in _MONTHS:
            _write_strikes_partition(
                lake, ticker, year, month, _month_frame(ticker, year, month, 0.001 * j)
            )
    return tickers


def _big_budget() -> S3Budget:
    return S3Budget(max_requests=100_000, max_bytes=10**9)


def _run(
    fake: _FakeS3,
    lake: Path,
    staging: Path,
    *,
    budget: S3Budget | None = None,
    publish_workers: int = 1,
    merge_every: int = 50,
    local_mirror: Path | None = None,
    derivation_version: int = 3,
) -> dict[str, object]:
    return run_derivation_v2(
        _MONTHS,
        tickers=None,
        lake_cache=lake,
        staging_root=staging,
        financing_root=None,
        bars_loader=None,
        budget=budget or _big_budget(),
        derivation_version=derivation_version,
        client_factory=lambda: fake,
        bucket=_BUCKET,
        local_mirror=local_mirror,
        merge_every=merge_every,
        publish_workers=publish_workers,
    )


# --------------------------------------------------------------------------
# Byte-comparison helpers (uf pattern — a blanket objects == objects would
# fail 100% of the time on the sidecar's wall-clock timestamp and get "fixed"
# into vacuity).
# --------------------------------------------------------------------------


def _assert_sidecars_sha_consistent(objs: dict[str, bytes]) -> None:
    """Every ``*.manifest.json`` sidecar must carry the sha256 of the sibling
    data parquet ACTUALLY present in the same object store."""
    for key, blob in objs.items():
        if key.endswith(".manifest.json"):
            man = json.loads(blob)
            sibling = key.replace(".manifest.json", ".parquet")
            assert sibling in objs, f"sidecar {key} has no sibling data blob"
            assert (
                man["parquet_sha256"] == hashlib.sha256(objs[sibling]).hexdigest()
            ), f"sidecar {key} parquet_sha256 is stale vs its sibling data blob"


def assert_objects_equivalent(got: dict[str, bytes], oracle: dict[str, bytes]) -> None:
    """Two published object stores are equivalent iff key sets match, every
    parquet (partitions AND the coverage manifest) is byte-identical, every
    sidecar json matches after popping ``written_at_utc`` (the only
    nondeterministic field), and the got side is internally sha-consistent."""
    assert set(got) == set(oracle), (
        f"object key sets differ: only-got={sorted(set(got) - set(oracle))!r} "
        f"only-oracle={sorted(set(oracle) - set(got))!r}"
    )
    _assert_sidecars_sha_consistent(got)
    for key in oracle:
        if key.endswith(".manifest.json"):
            g = json.loads(got[key])
            o = json.loads(oracle[key])
            g.pop("written_at_utc", None)
            o.pop("written_at_utc", None)
            assert g == o, f"sidecar {key} differs (ex-timestamp)"
        else:
            assert got[key] == oracle[key], f"parquet bytes differ for {key}"


# --------------------------------------------------------------------------
# T1 — byte-identity: workers=1 oracle vs workers=4
# --------------------------------------------------------------------------


def test_parallel_publish_is_byte_identical_to_sequential(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    roster = _wide_lake(lake)

    oracle_fake = _FakeS3()
    oracle_budget = _big_budget()
    oracle_totals = _run(
        oracle_fake, lake, tmp_path / "s_oracle", budget=oracle_budget, publish_workers=1
    )
    oracle_reqs = oracle_budget.snapshot()["requests"]

    par_fake = _FakeS3()
    par_budget = _big_budget()
    par_totals = _run(par_fake, lake, tmp_path / "s_par", budget=par_budget, publish_workers=4)

    # Output bytes identical (the hash-pinned rail).
    assert_objects_equivalent(par_fake.objects, oracle_fake.objects)
    # Same PUT multiset (order-free) and NO extra requests charged (R4-neutral).
    assert Counter(par_fake.put_keys) == Counter(oracle_fake.put_keys)
    assert par_budget.snapshot()["requests"] == oracle_reqs
    # Same tallies.
    assert par_totals == oracle_totals
    assert par_totals["published"] == len(roster) * len(_MONTHS)
    assert par_totals["tickers"] == len(roster)
    assert par_totals["errored"] == 0
    # Ingress doctrine holds under fan-out: only legal GET is the manifest.
    assert set(par_fake.get_keys) <= {IV_SURFACE_MANIFEST_KEY}
    # No partition double-published.
    non_manifest = [k for k in par_fake.put_keys if k != IV_SURFACE_MANIFEST_KEY]
    assert len(non_manifest) == len(set(non_manifest))
    # Each done-record sidecar byte-identical to the oracle's (resume signal).
    par_records = sorted((tmp_path / "s_par").glob("*.json"))
    assert {p.name for p in par_records} == {p.name for p in (tmp_path / "s_oracle").glob("*.json")}
    for p in par_records:
        assert p.read_text() == (tmp_path / "s_oracle" / p.name).read_text()


# --------------------------------------------------------------------------
# T2 — the publish path is ACTUALLY concurrent (non-vacuity floor)
# --------------------------------------------------------------------------


class _ConcurrencyProbeS3(_FakeS3):
    """Max number of data-partition PUTs simultaneously in flight.

    A ``threading.Barrier`` forces genuine overlap: a truly concurrent publish
    parks >= ``parties`` threads in ``put_object`` at once; a serial impl can
    never assemble the rendezvous, so the barrier times out (swallowed; a
    broken barrier then fails fast) and ``max_in_flight`` stays 1.
    """

    def __init__(self, parties: int = 2, timeout: float = 3.0) -> None:
        super().__init__()
        self._cl = threading.Lock()
        self.in_flight = 0
        self.max_in_flight = 0
        self._barrier = threading.Barrier(parties, timeout=timeout)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        # The coverage-manifest merge is a single main-thread writer — never
        # gate it (it would deadlock the barrier; it is not the path under test).
        if Key == IV_SURFACE_MANIFEST_KEY:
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
    lake = tmp_path / "lake"
    _wide_lake(lake)
    fake = _ConcurrencyProbeS3(parties=2, timeout=3.0)
    _run(fake, lake, tmp_path / "staging", publish_workers=4)
    assert fake.max_in_flight >= 2, (
        "publish path ran sequentially — every parallel assertion is vacuous "
        f"(max_in_flight={fake.max_in_flight})"
    )


# --------------------------------------------------------------------------
# T3 — R4 aggregate budget under concurrency
# --------------------------------------------------------------------------


def test_budget_halt_fires_at_the_ceiling_under_concurrency(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _wide_lake(lake)

    oracle_fake = _FakeS3()
    oracle_budget = _big_budget()
    _run(oracle_fake, lake, tmp_path / "s_oracle", budget=oracle_budget, publish_workers=1)
    oracle_reqs = oracle_budget.snapshot()["requests"]
    oracle_nobj = len(oracle_fake.objects)

    halt_fake = _FakeS3()
    halt_budget = S3Budget(max_requests=oracle_reqs // 2, max_bytes=10**9)
    with pytest.raises(S3BudgetExceededError, match="HALTED"):
        _run(halt_fake, lake, tmp_path / "s_halt", budget=halt_budget, publish_workers=8)

    snap = halt_budget.snapshot()
    # The ceiling is NEVER exceeded, even with 8 charges racing (R4 lock).
    assert snap["requests"] <= snap["max_requests"]
    observed = len(halt_fake.get_keys) + len(halt_fake.head_keys) + len(halt_fake.put_keys)
    assert observed <= snap["max_requests"]
    # The ceiling ACTUALLY bit (else the assertion above is vacuous).
    assert len(halt_fake.objects) < oracle_nobj


def test_aggregate_spend_never_exceeds_ceiling_when_every_worker_maxes_out() -> None:
    """The am-003 aggregate rail, mechanism-level: the SUM of all workers'
    spend is one shared locked counter, so 16 workers hammering the budget
    flat-out can never push it past the ceiling — the sum of admitted charges
    is <= max_requests by construction (charge-before-call under one lock).
    """
    budget = S3Budget(max_requests=500, max_bytes=10**9)
    halted = threading.Event()

    def _hammer() -> None:
        try:
            while True:
                budget.charge(requests=1)
        except S3BudgetExceededError:
            halted.set()

    threads = [threading.Thread(target=_hammer) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert halted.is_set(), "no worker ever hit the ceiling — the hammer is vacuous"
    snap = budget.snapshot()
    assert snap["requests"] <= snap["max_requests"]
    assert snap["requests"] == snap["max_requests"]  # admitted spend fills, never spills


def test_orphan_probe_stays_contained_under_fanout(tmp_path: Path) -> None:
    """v2 containment (the #320 fix) survives the fan-out: an R3' orphan probe
    is recorded per-ticker while the other workers' tickers still publish and
    the trailing main-thread merge still lands their coverage rows."""
    lake = tmp_path / "lake"
    roster = _wide_lake(lake)
    fake = _FakeS3()
    orphan_key = MonthPartition(ticker="AAB", source="iv_surface", year=2024, month=1).s3_key(
        "historical"
    )
    fake.objects[orphan_key] = b"orphan-bytes-from-a-crashed-run"  # no manifest row

    totals = _run(fake, lake, tmp_path / "staging", publish_workers=4)

    assert totals["errored"] == 1
    assert list(totals["errored_tickers"]) == ["AAB"]
    assert "DerivationVersionError" in totals["errored_tickers"]["AAB"]
    assert totals["published"] == (len(roster) - 1) * len(_MONTHS)
    # R3' untouched: the orphan bytes were never overwritten.
    assert fake.objects[orphan_key] == b"orphan-bytes-from-a-crashed-run"
    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert "AAB" not in set(uni["ticker"])
    assert set(uni["ticker"]) == set(roster) - {"AAB"}


def test_am002_ceiling_still_refuses_oversized_budget_under_fanout(tmp_path: Path) -> None:
    """The code-enforced am-002/am-003 Condition 2 ceilings bind regardless of
    worker count — fan-out gives no path around ``enforce_am002_budget_ceiling``."""
    over = S3Budget(max_requests=ivs2.AM002_MAX_REQUESTS + 1, max_bytes=10**9)
    with pytest.raises(ivs2.Am002BudgetCeilingError):
        _run(_FakeS3(), tmp_path / "lake", tmp_path / "staging", budget=over, publish_workers=8)


# --------------------------------------------------------------------------
# T4 — mid-run serial HALT resumes byte-identical at 8 workers (the operator's
# serial -> parallel switchover path)
# --------------------------------------------------------------------------


def test_serial_halt_resumes_parallel_byte_identical(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _wide_lake(lake)

    oracle_fake = _FakeS3()
    oracle_budget = _big_budget()
    _run(oracle_fake, lake, tmp_path / "s_oracle", budget=oracle_budget, publish_workers=1)
    oracle_reqs = oracle_budget.snapshot()["requests"]

    # The live serial run HALTs mid-roster (workers=1 — the current process).
    resume_fake = _FakeS3()
    staging = tmp_path / "s_resume"
    with pytest.raises(S3BudgetExceededError):
        _run(
            resume_fake,
            lake,
            staging,
            budget=S3Budget(oracle_reqs // 2, 10**9),
            publish_workers=1,
        )

    # Switchover: SAME bucket + staging, now at 8 workers. NO exception, no
    # version conflict, and the finished lake is byte-identical to the oracle:
    # sidecars skip done tickers; incomplete tickers republish byte-identically
    # under the ETag guard.
    totals = _run(resume_fake, lake, staging, publish_workers=8)
    assert totals["errored"] == 0
    assert_objects_equivalent(resume_fake.objects, oracle_fake.objects)

    # Every coverage-manifest row has both its data + sidecar keys present.
    uni = pd.read_parquet(io.BytesIO(resume_fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert len(uni) > 0
    for t, y, m in zip(uni["ticker"], uni["yyyy"], uni["mm"], strict=True):
        part = MonthPartition(ticker=str(t), source="iv_surface", year=int(y), month=int(m))
        assert part.s3_key("historical") in resume_fake.objects
        assert part.s3_key("historical", manifest=True) in resume_fake.objects


# --------------------------------------------------------------------------
# T5 — the coverage-manifest merge stays a single main-thread writer at an
# unchanged cadence
# --------------------------------------------------------------------------


class _ThreadRecordingS3(_FakeS3):
    """Records the thread name of every op touching the coverage-manifest key."""

    def __init__(self) -> None:
        super().__init__()
        self.manifest_threads: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        if Key == IV_SURFACE_MANIFEST_KEY:
            self.manifest_threads.append(threading.current_thread().name)
        return super().get_object(Bucket=Bucket, Key=Key)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        if Key == IV_SURFACE_MANIFEST_KEY:
            self.manifest_threads.append(threading.current_thread().name)
        return super().put_object(Bucket=Bucket, Key=Key, Body=Body)


def test_universe_manifest_merge_stays_single_writer(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _wide_lake(lake)

    oracle_fake = _FakeS3()
    _run(oracle_fake, lake, tmp_path / "s_oracle", publish_workers=1, merge_every=4)

    par_fake = _ThreadRecordingS3()
    _run(par_fake, lake, tmp_path / "s_par", publish_workers=8, merge_every=4)

    assert par_fake.manifest_threads, "no manifest op recorded — merge never ran"
    assert set(par_fake.manifest_threads) == {
        "MainThread"
    }, f"coverage manifest touched off the main thread: {set(par_fake.manifest_threads)!r}"
    # Same number of manifest PUTs as the serial oracle (merge cadence — and
    # therefore the R4 request count — unchanged by the fan-out).
    assert (
        Counter(par_fake.put_keys)[IV_SURFACE_MANIFEST_KEY]
        == Counter(oracle_fake.put_keys)[IV_SURFACE_MANIFEST_KEY]
    )
    # The final manifests are byte-identical.
    assert par_fake.objects[IV_SURFACE_MANIFEST_KEY] == oracle_fake.objects[IV_SURFACE_MANIFEST_KEY]


# --------------------------------------------------------------------------
# T6 — the byte-comparison helpers are themselves non-vacuous
# --------------------------------------------------------------------------


def test_parallel_assertions_are_non_vacuous(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _wide_lake(lake, n=2)
    good = _FakeS3()
    _run(good, lake, tmp_path / "s_good", publish_workers=1)
    oracle = dict(good.objects)

    data_key = next(k for k in oracle if k.endswith(".parquet") and "/iv_surface/" in k)
    man_key = next(k for k in oracle if k.endswith(".manifest.json"))

    # (a) one parquet byte flipped -> REJECT.
    flipped = dict(oracle)
    b = bytearray(flipped[data_key])
    b[len(b) // 2] ^= 0x01
    flipped[data_key] = bytes(b)
    with pytest.raises(AssertionError, match="parquet bytes differ|stale"):
        assert_objects_equivalent(flipped, oracle)

    # (b) a sibling data blob missing -> REJECT.
    missing = dict(oracle)
    missing.pop(man_key.replace(".manifest.json", ".parquet"))
    with pytest.raises(AssertionError, match="key sets differ|no sibling"):
        assert_objects_equivalent(missing, oracle)

    # (c) a sidecar with a stale parquet_sha256 -> REJECT.
    stale = dict(oracle)
    m = json.loads(stale[man_key])
    m["parquet_sha256"] = "0" * 64
    stale[man_key] = json.dumps(m).encode()
    with pytest.raises(AssertionError, match="stale|differs"):
        assert_objects_equivalent(stale, oracle)

    # (d) ONLY written_at_utc differs -> ACCEPT (the sole nondeterministic
    # field; over-rejecting it would make T1/T4 impossible).
    ts_only = dict(oracle)
    m2 = json.loads(ts_only[man_key])
    m2["written_at_utc"] = "1999-12-31T23:59:59Z"
    ts_only[man_key] = json.dumps(m2).encode()
    assert_objects_equivalent(ts_only, oracle)  # must NOT raise


# --------------------------------------------------------------------------
# T7 — the dedicated pool-sized derivation client factory (uf §2.3 port)
# --------------------------------------------------------------------------


def test_default_client_factory_v2_pool_scales(monkeypatch: pytest.MonkeyPatch) -> None:
    """``_default_client_factory_v2`` must build a botocore Config with the
    requested pool size and standard/5 retries. Hermetic: boto3.Session is
    stubbed so the test never needs an AWS profile or the network."""
    captured: dict[str, object] = {}

    class _StubSession:
        def __init__(self, *a: object, **k: object) -> None:
            pass

        def client(self, *a: object, **k: object) -> object:
            captured["config"] = k["config"]
            return object()

    monkeypatch.setattr("boto3.Session", _StubSession)
    ivs2._default_client_factory_v2(max_pool_connections=32)
    cfg = captured["config"]
    assert cfg.max_pool_connections == 32  # type: ignore[attr-defined]
    assert cfg.retries["max_attempts"] == 5  # type: ignore[attr-defined]
    assert cfg.retries["mode"] == "standard"  # type: ignore[attr-defined]
    assert cfg.connect_timeout == 10  # type: ignore[attr-defined]
    assert cfg.read_timeout == 60  # type: ignore[attr-defined]


# --------------------------------------------------------------------------
# T8 — the mirror-off seam under fan-out
# --------------------------------------------------------------------------


def test_local_mirror_respected_under_fanout(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _wide_lake(lake, n=4)

    # Mirror ON: the parallel mirror tree is byte-identical to the serial one.
    _run(_FakeS3(), lake, tmp_path / "s_ser", publish_workers=1, local_mirror=tmp_path / "m_ser")
    _run(_FakeS3(), lake, tmp_path / "s_par", publish_workers=4, local_mirror=tmp_path / "m_par")
    ser = {
        p.relative_to(tmp_path / "m_ser"): p.read_bytes()
        for p in (tmp_path / "m_ser").rglob("*.parquet")
    }
    par = {
        p.relative_to(tmp_path / "m_par"): p.read_bytes()
        for p in (tmp_path / "m_par").rglob("*.parquet")
    }
    assert ser and ser == par

    # Mirror OFF (--no-local-mirror): no mirror tree appears.
    _run(_FakeS3(), lake, tmp_path / "s_off", publish_workers=4, local_mirror=None)
    assert not (tmp_path / "m_off").exists()


# --------------------------------------------------------------------------
# T9 — the supervisor script's operator seams (no launch, no network)
# --------------------------------------------------------------------------


def _sh(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    import os

    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        ["bash", str(_SUPERVISOR), *args],
        capture_output=True,
        text=True,
        timeout=30,
        env=full_env,
    )


def test_supervisor_requires_worker_count() -> None:
    """(d) D6.1 hygiene: the worker count is a REQUIRED operator argument with
    no default baked into code; the help text documents uf's 16 as precedent."""
    res = _sh()
    assert res.returncode == 2
    assert "usage:" in res.stderr
    assert "REQUIRED" in res.stderr
    assert "16" in res.stderr  # the uf precedent is documented, never defaulted


def test_supervisor_rejects_non_positive_workers() -> None:
    assert _sh("0", "1000", "1").returncode == 2
    assert _sh("abc", "1000", "1").returncode == 2


def test_supervisor_dry_run_prints_launch_command_without_launching() -> None:
    res = _sh("16", "1600000", "21", env={"RESUME_DRY_RUN": "1"})
    assert res.returncode == 0
    out = res.stdout
    assert "derive_iv_surface_v2.py" in out
    assert "--publish-workers 16" in out
    assert "--budget-requests 1600000" in out
    assert "--budget-gb 21" in out
    assert "--no-local-mirror" in out  # matches the live serial run's config
    assert "--derivation-version 3" in out
    assert "--start-month 2007-01" in out and "--end-month 2026-06" in out
    assert "nohup" not in out  # the dry run prints the driver command, not a launch
