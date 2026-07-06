"""Tests for scripts/backfill_orats.py + optionsr.ingest.orats (PR-Q.1).

Covers (LOCK-009 v2 / LOCK-012):
  - universe_v2.yaml loader (tier flattening, dedup, indices block)
  - SourceSchema registry: 11 raw + 2 derived = 13 total
  - validate_dataframe: missing / unknown / sparse / PK-uniqueness paths
  - MonthPartition: S3 key + local-path layout
  - iter_months: range helper edge cases
  - Manifest: build, serialise, round-trip, sha matching
  - WriteContext (local fs + mocked S3): read/write/head/delete
  - Idempotency: a 2nd run skips when manifest + parquet match
  - Derived sources never trigger writes (status="stub")
  - CLI: --dry-run enumerates 13 prefixes per ticker; --limit caps
    months; CANONICAL_BUCKET guard

No live AWS, no live ORATS, no httpx.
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
SCRIPT = REPO_ROOT / "scripts" / "backfill_orats.py"
UNIVERSE_V2 = REPO_ROOT / "config" / "universe_v2.yaml"


def _load_backfill_orats():
    spec = importlib.util.spec_from_file_location("backfill_orats", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["backfill_orats"] = mod
    spec.loader.exec_module(mod)
    return mod


backfill_orats = _load_backfill_orats()

from optionsr.ingest.orats import (  # noqa: E402
    ALL_SOURCES,
    DERIVED_SOURCES,
    RAW_SOURCES,
    get_schema,
    validate_dataframe,
)
from optionsr.ingest.orats.manifest import (  # noqa: E402
    Manifest,
    build_manifest,
    parquet_sha256,
    row_key_hash,
    verify_manifest_matches_bytes,
)
from optionsr.ingest.orats.paths import (  # noqa: E402
    CANONICAL_BUCKET,
    CANONICAL_OUT,
    MonthPartition,
    iter_months,
    parse_out_uri,
    source_prefix,
)
from optionsr.ingest.orats.schemas import SchemaValidationError  # noqa: E402
from optionsr.ingest.orats.universe import load_indices, load_universe  # noqa: E402

# ---------------------------------------------------------------------------
# Source registry
# ---------------------------------------------------------------------------


class TestSourceRegistry:
    def test_raw_count_is_11(self) -> None:
        assert len(RAW_SOURCES) == 11

    def test_derived_count_is_2(self) -> None:
        assert set(DERIVED_SOURCES) == {"gex_real", "vix_slope"}

    def test_total_is_13(self) -> None:
        assert len(ALL_SOURCES) == 13

    def test_derived_sources_marked(self) -> None:
        for src in DERIVED_SOURCES:
            assert get_schema(src).derived is True

    def test_raw_sources_not_derived(self) -> None:
        for src in RAW_SOURCES:
            assert get_schema(src).derived is False

    def test_sparse_sources_are_divs_earnings_splits(self) -> None:
        sparse = {s for s in ALL_SOURCES if get_schema(s).sparse}
        assert sparse == {"divs", "earnings", "splits"}


# ---------------------------------------------------------------------------
# Universe loader
# ---------------------------------------------------------------------------


class TestUniverseLoader:
    def test_loads_canonical_yaml(self) -> None:
        tickers = load_universe(UNIVERSE_V2)
        assert "SPY" in tickers
        assert "QQQ" in tickers
        assert "AAPL" in tickers
        # No duplicates after flattening
        assert len(tickers) == len(set(tickers))
        # Reasonable size for LOCK-009 v2 (~143)
        assert 130 <= len(tickers) <= 160

    def test_indices_block(self) -> None:
        indices = load_indices(UNIVERSE_V2)
        assert "^SPX" in indices
        assert "^VIX" in indices
        assert 20 <= len(indices) <= 35

    def test_missing_file_raises(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            load_universe(tmp_path / "nope.yaml")

    def test_malformed_yaml_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.yaml"
        bad.write_text("not_a_mapping_top_level\n")
        with pytest.raises(ValueError, match="mapping"):
            load_universe(bad)

    def test_empty_tiers_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.yaml"
        bad.write_text("tiers: {}\n")
        with pytest.raises(ValueError, match="zero tickers"):
            load_universe(bad)


# ---------------------------------------------------------------------------
# validate_dataframe
# ---------------------------------------------------------------------------


def _good_cores_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trade_date": ["2023-01-03", "2023-01-04"],
            "ticker": ["SPY", "SPY"],
            "atm_iv_30d": [21.5, 22.0],
            "atm_iv_60d": [22.0, 22.5],
            "atm_iv_90d": [22.5, 22.8],
            "iv_pctile_1y": [55.0, 57.0],
            "skew_30d": [-0.05, -0.06],
        }
    )


class TestValidateDataframe:
    def test_good_passes(self) -> None:
        validate_dataframe(_good_cores_df(), "cores")

    def test_missing_column_raises(self) -> None:
        df = _good_cores_df().drop(columns=["atm_iv_30d"])
        with pytest.raises(SchemaValidationError, match="atm_iv_30d"):
            validate_dataframe(df, "cores")

    def test_unknown_column_raises(self) -> None:
        df = _good_cores_df()
        df["surprise_field"] = 1.0
        with pytest.raises(SchemaValidationError, match="surprise_field"):
            validate_dataframe(df, "cores")

    def test_all_nan_column_raises(self) -> None:
        df = _good_cores_df()
        df["atm_iv_30d"] = float("nan")
        with pytest.raises(SchemaValidationError, match="100% NaN"):
            validate_dataframe(df, "cores")

    def test_empty_non_sparse_raises(self) -> None:
        empty = pd.DataFrame(columns=list(get_schema("cores").dtype_map.keys()))
        with pytest.raises(SchemaValidationError, match="empty"):
            validate_dataframe(empty, "cores")

    def test_empty_sparse_accepted(self) -> None:
        # Sparse sources may legitimately yield zero rows for a month.
        empty_divs = pd.DataFrame(columns=list(get_schema("divs").required_columns))
        validate_dataframe(empty_divs, "divs")

    def test_pk_uniqueness_violation_raises(self) -> None:
        df = _good_cores_df()
        df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
        with pytest.raises(SchemaValidationError, match="primary-key"):
            validate_dataframe(df, "cores")

    def test_derived_source_rejected(self) -> None:
        df = pd.DataFrame(
            {
                "trade_date": ["2023-01-03"],
                "ticker": ["SPY"],
                "vix_slope": [0.11],
            }
        )
        with pytest.raises(SchemaValidationError, match="derived"):
            validate_dataframe(df, "vix_slope")


# ---------------------------------------------------------------------------
# Path layout + month iteration
# ---------------------------------------------------------------------------


class TestPaths:
    def test_s3_key_partition(self) -> None:
        part = MonthPartition(ticker="SPY", source="strikes", year=2024, month=3)
        key = part.s3_key("historical")
        assert key == ("historical/SPY/strikes/yyyy=2024/mm=03/SPY_strikes_2024-03.parquet")

    def test_manifest_key(self) -> None:
        part = MonthPartition(ticker="AAPL", source="cores", year=2023, month=12)
        mkey = part.s3_key("historical", manifest=True)
        assert mkey.endswith("AAPL_cores_2023-12.manifest.json")

    def test_local_path_mirrors_s3(self, tmp_path: Path) -> None:
        part = MonthPartition(ticker="QQQ", source="ivrank", year=2025, month=1)
        local = part.local_path(tmp_path)
        assert local == (
            tmp_path
            / "historical"
            / "QQQ"
            / "ivrank"
            / "yyyy=2025"
            / "mm=01"
            / "QQQ_ivrank_2025-01.parquet"
        )

    def test_canonical_bucket_locked_to_lock012(self) -> None:
        assert CANONICAL_BUCKET == "optionsrr-703-research-569016464204"
        assert CANONICAL_OUT == "s3://optionsrr-703-research-569016464204/historical/"

    def test_source_prefix(self) -> None:
        assert (
            source_prefix("s3://b/historical", "SPY", "strikes") == "s3://b/historical/SPY/strikes/"
        )

    def test_parse_out_uri_s3(self) -> None:
        is_s3, bucket, prefix, local = parse_out_uri("s3://b/historical/")
        assert is_s3
        assert bucket == "b"
        assert prefix == "historical"
        assert local is None

    def test_parse_out_uri_file(self) -> None:
        is_s3, bucket, prefix, local = parse_out_uri("file:///tmp/x/")
        assert not is_s3
        assert local == Path("/tmp/x/")


class TestIterMonths:
    def test_single_month(self) -> None:
        months = iter_months(date(2024, 3, 1), date(2024, 3, 31))
        assert months == [(2024, 3)]

    def test_spans_year_boundary(self) -> None:
        months = iter_months(date(2023, 11, 15), date(2024, 2, 5))
        assert months == [(2023, 11), (2023, 12), (2024, 1), (2024, 2)]

    def test_end_before_start_is_empty(self) -> None:
        assert iter_months(date(2024, 3, 5), date(2024, 1, 1)) == []


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


class TestManifest:
    def test_build_and_roundtrip(self) -> None:
        df = _good_cores_df()
        parquet_bytes = b"fake-parquet-bytes"
        m = build_manifest(
            source="cores",
            ticker="SPY",
            year=2024,
            month=3,
            df=df,
            parquet_bytes=parquet_bytes,
        )
        assert m.source == "cores"
        assert m.ticker == "SPY"
        assert m.n_rows == 2
        assert m.parquet_sha256 == parquet_sha256(parquet_bytes)

        roundtrip = Manifest.from_json(m.to_json())
        assert roundtrip == m

    def test_verify_matches_bytes(self) -> None:
        df = _good_cores_df()
        body = b"abc"
        m = build_manifest(
            source="cores", ticker="SPY", year=2024, month=3, df=df, parquet_bytes=body
        )
        assert verify_manifest_matches_bytes(m, body) is True
        assert verify_manifest_matches_bytes(m, b"xyz") is False

    def test_row_key_hash_order_invariant(self) -> None:
        df1 = _good_cores_df()
        df2 = df1.iloc[::-1].reset_index(drop=True)
        assert row_key_hash(df1, "cores") == row_key_hash(df2, "cores")

    def test_row_key_hash_changes_on_pk_change(self) -> None:
        df = _good_cores_df()
        before = row_key_hash(df, "cores")
        df2 = df.copy()
        df2.loc[0, "ticker"] = "QQQ"
        assert row_key_hash(df2, "cores") != before

    def test_empty_sparse_hash_deterministic(self) -> None:
        empty = pd.DataFrame(columns=list(get_schema("divs").required_columns))
        h = row_key_hash(empty, "divs")
        assert isinstance(h, str)
        assert len(h) == 64


# ---------------------------------------------------------------------------
# WriteContext + idempotency (local backend)
# ---------------------------------------------------------------------------


def _run_once(tmp_path: Path, *, ticker: str = "SPY", source: str = "cores"):
    """Helper: run one (ticker, source) backfill against tmp_path."""
    ctx = backfill_orats.WriteContext.from_uri(f"file://{tmp_path}/")
    report = backfill_orats.run_backfill(
        tickers=[ticker],
        sources=[source],
        start=date(2024, 3, 1),
        end=date(2024, 3, 31),
        write_ctx=ctx,
        rate_limiter=backfill_orats.RateLimiter(0),
        fetch_fn=backfill_orats.make_synthetic_fetcher(),
        limit_days=None,
    )
    return report


class TestIdempotency:
    def test_first_run_writes_then_skips(self, tmp_path: Path) -> None:
        r1 = _run_once(tmp_path)
        assert r1.n_ok == 1
        assert r1.n_skip == 0
        assert r1.n_fail == 0

        part = MonthPartition(ticker="SPY", source="cores", year=2024, month=3)
        parquet = part.local_path(tmp_path)
        manifest = part.local_path(tmp_path, manifest=True)
        assert parquet.exists()
        assert manifest.exists()

        # Second run must skip — both files exist and manifest sha matches.
        r2 = _run_once(tmp_path)
        assert r2.n_skip == 1
        assert r2.n_ok == 0

    def test_corrupted_parquet_triggers_refetch(self, tmp_path: Path) -> None:
        _run_once(tmp_path)
        part = MonthPartition(ticker="SPY", source="cores", year=2024, month=3)
        parquet = part.local_path(tmp_path)
        parquet.write_bytes(b"corrupted-but-named-parquet")

        r2 = _run_once(tmp_path)
        # sha mismatch -> re-fetch -> overwrite -> ok
        assert r2.n_ok == 1
        assert r2.n_skip == 0

    def test_missing_manifest_triggers_refetch(self, tmp_path: Path) -> None:
        _run_once(tmp_path)
        part = MonthPartition(ticker="SPY", source="cores", year=2024, month=3)
        part.local_path(tmp_path, manifest=True).unlink()

        r2 = _run_once(tmp_path)
        assert r2.n_ok == 1


# ---------------------------------------------------------------------------
# Derived sources never written
# ---------------------------------------------------------------------------


class TestDerivedStubs:
    def test_gex_real_status_stub_not_written(self, tmp_path: Path) -> None:
        ctx = backfill_orats.WriteContext.from_uri(f"file://{tmp_path}/")
        called: list[str] = []

        def boom(*args, **kwargs):
            called.append("x")
            raise AssertionError("derived source must not invoke fetcher")

        report = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["gex_real"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=boom,
        )
        assert called == []
        assert report.n_stub == 1
        assert report.n_ok == 0
        # No parquet for derived source on disk.
        part = MonthPartition(ticker="SPY", source="gex_real", year=2024, month=3)
        assert not part.local_path(tmp_path).exists()
        assert not part.local_path(tmp_path, manifest=True).exists()

    def test_vix_slope_status_stub(self, tmp_path: Path) -> None:
        ctx = backfill_orats.WriteContext.from_uri(f"file://{tmp_path}/")
        report = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["vix_slope"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=lambda *a, **k: pytest.fail("must not call"),
        )
        assert report.n_stub == 1


# ---------------------------------------------------------------------------
# Failure paths
# ---------------------------------------------------------------------------


class TestFailurePaths:
    def test_schema_violation_marks_failed_and_rolls_back(self, tmp_path: Path) -> None:
        ctx = backfill_orats.WriteContext.from_uri(f"file://{tmp_path}/")

        def bad_fetch(source, ticker, year, month):
            # Returns frame with an unknown column -> schema gate fails.
            df = _good_cores_df()
            df["bogus"] = 1.0
            return df

        report = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["cores"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=bad_fetch,
        )
        assert report.n_fail == 1
        # Nothing committed to disk.
        part = MonthPartition(ticker="SPY", source="cores", year=2024, month=3)
        assert not part.local_path(tmp_path).exists()
        assert not part.local_path(tmp_path, manifest=True).exists()

    def test_fetch_exception_marks_failed(self, tmp_path: Path) -> None:
        ctx = backfill_orats.WriteContext.from_uri(f"file://{tmp_path}/")

        def explosive(source, ticker, year, month):
            raise RuntimeError("ORATS API on fire")

        report = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["cores"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=explosive,
        )
        assert report.n_fail == 1
        assert "on fire" in (report.results[0].error or "")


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

        def head_object(Bucket, Key):  # noqa: N803  (boto3 API kwargs)
            if Key not in store:
                raise Exception("404 NoSuchKey")
            return {"ContentLength": len(store[Key])}

        s3.get_object.side_effect = get_object
        s3.put_object.side_effect = put_object
        s3.head_object.side_effect = head_object

        ctx = backfill_orats.WriteContext(
            is_s3=True,
            bucket=CANONICAL_BUCKET,
            prefix_base="historical",
            local_base=None,
            s3_client=s3,
        )

        r1 = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["cores"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=backfill_orats.make_synthetic_fetcher(),
        )
        assert r1.n_ok == 1
        # parquet + manifest both stored
        assert any(k.endswith(".parquet") for k in store)
        assert any(k.endswith(".manifest.json") for k in store)

        # Second pass — manifest sha verifies, must skip.
        r2 = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["cores"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=backfill_orats.make_synthetic_fetcher(),
        )
        assert r2.n_skip == 1
        assert r2.n_ok == 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class TestCli:
    def test_dry_run_ticker_lists_13_prefixes(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_orats.main(["--dry-run", "--ticker", "SPY"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert len(out) == 13
        # All 13 sources represented exactly once
        for source in ALL_SOURCES:
            assert any(line.endswith(f"/SPY/{source}/") for line in out), source

    def test_dry_run_filter_source(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_orats.main(["--dry-run", "--ticker", "SPY", "--source", "strikes"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert out == ["s3://optionsrr-703-research-569016464204/historical/SPY/strikes/"]

    def test_dry_run_full_universe(self, capsys: pytest.CaptureFixture) -> None:
        rc = backfill_orats.main(["--dry-run"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        # 11 raw + 2 derived = 13 prefixes per ticker
        assert len(out) % 13 == 0
        n_tickers = len(out) // 13
        # LOCK-009 v2 says ~143; allow drift +/- 15
        assert 128 <= n_tickers <= 158

    def test_unknown_source_rejected(self) -> None:
        with pytest.raises(SystemExit, match="unknown source"):
            backfill_orats.main(["--dry-run", "--source", "not-a-source"])

    def test_dry_run_local_uri(self, capsys: pytest.CaptureFixture, tmp_path: Path) -> None:
        rc = backfill_orats.main(["--dry-run", "--ticker", "SPY", "--out", f"file://{tmp_path}/"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert all(line.startswith(f"file://{tmp_path}/historical/SPY/") for line in out)

    def test_limit_caps_months(self, tmp_path: Path) -> None:
        # 12-month range, --limit 1 should land 1 month per (ticker, source).
        # We exercise run_backfill directly because the CLI path resolves an
        # ORATS token (unavailable in CI); token-injection coverage lives in
        # test_report_json_written which monkeypatches resolve_orats_token.
        ctx = backfill_orats.WriteContext.from_uri(f"file://{tmp_path}/")
        report = backfill_orats.run_backfill(
            tickers=["SPY"],
            sources=["cores"],
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
            write_ctx=ctx,
            rate_limiter=backfill_orats.RateLimiter(0),
            fetch_fn=backfill_orats.make_synthetic_fetcher(),
            limit_days=1,
        )
        assert report.n_ok == 1  # one month landed, not twelve

    def test_report_json_written(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        # Patch the real fetcher to the synthetic one so the CLI path
        # never tries to resolve ORATS creds.
        monkeypatch.setattr(
            backfill_orats,
            "_real_fetcher_factory",
            lambda token, **kw: backfill_orats.make_synthetic_fetcher(),
        )
        # Patch token resolution so the import succeeds even without creds.
        import optionsr.data.historical._orats_base as base

        monkeypatch.setattr(base, "resolve_orats_token", lambda: "fake-token")

        report_path = tmp_path / "report.json"
        rc = backfill_orats.main(
            [
                "--ticker",
                "SPY",
                "--source",
                "cores,gex_real",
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
        # 1 ticker x 1 raw source = 1 ok ; 1 derived = 1 stub
        assert report["n_ok"] == 1
        assert report["n_stub"] == 1
        assert report["n_fail"] == 0

    def test_tier_filter_restricts_universe(self, capsys: pytest.CaptureFixture) -> None:
        # tier_1_broad_etfs = SPY, QQQ, IWM, DIA (4 tickers per universe_v2.yaml).
        rc = backfill_orats.main(["--dry-run", "--tier", "tier_1_broad_etfs", "--source", "cores"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        # 4 tickers x 1 source = 4 prefixes
        assert len(out) == 4
        tickers_in_out = {line.split("/")[4] for line in out}
        assert tickers_in_out == {"SPY", "QQQ", "IWM", "DIA"}

    def test_tier_filter_multi_tier_union(self, capsys: pytest.CaptureFixture) -> None:
        # tier_1 = 4, tier_2 = 11 → union = 15 tickers x 1 source = 15 prefixes
        rc = backfill_orats.main(
            [
                "--dry-run",
                "--tier",
                "tier_1_broad_etfs",
                "--tier",
                "tier_2_spdr_sectors",
                "--source",
                "cores",
            ]
        )
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert len(out) == 15

    def test_tier_filter_then_ticker_filter(self, capsys: pytest.CaptureFixture) -> None:
        # --tier tier_1 narrows to {SPY,QQQ,IWM,DIA}; --ticker SPY narrows further to 1
        rc = backfill_orats.main(
            [
                "--dry-run",
                "--tier",
                "tier_1_broad_etfs",
                "--ticker",
                "SPY",
                "--source",
                "cores",
            ]
        )
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        assert len(out) == 1
        assert "SPY" in out[0]

    def test_no_tier_uses_full_universe(self, capsys: pytest.CaptureFixture) -> None:
        # Without --tier, all tiers are used (regression guard)
        rc = backfill_orats.main(["--dry-run", "--source", "cores"])
        assert rc == 0
        out = capsys.readouterr().out.strip().splitlines()
        # Full universe is ~143 tickers; allow drift +/- 15
        assert 128 <= len(out) <= 158


# ---------------------------------------------------------------------------
# Standing-bucket guard
# ---------------------------------------------------------------------------


def test_canonical_bucket_locked() -> None:
    """Hard guard: a typo can never silently retarget the LOCK-012 bucket."""
    assert backfill_orats.CANONICAL_BUCKET == "optionsrr-703-research-569016464204"
    assert backfill_orats.CANONICAL_OUT == "s3://optionsrr-703-research-569016464204/historical/"


# ---------------------------------------------------------------------------
# RateLimiter (preserved from v1 — synthetic-clock cadence)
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
        limiter = backfill_orats.RateLimiter(0.0, time_fn=clock.time, sleep_fn=clock.sleep)
        for _ in range(5):
            limiter.acquire()
        assert clock.sleeps == []

    def test_cadence_enforced(self) -> None:
        clock = _FakeClock()
        limiter = backfill_orats.RateLimiter(5.0, time_fn=clock.time, sleep_fn=clock.sleep)
        limiter.acquire()
        clock.now = 0.05
        limiter.acquire()
        assert clock.sleeps == [pytest.approx(0.15, abs=1e-9)]
