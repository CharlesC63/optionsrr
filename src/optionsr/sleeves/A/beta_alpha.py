"""Beta-vs-alpha disambiguation primitives for the Sleeve-A trend signal.

DIAGNOSTIC support code (advances nothing). Re-bases every strategy and
benchmark onto ONE comparable convention: a **daily equal-weight portfolio
return series** over a fixed grid, flat days = 0, Sharpe = mean/std·√252, with
**time-in-market** reported alongside. This is the only way U0 (the take-all
``bull_aligned``-onset signal) can be compared to buy-and-hold or to a placebo
null — PR #102's per-event annualization cannot.

Pieces (all pure / testable; no data or network):
  * ``sharpe`` — daily √252 Sharpe.
  * ``daily_portfolio_returns`` — the universal builder: a list of positions
    (ticker, entry_date, exit_date) → daily equal-weight portfolio return +
    time-in-market. 4 bps round-trip is split 2 bps onto the first holding day
    and 2 bps onto the last (entry/exit slippage). Used identically for U0,
    the buy-and-hold and regime-overlay benchmarks (one span per ticker), and
    every placebo draw.
  * ``placebo_sharpes`` — the two pre-registered null samplers (uniform vs
    in-regime), parameterised by an entry-eligibility mask. 1,000 draws.
  * ``ols_beta_alpha`` — OLS of strategy daily returns on SPY with a
    Newey-West HAC (Bartlett, lags=5) covariance for the alpha t-stat.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = [
    "BetaAlpha",
    "Position",
    "daily_portfolio_returns",
    "ols_beta_alpha",
    "placebo_sharpes",
    "sharpe",
]

TRADING_DAYS = 252
DEFAULT_RT_COST = 0.0004  # 4 bps round-trip (FROZEN, PR #102)

# A position is (ticker, entry grid-position, exit grid-position) in the global
# daily grid; it earns the ticker's close-to-close returns on (entry, exit].
Position = tuple[str, int, int]


def sharpe(daily: np.ndarray, *, periods: int = TRADING_DAYS) -> float:
    """Annualised Sharpe of a daily return series (mean/std·√periods)."""
    r = np.asarray(daily, dtype=float)
    r = r[np.isfinite(r)]
    if r.size < 2:
        return 0.0
    sd = float(np.std(r, ddof=1))
    if sd < 1e-15:
        return 0.0
    return float(np.mean(r) / sd * np.sqrt(periods))


def daily_portfolio_returns(
    positions: list[Position],
    ret_grid: dict[str, np.ndarray],
    n_days: int,
    *,
    rt_cost: float = DEFAULT_RT_COST,
) -> tuple[np.ndarray, float]:
    """Daily equal-weight portfolio return + time-in-market for a position set.

    Args:
        positions: ``(ticker, entry_pos, exit_pos)`` in global grid positions.
            Earns ``ret_grid[ticker]`` on grid days ``(entry_pos, exit_pos]``.
        ret_grid: ticker → close-to-close daily returns aligned to the grid
            (NaN where the ticker has no bar that day; skipped in the mean).
        n_days: length of the grid.
        rt_cost: round-trip cost; 2 bps charged on the first holding day, 2 bps
            on the last (entry/exit slippage).

    Returns:
        ``(daily_return[n_days], time_in_market_fraction)``. Days with no open
        position (or all-NaN) are 0.
    """
    sum_arr = np.zeros(n_days, dtype=float)
    cnt_arr = np.zeros(n_days, dtype=float)
    half = rt_cost / 2.0
    for ticker, e, x in positions:
        if x <= e:
            continue
        r = ret_grid[ticker][e + 1 : x + 1].astype(float).copy()
        if r.size == 0:
            continue
        if r.size == 1:
            r[0] -= rt_cost
        else:
            r[0] -= half
            r[-1] -= half
        idx = np.arange(e + 1, x + 1)
        mask = np.isfinite(r)
        sum_arr[idx[mask]] += r[mask]
        cnt_arr[idx[mask]] += 1.0
    active = cnt_arr > 0
    port = np.where(active, sum_arr / np.where(active, cnt_arr, 1.0), 0.0)
    time_in_market = float(active.mean()) if n_days else 0.0
    return port, time_in_market


def placebo_sharpes(
    *,
    tickers: list[str],
    ret_grid: dict[str, np.ndarray],
    exit_pos_by_ticker: dict[str, np.ndarray],
    eligible_by_ticker: dict[str, np.ndarray],
    counts_by_ticker: dict[str, int],
    n_days: int,
    n_draws: int,
    seed: int,
    rt_cost: float = DEFAULT_RT_COST,
) -> np.ndarray:
    """Null distribution of daily Sharpes under random entry timing.

    Each draw samples, per ticker, ``counts_by_ticker[t]`` entry grid-positions
    (without replacement) from ``eligible_by_ticker[t]`` (the eligibility mask
    selects the uniform vs in-regime placebo), maps each to its triple-barrier
    exit via ``exit_pos_by_ticker``, builds the daily portfolio, and records its
    Sharpe. Single ``default_rng(seed)`` advanced across all draws.
    """
    rng = np.random.default_rng(seed)
    out = np.empty(n_draws, dtype=float)
    for d in range(n_draws):
        positions: list[Position] = []
        for tk in tickers:
            elig = eligible_by_ticker[tk]
            k = counts_by_ticker.get(tk, 0)
            if k == 0 or elig.size == 0:
                continue
            k = min(k, elig.size)
            entries = rng.choice(elig, size=k, replace=False)
            exits = exit_pos_by_ticker[tk][entries]
            for e, x in zip(entries.tolist(), exits.tolist(), strict=True):
                positions.append((tk, int(e), int(x)))
        port, _ = daily_portfolio_returns(positions, ret_grid, n_days, rt_cost=rt_cost)
        out[d] = sharpe(port)
    return out


@dataclass(frozen=True, slots=True)
class BetaAlpha:
    beta: float
    alpha_daily: float
    alpha_annual: float
    alpha_tstat: float
    n_obs: int
    method: str


def ols_beta_alpha(y: np.ndarray, x: np.ndarray, *, nw_lags: int = 5) -> BetaAlpha:
    """OLS ``y = a + b·x`` with Newey-West HAC (Bartlett, lags) alpha t-stat.

    ``y`` = strategy daily returns, ``x`` = SPY daily returns (jointly finite).
    Alpha is annualised ×252. HAC implemented manually (statsmodels optional).
    """
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    m = np.isfinite(y) & np.isfinite(x)
    y, x = y[m], x[m]
    n = y.size
    if n < nw_lags + 2:
        return BetaAlpha(float("nan"), float("nan"), float("nan"), float("nan"), n, "insufficient")
    xmat = np.column_stack([np.ones(n), x])
    xtx_inv = np.linalg.inv(xmat.T @ xmat)
    coef = xtx_inv @ (xmat.T @ y)  # [alpha, beta]
    resid = y - xmat @ coef
    xu = xmat * resid[:, None]
    s = xu.T @ xu  # lag 0
    for lag in range(1, nw_lags + 1):
        w = 1.0 - lag / (nw_lags + 1.0)
        g = xu[lag:].T @ xu[:-lag]
        s += w * (g + g.T)
    cov = xtx_inv @ s @ xtx_inv
    se_alpha = float(np.sqrt(cov[0, 0]))
    alpha = float(coef[0])
    return BetaAlpha(
        beta=float(coef[1]),
        alpha_daily=alpha,
        alpha_annual=alpha * TRADING_DAYS,
        alpha_tstat=alpha / se_alpha if se_alpha > 0 else float("nan"),
        n_obs=n,
        method=f"Newey-West HAC (Bartlett, lags={nw_lags}); statsmodels unavailable",
    )


# --- position builders for the benchmarks -----------------------------------


def contiguous_runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Return [(start_pos, end_pos), ...] of contiguous True runs in ``mask``.

    Used for the regime overlay (B2): each contiguous ``bull_aligned`` run is one
    held position (cost at run entry/exit only). ``end_pos`` is the last True
    index (inclusive).
    """
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return []
    idx = np.flatnonzero(m)
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate([[idx[0]], idx[breaks + 1]])
    ends = np.concatenate([idx[breaks], [idx[-1]]])
    return list(zip(starts.tolist(), ends.tolist(), strict=True))
