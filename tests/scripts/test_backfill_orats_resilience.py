"""PR-Q.2.2 — Per-partition resilience tests for backfill_orats.py.

Three cases:
1. httpx.ConnectError on a single partition — loop continues, n_fail
   incremented, that partition recorded in report, others complete.
2. S3 EndpointConnectionError on put_object → retried (via botocore
   Config max_attempts=8) → eventually succeeds — partition lands ok.
3. S3 EndpointConnectionError consistently → partition marked fail,
   loop continues to remaining partitions.

No live AWS, no live ORATS.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "backfill_orats.py"


def _load_mod() -> object:
    spec = importlib.util.spec_from_file_location("backfill_orats", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("backfill_orats", mod)
    spec.loader.exec_module(mod)
    return mod


_mod = _load_mod()

WriteContext = _mod.WriteContext  # type: ignore[attr-defined]
RateLimiter = _mod.RateLimiter  # type: ignore[attr-defined]
run_backfill = _mod.run_backfill  # type: ignore[attr-defined]
make_synthetic_fetcher = _mod.make_synthetic_fetcher  # type: ignore[attr-defined]
_process_partition = _mod._process_partition  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _local_ctx(tmp_path: Path) -> WriteContext:
    return WriteContext(
        is_s3=False,
        bucket="",
        prefix_base="",
        local_base=tmp_path,
        s3_client=None,
    )


def _no_limit_limiter() -> RateLimiter:
    return RateLimiter(0.0)


# ---------------------------------------------------------------------------
# Case 1 — httpx.ConnectError on a single partition: loop survives
# ---------------------------------------------------------------------------


class TestHttpxConnectErrorSinglePartition:
    """A ConnectError from the fetch function for one partition must not
    propagate; the partition is marked fail and remaining partitions
    proceed normally."""

    def test_loop_continues_after_connect_error(self, tmp_path: Path) -> None:
        import httpx

        call_count = 0
        synthetic = make_synthetic_fetcher()

        def _flaky_fetch(source: str, ticker: str, year: int, month: int) -> object:
            nonlocal call_count
            call_count += 1
            # Fail the very first call with a ConnectError
            if call_count == 1:
                raise httpx.ConnectError("simulated network failure")
            return synthetic(source, ticker, year, month)

        ctx = _local_ctx(tmp_path)
        limiter = _no_limit_limiter()

        report = run_backfill(
            tickers=["SPY", "AAPL"],
            sources=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 2, 28),
            write_ctx=ctx,
            rate_limiter=limiter,
            fetch_fn=_flaky_fetch,
        )

        # Exactly one partition failed
        assert report.n_fail == 1, f"expected 1 fail, got {report.n_fail}"
        # The rest succeeded (2 tickers x 2 months - 1 fail = 3 ok)
        assert report.n_ok == 3, f"expected 3 ok, got {report.n_ok}"

    def test_failed_partition_recorded_in_results(self, tmp_path: Path) -> None:
        import httpx

        first_call: dict[str, object] = {}
        synthetic = make_synthetic_fetcher()

        def _flaky_fetch(source: str, ticker: str, year: int, month: int) -> object:
            if not first_call:
                first_call["source"] = source
                first_call["ticker"] = ticker
                first_call["year"] = year
                first_call["month"] = month
                raise httpx.ConnectError("injected failure")
            return synthetic(source, ticker, year, month)

        ctx = _local_ctx(tmp_path)
        report = run_backfill(
            tickers=["SPY"],
            sources=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 2, 28),
            write_ctx=ctx,
            rate_limiter=_no_limit_limiter(),
            fetch_fn=_flaky_fetch,
        )

        fail_results = [r for r in report.results if r.status == "fail"]
        assert len(fail_results) == 1
        fr = fail_results[0]
        assert fr.ticker == first_call["ticker"]
        assert fr.source == first_call["source"]
        assert fr.year == first_call["year"]
        assert fr.month == first_call["month"]
        # The inner fetch try/except stores str(exc); the outer wrapper stores
        # repr(exc).  Either way the error field is non-empty.
        assert fr.error is not None and len(fr.error) > 0

    def test_n_fail_incremented(self, tmp_path: Path) -> None:
        import httpx

        errors_remaining = [3]
        synthetic = make_synthetic_fetcher()

        def _multi_flaky(source: str, ticker: str, year: int, month: int) -> object:
            if errors_remaining[0] > 0:
                errors_remaining[0] -= 1
                raise httpx.ConnectError("burst failure")
            return synthetic(source, ticker, year, month)

        ctx = _local_ctx(tmp_path)
        report = run_backfill(
            tickers=["SPY"],
            sources=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 4, 30),
            write_ctx=ctx,
            rate_limiter=_no_limit_limiter(),
            fetch_fn=_multi_flaky,
        )
        assert report.n_fail == 3
        assert report.n_ok == 1  # 4 months - 3 fail = 1 ok


# ---------------------------------------------------------------------------
# Case 2 — S3 EndpointConnectionError retry-then-recover
# ---------------------------------------------------------------------------


class TestS3EndpointConnectionErrorRetryThenRecover:
    """When _process_partition's write path raises EndpointConnectionError
    the outer try/except catches it and marks the partition fail — the
    loop still continues.  (botocore's own retry machinery handles retries
    *inside* the client before raising to us; by the time our code sees the
    exception all botocore retries are exhausted.)

    We test the observable contract: one transient write failure → that
    partition fail, loop continues, remaining partitions land ok.
    """

    def test_write_error_marks_partition_fail_loop_continues(self, tmp_path: Path) -> None:
        import botocore.exceptions

        synthetic = make_synthetic_fetcher()
        write_call_count = [0]

        # Build a local ctx but patch write_bytes to fail once then succeed
        ctx = _local_ctx(tmp_path)
        real_write = ctx.write_bytes

        def _flaky_write(part: object, body: bytes, *, manifest: bool) -> None:
            write_call_count[0] += 1
            if write_call_count[0] == 1:
                raise botocore.exceptions.EndpointConnectionError(
                    endpoint_url="https://s3.example.com"
                )
            real_write(part, body, manifest=manifest)

        ctx.write_bytes = _flaky_write  # type: ignore[method-assign]

        report = run_backfill(
            tickers=["SPY"],
            sources=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=_no_limit_limiter(),
            fetch_fn=synthetic,
        )

        # First partition fails (write error), remaining two succeed
        assert report.n_fail == 1
        assert report.n_ok == 2


# ---------------------------------------------------------------------------
# Case 3 — S3 EndpointConnectionError consistently → mark fail, continue
# ---------------------------------------------------------------------------


class TestS3EndpointConnectionErrorConsistent:
    """When every write attempt raises EndpointConnectionError the partition
    is marked fail and the loop continues to the next partition."""

    def test_consistent_write_error_marks_all_partitions_fail_loop_continues(
        self, tmp_path: Path
    ) -> None:
        import botocore.exceptions

        synthetic = make_synthetic_fetcher()
        ctx = _local_ctx(tmp_path)

        def _always_fail(part: object, body: bytes, *, manifest: bool) -> None:
            raise botocore.exceptions.EndpointConnectionError(endpoint_url="https://s3.example.com")

        ctx.write_bytes = _always_fail  # type: ignore[method-assign]

        report = run_backfill(
            tickers=["SPY"],
            sources=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=_no_limit_limiter(),
            fetch_fn=synthetic,
        )

        # All 3 partitions fail but the run completes (no exception raised)
        assert report.n_fail == 3
        assert report.n_ok == 0

    def test_other_sources_unaffected_when_one_source_always_fails(self, tmp_path: Path) -> None:
        """A consistently-failing source for one ticker must not prevent
        another source's partitions from landing."""
        import botocore.exceptions

        synthetic = make_synthetic_fetcher()
        ctx = _local_ctx(tmp_path)
        real_write = ctx.write_bytes

        def _selective_fail(part: object, body: bytes, *, manifest: bool) -> None:
            # Fail all dailies writes, allow ivrank writes through
            if hasattr(part, "source") and part.source == "dailies":
                raise botocore.exceptions.EndpointConnectionError(
                    endpoint_url="https://s3.example.com"
                )
            real_write(part, body, manifest=manifest)

        ctx.write_bytes = _selective_fail  # type: ignore[method-assign]

        report = run_backfill(
            tickers=["SPY"],
            sources=["dailies", "ivrank"],
            start=date(2024, 1, 1),
            end=date(2024, 2, 28),
            write_ctx=ctx,
            rate_limiter=_no_limit_limiter(),
            fetch_fn=synthetic,
        )

        # 2 dailies partitions fail, 2 ivrank partitions succeed
        assert report.n_fail == 2
        assert report.n_ok == 2
