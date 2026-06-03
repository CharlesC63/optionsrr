"""PR-Sleeve-A-Beta-Alpha-Disambiguation — is U0 timing alpha or long-equity beta?

DIAGNOSTIC, not a strategy: no LOCK, no charter/registry mutation, 0 promotable
trials, N unchanged. Placebo draws are a null distribution, not trials. The
final gate on the trend-direction family.

Re-bases EVERY strategy/benchmark onto one comparable convention — a daily
equal-weight portfolio return series, flat days = 0, Sharpe = mean/std·√252,
time-in-market reported — over the same window (2021-01→2026-05) and 23 ETFs,
4 bps round-trip (frozen). Six pre-registered reads:
  U0  take-all bull_aligned-onset, long to triple-barrier exit (re-based)
  B1  buy-and-hold (equal-weight 23 ETFs; SPY alone reported too)
  B2  regime overlay (long while bull_aligned==1; cost at regime entry/exit)
  Placebo-U  random entry timing, matched counts (1,000 draws, seed=7)
  Placebo-R  random entry from in-regime days only (1,000 draws, seed=7)
  beta regression  OLS U0 ~ SPY → beta, Jensen alpha, NW(5) alpha t-stat

Usage: PYTHONPATH=src .venv/bin/python scripts/sleeve_A/run_beta_alpha_diagnostic.py
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.adjusted import load_adjusted_ohlcv
from optionsr.indicators.ema_fib_stack import EmaFibStack
from optionsr.lib.afml.labels import triple_barrier_labels
from optionsr.sleeves.A.beta_alpha import (
    DEFAULT_RT_COST,
    Position,
    contiguous_runs,
    daily_portfolio_returns,
    ols_beta_alpha,
    placebo_sharpes,
    sharpe,
)
from optionsr.sleeves.A.events import (
    EMA_FIB_BURN_IN,
    PT,
    SL,
    VERT_BARS,
    VOL_SPAN,
    attach_triple_barrier_exits,
    compute_bull_onset_events,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23

ART = Path("optionsr_logs/sleeve_A_trend_metalabel")
START = dt.date(2021, 1, 1)
END = dt.date(2026, 5, 20)
N_DRAWS = 1000
SEED = 7
OHLCV = ["open", "high", "low", "close", "volume"]


def _fail_s3():
    raise RuntimeError("S3 access attempted — diagnostic is cache-only")


def _build_grid_arrays(panel: pd.DataFrame, tickers: list[str]):
    """Per-ticker grid-aligned arrays: returns, bull mask, exit-pos map, eligibility."""
    # Global grid = sorted union of all tickers' trading days in the window.
    all_dates: set[pd.Timestamp] = set()
    bars_by_ticker: dict[str, pd.DataFrame] = {}
    for tk in tickers:
        bars = panel.xs(tk, level="ticker").dropna(subset=OHLCV).sort_index()
        bars.index = pd.DatetimeIndex(bars.index).normalize()
        bars_by_ticker[tk] = bars
        all_dates.update(bars.index)
    grid = pd.DatetimeIndex(sorted(all_dates))
    n = len(grid)
    gpos = {d: i for i, d in enumerate(grid)}

    ret_grid: dict[str, np.ndarray] = {}
    bull_grid: dict[str, np.ndarray] = {}
    exit_grid: dict[str, np.ndarray] = {}
    elig_unif: dict[str, np.ndarray] = {}
    elig_reg: dict[str, np.ndarray] = {}

    for tk in tickers:
        bars = bars_by_ticker[tk]
        bdates = bars.index
        bar_gp = np.array([gpos[d] for d in bdates], dtype=int)
        close = bars["close"].astype(float)
        nb = len(bdates)

        r = np.full(n, np.nan)
        r[bar_gp] = close.pct_change().to_numpy()  # first bar → NaN
        ret_grid[tk] = r

        stacks = EmaFibStack().compute(bars[["close"]])
        bull = (
            pd.Series({ts: bool(s.bull_aligned) for ts, s in stacks.items()})
            .reindex(bdates)
            .fillna(False)
            .to_numpy()
        )
        bull[:EMA_FIB_BURN_IN] = False
        bg = np.zeros(n, dtype=bool)
        bg[bar_gp] = bull
        bull_grid[tk] = bg

        vol = close.pct_change().ewm(span=VOL_SPAN).std()
        labels = triple_barrier_labels(
            pd.DataFrame({"close": close.to_numpy()}, index=bdates),
            pt=PT,
            sl=SL,
            vert=VERT_BARS,
            vol=vol,
        )
        t_exit = labels["t_exit"].to_numpy()
        arange_b = np.arange(nb)
        exit_bar = np.where(t_exit >= 0, arange_b + t_exit, arange_b + VERT_BARS)
        exit_bar = np.minimum(exit_bar, nb - 1)
        observable = (arange_b + VERT_BARS) <= (nb - 1)  # vertical barrier within data

        eg = np.full(n, -1, dtype=int)
        eg[bar_gp] = bar_gp[exit_bar]  # entry grid pos → exit grid pos
        exit_grid[tk] = eg

        elig_bar_gp = bar_gp[observable]
        elig_unif[tk] = elig_bar_gp
        elig_reg[tk] = elig_bar_gp[bg[elig_bar_gp]]

    return grid, gpos, ret_grid, bull_grid, exit_grid, elig_unif, elig_reg


def _events_to_positions(events: pd.DataFrame, gpos: dict) -> tuple[list[Position], dict[str, int]]:
    positions: list[Position] = []
    counts: dict[str, int] = {}
    for _, ev in events.iterrows():
        tk = str(ev["ticker"]).upper()
        e = gpos.get(pd.Timestamp(ev["trade_date"]).normalize())
        x = gpos.get(pd.Timestamp(ev["exit_date"]).normalize())
        if e is None or x is None:
            continue
        positions.append((tk, int(e), int(x)))
        counts[tk] = counts.get(tk, 0) + 1
    return positions, counts


def _read(name: str, port: np.ndarray, tim: float, extra: dict | None = None) -> dict:
    d = {
        "name": name,
        "daily_sharpe": sharpe(port),
        "time_in_market": tim,
        "mean_daily": float(np.nanmean(port)),
        "n_days": int(len(port)),
    }
    if extra:
        d.update(extra)
    return d


def main() -> None:
    ART.mkdir(parents=True, exist_ok=True)
    tickers = list(PILOT_UNIVERSE_23)
    # Split-ADJUSTED OHLCV: every read here (daily returns, EMA-fib regime,
    # triple-barrier exits, onset events, benchmarks) compares prices across
    # time, so all of it uses the adjusted series. (PR-Data-Split-Adjustment.)
    panel = load_adjusted_ohlcv(
        tickers,
        start=START,
        end=END,
        cache_dir=Path("data/cache/massive"),
        client_factory=_fail_s3,
    )
    grid, gpos, ret_grid, bull_grid, exit_grid, elig_unif, elig_reg = _build_grid_arrays(
        panel, tickers
    )
    n = len(grid)

    # --- U0: take-all onset events, long to triple-barrier exit -------------
    onsets = compute_bull_onset_events(panel, tickers)
    events = attach_triple_barrier_exits(onsets, panel)
    u0_positions, counts = _events_to_positions(events, gpos)
    u0_port, u0_tim = daily_portfolio_returns(u0_positions, ret_grid, n, rt_cost=DEFAULT_RT_COST)

    # --- B1: buy-and-hold (equal-weight 23 ETFs; SPY alone) -----------------
    bh_positions = [(tk, 0, n - 1) for tk in tickers]
    b1_port, b1_tim = daily_portfolio_returns(bh_positions, ret_grid, n, rt_cost=0.0)
    spy_port, spy_tim = daily_portfolio_returns([("SPY", 0, n - 1)], ret_grid, n, rt_cost=0.0)

    # --- B2: regime overlay (long while bull_aligned==1) --------------------
    # Leak-free: a run of bull_aligned True on grid days [s..e] means "be long
    # tomorrow whenever in-regime today", so the held days are (s, e+1] — i.e.
    # we hold INTO the regime-break day e+1 (bull[e] was True at the close-of-e
    # decision) and eat that day's move. Earning only (s, e] would skip the
    # break-day loss using future knowledge that bull[e+1] turns False.
    b2_positions: list[Position] = []
    for tk in tickers:
        for s, e in contiguous_runs(bull_grid[tk]):
            b2_positions.append((tk, int(s), int(min(e + 1, n - 1))))
    b2_port, b2_tim = daily_portfolio_returns(b2_positions, ret_grid, n, rt_cost=DEFAULT_RT_COST)

    # --- Placebos (1,000 draws, seed=7) -------------------------------------
    plac_u = placebo_sharpes(
        tickers=tickers,
        ret_grid=ret_grid,
        exit_pos_by_ticker=exit_grid,
        eligible_by_ticker=elig_unif,
        counts_by_ticker=counts,
        n_days=n,
        n_draws=N_DRAWS,
        seed=SEED,
    )
    plac_r = placebo_sharpes(
        tickers=tickers,
        ret_grid=ret_grid,
        exit_pos_by_ticker=exit_grid,
        eligible_by_ticker=elig_reg,
        counts_by_ticker=counts,
        n_days=n,
        n_draws=N_DRAWS,
        seed=SEED,
    )
    u0_sh = sharpe(u0_port)
    pct_u = float((plac_u <= u0_sh).mean() * 100.0)
    pct_r = float((plac_r <= u0_sh).mean() * 100.0)

    # --- Beta regression: U0 ~ SPY ------------------------------------------
    ba = ols_beta_alpha(u0_port, ret_grid["SPY"])

    # --- Frozen verdict tree ------------------------------------------------
    b1_sh = sharpe(b1_port)
    b2_sh = sharpe(b2_port)
    timing_alpha = pct_u >= 95.0 and ba.alpha_tstat >= 2.0 and u0_sh > b1_sh
    regime = pct_u >= 95.0 and pct_r <= 80.0 and b2_sh > b1_sh
    beta = (pct_u < 95.0) or (ba.alpha_tstat < 2.0 and abs(u0_sh - b1_sh) < 0.25)
    if timing_alpha:
        verdict = "TIMING_ALPHA"
    elif regime:
        verdict = "REGIME_NOT_ONSET"
    elif beta:
        verdict = "BETA"
    else:
        verdict = "MIXED_MARGINAL"

    reads = [
        _read(
            "U0_onset_takeall",
            u0_port,
            u0_tim,
            {
                "placebo_u_pctile": pct_u,
                "placebo_r_pctile": pct_r,
                "n_positions": len(u0_positions),
            },
        ),
        _read("B1_buy_and_hold_eqw23", b1_port, b1_tim),
        _read("B1_SPY_alone", spy_port, spy_tim),
        _read("B2_regime_overlay", b2_port, b2_tim, {"n_runs": len(b2_positions)}),
        {
            "name": "PlaceboU_uniform",
            "n_draws": N_DRAWS,
            "seed": SEED,
            "sharpe_mean": float(plac_u.mean()),
            "sharpe_std": float(plac_u.std(ddof=1)),
            "sharpe_p50": float(np.percentile(plac_u, 50)),
            "sharpe_p95": float(np.percentile(plac_u, 95)),
            "u0_pctile": pct_u,
        },
        {
            "name": "PlaceboR_in_regime",
            "n_draws": N_DRAWS,
            "seed": SEED,
            "sharpe_mean": float(plac_r.mean()),
            "sharpe_std": float(plac_r.std(ddof=1)),
            "sharpe_p50": float(np.percentile(plac_r, 50)),
            "sharpe_p95": float(np.percentile(plac_r, 95)),
            "sharpe_p80": float(np.percentile(plac_r, 80)),
            "u0_pctile": pct_r,
        },
        {
            "name": "beta_regression",
            "beta": ba.beta,
            "alpha_daily": ba.alpha_daily,
            "alpha_annual": ba.alpha_annual,
            "alpha_tstat": ba.alpha_tstat,
            "n_obs": ba.n_obs,
            "method": ba.method,
        },
    ]
    out = {
        "as_of": str(dt.datetime.now(tz=dt.UTC)),
        "diagnostic": True,
        "advances": False,
        "window": f"{START}..{END}",
        "n_grid_days": n,
        "n_tickers": len(tickers),
        "round_trip_cost_bps": 4.0,
        "convention": "daily equal-weight, flat=0, Sharpe=mean/std*sqrt(252)",
        "verdict": verdict,
        "u0_daily_sharpe": u0_sh,
        "b1_eqw23_sharpe": b1_sh,
        "b2_regime_sharpe": b2_sh,
        "spy_sharpe": sharpe(spy_port),
        "reads": reads,
    }
    (ART / "beta_alpha_results.json").write_text(json.dumps(out, indent=2, default=str))

    print(f"grid_days={n} u0_positions={len(u0_positions)} verdict={verdict}")
    print(
        f"U0 daily Sharpe={u0_sh:.3f} (TiM {u0_tim:.1%}) | B1 eqw23={b1_sh:.3f} | "
        f"SPY={sharpe(spy_port):.3f} | B2 regime={b2_sh:.3f} (TiM {b2_tim:.1%})"
    )
    print(
        f"Placebo-U: U0 pctile={pct_u:.1f} (p95={np.percentile(plac_u,95):.3f}, "
        f"mean={plac_u.mean():.3f}) | Placebo-R: U0 pctile={pct_r:.1f} "
        f"(p80={np.percentile(plac_r,80):.3f})"
    )
    print(
        f"beta={ba.beta:.3f} alpha_annual={ba.alpha_annual:.4f} alpha_t={ba.alpha_tstat:.2f} ({ba.method})"
    )
    print(f"wrote {ART/'beta_alpha_results.json'}")


if __name__ == "__main__":
    main()
