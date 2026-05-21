"""Tests for scripts/backfill_orats.py (PR-Q.0.2).

Covers:
  - manifest parsing (blanks, comments, dedup, case)
  - RateLimiter cadence (synthetic clock — no real sleeping)
  - StrictNonNanError on missing / all-NaN required columns
  - run_backfill skip-if-present resume on a second pass against a
    file:// out URI
  - run_backfill rollback-on-strict-non-nan-fail (mocked S3 client)
  - --dry-run integration: CLI end-to-end against a local out URI with
    no ORATS / S3 access

No live AWS, no httpx.  The integration test invokes
``scripts.backfill_orats.main`` and asserts the resulting parquet files
+ JSON report.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "backfill_orats.py"


def _load_backfill_orats():
    spec = importlib.util.spec_from_file_location("backfill_orats", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["backfill_orats"] = mod
    spec.loader.exec_module(mod)
    return mod


backfill_orats = _load_backfill_orats()
Partition = backfill_orats.Partition
RateLimiter = backfill_orats.RateLimiter
StrictNonNanError = backfill_orats.StrictNonNanError
load_manifest = backfill_orats.load_manifest
main = backfill_orats.main
run_backfill = backfill_orats.run_backfill
verify_strict_non_nan = backfill_orats.verify_strict_non_nan

# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


class TestLoadManifest:
    def test_simple(self, tmp_path: Path) -> None:
        p = tmp_path / "m.txt"
        p.write_text("SPY\nQQQ\nIWM\n")
        assert load_manifest(p) == ["SPY", "QQQ", "IWM"]

    def test_comments_blanks_case_dedup(self, tmp_path: Path) -> None:
        p = tmp_path / "m.txt"
        p.write_text(
            "# header comment\n"
            "SPY\n"
            "\n"
            "qqq  # inline\n"
            "  iwm\n"
            "SPY\n"  # dup of first
            "# trailing\n"
        )
        assert load_manifest(p) == ["SPY", "QQQ", "IWM"]

    def test_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            load_manifest(tmp_path / "nope.txt")

    def test_empty_after_strip(self, tmp_path: Path) -> None:
        p = tmp_path / "m.txt"
        p.write_text("# only comments\n   \n\n")
        with pytest.raises(ValueError, match="no tickers"):
            load_manifest(p)


# ---------------------------------------------------------------------------
# RateLimiter (synthetic clock — no real sleeping)
# ---------------------------------------------------------------------------


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, dt: float) -> None:
        self.sleeps.append(dt)
        self.now += dt


class TestRateLimiter:
    def test_zero_rps_is_no_op(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(0.0, time_fn=clock.time, sleep_fn=clock.sleep)
        for _ in range(5):
            limiter.acquire()
        assert clock.sleeps == []

    def test_negative_rps_is_no_op(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(-1.0, time_fn=clock.time, sleep_fn=clock.sleep)
        for _ in range(3):
            limiter.acquire()
        assert clock.sleeps == []

    def test_first_acquire_does_not_sleep(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(5.0, time_fn=clock.time, sleep_fn=clock.sleep)
        limiter.acquire()
        assert clock.sleeps == []

    def test_subsequent_acquire_sleeps_to_cadence(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(5.0, time_fn=clock.time, sleep_fn=clock.sleep)
        # 5 rps => 0.2s interval
        limiter.acquire()  # t=0
        # caller does 0.05s of work
        clock.now = 0.05
        limiter.acquire()
        # Must have slept 0.15s to make up to 0.2s cadence
        assert clock.sleeps == [pytest.approx(0.15, abs=1e-9)]

    def test_caller_slower_than_cadence_does_not_sleep(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(5.0, time_fn=clock.time, sleep_fn=clock.sleep)
        limiter.acquire()
        clock.now = 1.0  # caller took 1s; way over the 0.2s cadence
        limiter.acquire()
        assert clock.sleeps == []


# ---------------------------------------------------------------------------
# Strict-non-nan verifier
# ---------------------------------------------------------------------------


class TestVerifyStrictNonNan:
    def _good_orats(self) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "trade_date": ["2023-01-03"],
                "ticker": ["SPY"],
                "close": [380.0],
                "iv30d": [0.21],
                "iv90d": [0.23],
                "iv_pctile1y": [0.72],
            }
        )

    def test_good_passes(self) -> None:
        verify_strict_non_nan(self._good_orats(), "orats")

    def test_partial_nan_passes(self) -> None:
        df = self._good_orats()
        df.loc[0, "close"] = np.nan  # one of one row → 100% NaN
        # Make it not-100% NaN by adding a second row with a value:
        df2 = pd.concat(
            [
                df,
                pd.DataFrame(
                    {
                        "trade_date": ["2023-01-04"],
                        "ticker": ["SPY"],
                        "close": [381.0],
                        "iv30d": [0.21],
                        "iv90d": [0.23],
                        "iv_pctile1y": [0.72],
                    }
                ),
            ],
            ignore_index=True,
        )
        verify_strict_non_nan(df2, "orats")

    def test_all_nan_column_raises(self) -> None:
        df = self._good_orats()
        df["close"] = np.nan
        with pytest.raises(StrictNonNanError, match="close"):
            verify_strict_non_nan(df, "orats")

    def test_missing_column_raises(self) -> None:
        df = self._good_orats().drop(columns=["iv30d"])
        with pytest.raises(StrictNonNanError, match="iv30d"):
            verify_strict_non_nan(df, "orats")

    def test_empty_df_raises(self) -> None:
        df = pd.DataFrame(
            columns=["trade_date", "ticker", "close", "iv30d", "iv90d", "iv_pctile1y"]
        )
        with pytest.raises(StrictNonNanError, match="empty"):
            verify_strict_non_nan(df, "orats")

    def test_unknown_source_no_op(self) -> None:
        # Sources not in STRICT_NON_NAN_COLUMNS are accepted as-is
        # (mirrors cli.cmd_verify behaviour for non-strict sources).
        verify_strict_non_nan(pd.DataFrame({"x": [1]}), "uw_gex")


# ---------------------------------------------------------------------------
# Partition helpers
# ---------------------------------------------------------------------------


class TestPartition:
    def test_s3_key(self) -> None:
        part = Partition(
            ticker="SPY",
            source="orats",
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
        )
        key = part.s3_key("historical")
        assert key == "historical/SPY/orats_cores_summaries_2023-01-03_2023-01-06.parquet"

    def test_local_path(self, tmp_path: Path) -> None:
        part = Partition(
            ticker="AAPL",
            source="vix_slope",
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
        )
        path = part.local_path(tmp_path)
        assert path == (
            tmp_path / "historical" / "AAPL" / "vix_slope_2023-01-03_2023-01-06.parquet"
        )


# ---------------------------------------------------------------------------
# run_backfill: resume / skip / rollback
# ---------------------------------------------------------------------------


def _stub_fetch_good(source: str, ticker: str, start: date, end: date, out_uri: str):
    """Stub fetcher: write a good parquet, return the df."""
    df = pd.DataFrame(
        {
            "trade_date": ["2023-01-03", "2023-01-04"],
            "ticker": [ticker, ticker],
            "close": [380.0, 381.0],
            "iv30d": [0.21, 0.22],
            "iv90d": [0.23, 0.24],
            "iv_pctile1y": [0.72, 0.71],
        }
    )
    return df


def _stub_fetch_all_nan(source: str, ticker: str, start: date, end: date, out_uri: str):
    """Stub fetcher: return a df with close 100% NaN (will trip the gate)."""
    return pd.DataFrame(
        {
            "trade_date": ["2023-01-03", "2023-01-04"],
            "ticker": [ticker, ticker],
            "close": [np.nan, np.nan],
            "iv30d": [np.nan, np.nan],
            "iv90d": [np.nan, np.nan],
            "iv_pctile1y": [np.nan, np.nan],
        }
    )


class TestRunBackfillSkipResume:
    def test_skip_when_partition_already_local(self, tmp_path: Path) -> None:
        # Pre-populate the partition; the driver must skip without invoking
        # the fetcher.
        part = Partition(
            ticker="SPY",
            source="orats",
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
        )
        path = part.local_path(tmp_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"x": [1]}).to_parquet(path, index=False)

        called: list[str] = []

        def boom(*args, **kwargs):
            called.append("fetched")
            raise AssertionError("fetcher must not be called when partition exists")

        report = run_backfill(
            tickers=["SPY"],
            sources=["orats"],
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
            out_uri=f"file://{tmp_path}/",
            rate_limiter=RateLimiter(0.0),
            fetch_fn=boom,
        )
        assert called == []
        assert report.n_skip == 1
        assert report.n_ok == 0
        assert report.n_fail == 0
        assert report.results[0].status == "skip"

    def test_second_pass_skips_everything(self, tmp_path: Path) -> None:
        out_uri = f"file://{tmp_path}/"
        r1 = run_backfill(
            tickers=["SPY"],
            sources=["orats"],
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
            out_uri=out_uri,
            rate_limiter=RateLimiter(0.0),
            dry_run=True,
        )
        assert r1.n_ok == 1
        assert r1.n_skip == 0
        # Second pass: same args → must short-circuit on skip-if-present.
        r2 = run_backfill(
            tickers=["SPY"],
            sources=["orats"],
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
            out_uri=out_uri,
            rate_limiter=RateLimiter(0.0),
            dry_run=True,
        )
        assert r2.n_skip == 1
        assert r2.n_ok == 0


class TestRunBackfillStrictGate:
    def test_local_strict_gate_fail_marks_partition_failed(self, tmp_path: Path) -> None:
        out_uri = f"file://{tmp_path}/"
        report = run_backfill(
            tickers=["SPY"],
            sources=["orats"],
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
            out_uri=out_uri,
            rate_limiter=RateLimiter(0.0),
            fetch_fn=_stub_fetch_all_nan,
        )
        assert report.n_fail == 1
        assert report.n_ok == 0
        assert "100% NaN" in (report.results[0].error or "")

    def test_s3_strict_gate_fail_triggers_rollback(self) -> None:
        s3 = MagicMock()
        s3.head_object.side_effect = Exception("404 not found")
        report = run_backfill(
            tickers=["SPY"],
            sources=["orats"],
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
            out_uri="s3://optionsrr-orats-569016464204/historical/",
            rate_limiter=RateLimiter(0.0),
            s3_client=s3,
            fetch_fn=_stub_fetch_all_nan,
        )
        assert report.n_fail == 1
        # delete_object must be invoked exactly once on the bad partition.
        s3.delete_object.assert_called_once()
        _, kwargs = s3.delete_object.call_args
        # boto3 always uses kwargs; assert key shape.
        assert kwargs["Bucket"] == "optionsrr-orats-569016464204"
        assert kwargs["Key"].endswith("/SPY/orats_cores_summaries_2023-01-03_2023-01-06.parquet")


class TestRunBackfillS3Skip:
    def test_s3_skip_when_head_succeeds(self) -> None:
        s3 = MagicMock()
        s3.head_object.return_value = {"ContentLength": 1024}

        called: list[str] = []

        def boom(*args, **kwargs):
            called.append("x")
            raise AssertionError("must skip")

        report = run_backfill(
            tickers=["SPY"],
            sources=["orats"],
            start=date(2023, 1, 3),
            end=date(2023, 1, 6),
            out_uri="s3://optionsrr-orats-569016464204/historical/",
            rate_limiter=RateLimiter(0.0),
            s3_client=s3,
            fetch_fn=boom,
        )
        assert called == []
        assert report.n_skip == 1


# ---------------------------------------------------------------------------
# CLI: --dry-run integration
# ---------------------------------------------------------------------------


class TestCliDryRun:
    def test_dry_run_end_to_end(self, tmp_path: Path) -> None:
        manifest = tmp_path / "manifest.txt"
        manifest.write_text("SPY\nAAPL\n")
        out = tmp_path / "out"
        report_path = tmp_path / "report.json"

        rc = main(
            [
                "--manifest",
                str(manifest),
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-06",
                "--out",
                f"file://{out}/",
                "--sources",
                "orats,orats_gex_real,vix_slope",
                "--max-rps",
                "0",
                "--dry-run",
                "--report",
                str(report_path),
            ]
        )
        assert rc == 0

        # All 2 tickers x 3 sources = 6 parquets must be on disk
        for ticker in ["SPY", "AAPL"]:
            for source, filename in [
                ("orats", "orats_cores_summaries_2023-01-03_2023-01-06.parquet"),
                ("orats_gex_real", "orats_gex_real_2023-01-03_2023-01-06.parquet"),
                ("vix_slope", "vix_slope_2023-01-03_2023-01-06.parquet"),
            ]:
                path = out / "historical" / ticker / filename
                assert path.exists(), f"missing dry-run output: {path} (source={source})"

        # Report is well-formed
        report = json.loads(report_path.read_text())
        assert report["n_ok"] == 6
        assert report["n_skip"] == 0
        assert report["n_fail"] == 0
        assert report["sources"] == ["orats", "orats_gex_real", "vix_slope"]
        assert report["n_tickers"] == 2

    def test_dry_run_with_s3_out_rejected(self, tmp_path: Path) -> None:
        manifest = tmp_path / "manifest.txt"
        manifest.write_text("SPY\n")
        with pytest.raises(SystemExit, match="file://"):
            main(
                [
                    "--manifest",
                    str(manifest),
                    "--start",
                    "2023-01-03",
                    "--end",
                    "2023-01-06",
                    "--out",
                    "s3://optionsrr-orats-569016464204/historical/",
                    "--dry-run",
                ]
            )

    def test_dry_run_idempotent_second_run_skips(self, tmp_path: Path) -> None:
        manifest = tmp_path / "manifest.txt"
        manifest.write_text("SPY\n")
        out = tmp_path / "out"
        report1 = tmp_path / "r1.json"
        report2 = tmp_path / "r2.json"

        argv = [
            "--manifest",
            str(manifest),
            "--start",
            "2023-01-03",
            "--end",
            "2023-01-06",
            "--out",
            f"file://{out}/",
            "--sources",
            "orats",
            "--max-rps",
            "0",
            "--dry-run",
            "--report",
        ]
        assert main([*argv, str(report1)]) == 0
        assert main([*argv, str(report2)]) == 0

        r1 = json.loads(report1.read_text())
        r2 = json.loads(report2.read_text())
        assert r1["n_ok"] == 1 and r1["n_skip"] == 0
        assert r2["n_ok"] == 0 and r2["n_skip"] == 1


# ---------------------------------------------------------------------------
# Standing-bucket guard
# ---------------------------------------------------------------------------


def test_canonical_bucket_constant_matches_lock012() -> None:
    """Hard guard so a typo in CANONICAL_BUCKET can never silently retarget
    the script away from the LOCK-012 canonical bucket."""
    assert backfill_orats.CANONICAL_BUCKET == "optionsrr-orats-569016464204"
    assert backfill_orats.CANONICAL_OUT == ("s3://optionsrr-orats-569016464204/historical/")
