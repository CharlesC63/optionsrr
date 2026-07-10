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

import logging
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

__all__ = ["liquid_priced", "resolve_liquid_chain_universe"]

logger = logging.getLogger("optionsr.data.universe")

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


# ---------------------------------------------------------------------------
# The proposal-eligible chain universe (LOCK-048 D2, staged): chain-bearing
# AND liquid_priced, resolved once per as-of date and cached.
# ---------------------------------------------------------------------------

#: Liquidity evaluation is bounded to the biggest chains first: manifest
#: ``n_rows`` (total chain rows) is a strong liquidity proxy, so ranking by it
#: caps the bars reads at ``max_candidates`` tickers without biasing against
#: liquid names. Everything past the cap is logged as dropped (no silent caps).
_DEFAULT_MAX_CANDIDATES = 1500


def _manifest_frame(client_factory: Callable[[], Any] | None = None) -> pd.DataFrame:
    """The full transcoder coverage manifest (ticker, yyyy, mm, n_days, n_rows).

    Fail-soft: empty frame on any read failure (mirrors orats_lake's loader).
    """
    import io as _io

    from optionsr.data.historical._orats_base import _get_s3_client
    from optionsr.data.orats_lake import LAKE_BUCKET, UNIVERSE_MANIFEST_KEY

    factory = client_factory if client_factory is not None else _get_s3_client
    try:
        client = factory()
        resp = client.get_object(Bucket=LAKE_BUCKET, Key=UNIVERSE_MANIFEST_KEY)
        return pd.read_parquet(_io.BytesIO(resp["Body"].read()))
    except Exception as exc:
        logger.warning("universe: strikes manifest read failed: %s", exc)
        return pd.DataFrame(columns=["ticker", "yyyy", "mm", "n_days", "n_rows"])


def resolve_liquid_chain_universe(
    *,
    on_date: date,
    w: int = 21,
    max_candidates: int = _DEFAULT_MAX_CANDIDATES,
    cache_path: Path | None = None,
    client_factory: Callable[[], Any] | None = None,
    bars_loader: Callable[..., pd.DataFrame] | None = None,
    refresh: bool = False,
) -> frozenset[str]:
    """The proposal-eligible universe: CHAIN_UNIVERSE + (chain-bearing AND liquid_priced).

    Resolved as-of ``on_date`` (typically the discovery-window end — one
    representative evaluation per cycle; per-date honesty downstream comes from
    the lake itself: absent bars are absent). Cached to ``cache_path`` keyed by
    (as_of, w, max_candidates) so repeat cycles skip the bars sweep. Fail-soft
    to the legacy CHAIN_UNIVERSE on any error — never a crash, never silent
    (warnings logged).
    """
    import json as _json

    from optionsr.data.orats_lake import CHAIN_UNIVERSE

    cache_key = {"as_of": on_date.isoformat(), "w": w, "max_candidates": max_candidates}
    if cache_path is not None and cache_path.exists() and not refresh:
        try:
            cached = _json.loads(cache_path.read_text())
            if {k: cached.get(k) for k in cache_key} == cache_key:
                return frozenset(cached["tickers"])
        except Exception:
            pass

    try:
        manifest = _manifest_frame(client_factory)
        if manifest.empty:
            logger.warning(
                "universe: empty manifest — proposal universe falls back to the "
                "legacy CHAIN_UNIVERSE (%d ETFs)",
                len(CHAIN_UNIVERSE),
            )
            return frozenset(CHAIN_UNIVERSE)
        ranked = (
            manifest.groupby("ticker")["n_rows"]
            .sum()
            .sort_values(ascending=False)
            .index.astype(str)
            .str.upper()
            .tolist()
        )
        candidates = ranked[:max_candidates]
        dropped = len(ranked) - len(candidates)
        if dropped > 0:
            logger.info(
                "universe: liquidity-evaluating top %d of %d chain-bearing tickers "
                "by chain size (%d below the candidate cap not evaluated this cycle)",
                len(candidates),
                len(ranked),
                dropped,
            )
        liquid = liquid_priced(candidates, on_date=on_date, w=w, bars_loader=bars_loader)
        universe = frozenset(liquid) | frozenset(CHAIN_UNIVERSE)
        logger.info(
            "universe: %d liquid_priced of %d candidates; proposal universe = %d "
            "(incl. %d legacy ETFs) as of %s",
            len(liquid),
            len(candidates),
            len(universe),
            len(CHAIN_UNIVERSE),
            on_date,
        )
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(
                _json.dumps({**cache_key, "tickers": sorted(universe)}, indent=1)
            )
        return universe
    except Exception as exc:
        logger.warning(
            "universe: liquid-chain resolution failed (%s) — falling back to the "
            "legacy CHAIN_UNIVERSE",
            exc,
        )
        return frozenset(CHAIN_UNIVERSE)
