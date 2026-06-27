"""Pre-declared regime bins for the 0DTE visual-trading package (DESCRIPTIVE only).

NOT a thesis study, NO predictive claims. Two PRE-DECLARED regime dimensions, computed
from on-disk data only:

* **Vol regime** (primary): trailing-5-day I:SPX realized vol (annualised, population
  std x sqrt(252)) bucketed into terciles LOW / MID / HIGH against the **full 2y
  sample** RV distribution (the tercile cut RV-values are exported so the TOS
  MarketState study can hardcode them with an as-of date).
* **Trend regime** (secondary): the daily SPX SMA20/50 **stack** — UP = close > SMA20 >
  SMA50, DOWN = close < SMA20 < SMA50, FLAT otherwise.

Binding rule (the #113 lesson): regime bins drive *selection* of indicators and
*scaling* of exits — they NEVER re-fit indicator parameters. Bins are causal: the
regime IN EFFECT for a session is the one known at its open (prior daily close), so
the daily regime is shifted forward one session before it is attached to events.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators.tos._primitives import sma

RV_WINDOW = 5  # trailing realized-vol window (daily log returns)
SMA_FAST = 20
SMA_SLOW = 50
TRADING_DAYS = 252
VOL_BINS = ("LOW", "MID", "HIGH")
TREND_BINS = ("UP", "DOWN", "FLAT")


def daily_from_intraday(df_1m: pd.DataFrame) -> pd.DataFrame:
    """Collapse an intraday frame (``timestamp`` UTC col + OHLC) to daily ET-session
    OHLC. Returns columns ``date, open, high, low, close`` sorted by date."""
    et = pd.to_datetime(df_1m["timestamp"], utc=True).dt.tz_convert("America/New_York")
    work = df_1m.assign(_date=et.dt.date)
    g = work.groupby("_date", sort=True)
    daily = pd.DataFrame(
        {
            "date": list(g.groups.keys()),
            "open": g["open"].first().to_numpy(),
            "high": g["high"].max().to_numpy(),
            "low": g["low"].min().to_numpy(),
            "close": g["close"].last().to_numpy(),
        }
    )
    return daily.sort_values("date").reset_index(drop=True)


def realized_vol_5d(daily_close: pd.Series) -> pd.Series:
    """Trailing-5-day annualised realized vol (population std of daily log returns x
    sqrt(252)), matching the LOCK-010 sqrt(252) realized-vol convention."""
    log_ret = np.log(daily_close / daily_close.shift(1))
    return log_ret.rolling(RV_WINDOW).std(ddof=0) * np.sqrt(TRADING_DAYS)


def vol_tercile_cuts(rv: pd.Series) -> tuple[float, float]:
    """The (1/3, 2/3) RV-quantile cut values over the full sample — hardcodable."""
    valid = rv.dropna()
    return float(valid.quantile(1 / 3)), float(valid.quantile(2 / 3))


def vol_bin(rv_value: float, lo_cut: float, hi_cut: float) -> str:
    """LOW if rv <= lo_cut, HIGH if rv > hi_cut, else MID (NaN -> '')."""
    if not np.isfinite(rv_value):
        return ""
    if rv_value <= lo_cut:
        return "LOW"
    if rv_value > hi_cut:
        return "HIGH"
    return "MID"


def trend_bin(close: float, sma20: float, sma50: float) -> str:
    """UP = close>sma20>sma50, DOWN = close<sma20<sma50, FLAT otherwise (NaN -> '')."""
    if not (np.isfinite(close) and np.isfinite(sma20) and np.isfinite(sma50)):
        return ""
    if close > sma20 > sma50:
        return "UP"
    if close < sma20 < sma50:
        return "DOWN"
    return "FLAT"


@dataclass(frozen=True)
class RegimeModel:
    """Per-session regime labels + the exported (hardcodable) vol-tercile cut values."""

    sessions: pd.DataFrame  # date, vol_bin, trend_bin, rv, sma20, sma50 (regime AT OPEN)
    rv_lo_cut: float
    rv_hi_cut: float
    as_of: str  # ISO date of the last daily bar the cuts were computed from

    def assign(self, event_dates: np.ndarray) -> pd.DataFrame:
        """Map an array of event ET dates -> (vol_bin, trend_bin) via the session table."""
        key = self.sessions.set_index("date")
        vb = key["vol_bin"].reindex(event_dates).to_numpy()
        tb = key["trend_bin"].reindex(event_dates).to_numpy()
        return pd.DataFrame({"vol_bin": vb, "trend_bin": tb})


def build_regime_model(daily: pd.DataFrame) -> RegimeModel:
    """Build the causal per-session regime model from a daily OHLC frame.

    The regime IN EFFECT for a session is computed from the **prior** daily close
    (shift +1), so it is known at that session's open. The vol-tercile cuts are taken
    from the full RV sample (the 2y reference)."""
    close = daily["close"]
    rv = realized_vol_5d(close)
    lo_cut, hi_cut = vol_tercile_cuts(rv)
    sma20 = sma(close, SMA_FAST)
    sma50 = sma(close, SMA_SLOW)

    vb_close = [vol_bin(v, lo_cut, hi_cut) for v in rv]
    tb_close = [trend_bin(c, a, b) for c, a, b in zip(close, sma20, sma50, strict=True)]
    asof_close = pd.DataFrame(
        {
            "date": daily["date"],
            "vol_bin": vb_close,
            "trend_bin": tb_close,
            "rv": rv.to_numpy(),
            "sma20": sma20.to_numpy(),
            "sma50": sma50.to_numpy(),
        }
    )
    # Regime AT OPEN of session t = regime as-of close of t-1 (causal shift).
    sessions = asof_close.copy()
    for col in ("vol_bin", "trend_bin", "rv", "sma20", "sma50"):
        sessions[col] = asof_close[col].shift(1)
    sessions["vol_bin"] = sessions["vol_bin"].fillna("")
    sessions["trend_bin"] = sessions["trend_bin"].fillna("")
    as_of = str(daily["date"].iloc[-1]) if len(daily) else ""
    return RegimeModel(sessions=sessions, rv_lo_cut=lo_cut, rv_hi_cut=hi_cut, as_of=as_of)
