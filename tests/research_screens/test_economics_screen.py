"""Tests for the B2 economics screen (report-only; zero-trial-charge).

Includes the ZERO-CHARGE STRUCTURAL RAIL (the R5 rail precedent inverted,
LOCK-035_amendment_003:35-36): the module + driver source must contain zero
occurrences of the trial-charge CLI flag and must never import the gate
machinery — asserted on the actual import statements (ast), so a docstring
MENTIONING the forbidden names (to document the rail) cannot false-negative
the check.

All fixtures are fabricated tmp_path mini-mirrors — no lake, no S3, no
network; the smoke test additionally asserts the run did not import boto3.
"""

from __future__ import annotations

import ast
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.research_screens import economics_screen as es
from optionsr.sleeves._common.sim_helpers import CostModel

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "src" / "optionsr" / "research_screens" / "economics_screen.py"
PACKAGE_INIT = REPO_ROOT / "src" / "optionsr" / "research_screens" / "__init__.py"
DRIVER_PATH = REPO_ROOT / "scripts" / "research" / "run_economics_screen.py"

NEW_FILES = (MODULE_PATH, PACKAGE_INIT, DRIVER_PATH)

FORBIDDEN_MODULE_PREFIXES = (
    "optionsr.lib.afml.gates",
    "optionsr.agents.research.gate",
    "optionsr.agents.research.loop",
    "boto3",
)
FORBIDDEN_SYMBOLS = {"evaluate_gate", "stage_a_screen"}


# --------------------------------------------------------------------------
# Zero-charge structural rail
# --------------------------------------------------------------------------


def _imported_modules_and_names(path: Path) -> tuple[set[str], set[str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            modules.add(mod)
            for alias in node.names:
                names.add(alias.name)
                modules.add(f"{mod}.{alias.name}" if mod else alias.name)
    return modules, names


def test_rail_no_trial_charge_flag_in_module_or_driver() -> None:
    needle = "--" + "increment"  # the trial-charging CLI flag; must never appear
    for path in NEW_FILES:
        assert needle not in path.read_text(encoding="utf-8"), path


def test_rail_never_imports_gate_loop_or_boto3() -> None:
    for path in NEW_FILES:
        modules, names = _imported_modules_and_names(path)
        for mod in modules:
            for forbidden in FORBIDDEN_MODULE_PREFIXES:
                assert not (
                    mod == forbidden or mod.startswith(forbidden + ".")
                ), f"{path} imports forbidden module {mod}"
        hit = names & FORBIDDEN_SYMBOLS
        assert not hit, f"{path} imports forbidden symbol(s) {hit}"


# --------------------------------------------------------------------------
# Fabricated mini-mirror helpers
# --------------------------------------------------------------------------

# Strike ladder: (strike, call_delta, call_mid, put_mid). Bid = mid - 0.10,
# ask = mid + 0.10 (every leg's quoted spread = 0.20 -> hand-computable
# frictions). Deltas chosen so every one of the 7 structures' frozen-default
# strike selections resolves on this ladder.
LADDER = (
    (80.0, 0.95, 20.0, 0.3),
    (85.0, 0.90, 16.0, 0.5),
    (90.0, 0.84, 12.0, 1.0),
    (95.0, 0.70, 7.0, 2.0),
    (100.0, 0.50, 3.0, 3.0),
    (105.0, 0.30, 2.0, 6.0),
    (110.0, 0.16, 1.0, 10.0),
)


def _month_rows(ticker: str, trade_dates: list[dt.date]) -> pd.DataFrame:
    rows = []
    for td in trade_dates:
        for expiry in (td + dt.timedelta(days=23), td + dt.timedelta(days=35)):
            for strike, call_delta, call_mid, put_mid in LADDER:
                for opt_type, mid, delta in (
                    ("C", call_mid, call_delta),
                    ("P", put_mid, call_delta - 1.0),
                ):
                    rows.append(
                        {
                            "trade_date": td.isoformat(),
                            "ticker": ticker,
                            "expir_date": expiry.isoformat(),
                            "strike": strike,
                            "option_type": opt_type,
                            "bid": round(mid - 0.10, 2),
                            "ask": round(mid + 0.10, 2),
                            "mid_iv": 0.25,
                            "delta": delta,
                            "gamma": 0.0,
                            "theta": 0.0,
                            "vega": 0.0,
                            "open_interest": 10,
                            "volume": 10,
                        }
                    )
    return pd.DataFrame(rows)


def _write_mirror(
    lake_root: Path, ticker: str, months: dict[tuple[int, int], list[dt.date]]
) -> None:
    for (year, month), dates in months.items():
        pdir = lake_root / ticker / "strikes" / f"yyyy={year}" / f"mm={month:02d}"
        pdir.mkdir(parents=True)
        _month_rows(ticker, dates).to_parquet(
            pdir / f"{ticker}_strikes_{year}-{month:02d}.parquet", index=False
        )


def _write_bars(bars_root: Path, ticker: str, year: int, close: float = 100.0) -> None:
    days = pd.bdate_range(f"{year}-01-01", f"{year}-12-31")
    tdir = bars_root / ticker
    tdir.mkdir(parents=True)
    pd.DataFrame({"ticker": ticker, "date": days.date, "close": close}).to_parquet(
        tdir / f"{year}.parquet", index=False
    )


def _synthetic_cost_model() -> CostModel:
    return CostModel(
        commission_per_contract=0.65,
        exchange_fee_per_contract=0.0,
        clearing_fee_per_contract=0.0,
        min_commission_per_order=0.0,
        max_commission_pct_of_premium=100.0,
        sec_section_31_per_dollar_notional=0.0,
        orf_per_contract=0.0,
        taf_per_contract=0.0,
        mega_cap_tickers=frozenset({"SPY"}),
        mega_cap_half_spread_cents=5.0,
        large_cap_half_spread_cents=10.0,
        mid_cap_half_spread_cents=15.0,
        small_cap_half_spread_cents=25.0,
        default_tier="mid_cap",
    )


def _windows_dict(start: str, end: str) -> dict[str, object]:
    return {
        "discovery_window": [start, end],
        "oos_window": ["2019-08-01", "2019-12-31"],
        "coverage_start": start,
        "coverage_end": "2019-12-31",
        "horizon_days": 65,
        "binding_datasets": ["iv_surface", "strikes", "bars"],
        "source": "test-fixture",
    }


# --------------------------------------------------------------------------
# Unit tests
# --------------------------------------------------------------------------


def test_monthly_grid_derivation_inside_discovery_only(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _write_mirror(
        lake,
        "CAL",
        {
            (2019, 1): [dt.date(2019, 1, 2), dt.date(2019, 1, 3), dt.date(2019, 1, 15)],
            (2019, 2): [dt.date(2019, 2, 1)],
            (2019, 3): [dt.date(2019, 3, 4)],
        },
    )
    # Window starts AFTER the first January partition date: 2019-01-02 is on
    # disk but outside the window, so the grid must pick 2019-01-03. February
    # has data but entirely before the window? No — 2019-02-01 is inside. The
    # window ends before March's only date, so March is an EMPTY month.
    grid, empty = es.monthly_entry_grid(lake, "CAL", (dt.date(2019, 1, 3), dt.date(2019, 2, 28)))
    assert grid == [dt.date(2019, 1, 3), dt.date(2019, 2, 1)]
    assert empty == []
    grid2, empty2 = es.monthly_entry_grid(lake, "CAL", (dt.date(2019, 1, 3), dt.date(2019, 3, 1)))
    assert grid2 == [dt.date(2019, 1, 3), dt.date(2019, 2, 1)]
    assert empty2 == ["2019-03"]  # partition exists; no date inside the window


def test_expiry_crossers_dropped_and_counted() -> None:
    mk = lambda expiry: {  # noqa: E731
        "ticker": "AAA",
        "expiry": pd.Timestamp(expiry),
        "gross_pnl_dollars": 1.0,
    }
    events = [mk("2019-02-06"), mk("2019-04-05"), mk("2019-04-08")]
    kept, dropped = es.drop_expiry_crossers(events, dt.date(2019, 4, 5))
    assert dropped == 1
    assert [e["expiry"].date().isoformat() for e in kept] == ["2019-02-06", "2019-04-05"]


def test_friction_columns_hand_computed() -> None:
    expiry = pd.Timestamp("2019-02-06")
    chain = pd.DataFrame(
        {
            "strike": [90.0, 95.0],
            "expirDate": [expiry, expiry],
            "callBidPrice": [11.90, 6.90],
            "callAskPrice": [12.10, 7.10],
            "putBidPrice": [0.90, 1.90],
            "putAskPrice": [1.10, 2.10],
        }
    )
    legs = [
        {"type": "P", "side": "sell", "strike": 95.0},
        {"type": "P", "side": "buy", "strike": 90.0},
    ]
    out = es.compute_event_frictions(chain, expiry, legs)
    # Hand-computed: each leg spread = 0.20.
    #   empirical_half_spread = (0.20 + 0.20) / 2 * 100 = $20
    #   quoted_width_dollars  = (0.20 + 0.20) * 100    = $40
    #   rel_spread_sum        = 0.20/2.00 + 0.20/1.00  = 0.30
    assert out["empirical_half_spread"] == pytest.approx(20.0)
    assert out["quoted_width_dollars"] == pytest.approx(40.0)
    assert out["rel_spread_sum"] == pytest.approx(0.30)
    # A leg absent from the chain -> NaN columns (event keeps its gross).
    out2 = es.compute_event_frictions(chain, expiry, [{"type": "P", "strike": 85.0}])
    assert np.isnan(out2["empirical_half_spread"])


def test_orats_width_bracket_endpoints_never_interpolated() -> None:
    # 1-leg: both endpoints 75% of width; 4-leg: both 56%; 2-leg: the
    # published schedule has no figure -> the [56%, 75%] bracket, and nothing
    # in between (no invented midpoint, no "53%").
    assert es.orats_width_bracket(1, 20.0) == pytest.approx((15.0, 15.0))
    assert es.orats_width_bracket(4, 80.0) == pytest.approx((44.8, 44.8))
    lo, hi = es.orats_width_bracket(2, 40.0)
    assert (lo, hi) == pytest.approx((22.4, 30.0))
    assert lo == pytest.approx(es.ORATS_WIDTH_PCT_4LEG * 40.0)
    assert hi == pytest.approx(es.ORATS_WIDTH_PCT_1LEG * 40.0)


def test_width_quintile_bucketing() -> None:
    events = pd.DataFrame(
        {
            "structure": ["s"] * 5 + ["t"],
            "rel_spread_sum": [0.1, 0.2, 0.3, 0.4, 0.5, float("nan")],
        }
    )
    q = es.assign_width_quintiles(events)
    assert list(q[:5]) == list(es.WIDTH_QUINTILE_LABELS)
    assert q.iloc[5] == "unknown"  # NaN rel spread stays out of the quintiles


def test_dte_buckets_are_descriptive_edges() -> None:
    assert [es.dte_bucket(d) for d in (10, 11, 20, 21, 35, 36, 50, 51)] == [
        "<=10",
        "11-20",
        "11-20",
        "21-35",
        "21-35",
        "36-50",
        "36-50",
        ">50",
    ]


def test_cell_aggregation_and_skip_rows() -> None:
    events = pd.DataFrame(
        {
            "structure": ["long_call"] * 4,
            "config_tier": ["mid_cap"] * 4,
            "width_quintile": ["q1_tightest"] * 4,
            "dte_bucket": ["21-35"] * 4,
            "gross_pnl_dollars": [100.0, -50.0, 30.0, -20.0],
            "lock005_cost": [5.0, 5.0, 5.0, 5.0],
            "empirical_half_spread": [10.0, 10.0, 10.0, 10.0],
            "orats_width_cost_lo": [15.0, 15.0, 15.0, 15.0],
            "orats_width_cost_hi": [15.0, 15.0, 15.0, 15.0],
        }
    )
    cells = es.aggregate_cells(events, {("long_call", "mid_cap", "missing_chain"): 3})
    cell_rows = cells[cells["row_kind"] == "cell"]
    # One cell per tier axis (config_tier + width_quintile).
    assert len(cell_rows) == 2
    row = cell_rows[cell_rows["tier_axis"] == "config_tier"].iloc[0]
    assert row["n_events"] == 4
    assert row["gross_mean"] == pytest.approx(15.0)
    # friction share = mean cost / mean |gross| = 5 / 50 = 0.1
    assert row["friction_share_lock005"] == pytest.approx(0.1)
    skip_rows = cells[cells["row_kind"] == "skip"]
    assert len(skip_rows) == 1
    assert skip_rows.iloc[0]["skip_reason"] == "missing_chain"
    assert skip_rows.iloc[0]["dte_bucket"] == "unpriced"
    assert skip_rows.iloc[0]["n_events"] == 3


# --------------------------------------------------------------------------
# Fabricated-mirror end-to-end smoke (zero network)
# --------------------------------------------------------------------------


def test_end_to_end_fabricated_mirror_smoke(tmp_path: Path) -> None:
    boto3_was_imported = "boto3" in sys.modules

    lake = tmp_path / "lake"
    bars = tmp_path / "bars"
    months = {
        (2019, 1): [dt.date(2019, 1, 2)],
        (2019, 3): [dt.date(2019, 3, 4)],
    }
    for ticker in ("AAA", "BBB"):
        _write_mirror(lake, ticker, months)
        _write_bars(bars, ticker, 2019)

    # Discovery ends 2019-04-05: January entries settle inside the window for
    # every structure; the 2019-03-04 entry's 35-DTE expiry (2019-04-08)
    # CROSSES the window end for the six 25-45-band sims, while
    # debit_vertical's 23-DTE expiry (2019-03-27) stays inside.
    windows = _windows_dict("2019-01-01", "2019-04-05")
    grid, empty = es.monthly_entry_grid(lake, "AAA", (dt.date(2019, 1, 1), dt.date(2019, 4, 5)))
    assert grid == [dt.date(2019, 1, 2), dt.date(2019, 3, 4)]
    assert empty == ["2019-02", "2019-04"]

    out_dir = tmp_path / "out"
    result = es.run_economics_screen(
        lake_root=lake,
        bars_root=bars,
        windows_dict=windows,
        tickers=["AAA", "BBB", "CCC"],  # CCC has no mirror -> counted, never read
        entry_dates=grid,
        output_dir=out_dir,
        structures=es.STRUCTURES,
        cost_model=_synthetic_cost_model(),
        run_id="ECONSCR-test",
        universe_n=2,
        sample_seed=None,
        calendar_ticker="AAA",
        progress=lambda _msg: None,
    )

    # Outputs exist; parquet is written under the caller's dir only.
    assert (out_dir / "events.parquet").is_file()
    assert (out_dir / "cells.parquet").is_file()
    assert (out_dir / "SUMMARY.md").is_file()
    assert (out_dir / "run_meta.json").is_file()

    events = pd.read_parquet(out_dir / "events.parquet")
    # January: 7 structures x 2 tickers priced. March: only debit_vertical's
    # 23-DTE expiry stays inside the window -> 2 more events. Total 16.
    assert len(events) == 16
    by_structure = events.groupby("structure").size().to_dict()
    assert by_structure["debit_vertical"] == 4
    for s in es.STRUCTURES:
        if s != "debit_vertical":
            assert by_structure[s] == 2, s
    crossers = result.meta["expiry_crossers_by_structure"]
    assert set(crossers) == set(es.STRUCTURES) - {"debit_vertical"}
    assert all(n == 2 for n in crossers.values())

    # Hand-computed frictions on the 0.20-spread ladder (population: the
    # fabricated 2-ticker mirror events):
    lc = events[events["structure"] == "long_call"].iloc[0]
    assert lc["empirical_half_spread"] == pytest.approx(10.0)
    assert lc["orats_width_cost_lo"] == pytest.approx(15.0)
    assert lc["orats_width_cost_hi"] == pytest.approx(15.0)
    ic = events[events["structure"] == "iron_condor"].iloc[0]
    assert ic["empirical_half_spread"] == pytest.approx(40.0)
    assert ic["orats_width_cost_lo"] == pytest.approx(0.56 * 80.0)
    dv = events[events["structure"] == "debit_vertical"].iloc[0]
    assert dv["empirical_half_spread"] == pytest.approx(20.0)
    assert (dv["orats_width_cost_lo"], dv["orats_width_cost_hi"]) == pytest.approx((22.4, 30.0))

    # Axes present and populated; config tier is the ratified-default shape
    # (undeclared names -> mid_cap default under the synthetic model too).
    assert set(events["config_tier"]) == {"mid_cap"}
    assert set(events["width_quintile"]) <= set(es.WIDTH_QUINTILE_LABELS) | {"unknown"}
    assert set(events["dte_bucket"]) <= set(es.DTE_BUCKET_LABELS)

    # Provenance embedded verbatim in every output row.
    assert set(json.loads(events["windows_json"].iloc[0])) == set(windows)
    assert (events["run_id"] == "ECONSCR-test").all()
    cells = pd.read_parquet(out_dir / "cells.parquet")
    assert (cells["windows_json"] == events["windows_json"].iloc[0]).all()

    # CCC (no local partition) was counted per structure per entry date,
    # never read: 7 structures x 2 dates.
    skips = result.meta["skip_counts"]
    no_part = {k: v for k, v in skips.items() if k.endswith("no_local_partition")}
    assert sum(no_part.values()) == len(es.STRUCTURES) * 2
    # The expiry-crossers also appear as counted skip rows.
    assert any("expiry_crosses_discovery_end" in k for k in skips)

    # SUMMARY carries the verbatim window provenance and the report-only
    # posture; and the run imported no boto3 (zero network structurally).
    summary = (out_dir / "SUMMARY.md").read_text(encoding="utf-8")
    assert "REPORT-ONLY, ZERO-TRIAL-CHARGE" in summary
    assert '"discovery_window"' in summary
    assert "2019-04-05" in summary
    if not boto3_was_imported:
        assert "boto3" not in sys.modules
