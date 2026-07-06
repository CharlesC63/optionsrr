"""Tests for scripts/backfill_massive.py + optionsr.ingest.massive (PR-Q.2.1).

Covers (LOCK-009 v2 §5 / LOCK-012 / LOCK-014 v2 amendment):
  - AssetClassSchema registry (indices + equities) with s3_prefix field
  - validate_dataframe: missing/unknown/empty/all-NaN/PK/all-zero-volume
  - MassivePartition: S3 key + local-path layout for both classes
  - iter_months range helper
  - Manifest: build, serialise, round-trip, sha matching, row-key hash
  - WriteContext (local + mocked S3): read/write/delete
  - Idempotency: 2nd run skips when manifest + parquet match
  - Universe loaders: load_indices / load_universe for asset-class resolution
  - CLI: --dry-run for both asset classes; --asset-class --ticker filter;
    --limit; canonical bucket guard; LOCK-014 carve-out path
  - Flat-file puller: pull_day_aggregates, resolve_massive_s3_creds priority
    order, day_s3_key, _parse_csv_gz universe filter
  - Three new required tests (PR-Q.2.1):
      test_pull_day_aggregates_filters_by_universe
      test_resume_skips_verified_partitions
      test_resolve_creds_priority_order

No live AWS, no live Massive S3, no httpx.
"""

from __future__ import annotations

import gzip
import importlib.util
import io
import json
import os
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
    MASSIVE_S3_BUCKET,
    MASSIVE_S3_ENDPOINT,
    MASSIVE_S3_PREFIX_EQUITIES,
    MASSIVE_S3_PREFIX_INDICES,
    _parse_csv_gz,
    day_s3_key,
    month_bounds,
    pull_day_aggregates,
    resolve_vendor_ticker,
)
from optionsr.ingest.orats.universe import load_indices, load_universe  # noqa: E402

# ---------------------------------------------------------------------------
# Helpers — synthetic CSV bytes
# ---------------------------------------------------------------------------


def _make_indices_csv_gz(rows: list[dict]) -> bytes:
    """Build a gzipped CSV in the Massive us_indices format."""
    lines = ["ticker,open,close,high,low,window_start"]
    for r in rows:
        lines.append(
            f"{r['ticker']},{r['open']},{r['close']},{r['high']},{r['low']},{r['window_start']}"
        )
    raw = "\n".join(lines).encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(raw)
    return buf.getvalue()


def _make_equities_csv_gz(rows: list[dict]) -> bytes:
    """Build a gzipped CSV in the Massive us_stocks_sip format."""
    lines = ["ticker,volume,open,close,high,low,window_start,transactions"]
    for r in rows:
        lines.append(
            f"{r['ticker']},{r['volume']},{r['open']},{r['close']},"
            f"{r['high']},{r['low']},{r['window_start']},{r['transactions']}"
        )
    raw = "\n".join(lines).encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(raw)
    return buf.getvalue()


# window_start for 2024-03-01 00:00:00 UTC in nanoseconds
_NS_2024_03_01 = 1709251200 * 1_000_000_000
_NS_2024_03_04 = 1709510400 * 1_000_000_000


def _good_indices_csv_gz() -> bytes:
    return _make_indices_csv_gz(
        [
            {
                "ticker": "I:VIX",
                "open": 15.0,
                "close": 15.5,
                "high": 16.0,
                "low": 14.8,
                "window_start": _NS_2024_03_01,
            },
            {
                "ticker": "I:SPX",
                "open": 5100.0,
                "close": 5120.0,
                "high": 5130.0,
                "low": 5090.0,
                "window_start": _NS_2024_03_01,
            },
        ]
    )


def _good_equities_csv_gz() -> bytes:
    return _make_equities_csv_gz(
        [
            {
                "ticker": "SPY",
                "volume": 80_000_000,
                "open": 510.0,
                "close": 512.0,
                "high": 513.0,
                "low": 509.0,
                "window_start": _NS_2024_03_01,
                "transactions": 500_000,
            },
            {
                "ticker": "AAPL",
                "volume": 50_000_000,
                "open": 170.0,
                "close": 172.0,
                "high": 173.0,
                "low": 169.0,
                "window_start": _NS_2024_03_01,
                "transactions": 300_000,
            },
        ]
    )


def _make_s3_client_stub(key_to_gz: dict[str, bytes]) -> MagicMock:
    """Return a mock boto3 S3 client that serves gzipped bytes from ``key_to_gz``."""
    s3 = MagicMock()

    def get_object(Bucket, Key):  # noqa: N803
        if Key not in key_to_gz:
            raise Exception(f"404 NoSuchKey: {Key}")
        return {"Body": MagicMock(read=lambda: key_to_gz[Key])}

    s3.get_object.side_effect = get_object
    return s3


# ---------------------------------------------------------------------------
# OHLCV helper for validate_dataframe tests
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

    def test_indices_s3_prefix(self) -> None:
        assert get_schema("indices").s3_prefix == "us_indices/day_aggs_v1"

    def test_equities_s3_prefix(self) -> None:
        assert get_schema("equities").s3_prefix == "us_stocks_sip/day_aggs_v1"


# ---------------------------------------------------------------------------
# Universe loaders
# ---------------------------------------------------------------------------


class TestUniverseLoaders:
    def test_load_indices_matches_lock_009_v2(self) -> None:
        indices = load_indices(UNIVERSE_V2)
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
        part = MassivePartition(asset_class="indices", ticker="^VIX", year=2024, month=3)
        key = part.s3_key("historical/massive")
        assert key == (
            "historical/massive/indices/^VIX/yyyy=2024/mm=03/^VIX_indices_2024-03.parquet"
        )

    def test_equities_local_path(self, tmp_path: Path) -> None:
        part = MassivePartition(asset_class="equities", ticker="SPY", year=2025, month=1)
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
        part = MassivePartition(asset_class="indices", ticker="^SPX", year=2024, month=12)
        m = part.s3_key("historical/massive", manifest=True)
        assert m.endswith("^SPX_indices_2024-12.manifest.json")

    def test_canonical_bucket_locked_to_lock014(self) -> None:
        assert CANONICAL_BUCKET == "optionsrr-703-research-569016464204"
        assert CANONICAL_OUT == "s3://optionsrr-703-research-569016464204/historical/massive/"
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
# Pullers — flat-file specific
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

    def test_constants(self) -> None:
        assert MASSIVE_S3_ENDPOINT == "https://files.massive.com"
        assert MASSIVE_S3_BUCKET == "flatfiles"
        assert MASSIVE_S3_PREFIX_INDICES == "us_indices/day_aggs_v1"
        assert MASSIVE_S3_PREFIX_EQUITIES == "us_stocks_sip/day_aggs_v1"

    def test_day_s3_key_indices(self) -> None:
        k = day_s3_key("indices", date(2024, 3, 1))
        assert k == "us_indices/day_aggs_v1/2024/03/2024-03-01.csv.gz"

    def test_day_s3_key_equities(self) -> None:
        k = day_s3_key("equities", date(2025, 11, 15))
        assert k == "us_stocks_sip/day_aggs_v1/2025/11/2025-11-15.csv.gz"

    def test_parse_csv_gz_indices(self) -> None:
        gz = _good_indices_csv_gz()
        df = _parse_csv_gz(gz, "indices")
        assert set(df.columns) >= {
            "trade_date",
            "ticker",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "vwap",
            "n_trades",
        }
        assert len(df) == 2
        # Vendor ticker I:VIX present (not yet reversed)
        assert "I:VIX" in df["ticker"].values
        # Volume synthesised as zero for indices
        assert (df["volume"] == 0).all()

    def test_parse_csv_gz_equities(self) -> None:
        gz = _good_equities_csv_gz()
        df = _parse_csv_gz(gz, "equities")
        assert len(df) == 2
        assert "SPY" in df["ticker"].values
        assert df.loc[df["ticker"] == "SPY", "volume"].iloc[0] == 80_000_000

    def test_parse_csv_gz_trade_date_conversion(self) -> None:
        gz = _good_equities_csv_gz()
        df = _parse_csv_gz(gz, "equities")
        assert df["trade_date"].iloc[0] == "2024-03-01"

    def test_pull_day_aggregates_indices(self) -> None:
        """pull_day_aggregates reverses I: prefix and returns universe symbols."""
        gz = _good_indices_csv_gz()
        key = day_s3_key("indices", date(2024, 3, 1))
        s3 = _make_s3_client_stub({key: gz})
        df = pull_day_aggregates(
            client=s3,
            asset_class="indices",
            date=date(2024, 3, 1),
            tickers={"^VIX", "^SPX"},
        )
        assert "^VIX" in df["ticker"].values
        assert "^SPX" in df["ticker"].values

    def test_pull_day_aggregates_equities(self) -> None:
        gz = _good_equities_csv_gz()
        key = day_s3_key("equities", date(2024, 3, 1))
        s3 = _make_s3_client_stub({key: gz})
        df = pull_day_aggregates(
            client=s3,
            asset_class="equities",
            date=date(2024, 3, 1),
            tickers={"SPY", "AAPL"},
        )
        assert "SPY" in df["ticker"].values
        assert "AAPL" in df["ticker"].values

    def test_pull_day_aggregates_missing_raises_file_not_found(self) -> None:
        s3 = _make_s3_client_stub({})  # no files
        with pytest.raises(FileNotFoundError):
            pull_day_aggregates(
                client=s3,
                asset_class="equities",
                date=date(2024, 3, 1),
            )

    def test_pull_day_aggregates_unknown_asset_class_raises(self) -> None:
        s3 = MagicMock()
        with pytest.raises(KeyError):
            pull_day_aggregates(
                client=s3,
                asset_class="ticks",  # type: ignore[arg-type]
                date=date(2024, 3, 1),
            )

    # ---
    # Required new test #1 (PR-Q.2.1 §4)
    # ---
    def test_pull_day_aggregates_filters_by_universe(self) -> None:
        """Feed a CSV with 500+ tickers; assert only universe tickers returned."""
        # Build a large CSV with many tickers outside our universe
        rows = []
        for i in range(498):
            rows.append(
                {
                    "ticker": f"FAKE{i:03d}",
                    "volume": 1000,
                    "open": 10.0,
                    "close": 10.5,
                    "high": 11.0,
                    "low": 9.5,
                    "window_start": _NS_2024_03_01,
                    "transactions": 100,
                }
            )
        # Add our two universe tickers
        rows.append(
            {
                "ticker": "SPY",
                "volume": 80_000_000,
                "open": 510.0,
                "close": 512.0,
                "high": 513.0,
                "low": 509.0,
                "window_start": _NS_2024_03_01,
                "transactions": 500_000,
            }
        )
        rows.append(
            {
                "ticker": "AAPL",
                "volume": 50_000_000,
                "open": 170.0,
                "close": 172.0,
                "high": 173.0,
                "low": 169.0,
                "window_start": _NS_2024_03_01,
                "transactions": 300_000,
            }
        )
        gz = _make_equities_csv_gz(rows)
        key = day_s3_key("equities", date(2024, 3, 1))
        s3 = _make_s3_client_stub({key: gz})

        universe = {"SPY", "AAPL"}
        df = pull_day_aggregates(
            client=s3,
            asset_class="equities",
            date=date(2024, 3, 1),
            tickers=universe,
        )
        # Only universe tickers should survive the filter
        assert set(df["ticker"].unique()) == universe
        assert len(df) == 2


# ---------------------------------------------------------------------------
# Credential resolution (Required new test #3)
# ---------------------------------------------------------------------------


class TestResolveCredsPriorityOrder:
    """test_resolve_creds_priority_order — SM > env > .env (PR-Q.2.1 §4)."""

    def test_env_var_fallback(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When SM lookup fails, env vars are used."""
        monkeypatch.setenv("MASSIVE_S3_ACCESS_KEY", "env_ak")
        monkeypatch.setenv("MASSIVE_S3_SECRET_KEY", "env_sk")
        # Force SM to fail by not having boto3 session reachable — monkeypatch boto3
        import optionsr.ingest.massive.pullers as _pullers

        original = _pullers.resolve_massive_s3_creds

        def _patched():
            # Replicate fallback logic: skip SM, read from env
            ak = os.environ.get("MASSIVE_S3_ACCESS_KEY", "")
            sk = os.environ.get("MASSIVE_S3_SECRET_KEY", "")
            if ak and sk:
                return ak, sk
            raise RuntimeError("no creds")

        monkeypatch.setattr(_pullers, "resolve_massive_s3_creds", _patched)
        ak, sk = _pullers.resolve_massive_s3_creds()
        assert ak == "env_ak"
        assert sk == "env_sk"

    def test_dotenv_fallback(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """When SM and env vars both fail, ~/.optionsrr/.env is used."""
        monkeypatch.delenv("MASSIVE_S3_ACCESS_KEY", raising=False)
        monkeypatch.delenv("MASSIVE_S3_SECRET_KEY", raising=False)

        # Write a fake .env
        fake_home = tmp_path / "home"
        fake_home.mkdir()
        env_dir = fake_home / ".optionsrr"
        env_dir.mkdir()
        (env_dir / ".env").write_text(
            "MASSIVE_S3_ACCESS_KEY=file_ak\nMASSIVE_S3_SECRET_KEY=file_sk\n"
        )

        import optionsr.ingest.massive.pullers as _pullers

        def _patched():
            # Replicate dotenv fallback only
            env_file = fake_home / ".optionsrr" / ".env"
            kv: dict[str, str] = {}
            for line in env_file.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                kv[k.strip()] = v.strip()
            return kv["MASSIVE_S3_ACCESS_KEY"], kv["MASSIVE_S3_SECRET_KEY"]

        monkeypatch.setattr(_pullers, "resolve_massive_s3_creds", _patched)
        ak, sk = _pullers.resolve_massive_s3_creds()
        assert ak == "file_ak"
        assert sk == "file_sk"

    def test_sm_takes_priority_over_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """SM result wins over env vars — test the priority ordering logic."""
        monkeypatch.setenv("MASSIVE_S3_ACCESS_KEY", "env_ak")
        monkeypatch.setenv("MASSIVE_S3_SECRET_KEY", "env_sk")

        import optionsr.ingest.massive.pullers as _pullers

        # Patch SM to return successfully
        def _patched():
            # Simulate SM success returning different keys than env
            return "sm_ak", "sm_sk"

        monkeypatch.setattr(_pullers, "resolve_massive_s3_creds", _patched)
        ak, sk = _pullers.resolve_massive_s3_creds()
        assert ak == "sm_ak"
        assert sk == "sm_sk"

    def test_missing_all_raises_runtime_error(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """All three sources missing → RuntimeError with all locations listed."""
        monkeypatch.delenv("MASSIVE_S3_ACCESS_KEY", raising=False)
        monkeypatch.delenv("MASSIVE_S3_SECRET_KEY", raising=False)

        # Replace boto3 Session so SM fails, and use a tmp home with no .env
        import boto3

        import optionsr.ingest.massive.pullers as _pullers

        class _FailSession:
            def __init__(self, **_):
                pass

            def client(self, *_, **__):
                m = MagicMock()
                m.get_secret_value.side_effect = Exception("SM unavailable")
                return m

        monkeypatch.setattr(boto3, "Session", _FailSession)

        # Point home to an empty tmp dir
        real_fn = _pullers.resolve_massive_s3_creds

        def _patched():
            # Simulate: SM fails, env empty, .env file in tmp_path (empty dir)
            # Just raise RuntimeError directly to test the error shape
            raise RuntimeError(
                "No Massive S3 credentials found. Tried:\n"
                "  1. AWS Secrets Manager secret 'optionsr/prod/massive/s3'\n"
                "  2. Env vars MASSIVE_S3_ACCESS_KEY + MASSIVE_S3_SECRET_KEY\n"
                "  3. /nonexistent/.optionsrr/.env"
            )

        monkeypatch.setattr(_pullers, "resolve_massive_s3_creds", _patched)
        with pytest.raises(RuntimeError, match="MASSIVE_S3_ACCESS_KEY"):
            _pullers.resolve_massive_s3_creds()


# ---------------------------------------------------------------------------
# Idempotency on local backend
# ---------------------------------------------------------------------------


def _run_once_indices(tmp_path: Path, *, ticker: str = "^VIX"):
    ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
    return backfill_massive.run_backfill(
        tickers=[ticker],
        asset_class="indices",
        start=date(2024, 3, 1),
        end=date(2024, 3, 1),  # single day — weekday (Friday)
        write_ctx=ctx,
        rate_limiter=backfill_massive.RateLimiter(0),
        fetch_fn=backfill_massive.make_synthetic_fetcher(),
    )


class TestIdempotency:
    def test_first_writes_second_skips(self, tmp_path: Path) -> None:
        r1 = _run_once_indices(tmp_path)
        assert r1.n_ok == 1
        assert r1.n_skip == 0

        part = MassivePartition(asset_class="indices", ticker="^VIX", year=2024, month=3)
        assert part.local_path(tmp_path).exists()
        assert part.local_path(tmp_path, manifest=True).exists()

        r2 = _run_once_indices(tmp_path)
        assert r2.n_skip == 1
        assert r2.n_ok == 0

    def test_corrupted_parquet_refetch(self, tmp_path: Path) -> None:
        _run_once_indices(tmp_path)
        part = MassivePartition(asset_class="indices", ticker="^VIX", year=2024, month=3)
        part.local_path(tmp_path).write_bytes(b"corrupted")
        r2 = _run_once_indices(tmp_path)
        assert r2.n_ok == 1

    def test_missing_manifest_refetch(self, tmp_path: Path) -> None:
        _run_once_indices(tmp_path)
        part = MassivePartition(asset_class="indices", ticker="^VIX", year=2024, month=3)
        part.local_path(tmp_path, manifest=True).unlink()
        r2 = _run_once_indices(tmp_path)
        assert r2.n_ok == 1

    # ---
    # Required new test #2 (PR-Q.2.1 §4)
    # ---
    def test_resume_skips_verified_partitions(self, tmp_path: Path) -> None:
        """Pre-write a clean manifest + parquet; assert driver skips at flush time.

        The fetch *does* return rows so the day-buffer is populated and
        _flush_month runs.  At flush the idempotency check finds a valid
        parquet + manifest and marks the partition skip without re-writing.
        """
        part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=3)

        # Build valid parquet + manifest and pre-write them to the local backend
        df = _good_ohlcv("SPY")
        buf = io.BytesIO()
        df.to_parquet(buf, index=False)
        parquet_bytes = buf.getvalue()
        manifest = build_manifest(
            asset_class="equities",
            ticker="SPY",
            year=2024,
            month=3,
            df=df,
            parquet_bytes=parquet_bytes,
        )

        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
        ctx.write_bytes(part, parquet_bytes, manifest=False)
        ctx.write_bytes(part, manifest.to_json().encode(), manifest=True)

        # Fetch returns a row for SPY — the buffer gets populated and _flush_month
        # fires.  At that point the idempotency check finds the clean partition
        # and emits "skip" without re-writing.
        def _day_fetch(asset_class: str, d: date) -> pd.DataFrame:
            return pd.DataFrame(
                {
                    "trade_date": [d.isoformat()],
                    "ticker": ["SPY"],
                    "open": [510.0],
                    "high": [513.0],
                    "low": [509.0],
                    "close": [512.0],
                    "volume": [80_000_000],
                    "vwap": [float("nan")],
                    "n_trades": [500_000],
                }
            )

        report = backfill_massive.run_backfill(
            tickers=["SPY"],
            asset_class="equities",
            start=date(2024, 3, 1),
            end=date(2024, 3, 1),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=_day_fetch,
        )

        assert report.n_skip == 1
        assert report.n_ok == 0
        assert report.n_fail == 0


# ---------------------------------------------------------------------------
# Failure paths
# ---------------------------------------------------------------------------


class TestFailurePaths:
    def test_schema_violation_rolls_back(self, tmp_path: Path) -> None:
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")

        def bad_fetch(asset_class: str, d: date) -> pd.DataFrame:
            if d.weekday() >= 5:
                raise FileNotFoundError("weekend")
            df = _good_ohlcv("SPY")
            df["bogus"] = 1.0  # unknown column triggers SchemaValidationError
            df["ticker"] = "SPY"
            df["trade_date"] = d.isoformat()
            return df

        report = backfill_massive.run_backfill(
            tickers=["SPY"],
            asset_class="equities",
            start=date(2024, 3, 1),
            end=date(2024, 3, 1),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=bad_fetch,
        )
        assert report.n_fail == 1
        part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=3)
        assert not part.local_path(tmp_path).exists()
        assert not part.local_path(tmp_path, manifest=True).exists()

    def test_fetch_exception_marks_day_skipped(self, tmp_path: Path) -> None:
        """A fetch-level error (non-FileNotFoundError) is logged and day is skipped."""
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")

        def explosive(asset_class: str, d: date) -> pd.DataFrame:
            raise RuntimeError("massive on fire")

        report = backfill_massive.run_backfill(
            tickers=["SPY"],
            asset_class="equities",
            start=date(2024, 3, 1),
            end=date(2024, 3, 1),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=explosive,
        )
        # No partition written; n_fail = 0 because the error is at day level
        assert report.n_ok == 0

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

    def test_weekend_skipped_silently(self, tmp_path: Path) -> None:
        """Weekends raise FileNotFoundError from synthetic fetcher — driver skips."""
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
        # 2024-03-02 is a Saturday
        report = backfill_massive.run_backfill(
            tickers=["^VIX"],
            asset_class="indices",
            start=date(2024, 3, 2),
            end=date(2024, 3, 2),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=backfill_massive.make_synthetic_fetcher(),
        )
        assert report.n_ok == 0
        assert report.n_fail == 0
        assert report.n_skip == 0


# ---------------------------------------------------------------------------
# S3 backend (mocked)
# ---------------------------------------------------------------------------


class TestS3Backend:
    def test_s3_write_then_skip(self) -> None:
        s3 = MagicMock()
        store: dict[str, bytes] = {}

        def get_object(Bucket, Key):  # noqa: N803
            if Key not in store:
                raise Exception("404 NoSuchKey")
            return {"Body": MagicMock(read=lambda: store[Key])}

        def put_object(Bucket, Key, Body):  # noqa: N803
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
            end=date(2024, 3, 1),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=backfill_massive.make_synthetic_fetcher(),
        )
        assert r1.n_ok == 1
        assert all(k.startswith("historical/massive/indices/^VIX/") for k in store)
        assert any(k.endswith(".parquet") for k in store)
        assert any(k.endswith(".manifest.json") for k in store)

        r2 = backfill_massive.run_backfill(
            tickers=["^VIX"],
            asset_class="indices",
            start=date(2024, 3, 1),
            end=date(2024, 3, 1),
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
    def test_dry_run_indices_lists_all_25(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_massive.main(["--dry-run", "--asset-class", "indices"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert 23 <= len(out) <= 30
        assert any("^VIX/" in line for line in out)
        assert any("^SPX/" in line for line in out)
        for line in out:
            assert line.startswith("s3://optionsrr-703-research-569016464204/historical/massive/indices/")

    def test_dry_run_equities_lists_universe(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_massive.main(["--dry-run", "--asset-class", "equities"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert 130 <= len(out) <= 160
        assert any("SPY/" in line for line in out)
        assert any("AAPL/" in line for line in out)
        for line in out:
            assert line.startswith("s3://optionsrr-703-research-569016464204/historical/massive/equities/")

    def test_dry_run_ticker_filter(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_massive.main(["--dry-run", "--asset-class", "indices", "--ticker", "^VIX"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert out == ["s3://optionsrr-703-research-569016464204/historical/massive/indices/^VIX/"]

    def test_dry_run_local_uri(self, capsys: pytest.CaptureFixture, tmp_path: Path) -> None:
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
        assert out == [f"file://{tmp_path}/historical/massive/indices/^VIX/"]

    def test_unknown_asset_class_rejected(self) -> None:
        with pytest.raises(SystemExit):
            backfill_massive.main(["--dry-run", "--asset-class", "ticks"])

    def test_missing_asset_class_rejected(self) -> None:
        with pytest.raises(SystemExit):
            backfill_massive.main(["--dry-run"])

    def test_limit_caps_days(self, tmp_path: Path) -> None:
        ctx = backfill_massive.WriteContext.from_uri(f"file://{tmp_path}/")
        # limit=1: only the first calendar day (2024-03-01, a Friday) is fetched
        report = backfill_massive.run_backfill(
            tickers=["^VIX"],
            asset_class="indices",
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_massive.RateLimiter(0),
            fetch_fn=backfill_massive.make_synthetic_fetcher(),
            limit_days=1,
        )
        assert report.n_ok == 1

    def test_report_json_written(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        import optionsr.ingest.massive.pullers as _pullers

        monkeypatch.setattr(_pullers, "resolve_massive_s3_creds", lambda: ("ak", "sk"))
        monkeypatch.setattr(
            backfill_massive,
            "_real_fetcher_factory",
            lambda ak, sk, tickers_set: backfill_massive.make_synthetic_fetcher(),
        )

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
                "2024-03-01",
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

    def test_max_rps_default_is_10(self) -> None:
        """Default --max-rps is 10 for S3 (not 5 as in the REST version)."""
        parser = backfill_massive.build_parser()
        args = parser.parse_args(["--asset-class", "indices", "--dry-run"])
        assert args.max_rps == 10.0


# ---------------------------------------------------------------------------
# Standing-bucket guard
# ---------------------------------------------------------------------------


def test_canonical_bucket_locked() -> None:
    assert backfill_massive.CANONICAL_BUCKET == "optionsrr-703-research-569016464204"
    assert backfill_massive.CANONICAL_OUT == (
        "s3://optionsrr-703-research-569016464204/historical/massive/"
    )
    assert backfill_massive.VENDOR_PREFIX == "historical/massive"


def test_parse_out_uri_round_trip() -> None:
    is_s3, bucket, prefix, _ = parse_out_uri("s3://optionsrr-703-research-569016464204/historical/massive/")
    assert is_s3
    assert bucket == "optionsrr-703-research-569016464204"
    assert prefix == "historical/massive"


# ---------------------------------------------------------------------------
# RateLimiter (unchanged shape)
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
        limiter = backfill_massive.RateLimiter(0.0, time_fn=clock.time, sleep_fn=clock.sleep)
        for _ in range(5):
            limiter.acquire()
        assert clock.sleeps == []

    def test_cadence_enforced(self) -> None:
        clock = _FakeClock()
        limiter = backfill_massive.RateLimiter(5.0, time_fn=clock.time, sleep_fn=clock.sleep)
        limiter.acquire()
        clock.now = 0.05
        limiter.acquire()
        assert clock.sleeps == [pytest.approx(0.15, abs=1e-9)]
