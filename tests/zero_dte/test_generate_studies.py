"""Hermetic golden tests for the OptionsRR_MarketState + TradeAssistant ThinkScript
generators (mirrors the levels-generator golden pattern; no network).
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte"
_GOLDEN = Path(__file__).resolve().parent / "golden"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


ms = _load("generate_marketstate_under_test", "generate_marketstate.py")
ta = _load("generate_trade_assistant_under_test", "generate_trade_assistant.py")


# --- MarketState -------------------------------------------------------------


def test_marketstate_matches_golden():
    text = ms.render_thinkscript(rv_lo_cut=0.0770, rv_hi_cut=0.1230, as_of=dt.date(2026, 6, 3))
    assert text == (_GOLDEN / "marketstate_sample.ts").read_text()


def test_marketstate_bakes_cuts_and_regime_selector():
    text = ms.render_thinkscript(rv_lo_cut=0.0770, rv_hi_cut=0.1230, as_of=dt.date(2026, 6, 3))
    assert ms.HONEST_LABEL in text
    assert "input rvLoCut = 0.0770;" in text and "input rvHiCut = 0.1230;" in text
    # the regime bin must drive the EXIT_PLAYBOOK page selection (the suite's point)
    assert 'REGIME BIN: " + volName + "-vol / " + trendName' in text
    assert "EXIT_PLAYBOOK page: " in text
    # all five regime reads present
    for label in ("TREND:", "VOL:", "SQUEEZE", "PARTICIP:", "BIAS:"):
        assert label in text
    # VIX context + SPY volume (I:SPX has none) + multi-TF squeeze aggregations
    assert 'close("VIX"' in text and 'volume("SPY"' in text
    assert "AggregationPeriod.FOUR_HOURS" in text and "AggregationPeriod.THIRTY_MIN" in text


def test_marketstate_generate_writes_dated_file(tmp_path):
    res = ms.generate(
        rv_lo_cut=0.08, rv_hi_cut=0.12, as_of=dt.date(2026, 6, 3), tos_out=tmp_path, write=True
    )
    assert res["path"].name == "OptionsRR_MarketState_2026-06-03.ts"
    assert res["path"].read_text().startswith("# OptionsRR_MarketState — GENERATED")


# --- TradeAssistant ----------------------------------------------------------


def test_trade_assistant_matches_golden():
    assert ta.render_thinkscript() == (_GOLDEN / "trade_assistant_sample.ts").read_text()


def test_trade_assistant_target_stop_counters_alerts():
    text = ta.render_thinkscript(target_pts=10.0)
    assert ta.HONEST_LABEL in text
    # inputs the operator sets
    assert "input entry_price = 0.0;" in text and "input direction = {default long, short};" in text
    # +10 target line, stop line, entry line
    assert "plot Target =" in text and "plot Stop =" in text and "plot Entry =" in text
    # minute-in-trade with the 10-min and 60-min marks
    assert "mins >= 10" in text and "mins >= 60" in text and "HARD MAX" in text
    # touch alerts on target + stop + the 60-min flatten
    assert text.count("Alert(") == 3
    assert "TARGET touched" in text and "STOP touched" in text


def test_trade_assistant_target_pts_parameterised():
    assert "+15.00-pt target" in ta.render_thinkscript(target_pts=15.0)
