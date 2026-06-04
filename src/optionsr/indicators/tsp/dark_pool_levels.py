"""Dark-Pool Levels — clean-room NATIVE rebuild of MobyTick Dark Pool Levels PRO.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 7
(lines ~64-70). MobyTick is vendor-classified **B — rebuild NATIVELY from UW
dark-pool prints** (it is a *data display*, not a formula). The TrendSpider param
string is::

    MobyTick Dark Pool Levels PRO (30 Days, Today, 20260116, 20260116, 30,
        50000, yes, Shares (Largest), Standard (Rank, Price, Date, Shares),
        yes, Left, Price + Size)

Panel: range **30 Days → Today** · Number of Prints **30** · Min Share Size
**50,000** · sort **Shares (Largest)** · labels Price + Size, Left. The capture
golden (2026-06-03 close, SPY) is the entire top-30 table — the cross-vendor
validation target. Because MobyTick consumes the same underlying dark-pool tape
that Unusual Whales exposes via ``/api/darkpool/{ticker}``, the native rebuild is
just: window the prints, filter by min share size, sort by size descending, take
the top N, and report (rank, price, size, date).

WHY THIS IS A DATA-DISPLAY (not an OHLCV ``Indicator``)
-------------------------------------------------------
MobyTick paints *N discrete horizontal levels* keyed off the largest dark-pool
prints in a trailing window — there is no per-bar series, no candle dependence.
So :class:`DarkPoolLevels` is its **own class** (it does NOT subclass
:class:`~optionsr.indicators._base.Indicator` and is NOT a member of
``ALL_TSP_INDICATORS``); it still returns an
:class:`~optionsr.indicators._base.IndicatorResult` so the surrounding tooling can
treat its output uniformly.

CAUSALITY — AS-OF INVARIANCE (the data-display analogue of truncation-invariance)
---------------------------------------------------------------------------------
The display analogue of the OHLCV "value[t] depends only on bars 0..t" rule is
**as-of invariance**: :meth:`compute` takes an explicit ``as_of`` cutoff and the
output computed at cutoff ``T`` uses ONLY prints timestamped ``<= T`` (and ``>=
T - window_days``). Appending later-timestamped prints — or any print outside the
window — never changes the ``as_of=T`` output. There is no look-ahead because a
print at time ``u > T`` is dropped before ranking. (The MobyTick panel's "range
30 Days → Today" maps directly to ``[as_of - window_days, as_of]``.)

GOLDEN VECTOR STATUS — DOCUMENTED REFERENCE ONLY (data not in lake)
------------------------------------------------------------------
The local data lake holds **only SPY OHLCV** (daily + intraday); it has NO
dark-pool print table (the 0DTE capture store currently carries only
spot/chain/gex/tide — none dark-pool). The MobyTick top-30 SPY golden below is
therefore a **DOCUMENTED cross-vendor reference**, not a lake-reproducible
fixture. The executable tests are *constructive*: they build synthetic prints
with KNOWN sizes/dates and assert the window filter, the min-size filter, the
size-descending ranking, and the top-N truncation are exactly right, plus an
as-of invariance test. The lead performs the real cross-vendor pull in
integration (it may attempt a live UW pull and compare against this golden within
a documented tolerance — vendor tapes differ in which prints they classify, so an
exact float match is NOT expected; proximity + ordering + count is).

MobyTick top-30 SPY golden (2026-06-03 close; #1 partially obscured ≈ $751.33
5/22 ≈ 7.5M). Format: rank price date(month/day) size::

    #2  748.11 5/15 5.54M   #3  750.30 5/28 5.32M   #4  738.42 5/19 5.14M
    #5  754.64 5/29 4.63M   #6  745.62 5/26 4.27M   #7  742.30 5/14 4.16M
    #8  759.33 6/3  4.15M   #9  731.48 5/8  4.03M   #10 750.17 5/27 3.98M
    #11 739.11 5/12 3.78M   #12 737.97 5/13 3.78M   #13 723.62 5/6  3.15M
    #14 720.70 5/4  2.78M   #15 734.17 5/7  2.17M   #16 738.91 5/18 2.14M
    #17 756.34 6/1  2.14M   #18 735.50 5/7  2.04M   #19 733.51 5/20 1.76M
    #20 741.98 5/15 1.56M   #21 717.80 5/5  1.51M   #22 737.70 5/11 1.39M
    #23 741.96 5/15 1.30M   #24 741.95 5/15 1.10M   #25 755.15 6/3  1.10M
    #26 741.50 5/21 1.01M   #27 723.43 5/5  1.00M   #28 733.14 5/6  1.00M
    #29 740.12 5/15 1.00M   #30 740.13 5/15 1.00M

Output surface
--------------
:meth:`compute` returns an :class:`IndicatorResult` whose:

* ``values`` is the level-price series indexed by 1-based ``rank``
  (``level_price[rank]``) — the primary "what prices does this paint" surface.
* ``metadata`` carries:

  * ``levels`` — a tidy ``DataFrame`` with columns ``rank, price, size, date``
    (date normalised to a ``Timestamp`` at midnight, the print's calendar day).
  * ``level_price`` / ``level_size`` / ``level_rank`` — index-by-rank numeric
    ``Series`` (rank is 1-based; ``level_rank`` holds the rank ints as floats).

* ``params`` records the exact param vector + the as-of cutoff + a
  ``causal_note`` documenting the as-of-invariance contract.

The UW adapter :func:`dark_pool_levels_from_uw` is import-safe and FAILS LOUD
(raises) when the token or data is missing — it never fabricates prints.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from optionsr.indicators._base import IndicatorResult

if TYPE_CHECKING:  # avoid importing the heavy UW transport at module import time
    from optionsr.data.uw import UwClient

__all__ = [
    "DarkPoolParams",
    "DarkPoolLevels",
    "dark_pool_levels_from_uw",
    "PRINT_COLUMNS",
]

# Normalised dark-pool print schema expected by :meth:`DarkPoolLevels.compute`.
PRINT_COLUMNS: tuple[str, ...] = ("price", "size", "timestamp")

# Sort policy strings (only one is implemented; the panel offers others we do
# not need for the validation target).
_SORT_SHARES_LARGEST = "shares_largest"


@dataclass(frozen=True)
class DarkPoolParams:
    """Canonical MobyTick parameters (ground-truth section 7 param string).

    Attributes:
        window_days: Trailing window length in days ("30 Days → Today").
        n_prints: Maximum number of levels to paint ("Number of Prints 30").
        min_share_size: Drop prints smaller than this many shares
            ("Min Share Size 50,000").
        sort: Ranking policy. Only ``"shares_largest"`` is implemented (the
            ground-truth "Shares (Largest)" setting).
    """

    window_days: int = 30
    n_prints: int = 30
    min_share_size: int = 50_000
    sort: str = _SORT_SHARES_LARGEST


class DarkPoolLevels:
    """Top-N dark-pool print levels for a trailing window (MobyTick rebuild).

    This is a **data display**, not an OHLCV indicator: it consumes a frame of
    dark-pool prints and an explicit ``as_of`` cutoff, then publishes the N
    largest prints (by shares) in the window ``[as_of - window_days, as_of]`` as
    discrete price levels. As-of invariant by construction — see the module
    docstring.

    Example:
        >>> dpl = DarkPoolLevels()
        >>> res = dpl.compute(prints_df, as_of=pd.Timestamp("2026-06-03"))
        >>> res.metadata["levels"].head()
    """

    name = "Dark-Pool Levels"

    def __init__(self, params: DarkPoolParams | None = None) -> None:
        self.params = params or DarkPoolParams()
        if self.params.window_days < 1:
            raise ValueError("window_days must be >= 1")
        if self.params.n_prints < 1:
            raise ValueError("n_prints must be >= 1")
        if self.params.min_share_size < 0:
            raise ValueError("min_share_size must be >= 0")
        if self.params.sort != _SORT_SHARES_LARGEST:
            raise ValueError(
                f"unsupported sort {self.params.sort!r}; "
                f"only {_SORT_SHARES_LARGEST!r} is implemented"
            )

    # -- validation --------------------------------------------------------

    @staticmethod
    def _validate_prints(prints_df: pd.DataFrame) -> None:
        """Validate the normalised dark-pool print schema."""
        if not isinstance(prints_df, pd.DataFrame):
            raise TypeError(f"prints_df must be a DataFrame, got {type(prints_df).__name__}")
        missing = [c for c in PRINT_COLUMNS if c not in prints_df.columns]
        if missing:
            raise ValueError(
                f"prints_df missing required columns: {missing}. "
                f"Got columns: {list(prints_df.columns)}"
            )

    # -- core --------------------------------------------------------------

    def compute(self, prints_df: pd.DataFrame, *, as_of: pd.Timestamp) -> IndicatorResult:
        """Rank the top-N dark-pool prints in the trailing window as levels.

        Args:
            prints_df: Normalised dark-pool prints with at least the columns
                ``price`` (float), ``size`` (int shares), ``timestamp``
                (``pd.Timestamp``). Extra columns (e.g. ``volume``, ``notional``)
                are ignored.
            as_of: The cutoff. Only prints with ``timestamp <= as_of`` and
                ``timestamp >= as_of - window_days`` are considered. **Required,
                keyword-only** — the cutoff is what makes the result as-of
                invariant.

        Returns:
            An :class:`IndicatorResult` (see module docstring for the surface).

        Raises:
            TypeError: if ``as_of`` is not a timestamp or ``prints_df`` is not a
                frame.
            ValueError: if required columns are missing.
        """
        self._validate_prints(prints_df)
        as_of_ts = pd.Timestamp(as_of)  # raises TypeError on garbage input

        p = self.params
        lo_bound = as_of_ts - pd.Timedelta(days=p.window_days)

        ts = pd.to_datetime(prints_df["timestamp"])
        price = pd.to_numeric(prints_df["price"], errors="coerce")
        size = pd.to_numeric(prints_df["size"], errors="coerce")

        work = pd.DataFrame(
            {
                "price": price.to_numpy(dtype=float),
                "size": size.to_numpy(dtype=float),
                "timestamp": ts.to_numpy(),
            }
        )

        # --- AS-OF window: lo_bound <= timestamp <= as_of (inclusive both) ----
        # A print timestamped after the cutoff is invisible -> appending future
        # prints cannot change the as_of=T output (the as-of-invariance gate).
        ts_col = work["timestamp"]
        in_window = (ts_col >= lo_bound) & (ts_col <= as_of_ts)

        # --- min-size filter --------------------------------------------------
        big_enough = work["size"] >= float(p.min_share_size)

        # Drop NaN price/size defensively (coercion failures), then apply filters.
        valid = work["price"].notna() & work["size"].notna()
        kept = work[in_window & big_enough & valid].copy()

        # --- sort by size descending (Shares (Largest)) -----------------------
        # Stable sort: ties preserve the input order, so the result is fully
        # determined by (size, original position) and stays as-of invariant
        # (windowing/filtering never reorders the surviving rows).
        kept = kept.sort_values("size", ascending=False, kind="stable")

        # --- take top N -------------------------------------------------------
        top = kept.head(p.n_prints).reset_index(drop=True)

        ranks = np.arange(1, len(top) + 1, dtype=int)
        dates = pd.to_datetime(top["timestamp"]).dt.normalize()

        levels = pd.DataFrame(
            {
                "rank": ranks,
                "price": top["price"].to_numpy(dtype=float),
                "size": top["size"].to_numpy(dtype=float).astype("int64"),
                "date": dates.to_numpy(),
            }
        )

        rank_index = pd.Index(ranks, name="rank")
        level_price = pd.Series(
            top["price"].to_numpy(dtype=float), index=rank_index, name="level_price"
        )
        level_size = pd.Series(
            top["size"].to_numpy(dtype=float), index=rank_index, name="level_size"
        )
        level_rank = pd.Series(ranks.astype(float), index=rank_index, name="level_rank")

        metadata: dict[str, Any] = {
            "levels": levels,
            "level_price": level_price,
            "level_size": level_size,
            "level_rank": level_rank,
        }

        return IndicatorResult(
            name=self.name,
            values=level_price,
            metadata=metadata,
            params={
                "window_days": p.window_days,
                "n_prints": p.n_prints,
                "min_share_size": p.min_share_size,
                "sort": p.sort,
                "as_of": as_of_ts.isoformat(),
                "n_kept": int(len(top)),
                "causal_note": (
                    "as-of invariant: output at cutoff T uses only prints with "
                    "(T - window_days) <= timestamp <= T; appending later prints "
                    "never changes the T output (no look-ahead)"
                ),
            },
        )


# ---------------------------------------------------------------------------
# UW adapter — FAIL LOUD; never fabricate prints
# ---------------------------------------------------------------------------


def _normalize_uw_darkpool_payload(payload: dict[str, Any]) -> pd.DataFrame:
    """Map a UW ``/api/darkpool/{ticker}`` payload to the normalised schema.

    UW field names (verified live; see :mod:`optionsr.signals.S_DP._common`):
    ``executed_at`` (timestamp), ``price`` (decimal string), ``size`` (int
    shares), plus ``premium`` and NBBO fields we do not need here.

    Raises:
        ValueError: if the payload has no ``data`` list, the list is empty, or a
            required field is missing. This is the FAIL-LOUD contract — we never
            substitute synthetic prints for absent data.
    """
    if "data" not in payload:
        raise ValueError(f"UW dark-pool payload missing 'data' key; got keys={sorted(payload)}")
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError(f"UW dark-pool payload['data'] must be a list, got {type(rows).__name__}")
    if not rows:
        raise ValueError("UW dark-pool payload['data'] is empty - no prints to rank (FAIL LOUD)")

    frame = pd.DataFrame(rows)
    required = {"executed_at", "price", "size"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(
            f"UW dark-pool rows missing fields: {sorted(missing)}; "
            f"got={sorted(frame.columns)[:20]}"
        )

    out = pd.DataFrame(
        {
            "price": pd.to_numeric(frame["price"], errors="coerce"),
            "size": pd.to_numeric(frame["size"], errors="coerce"),
            "timestamp": pd.to_datetime(frame["executed_at"], errors="coerce", utc=True),
        }
    )
    # Carry premium through if present (optional column).
    if "premium" in frame.columns:
        out["notional"] = pd.to_numeric(frame["premium"], errors="coerce")
    return out


def dark_pool_levels_from_uw(
    ticker: str = "SPY",
    *,
    params: DarkPoolParams | None = None,
    client: UwClient | None = None,
    as_of: pd.Timestamp | None = None,
) -> IndicatorResult:
    """Pull live dark-pool prints from UW and rank them as MobyTick levels.

    Data-source preference (per the component spec):

    1. The SPX 0DTE capture store, *if* it ever grows a dark-pool table. It
       currently carries only spot / chain / gex / tide (no dark-pool table), so
       there is nothing to read there yet — documented and skipped.
    2. Fallback: a direct UW dark-pool-prints pull via ``/api/darkpool/{ticker}``
       (the same endpoint the S-DP signal sleeve uses).

    FAIL LOUD: if no UW token is resolvable, or the endpoint returns no usable
    rows, this raises — it NEVER returns synthetic prices. Import-safe: the heavy
    transport is imported lazily inside the function so importing this module
    needs no token and no network.

    Args:
        ticker: Underlying to pull (default ``"SPY"`` — the validation target).
        params: Ranking parameters (default :class:`DarkPoolParams`).
        client: An optional pre-built UW client (allow-listed for the dark-pool
            endpoint). If omitted, one is constructed and closed here, which
            requires a resolvable token (else :class:`UwAuthError`).
        as_of: The cutoff. Defaults to "now" (UTC) when omitted.

    Returns:
        The :class:`IndicatorResult` from :meth:`DarkPoolLevels.compute`.

    Raises:
        UwAuthError: if no token is resolvable (via :func:`resolve_uw_token`).
        ValueError: if the UW payload has no usable dark-pool rows.
    """
    # Lazy import keeps this module import-safe (no token / network at import).
    from optionsr.data.uw import UwClient as _UwClient

    cutoff = pd.Timestamp.now(tz="UTC") if as_of is None else pd.Timestamp(as_of)
    endpoint = "/api/darkpool/{ticker}"

    owns_client = client is None
    uw = client if client is not None else _UwClient(allowed_endpoints=[endpoint], sleeve="tsp_dp")
    try:
        # cache_ttl=0: levels are a point-in-time display; do not serve stale.
        payload = uw.fetch(endpoint, ticker=ticker, cache_ttl=0)
    finally:
        if owns_client:
            uw.close()

    prints_df = _normalize_uw_darkpool_payload(payload)
    return DarkPoolLevels(params).compute(prints_df, as_of=cutoff)
