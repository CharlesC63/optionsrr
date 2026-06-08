"""Truncation-invariance probe for the 9 indicators / 73 sub-parts.

Causality test (PR-Indicator-Verification Task 3): for a causal indicator, the
value at bar t computed on data[0..t] MUST equal the value at bar t computed on
the full series. Any sub-part whose value at t changes when future bars are
appended uses look-ahead (centered windows, full-sample normalization, forward
indexing). This is a mechanical probe run standalone to gather the evidence
that the pytest suite then enforces.

Run: PYTHONPATH=src .venv/bin/python scripts/indicator_verification/truncation_probe.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators import (
    B3Ensemble,
    EmaFibStack,
    HiLoPro,
    MomentumContinuation,
    QuantPivots,
    ReadyAimFire,
    ReversalSignals,
    SqueezeUltra,
    TenXBars,
)
from optionsr.indicators._base import IndicatorResult


def synthetic_ohlcv(n: int = 800, seed: int = 7) -> pd.DataFrame:
    """Mixed regime: up-trend, draw-down, chop — enough to fire every indicator."""
    rng = np.random.default_rng(seed)
    # three regimes stitched together so trend/reversal/capitulation all trigger
    seg = n // 3
    up = np.linspace(100, 180, seg)
    down = np.linspace(180, 110, seg)
    chop = 110 + np.cumsum(rng.normal(0, 1.0, n - 2 * seg)) * 0.3
    base = np.concatenate([up, down, chop])
    close = base + rng.normal(0, 0.8, n)
    close = np.maximum(close, 5.0)
    high = close + rng.uniform(0.3, 1.5, n)
    low = close - rng.uniform(0.3, 1.5, n)
    open_ = close + rng.normal(0, 0.4, n)
    volume = rng.integers(8e5, 3e6, n).astype(float)
    idx = pd.date_range("2021-01-01", periods=n, freq="B")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


# --- adapters: each returns {sub_part_name: pd.Series} of numeric per-bar values --


def _numeric_series_from_result(res: IndicatorResult) -> dict[str, pd.Series]:
    out: dict[str, pd.Series] = {}
    v = res.values
    if pd.api.types.is_numeric_dtype(v):
        out["values"] = v.astype(float)
    elif pd.api.types.is_bool_dtype(v):
        out["values"] = v.astype(float)
    for k, m in res.metadata.items():
        if isinstance(m, pd.Series):
            if pd.api.types.is_numeric_dtype(m):
                out[k] = m.astype(float)
            elif pd.api.types.is_bool_dtype(m):
                out[k] = m.astype(float)
    return out


def adapt_standard(cls):
    def _a(df):
        return _numeric_series_from_result(cls().compute(df))

    return _a


def adapt_ema_fib_stack(df):
    stacks = EmaFibStack().compute(df)
    idx = list(stacks.keys())
    rows = list(stacks.values())
    out: dict[str, pd.Series] = {}
    for lb in (8, 13, 21, 34, 55, 89):
        out[f"ema_{lb}"] = pd.Series([r.emas.get(lb, np.nan) for r in rows], index=idx)
    for fld in ("all_rising", "all_falling", "bull_aligned", "bear_aligned"):
        out[fld] = pd.Series([float(getattr(r, fld)) for r in rows], index=idx)
    return out


def adapt_b3(df):
    scores = B3Ensemble().compute(df)
    idx = list(scores.keys())
    rows = list(scores.values())
    out: dict[str, pd.Series] = {}
    out["ensemble_score"] = pd.Series([r.ensemble_score for r in rows], index=idx)
    out["gate_iv_rank"] = pd.Series([r.gate_iv_rank for r in rows], index=idx)
    out["gate_sector_breadth"] = pd.Series([r.gate_sector_breadth for r in rows], index=idx)
    # components_by_lookback[lb][component]
    lbs = sorted(rows[0].components_by_lookback.keys()) if rows else []
    comps = sorted(rows[0].components_by_lookback[lbs[0]].keys()) if lbs else []
    for lb in lbs:
        for c in comps:
            out[f"{c}_{lb}"] = pd.Series([r.components_by_lookback[lb][c] for r in rows], index=idx)
    return out


ADAPTERS = {
    "squeeze_ultra": adapt_standard(SqueezeUltra),
    "ready_aim_fire": adapt_standard(ReadyAimFire),
    "hi_lo_pro": adapt_standard(HiLoPro),
    "momentum_continuation": adapt_standard(MomentumContinuation),
    "quant_pivots": adapt_standard(QuantPivots),
    "ten_x_bars": adapt_standard(TenXBars),
    "reversal_signals": adapt_standard(ReversalSignals),
    "ema_fib_stack": adapt_ema_fib_stack,
    "b3_ensemble": adapt_b3,
}


def probe(n: int = 800, cut_positions=(400, 520, 640, 760), tol: float = 1e-6):
    df = synthetic_ohlcv(n)
    results = []
    for ind, adapt in ADAPTERS.items():
        full = adapt(df)
        # full value at each cut position, per sub-part
        for name, fseries in full.items():
            max_abs = 0.0
            n_compared = 0
            for t in cut_positions:
                ts = df.index[t]
                full_v = fseries.get(ts, np.nan)
                trunc = adapt(df.iloc[: t + 1])
                tser = trunc.get(name)
                if tser is None or ts not in tser.index:
                    continue
                trunc_v = tser.loc[ts]
                if pd.isna(full_v) and pd.isna(trunc_v):
                    continue
                if pd.isna(full_v) != pd.isna(trunc_v):
                    max_abs = max(max_abs, np.inf)
                    n_compared += 1
                    continue
                max_abs = max(max_abs, abs(float(full_v) - float(trunc_v)))
                n_compared += 1
            verdict = "CAUSAL" if max_abs <= tol else "LOOK-AHEAD"
            if n_compared == 0:
                verdict = "no-overlap"
            results.append((ind, name, max_abs, n_compared, verdict))
    return results


def main():
    res = probe()
    by_ind: dict[str, list] = {}
    for r in res:
        by_ind.setdefault(r[0], []).append(r)
    n_subparts = len(res)
    n_lookahead = sum(1 for r in res if r[4] == "LOOK-AHEAD")
    print(
        f"=== truncation-invariance probe: {n_subparts} sub-parts, {n_lookahead} LOOK-AHEAD ===\n"
    )
    for ind, rows in by_ind.items():
        bad = [r for r in rows if r[4] == "LOOK-AHEAD"]
        flag = "  <-- LOOK-AHEAD" if bad else ""
        print(f"{ind}: {len(rows)} sub-parts, {len(bad)} look-ahead{flag}")
        for r in rows:
            mark = "  !!" if r[4] == "LOOK-AHEAD" else ("  ~" if r[4] == "no-overlap" else "")
            print(f"    {r[1]:42} maxΔ={r[2]:.3e}  n={r[3]}  {r[4]}{mark}")
        print()


if __name__ == "__main__":
    main()
