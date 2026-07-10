"""PR-Sleeve-A-Underlying-Diagnostic — decompose the Strategy-006 FAIL.

DIAGNOSTIC, not a strategy: advances nothing, mutates no charter/registry,
writes no LOCK, adds 0 promotable trials. Re-runs the EXACT 006 H1 primary +
features + meta-labeler, but swaps the economic instrument from the debit call
vertical to the **frictionless underlying** (delta-1) over the same holds, to
separate the meta-labeler's demonstrated ranking skill (AUC 0.656, path-IC
0.289) from the option structure's theta/spread drag.

Pre-registered design (frozen):
  * Reuse `events.py` (bull_aligned onset + triple-barrier exits) and
    `features.py` H1 set (94 indicator sub-parts + 7 S-IV; NO GEX).
  * Per event the return is the realized LONG underlying return (delta-1):
      read A: onset close -> triple-barrier exit close   (same hold as 006)
      read B: onset close -> full vertical barrier (vert=20 bars)  (horizon check)
  * Cost (FROZEN): 4 bps round-trip (2 bps each way). Not swept.
  * Meta-label = underlying net win (read A). RE-TRAIN the meta-labeler on this
    label (one model); read B re-scores the SAME taken events at the longer
    horizon.
  * Gate metrics (AUC/path-IC/Sharpe/DSR/skew/minBTL) reported FOR CONTINUITY
    ONLY at trial_count=2 (apples-to-apples with 006 H1) — a "pass" here is NOT
    an advancement (a delta-1 ETF position is not an options sleeve).

Usage: PYTHONPATH=src .venv/bin/python scripts/sleeve_A/run_underlying_diagnostic.py
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.adjusted import load_adjusted_ohlcv
from optionsr.sleeves.A.campaign import (
    compute_oos_predictions,
    run_baseline,
    score_hypothesis,
)
from optionsr.sleeves.A.events import (
    VERT_BARS,
    attach_triple_barrier_exits,
    compute_bull_onset_events,
)
from optionsr.sleeves.A.features import build_feature_matrix
from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23

ART = Path("optionsr_logs/sleeve_A_trend_metalabel")
START = dt.date(2021, 1, 1)
END = dt.date(2026, 5, 20)
ROUND_TRIP_COST = 0.0004  # 2 bps each way (FROZEN)
OHLCV = ["open", "high", "low", "close", "volume"]


def _fail_s3():
    raise RuntimeError("S3 access attempted — diagnostic is cache-only")


def _close_series(panel: pd.DataFrame) -> dict[str, pd.Series]:
    out: dict[str, pd.Series] = {}
    for tk in panel.index.get_level_values("ticker").unique():
        s = panel.xs(tk, level="ticker")["close"].dropna().sort_index()
        s.index = pd.DatetimeIndex(s.index).normalize()
        out[str(tk).upper()] = s
    return out


def _delta1_returns(events: pd.DataFrame, closes: dict[str, pd.Series]) -> pd.DataFrame:
    """Per-event gross long underlying returns: A (to tb-exit), B (to vert=20)."""
    rows = []
    for _, ev in events.iterrows():
        tk = str(ev["ticker"]).upper()
        s = closes.get(tk)
        t0 = pd.Timestamp(ev["trade_date"]).normalize()
        if s is None or t0 not in s.index:
            continue
        pos = s.index.get_loc(t0)
        if isinstance(pos, slice):
            continue
        c0 = float(s.iloc[pos])
        # A: triple-barrier exit close (asof handles holiday exit dates)
        cA = s.asof(pd.Timestamp(ev["exit_date"]).normalize())
        # B: full vertical barrier vert bars ahead
        posB = pos + VERT_BARS
        cB = float(s.iloc[posB]) if posB <= len(s) - 1 else np.nan
        if not (np.isfinite(c0) and c0 > 0 and pd.notna(cA) and np.isfinite(cB)):
            continue
        rows.append(
            {
                "ticker": tk,
                "trade_date": t0,
                "exit_date": pd.Timestamp(ev["exit_date"]).normalize(),
                "ret_A_gross": float(cA) / c0 - 1.0,
                "ret_B_gross": cB / c0 - 1.0,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    ART.mkdir(parents=True, exist_ok=True)
    tickers = list(PILOT_UNIVERSE_23)
    # Split-ADJUSTED OHLCV: this diagnostic is entirely delta-1 (events,
    # triple-barrier labels, underlying returns, indicator features) — every
    # consumer compares prices across time, so all of it uses the adjusted
    # series. No option sim here → no raw-spot path. (PR-Data-Split-Adjustment.)
    panel = load_adjusted_ohlcv(
        tickers,
        start=START,
        end=END,
        cache_dir=Path("data/cache/massive"),
        client_factory=_fail_s3,
    )

    # 1. Reuse 006 event machinery (deterministic; self-contained).
    onsets = compute_bull_onset_events(panel, tickers)
    events = attach_triple_barrier_exits(onsets, panel)

    # 2. Delta-1 underlying returns + frozen 4 bps round-trip cost.
    closes = _close_series(panel)
    rets = _delta1_returns(events, closes)
    rets["ret_A_net"] = rets["ret_A_gross"] - ROUND_TRIP_COST
    rets["ret_B_net"] = rets["ret_B_gross"] - ROUND_TRIP_COST
    rets = rets.sort_values("trade_date").reset_index(drop=True)
    rets["win_A"] = (rets["ret_A_net"] > 0).astype(int)
    rets["win_B"] = (rets["ret_B_net"] > 0).astype(int)

    # 3. H1 feature set (94 indicator sub-parts + 7 S-IV; NO GEX).
    feats = build_feature_matrix(rets[["ticker", "trade_date"]], panel, with_siv=True)
    feats = feats.reset_index(drop=True)

    ret_A = rets["ret_A_net"]
    ret_B = rets["ret_B_net"]
    win_A = rets["win_A"]
    win_B = rets["win_B"]

    # 4. Train ONE model on the underlying-win label (read A); score two reads.
    p_oos = compute_oos_predictions(feats, win_A, ret_A)

    # context: raw-signal take-all on the underlying (no meta-labeler)
    u0 = run_baseline(ret_A, win_A, rets, confluence_grade="double-stack")
    u0.name = "U0_underlying_takeall"

    read_a = score_hypothesis(
        "A_underlying_tb_exit",
        p_oos,
        win_A,
        ret_A,
        rets,
        trial_count=2,
        confluence_grade="double-stack",
    )
    read_b = score_hypothesis(
        "B_underlying_vert20",
        p_oos,
        win_B,
        ret_B,
        rets,
        trial_count=2,
        confluence_grade="double-stack",
    )

    rets.to_parquet(ART / "underlying_diag_returns.parquet", index=False)
    out = {
        "as_of": str(dt.datetime.now(tz=dt.UTC)),
        "diagnostic": True,
        "advances": False,
        "n_events": int(len(rets)),
        "round_trip_cost_bps": 4.0,
        "vert_bars": VERT_BARS,
        "n_features": int(feats.shape[1]),
        "results": [u0.to_dict(), read_a.to_dict(), read_b.to_dict()],
    }
    (ART / "underlying_diagnostic_results.json").write_text(json.dumps(out, indent=2, default=str))

    def _line(r) -> str:
        return (
            f"{r.name}: n={r.n_events} taken={r.n_taken} "
            f"win%={r.win_rate_taken:.3f} AUC={r.auc} pathIC={r.path_ic} "
            f"meanRet={r.mean_ret_taken:.5f} medRet={r.median_ret_taken:.5f} "
            f"Sharpe={r.post_cost_sharpe:.3f} DSR={r.dsr:.4f} skew={r.skew:.3f}"
        )

    print(f"events={len(rets)} features={feats.shape[1]}")
    print(_line(u0))
    print(_line(read_a))
    print(_line(read_b))
    print(f"wrote {ART/'underlying_diagnostic_results.json'}")


if __name__ == "__main__":
    main()
