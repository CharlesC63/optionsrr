"""PR-Q.2.4 — ORATS 404 classified as stub (not fail).

ORATS returns HTTP 404 for legitimate no-data periods, e.g. pre-IPO months
for tickers like AFRM (IPO: 2021-10).  These should be recorded as
status="stub" (n_stub++) rather than status="fail" (n_fail++) so that
post-run integrity checks can distinguish real fetch failures from periods
where ORATS simply has no data.

Test strategy:
- Inject a fetch function that raises OratsHistHTTPError containing "HTTP 404"
  for every call (simulating AFRM/cores pre-IPO).
- Run run_backfill over two months (2016-05, 2016-06).
- Assert n_fail==0, n_stub==2, every result has status=="stub".
- Verify non-404 HTTP errors still land as fail (not stub).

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


def _no_limit() -> RateLimiter:
    return RateLimiter(0.0)


def _make_404_error() -> Exception:
    """Return an OratsHistHTTPError that matches the 404 detection branch."""
    from optionsr.data.historical._orats_base import OratsHistHTTPError

    return OratsHistHTTPError('ORATS hist/cores returned HTTP 404: {"message": "Not Found"}')


def _make_500_error() -> Exception:
    """Return an OratsHistHTTPError for a non-404 server error."""
    from optionsr.data.historical._orats_base import OratsHistHTTPError

    return OratsHistHTTPError("ORATS hist/cores returned HTTP 500: Internal Server Error")


# ---------------------------------------------------------------------------
# Core acceptance test
# ---------------------------------------------------------------------------


class TestOrats404ClassifiedAsStub:
    """ORATS 404 for pre-IPO / no-data months must land as stub, not fail."""

    def test_two_404_months_are_stub_not_fail(self, tmp_path: Path) -> None:
        """AFRM/cores 2016-05 and 2016-06 both return 404 — n_stub==2, n_fail==0."""

        def _always_404(source: str, ticker: str, year: int, month: int) -> object:
            raise _make_404_error()

        report = run_backfill(
            tickers=["AFRM"],
            sources=["cores"],
            start=date(2016, 5, 1),
            end=date(2016, 6, 30),
            write_ctx=_local_ctx(tmp_path),
            rate_limiter=_no_limit(),
            fetch_fn=_always_404,
        )

        assert report.n_fail == 0, f"Expected n_fail==0, got {report.n_fail}"
        assert report.n_stub == 2, f"Expected n_stub==2, got {report.n_stub}"
        assert report.n_ok == 0
        assert report.n_skip == 0
        assert all(
            r.status == "stub" for r in report.results
        ), f"Expected all status=='stub', got: {[r.status for r in report.results]}"

    def test_stub_results_have_no_error_field(self, tmp_path: Path) -> None:
        """Stub results from 404 should not populate the error field."""

        def _always_404(source: str, ticker: str, year: int, month: int) -> object:
            raise _make_404_error()

        report = run_backfill(
            tickers=["AFRM"],
            sources=["cores"],
            start=date(2016, 5, 1),
            end=date(2016, 5, 31),
            write_ctx=_local_ctx(tmp_path),
            rate_limiter=_no_limit(),
            fetch_fn=_always_404,
        )

        assert len(report.results) == 1
        result = report.results[0]
        assert result.status == "stub"
        assert result.error is None, f"Stub result should have error=None, got {result.error!r}"
        assert result.rows == 0

    def test_stub_result_fields(self, tmp_path: Path) -> None:
        """Stub PartitionResult has correct ticker/source/year/month."""

        def _always_404(source: str, ticker: str, year: int, month: int) -> object:
            raise _make_404_error()

        report = run_backfill(
            tickers=["AFRM"],
            sources=["cores"],
            start=date(2016, 5, 1),
            end=date(2016, 5, 31),
            write_ctx=_local_ctx(tmp_path),
            rate_limiter=_no_limit(),
            fetch_fn=_always_404,
        )

        r = report.results[0]
        assert r.ticker == "AFRM"
        assert r.source == "cores"
        assert r.year == 2016
        assert r.month == 5

    def test_non_404_http_error_stays_fail(self, tmp_path: Path) -> None:
        """Non-404 OratsHistHTTPError (e.g. 500) must still be classified as fail."""

        def _always_500(source: str, ticker: str, year: int, month: int) -> object:
            raise _make_500_error()

        report = run_backfill(
            tickers=["SPY"],
            sources=["cores"],
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            write_ctx=_local_ctx(tmp_path),
            rate_limiter=_no_limit(),
            fetch_fn=_always_500,
        )

        assert report.n_fail == 1, f"Expected n_fail==1, got {report.n_fail}"
        assert report.n_stub == 0, f"Expected n_stub==0, got {report.n_stub}"
        assert report.results[0].status == "fail"

    def test_mixed_404_and_ok(self, tmp_path: Path) -> None:
        """Mix of 404 (stub) and successful (ok) partitions in same run."""
        import pandas as pd

        def _mixed_fetch(source: str, ticker: str, year: int, month: int) -> object:
            # 2016-05 = 404 (pre-IPO), 2016-06 = ok (synthetic data)
            if month == 5:
                raise _make_404_error()
            base_day = date(year, month, 1).isoformat()
            # Return a minimal valid cores frame
            return pd.DataFrame(
                {
                    "trade_date": [base_day],
                    "ticker": [ticker],
                    "atm_iv_30d": [21.5],
                    "atm_iv_60d": [22.0],
                    "atm_iv_90d": [22.5],
                    "iv_pctile_1y": [55.0],
                    "skew_30d": [-0.05],
                }
            )

        report = run_backfill(
            tickers=["AFRM"],
            sources=["cores"],
            start=date(2016, 5, 1),
            end=date(2016, 6, 30),
            write_ctx=_local_ctx(tmp_path),
            rate_limiter=_no_limit(),
            fetch_fn=_mixed_fetch,
        )

        assert report.n_stub == 1, f"Expected n_stub==1, got {report.n_stub}"
        assert report.n_ok == 1, f"Expected n_ok==1, got {report.n_ok}"
        assert report.n_fail == 0

    def test_to_dict_includes_stub_count(self, tmp_path: Path) -> None:
        """BackfillReport.to_dict() must expose n_stub (not always 0)."""

        def _always_404(source: str, ticker: str, year: int, month: int) -> object:
            raise _make_404_error()

        report = run_backfill(
            tickers=["AFRM"],
            sources=["cores"],
            start=date(2016, 5, 1),
            end=date(2016, 6, 30),
            write_ctx=_local_ctx(tmp_path),
            rate_limiter=_no_limit(),
            fetch_fn=_always_404,
        )

        d = report.to_dict()
        assert "n_stub" in d
        assert d["n_stub"] == 2
        assert d["n_fail"] == 0
