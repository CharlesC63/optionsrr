"""Radar agent: assemble the SqueezeUltra-radar-style table rows.

Per ticker: squeeze tier, ideal-squeeze flag, TM score/label, RS percentile
vs SPY, 52-week range position, IV rank/percentile, and a simple regime tag.
The RS percentile and 52-week range position do not exist in the indicator
layer, so they are computed here from the same causal bar frames — trailing
windows only, so the research stack can reproduce every number
(`docs/architecture/discretionary_support.md` scanner rule).
"""

from __future__ import annotations

import pandas as pd

from optionsr.dashboard.backend.agents.market_data import BarHistory
from optionsr.dashboard.models.cards import IvCard, RadarRow, TechnicalCard

#: Trailing-return window (bars) for relative strength vs the benchmark.
RS_LOOKBACK_BARS = 63

#: 52-week channel window (bars).
RANGE_WINDOW_BARS = 252

#: Minimum bars before a 52-week range position is shown at all — below this
#: the channel is too short to honestly label "52W".
MIN_RANGE_BARS = 200

#: A ticker whose last cached bar trails the benchmark's by more than this
#: many calendar days is excluded from the cross-sectional RS rank (mixing
#: cache freshness would rank returns over different windows).
RS_MAX_STALENESS_DAYS = 7


def _trailing_return(frame: pd.DataFrame, lookback: int) -> float | None:
    closes = frame["close"].dropna()
    if len(closes) < lookback + 1:
        return None
    base = float(closes.iloc[-1 - lookback])
    if base <= 0:
        return None
    return float(closes.iloc[-1]) / base - 1.0


def compute_rs_percentiles(
    histories: dict[str, BarHistory], *, benchmark: str, lookback: int = RS_LOOKBACK_BARS
) -> dict[str, float]:
    """Cross-sectional percentile (0-100) of trailing return relative to SPY.

    Each ticker's trailing ``lookback``-bar return is divided through by the
    benchmark's; the ratios are then percentile-ranked across the scan
    universe. Returns an empty mapping when the benchmark has no data.
    """
    bench = histories.get(benchmark)
    if bench is None:
        return {}
    bench_last = bench.frame.index[-1]
    bench_ret = _trailing_return(bench.frame, lookback)
    if bench_ret is None or bench_ret <= -1.0:
        return {}
    ratios: dict[str, float] = {}
    for ticker, history in histories.items():
        # Align every return window to end at (or before) the benchmark's
        # last bar so mixed cache freshness never skews the rank; drop
        # tickers whose cache trails the benchmark too far.
        frame = history.frame.loc[:bench_last]
        if frame.empty or (bench_last - frame.index[-1]).days > RS_MAX_STALENESS_DAYS:
            continue
        ret = _trailing_return(frame, lookback)
        if ret is None:
            continue
        ratios[ticker] = (1.0 + ret) / (1.0 + bench_ret)
    if not ratios:
        return {}
    series = pd.Series(ratios)
    pct = series.rank(pct=True) * 100.0
    return {ticker: round(float(value), 1) for ticker, value in pct.items()}


def compute_range_position(
    frame: pd.DataFrame, *, window: int = RANGE_WINDOW_BARS, min_bars: int = MIN_RANGE_BARS
) -> float | None:
    """Position of the last close inside the trailing low/high channel, 0-100."""
    if len(frame) < min_bars:
        return None
    tail = frame.iloc[-window:]
    lo = float(tail["low"].min())
    hi = float(tail["high"].max())
    if hi <= lo:
        return None
    close = float(tail["close"].iloc[-1])
    return round(max(0.0, min(100.0, 100.0 * (close - lo) / (hi - lo))), 1)


def compute_regime_tag(frame: pd.DataFrame) -> str:
    """Simple MA-stack regime: bull / bear / mixed / unknown (insufficient bars)."""
    closes = frame["close"].dropna()
    if len(closes) < 200:
        return "unknown"
    close = float(closes.iloc[-1])
    sma50 = float(closes.rolling(50).mean().iloc[-1])
    sma200 = float(closes.rolling(200).mean().iloc[-1])
    if close > sma50 > sma200:
        return "bull"
    if close < sma50 < sma200:
        return "bear"
    return "mixed"


def build_rows(
    universe: list[str],
    histories: dict[str, BarHistory],
    technicals: dict[str, TechnicalCard],
    ivs: dict[str, IvCard],
    *,
    benchmark: str,
) -> list[RadarRow]:
    """One RadarRow per universe ticker; tickers without bars get no_data rows."""
    rs = compute_rs_percentiles(histories, benchmark=benchmark)
    rows: list[RadarRow] = []
    for ticker in universe:
        history = histories.get(ticker)
        if history is None:
            rows.append(RadarRow(ticker=ticker, no_data=True))
            continue
        tech = technicals.get(ticker) or TechnicalCard()
        iv = ivs.get(ticker)
        rows.append(
            RadarRow(
                ticker=ticker,
                no_data=False,
                source=history.source,
                last_bar=history.last_bar,
                close=round(history.last_close, 2),
                squeeze_type=tech.squeeze_type,
                squeeze_label=tech.squeeze_label,
                ideal_squeeze=tech.ideal_squeeze,
                tm_score=None if tech.tm_score is None else round(tech.tm_score, 1),
                tm_label=tech.tm_label,
                rs_pctile=rs.get(ticker),
                range_52w_pct=compute_range_position(history.frame),
                iv_rank_1y=iv.iv_rank_1y if iv else None,
                iv_pctile_1y=iv.iv_pctile_1y if iv else None,
                regime=compute_regime_tag(history.frame),  # type: ignore[arg-type]
            )
        )
    return rows
