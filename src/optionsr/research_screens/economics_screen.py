"""B2 economics screen — report-only gross-vs-friction survey (LOCK-052 D5 priority 1).

REPORT-ONLY, ZERO-TRIAL-CHARGE. This module surveys gross expectancy per
structure / tier / DTE-bucket over the discovery window, across all
chain-bearing tickers in the LOCAL lake mirror, with THREE parallel friction
overlays. There is NO pass/fail anywhere in this module: the distribution is
the deliverable, and every number it emits is descriptive. Specifically:

* It charges NO trials: it never touches a trial ledger, manifest, counter, or
  campaign artifact, and its outputs feed no gate verdict.
* It never imports the gate machinery (``optionsr.lib.afml.gates``,
  ``optionsr.agents.research.gate``, ``optionsr.agents.research.loop``) — a
  structural rail test asserts this on the source text
  (``tests/research_screens/test_economics_screen.py``).
* It is NOT a Stage-A screen. The cemetery's "IC-screen" rows come from a
  DIFFERENT mechanism (the Stage-A screen inside the research loop, which
  CHARGES trials against the statistical record). This module shares the word
  "screen" only in the colloquial sense of "survey"; nothing here writes to or
  reads from the cemetery, and nothing here counts against any multiplicity
  budget.

Axes (per priced event)
-----------------------
structure (7 PR-SIM-01 sims) x entry_date (monthly grid: the first trading
date with calendar-ticker data in each month of the discovery window) x
ticker (mirror-enumerated). Entries are UNCONDITIONAL calendar entries, not
signals — there is no observation date, so the runner's R9 t+1 entry shift
does not apply (nothing can leak from a trigger that does not exist).

Reported cells are structure x tier x dte_bucket, on TWO parallel tier axes:

* ``config_tier`` — ``CostModel.tier_for`` from the ratified
  ``config/costs.yaml`` (LOCK-005 am-001). Under that config the ~12k
  undeclared names all resolve to the ``mid_cap`` default tier, so this axis
  is NEARLY DEGENERATE by construction (stated in the outputs).
* ``width_quintile`` — an EMPIRICAL axis: per-structure quintiles of the
  per-event summed relative quoted spread at the traded legs, bucketed by
  percentile rank. This is descriptive bucketing of a report, NOT a
  threshold: no quintile edge gates anything.

``dte_bucket`` comes from the REALIZED dte of the sim-chosen expiry, in the
descriptive report buckets <=10 / 11-20 / 21-35 / 36-50 / >50 calendar days.
These bucket edges are report presentation, not decision boundaries.

Friction columns (all report-only; none gates anything)
-------------------------------------------------------
(a) ``lock005_cost`` — the sims' own ``cost_dollars`` (the post-ratification
    shared ``CostModel``). Every structure — the iron condor included since
    the LOCK-052 D5 #2 fix retired its ``credit * bps`` proxy (the 37-220x
    understatement) — charges the per-leg ``CostModel.from_yaml()`` schedule;
    any screen output produced BEFORE that fix priced condors on the retired
    proxy and is void as a ranking input. Read alongside the two independent
    overlays below.
(b) ``empirical_half_spread`` — sum over the traded legs of
    ``(ask - bid) / 2 * 100`` at entry, read from the SAME entry chain the sim
    priced against. The legs are recovered from the sims' own outputs
    (``legs_json`` for the five shared-schema sims; the strike columns for
    ``debit_vertical`` / ``iron_condor``, whose local ``PNL_COLUMNS`` carry no
    ``legs_json`` — diffed against ``sim_helpers.PNL_COLUMNS`` before use) and
    the quotes are looked up in the cached wide chain — the cleaner seam than
    re-deriving legs in-sim, because it reuses exactly the rows the sim traded
    (``src/optionsr/sleeves/_common/sim_helpers.py`` ``pnl_row``/``legs``).
(c) ``orats_width_cost_lo`` / ``orats_width_cost_hi`` — the PUBLISHED ORATS
    leg-count slippage schedule applied to the quoted package width (the
    package quoted width computed from leg NBBOs equals the sum of per-leg
    ``ask - bid``): 75% of width for 1-leg structures, 56% for 4-leg spreads.
    Source: optionsr_logs/"Quantitative Methodology Audit — Meta-Labeled
    Options-Spread Research Platform.md" line 137 (the Nasdaq/ORATS
    backtesting methodology). The published schedule gives NO 2-leg figure,
    so 2-leg structures report BOTH bracket endpoints (lo = 0.56 x width,
    hi = 0.75 x width) — deliberately NOT interpolated. The "53%" figure that
    appears in optionsr_logs/memos/SESSION-24_HANDOFF_2026-07-30.md:82 and
    optionsr_logs/memos/COSTS_TIER_PROPOSAL_2026-07-30.md:124,139 FAILED
    provenance verification (no published source) and is not used anywhere in
    this module.

BASIS NOTE (read before netting anything; amended by B4, SESSION-27 add.18 —
the pre-B4 text said the sims fill at CROSSED quotes): the sims fill every
leg at its own bid/ask MID, so the reported ``gross_pnl_dollars`` embeds NO
spread concession — the quoted-spread friction is charged exactly once,
inside ``lock005_cost`` (fees + config half-spread per leg). The
quote-derived overlays are therefore friction measures NOT already embedded
in gross — compare them to ``lock005_cost`` side by side; do not stack them
(only ``gross - lock005_cost`` reproduces the sims' own ``net_pnl``).

Data contract (local mirror only — no network, ever)
----------------------------------------------------
All reads are from the LOCAL mirrors under ``data/cache``:

* chains: ``<lake_root>/<TICKER>/strikes/yyyy=YYYY/mm=MM/*.parquet`` (long
  format), pivoted with the production ``_lake_long_to_wide_chain``
  (``src/optionsr/agents/research/campaign_runner.py``). This mirrors the
  read-only reader seam of ``scripts/research/leakage_probes.py``
  (``strikes_chain_reader``, line 135) rather than importing it: that script
  module imports ``evaluate_gate`` at module scope, which the zero-charge rail
  above forbids in this package's import graph.
* settlement closes: ``<bars_root>/<TICKER>/<YYYY>.parquet`` RAW daily closes
  (the shape of ``data/cache/massive_bars/massive-stocks/by-ticker``),
  mirroring ``leakage_probes.massive_underlying_reader`` (line 166). A span
  with no local settlement print is SKIPPED and counted — never fetched.

This module imports no S3/vendor client (no ``boto3`` anywhere in this file —
asserted by the rail test) and never writes to the lake, the cache, or any
ledger. Its only writes are the report files under the caller-supplied output
directory.

Window discipline
-----------------
The screen reads ONLY the discovery window: entry dates AND settlement/exit
dates must all fall on or before ``discovery_end``. Priced events whose
sim-chosen expiry crosses ``discovery_end`` are DROPPED and counted
(``expiry_crosses_discovery_end``), so no event's settlement reads past the
window even though the local bars mirror extends further.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from optionsr.agents.research.campaign_runner import _lake_long_to_wide_chain
from optionsr.sleeves._common.sim_helpers import CONTRACT_MULTIPLIER, CostModel

__all__ = [
    "DTE_BUCKET_LABELS",
    "LEG_COUNTS",
    "ORATS_WIDTH_PCT_1LEG",
    "ORATS_WIDTH_PCT_4LEG",
    "STRUCTURES",
    "WIDTH_QUINTILE_LABELS",
    "LocalBarsStore",
    "LocalChainStore",
    "ScreenResult",
    "aggregate_cells",
    "assign_width_quintiles",
    "available_months",
    "compute_event_frictions",
    "discover_universe",
    "drop_expiry_crossers",
    "dte_bucket",
    "harmonize_priced_rows",
    "monthly_entry_grid",
    "orats_width_bracket",
    "render_summary",
    "run_economics_screen",
    "run_structure_panel",
]

LOGGER = logging.getLogger("research_screens.economics_screen")

#: The seven PR-SIM-01 structures, exactly the keys of the campaign runner's
#: ``_SIM_DISPATCH`` (src/optionsr/agents/research/campaign_runner.py:256-264).
STRUCTURES: tuple[str, ...] = (
    "long_call",
    "long_put",
    "debit_vertical",
    "put_debit_vertical",
    "call_credit_vertical",
    "put_credit_vertical",
    "iron_condor",
)

#: Traded-leg counts per structure (drives the ORATS width schedule bracket).
LEG_COUNTS: dict[str, int] = {
    "long_call": 1,
    "long_put": 1,
    "debit_vertical": 2,
    "put_debit_vertical": 2,
    "call_credit_vertical": 2,
    "put_credit_vertical": 2,
    "iron_condor": 4,
}

#: Published ORATS slippage schedule, % of quoted package width. Source:
#: optionsr_logs/"Quantitative Methodology Audit ..."md:137 (Nasdaq/ORATS).
#: 1-leg = 75% of width; 4-leg = 56% of width. NO published 2-leg figure
#: exists — 2-leg structures report the [0.56, 0.75] bracket, never an
#: interpolation and never the provenance-failed "53%".
ORATS_WIDTH_PCT_1LEG: float = 0.75
ORATS_WIDTH_PCT_4LEG: float = 0.56

#: Descriptive report buckets over REALIZED dte (calendar days). Presentation
#: edges for a report table, not decision boundaries.
DTE_BUCKET_LABELS: tuple[str, ...] = ("<=10", "11-20", "21-35", "36-50", ">50")

#: Width-quintile labels, q1 = tightest fifth of the per-structure
#: rel-spread-sum distribution, q5 = widest. Descriptive bucketing only.
WIDTH_QUINTILE_LABELS: tuple[str, ...] = (
    "q1_tightest",
    "q2",
    "q3",
    "q4",
    "q5_widest",
)

_UNIFIED_EVENT_COLUMNS: tuple[str, ...] = (
    "ticker",
    "trade_date",
    "structure",
    "expiry",
    "dte",
    "dte_bucket",
    "config_tier",
    "is_credit",
    "entry_premium",
    "n_legs",
    "gross_pnl_dollars",
    "lock005_cost",
    "empirical_half_spread",
    "quoted_width_dollars",
    "rel_spread_sum",
    "orats_width_cost_lo",
    "orats_width_cost_hi",
    "settlement_underlying",
    "legs_json",
)


# --------------------------------------------------------------------------
# Local-mirror enumeration + readers (read-only; no network; no cache writes)
# --------------------------------------------------------------------------


def discover_universe(lake_root: Path) -> list[str]:
    """Every ticker with a local ``strikes`` mirror directory (sorted).

    Same predicate as ``discover_local_strikes_tickers``
    (src/optionsr/ingest/orats/iv_surface.py:648-653), applied to a root that
    IS the ``historical/`` directory (children are ticker dirs).
    """
    if not lake_root.is_dir():
        return []
    return sorted(p.name for p in lake_root.iterdir() if (p / "strikes").is_dir())


def _month_partition_path(lake_root: Path, ticker: str, year: int, month: int) -> Path:
    t = ticker.upper()
    return (
        lake_root
        / t
        / "strikes"
        / f"yyyy={year}"
        / f"mm={month:02d}"
        / f"{t}_strikes_{year}-{month:02d}.parquet"
    )


def available_months(
    lake_root: Path, ticker: str, months: Iterable[tuple[int, int]]
) -> set[tuple[int, int]]:
    """The subset of ``months`` whose exact strikes partition file exists.

    Pre-filter by ``Path.is_file()`` on the mirror's canonical filename
    (``{TICKER}_strikes_{YYYY-MM}.parquet``) so absent (ticker, month) pairs
    cost one stat call, never a read.
    """
    return {(y, m) for (y, m) in months if _month_partition_path(lake_root, ticker, y, m).is_file()}


class LocalChainStore:
    """Read-only, cached ``(ticker, trade_date) -> wide chain | None`` closure.

    Reads the month partition directly from the local mirror
    (``<lake_root>/<TICKER>/strikes/yyyy=YYYY/mm=MM/*.parquet``), filters to
    the exact date, and pivots via the production ``_lake_long_to_wide_chain``
    — the same semantics as ``leakage_probes.strikes_chain_reader``
    (scripts/research/leakage_probes.py:135), re-derived here because that
    script imports ``evaluate_gate`` at module scope (forbidden in this
    package's import graph). Never fetches, never writes.

    The per-(ticker, date) cache exists so the seven structure sims and the
    friction lookup all pay ONE parquet read per (ticker, date); the caller
    clears it per shard to bound memory.
    """

    def __init__(self, lake_root: Path) -> None:
        self._lake_root = lake_root
        self._cache: dict[tuple[str, dt.date], pd.DataFrame | None] = {}
        self.n_reads = 0

    def load(self, ticker: str, trade_date: dt.date) -> pd.DataFrame | None:
        key = (ticker.upper(), trade_date)
        if key in self._cache:
            cached = self._cache[key]
            return None if cached is None else cached
        chain = self._read(ticker, trade_date)
        self._cache[key] = chain
        return chain

    def _read(self, ticker: str, trade_date: dt.date) -> pd.DataFrame | None:
        pdir = (
            self._lake_root
            / ticker.upper()
            / "strikes"
            / f"yyyy={trade_date.year}"
            / f"mm={trade_date.month:02d}"
        )
        if not pdir.is_dir():
            return None
        frames = [pd.read_parquet(pq) for pq in sorted(pdir.glob("*.parquet"))]
        if not frames:
            return None
        self.n_reads += 1
        long_df = pd.concat(frames, ignore_index=True)
        day = pd.to_datetime(long_df["trade_date"]).dt.date == trade_date
        long_df = long_df.loc[day]
        if len(long_df) == 0:
            return None
        wide = _lake_long_to_wide_chain(long_df, trade_date)
        if wide is None or len(wide) == 0:
            return None
        # Normalise once here (idempotent for the sims, which re-run
        # ``pd.to_datetime`` on their own copies) so the friction lookup can
        # match ``expirDate`` against the sims' Timestamp ``expiry`` output.
        wide["expirDate"] = pd.to_datetime(wide["expirDate"])
        return wide

    def clear(self) -> None:
        self._cache.clear()


class LocalBarsStore:
    """Read-only, cached ``(ticker, on_date) -> raw close | None`` closure.

    Reads ``<bars_root>/<TICKER>/<YYYY>.parquet`` — the local Massive
    by-ticker mirror shape — mirroring
    ``leakage_probes.massive_underlying_reader``
    (scripts/research/leakage_probes.py:166). RAW (unadjusted) close, matching
    the raw option strikes (the campaign runner's own settlement convention,
    src/optionsr/agents/research/campaign_runner.py:1676-1695). ``None`` when
    the date has no local bar — the sims turn that into a structured
    settlement skip; this store NEVER fetches.
    """

    def __init__(self, bars_root: Path) -> None:
        self._bars_root = bars_root
        self._cache: dict[tuple[str, int], dict[dt.date, float] | None] = {}

    def close_on(self, ticker: str, on_date: dt.date) -> float | None:
        key = (ticker.upper(), on_date.year)
        if key not in self._cache:
            self._cache[key] = self._read_year(ticker, on_date.year)
        year_map = self._cache[key]
        if year_map is None:
            return None
        return year_map.get(on_date)

    def _read_year(self, ticker: str, year: int) -> dict[dt.date, float] | None:
        pq = self._bars_root / ticker.upper() / f"{year}.parquet"
        if not pq.is_file():
            return None
        df = pd.read_parquet(pq)
        date_col = "date" if "date" in df.columns else "trade_date"
        if date_col not in df.columns or "close" not in df.columns:
            return None
        dates = pd.to_datetime(df[date_col]).dt.date
        # Last print wins on duplicate dates (matches the reader it mirrors).
        return {d: float(c) for d, c in zip(dates, df["close"], strict=True)}

    def clear(self) -> None:
        self._cache.clear()


def _iter_months(window: tuple[dt.date, dt.date]) -> list[tuple[int, int]]:
    start, end = window
    out: list[tuple[int, int]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def monthly_entry_grid(
    lake_root: Path,
    calendar_ticker: str,
    window: tuple[dt.date, dt.date],
) -> tuple[list[dt.date], list[str]]:
    """First trading date with calendar-ticker strikes data in each month.

    The trading calendar is proxied by ``calendar_ticker``'s strikes
    partitions (SPY in production — present every session of the mirror; the
    proxy choice is stated in the outputs). Only dates INSIDE ``window`` are
    eligible; months whose partitions carry no in-window date are returned in
    ``empty_months`` (counted, never silently dropped).
    """
    grid: list[dt.date] = []
    empty: list[str] = []
    lo, hi = window
    for year, month in _iter_months(window):
        path = _month_partition_path(lake_root, calendar_ticker, year, month)
        label = f"{year}-{month:02d}"
        if not path.is_file():
            empty.append(label)
            continue
        dates = pd.to_datetime(pd.read_parquet(path, columns=["trade_date"])["trade_date"]).dt.date
        eligible = sorted({d for d in dates if lo <= d <= hi})
        if not eligible:
            empty.append(label)
            continue
        grid.append(eligible[0])
    return grid, empty


# --------------------------------------------------------------------------
# Sim dispatch (mirrors campaign_runner.py:1422-1471 shapes exactly)
# --------------------------------------------------------------------------


def _default_sim(structure: str) -> Callable[..., Any]:
    """Lazy-import the production sim (mirrors the runner's default factories,
    src/optionsr/agents/research/campaign_runner.py:1697-1730)."""
    if structure == "iron_condor":
        from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl

        return simulate_iron_condor_pnl
    if structure == "debit_vertical":
        from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl

        return simulate_debit_vertical_pnl
    if structure == "long_call":
        from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl

        return simulate_long_call_pnl
    if structure == "long_put":
        from optionsr.sleeves.A.long_put_sim import simulate_long_put_pnl

        return simulate_long_put_pnl
    if structure == "put_debit_vertical":
        from optionsr.sleeves.A.put_debit_vertical_sim import simulate_put_debit_vertical_pnl

        return simulate_put_debit_vertical_pnl
    if structure == "call_credit_vertical":
        from optionsr.sleeves.A.call_credit_vertical_sim import (
            simulate_call_credit_vertical_pnl,
        )

        return simulate_call_credit_vertical_pnl
    if structure == "put_credit_vertical":
        from optionsr.sleeves.A.put_credit_vertical_sim import (
            simulate_put_credit_vertical_pnl,
        )

        return simulate_put_credit_vertical_pnl
    raise ValueError(f"unknown structure {structure!r}")


def run_structure_panel(
    structure: str,
    triggers: pd.DataFrame,
    *,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel,
    sim: Callable[..., Any] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run one structure's sim over an unconditional (ticker, trade_date) panel.

    The three dispatch shapes mirror the campaign runner verbatim
    (src/optionsr/agents/research/campaign_runner.py:1422-1471): the condor
    keeps its ``orats_chain_loader`` kwarg; debit_vertical /
    put_credit_vertical take the None-defaulting expiry policy (None -> the
    sims' frozen defaults); the remaining four share the plain signature. All
    deltas/DTE are left at the sims' frozen defaults — this screen surveys the
    structures as wired, it does not tune them.
    """
    fn = sim if sim is not None else _default_sim(structure)
    if structure == "iron_condor":
        return fn(
            triggers,
            orats_chain_loader=chain_loader,
            underlying_loader=underlying_loader,
            cost_model=cost_model,
        )
    if structure in ("debit_vertical", "put_credit_vertical"):
        return fn(
            triggers,
            chain_loader=chain_loader,
            underlying_loader=underlying_loader,
            cost_model=cost_model,
            long_delta=None,
            short_delta=None,
            target_dte=None,
            target_dte_low=None,
            target_dte_high=None,
        )
    return fn(
        triggers,
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        cost_model=cost_model,
        long_delta=None,
        short_delta=None,
    )


# --------------------------------------------------------------------------
# Harmonisation of the three PNL_COLUMNS shapes into one event schema
# --------------------------------------------------------------------------


def harmonize_priced_rows(structure: str, pnl_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Map a sim's priced frame onto the unified event schema.

    Three shapes exist (diffed before use, per the shared-schema caveat):

    * the five shared-schema sims emit ``sim_helpers.PNL_COLUMNS`` with
      ``legs_json`` / ``entry_credit_or_debit`` / ``is_credit``;
    * ``debit_vertical`` emits its local ``PNL_COLUMNS``
      (src/optionsr/sleeves/A/debit_vertical_sim.py:107-124: ``long_K`` /
      ``short_K`` / ``entry_debit``, no ``legs_json``) — legs reconstructed as
      buy-call @ long_K, sell-call @ short_K;
    * ``iron_condor`` emits its local ``PNL_COLUMNS``
      (src/optionsr/sleeves/A/iron_condor_sim.py:121-136: four strike columns,
      ``entry_credit``) — legs reconstructed as sell-put @ short_put_K,
      buy-put @ long_put_K, sell-call @ short_call_K, buy-call @ long_call_K.

    ``gross_pnl_dollars`` is the sims' ``pnl_dollars`` — GROSS of costs in all
    three shapes; ``lock005_cost`` is their ``cost_dollars``.
    """
    out: list[dict[str, Any]] = []
    for _, row in pnl_df.iterrows():
        if structure == "iron_condor":
            legs = [
                {"type": "P", "side": "sell", "strike": float(row["short_put_K"])},
                {"type": "P", "side": "buy", "strike": float(row["long_put_K"])},
                {"type": "C", "side": "sell", "strike": float(row["short_call_K"])},
                {"type": "C", "side": "buy", "strike": float(row["long_call_K"])},
            ]
            entry_premium = float(row["entry_credit"])
            is_credit = True
            settlement = float(row["settlement"])
        elif structure == "debit_vertical":
            legs = [
                {"type": "C", "side": "buy", "strike": float(row["long_K"])},
                {"type": "C", "side": "sell", "strike": float(row["short_K"])},
            ]
            entry_premium = float(row["entry_debit"])
            is_credit = False
            settlement = float(row["settlement_underlying"])
        else:
            legs = json.loads(row["legs_json"])
            entry_premium = float(row["entry_credit_or_debit"])
            is_credit = bool(row["is_credit"])
            settlement = float(row["settlement_underlying"])
        out.append(
            {
                "ticker": str(row["ticker"]).upper(),
                "trade_date": pd.Timestamp(row["trade_date"]).date(),
                "structure": structure,
                "expiry": pd.Timestamp(row["expiry"]),
                "dte": int(row["dte"]),
                "is_credit": is_credit,
                "entry_premium": entry_premium,
                "n_legs": len(legs),
                "gross_pnl_dollars": float(row["pnl_dollars"]),
                "lock005_cost": float(row["cost_dollars"]),
                "settlement_underlying": settlement,
                "legs": legs,
            }
        )
    return out


def drop_expiry_crossers(
    events: list[dict[str, Any]], discovery_end: dt.date
) -> tuple[list[dict[str, Any]], int]:
    """Drop priced events whose sim-chosen expiry crosses ``discovery_end``.

    The screen reads ONLY the discovery window: entry AND settlement must fall
    on or before ``discovery_end``. Returns ``(kept, n_dropped)`` so the drop
    is counted, never silent.
    """
    kept = [e for e in events if e["expiry"].date() <= discovery_end]
    return kept, len(events) - len(kept)


# --------------------------------------------------------------------------
# Friction overlays (report-only)
# --------------------------------------------------------------------------


def orats_width_bracket(n_legs: int, quoted_width_dollars: float) -> tuple[float, float]:
    """The published ORATS width-schedule bracket for ``n_legs`` traded legs.

    1-leg: both endpoints = 75% of width. 4-leg: both endpoints = 56% of
    width. 2- and 3-leg: the published schedule gives no figure, so the
    bracket spans [56%, 75%] — endpoints reported, NEVER interpolated (module
    docstring, "53%" provenance note).
    """
    if n_legs <= 1:
        return (
            ORATS_WIDTH_PCT_1LEG * quoted_width_dollars,
            ORATS_WIDTH_PCT_1LEG * quoted_width_dollars,
        )
    if n_legs >= 4:
        return (
            ORATS_WIDTH_PCT_4LEG * quoted_width_dollars,
            ORATS_WIDTH_PCT_4LEG * quoted_width_dollars,
        )
    return (
        ORATS_WIDTH_PCT_4LEG * quoted_width_dollars,
        ORATS_WIDTH_PCT_1LEG * quoted_width_dollars,
    )


def compute_event_frictions(
    chain: pd.DataFrame | None,
    expiry: pd.Timestamp,
    legs: Sequence[Mapping[str, Any]],
) -> dict[str, float]:
    """Quote-derived friction columns for one priced event, from its entry chain.

    Per traded leg, read the leg's own side's ``bid``/``ask`` at (expiry,
    strike) from the SAME wide chain the sim priced against, then:

    * ``empirical_half_spread`` = sum of ``(ask - bid) / 2`` x 100 (dollars
      per 1-contract event);
    * ``quoted_width_dollars`` = sum of ``(ask - bid)`` x 100 — the package
      quoted width (package NBBO width equals the sum of leg widths);
    * ``rel_spread_sum`` = sum of ``(ask - bid) / mid`` (the width-quintile
      bucketing input; NaN when any leg mid is non-positive).

    Any missing leg row / missing quote yields NaN columns (the event keeps
    its gross P&L; the incompleteness is counted upstream). Crossed quotes
    (ask < bid) are kept as computed — descriptive, not sanitised.
    """
    nan = float("nan")
    if chain is None or len(chain) == 0:
        return {
            "empirical_half_spread": nan,
            "quoted_width_dollars": nan,
            "rel_spread_sum": nan,
        }
    exp_rows = chain[chain["expirDate"] == expiry]
    half_sum = 0.0
    width_sum = 0.0
    rel_sum = 0.0
    rel_ok = True
    for leg in legs:
        strike = float(leg["strike"])
        opt_type = str(leg["type"]).upper()
        rows = exp_rows[exp_rows["strike"] == strike]
        if len(rows) == 0:
            return {
                "empirical_half_spread": nan,
                "quoted_width_dollars": nan,
                "rel_spread_sum": nan,
            }
        r = rows.iloc[0]
        bid = r.get("callBidPrice") if opt_type == "C" else r.get("putBidPrice")
        ask = r.get("callAskPrice") if opt_type == "C" else r.get("putAskPrice")
        if bid is None or ask is None or pd.isna(bid) or pd.isna(ask):
            return {
                "empirical_half_spread": nan,
                "quoted_width_dollars": nan,
                "rel_spread_sum": nan,
            }
        spread = float(ask) - float(bid)
        half_sum += spread / 2.0
        width_sum += spread
        mid = (float(ask) + float(bid)) / 2.0
        if mid > 0:
            rel_sum += spread / mid
        else:
            rel_ok = False
    return {
        "empirical_half_spread": half_sum * CONTRACT_MULTIPLIER,
        "quoted_width_dollars": width_sum * CONTRACT_MULTIPLIER,
        "rel_spread_sum": rel_sum if rel_ok else nan,
    }


# --------------------------------------------------------------------------
# Descriptive bucketing + aggregation
# --------------------------------------------------------------------------


def dte_bucket(dte: int) -> str:
    """Descriptive report bucket over realized calendar DTE (module docstring)."""
    if dte <= 10:
        return DTE_BUCKET_LABELS[0]
    if dte <= 20:
        return DTE_BUCKET_LABELS[1]
    if dte <= 35:
        return DTE_BUCKET_LABELS[2]
    if dte <= 50:
        return DTE_BUCKET_LABELS[3]
    return DTE_BUCKET_LABELS[4]


def assign_width_quintiles(events: pd.DataFrame) -> pd.Series:
    """Per-structure quintile of ``rel_spread_sum`` by percentile rank.

    Computed WITHIN each structure (leg counts differ, so the summed relative
    spread is only comparable structure-to-structure after normalisation this
    report does not attempt). Percentile-rank bucketing is deterministic and
    degenerate-safe (ties share a rank; a single event lands in q1). Events
    with NaN ``rel_spread_sum`` get ``"unknown"``. Descriptive bucketing of a
    report — no quintile edge is a threshold.
    """
    out = pd.Series("unknown", index=events.index, dtype=object)
    for _, idx in events.groupby("structure").groups.items():
        vals = events.loc[idx, "rel_spread_sum"]
        finite = vals[np.isfinite(vals)]
        if len(finite) == 0:
            continue
        pct = finite.rank(method="average", pct=True)
        buckets = np.minimum((pct * 5).apply(np.ceil).astype(int), 5) - 1
        out.loc[finite.index] = [WIDTH_QUINTILE_LABELS[b] for b in buckets]
    return out


def _one_axis_cells(events: pd.DataFrame, tier_axis: str, tier_col: str) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for (structure, tier, bucket), grp in events.groupby(
        ["structure", tier_col, "dte_bucket"], sort=True
    ):
        gross = grp["gross_pnl_dollars"].astype(float)
        mean_abs_gross = float(gross.abs().mean())
        row: dict[str, Any] = {
            "row_kind": "cell",
            "structure": structure,
            "tier_axis": tier_axis,
            "tier": tier,
            "dte_bucket": bucket,
            "skip_reason": "",
            "n_events": int(len(grp)),
            "gross_mean": float(gross.mean()),
            "gross_median": float(gross.median()),
            "gross_std": float(gross.std(ddof=1)) if len(grp) > 1 else float("nan"),
            "gross_p5": float(gross.quantile(0.05)),
            "gross_p25": float(gross.quantile(0.25)),
            "gross_p75": float(gross.quantile(0.75)),
            "gross_p95": float(gross.quantile(0.95)),
        }
        for label, col in (
            ("lock005", "lock005_cost"),
            ("empirical", "empirical_half_spread"),
            ("orats_lo", "orats_width_cost_lo"),
            ("orats_hi", "orats_width_cost_hi"),
        ):
            vals = grp[col].astype(float)
            mean_cost = float(vals.mean())
            row[f"mean_cost_{label}"] = mean_cost
            row[f"median_cost_{label}"] = float(vals.median())
            # friction share = mean cost / mean |gross| (population: this
            # cell's priced events). |gross| in the denominator keeps the
            # share finite and sign-stable when the cell's mean gross is ~0.
            row[f"friction_share_{label}"] = (
                mean_cost / mean_abs_gross if mean_abs_gross > 0 else float("nan")
            )
        rows.append(row)
    return pd.DataFrame(rows)


def aggregate_cells(
    events: pd.DataFrame,
    skip_counts: Mapping[tuple[str, str, str], int],
) -> pd.DataFrame:
    """Per-cell aggregates on BOTH tier axes, plus structured skip rows.

    Cell rows (``row_kind="cell"``): structure x tier x dte_bucket with gross
    distribution stats and per-basis friction means/shares. Skip rows
    (``row_kind="skip"``): (structure, config_tier, reason) counts with
    ``dte_bucket="unpriced"`` — a skipped event has no realized expiry, so the
    DTE axis cannot apply to it.
    """
    frames: list[pd.DataFrame] = []
    if len(events):
        frames.append(_one_axis_cells(events, "config_tier", "config_tier"))
        frames.append(_one_axis_cells(events, "width_quintile", "width_quintile"))
    skip_rows = [
        {
            "row_kind": "skip",
            "structure": structure,
            "tier_axis": "config_tier",
            "tier": tier,
            "dte_bucket": "unpriced",
            "skip_reason": reason,
            "n_events": int(n),
        }
        for (structure, tier, reason), n in sorted(skip_counts.items())
    ]
    if skip_rows:
        frames.append(pd.DataFrame(skip_rows))
    if not frames:
        return pd.DataFrame(
            columns=["row_kind", "structure", "tier_axis", "tier", "dte_bucket", "skip_reason"]
        )
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------
# The screen runner
# --------------------------------------------------------------------------


@dataclass
class ScreenResult:
    """In-memory result of one screen run (also persisted to the output dir)."""

    events: pd.DataFrame
    cells: pd.DataFrame
    summary_md: str
    meta: dict[str, Any] = field(default_factory=dict)


def _chunks(seq: Sequence[str], size: int) -> Iterable[Sequence[str]]:
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def run_economics_screen(
    *,
    lake_root: Path,
    bars_root: Path,
    windows_dict: Mapping[str, Any],
    tickers: Sequence[str],
    entry_dates: Sequence[dt.date],
    output_dir: Path,
    structures: Sequence[str] = STRUCTURES,
    cost_model: CostModel | None = None,
    run_id: str = "ECONSCR-unstamped",
    universe_n: int | None = None,
    sample_seed: int | None = None,
    calendar_ticker: str = "SPY",
    coverage: Mapping[str, Any] | None = None,
    shard_size: int = 1024,
    progress: Callable[[str], None] | None = None,
) -> ScreenResult:
    """Run the report-only economics screen and write its three outputs.

    ``windows_dict`` is ``Windows.as_dict()`` from ``resolve_windows`` —
    embedded VERBATIM in every output as provenance. The screen prices only
    entries inside ``[discovery_start, discovery_end]`` and drops (counting)
    priced events whose expiry crosses ``discovery_end``.

    ``tickers`` is the priced population (the full mirror universe or a stated
    sample); ``universe_n`` is the full mirror-enumerated denominator, kept
    separate so a sampled run cannot masquerade as the full survey.

    Returns the in-memory :class:`ScreenResult`; side effects are exactly the
    three report files under ``output_dir`` (created if needed) and progress
    lines. No ledger, no lake, no cache, no network writes of any kind.
    """
    t0 = time.monotonic()
    say = progress if progress is not None else lambda msg: LOGGER.info("%s", msg)
    structures = tuple(structures)
    for s in structures:
        if s not in STRUCTURES:
            raise ValueError(f"unknown structure {s!r} (choose from {STRUCTURES})")
    discovery_end = dt.date.fromisoformat(str(windows_dict["discovery_window"][1]))
    discovery_start = dt.date.fromisoformat(str(windows_dict["discovery_window"][0]))
    bad_dates = [d for d in entry_dates if not (discovery_start <= d <= discovery_end)]
    if bad_dates:
        raise ValueError(f"entry dates outside the discovery window: {bad_dates[:5]}")

    cm = cost_model if cost_model is not None else CostModel.from_yaml()
    chain_store = LocalChainStore(lake_root)
    bars_store = LocalBarsStore(bars_root)
    tickers = [t.upper() for t in tickers]
    months_needed = sorted({(d.year, d.month) for d in entry_dates})
    avail: dict[str, set[tuple[int, int]]] = {
        t: available_months(lake_root, t, months_needed) for t in tickers
    }

    skip_counts: Counter[tuple[str, str, str]] = Counter()
    expiry_cross_by_structure: Counter[str] = Counter()
    friction_incomplete_by_structure: Counter[str] = Counter()
    cross_section: dict[str, int] = {}
    event_frames: list[pd.DataFrame] = []
    n_priced_total = 0

    for entry_date in sorted(entry_dates):
        month_label = f"{entry_date.year}-{entry_date.month:02d}"
        month_key = (entry_date.year, entry_date.month)
        month_tickers = [t for t in tickers if month_key in avail[t]]
        cross_section[month_label] = len(month_tickers)
        n_no_partition = len(tickers) - len(month_tickers)
        if n_no_partition:
            for s in structures:
                # A ticker with no local month partition cannot be priced by
                # ANY structure; counted per structure so each structure's
                # denominator reconciles (priced + skips = tickers x 1 date).
                skip_counts[(s, "n/a", "no_local_partition")] += n_no_partition
        month_struct_counts: dict[str, list[int]] = {s: [0, 0] for s in structures}

        for shard in _chunks(month_tickers, shard_size):
            chain_store.clear()
            bars_store.clear()
            triggers = pd.DataFrame(
                {"ticker": list(shard), "trade_date": [entry_date] * len(shard)}
            )
            for structure in structures:
                pnl_df, skips_df = run_structure_panel(
                    structure,
                    triggers,
                    chain_loader=chain_store.load,
                    underlying_loader=bars_store.close_on,
                    cost_model=cm,
                )
                for _, srow in skips_df.iterrows():
                    tier = cm.tier_for(str(srow["ticker"]))
                    skip_counts[(structure, tier, str(srow["reason"]))] += 1
                harmonized = harmonize_priced_rows(structure, pnl_df)
                kept, n_crossed = drop_expiry_crossers(harmonized, discovery_end)
                if n_crossed:
                    expiry_cross_by_structure[structure] += n_crossed
                    for ev in (e for e in harmonized if e["expiry"].date() > discovery_end):
                        tier = cm.tier_for(ev["ticker"])
                        skip_counts[(structure, tier, "expiry_crosses_discovery_end")] += 1
                rows: list[dict[str, Any]] = []
                for ev in kept:
                    chain = chain_store.load(ev["ticker"], ev["trade_date"])
                    frictions = compute_event_frictions(chain, ev["expiry"], ev["legs"])
                    if not np.isfinite(frictions["quoted_width_dollars"]):
                        friction_incomplete_by_structure[structure] += 1
                    lo, hi = orats_width_bracket(ev["n_legs"], frictions["quoted_width_dollars"])
                    legs = ev.pop("legs")
                    ev.update(frictions)
                    ev["orats_width_cost_lo"] = lo
                    ev["orats_width_cost_hi"] = hi
                    ev["dte_bucket"] = dte_bucket(ev["dte"])
                    ev["config_tier"] = cm.tier_for(ev["ticker"])
                    ev["legs_json"] = json.dumps(legs)
                    rows.append(ev)
                if rows:
                    event_frames.append(pd.DataFrame(rows))
                month_struct_counts[structure][0] += len(rows)
                month_struct_counts[structure][1] += len(skips_df)
        chain_store.clear()
        bars_store.clear()
        for structure in structures:
            n_priced, n_skipped = month_struct_counts[structure]
            n_priced_total += n_priced
            say(
                f"[econ] {month_label} {structure}: priced={n_priced} "
                f"skipped={n_skipped} cross_section={len(month_tickers)} "
                f"cum_priced={n_priced_total} elapsed={time.monotonic() - t0:.0f}s"
            )

    if event_frames:
        events = pd.concat(event_frames, ignore_index=True)
    else:
        events = pd.DataFrame(columns=list(_UNIFIED_EVENT_COLUMNS))
    if len(events):
        events["width_quintile"] = assign_width_quintiles(events)
        events["trade_date"] = pd.to_datetime(events["trade_date"])
    else:
        events["width_quintile"] = pd.Series(dtype=object)

    windows_json = json.dumps(dict(windows_dict), sort_keys=True)
    generated_utc = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    provenance = {
        "run_id": run_id,
        "windows_json": windows_json,
        "universe_n": int(universe_n if universe_n is not None else len(tickers)),
        "tickers_priced_n": len(tickers),
        "entry_dates_n": len(entry_dates),
        "sample_seed": -1 if sample_seed is None else int(sample_seed),
        "generated_utc": generated_utc,
    }
    for key, value in provenance.items():
        events[key] = value

    cells = aggregate_cells(events, skip_counts)
    for key, value in provenance.items():
        cells[key] = value

    meta: dict[str, Any] = {
        **provenance,
        "structures": list(structures),
        "calendar_ticker": calendar_ticker,
        "cross_section_by_month": cross_section,
        "expiry_crossers_by_structure": dict(expiry_cross_by_structure),
        "friction_incomplete_by_structure": dict(friction_incomplete_by_structure),
        "skip_counts": {
            f"{s}|{tier}|{reason}": int(n) for (s, tier, reason), n in sorted(skip_counts.items())
        },
        "n_events": int(len(events)),
        "wall_clock_seconds": round(time.monotonic() - t0, 1),
        "chain_partition_reads": chain_store.n_reads,
    }
    if coverage is not None:
        meta["coverage"] = dict(coverage)

    summary_md = render_summary(events, cells, meta, windows_dict)

    output_dir.mkdir(parents=True, exist_ok=True)
    events.to_parquet(output_dir / "events.parquet", index=False)
    cells.to_parquet(output_dir / "cells.parquet", index=False)
    (output_dir / "SUMMARY.md").write_text(summary_md, encoding="utf-8")
    (output_dir / "run_meta.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    say(
        f"[econ] DONE events={len(events)} cells={len(cells)} "
        f"elapsed={time.monotonic() - t0:.0f}s -> {output_dir}"
    )
    return ScreenResult(events=events, cells=cells, summary_md=summary_md, meta=meta)


# --------------------------------------------------------------------------
# SUMMARY.md renderer (PR-VolSell pnl_dist.md FORMAT; that memo's numbers are
# void and are never cited here — the format is borrowed, nothing else)
# --------------------------------------------------------------------------


def _fmt(x: float) -> str:
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{x:+,.2f}" if x < 0 else f"+{x:,.2f}"


def render_summary(
    events: pd.DataFrame,
    cells: pd.DataFrame,
    meta: Mapping[str, Any],
    windows_dict: Mapping[str, Any],
) -> str:
    """Human-readable SUMMARY.md — populations stated on every table."""
    lines: list[str] = []
    add = lines.append
    add("# B2 economics screen — gross expectancy vs friction (report-only)")
    add("")
    add(
        "REPORT-ONLY, ZERO-TRIAL-CHARGE. No pass/fail appears anywhere in this "
        "report; the distribution is the deliverable. This is NOT a Stage-A "
        "screen and shares no mechanism with the cemetery's trial-charging "
        '"IC-screen" rows (see the module docstring of '
        "`src/optionsr/research_screens/economics_screen.py`)."
    )
    add("")
    add(f"- run_id: `{meta['run_id']}`")
    add(f"- generated (UTC): {meta['generated_utc']}")
    add(
        f"- POPULATION: {meta['tickers_priced_n']} tickers priced of "
        f"{meta['universe_n']} mirror-enumerated chain-bearing tickers"
        + (
            f" (random sample, seed={meta['sample_seed']})"
            if int(meta["sample_seed"]) >= 0
            else " (full mirror universe)"
        )
        + f"; {meta['entry_dates_n']} monthly entry dates; unconditional entries."
    )
    add(
        f"- structures: {', '.join(meta['structures'])} (frozen sim defaults; "
        "this screen surveys the structures as wired, it does not tune them)."
    )
    add("")
    add("## Window provenance (resolve_windows(..., env={}), embedded verbatim)")
    add("")
    add("```json")
    add(json.dumps(dict(windows_dict), indent=2, sort_keys=True))
    add("```")
    add("")
    add(
        "The screen reads ONLY the discovery window: entries AND settlements "
        "fall on or before discovery_end; priced events whose expiry crossed "
        "it were dropped and counted (`expiry_crosses_discovery_end` below)."
    )
    add("")
    if "coverage" in meta:
        cov = meta["coverage"]
        add("## Coverage")
        add("")
        add("```json")
        add(json.dumps(dict(cov), indent=2, sort_keys=True, default=str))
        add("```")
        add("")
    add("## Effective cross-section per entry date")
    add("")
    xs = meta.get("cross_section_by_month", {})
    if xs:
        vals = sorted(xs.values())
        add(
            f"- tickers with a local strikes partition at the entry month: "
            f"min={vals[0]}, median={vals[len(vals) // 2]}, max={vals[-1]} "
            f"(population: the {meta['tickers_priced_n']}-ticker priced set "
            f"across {len(xs)} entry months). The EFFECTIVE denominator per "
            f"date is this cross-section, never the "
            f"{meta['universe_n']}-ticker headline."
        )
    add("")
    add("## Gross P&L distribution per structure")
    add("")
    add(
        "Population: priced events of this run (per structure), USD per "
        "1-contract event, GROSS of all friction. Format follows the "
        "PR-VolSell pnl_dist memo; that memo's numbers are void and are not "
        "comparable."
    )
    add("")
    if len(events):
        add("| Structure | n | mean | std | min | p5 | p25 | median | p75 | p95 | max |")
        add("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for structure, grp in events.groupby("structure"):
            g = grp["gross_pnl_dollars"].astype(float)
            add(
                f"| {structure} | {len(g)} | {_fmt(g.mean())} | {_fmt(g.std(ddof=1))} "
                f"| {_fmt(g.min())} | {_fmt(g.quantile(0.05))} | {_fmt(g.quantile(0.25))} "
                f"| {_fmt(g.median())} | {_fmt(g.quantile(0.75))} | {_fmt(g.quantile(0.95))} "
                f"| {_fmt(g.max())} |"
            )
        add("")
        add("## Friction overlays per structure (means over priced events)")
        add("")
        add(
            "| Structure | n | gross mean | LOCK-005 cost | empirical half-spread "
            "| ORATS width lo | ORATS width hi |"
        )
        add("|---|---:|---:|---:|---:|---:|---:|")
        for structure, grp in events.groupby("structure"):
            add(
                f"| {structure} | {len(grp)} | {_fmt(grp['gross_pnl_dollars'].mean())} "
                f"| {_fmt(grp['lock005_cost'].mean())} "
                f"| {_fmt(grp['empirical_half_spread'].mean())} "
                f"| {_fmt(grp['orats_width_cost_lo'].mean())} "
                f"| {_fmt(grp['orats_width_cost_hi'].mean())} |"
            )
        add("")
        add(
            "ORATS schedule: 75% of quoted width (1-leg), 56% (4-leg); 2-leg "
            "structures carry the [56%, 75%] bracket endpoints — no published "
            "2-leg figure exists and none was invented (module docstring; the "
            'unsourced "53%" failed provenance verification and is not used).'
        )
        add(
            "The iron-condor LOCK-005 column uses the condor sim's per-leg "
            "CostModel path (the understatement defect was FIXED 2026-07-30 "
            "at ccc381f; condor artifacts priced BEFORE that date remain "
            "void as ranking inputs); read it against the two quote-derived "
            "overlays."
        )
        add(
            "BASIS (B4, SESSION-27 add.18): the sims fill every leg at its "
            "bid/ask MID, so gross embeds NO spread concession; the "
            "quoted-spread friction is charged once, inside lock005_cost. "
            "The quote-derived overlays are friction measures NOT already "
            "embedded in gross — compare to lock005_cost side by side, "
            "never stack (only gross - lock005_cost reproduces the sims' "
            "net_pnl)."
        )
    else:
        add("No events were priced in this run.")
    add("")
    add("## Skip reasons (population: all attempted (ticker, entry_date, structure) events)")
    add("")
    skip_counts: Mapping[str, int] = meta.get("skip_counts", {})
    if skip_counts:
        by_reason: Counter[tuple[str, str]] = Counter()
        for key, n in skip_counts.items():
            structure, _tier, reason = key.split("|", 2)
            by_reason[(structure, reason)] += int(n)
        add("| Structure | reason | count |")
        add("|---|---|---:|")
        for (structure, reason), n in sorted(by_reason.items()):
            add(f"| {structure} | {reason} | {n} |")
    else:
        add("No skips recorded.")
    add("")
    add("## Cell axes")
    add("")
    add(
        "`cells.parquet` carries structure x tier x dte_bucket aggregates on "
        "TWO tier axes: `config_tier` (CostModel.tier_for; NEARLY DEGENERATE — "
        "the ~12k undeclared names are uniformly mid_cap by the ratified "
        "default) and `width_quintile` (per-structure quintiles of summed "
        "relative quoted spread; descriptive bucketing of a report, not a "
        "threshold). dte buckets <=10/11-20/21-35/36-50/>50 are realized-DTE "
        "report buckets, likewise descriptive. Skip rows ride the same file "
        'with `row_kind="skip"` and `dte_bucket="unpriced"`.'
    )
    add("")
    add(
        f"- wall clock: {meta.get('wall_clock_seconds', 'n/a')}s; chain "
        f"partition reads: {meta.get('chain_partition_reads', 'n/a')} (local "
        "mirror only; zero network)."
    )
    add("")
    return "\n".join(lines)
