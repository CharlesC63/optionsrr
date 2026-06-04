"""Hermetic tests for scripts/zero_dte/generate_tos_levels.py.

Loads the script by file path (it lives under scripts/, not the installed package) and
exercises it with synthetic frames — no network, no real capture store. Covers: the pure
renderers (golden ThinkScript + CSV), the GEX/max-pain/gamma-flip math, KDE extraction
against the canonical indicator, fail-loud capture reads, and the end-to-end orchestration.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "generate_tos_levels.py"
_GOLDEN = Path(__file__).resolve().parent / "golden" / "spx_levels_sample.ts"


def _load_module():
    spec = importlib.util.spec_from_file_location("generate_tos_levels_under_test", _SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    # Register BEFORE exec: the frozen @dataclass resolves cls.__module__ via sys.modules.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


gen = _load_module()


# --- synthetic frames ---------------------------------------------------------


def _synthetic_ohlc(n: int = 600) -> pd.DataFrame:
    """Deterministic high-frequency oscillation → enough confirmed pivots for the KDE recompute."""
    idx = np.arange(n)
    close = 7500.0 + 40.0 * np.sin(idx / 20.0 * 2 * np.pi) + 8.0 * np.sin(idx / 7.0 * 2 * np.pi)
    high = close + 3.0
    low = close - 3.0
    ts = pd.date_range("2026-06-01 13:30:00+00:00", periods=n, freq="5min")
    return pd.DataFrame(
        {
            "timestamp": ts,
            "open": close,
            "high": high,
            "low": low,
            "close": close,
            "volume": np.full(n, np.nan),  # I:SPX index volume is unusable — mirror that
        }
    )


def _gex_frame(
    rows: list[tuple[float, float, float]],
    *,
    snapshot="2026-06-04T21:00:00+00:00",
    expiry="2026-06-04",
) -> pd.DataFrame:
    """rows = list of (strike, call_gex, put_gex)."""
    return pd.DataFrame(
        [
            {
                "snapshot_ts": snapshot,
                "source": "uw.greek-exposure",
                "expiry": expiry,
                "strike": s,
                "call_gex": cg,
                "put_gex": pg,
                "total_gex": cg + pg,
            }
            for s, cg, pg in rows
        ]
    )


def _chain_frame(
    rows: list[tuple[float, str, float]],
    *,
    snapshot="2026-06-04T21:00:00+00:00",
    expiry="2026-06-04",
) -> pd.DataFrame:
    """rows = list of (strike, right, oi)."""
    cols = {
        "snapshot_ts": snapshot,
        "source": "uw.option-contracts",
        "expiry": expiry,
        "bid": 0.0,
        "ask": 0.0,
        "mid": 0.0,
        "iv": 0.0,
        "delta": 0.0,
        "gamma": 0.0,
        "theta": 0.0,
        "vega": 0.0,
        "volume": 0.0,
    }
    return pd.DataFrame([{**cols, "strike": s, "right": r, "oi": oi} for s, r, oi in rows])


# --- pure renderers -----------------------------------------------------------


def _fixed_levels(mod):
    level = mod.Level
    return [
        level("R1", "kde_resistance", 7600.00, 0.96),
        level("S1", "kde_support", 7500.00, 1.00),
        level("GFLIP", "gamma_flip", 7552.00, None),
        level("CWALL", "call_wall", 7570.00, 0.50),
        level("PWALL", "put_wall", 7550.00, 1.00),
        level("MAXPAIN", "max_pain", 7555.00, None),
    ]


def test_render_thinkscript_matches_golden():
    ts = gen.render_thinkscript(
        _fixed_levels(gen),
        as_of=dt.date(2026, 6, 4),
        spx_ref=7556.82,
        spx_bar_ts="2026-06-03 19:55:00+00:00",
        gex_snapshot_ts="2026-06-04T21:15:16.833919+00:00",
        touch_tol=1.5,
    )
    assert ts == _GOLDEN.read_text()


def test_thinkscript_carries_honest_label_and_touch_alerts():
    ts = gen.render_thinkscript(
        _fixed_levels(gen),
        as_of=dt.date(2026, 6, 4),
        spx_ref=7556.82,
        spx_bar_ts="2026-06-03 19:55:00+00:00",
        gex_snapshot_ts="snap",
        touch_tol=1.5,
    )
    assert gen.HONEST_LABEL in ts
    assert "FAILED net of costs" in ts
    # every level must appear as BOTH a plot and a touch Alert with the tolerance band
    for lv in _fixed_levels(gen):
        assert f"plot {lv.name} = {lv.price:.2f};" in ts
        assert f"Alert(high >= {lv.name} - tol and low <= {lv.name} + tol," in ts


def test_render_csv_is_deterministic_three_columns():
    csv = gen.render_csv(_fixed_levels(gen))
    lines = csv.strip().splitlines()
    assert lines[0] == "level,kind,strength"
    assert lines[1] == "7600.00,kde_resistance,0.960"
    assert lines[2] == "7500.00,kde_support,1.000"
    assert lines[3] == "7552.00,gamma_flip,"  # flip carries no strength
    assert lines[4] == "7570.00,call_wall,0.500"
    assert lines[5] == "7550.00,put_wall,1.000"


# --- GEX / max-pain / gamma-flip math -----------------------------------------


def test_gamma_flip_interpolates_per_strike_sign_change_nearest_spot():
    g = _gex_frame([(7540, 1, -11), (7545, 1, -6), (7550, 1, -3), (7555, 4, -1), (7560, 9, -1)])
    # total_gex: -10,-5,-2,+3,+8 -> crosses 0 between 7550(-2) and 7555(+3): 7550 + 2/5*5 = 7552.0
    assert gen._gamma_flip(g, spot=7553.0) == pytest.approx(7552.0)


def test_gamma_flip_none_when_net_short_gamma_everywhere():
    g = _gex_frame([(7540, 1, -10), (7545, 1, -10), (7550, 1, -10)])  # all total_gex < 0
    assert gen._gamma_flip(g, spot=7545.0) is None


def test_max_pain_is_symmetric_center():
    chain = _chain_frame(
        [
            (7550, "C", 100),
            (7555, "C", 100),
            (7560, "C", 100),
            (7550, "P", 100),
            (7555, "P", 100),
            (7560, "P", 100),
        ]
    )
    assert gen._max_pain(chain) == pytest.approx(7555.0)


def test_max_pain_none_when_no_open_interest():
    chain = _chain_frame([(7550, "C", 0), (7560, "P", 0)])
    assert gen._max_pain(chain) is None


def test_compute_gex_levels_walls_flip_maxpain():
    # call_gex peaks at 7570 (1769); |put_gex| peaks at 7550 (1444); total_gex flips sign 7550->7555.
    g = _gex_frame([(7550, 100, -1444), (7555, 200, -100), (7560, 500, -50), (7570, 1769, -200)])
    chain = _chain_frame([(7560, "C", 50), (7560, "P", 50), (7555, "C", 10), (7555, "P", 10)])
    levels = gen.compute_gex_levels(g, chain, spot=7558.0)
    by_kind = {lv.kind: lv for lv in levels}
    assert by_kind["call_wall"].price == pytest.approx(7570.0)  # max call_gex
    assert by_kind["put_wall"].price == pytest.approx(7550.0)  # max |put_gex|
    # dominant wall = larger |GEX| (call 1769 > put 1444) -> call=1.0, put normalised within pair
    assert by_kind["call_wall"].strength == pytest.approx(1.0)
    assert by_kind["put_wall"].strength == pytest.approx(1444.0 / 1769.0, abs=1e-6)
    assert "gamma_flip" in by_kind
    assert "max_pain" in by_kind


# --- KDE extraction against the canonical indicator ---------------------------


def test_compute_kde_levels_matches_indicator_metadata_at_last_bar():
    from optionsr.indicators.tsp.kde_support_resistance import KdeSupportResistance

    df = _synthetic_ohlc(600)
    ind = KdeSupportResistance()
    res = ind.compute(df)
    t = len(df) - 1
    expected: list[tuple[str, str, float]] = []
    for j in range(1, ind.params.levels_per_side + 1):
        p = res.metadata[f"r{j}_price"].iloc[t]
        if pd.notna(p):
            expected.append((f"R{j}", "kde_resistance", round(float(p), 4)))
    for j in range(1, ind.params.levels_per_side + 1):
        p = res.metadata[f"s{j}_price"].iloc[t]
        if pd.notna(p):
            expected.append((f"S{j}", "kde_support", round(float(p), 4)))

    got = [(lv.name, lv.kind, round(lv.price, 4)) for lv in gen.compute_kde_levels(df)]
    assert got == expected
    # and this synthetic frame must actually exercise the non-empty path
    assert got, "expected the KDE indicator to latch at least one level on the synthetic frame"
    for lv in gen.compute_kde_levels(df):
        assert lv.strength is None or 0.0 < lv.strength <= 1.0


# --- fail-loud capture reads --------------------------------------------------


def test_read_capture_missing_partition_raises(tmp_path):
    with pytest.raises(gen.CaptureUnavailableError, match="no gex capture partition"):
        gen._read_capture("gex", tmp_path, dt.date(2026, 6, 4), 4)


def test_read_capture_stale_partition_raises(tmp_path):
    pdir = tmp_path / "gex"
    pdir.mkdir()
    _gex_frame([(7550, 1, -1)]).to_parquet(pdir / "date=2020-01-01.parquet")
    with pytest.raises(gen.CaptureUnavailableError, match="stale|before as-of"):
        gen._read_capture("gex", tmp_path, dt.date(2026, 6, 4), 4)


def test_read_capture_fresh_partition_returns(tmp_path):
    pdir = tmp_path / "gex"
    pdir.mkdir()
    _gex_frame([(7550, 1, -1)]).to_parquet(pdir / "date=2026-06-04.parquet")
    out = gen._read_capture("gex", tmp_path, dt.date(2026, 6, 4), 4)
    assert len(out) == 1


# --- end-to-end orchestration (injected frames, tmp output) -------------------


def test_generate_end_to_end_writes_csv_and_thinkscript(tmp_path):
    res = gen.generate(
        as_of=dt.date(2026, 6, 4),
        tos_out=tmp_path / "tos",
        spx_df=_synthetic_ohlc(600),
        gex_df=_gex_frame([(7550, 100, -400), (7560, 500, -50), (7570, 1769, -1444)]),
        chain_df=_chain_frame([(7560, "C", 50), (7560, "P", 50)]),
        write=True,
    )
    csv_path = tmp_path / "tos" / "SPX_levels_2026-06-04.csv"
    ts_path = tmp_path / "tos" / "OptionsRR_SPX_Levels_2026-06-04.ts"
    assert csv_path.is_file() and ts_path.is_file()
    assert gen.HONEST_LABEL in ts_path.read_text()
    assert ts_path.read_text().startswith("# OptionsRR_SPX_Levels — GENERATED")
    assert csv_path.read_text().splitlines()[0] == "level,kind,strength"
    # the GEX walls must be present in the output levels
    kinds = {lv.kind for lv in res["levels"]}
    assert {"call_wall", "put_wall"} <= kinds
