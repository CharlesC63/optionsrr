"""Named research-universe predicates (QuantArmyCharter v1.1 §6).

A universe is a constitutional artifact: it defines who is in and out of the
trade-able set on any given date. Universes are append-only and
operator-ratified — quants choose among ratified ones, they do not invent new
ones mid-cycle (`docs/master_plan/QuantArmyCharter_v1_1.md` §6, §6.4).

This module holds the **evaluators**. The first (and current universe of
record) is :func:`liquid_priced` — Charter §6.1, cited into the strikes-universe
expansion by the LOCK-048 D2 staged draft
(``optionsr_logs/decisions/_staging/LOCK-048_DRAFT_quant_army_activation_and_strikes_universe.md``):
research-universe membership applies ``liquid_priced`` ON TOP of the
predicate-derived chain-bearing set
(:func:`optionsr.data.orats_lake.chain_bearing_tickers`), evaluated **as-of each
date** so the universe stays point-in-time and survivorship-honest.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, timedelta
from typing import Any

import pandas as pd

__all__ = ["liquid_priced"]

#: Charter §6.3 — the liquidity window ``W`` is a memo-level parameter with a
#: constitutionally fixed allowed range. A memo wanting W outside [20, 60] must
#: open a LOCK amendment; it is not a research choice.
W_MIN = 20
W_MAX = 60

#: Calendar-day cushion when converting ``w`` trading days into a bars-loader
#: window: ~2 calendar days per trading day plus a month of slack comfortably
#: covers weekends + holidays for any charter-legal ``w``.
_CALENDAR_SLACK_DAYS = 30


def liquid_priced(
    tickers: Iterable[str],
    *,
    on_date: date,
    w: int = 21,
    min_close: float = 10.0,
    min_dollar_vol: float = 10_000_000.0,
    bars_loader: Callable[..., pd.DataFrame] | None = None,
) -> set[str]:
    """Evaluate the ``liquid_priced`` predicate (QuantArmyCharter §6.1) as-of a date.

    A ticker qualifies iff BOTH hold:

    1. **Price floor** — its last available close on/before ``on_date`` is
       ``>= min_close`` ($10 constitutional default).
    2. **Liquidity floor** — the mean dollar volume (``close * volume``) over
       its last ``w`` available trading-day bars STRICTLY before ``on_date`` is
       ``>= min_dollar_vol`` ($10M constitutional default).

    Absent or short history (fewer than ``w`` bars before ``on_date``) → not
    qualified. The predicate is evaluated as-of ``on_date`` on the RAW
    survivorship-honest Massive bars panel, so a name delisted before
    ``on_date`` simply has no bars and drops out — point-in-time by
    construction (Charter §6.1: "survivorship is handled by the lake; universe
    membership is the per-date filter on top").

    Args:
        tickers: candidate symbols (case-insensitive; upper-cased internally).
        on_date: the as-of evaluation date.
        w: liquidity window in trading days — memo-level parameter, default 21,
            constitutional range [20, 60] (Charter §6.3).
        min_close: price floor in dollars (LOCK-amendment-gated, LOCK-048 C4).
        min_dollar_vol: mean-dollar-volume floor (LOCK-amendment-gated).
        bars_loader: seam for tests; ``load_raw_bars``-shaped callable returning
            a ``(trade_date, ticker)`` MultiIndex panel with ``close`` and
            ``volume`` columns. Defaults to
            :func:`optionsr.data.massive_bars_lake.load_raw_bars` (lazy import).

    Returns:
        The set of qualifying (upper-cased) tickers.

    Raises:
        ValueError: ``w`` outside the charter-allowed [20, 60] range.
    """
    if not W_MIN <= w <= W_MAX:
        raise ValueError(
            f"w={w} is outside the charter-allowed liquidity-window range "
            f"[{W_MIN}, {W_MAX}] trading days (QuantArmyCharter §6.3 — expanding "
            f"the range is a constitutional change requiring a LOCK, not a "
            f"research choice)"
        )
    tks = sorted({t.upper() for t in tickers})
    if not tks:
        return set()

    loader: Callable[..., Any]
    if bars_loader is None:
        from optionsr.data.massive_bars_lake import load_raw_bars

        loader = load_raw_bars
    else:
        loader = bars_loader

    start = on_date - timedelta(days=2 * w + _CALENDAR_SLACK_DAYS)
    panel = loader(tks, start=start, end=on_date)
    if panel is None or len(panel) == 0:
        return set()

    as_of = pd.Timestamp(on_date)
    qualified: set[str] = set()
    for tk in tks:
        try:
            bars = panel.xs(tk, level="ticker").sort_index()
        except KeyError:
            continue  # no history at all in the window → not qualified
        dates = pd.DatetimeIndex(bars.index)

        # 1. Price floor: LAST close on/before on_date.
        upto = bars.loc[dates <= as_of]
        if upto.empty:
            continue
        last_close = pd.to_numeric(upto["close"], errors="coerce").iloc[-1]
        if not (pd.notna(last_close) and float(last_close) >= min_close):
            continue

        # 2. Liquidity floor: mean dollar volume over the last w bars STRICTLY
        # before on_date ([on_date - lookback, on_date - 1 day] per §6.1 — the
        # on_date bar itself never counts toward its own trailing window).
        prior = bars.loc[dates < as_of]
        if len(prior) < w:
            continue  # short history → not qualified
        tail = prior.tail(w)
        dollar = pd.to_numeric(tail["close"], errors="coerce") * pd.to_numeric(
            tail["volume"], errors="coerce"
        )
        mean_dollar = dollar.mean()
        if pd.notna(mean_dollar) and float(mean_dollar) >= min_dollar_vol:
            qualified.add(tk)
    return qualified
