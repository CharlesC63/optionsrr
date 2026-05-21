"""Tests for scripts/backfill_massive.py + optionsr.ingest.massive (PR-Q.2).

Covers (LOCK-009 v2 §5 / LOCK-012 / LOCK-014):
  - AssetClassSchema registry (indices + equities)
  - validate_dataframe: missing/unknown/empty/all-NaN/PK/all-zero-volume
  - MassivePartition: S3 key + local-path layout for both classes
  - iter_months range helper
  - Manifest: build, serialise, round-trip, sha matching, row-key hash
  - WriteContext (local + mocked S3): read/write/delete
  - Idempotency: 2nd run skips when manifest + parquet match
  - Universe loaders: load_indices / load_universe for asset-class
    resolution
  - CLI: --dry-run for both asset classes; --asset-class --ticker
    filter; --limit; canonical bucket guard; LOCK-014 carve-out path

No live AWS, no live Massive REST, no httpx.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "backfill_massive.py"
UNIVERSE_V2 = REPO_ROOT / "config" / "universe_v2.yaml"


def _load_backfill_massive():
    spec = importlib.util.spec_from_file_location("backfill_massive", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["backfill_massive"] = mod
    spec.loader.exec_module(mod)
    return mod


backfill_massive = _load_backfill_massive()

from optionsr.ingest.massive import (  # noqa: E402
    ASSET_CLASSES,
    SchemaValidationError,
    get_schema,
    validate_dataframe,
)
from optionsr.ingest.massive.manifest import (  # noqa: E402
    Manifest,
    build_manifest,
    parquet_sha256,
    row_key_hash,
    verify_manifest_matches_bytes,
)
from optionsr.ingest.massive.paths import (  # noqa: E402
    CANONICAL_BUCKET,
    CANONICAL_OUT,
    VENDOR_PREFIX,
    MassivePartition,
    asset_prefix,
    iter_months,
    parse_out_uri,
)
from optionsr.ingest.massive.pullers import (  # noqa: E402
    _parse_bars,
    month_bounds,
    resolve_vendor_ticker,
)
from optionsr.ingest.orats.universe import load_indices, load_universe  # noqa: E402

# ---------------------------------------------------------------------------
# Schema registry
# ---------------------------------------------------------------------------


class TestSchemaRegistry:
    def test_asset_classes(self) -> None:
        assert ASSET_CLASSES == ("indices", "equities")

    def test_indices_tolerates_zero_volume(self) -> None:
        assert get_schema("indices").zero_volume_ok is True

    def test_equities_rejects_zero_volume(self) -> None:
        assert get_schema("equities").zero_volume_ok is False

    def test_shared_ohlcv_columns(self) -> None:
        idx = set(get_schema("indices").required_columns)
        eq = set(get_schema("equities").required_columns)
        assert idx == eq
        assert {"trade_date", "ticker", "open", "high", "low", "close", "volume"} <= idx

    def test_unknown_asset_class_raises(self) -> None:
        with pytest.raises(KeyError):
            get_schema("ticks")


# ---------------------------------------------------------------------------
# Universe loaders (cross-package — load_indices / load_universe)
# ---------------------------------------------------------------------------


class TestUniverseLoaders:
    def test_load_indices_matches_lock_009_v2(self) -> None:
        indices = load_indices(UNIVERSE_V2)
        # LOCK-009 v2 §5: ~25 indices across 3 tiers (I-1=10, I-2=9, I-3=7)
        assert 23 <= len(indices) <= 30
        assert "^SPX" in indices
        assert "^VIX" in indices
        assert "^DXY" in indices

    def test_load_universe_returns_equities(self) -> None:
        equities = load_universe(UNIVERSE_V2)
        assert "SPY" in equities
        assert "AAPL" in equities
        assert 130 <= len(equities) <= 160


# ---------------------------------------------------------------------------
# validate_dataframe
# ---------------------------------------------------------------------------


def _good_ohlcv(ticker: str, *, all_zero_volume: bool = False) -> pd.DataFrame:
    vol = [0, 0] if all_zero_volume else [1_000_000, 1_100_000]
    return pd.DataFrame(
        {
            "trade_date": ["2024-03-01", "2024-03-04"],
            "ticker": [ticker, ticker],
            "open": [100.0, 101.0],
            "high": [102.0, 103.0],
            "low": [99.0, 100.5],
            "close": [101.0, 102.0],
            "volume": vol,
            "vwap": [100.5, 101.5],
            "n_trades": [1234, 1345],
        }
    )


class TestValidateDataframe:
    def test_good_indices_passes(self) -> None:
        validate_dataframe(_good_ohlcv("^VIX"), "indices")

    def test_good_equities_passes(self) -> None:
        validate_dataframe(_good_ohlcv("SPY"), "equities")

    def test_indices_tolerates_all_zero_volume(self) -> None:
        validate_dataframe(_good_ohlcv("^VIX", all_zero_volume=True), "indices")

    def test_equities_rejects_all_zero_volume(self) -> None:
        with pytest.raises(SchemaValidationError, match="volume=0"):
            validate_dataframe(_good_ohlcv("SPY", all_zero_volume=True), "equities")

    def test_missing_column_raises(self) -> None:
        df = _good_ohlcv("SPY").drop(columns=["close"])
        with pytest.raises(SchemaValidationError, match="close"):
            validate_dataframe(df, "equities")

    def test_unknown_column_raises(self) -> None:
        df = _good_ohlcv("SPY")
        df["surprise"] = 1.0
        with pytest.raises(SchemaValidationError, match="surprise"):
            validate_dataframe(df, "equities")

    def test_empty_raises(self) -> None:
        empty = pd.DataFrame(columns=list(get_schema("indices").dtype_map.keys()))
        with pytest.raises(SchemaValidationError, match="empty"):
            validate_dataframe(empty, "indices")

    def test_all_nan_close_raises(self) -> None:
        df = _good_ohlcv("SPY")
        df["close"] = float("nan")
        with pytest.raises(SchemaValidationError, match="100% NaN"):
            validate_dataframe(df, "equities")

    def test_pk_uniqueness_violation_raises(self) -> None:
        df = _good_ohlcv("SPY")
        df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
        with pytest.raises(SchemaValidationError, match="primary-key"):
            validate_dataframe(df, "equities")


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------


class TestPaths:
    def test_indices_s3_key(self) -> None:
        part = MassivePartition(
            asset_class="indices", ticker="^VIX", year=2024, month=3
        )
        key = part.s3_key("historical/massive")
        assert key == (
            "historical/massive/indices/^VIX/yyyy=2024/mm=03/^VIX_indices_2024-03.parquet"
        )

    def test_equities_local_path(self, tmp_path: Path) -> None:
        part = MassivePartition(
            asset_class="equities", ticker="SPY", year=2025, month=1
        )
        local = part.local_path(tmp_path)
        assert local == (
            tmp_path
            / "historical"
            / "massive"
            / "equities"
            / "SPY"
            / "yyyy=2025"
            / "mm=01"
            / "SPY_equities_2025-01.parquet"
        )

    def test_manifest_filename_distinct(self) -> None:
        part = MassivePartition(
            asset_class="indices", ticker="^SPX", year=2024, month=12
        )
        m = part.s3_key("historical/massive", manifest=True)
        assert m.endswith("^SPX_indices_2024-12.manifest.json")

    def test_canonical_bucket_locked_to_lock014(self) -> None:
        assert CANONICAL_BUCKET == "optionsrr-data-569016464204"
        assert CANONICAL_OUT == (
            "s3://optionsrr-data-569016464204/historical/massive/"
        )
        assert VENDOR_PREFIX == "historical/massive"

    def test_asset_prefix(self) -> None:
        assert (
            asset_prefix("s3://b/historical/massive", "indices", "^VIX")
            == "s3://b/historical/massive/indices/^VIX/"
        )

    def test_iter_months_range(self) -> None:
        months = iter_months(date(2023, 11, 1), date(2024, 2, 28))
        assert months == [(2023, 11), (2023, 12), (2024, 1), (2024, 2)]


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


class TestManifest:
    def test_roundtrip(self) -> None:
        df = _good_ohlcv("^VIX")
        body = b"fake-parquet"
        m = build_manifest(
            asset_class="indices",
            ticker="^VIX",
            year=2024,
            month=3,
            df=df,
            parquet_bytes=body,
        )
        assert m.asset_class == "indices"
        assert m.ticker == "^VIX"
        assert m.n_rows == 2
        assert m.parquet_sha256 == parquet_sha256(body)

        roundtrip = Manifest.from_json(m.to_json())
        assert roundtrip == m

    def test_verify_matches_bytes(self) -> None:
        df = _good_ohlcv("^VIX")
        m = build_manifest(
            asset_class="indices",
            ticker="^VIX",
            year=2024,
            month=3,
            df=df,
            parquet_bytes=b"abc",
        )
        assert verify_manifest_matches_bytes(m, b"abc") is True
        assert verify_manifest_matches_bytes(m, b"xyz") is False

    def test_row_key_hash_order_invariant(self) -> None:
        df1 = _good_ohlcv("SPY")
        df2 = df1.iloc[::-1].reset_index(drop=True)
        assert row_key_hash(df1, "equities") == row_key_hash(df2, "equities")


# ---------------------------------------------------------------------------
# Pullers
# ---------------------------------------------------------------------------


class TestPullers:
    def test_month_bounds(self) -> None:
        assert month_bounds(2024, 2) == (date(2024, 2, 1), date(2024, 2, 29))
        assert month_bounds(2023, 2) == (date(2023, 2, 1), date(2023, 2, 28))

    def test_resolve_vendor_ticker_index(self) -> None:
        assert resolve_vendor_ticker("^VIX", "indices") == "I:VIX"
        assert resolve_vendor_ticker("^SPX", "indices") == "I:SPX"

    def test_resolve_vendor_ticker_equity(self) -> None:
        assert resolve_vendor_ticker("SPY", "equities") == "SPY"
        assert resolve_vendor_ticker("AAPL", "equities") == "AAPL"

    def test_resolve_vendor_ticker_namespace_override(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("MASSIVE_INDEX_NAMESPACE", "$")
        assert resolve_vendor_ticker("^VIX", "indices") == "$VIX"

    def test_parse_bars_polygon_style(self) -> None:
        # Polygon-style: t (ms epoch), o, h, l, c, v, vw, n
        ms_2024_03_01 = int(date(2024, 3, 1).strftime("%s")) * 1000
        rows = [
            {
                "t": ms_2024_03_01,
                "o": 100.0,
                "h": 102.0,
                "l": 99.0,
                "c": 101.0,
                "v": 1_000_000,
                "vw": 100.5,
                "n": 1234,
            }
        ]
        df = _parse_bars(rows, "SPY")
        assert len(df) == 1
        assert df.loc[0, "trade_date"] == "2024-03-01"
        assert df.loc[0, "ticker"] == "SPY"
        assert df.loc[0, "open"] == 100.0
        assert df.loc[0, "volume"] == 1_000_000


# ---------------------------------------------------------------------------
# Idempotency on local backend
# ---------------------------------------------------------------------------


def _run_once_indices(tmp_path: Path, *, ticker: str = "^VIX"):
    ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
    return backfill_massive.run_backfill(
        tickers=[ticker],
        asset_class="indices",
        start=date(2024, 3, 1),
        end=date(2024, 3, 31),
        write_ctx=ctx,
        rate_limiter=backfill_massive.RateLimiter(0),
        fetch_fn=backfill_massive.make_synthetic_fetcher(),
    )


class TestIdempotency:
    def test_first_writes_second_skips(self, tmp_path: Path) -> None:
        r1 = _run_once_indices(tmp_path)
        assert r1.n_ok == 1
        assert r1.n_skip == 0

        part = MassivePartition(
            asset_class="indices", ticker="^VIX", year=2024, month=3
        )
        assert part.local_path(tmp_path).exists()
        assert part.local_path(tmp_path, manifest=True).exists()

        r2 = _run_once_indices(tmp_path)
        assert r2.n_skip == 1
        assert r2.n_ok == 0

    def test_corrupted_parquet_refetch(self, tmp_path: Path) -> None:
        _run_once_indices(tmp_path)
        part = MassivePartition(
            asset_class="indices", ticker="^VIX", year=2024, month=3
        )
        part.local_path(tmp_path).write_bytes(b"corrupted")
        r2 = _run_once_indices(tmp_path)
        assert r2.n_ok == 1

    def test_missing_manifest_refetch(self, tmp_path: Path) -> None:
        _run_once_indices(tmp_path)
        part = MassivePartition(
            asset_class="indices", ticker="^VIX", year=2024, month=3
        )
        part.local_path(tmp_path, manifest=True).unlink()
        r2 = _run_once_indices(tmp_path)
        assert r2.n_ok == 1


# ---------------------------------------------------------------------------
# Failure paths
# ---------------------------------------------------------------------------


class TestFailurePaths:
    def test_schema_violation_rolls_back(self, tmp_path: Path) -> None:
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")

        def bad_fetch(asset_class, ticker, year, month):
            df = _good_ohlcv("SPY")
            df["bogus"] = 1.0
            return df

        report = backfill_massive.run_backfill(
            tickers=["SPY"],
            asset_class="equities",
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=bad_fetch,
        )
        assert report.n_fail == 1
        part = MassivePartition(
            asset_class="equities", ticker="SPY", year=2024, month=3
        )
        assert not part.local_path(tmp_path).exists()
        assert not part.local_path(tmp_path, manifest=True).exists()

    def test_fetch_exception_marks_failed(self, tmp_path: Path) -> None:
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")

        def explosive(asset_class, ticker, year, month):
            raise RuntimeError("massive on fire")

        report = backfill_massive.run_backfill(
            tickers=["SPY"],
            asset_class="equities",
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=explosive,
        )
        assert report.n_fail == 1
        assert "on fire" in (report.results[0].error or "")

    def test_unknown_asset_class_rejected(self, tmp_path: Path) -> None:
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
        with pytest.raises(ValueError, match="unknown asset_class"):
            backfill_massive.run_backfill(
                tickers=["SPY"],
                asset_class="ticks",
                start=date(2024, 3, 1),
                end=date(2024, 3, 31),
                write_ctx=ctx,
                rate_limiter=backfill_massive.RateLimiter(0),
                fetch_fn=lambda *a, **k: pd.DataFrame(),
            )


# ---------------------------------------------------------------------------
# S3 backend (mocked)
# ---------------------------------------------------------------------------


class TestS3Backend:
    def test_s3_write_then_skip(self) -> None:
        s3 = MagicMock()
        store: dict[str, bytes] = {}

        def get_object(Bucket, Key):  # noqa: N803  (boto3 API kwargs)
            if Key not in store:
                raise Exception("404 NoSuchKey")
            return {"Body": MagicMock(read=lambda: store[Key])}

        def put_object(Bucket, Key, Body):  # noqa: N803  (boto3 API kwargs)
            store[Key] = Body

        s3.get_object.side_effect = get_object
        s3.put_object.side_effect = put_object

        ctx = backfill_massive.WriteContext(
            is_s3=True,
            bucket=CANONICAL_BUCKET,
            prefix_base=VENDOR_PREFIX,
            local_base=None,
            s3_client=s3,
        )

        r1 = backfill_massive.run_backfill(
            tickers=["^VIX"],
            asset_class="indices",
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=backfill_massive.make_synthetic_fetcher(),
        )
        assert r1.n_ok == 1
        # All written keys live under the LOCK-014 carve-out.
        assert all(k.startswith("historical/massive/indices/^VIX/") for k in store)
        assert any(k.endswith(".parquet") for k in store)
        assert any(k.endswith(".manifest.json") for k in store)

        r2 = backfill_massive.run_backfill(
            tickers=["^VIX"],
            asset_class="indices",
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=backfill_massive.make_synthetic_fetcher(),
        )
        assert r2.n_skip == 1
        assert r2.n_ok == 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class TestCli:
    def test_dry_run_indices_lists_all_25(
        self, capsys: pytest.CaptureFixture
    ) -> None:
        rc = backfill_massive.main(["--dry-run", "--asset-class", "indices"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        # LOCK-009 v2 §5: ~25 indices (I-1=10 + I-2=9 + I-3=7 = 26)
        assert 23 <= len(out) <= 30
        assert any("^VIX/" in line for line in out)
        assert any("^SPX/" in line for line in out)
        for line in out:
            assert line.startswith(
                "s3://optionsrr-data-569016464204/historical/massive/indices/"
            )

    def test_dry_run_equities_lists_universe(
        self, capsys: pytest.CaptureFixture
    ) -> None:
        rc = backfill_massive.main(["--dry-run", "--asset-class", "equities"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert 130 <= len(out) <= 160
        assert any("SPY/" in line for line in out)
        assert any("AAPL/" in line for line in out)
        for line in out:
            assert line.startswith(
                "s3://optionsrr-data-569016464204/historical/massive/equities/"
            )

    def test_dry_run_ticker_filter(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_massive.main(
            ["--dry-run", "--asset-class", "indices", "--ticker", "^VIX"]
        )
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert out == [
            "s3://optionsrr-data-569016464204/historical/massive/indices/^VIX/"
        ]

    def test_dry_run_local_uri(
        self, capsys: pytest.CaptureFixture, tmp_path: Path
    ) -> None:
        rc = backfill_massive.main(
            [
                "--dry-run",
                "--asset-class",
                "indices",
                "--ticker",
                "^VIX",
                "--out",
                f"file://{tmp_path}/",
            ]
        )
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert out == [
            f"file://{tmp_path}/historical/massive/indices/^VIX/"
        ]

    def test_unknown_asset_class_rejected(self) -> None:
        with pytest.raises(SystemExit):
            backfill_massive.main(["--dry-run", "--asset-class", "ticks"])

    def test_missing_asset_class_rejected(self) -> None:
        with pytest.raises(SystemExit):
            backfill_massive.main(["--dry-run"])

    def test_limit_caps_months(self, tmp_path: Path) -> None:
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
        report = backfill_massive.run_backfill(
            tickers=["^VIX"],
            asset_class="indices",
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=backfill_massive.make_synthetic_fetcher(),
            limit_days=1,
        )
        assert report.n_ok == 1  # one month, not twelve

    def test_report_json_written(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            backfill_massive,
            "_real_fetcher_factory",
            lambda token: backfill_massive.make_synthetic_fetcher(),
        )
        from optionsr.ingest.massive import pullers

        monkeypatch.setattr(pullers, "resolve_massive_token", lambda: "fake")

        report_path = tmp_path / "report.json"
        rc = backfill_massive.main(
            [
                "--asset-class",
                "indices",
                "--ticker",
                "^VIX",
                "--start",
                "2024-03-01",
                "--end",
                "2024-03-31",
                "--out",
                f"file://{tmp_path}/",
                "--max-rps",
                "0",
                "--report",
                str(report_path),
            ]
        )
        assert rc == 0
        report = json.loads(report_path.read_text())
        assert report["n_ok"] == 1
        assert report["n_fail"] == 0
        assert report["asset_classes"] == ["indices"]


# ---------------------------------------------------------------------------
# Standing-bucket guard
# ---------------------------------------------------------------------------


def test_canonical_bucket_locked() -> None:
    """Hard guard so a typo can never silently retarget LOCK-014."""
    assert backfill_massive.CANONICAL_BUCKET == "optionsrr-data-569016464204"
    assert backfill_massive.CANONICAL_OUT == (
        "s3://optionsrr-data-569016464204/historical/massive/"
    )
    assert backfill_massive.VENDOR_PREFIX == "historical/massive"


def test_parse_out_uri_round_trip() -> None:
    is_s3, bucket, prefix, _ = parse_out_uri(
        "s3://optionsrr-data-569016464204/historical/massive/"
    )
    assert is_s3
    assert bucket == "optionsrr-data-569016464204"
    assert prefix == "historical/massive"


# ---------------------------------------------------------------------------
# RateLimiter cadence (preserved shape)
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
        limiter = backfill_massive.RateLimiter(
            0.0, time_fn=clock.time, sleep_fn=clock.sleep
        )
        for _ in range(5):
            limiter.acquire()
        assert clock.sleeps == []

    def test_cadence_enforced(self) -> None:
        clock = _FakeClock()
        limiter = backfill_massive.RateLimiter(
            5.0, time_fn=clock.time, sleep_fn=clock.sleep
        )
        limiter.acquire()
        clock.now = 0.05
        limiter.acquire()
        assert clock.sleeps == [pytest.approx(0.15, abs=1e-9)]
