"""Flow Panel — clean-room exact rebuild of the TrendSpider "Flowbot" study.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md``
"Verbatim script 1 - Flowbot - Unusual Options (7-14 DTE)" (lines ~139-476).

Flowbot is a TrendSpider *lower panel* that pulls a ticker's unusual-options tape
(``request.unusual_options``), filters it by contract size / DTE / moneyness, and
paints a single panel with a sentiment header, a Top-Expiries table, and a
Top-Strikes table. It is a **data-display component**, not an OHLCV bar
indicator: it consumes a *normalised flow tape* plus the spot price and an
``as_of`` cutoff, NOT an ``open/high/low/close/volume`` frame. It is therefore
intentionally **not** a member of :data:`ALL_TSP_INDICATORS` and does not subclass
:class:`~optionsr.indicators._base.Indicator` (its ``compute`` signature differs).
For a uniform return type it still returns an
:class:`~optionsr.indicators._base.IndicatorResult`; see "Non-bar semantics"
below for what ``values`` / ``metadata`` mean.

Causality contract — AS-OF INVARIANCE
-------------------------------------
The bar-indicator analogue (truncation invariance) does not apply to a flow
tape. The contract here is **as-of invariance**: a panel computed with cutoff
``as_of = T`` uses ONLY rows whose ``timestamp <= T``. Appending rows
timestamped ``> T`` (a later snapshot of the same tape) never changes the
``as_of = T`` output. This is enforced by the very first step of
:meth:`FlowPanel.compute` — drop ``timestamp > as_of`` — and verified by the
self-contained as-of-invariance test. There is no look-ahead: every aggregate
(totals, sentiment, top expiries, top strikes) is a pure function of the rows at
or before the cutoff.

Faithful port of the script's logic
-----------------------------------
The original works on raw vendor rows with TrendSpider field names; this module
operates on a **normalised** frame (see :class:`FlowPanel` docstring) so the core
is data-source-agnostic. The numeric behaviour is identical to the script:

* ``size >= minSize`` filter (script lines 238-239).
* DTE handling (lines 242-246): a 0DTE row is dropped unless ``include0DTE``;
  every kept row must satisfy ``minDTE <= dte <= maxDTE``. (The normalised frame
  already carries an integer ``dte``; the script's ``expDate``-fallback path is
  handled in the UW adapter, not here.)
* OTM/ITM filter (lines 254-258): a row is OTM iff
  ``(CALL and strike > spot) or (PUT and strike < spot)``; otherwise ITM. OTM
  rows are dropped when ``includeOTM`` is False, ITM rows when ``includeITM`` is
  False.
* Premium proxy (line 260): the script computes ``costBasis * size``. The
  normalised frame carries this product directly as ``premium`` (the adapter
  multiplies; see :func:`flow_panel_from_uw`).
* Aggregations (lines 285-312): per-side volume/premium totals, ``byExpiry``
  buckets keyed by :func:`_dte_bucket`, and ``byStrike`` with a per-strike
  dominant-expiry-by-premium pick (lines 346-352).
* ``pcRatio`` (lines 185-190): ``c==0 & p>0 -> 999.00``; ``c==0 & p==0 ->
  1.00``; else ``p / c``. Note this is a PUT/CALL ratio (puts over calls).
* Sentiment (lines 317-319): ``pcVol>1.2 & pcPrem>1.2 -> 'Bearish'``;
  ``pcVol<0.8 & pcPrem<0.8 -> 'Bullish'``; else ``'Neutral'``.
* Top expiries (<=5) and top strikes (<=10) ranked by ``rank_by`` (``'Premium'``
  or ``'Volume'``), descending (lines 322-363).
* ``nearestStrike`` (lines 377-385): among the top strikes, the one with minimum
  ``abs(strike - spot)`` (first-wins on ties, matching the script's strict ``<``).

Non-bar semantics of the :class:`IndicatorResult`
-------------------------------------------------
* ``values`` — the top-strikes **premium** series indexed by strike (float
  index, descending by ``rank_by``). Empty when nothing survives the filters.
* ``metadata`` — every panel scalar/table as a named entry:
    - ``sentiment`` (str) and ``sentiment_code`` (int: ``-1`` Bullish / ``0``
      Neutral / ``+1`` Bearish — sign matches the bearish-skew direction);
    - ``pc_vol``, ``pc_premium`` (float PUT/CALL ratios);
    - ``total_calls_vol``, ``total_puts_vol``, ``total_calls_prem``,
      ``total_puts_prem`` (floats);
    - ``top_expiries`` (DataFrame: bucket, vol, calls, puts, pc, prem);
    - ``top_strikes`` (DataFrame: strike, status, vol, calls, puts, pc, dom,
      prem);
    - ``nearest_strike`` (float | None);
    - ``fetched``, ``kept`` (ints — rows seen after the as-of cut, rows kept
      after the filters).
* ``params`` — the exact :class:`FlowPanelParams` values plus ``spot``, ``as_of``
  and a ``causal_note`` recording the as-of-invariance contract.

Data reality / vendor honesty
-----------------------------
The local data lake has no flow table (the 0DTE capture store holds only
spot/chain/gex/tide). The UW adapter therefore pulls live and **fails loud**
(raises) when the token or data is missing — it never substitutes synthetic
numbers. No test depends on a network call or a UW token.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
import pandas as pd

from optionsr.indicators._base import IndicatorResult

if TYPE_CHECKING:  # pragma: no cover - typing only
    from optionsr.data.uw import UwClient

__all__ = [
    "FlowPanel",
    "FlowPanelParams",
    "NORMALIZED_FLOW_COLUMNS",
    "flow_panel_from_uw",
]

RankBy = Literal["Premium", "Volume"]

#: Columns of the normalised flow frame consumed by :meth:`FlowPanel.compute`.
NORMALIZED_FLOW_COLUMNS: tuple[str, ...] = (
    "type",  # 'CALL' | 'PUT'
    "size",  # int contracts
    "strike",  # float
    "dte",  # int days to expiry
    "premium",  # float dollar premium proxy (costBasis * size in the script)
    "timestamp",  # pd.Timestamp (the as-of key)
)


@dataclass(frozen=True)
class FlowPanelParams:
    """Flowbot inputs (ground truth lines 147-154).

    Defaults reproduce the canonical "Unusual Options (7-14 DTE)" preset:
    ``minSize=10``, ``minDTE=7``, ``maxDTE=14``, ``include0DTE=False``,
    ``rankBy='Premium'``, ``includeOTM=True``, ``includeITM=True``.
    """

    min_size: int = 10
    min_dte: int = 7
    max_dte: int = 14
    include_0dte: bool = False
    rank_by: RankBy = "Premium"
    include_otm: bool = True
    include_itm: bool = True


def _dte_bucket(d: float) -> str:
    """Map a DTE to its expiry bucket (ground truth ``dteBucket``, lines 191-198).

    ``x = max(0, round(d))`` then: ``0 -> '0d'``; ``<=7 -> '1w'``;
    ``<=14 -> '7-14d'``; ``<=30 -> '1m'``; else ``'<x>d'``. The script's source
    uses an en dash in its 7-to-14d label; we use a plain ASCII hyphen
    ``'7-14d'`` (the only cosmetic deviation - a string label, never a number).
    """
    x = max(0, int(round(d)))
    if x == 0:
        return "0d"
    if x <= 7:
        return "1w"
    if x <= 14:
        return "7-14d"
    if x <= 30:
        return "1m"
    return f"{x}d"


def _itm_otm_status(strike: float, spot: float) -> str:
    """Per-strike ITM/OTM summary (ground truth ``itmOtmStatus``, lines 199-207).

    ``callITM = strike <= spot``; ``putITM = strike >= spot``. Returns
    ``'<call tag> / <put tag>'`` e.g. ``'OTM Call / ITM Put'``. Empty string when
    either input is not finite (matches the script's guard).
    """
    if not np.isfinite(strike) or not np.isfinite(spot):
        return ""
    call_tag = "ITM Call" if strike <= spot else "OTM Call"
    put_tag = "ITM Put" if strike >= spot else "OTM Put"
    return f"{call_tag} / {put_tag}"


def _pc_ratio(calls: float, puts: float) -> float:
    """PUT/CALL ratio with the script's edge cases (lines 185-190).

    ``c==0 & p>0 -> 999.00``; ``c==0 & p==0 -> 1.00``; else ``p / c``. Non-finite
    inputs are coerced to ``0`` first (the script's ``safeNum`` behaviour).
    """
    c = calls if np.isfinite(calls) else 0.0
    p = puts if np.isfinite(puts) else 0.0
    if c == 0.0 and p > 0.0:
        return 999.00
    if c == 0.0 and p == 0.0:
        return 1.00
    return p / c


class FlowPanel:
    """Causal (as-of-invariant) rebuild of the TrendSpider Flowbot panel.

    Consumes a **normalised flow frame** with columns
    :data:`NORMALIZED_FLOW_COLUMNS` plus a ``spot`` price and an ``as_of`` cutoff,
    and returns an :class:`IndicatorResult` whose ``values`` is the top-strikes
    premium series and whose ``metadata`` carries every panel scalar/table.

    This is a data-display component: it is NOT an :class:`Indicator` and NOT in
    :data:`ALL_TSP_INDICATORS`. Its causality guarantee is as-of invariance, not
    OHLCV truncation invariance (see the module docstring).
    """

    name = "Flow Panel"

    def __init__(self, params: FlowPanelParams | None = None) -> None:
        self.params = params or FlowPanelParams()

    @classmethod
    def zero_dte(cls) -> FlowPanel:
        """0DTE preset for the SPX 0DTE track: ``minDTE=maxDTE=0``, 0DTE on.

        Keeps every other input at its Flowbot default (size>=10, rank by
        premium, OTM+ITM). Only 0DTE rows survive the DTE filter.
        """
        return cls(FlowPanelParams(min_dte=0, max_dte=0, include_0dte=True))

    def compute(
        self,
        flow_df: pd.DataFrame,
        *,
        spot: float,
        as_of: pd.Timestamp,
    ) -> IndicatorResult:
        """Build the Flowbot panel from a normalised flow frame at ``as_of``.

        Args:
            flow_df: normalised flow tape with columns
                :data:`NORMALIZED_FLOW_COLUMNS`.
            spot: the underlying spot price (the script's
                ``close[close.length-1]``).
            as_of: the as-of cutoff. Rows with ``timestamp > as_of`` are dropped
                FIRST — this is the as-of-invariance guarantee.

        Returns:
            An :class:`IndicatorResult`; see the module docstring for the
            non-bar ``values`` / ``metadata`` semantics.
        """
        self._validate_flow(flow_df)
        as_of_ts = pd.Timestamp(as_of)

        # --- AS-OF CAUSALITY: drop anything timestamped after the cutoff -------
        ts = pd.to_datetime(flow_df["timestamp"])
        df = flow_df.loc[ts <= as_of_ts].copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        fetched = int(len(df))

        # --- Filter & normalise (script lines 232-270) ------------------------
        kept = self._filter(df, spot=spot)
        n_kept = int(len(kept))

        if n_kept == 0:
            return self._empty_result(spot=spot, as_of=as_of_ts, fetched=fetched)

        # --- Aggregations (script lines 284-312) ------------------------------
        is_call = kept["type"].to_numpy() == "CALL"
        size = kept["size"].to_numpy(dtype=float)
        prem = kept["premium"].to_numpy(dtype=float)

        tot_calls_vol = float(size[is_call].sum())
        tot_puts_vol = float(size[~is_call].sum())
        tot_calls_prem = float(prem[is_call].sum())
        tot_puts_prem = float(prem[~is_call].sum())

        by_expiry = self._aggregate_by_expiry(kept, is_call)
        by_strike = self._aggregate_by_strike(kept, is_call, spot=spot)

        # --- Sentiment (script lines 314-319) ---------------------------------
        pc_vol = _pc_ratio(tot_calls_vol, tot_puts_vol)
        pc_prem = _pc_ratio(tot_calls_prem, tot_puts_prem)
        sentiment, sentiment_code = self._sentiment(pc_vol, pc_prem)

        # --- Top expiries / strikes (script lines 321-363) --------------------
        top_expiries = self._rank(by_expiry, limit=5)
        top_strikes = self._rank(by_strike, limit=10)

        # --- nearest strike (script lines 377-385) ----------------------------
        nearest_strike = self._nearest_strike(top_strikes, spot=spot)

        values = pd.Series(
            top_strikes["prem"].to_numpy(dtype=float),
            index=pd.Index(top_strikes["strike"].to_numpy(dtype=float), name="strike"),
            name="top_strike_premium",
        )

        metadata: dict[str, Any] = {
            "sentiment": sentiment,
            "sentiment_code": sentiment_code,
            "pc_vol": pc_vol,
            "pc_premium": pc_prem,
            "total_calls_vol": tot_calls_vol,
            "total_puts_vol": tot_puts_vol,
            "total_calls_prem": tot_calls_prem,
            "total_puts_prem": tot_puts_prem,
            "top_expiries": top_expiries,
            "top_strikes": top_strikes,
            "nearest_strike": nearest_strike,
            "fetched": fetched,
            "kept": n_kept,
        }

        return IndicatorResult(
            name=self.name,
            values=values,
            metadata=metadata,
            params=self._param_dict(spot=spot, as_of=as_of_ts),
        )

    # -- filtering ---------------------------------------------------------

    def _filter(self, df: pd.DataFrame, *, spot: float) -> pd.DataFrame:
        """Apply size / DTE / moneyness filters (script lines 232-270).

        Vectorised equivalent of the script's per-row ``keep`` loop. ``type``
        must be exactly ``'CALL'`` or ``'PUT'``; ``size``, ``strike`` and ``dte``
        must be finite (rows failing any check are dropped, matching the script's
        ``continue`` guards).
        """
        p = self.params
        if df.empty:
            return df

        typ = df["type"].astype(str)
        size = pd.to_numeric(df["size"], errors="coerce")
        strike = pd.to_numeric(df["strike"], errors="coerce")
        dte = pd.to_numeric(df["dte"], errors="coerce")

        valid_type = typ.isin(("CALL", "PUT"))
        valid_num = size.notna() & strike.notna() & dte.notna()

        keep = valid_type & valid_num
        keep &= size >= p.min_size

        # DTE handling (lines 242-246): the normalised frame carries an int dte.
        dte_round = dte.round()
        is_0dte = dte_round == 0
        if not p.include_0dte:
            keep &= ~is_0dte
        keep &= (dte_round >= p.min_dte) & (dte_round <= p.max_dte)

        # OTM/ITM (lines 254-258).
        is_otm = ((typ == "CALL") & (strike > spot)) | ((typ == "PUT") & (strike < spot))
        is_itm = ~is_otm
        if not p.include_otm:
            keep &= ~is_otm
        if not p.include_itm:
            keep &= ~is_itm

        out = df.loc[keep].copy()
        out["type"] = typ.loc[keep]
        out["size"] = size.loc[keep]
        out["strike"] = strike.loc[keep]
        out["dte"] = dte.loc[keep]
        out["premium"] = pd.to_numeric(out["premium"], errors="coerce").fillna(0.0)
        out["bucket"] = out["dte"].map(_dte_bucket)
        return out

    # -- aggregations ------------------------------------------------------

    @staticmethod
    def _aggregate_by_expiry(kept: pd.DataFrame, is_call: np.ndarray) -> pd.DataFrame:
        """``byExpiry`` buckets (script lines 296-301, 322-334).

        One row per DTE bucket with vol (size), call/put size split, premium, and
        the per-bucket PUT/CALL ratio.
        """
        work = kept.assign(_is_call=is_call)
        work["_calls"] = np.where(work["_is_call"], work["size"], 0.0)
        work["_puts"] = np.where(work["_is_call"], 0.0, work["size"])
        grp = work.groupby("bucket", sort=False)
        agg = grp.agg(
            vol=("size", "sum"),
            calls=("_calls", "sum"),
            puts=("_puts", "sum"),
            prem=("premium", "sum"),
        ).reset_index()
        agg["pc"] = [_pc_ratio(c, pu) for c, pu in zip(agg["calls"], agg["puts"], strict=True)]
        return agg

    @staticmethod
    def _aggregate_by_strike(
        kept: pd.DataFrame, is_call: np.ndarray, *, spot: float
    ) -> pd.DataFrame:
        """``byStrike`` aggregation with dominant-expiry pick (lines 302-363).

        Per strike: total vol/premium, call/put size split, PUT/CALL ratio, the
        ITM/OTM status string, and the dominant expiry bucket — the bucket with
        the largest premium for that strike (script lines 346-352; first-wins on
        ties, matching the strict ``>`` accumulator).
        """
        work = kept.assign(_is_call=is_call)
        work["_calls"] = np.where(work["_is_call"], work["size"], 0.0)
        work["_puts"] = np.where(work["_is_call"], 0.0, work["size"])

        grp = work.groupby("strike", sort=False)
        agg = grp.agg(
            vol=("size", "sum"),
            calls=("_calls", "sum"),
            puts=("_puts", "sum"),
            prem=("premium", "sum"),
        ).reset_index()

        # Dominant expiry bucket per strike: max premium, first-wins on ties.
        dom_prem = work.groupby(["strike", "bucket"], sort=False)["premium"].sum().reset_index()
        dom_idx = dom_prem.groupby("strike", sort=False)["premium"].idxmax()
        dom_map = dom_prem.loc[dom_idx].set_index("strike")["bucket"].to_dict()

        agg["dom"] = agg["strike"].map(dom_map).fillna("")
        agg["status"] = agg["strike"].map(lambda s: _itm_otm_status(float(s), spot))
        agg["pc"] = [_pc_ratio(c, pu) for c, pu in zip(agg["calls"], agg["puts"], strict=True)]
        return agg

    # -- ranking / sentiment ----------------------------------------------

    def _rank(self, agg: pd.DataFrame, *, limit: int) -> pd.DataFrame:
        """Sort descending by ``rank_by`` and keep the top ``limit`` rows.

        ``rank_by == 'Premium'`` sorts by ``prem`` (script lines 324-325/340-342);
        any other value sorts by ``vol``. ``kind='stable'`` preserves first-seen
        order on ties — deterministic and as-of-invariant.
        """
        col = "prem" if self.params.rank_by == "Premium" else "vol"
        ordered = agg.sort_values(col, ascending=False, kind="stable").head(limit)
        return ordered.reset_index(drop=True)

    @staticmethod
    def _sentiment(pc_vol: float, pc_prem: float) -> tuple[str, int]:
        """Sentiment label + numeric code (script lines 317-319).

        ``pcVol>1.2 & pcPrem>1.2 -> ('Bearish', +1)``;
        ``pcVol<0.8 & pcPrem<0.8 -> ('Bullish', -1)``; else ``('Neutral', 0)``.
        The code sign tracks bearish skew (more puts -> higher P/C -> +1).
        """
        if pc_vol > 1.2 and pc_prem > 1.2:
            return "Bearish", 1
        if pc_vol < 0.8 and pc_prem < 0.8:
            return "Bullish", -1
        return "Neutral", 0

    @staticmethod
    def _nearest_strike(top_strikes: pd.DataFrame, *, spot: float) -> float | None:
        """Nearest-to-spot strike among the top strikes (script lines 377-385).

        Minimum ``abs(strike - spot)``, first-wins on ties (the script's strict
        ``<`` keeps the first encountered, i.e. the highest-ranked strike).
        Returns None when there are no top strikes or spot is not finite.
        """
        if top_strikes.empty or not np.isfinite(spot):
            return None
        strikes = top_strikes["strike"].to_numpy(dtype=float)
        diffs = np.abs(strikes - spot)
        return float(strikes[int(np.argmin(diffs))])

    # -- empty / params ----------------------------------------------------

    def _empty_result(self, *, spot: float, as_of: pd.Timestamp, fetched: int) -> IndicatorResult:
        """Result for "no rows survive the filters" (script lines 273-282).

        Sentiment is Neutral, every total is 0, both P/C ratios collapse to the
        ``c==0 & p==0 -> 1.00`` edge case, and the tables are empty.
        """
        empty_exp = pd.DataFrame(columns=["bucket", "vol", "calls", "puts", "prem", "pc"])
        empty_str = pd.DataFrame(
            columns=["strike", "vol", "calls", "puts", "prem", "dom", "status", "pc"]
        )
        metadata: dict[str, Any] = {
            "sentiment": "Neutral",
            "sentiment_code": 0,
            "pc_vol": 1.00,
            "pc_premium": 1.00,
            "total_calls_vol": 0.0,
            "total_puts_vol": 0.0,
            "total_calls_prem": 0.0,
            "total_puts_prem": 0.0,
            "top_expiries": empty_exp,
            "top_strikes": empty_str,
            "nearest_strike": None,
            "fetched": fetched,
            "kept": 0,
        }
        return IndicatorResult(
            name=self.name,
            values=pd.Series(dtype=float, name="top_strike_premium"),
            metadata=metadata,
            params=self._param_dict(spot=spot, as_of=as_of),
        )

    def _param_dict(self, *, spot: float, as_of: pd.Timestamp) -> dict[str, Any]:
        p = self.params
        return {
            "min_size": p.min_size,
            "min_dte": p.min_dte,
            "max_dte": p.max_dte,
            "include_0dte": p.include_0dte,
            "rank_by": p.rank_by,
            "include_otm": p.include_otm,
            "include_itm": p.include_itm,
            "spot": float(spot),
            "as_of": as_of,
            "causal_note": (
                "as-of invariant: rows with timestamp > as_of dropped before any "
                "aggregation; appending later rows never changes the as_of output"
            ),
        }

    # -- validation --------------------------------------------------------

    @staticmethod
    def _validate_flow(df: pd.DataFrame) -> None:
        """Validate the normalised flow frame has the required columns."""
        missing = [c for c in NORMALIZED_FLOW_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(
                f"flow frame missing required columns: {missing}. "
                f"Required: {list(NORMALIZED_FLOW_COLUMNS)}; got: {list(df.columns)}"
            )


# ---------------------------------------------------------------------------
# UW adapter
# ---------------------------------------------------------------------------

# The 0DTE capture store (tables: spot/chain/gex/tide) has NO flow table yet, so
# there is nothing local to read — the adapter pulls live from Unusual Whales.
# The closest UW analogue to the script's ``request.unusual_options`` tape is the
# rule-aggregated flow-alerts endpoint already used by the S-FLOW sleeve.
_UW_FLOW_ENDPOINT = "/api/option-trades/flow-alerts"

# Field-name mapping: TrendSpider's ``unusual_options`` row -> UW flow-alert row.
# The script's premium proxy is ``costBasis * size``; UW already provides the
# product as ``total_premium``, so the adapter uses that directly.
_UW_TYPE_FIELD = "type"
_UW_SIZE_FIELD = "volume"
_UW_STRIKE_FIELD = "strike"
_UW_PREMIUM_FIELD = "total_premium"
_UW_TS_FIELD = "created_at"
_UW_EXPIRY_FIELD = "expiry"


def _coerce_float(value: Any) -> float | None:
    """Parse UW's decimal-string numeric fields to float. None on failure."""
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(out):
        return None
    return out


def normalize_uw_flow(
    payload: dict[str, Any] | list[dict[str, Any]],
    *,
    as_of: pd.Timestamp,
) -> pd.DataFrame:
    """Normalise a UW flow-alerts payload into :data:`NORMALIZED_FLOW_COLUMNS`.

    Accepts either the raw ``{"data": [...]}`` envelope or a bare list of rows.
    Each UW row is mapped::

        type     <- 'CALL' if option_type/type startswith 'C' else 'PUT'
        size     <- volume (contracts)
        strike   <- strike
        dte      <- round((expiry_date - as_of).days)   [from 'expiry' YYYY-MM-DD]
        premium  <- total_premium  (UW already provides costBasis*size)
        timestamp<- created_at      (tz-aware ISO 8601)

    Rows missing any required field, or with an unparseable type/timestamp, are
    dropped (the script's ``continue`` guards). No synthetic values are ever
    substituted. This function is pure (no network) and is unit-tested with a
    fixture dict.
    """
    rows = payload.get("data", []) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError(f"UW flow payload must be a list or have a 'data' list; got {type(rows)}")

    as_of_ts = pd.Timestamp(as_of)
    if as_of_ts.tzinfo is None:
        as_of_ts = as_of_ts.tz_localize("UTC")

    records: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue

        raw_type = row.get("option_type") or row.get(_UW_TYPE_FIELD)
        if not isinstance(raw_type, str) or not raw_type:
            continue
        opt_type = "CALL" if raw_type.upper().startswith("C") else "PUT"

        size = _coerce_float(row.get(_UW_SIZE_FIELD) or row.get("size"))
        strike = _coerce_float(row.get(_UW_STRIKE_FIELD))
        premium = _coerce_float(row.get(_UW_PREMIUM_FIELD))
        if size is None or strike is None or premium is None:
            continue

        ts_raw = row.get(_UW_TS_FIELD) or row.get("timestamp")
        if ts_raw is None:
            continue
        try:
            ts = pd.Timestamp(ts_raw)
        except (ValueError, TypeError):
            continue
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")

        dte = _uw_dte(row, as_of=as_of_ts)
        if dte is None:
            continue

        records.append(
            {
                "type": opt_type,
                "size": int(round(size)),
                "strike": float(strike),
                "dte": int(dte),
                "premium": float(premium),
                "timestamp": ts,
            }
        )

    return pd.DataFrame.from_records(records, columns=list(NORMALIZED_FLOW_COLUMNS))


def _uw_dte(row: dict[str, Any], *, as_of: pd.Timestamp) -> int | None:
    """Days-to-expiry from a UW row, mirroring the script's DTE resolution.

    Prefers an explicit ``days_to_expiry``/``daysToExp`` field; otherwise derives
    it from ``expiry`` (``YYYY-MM-DD``) as ``round((expiry - as_of).days)``.
    Returns None when neither is available (the script drops such rows).
    """
    explicit = row.get("days_to_expiry")
    if explicit is None:
        explicit = row.get("daysToExp")
    if explicit is not None:
        val = _coerce_float(explicit)
        return None if val is None else int(round(val))

    expiry = row.get(_UW_EXPIRY_FIELD) or row.get("expiry_date") or row.get("expDate")
    if expiry is None:
        return None
    try:
        exp_ts = pd.Timestamp(expiry)
    except (ValueError, TypeError):
        return None
    if exp_ts.tzinfo is None:
        exp_ts = exp_ts.tz_localize(as_of.tzinfo or "UTC")
    return int(round((exp_ts - as_of).total_seconds() / 86400.0))


def flow_panel_from_uw(
    ticker: str,
    *,
    params: FlowPanelParams | None = None,
    client: UwClient | None = None,
    as_of: pd.Timestamp | None = None,
    spot: float | None = None,
) -> IndicatorResult:
    """Pull UW flow for ``ticker``, normalise it, and run :class:`FlowPanel`.

    The 0DTE capture store has no flow table today, so this pulls LIVE from UW
    (``/api/option-trades/flow-alerts``). It **fails loud**: a missing token or
    missing data raises (via :class:`~optionsr.data.uw.UwClient`); it never
    fabricates numbers. This function is import-safe — it is never exercised by a
    test that needs a live token.

    Args:
        ticker: underlying symbol (e.g. ``"SPY"``).
        params: :class:`FlowPanelParams` (defaults to the 7-14 DTE preset).
        client: an injected :class:`UwClient` (tests pass a fake/None). When
            None, a real client is constructed and will raise if no token.
        as_of: as-of cutoff (defaults to "now", UTC).
        spot: spot price. When None it must be derivable from the payload; if it
            cannot be resolved we raise rather than guess.

    Raises:
        optionsr.data.uw.UwAuthError: if no UW token is available.
        optionsr.data.uw.UwApiError: on any UW transport / parse failure.
        ValueError: if spot cannot be resolved (we never guess a spot).
    """
    from optionsr.data.uw import UwClient as _UwClient

    as_of_ts = pd.Timestamp(as_of) if as_of is not None else pd.Timestamp.now(tz="UTC")

    owns_client = client is None
    uw = (
        client
        if client is not None
        else _UwClient(
            allowed_endpoints=[_UW_FLOW_ENDPOINT],
            sleeve="tsp_flow_panel",
        )
    )
    try:
        payload = uw.fetch(
            _UW_FLOW_ENDPOINT,
            params={"ticker_symbol": ticker},
            cache_ttl=60,
        )
    finally:
        if owns_client:
            uw.close()

    flow_df = normalize_uw_flow(payload, as_of=as_of_ts)

    resolved_spot = spot if spot is not None else _resolve_spot(payload)
    if resolved_spot is None or not np.isfinite(resolved_spot):
        raise ValueError(
            "FlowPanel: could not resolve a spot price for "
            f"{ticker!r}; pass spot= explicitly (no spot is ever guessed)"
        )

    return FlowPanel(params).compute(flow_df, spot=float(resolved_spot), as_of=as_of_ts)


def _resolve_spot(payload: dict[str, Any] | list[dict[str, Any]]) -> float | None:
    """Best-effort spot extraction from a UW payload (None if absent).

    Looks for an ``underlying_price`` / ``stock_price`` field on the envelope or
    the first row. Returns None when nothing is found — the caller then raises
    (we never fabricate a spot).
    """
    if isinstance(payload, dict):
        for key in ("underlying_price", "stock_price", "spot"):
            val = _coerce_float(payload.get(key))
            if val is not None:
                return val
        rows = payload.get("data")
    else:
        rows = payload
    if isinstance(rows, list) and rows and isinstance(rows[0], dict):
        for key in ("underlying_price", "stock_price", "spot"):
            val = _coerce_float(rows[0].get(key))
            if val is not None:
                return val
    return None
