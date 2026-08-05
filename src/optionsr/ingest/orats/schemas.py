"""Per-source ORATS DataFrame schemas (LOCK-009 v2 §4).

Each of the 13 ORATS sources has a fixed parquet column contract. The
schemas here are the single source of truth for:

  - which columns must be present after parsing an ORATS payload,
  - which columns the backfill writer's strict-validation gate checks
    for fail-loud "unknown field" detection,
  - which (ticker, trade_date) keys identify a row uniquely (used by
    the integrity manifest checksum).

We do not validate row-by-row via pydantic (``/hist/strikes`` returns
hundreds of rows per ticker-day and per-row construction would dominate
the backfill cost). Instead each schema is a ``BaseModel`` describing
the *column set*, and ``validate_dataframe`` is the loud gate.

Derived sources (``gex_real``, ``vix_slope``) are listed for path
enumeration only — the backfill writer never produces objects for them.
Their feature pipelines live under Lead-C ownership and write to the
same bucket via a separate, post-Q.3 PR.
"""

from __future__ import annotations

from typing import Final, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict


class SourceSchema(BaseModel):
    """Column contract for one ORATS source.

    Attributes:
        name: Source identifier (matches the on-disk prefix segment).
        endpoint: ORATS REST path, or ``"derived"`` for downstream pipelines.
        required_columns: Columns that must exist in the parsed DataFrame.
            ``validate_dataframe`` raises if any are missing.
        dtype_map: Expected pandas dtype per column. Used as a
            best-effort cast; mismatched dtypes are coerced where possible
            and rejected when coercion would be lossy.
        primary_key: Columns that, together, identify a row uniquely
            within a single (ticker, source) partition. Used by the
            manifest's row-key hash.
        sparse: Sources that emit zero or one row per trading day
            (``divs``, ``earnings``, ``splits``). The backfill writer
            tolerates empty parquets for these sources because most
            trading days have no event.
        derived: ``True`` for ``gex_real`` and ``vix_slope`` — the writer
            never produces objects for derived sources.
        allow_all_nan_columns: Required columns that may legitimately be
            100% NaN within a single month partition, exempted from the
            all-NaN fail-loud check. Used by ``iv_surface`` (P1.3): the
            warm-up rule makes ``iv_pctile_1y`` structurally all-NaN for a
            ticker's first ~12 months, and sparse single-name chains can
            yield whole months without a derivable ATM node or skew.
        query_mode: ORATS API query semantics for this source (PR-Q.2.5).

            ``"range"`` — the endpoint accepts a comma-separated
            ``tradeDate=YYYY-MM-DD,YYYY-MM-DD`` range; a single GET
            covers the full month.  Only ``/hist/dailies`` supports this.

            ``"per_day"`` — the endpoint only accepts a single
            ``tradeDate=YYYY-MM-DD`` parameter; a separate GET is issued
            for each business day in the month.  Applies to ``cores``,
            ``strikes``, ``summaries``, ``monies/implied``,
            ``monies/forecast``, ``hvs``, ``ivrank``.

            ``"ticker_only"`` — the endpoint accepts no ``tradeDate``
            parameter at all; a single ticker-scoped GET is issued and
            the caller slices the result to the month bounds.  Applies to
            the three sparse corporate-action sources: ``divs``,
            ``earnings``, ``splits``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    endpoint: str
    required_columns: tuple[str, ...]
    dtype_map: dict[str, str]
    primary_key: tuple[str, ...]
    sparse: bool = False
    derived: bool = False
    allow_all_nan_columns: tuple[str, ...] = ()
    query_mode: Literal["range", "per_day", "ticker_only"] = "range"


# ---------------------------------------------------------------------------
# Schema registry — keyed by on-disk source segment
# ---------------------------------------------------------------------------

_COMMON_DTYPES: dict[str, str] = {
    "trade_date": "object",  # ISO-8601 string YYYY-MM-DD
    "ticker": "object",
}


# Raw sources (11) ---------------------------------------------------------

_CORES = SourceSchema(
    name="cores",
    endpoint="hist/cores",
    required_columns=(
        "trade_date",
        "ticker",
        "atm_iv_30d",
        "atm_iv_60d",
        "atm_iv_90d",
        "iv_pctile_1y",
        "skew_30d",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "atm_iv_30d": "float64",
        "atm_iv_60d": "float64",
        "atm_iv_90d": "float64",
        "iv_pctile_1y": "float64",
        "skew_30d": "float64",
    },
    primary_key=("trade_date", "ticker"),
    query_mode="per_day",
)

_STRIKES = SourceSchema(
    name="strikes",
    endpoint="hist/strikes",
    required_columns=(
        "trade_date",
        "ticker",
        "expir_date",
        "strike",
        "option_type",
        "bid",
        "ask",
        "mid_iv",
        "delta",
        "gamma",
        "theta",
        "vega",
        "open_interest",
        "volume",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "expir_date": "object",
        "strike": "float64",
        "option_type": "object",  # "C" or "P"
        "bid": "float64",
        "ask": "float64",
        "mid_iv": "float64",
        "delta": "float64",
        "gamma": "float64",
        "theta": "float64",
        "vega": "float64",
        "open_interest": "int64",
        "volume": "int64",
    },
    primary_key=("trade_date", "ticker", "expir_date", "strike", "option_type"),
    query_mode="per_day",
)

_DAILIES = SourceSchema(
    name="dailies",
    endpoint="hist/dailies",
    required_columns=("trade_date", "ticker", "open", "high", "low", "close", "volume"),
    dtype_map={
        **_COMMON_DTYPES,
        "open": "float64",
        "high": "float64",
        "low": "float64",
        "close": "float64",
        "volume": "int64",
    },
    primary_key=("trade_date", "ticker"),
    query_mode="range",
)

_MONIES_IMPLIED = SourceSchema(
    name="monies_implied",
    endpoint="hist/monies/implied",
    required_columns=("trade_date", "ticker", "tenor_days", "moneyness", "iv"),
    dtype_map={
        **_COMMON_DTYPES,
        "tenor_days": "int64",
        "moneyness": "float64",
        "iv": "float64",
    },
    primary_key=("trade_date", "ticker", "tenor_days", "moneyness"),
    query_mode="per_day",
)

_MONIES_FORECAST = SourceSchema(
    name="monies_forecast",
    endpoint="hist/monies/forecast",
    required_columns=("trade_date", "ticker", "tenor_days", "moneyness", "iv_forecast"),
    dtype_map={
        **_COMMON_DTYPES,
        "tenor_days": "int64",
        "moneyness": "float64",
        "iv_forecast": "float64",
        # Read-time derived columns (orats_lake._derive_monies_forecast), NOT stored
        # in the parquet on S3. Declared here only so a dtype check is honest if they
        # are present; deliberately absent from required_columns so the integrity
        # audit stays green for any partition written before PR-EDGE-01-derived-columns.
        "iv_fcst_ratio": "float64",
        "iv_fcst_ratio_pctile_1y": "float64",
    },
    primary_key=("trade_date", "ticker", "tenor_days", "moneyness"),
    query_mode="per_day",
)

_SUMMARIES = SourceSchema(
    name="summaries",
    endpoint="hist/summaries",
    # PR-Q.2.7: ``term_slope`` removed — not present in ORATS /hist/summaries
    # response (probe 2026-05-22 confirmed).  f5a computes term_slope_30_90
    # from iv_30d_smv / iv_90d_smv directly.
    # PR-Q.4-fix: ``dlt25Iv30d`` and ``dlt75Iv30d`` added to dtype_map as
    # optional forward-compat columns.  Not in required_columns so that
    # parquets written before PR-Q.4-fix validate cleanly.  New backfills
    # will include them; ``compute_volspread_history`` uses them when present.
    required_columns=(
        "trade_date",
        "ticker",
        "iv_30d_smv",
        "iv_60d_smv",
        "iv_90d_smv",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "iv_30d_smv": "float64",
        "iv_60d_smv": "float64",
        "iv_90d_smv": "float64",
        "dlt25Iv30d": "float64",  # skew: 25-delta call IV at 30d tenor (decimal)
        "dlt75Iv30d": "float64",  # skew: 75-delta call IV at 30d tenor (decimal)
    },
    primary_key=("trade_date", "ticker"),
    query_mode="per_day",
)

_HVS = SourceSchema(
    name="hvs",
    endpoint="hist/hvs",
    # PR-Q.2.7: ``hv_180d`` and ``hv_360d`` removed from required_columns —
    # probe (2026-05-22) confirmed that neither ``orHv180d`` nor ``orHv365d``
    # is returned by ORATS on the current token plan.  Both columns are kept
    # in ``dtype_map`` as forward-compat stubs so that parsers writing NaN
    # values for these columns do not trigger the unknown-column gate.
    # When the plan is upgraded, add them back to required_columns.
    required_columns=(
        "trade_date",
        "ticker",
        "hv_5d",
        "hv_10d",
        "hv_20d",
        "hv_30d",
        "hv_60d",
        "hv_90d",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "hv_5d": "float64",
        "hv_10d": "float64",
        "hv_20d": "float64",
        "hv_30d": "float64",
        "hv_60d": "float64",
        "hv_90d": "float64",
        # Forward-compat: not in required_columns until plan includes orHv180d/365d.
        "hv_180d": "float64",
        "hv_360d": "float64",
    },
    primary_key=("trade_date", "ticker"),
    query_mode="per_day",
)

_IVRANK = SourceSchema(
    name="ivrank",
    endpoint="hist/ivrank",
    required_columns=("trade_date", "ticker", "iv_rank", "iv_pct"),
    dtype_map={
        **_COMMON_DTYPES,
        "iv_rank": "float64",
        "iv_pct": "float64",
    },
    primary_key=("trade_date", "ticker"),
    query_mode="per_day",
)

_DIVS = SourceSchema(
    name="divs",
    endpoint="hist/divs",
    required_columns=("ex_date", "ticker", "dividend"),
    dtype_map={
        "ex_date": "object",
        "ticker": "object",
        "dividend": "float64",
    },
    primary_key=("ex_date", "ticker"),
    sparse=True,
    query_mode="ticker_only",
)

_EARNINGS = SourceSchema(
    name="earnings",
    endpoint="hist/earnings",
    required_columns=("report_date", "ticker", "am_pm"),
    dtype_map={
        "report_date": "object",
        "ticker": "object",
        "am_pm": "object",  # "AM" / "MID" / "PM" / "Unspecified"
    },
    primary_key=("report_date", "ticker"),
    sparse=True,
    query_mode="ticker_only",
)

_SPLITS = SourceSchema(
    name="splits",
    endpoint="hist/splits",
    required_columns=("ex_date", "ticker", "ratio_num", "ratio_den"),
    dtype_map={
        "ex_date": "object",
        "ticker": "object",
        "ratio_num": "float64",
        "ratio_den": "float64",
    },
    primary_key=("ex_date", "ticker"),
    sparse=True,
    query_mode="ticker_only",
)


# Derived sources (2) ------------------------------------------------------

_GEX_REAL = SourceSchema(
    name="gex_real",
    endpoint="derived",
    required_columns=("trade_date", "ticker", "gex_total", "gex_call", "gex_put"),
    dtype_map={
        **_COMMON_DTYPES,
        "gex_total": "float64",
        "gex_call": "float64",
        "gex_put": "float64",
    },
    primary_key=("trade_date", "ticker"),
    derived=True,
)

_VIX_SLOPE = SourceSchema(
    name="vix_slope",
    endpoint="derived",
    required_columns=("trade_date", "ticker", "vix_slope"),
    dtype_map={
        **_COMMON_DTYPES,
        "vix_slope": "float64",
    },
    primary_key=("trade_date", "ticker"),
    derived=True,
)


# Lake-derived datasets with a dedicated chartered writer (2) ---------------

_IV_SURFACE = SourceSchema(
    # Chain-DERIVED from the transcoded strikes lake (LOCK-048 am-001 A3;
    # P1.3). NOT an ORATS REST source: deliberately absent from RAW_SOURCES /
    # DERIVED_SOURCES / ALL_SOURCES so the retired REST driver
    # (scripts/backfill_orats.py) can never enumerate it. Sole writer:
    # optionsr.ingest.orats.iv_surface via scripts/ingest/derive_iv_surface.py.
    # ``derived`` stays False: unlike gex_real/vix_slope this source HAS a
    # writer that must pass validate_dataframe.
    name="iv_surface",
    endpoint="derived",
    required_columns=(
        "trade_date",
        "ticker",
        "atm_iv_30d",
        "atm_iv_60d",
        "atm_iv_90d",
        "skew_30d",
        "term_slope_30_90",
        "iv_pctile_1y",
        "n_expiries_used_30d",
        "atm_support_30d",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "atm_iv_30d": "float64",  # decimal (never the cores percent scale)
        "atm_iv_60d": "float64",
        "atm_iv_90d": "float64",
        "skew_30d": "float64",  # 25-delta putIV - callIV at the 30d node, decimal
        "term_slope_30_90": "float64",
        "iv_pctile_1y": "float64",  # 0-100; NaN until 252 trailing obs (warm-up rule)
        "n_expiries_used_30d": "int64",
        "atm_support_30d": "int64",
        # --- SCHEMA v2 columns (LOCK-048 am-002 A1; IV_SURFACE_V2_SPEC.md §3).
        # In dtype_map (so the v2 writer passes the unknown-column gate) but
        # deliberately NOT in required_columns — the monies_forecast precedent:
        # the integrity audit stays green for v1 partitions written before the
        # v2 re-derivation. The v2 writer enforces its full 20-column pin
        # itself (iv_surface_v2._validate_v2_frame).
        "rr25_30d": "float64",  # 25-delta callIV - putIV at 30d node (== -skew_30d)
        "smile_curv_30d": "float64",  # quadratic IV-vs-log-moneyness coefficient
        "iv_rv_gap_30d": "float64",  # atm_iv_30d - rv_21d (bars; NaN pre-2016-07)
        "vol_of_vol_30d": "float64",  # trailing-21-obs std of atm_iv_30d (min 15)
        "vol_spread_30d": "float64",  # OI-weighted strike-matched call-put IV spread
        "net_gamma_oi": "float64",  # net dealer-gamma proxy / trailing $ volume
        "d_oi_net_1d": "float64",  # d(call OI - put OI) / trailing-21 mean total OI
        "implied_event_move": "float64",  # Dubinsky-class one-event sigma, decimal
        "event_kink_days": "float64",  # dte of the kinked front expiry (diagnostic)
        "borrow_30d": "float64",  # vendor residual financing rate at 30d, decimal
    },
    primary_key=("trade_date", "ticker"),
    # Warm-up months are all-NaN iv_pctile_1y BY DESIGN; sparse single-name
    # chains can produce whole months without an ATM node or a two-sided skew.
    # Every v2 value column is structurally NaN-able too: warm-up windows
    # (vol_of_vol/d_oi_net), absent local raw-SMV financing days (borrow,
    # smile_curv, net_gamma_oi), the pre-2016-07 bars boundary (iv_rv_gap,
    # net_gamma_oi), and episodic event kinks (implied_event_move).
    allow_all_nan_columns=(
        "atm_iv_30d",
        "atm_iv_60d",
        "atm_iv_90d",
        "skew_30d",
        "term_slope_30_90",
        "iv_pctile_1y",
        "rr25_30d",
        "smile_curv_30d",
        "iv_rv_gap_30d",
        "vol_of_vol_30d",
        "vol_spread_30d",
        "net_gamma_oi",
        "d_oi_net_1d",
        "implied_event_move",
        "event_kink_days",
        "borrow_30d",
    ),
)

_UNDERLYING_FEATURES = SourceSchema(
    # Bars-DERIVED from the LOCAL Massive bars mirror (LOCK-048 am-002 A1b;
    # substrate 2016-07+). NOT an ORATS source at all: registered here solely
    # because the MonthPartition store's manifest/validation plumbing keys on
    # this registry (the iv_surface precedent). Deliberately absent from
    # RAW_SOURCES / DERIVED_SOURCES / ALL_SOURCES so the retired REST driver
    # can never enumerate it. Sole writer:
    # optionsr.ingest.massive_bars.underlying_features via
    # scripts/ingest/derive_underlying_features.py. ``derived`` stays False:
    # like iv_surface this source HAS a writer that must pass
    # validate_dataframe.
    name="underlying_features",
    endpoint="derived",
    required_columns=(
        "trade_date",
        "ticker",
        "idio_vol_21d",
        "correl_spy_252d",
        "ret_21d",
        "dollar_vol_pctile_21d",
        # DF-3(b) am-004 A5: split-adjusted daily share volume (ORATS dailies.volume
        # parity) — the Massive-volume surface the ETF-volume campaign triggers on.
        "volume",
        # Realized-vol family (derivation_version 2, LOCK-048 am-004): hv_{20,60}d
        # close-to-close (ORATS clsHv parity) + _yz Yang-Zhang + _gk Garman-Klass.
        "hv_20d",
        "hv_20d_yz",
        "hv_20d_gk",
        "hv_60d",
        "hv_60d_yz",
        "hv_60d_gk",
        # hv_{5,10}d extension (derivation_version 3): identical estimators at the
        # PREREGISTERED windows of GEN-hv5-overshoot-vrp (hvs.hv_5d) and
        # GEN-rv10spike-dipbuy-cdv-01 (hvs.hv_10d) — generated_edges.json
        # (LOCK-040 D6.1 provenance). Appended after the v2 trios (append precedent).
        "hv_5d",
        "hv_5d_yz",
        "hv_5d_gk",
        "hv_10d",
        "hv_10d_yz",
        "hv_10d_gk",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "idio_vol_21d": "float64",  # daily-return units; 21d residual std, 252d OLS vs SPY
        "correl_spy_252d": "float64",  # trailing-252-obs Pearson vs SPY
        "ret_21d": "float64",  # adjusted-close 21-observation simple return
        "dollar_vol_pctile_21d": "float64",  # cross-sectional percentile (0, 100]
        "volume": "float64",  # split-adjusted daily share volume (fractional in recent era)
        "hv_20d": "float64",  # close-to-close annualized realized vol (ORATS clsHv20d)
        "hv_20d_yz": "float64",  # Yang-Zhang annualized realized vol, 20d
        "hv_20d_gk": "float64",  # Garman-Klass annualized realized vol, 20d
        "hv_60d": "float64",  # close-to-close annualized realized vol (ORATS clsHv60d)
        "hv_60d_yz": "float64",  # Yang-Zhang annualized realized vol, 60d
        "hv_60d_gk": "float64",  # Garman-Klass annualized realized vol, 60d
        "hv_5d": "float64",  # close-to-close annualized realized vol (ORATS clsHv5d), v3
        "hv_5d_yz": "float64",  # Yang-Zhang annualized realized vol, 5d, v3
        "hv_5d_gk": "float64",  # Garman-Klass annualized realized vol, 5d, v3
        "hv_10d": "float64",  # close-to-close annualized realized vol (ORATS clsHv10d), v3
        "hv_10d_yz": "float64",  # Yang-Zhang annualized realized vol, 10d, v3
        "hv_10d_gk": "float64",  # Garman-Klass annualized realized vol, 10d, v3
    },
    primary_key=("trade_date", "ticker"),
    # Warm-up months are all-NaN BY DESIGN (min_periods boundaries: 126 paired
    # obs for idio/correl, 22 obs for ret_21d, 15 obs for the dollar-volume
    # mean, N obs for each hv_Nd*) — a new listing's first months publish as
    # honest NaN coverage.
    allow_all_nan_columns=(
        "idio_vol_21d",
        "correl_spy_252d",
        "ret_21d",
        "dollar_vol_pctile_21d",
        "hv_20d",
        "hv_20d_yz",
        "hv_20d_gk",
        "hv_60d",
        "hv_60d_yz",
        "hv_60d_gk",
        "hv_5d",
        "hv_5d_yz",
        "hv_5d_gk",
        "hv_10d",
        "hv_10d_yz",
        "hv_10d_gk",
    ),
)


_STRIKES_EXT = SourceSchema(
    # Per-contract recovery of the dropped ORATS SMV strikes fields (LOCK-048
    # amendment 005 / DF-2). Keyed IDENTICALLY to the frozen `strikes` contract
    # so it joins 1:1 to the chain; the frozen strikes v1 partitions stay
    # byte-identical (am-005 A1). NOT an ORATS REST source: registered here
    # solely because the MonthPartition store's manifest/validation plumbing
    # keys on this registry (the iv_surface / underlying_features precedent).
    # Deliberately absent from RAW_SOURCES / DERIVED_SOURCES / ALL_SOURCES so the
    # retired REST driver can never enumerate it. Sole writer:
    # optionsr.ingest.orats.strikes_ext via scripts/ingest/derive_strikes_ext.py.
    # `derived` stays False: like iv_surface this source HAS a writer that must
    # pass validate_dataframe. Physical types (am-005 A2a): residual_rate_data is
    # the vendor string field (never coerced); every other recovered value is a
    # double; the PK types match `strikes`.
    name="strikes_ext",
    endpoint="derived",
    required_columns=(
        "trade_date",
        "ticker",
        "expir_date",
        "strike",
        "option_type",
        "smooth_smv_vol",
        "ext_vol",
        "iv_spread",
        "iv_bid",
        "iv_ask",
        "i_rate",
        "div_rate",
        "residual_rate_data",
        "stk_px",
        "spot_px",
        "yte",
        "rho",
        "phi",
        "driftless_theta",
        "theo_value",
        "ext_theo",
    ),
    dtype_map={
        **_COMMON_DTYPES,
        "expir_date": "object",
        "strike": "float64",
        "option_type": "object",  # "C" or "P"
        "smooth_smv_vol": "float64",  # smoothSmvVol (smoothed chain vol estimator)
        "ext_vol": "float64",  # extVol (external-vol chain estimator)
        "iv_spread": "float64",  # per-side {c,p}AskIv - {c,p}BidIv (DERIVED)
        "iv_bid": "float64",  # {c,p}BidIv (leg feeding iv_spread)
        "iv_ask": "float64",  # {c,p}AskIv (leg feeding iv_spread)
        "i_rate": "float64",  # iRate (raw financing rate)
        "div_rate": "float64",  # divRate (raw dividend rate)
        "residual_rate_data": "object",  # residualRateData — vendor STRING, never coerced
        "stk_px": "float64",  # stkPx (underlier reference level)
        "spot_px": "float64",  # spot_px (ORATS spot; folds -> stk_px)
        "yte": "float64",  # yte (years-to-expiry)
        "rho": "float64",  # rho (rate-sensitivity greek)
        "phi": "float64",  # phi (dividend/carry-sensitivity greek)
        "driftless_theta": "float64",  # driftlessTheta (theta variant)
        "theo_value": "float64",  # {c,p}Value (ORATS fair value)
        "ext_theo": "float64",  # ext{C,P}Theo (external-vol theoretical value)
    },
    primary_key=("trade_date", "ticker", "expir_date", "strike", "option_type"),
    # Warm-up / thin-chain honest absences (am-005 operator decision 2): set
    # conservatively until the first-derivation evidence tightens it — the
    # smoothed/external vol estimators, the vendor residual-rate string, and the
    # external-vol theoretical are legitimately all-NaN on thin chains.
    allow_all_nan_columns=(
        "smooth_smv_vol",
        "ext_vol",
        "residual_rate_data",
        "ext_theo",
    ),
)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

RAW_SOURCES: Final[tuple[str, ...]] = (
    "cores",
    "strikes",
    "dailies",
    "monies_implied",
    "monies_forecast",
    "summaries",
    "hvs",
    "ivrank",
    "divs",
    "earnings",
    "splits",
)

DERIVED_SOURCES: Final[tuple[str, ...]] = ("gex_real", "vix_slope")

ALL_SOURCES: Final[tuple[str, ...]] = RAW_SOURCES + DERIVED_SOURCES

_REGISTRY: Final[dict[str, SourceSchema]] = {
    "cores": _CORES,
    "strikes": _STRIKES,
    "dailies": _DAILIES,
    "monies_implied": _MONIES_IMPLIED,
    "monies_forecast": _MONIES_FORECAST,
    "summaries": _SUMMARIES,
    "hvs": _HVS,
    "ivrank": _IVRANK,
    "divs": _DIVS,
    "earnings": _EARNINGS,
    "splits": _SPLITS,
    "gex_real": _GEX_REAL,
    "vix_slope": _VIX_SLOPE,
    "iv_surface": _IV_SURFACE,
    "underlying_features": _UNDERLYING_FEATURES,
    "strikes_ext": _STRIKES_EXT,
}


def get_schema(source: str) -> SourceSchema:
    """Return the column contract for ``source``.

    Raises:
        KeyError: if ``source`` is not one of the 13 LOCK-009 v2 sources or
            the three lake-derived datasets — ``iv_surface`` (LOCK-048 am-001
            A3), ``underlying_features`` (LOCK-048 am-002 A1b) and
            ``strikes_ext`` (LOCK-048 am-005).
    """
    if source not in _REGISTRY:
        raise KeyError(f"unknown ORATS source {source!r}; valid: {sorted(_REGISTRY.keys())}")
    return _REGISTRY[source]


# ---------------------------------------------------------------------------
# DataFrame validation
# ---------------------------------------------------------------------------


class SchemaValidationError(RuntimeError):
    """Raised when a parsed DataFrame violates its source schema."""


def validate_dataframe(df: pd.DataFrame, source: str) -> None:
    """Fail-loud DataFrame validation against the source schema.

    Checks (in order):
      1. ``source`` is registered.
      2. All required columns are present.
      3. No unknown columns sneak in (unknown = not in ``dtype_map``).
      4. Each required column has at least one non-NaN row, unless the
         source is sparse (``divs``, ``earnings``, ``splits``) — for
         sparse sources an empty frame is acceptable but the columns
         must still match.

    The dtype map is intentionally NOT enforced beyond column presence —
    pandas type coercion is handled at write time. The hard contract is
    column-set equality and primary-key uniqueness.
    """
    schema = get_schema(source)

    if schema.derived:
        raise SchemaValidationError(
            f"refusing to validate derived source {source!r}: backfill writer "
            f"must never construct DataFrames for gex_real / vix_slope"
        )

    missing = [c for c in schema.required_columns if c not in df.columns]
    if missing:
        raise SchemaValidationError(
            f"{source}: missing required columns {missing} " f"(got {sorted(df.columns)})"
        )

    known = set(schema.dtype_map.keys())
    unknown = [c for c in df.columns if c not in known]
    if unknown:
        raise SchemaValidationError(
            f"{source}: unknown columns {unknown} not in schema; "
            f"refusing to write to preserve dtype contract"
        )

    if not schema.sparse:
        if df.empty:
            raise SchemaValidationError(
                f"{source}: DataFrame is empty (zero rows) — non-sparse source "
                f"must yield at least one row per trade date"
            )
        for col in schema.required_columns:
            if col in ("trade_date", "ticker", "ex_date", "report_date"):
                continue
            if col in schema.allow_all_nan_columns:
                continue  # structurally NaN-able (e.g. iv_surface warm-up months)
            if df[col].isna().all():
                raise SchemaValidationError(f"{source}: column {col!r} is 100% NaN")

    # Primary-key uniqueness — applies to all sources, sparse included.
    if not df.empty:
        dup_mask = df.duplicated(subset=list(schema.primary_key), keep=False)
        if dup_mask.any():
            n_dups = int(dup_mask.sum())
            raise SchemaValidationError(
                f"{source}: {n_dups} rows violate primary-key uniqueness " f"{schema.primary_key}"
            )
