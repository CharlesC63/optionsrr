"""Tests for src/optionsr/data/historical/cli.py.

No live API calls.  All vendor fetches are mocked.

Covers:
  - argparse: --help, backfill, verify subcommand parsing.
  - build_parser: required args, defaults, choices.
  - build_parser: new orats_gex_proxy and orats_darkpool_proxy sources accepted.
  - build_parser: new orats_gex_real and vix_slope sources accepted.
  - cmd_verify: local file:// prefix with synthetic parquet files.
  - cmd_verify: missing file returns exit code 1.
  - cmd_verify: schema mismatch returns exit code 1.
  - cmd_verify: new sources detected as missing when absent.
  - cmd_backfill: dispatches to correct fetch functions.
  - cmd_backfill: dispatches to orats_gex_proxy and orats_darkpool_proxy.
  - cmd_backfill: dispatches to orats_gex_real and vix_slope.
  - cmd_backfill: default --source (omitted) uses orats,orats_gex_real,vix_slope only.
  - cmd_verify: default --source (omitted) checks orats,orats_gex_real,vix_slope.
  - Deprecated sources emit DeprecationWarning and stderr line.
  - main(): exit code propagation.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Helpers: synthetic parquet writers
# ---------------------------------------------------------------------------


def _write_orats_parquet(path: Path, rows: int = 5) -> None:
    # PR-P.0.8: orats schema now includes 'close' (from /hist/dailies) as a
    # required column.  EXPECTED_COLUMNS["orats"] was updated to include it.
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "close": [380.0 + i for i in range(rows)],
            "iv_pctile1y": [0.7] * rows,
            "iv90d": [0.23] * rows,
            "iv30d": [0.21] * rows,
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _write_gex_parquet(path: Path, rows: int = 5) -> None:
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "net_gex": [1.5e7] * rows,
            "gex_sign": [1.0] * rows,
            "flip_strike": [380.0] * rows,
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _write_dp_parquet(path: Path, rows: int = 5) -> None:
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "dp_volume": [15000.0] * rows,
            "dp_buy_volume": [10000.0] * rows,
            "dp_sell_volume": [5000.0] * rows,
            "dp_imbalance": [0.33] * rows,
            "dp_print_count": [50] * rows,
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _write_orats_gex_proxy_parquet(path: Path, rows: int = 5) -> None:
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "gex_total": [-285_000.0] * rows,
            "gex_call": [475_000.0] * rows,
            "gex_put": [-760_000.0] * rows,
            "spot_gamma_strike": [380.0] * rows,
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _write_orats_darkpool_proxy_parquet(path: Path, rows: int = 5) -> None:
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "block_flow_score": [698.0] * rows,
            "block_call_score": [698.0] * rows,
            "block_put_score": [0.0] * rows,
            "n_unusual_strikes": pd.array([1] * rows, dtype="Int64"),
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


# ---------------------------------------------------------------------------
# argparse
# ---------------------------------------------------------------------------


class TestBuildParser:
    def test_backfill_required_args(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            ["backfill", "SPY", "VIX", "--start", "2010-01-01", "--end", "2023-12-31"]
        )
        assert args.command == "backfill"
        assert args.tickers == ["SPY", "VIX"]
        assert args.start == "2010-01-01"
        assert args.end == "2023-12-31"
        assert args.out == "s3://optionsrr-703-research-569016464204/historical/"
        assert args.source is None  # defaults to all

    def test_backfill_source_filter(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "orats",
            ]
        )
        assert args.source == ["orats"]

    def test_backfill_multiple_sources(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "orats",
                "--source",
                "uw_gex",
            ]
        )
        assert set(args.source) == {"orats", "uw_gex"}

    def test_verify_defaults(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(["verify", "s3://optionsrr-703-research-569016464204/historical/"])
        assert args.command == "verify"
        assert args.s3_prefix == "s3://optionsrr-703-research-569016464204/historical/"
        assert args.start == "2010-01-01"
        assert args.end == "2023-12-31"
        assert args.tickers is None  # defaults to SPY VIX inside cmd_verify

    def test_invalid_source_rejected(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(
                [
                    "backfill",
                    "SPY",
                    "--start",
                    "2023-01-01",
                    "--end",
                    "2023-01-31",
                    "--source",
                    "polygon",
                ]  # disallowed vendor
            )

    def test_missing_start_raises(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["backfill", "SPY", "--end", "2023-12-31"])

    def test_orats_gex_proxy_source_accepted(self):
        """orats_gex_proxy is a valid --source choice."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "orats_gex_proxy",
            ]
        )
        assert args.source == ["orats_gex_proxy"]

    def test_orats_darkpool_proxy_source_accepted(self):
        """orats_darkpool_proxy is a valid --source choice."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "orats_darkpool_proxy",
            ]
        )
        assert args.source == ["orats_darkpool_proxy"]

    def test_orats_proxy_sources_with_orats_cores(self):
        """All three ORATS sources can be combined."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2010-01-01",
                "--end",
                "2023-12-31",
                "--source",
                "orats",
                "--source",
                "orats_gex_proxy",
                "--source",
                "orats_darkpool_proxy",
            ]
        )
        assert set(args.source) == {"orats", "orats_gex_proxy", "orats_darkpool_proxy"}


# ---------------------------------------------------------------------------
# cmd_verify — local file:// prefix
# ---------------------------------------------------------------------------


class TestCmdVerifyLocal:
    def _setup_all_files(self, base: Path, ticker: str, start: str, end: str) -> None:
        """Write the three active default source parquet files for one ticker.

        PR-P.0.7: default sources are orats, orats_gex_real, vix_slope.
        Legacy files (uw_gex, uw_darkpool, orats_gex_proxy, orats_darkpool_proxy)
        are no longer in the default set and are not written here.
        """
        hist = base / "historical" / ticker
        _write_orats_parquet(hist / f"orats_cores_summaries_{start}_{end}.parquet")
        _write_orats_gex_real_parquet(hist / f"orats_gex_real_{start}_{end}.parquet")
        _write_vix_slope_parquet(hist / f"vix_slope_{start}_{end}.parquet")

    def test_all_present_returns_0(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        for ticker in ("SPY", "VIX"):
            self._setup_all_files(tmp_path, ticker, start, end)

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "VIX",
                "--start",
                start,
                "--end",
                end,
            ]
        )
        assert rc == 0

    def test_missing_file_returns_1(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        # Only write orats for SPY; leave the rest missing
        hist = tmp_path / "historical" / "SPY"
        _write_orats_parquet(hist / f"orats_cores_summaries_{start}_{end}.parquet")

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
            ]
        )
        assert rc == 1

    def test_schema_mismatch_returns_1(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        hist = tmp_path / "historical" / "SPY"

        # Write orats parquet with a WRONG column name
        bad_df = pd.DataFrame(
            {
                "trade_date": ["2023-01-03"],
                "ticker": ["SPY"],
                "wrong_col": [0.72],  # should be iv_pctile1y
                "iv90d": [0.23],
                "iv30d": [0.21],
            }
        )
        path = hist / f"orats_cores_summaries_{start}_{end}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        bad_df.to_parquet(path, index=False)

        # orats_gex_real and vix_slope intentionally absent — default verify checks all three
        # so the schema mismatch in orats plus missing new sources → rc 1

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
            ]
        )
        assert rc == 1

    def test_single_source_filter(self, tmp_path):
        """Verify with --source orats only checks orats files."""
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        hist = tmp_path / "historical" / "SPY"
        _write_orats_parquet(hist / f"orats_cores_summaries_{start}_{end}.parquet")
        # orats_gex_real and vix_slope intentionally absent — filtered out by --source orats

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats",
            ]
        )
        assert rc == 0

    def test_orats_gex_proxy_missing_returns_1(self, tmp_path):
        """verify detects missing orats_gex_proxy parquet and returns 1."""
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        # orats_gex_proxy intentionally NOT written

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats_gex_proxy",
            ]
        )
        assert rc == 1

    def test_orats_darkpool_proxy_missing_returns_1(self, tmp_path):
        """verify detects missing orats_darkpool_proxy parquet and returns 1."""
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        # orats_darkpool_proxy intentionally NOT written

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats_darkpool_proxy",
            ]
        )
        assert rc == 1

    def test_orats_gex_proxy_present_returns_0(self, tmp_path):
        """verify passes when orats_gex_proxy parquet exists with correct schema."""
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        hist = tmp_path / "historical" / "SPY"
        _write_orats_gex_proxy_parquet(hist / f"orats_gex_proxy_{start}_{end}.parquet")

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats_gex_proxy",
            ]
        )
        assert rc == 0

    def test_orats_darkpool_proxy_present_returns_0(self, tmp_path):
        """verify passes when orats_darkpool_proxy parquet exists with correct schema."""
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        hist = tmp_path / "historical" / "SPY"
        _write_orats_darkpool_proxy_parquet(hist / f"orats_darkpool_proxy_{start}_{end}.parquet")

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats_darkpool_proxy",
            ]
        )
        assert rc == 0


# ---------------------------------------------------------------------------
# cmd_backfill — dispatches to fetch functions
# ---------------------------------------------------------------------------


class TestCmdBackfill:
    def test_backfill_calls_all_five_fetchers_when_explicit(self, tmp_path, monkeypatch):
        """Verify backfill dispatches correctly when all five sources are specified explicitly.

        PR-P.0.7: the default --source set is now orats,orats_gex_real,vix_slope.
        Legacy sources (uw_gex, uw_darkpool, orats_gex_proxy, orats_darkpool_proxy)
        must still dispatch correctly when specified explicitly.
        """
        import warnings

        from optionsr.data.historical.cli import main

        orats_calls: list[str] = []
        gex_calls: list[str] = []
        dp_calls: list[str] = []
        gex_proxy_calls: list[str] = []
        dp_proxy_calls: list[str] = []

        def fake_orats(ticker, start, end, *, out_uri, **kw):
            orats_calls.append(ticker)
            return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"])

        def fake_gex(ticker, start, end, *, out_uri, **kw):
            gex_calls.append(ticker)
            return pd.DataFrame(
                columns=["trade_date", "ticker", "net_gex", "gex_sign", "flip_strike"]
            )

        def fake_dp(ticker, start, end, *, out_uri, **kw):
            dp_calls.append(ticker)
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "dp_volume",
                    "dp_buy_volume",
                    "dp_sell_volume",
                    "dp_imbalance",
                    "dp_print_count",
                ]
            )

        def fake_gex_proxy(ticker, start, end, *, out_uri, **kw):
            gex_proxy_calls.append(ticker)
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "gex_total",
                    "gex_call",
                    "gex_put",
                    "spot_gamma_strike",
                ]
            )

        def fake_dp_proxy(ticker, start, end, *, out_uri, **kw):
            dp_proxy_calls.append(ticker)
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "block_flow_score",
                    "block_call_score",
                    "block_put_score",
                    "n_unusual_strikes",
                ]
            )

        monkeypatch.setattr(
            "optionsr.data.historical.orats_cores.fetch_orats_cores_summaries",
            fake_orats,
        )
        monkeypatch.setattr(
            "optionsr.data.historical.uw_gex.fetch_uw_gex",
            fake_gex,
        )
        monkeypatch.setattr(
            "optionsr.data.historical.uw_darkpool.fetch_uw_darkpool",
            fake_dp,
        )
        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_proxy.fetch_orats_gex_proxy",
            fake_gex_proxy,
        )
        monkeypatch.setattr(
            "optionsr.data.historical.orats_darkpool_proxy.fetch_orats_darkpool_proxy",
            fake_dp_proxy,
        )

        # Explicitly pass all five sources; deprecated ones will warn but still run
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            rc = main(
                [
                    "backfill",
                    "SPY",
                    "--start",
                    "2023-01-03",
                    "--end",
                    "2023-01-04",
                    "--out",
                    f"file://{tmp_path}/",
                    "--source",
                    "orats",
                    "--source",
                    "uw_gex",
                    "--source",
                    "uw_darkpool",
                    "--source",
                    "orats_gex_proxy",
                    "--source",
                    "orats_darkpool_proxy",
                    "--workers",
                    "1",
                ]
            )
        assert rc == 0
        assert "SPY" in orats_calls
        assert "SPY" in gex_calls
        assert "SPY" in dp_calls
        assert "SPY" in gex_proxy_calls
        assert "SPY" in dp_proxy_calls

    def test_backfill_source_filter_orats_only(self, tmp_path, monkeypatch):
        from optionsr.data.historical.cli import main

        orats_calls: list[str] = []
        gex_calls: list[str] = []

        def fake_orats(ticker, start, end, *, out_uri, **kw):
            orats_calls.append(ticker)
            return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"])

        def fake_gex(ticker, start, end, *, out_uri, **kw):
            gex_calls.append(ticker)
            return pd.DataFrame()

        monkeypatch.setattr(
            "optionsr.data.historical.orats_cores.fetch_orats_cores_summaries",
            fake_orats,
        )
        monkeypatch.setattr(
            "optionsr.data.historical.uw_gex.fetch_uw_gex",
            fake_gex,
        )

        main(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-04",
                "--out",
                f"file://{tmp_path}/",
                "--source",
                "orats",
                "--workers",
                "1",
            ]
        )
        assert "SPY" in orats_calls
        assert len(gex_calls) == 0

    def test_backfill_dispatches_to_orats_gex_proxy(self, tmp_path, monkeypatch):
        """backfill --source orats_gex_proxy calls fetch_orats_gex_proxy."""
        from optionsr.data.historical.cli import main

        proxy_calls: list[str] = []

        def fake_gex_proxy(ticker, start, end, *, out_uri, **kw):
            proxy_calls.append(ticker)
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "gex_total",
                    "gex_call",
                    "gex_put",
                    "spot_gamma_strike",
                ]
            )

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_proxy.fetch_orats_gex_proxy",
            fake_gex_proxy,
        )

        rc = main(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-04",
                "--out",
                f"file://{tmp_path}/",
                "--source",
                "orats_gex_proxy",
                "--workers",
                "1",
            ]
        )
        assert rc == 0
        assert "SPY" in proxy_calls

    def test_backfill_dispatches_to_orats_darkpool_proxy(self, tmp_path, monkeypatch):
        """backfill --source orats_darkpool_proxy calls fetch_orats_darkpool_proxy."""
        from optionsr.data.historical.cli import main

        proxy_calls: list[str] = []

        def fake_dp_proxy(ticker, start, end, *, out_uri, **kw):
            proxy_calls.append(ticker)
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "block_flow_score",
                    "block_call_score",
                    "block_put_score",
                    "n_unusual_strikes",
                ]
            )

        monkeypatch.setattr(
            "optionsr.data.historical.orats_darkpool_proxy.fetch_orats_darkpool_proxy",
            fake_dp_proxy,
        )

        rc = main(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-04",
                "--out",
                f"file://{tmp_path}/",
                "--source",
                "orats_darkpool_proxy",
                "--workers",
                "1",
            ]
        )
        assert rc == 0
        assert "SPY" in proxy_calls


# ---------------------------------------------------------------------------
# main() exit code propagation
# ---------------------------------------------------------------------------


class TestMainExitCode:
    def test_missing_subcommand_exits_nonzero(self):
        from optionsr.data.historical.cli import main

        with pytest.raises(SystemExit) as exc_info:
            main([])
        assert exc_info.value.code != 0

    def test_help_exits_zero(self):
        from optionsr.data.historical.cli import main

        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])
        assert exc_info.value.code == 0


# ---------------------------------------------------------------------------
# Helpers: synthetic parquet writers for new PR-P.0.7 sources
# ---------------------------------------------------------------------------


def _write_orats_gex_real_parquet(path: Path, rows: int = 5) -> None:
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "gex_total": [-376_200.0] * rows,
            "gex_call": [475_000.0] * rows,
            "gex_put": [-851_200.0] * rows,
            "spot_gamma_strike": [380.0] * rows,
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _write_vix_slope_parquet(path: Path, rows: int = 5) -> None:
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["VIX"] * rows,
            "vix_slope": [0.20] * rows,
            "vx1": [0.20] * rows,
            "vx2": [0.24] * rows,
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


# ---------------------------------------------------------------------------
# PR-P.0.7: new source choices in build_parser
# ---------------------------------------------------------------------------


class TestBuildParserNewSources:
    def test_orats_gex_real_source_accepted(self):
        """orats_gex_real is a valid --source choice."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "orats_gex_real",
            ]
        )
        assert args.source == ["orats_gex_real"]

    def test_vix_slope_source_accepted(self):
        """vix_slope is a valid --source choice."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "vix_slope",
            ]
        )
        assert args.source == ["vix_slope"]

    def test_all_three_default_sources_accepted_together(self):
        """orats, orats_gex_real, vix_slope can all be specified together."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-01",
                "--end",
                "2023-01-31",
                "--source",
                "orats",
                "--source",
                "orats_gex_real",
                "--source",
                "vix_slope",
            ]
        )
        assert set(args.source) == {"orats", "orats_gex_real", "vix_slope"}

    def test_deprecated_sources_still_accepted_by_parser(self):
        """Deprecated sources are still valid argparse choices (backwards compat)."""
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        for src in ("uw_darkpool", "orats_darkpool_proxy", "orats_gex_proxy"):
            args = parser.parse_args(
                ["backfill", "SPY", "--start", "2023-01-01", "--end", "2023-01-31", "--source", src]
            )
            assert args.source == [src]


# ---------------------------------------------------------------------------
# PR-P.0.7: default --source behaviour
# ---------------------------------------------------------------------------


class TestDefaultSources:
    def test_backfill_default_sources_are_three_active(self, tmp_path, monkeypatch):
        """Omitting --source backfills orats, orats_gex_real, vix_slope — NOT the deprecated ones."""
        from optionsr.data.historical.cli import main

        called_sources: list[str] = []

        def fake_orats(ticker, start, end, *, out_uri, **kw):
            called_sources.append("orats")
            return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"])

        def fake_gex_real(ticker, start, end, *, out_uri, **kw):
            called_sources.append("orats_gex_real")
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "gex_total",
                    "gex_call",
                    "gex_put",
                    "spot_gamma_strike",
                ]
            )

        def fake_vix_slope(ticker, start, end, *, out_uri, **kw):
            called_sources.append("vix_slope")
            return pd.DataFrame(columns=["trade_date", "ticker", "vix_slope", "vx1", "vx2"])

        monkeypatch.setattr(
            "optionsr.data.historical.orats_cores.fetch_orats_cores_summaries", fake_orats
        )
        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real.fetch_orats_gex_real", fake_gex_real
        )
        monkeypatch.setattr("optionsr.data.historical.vix_slope.fetch_vix_slope", fake_vix_slope)

        rc = main(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-04",
                "--out",
                f"file://{tmp_path}/",
                "--workers",
                "1",
            ]
        )
        assert rc == 0
        assert set(called_sources) == {"orats", "orats_gex_real", "vix_slope"}
        # Deprecated sources must NOT have been called
        assert "uw_darkpool" not in called_sources
        assert "orats_darkpool_proxy" not in called_sources
        assert "orats_gex_proxy" not in called_sources

    def test_verify_default_sources_are_three_active(self, tmp_path):
        """Omitting --source on verify checks orats, orats_gex_real, vix_slope only."""
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        # Write the three active default source parquets for SPY only
        hist = tmp_path / "historical" / "SPY"
        _write_orats_parquet(hist / f"orats_cores_summaries_{start}_{end}.parquet")
        _write_orats_gex_real_parquet(hist / f"orats_gex_real_{start}_{end}.parquet")
        _write_vix_slope_parquet(hist / f"vix_slope_{start}_{end}.parquet")

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
            ]
        )
        # All three default sources present → exit 0
        assert rc == 0


# ---------------------------------------------------------------------------
# PR-P.0.7: cmd_backfill dispatches to new modules
# ---------------------------------------------------------------------------


class TestCmdBackfillNewSources:
    def test_backfill_dispatches_to_orats_gex_real(self, tmp_path, monkeypatch):
        """backfill --source orats_gex_real calls fetch_orats_gex_real."""
        from optionsr.data.historical.cli import main

        gex_real_calls: list[str] = []

        def fake_gex_real(ticker, start, end, *, out_uri, **kw):
            gex_real_calls.append(ticker)
            return pd.DataFrame(
                columns=[
                    "trade_date",
                    "ticker",
                    "gex_total",
                    "gex_call",
                    "gex_put",
                    "spot_gamma_strike",
                ]
            )

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real.fetch_orats_gex_real", fake_gex_real
        )

        rc = main(
            [
                "backfill",
                "SPY",
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-04",
                "--out",
                f"file://{tmp_path}/",
                "--source",
                "orats_gex_real",
                "--workers",
                "1",
            ]
        )
        assert rc == 0
        assert "SPY" in gex_real_calls

    def test_backfill_dispatches_to_vix_slope(self, tmp_path, monkeypatch):
        """backfill --source vix_slope calls fetch_vix_slope."""
        from optionsr.data.historical.cli import main

        slope_calls: list[str] = []

        def fake_vix_slope(ticker, start, end, *, out_uri, **kw):
            slope_calls.append(ticker)
            return pd.DataFrame(columns=["trade_date", "ticker", "vix_slope", "vx1", "vx2"])

        monkeypatch.setattr("optionsr.data.historical.vix_slope.fetch_vix_slope", fake_vix_slope)

        rc = main(
            [
                "backfill",
                "VIX",
                "--start",
                "2023-01-03",
                "--end",
                "2023-01-04",
                "--out",
                f"file://{tmp_path}/",
                "--source",
                "vix_slope",
                "--workers",
                "1",
            ]
        )
        assert rc == 0
        assert "VIX" in slope_calls


# ---------------------------------------------------------------------------
# PR-P.0.7: cmd_verify with new sources
# ---------------------------------------------------------------------------


class TestCmdVerifyNewSources:
    def test_orats_gex_real_present_returns_0(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        hist = tmp_path / "historical" / "SPY"
        _write_orats_gex_real_parquet(hist / f"orats_gex_real_{start}_{end}.parquet")

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats_gex_real",
            ]
        )
        assert rc == 0

    def test_orats_gex_real_missing_returns_1(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "SPY",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "orats_gex_real",
            ]
        )
        assert rc == 1

    def test_vix_slope_present_returns_0(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        hist = tmp_path / "historical" / "VIX"
        _write_vix_slope_parquet(hist / f"vix_slope_{start}_{end}.parquet")

        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "VIX",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "vix_slope",
            ]
        )
        assert rc == 0

    def test_vix_slope_missing_returns_1(self, tmp_path):
        from optionsr.data.historical.cli import main

        start, end = "2010-01-01", "2023-12-31"
        rc = main(
            [
                "verify",
                f"file://{tmp_path}/",
                "--tickers",
                "VIX",
                "--start",
                start,
                "--end",
                end,
                "--source",
                "vix_slope",
            ]
        )
        assert rc == 1


# ---------------------------------------------------------------------------
# PR-P.0.7: deprecated sources emit DeprecationWarning + stderr
# ---------------------------------------------------------------------------


class TestDeprecatedSourceWarnings:
    @pytest.mark.parametrize(
        "deprecated_src", ["uw_darkpool", "orats_darkpool_proxy", "orats_gex_proxy"]
    )
    def test_deprecated_source_emits_deprecation_warning(
        self, deprecated_src, tmp_path, monkeypatch, capsys
    ):
        """Invoking a deprecated --source emits DeprecationWarning."""
        from optionsr.data.historical.cli import main

        # Patch the relevant fetch functions to avoid actual imports
        if deprecated_src == "uw_darkpool":
            monkeypatch.setattr(
                "optionsr.data.historical.uw_darkpool.fetch_uw_darkpool",
                lambda *a, **kw: pd.DataFrame(
                    columns=[
                        "trade_date",
                        "ticker",
                        "dp_volume",
                        "dp_buy_volume",
                        "dp_sell_volume",
                        "dp_imbalance",
                        "dp_print_count",
                    ]
                ),
            )
        elif deprecated_src == "orats_darkpool_proxy":
            monkeypatch.setattr(
                "optionsr.data.historical.orats_darkpool_proxy.fetch_orats_darkpool_proxy",
                lambda *a, **kw: pd.DataFrame(
                    columns=[
                        "trade_date",
                        "ticker",
                        "block_flow_score",
                        "block_call_score",
                        "block_put_score",
                        "n_unusual_strikes",
                    ]
                ),
            )
        elif deprecated_src == "orats_gex_proxy":
            monkeypatch.setattr(
                "optionsr.data.historical.orats_gex_proxy.fetch_orats_gex_proxy",
                lambda *a, **kw: pd.DataFrame(
                    columns=[
                        "trade_date",
                        "ticker",
                        "gex_total",
                        "gex_call",
                        "gex_put",
                        "spot_gamma_strike",
                    ]
                ),
            )

        with pytest.warns(DeprecationWarning, match=deprecated_src):
            main(
                [
                    "backfill",
                    "SPY",
                    "--start",
                    "2023-01-03",
                    "--end",
                    "2023-01-04",
                    "--out",
                    f"file://{tmp_path}/",
                    "--source",
                    deprecated_src,
                    "--workers",
                    "1",
                ]
            )

    @pytest.mark.parametrize(
        "deprecated_src", ["uw_darkpool", "orats_darkpool_proxy", "orats_gex_proxy"]
    )
    def test_deprecated_source_prints_stderr_line(
        self, deprecated_src, tmp_path, monkeypatch, capsys
    ):
        """Invoking a deprecated --source prints a WARNING line to stderr."""
        from optionsr.data.historical.cli import main

        if deprecated_src == "uw_darkpool":
            monkeypatch.setattr(
                "optionsr.data.historical.uw_darkpool.fetch_uw_darkpool",
                lambda *a, **kw: pd.DataFrame(
                    columns=[
                        "trade_date",
                        "ticker",
                        "dp_volume",
                        "dp_buy_volume",
                        "dp_sell_volume",
                        "dp_imbalance",
                        "dp_print_count",
                    ]
                ),
            )
        elif deprecated_src == "orats_darkpool_proxy":
            monkeypatch.setattr(
                "optionsr.data.historical.orats_darkpool_proxy.fetch_orats_darkpool_proxy",
                lambda *a, **kw: pd.DataFrame(
                    columns=[
                        "trade_date",
                        "ticker",
                        "block_flow_score",
                        "block_call_score",
                        "block_put_score",
                        "n_unusual_strikes",
                    ]
                ),
            )
        elif deprecated_src == "orats_gex_proxy":
            monkeypatch.setattr(
                "optionsr.data.historical.orats_gex_proxy.fetch_orats_gex_proxy",
                lambda *a, **kw: pd.DataFrame(
                    columns=[
                        "trade_date",
                        "ticker",
                        "gex_total",
                        "gex_call",
                        "gex_put",
                        "spot_gamma_strike",
                    ]
                ),
            )

        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("always")
            main(
                [
                    "backfill",
                    "SPY",
                    "--start",
                    "2023-01-03",
                    "--end",
                    "2023-01-04",
                    "--out",
                    f"file://{tmp_path}/",
                    "--source",
                    deprecated_src,
                    "--workers",
                    "1",
                ]
            )

        captured = capsys.readouterr()
        assert f"WARNING: --source {deprecated_src} is deprecated" in captured.err
        assert "PR-P.0.7" in captured.err

    def test_non_deprecated_source_no_warning(self, tmp_path, monkeypatch):
        """Active sources (orats, orats_gex_real, vix_slope) must NOT emit DeprecationWarning."""
        from optionsr.data.historical.cli import main

        monkeypatch.setattr(
            "optionsr.data.historical.orats_cores.fetch_orats_cores_summaries",
            lambda *a, **kw: pd.DataFrame(
                columns=["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"]
            ),
        )

        import warnings

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            main(
                [
                    "backfill",
                    "SPY",
                    "--start",
                    "2023-01-03",
                    "--end",
                    "2023-01-04",
                    "--out",
                    f"file://{tmp_path}/",
                    "--source",
                    "orats",
                    "--workers",
                    "1",
                ]
            )

        dep_warnings = [
            x
            for x in w
            if issubclass(x.category, DeprecationWarning)
            and "deprecated" in str(x.message).lower()
            and "orats" in str(x.message).lower()
            and "source" in str(x.message).lower()
        ]
        assert len(dep_warnings) == 0


# ---------------------------------------------------------------------------
# PR-P.0.7.1: upload subcommand
# ---------------------------------------------------------------------------


class TestCmdUpload:
    """Tests for the `upload <LOCAL_ROOT> <S3_URI>` subcommand.

    No live AWS calls.  S3 interactions are mocked via monkeypatch on the
    module-level cached client (_S3_CLIENT).
    """

    def _make_parquet(self, path: Path) -> None:
        """Write a minimal valid parquet to path (creates parents)."""
        path.parent.mkdir(parents=True, exist_ok=True)
        df = pd.DataFrame({"trade_date": ["2023-01-03"], "ticker": ["SPY"], "gex_total": [-1.0]})
        df.to_parquet(path, index=False)

    def _reset_s3_cache(self) -> None:
        import optionsr.data.historical._orats_base as base

        base._S3_CLIENT = None

    # ------------------------------------------------------------------
    # parser: upload subcommand is accepted
    # ------------------------------------------------------------------

    def test_upload_subcommand_accepted_by_parser(self):
        from optionsr.data.historical.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(
            ["upload", "/tmp/optionsrr-backfill", "s3://optionsrr-703-research-569016464204/"]
        )
        assert args.command == "upload"
        assert args.local_root == "/tmp/optionsrr-backfill"
        assert args.s3_uri == "s3://optionsrr-703-research-569016464204/"

    # ------------------------------------------------------------------
    # happy path: two files at different depths, both uploaded
    # ------------------------------------------------------------------

    def test_upload_walks_tree_and_uploads_both_files(self, tmp_path, monkeypatch):
        """Two parquet files at different depths are each uploaded with the correct key."""
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()

        # Create two parquet files at different depths.
        f1 = tmp_path / "historical" / "SPY" / "orats_gex_real_2010-01-01_2026-05-01.parquet"
        f2 = tmp_path / "historical" / "VIX" / "vix_slope_2010-01-01_2026-05-01.parquet"
        self._make_parquet(f1)
        self._make_parquet(f2)

        uploaded_keys: list[str] = []
        mock_s3 = type("MockS3", (), {})()

        def fake_head(**kwargs):
            raise Exception("404 Not Found")

        def fake_upload(local, bucket, key):
            uploaded_keys.append(key)

        mock_s3.head_object = fake_head
        mock_s3.upload_file = fake_upload
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://optionsrr-703-research-569016464204/"])
        assert rc == 0, "exit code must be 0 when no failures"

        # Both files should have been uploaded.
        assert len(uploaded_keys) == 2
        # Keys should be relative paths under the prefix.
        assert any("SPY" in k and "orats_gex_real" in k for k in uploaded_keys)
        assert any("VIX" in k and "vix_slope" in k for k in uploaded_keys)
        self._reset_s3_cache()

    # ------------------------------------------------------------------
    # skip: file already in S3 with matching content-length
    # ------------------------------------------------------------------

    def test_upload_skips_file_with_matching_content_length(self, tmp_path, monkeypatch):
        """head_object returns matching ContentLength → file is skipped, not uploaded."""
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()

        f1 = tmp_path / "historical" / "SPY" / "test.parquet"
        self._make_parquet(f1)
        local_size = f1.stat().st_size

        uploaded_keys: list[str] = []
        mock_s3 = type("MockS3", (), {})()

        def fake_head(**kwargs):
            return {"ContentLength": local_size}  # matches → skip

        def fake_upload(local, bucket, key):
            uploaded_keys.append(key)

        mock_s3.head_object = fake_head
        mock_s3.upload_file = fake_upload
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://my-bucket/"])
        assert rc == 0
        assert len(uploaded_keys) == 0, "File with matching size must be skipped"
        self._reset_s3_cache()

    # ------------------------------------------------------------------
    # upload: head_object returns 404 → file is uploaded
    # ------------------------------------------------------------------

    def test_upload_uploads_when_head_object_raises_404(self, tmp_path, monkeypatch):
        """head_object raises 404-like error → file does not exist in S3 → upload it."""
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()

        f1 = tmp_path / "historical" / "SPY" / "test.parquet"
        self._make_parquet(f1)

        uploaded_keys: list[str] = []
        mock_s3 = type("MockS3", (), {})()

        def fake_head(**kwargs):
            raise Exception("404 Not Found")

        def fake_upload(local, bucket, key):
            uploaded_keys.append(key)

        mock_s3.head_object = fake_head
        mock_s3.upload_file = fake_upload
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://my-bucket/"])
        assert rc == 0
        assert len(uploaded_keys) == 1
        self._reset_s3_cache()

    # ------------------------------------------------------------------
    # fail: head_object raises 5xx → file counted as failed
    # ------------------------------------------------------------------

    def test_upload_counts_as_failed_when_head_raises_5xx(self, tmp_path, monkeypatch):
        """head_object raises a non-404 error → file is counted as failed, run continues."""
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()

        f1 = tmp_path / "historical" / "SPY" / "test.parquet"
        self._make_parquet(f1)

        mock_s3 = type("MockS3", (), {})()

        def fake_head(**kwargs):
            raise Exception("500 Internal Server Error")

        def fake_upload(local, bucket, key):
            raise AssertionError("upload_file should not be called on head 5xx")

        mock_s3.head_object = fake_head
        mock_s3.upload_file = fake_upload
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://my-bucket/"])
        assert rc == 1, "exit code must be 1 when any file failed"
        self._reset_s3_cache()

    # ------------------------------------------------------------------
    # exit codes: 0 when none failed, 1 when any failed
    # ------------------------------------------------------------------

    def test_exit_code_0_when_no_failures(self, tmp_path, monkeypatch):
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()
        f1 = tmp_path / "a.parquet"
        self._make_parquet(f1)

        mock_s3 = type("MockS3", (), {})()
        mock_s3.head_object = lambda **kw: (_ for _ in ()).throw(Exception("404"))
        mock_s3.upload_file = lambda *a, **kw: None
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://my-bucket/"])
        assert rc == 0
        self._reset_s3_cache()

    def test_exit_code_1_when_upload_fails(self, tmp_path, monkeypatch):
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()
        f1 = tmp_path / "a.parquet"
        self._make_parquet(f1)

        mock_s3 = type("MockS3", (), {})()
        mock_s3.head_object = lambda **kw: (_ for _ in ()).throw(Exception("404"))
        mock_s3.upload_file = lambda *a, **kw: (_ for _ in ()).throw(Exception("upload boom"))
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://my-bucket/"])
        assert rc == 1
        self._reset_s3_cache()

    def test_upload_no_parquet_files_returns_0(self, tmp_path, monkeypatch):
        """Empty directory with no parquet files → exit 0 (nothing to do)."""
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()
        mock_s3 = type("MockS3", (), {})()
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path), "s3://my-bucket/"])
        assert rc == 0
        self._reset_s3_cache()

    def test_upload_missing_local_root_returns_1(self, tmp_path, monkeypatch):
        """Non-existent LOCAL_ROOT → exit 1."""
        import optionsr.data.historical._orats_base as base
        from optionsr.data.historical.cli import main

        self._reset_s3_cache()
        mock_s3 = type("MockS3", (), {})()
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        rc = main(["upload", str(tmp_path / "does_not_exist"), "s3://my-bucket/"])
        assert rc == 1
        self._reset_s3_cache()
