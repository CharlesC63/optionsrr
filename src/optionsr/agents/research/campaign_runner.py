"""Deterministic edge-campaign engine (PR-Autonomous-Team-Wiring, Task 2).

:class:`EdgeCampaignRunner` implements the loop's ``CampaignRunner`` protocol. For
one edge hypothesis it builds the per-event trigger series over a **discovery
window** + a disjoint **OOS window** (the #113 lesson, asserted both directions)
and prices the edge's exact structure by REUSING the proven simulators:

- ``optionsr.sleeves.A.iron_condor_sim`` (short premium)
- ``optionsr.sleeves.A.debit_vertical_sim`` (long premium) + its ``CostModel``

...over the ORATS backtest lake (``optionsr.data.orats_lake``) + Massive
underlying bars. The runner returns the raw per-event series the deterministic
gate consumes (``net_pnls / edges / event_times / oos_net_stopfill /
oos_event_times / binom_p / cells``). It **NEVER computes an advancement
verdict** -- the loop routes the result through ``evaluate_gate`` (``lib/afml``).
``binom_p`` is a standard drift-null binomial *input* statistic (not a gate).

If the edge's trigger data is not in the historical store (UW dealer-flow / GEX
history / an event calendar), or no simulator is wired for the structure
(calendars), the runner returns a ``blocked_on_data`` / ``blocked_on_engine``
result -- NO fabricated test -- so the loop records it to ``discovery_inbox``
instead of cemeterying it.

Every external dependency is an injectable seam (loaders, sims, cost model,
windows) so the orchestration is exercised hermetically in CI with tiny
fixtures; the real lake/UW path runs only in the operator smoke (Task 7).
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
import logging
import operator
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from optionsr.agents.research.data_coverage import windows_fully_covered
from optionsr.agents.research.data_gate import (
    DEFAULT_PROBE_WINDOW_DAYS,
    is_gated_dataset,
    probe_materialized,
)
from optionsr.agents.research.edge_backlog import (
    BLOCKED_DATA,
    BLOCKED_ENGINE,
    BLOCKED_OPERATOR,
    DEALER_FLOW,
    ENTRY_TIMING_SAME_CLOSE,
    ENTRY_TIMING_T_PLUS_1,
    EdgeSpec,
    effective_readiness,
    spec_for,
)
from optionsr.agents.research.types import CampaignCell, CampaignResult, Hypothesis
from optionsr.agents.research.unpriced_management import unpriced_management_artifact_block

# agents -> sleeves is the legal downward edge of the three-groups layer chain;
# registry.py is import-light (no pandas at module scope), so this is eager.
from optionsr.sleeves.registry import SYSTEM_DATASET_PREFIX, system_id_for

__all__ = ["EdgeCampaignRunner"]

logger = logging.getLogger("optionsr.agents.research.campaign_runner")

# Managed exit-walk progress heartbeat interval, in entries (audit
# wf_5fba81c9: the walk was a per-cell logging black hole — ~75% of a real
# dispatch's wall-clock elapsed with zero lines). REPORT-ONLY logging;
# nothing statistical reads it.
_MANAGED_LOG_EVERY = 10_000

# Operator-dispatch table: keeps the trigger comparison out of source as a code
# literal (LOCK-027 §7 tripwire) AND keeps thresholds tunable as DATA.
_OPS: dict[str, Callable[[Any, Any], Any]] = {
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
}

# Default drift-null for the binomial input statistic (no directional edge).
_DRIFT_NULL = 0.5

# Default artifact sink for `_write_artifact`. Tests must NEVER inherit this
# path: an autouse fixture in tests/agents/research/conftest.py repoints it at
# tmp_path, so only production runners write into the real artifacts census.
_DEFAULT_ARTIFACT_DIR = Path("optionsr_logs") / "research" / "artifacts"

# R9 — event-time hygiene for EOD-derived signals. A trigger computed from an
# EOD-published series (any ORATS lake dataset, and the daily-bar-derived
# ``system:`` scores) is known only at/after the day-``t`` close, so the position
# must ENTER at ``t+1`` (next trading day's chain/bars), never a ``t+0``
# same-close fill (RESEARCH_COMPLETE R9). This is the code home of the rule the
# A1 discloses. The shift is applied to the PRICING entry date only; the signal
# date keeps driving window membership, dedup, edges, and ``event_times`` (the
# observation is at ``t``; the trade is entered at ``t+1``).
#
# Every trigger dataset in the repo today is EOD-published, so the default is to
# shift. A future intraday / real-time dataset whose trigger is actionable
# same-session lists here to opt OUT (t+0); none exists yet.
_EOD_ENTRY_SHIFT_EXEMPT: frozenset[str] = frozenset()


class EntryTimingPreregDivergenceError(ValueError):
    """Seed/params fill-convention divergence on a curated seed edge.

    The PR #313 B2 shape extended to ``entry_timing`` (P0 review finding,
    2026-08-07): the prereg's ``## Params`` block renders from
    ``hypothesis.params`` while a curated seed edge prices the SEED spec's
    declared fill timing, so any divergence would commit a pre-registration
    that misstates when the campaign actually fills. Identity passes (params
    omitting the key declare the default t+1); divergence fails LOUD naming
    both values. The dispatcher's ``spec_to_params`` path is identity by
    construction.
    """


class PricingParamsPreregDivergenceError(ValueError):
    """B2 prereg/pricing reconciliation failure on a curated seed edge.

    Raised when ``hypothesis.params`` declares a pricing field (long_delta /
    short_delta / target_dte / target_dte_low / target_dte_high) that the
    curated seed spec does not carry identically. The prereg's
    "Pre-registered priced object" block renders from ``hypothesis.params``
    while a seed edge PRICES the seed spec's values, so any divergence would
    commit a pre-registration that misstates the object the sims price (the
    exact incompleteness the EDGE-15 audit found — extended here from the
    ``h_max`` precedent). Identity passes; a params dict declaring NONE of
    the keys passes (reconciliation binds declarations; completeness binds
    the dispatcher's ``spec_to_params``, which emits every spec-carried
    field by construction). Divergence fails LOUD before any PRICING side
    effect — on the loop path the prereg is already committed (run_cycle
    step 4, the pre-existing h_max ordering), so a divergent hand-built
    dispatch leaves an orphaned prereg that no priced artifact ever pairs
    with; the crash is the record of why.
    """


class StopsPreregDivergenceError(ValueError):
    """B2 exit-policy reconciliation failure on a curated seed edge.

    Raised when ``hypothesis.params`` declares a ``stops`` text that differs
    from the curated seed spec's. The prereg commits the exit policy VERBATIM
    plus its sha256 (the un-HARKable anchor, R1 design §4); a divergent
    params text would register one exit policy while the seed's etched
    policy governs the (future managed) pricing. Identity passes; absent
    passes; divergence fails LOUD.
    """


# R1: the structures with a ruled managed-entry mapping (the two ruled
# systems' structures — weekly_wires put_credit_vertical, squeeze_ultra
# debit_vertical). Anything else blocks LOUD on the managed path; extending
# this set is part of transcribing a new system's ruled policy.
_MANAGED_STRUCTURES = frozenset({"put_credit_vertical", "debit_vertical"})

# R1 units disclosure — ONE string for the single-path block, the grid echo,
# and the B1 managed memo record (drift here would let two surfaces describe
# the same series differently).
_MANAGED_UNITS_NOTE = (
    "net_pnl is $ PER SPREAD (net_managed_total / reference_lots) "
    "so managed and unmanaged series share units; the taught "
    "position P&L is per-spread x reference_lots"
)


def _deferred_tranche_count(leg_block: dict[str, Any] | None) -> int:
    """Tranches whose exit DEFERRED to a later marked day (deferral_days > 0)
    across one managed leg block's events — the aggregate the B1 population
    lines report (the per-tranche detail stays in the artifact)."""
    if not leg_block:
        return 0
    return sum(
        1
        for event in leg_block.get("events") or []
        for tranche in event.get("tranches") or []
        if float(tranche.get("deferral_days") or 0) > 0
    )


def _phase_population(
    *,
    triggered: int,
    priced: int,
    sim_skipped: dict[str, int],
    managed_leg: dict[str, Any] | None,
) -> dict[str, Any]:
    """One phase's population line (B1). ``priced`` is the GATE-CONSUMED
    series length (managed campaigns exclude censored events from it); the
    managed buckets are None — honestly absent — when no managed path was
    priced, never fabricated zeros."""
    return {
        "triggered": int(triggered),
        "priced": int(priced),
        "sim_skipped": dict(sim_skipped),
        "managed_censored": (
            None if managed_leg is None else int(managed_leg.get("censored_count") or 0)
        ),
        "managed_deferred_tranches": (
            None if managed_leg is None else _deferred_tranche_count(managed_leg)
        ),
    }


def _managed_memo_record(
    *,
    system: str,
    policy_sha256: str,
    reference_lots: int,
    eod_marks_disclosure: str,
    discovery_leg: dict[str, Any] | None,
    oos_leg: dict[str, Any] | None,
    sensitivity_policy_sha256: str | None,
) -> dict[str, Any]:
    """The memo-facing echo of the managed record (B1) — counts describe the
    GATE-CONSUMED series' legs (for a grid, the gate cell's)."""
    return {
        "system": system,
        "policy_sha256": policy_sha256,
        "reference_lots": int(reference_lots),
        "units": _MANAGED_UNITS_NOTE,
        "eod_marks_disclosure": eod_marks_disclosure,
        "censored": {
            "discovery": int((discovery_leg or {}).get("censored_count") or 0),
            "oos": int((oos_leg or {}).get("censored_count") or 0),
        },
        "deferred_tranches": {
            "discovery": _deferred_tranche_count(discovery_leg),
            "oos": _deferred_tranche_count(oos_leg),
        },
        "sensitivity_policy_sha256": sensitivity_policy_sha256,
    }


@dataclasses.dataclass(frozen=True)
class _ManagedBundle:
    """The resolved managed-pricing inputs for one campaign (R1)."""

    system: str
    policy_dict: dict[str, Any]
    policy_sha256: str
    policy: Any  # managed_exit.ExitPolicy (lazy import boundary)
    sensitivity_dict: dict[str, Any] | None
    sensitivity_sha256: str | None
    sensitivity_policy: Any | None
    eod_disclosure: str


class ExitPolicyPreregDivergenceError(ValueError):
    """R1 prereg/pricing reconciliation failure on a MANAGED campaign.

    Raised when ``hypothesis.params`` declares an ``exit_policy`` dict that
    differs from the operator-ratified config
    (``config/exit_policies.yaml``, the add.18 transcription). The prereg
    registers the declared policy verbatim (B2) while the engine prices the
    CONFIG policy, so any divergence would commit a pre-registration that
    misstates the exit parameters the campaign actually prices — the exact
    HARKing channel R1's registration exists to close. Identity passes;
    absent passes (the config the prereg was written from applies);
    divergence fails LOUD before any pricing side effect.
    """


class HMaxPreregDivergenceError(ValueError):
    """D1.3 prereg/gate reconciliation failure on a curated seed edge (PR #313 B2).

    Raised when ``hypothesis.params`` declares an ``h_max`` that the curated
    seed spec does not carry identically. The prereg's "Pre-registered gate
    parameters" block renders from ``hypothesis.params``
    (``loop._pre_registered_gate_parameters``) while a seed edge runs the SEED
    spec's ``h_max``, so any divergence would commit a pre-registration that
    misstates the Newey-West bandwidth both gate legs actually use — the
    2026-07-28 EDGE-01 adversarial probe. The anti-HARKing instrument must
    never misstate the declared bandwidth: divergence fails LOUD, identity
    passes.
    """


def _next_weekday(d: dt.date, n: int = 1) -> dt.date:
    """Add ``n`` weekday trading days (holiday-naive; matches the cemetery /
    data_coverage 252-day convention, ``cemetery._add_trading_days``)."""
    out = d
    added = 0
    while added < n:
        out += dt.timedelta(days=1)
        if out.weekday() < 5:
            added += 1
    return out


def _entry_shift_days(dataset: str) -> int:
    """R9 entry shift for a trigger ``dataset``: 1 (t+1) unless exempt (t+0)."""
    return 0 if dataset in _EOD_ENTRY_SHIFT_EXEMPT else 1


def _universe_repr(universe: tuple[str, ...], head: int = 8) -> str:
    """Render a universe for disposition messages without embedding 1,000+
    tickers (policy-resolved universes are large; the full set lives in the
    prereg document and campaign artifact, not in a reason string)."""
    if len(universe) <= head:
        return str(list(universe))
    return f"{list(universe[:head])} … ({len(universe)} tickers total)"


# P-1 per-trial evidence persistence: campaign artifacts durably record each
# adjudicated trial's raw per-event series (net-PnL + event/exit times) and its
# unrounded per-trial Sharpe. Persistence-only — NO gate verdict, gate constant,
# DSR input, or ledger schema reads these blocks today; backlog item E1 consumes
# them later (effective-N / empirical Var[SR] via ``deflated_sharpe``'s
# ``trial_sharpes`` parameter) behind its own LOCK amendment.
def _per_event_sharpe(net_pnls: list[float]) -> float | None:
    """Unrounded per-event Sharpe (mean / std, ddof=1) of one trial's series.

    The exact unit ``lib.afml.dsr.deflated_sharpe`` computes internally
    (``observed_sr``) and its ``trial_sharpes`` parameter consumes for the
    empirical cross-trial ``sigma_SR``. None (JSON null) below 2 events or at
    zero variance — the statistic is undefined there, and NaN is not JSON.
    """
    import numpy as np

    arr = np.asarray(net_pnls, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if arr.size < 2:
        return None
    std = float(arr.std(ddof=1))
    # min == max, not std == 0.0: an identical-but-not-exactly-representable
    # value leaves ~1 ULP in the two-pass std (same guard as dsr.py).
    if std == 0.0 or float(arr.min()) == float(arr.max()):
        return None
    return float(arr.mean()) / std


def _per_trial_leg(
    net_pnls: list[float],
    event_times: list[Any],
    exit_times: list[Any],
    *,
    edges: list[float] | None = None,
    tickers: list[str] | None = None,
    exit_reasons: list[str | None] | None = None,
) -> dict[str, Any]:
    """One leg (discovery or OOS) of an artifact's ``per_trial`` block.

    ``event_times`` are the runner's canonical signal-keyed per-event
    timestamps (the gate's annualization input); ``exit_times`` align
    per-event and are null where the sim self-determines the hold and
    reports no ``exit_date`` (every wired sim except the debit vertical).

    B3 (SESSION-27 add.18, EDGE-15 audit findings 3/9): ``edges`` persists
    the per-event signal-strength series the gate's AUC/path-IC legs consume
    (previously in-memory only — two of four ship-rule legs were
    unrecomputable from the artifact); ``tickers`` persists per-event labels
    so P&L concentration is auditable from the artifact alone;
    ``exit_reasons`` aligns with ``exit_times`` (null where the sim reports
    none). All three default to null-filled arrays when the caller carries
    none, so the block's arrays are ALWAYS aligned with ``net_pnls``.
    """
    import math

    def _finite_or_null(x: Any) -> float | None:
        # Verifier finding: ±inf survived the float() casts and wrote
        # non-standard 'Infinity' JSON tokens (strict parsers reject the
        # artifact). The established convention is null ('NaN is not JSON',
        # _per_event_sharpe); a null edge marks a non-finite upstream signal
        # — the in-memory gate consumed the raw value either way.
        v = float(x)
        return v if math.isfinite(v) else None

    n = len(net_pnls)
    return {
        "net_pnls": [float(x) for x in net_pnls],
        "edges": ([_finite_or_null(x) for x in edges] if edges is not None else [None] * n),
        "tickers": ([str(t) for t in tickers] if tickers is not None else [None] * n),
        "event_times": [t.isoformat() for t in event_times],
        "exit_times": [None if t is None else t.isoformat() for t in exit_times],
        "exit_reasons": (
            [None if r is None else str(r) for r in exit_reasons]
            if exit_reasons is not None
            else [None] * n
        ),
        "sharpe_per_event": _per_event_sharpe(net_pnls),
    }


_TRIGGER_BOOKKEEPING_COLUMNS = ("ticker", "trade_date", "_edge")


def _feature_snapshot_block(trigger_frames: list[Any]) -> dict[str, Any] | None:
    """B3: the campaign-level per-event feature snapshot (thin, NOT a store).

    Built from the deduped trigger frame(s) — the feature values AT trigger
    time, one row per (ticker, trade_date), the P2 meta-labeler's future
    training substrate. Column-oriented for compactness; grid campaigns pass
    every cell's frame and the union is deduped here (cells threshold-slice
    the same day rows). None when no non-bookkeeping columns were captured
    (pre-B3 loaders / empty campaigns) so old artifacts' consumers see the
    key only when it has content.
    """
    import pandas as pd

    frames = [f for f in trigger_frames if f is not None and len(f)]
    if not frames:
        return None
    merged = (
        pd.concat(frames, ignore_index=True)
        .drop_duplicates(subset=["ticker", "trade_date"], keep="first")
        .sort_values(["ticker", "trade_date"], kind="stable")
        .reset_index(drop=True)
    )
    columns = [c for c in merged.columns if c not in _TRIGGER_BOOKKEEPING_COLUMNS]
    if not columns:
        return None

    import math

    def _cell(v: Any) -> Any:
        if v is None or (isinstance(v, float) and v != v) or pd.isna(v):
            return None
        if isinstance(v, int | float):
            f = float(v)
            # Verifier finding: ±inf must null like NaN — json.dumps would
            # otherwise emit a non-standard 'Infinity' token.
            return f if math.isfinite(f) else None
        return str(v)

    return {
        # Population honesty (review finding): this block's rows are the
        # deduped (ticker, trade_date) UNION of the campaign's trigger
        # frames — for a grid, all cells' trigger sets — a SUPERSET of any
        # one cell's priced events (rows below the gate cell's threshold
        # are included, and priced-stage skips are not subtracted).
        "population": (
            "deduped (ticker, trade_date) union of the campaign's trigger "
            "frames (all grid cells); a superset of any single cell's "
            "priced events"
        ),
        "columns": columns,
        "ticker": [str(t) for t in merged["ticker"]],
        "trade_date": [d.isoformat() for d in merged["trade_date"]],
        "values": {c: [_cell(v) for v in merged[c]] for c in columns},
    }


# P-2 (CONSOLIDATED_PLAN 2026-07-16 A-Day-3): the CSCV Probability of Backtest
# Overfitting diagnostic on a GRID campaign's cells. ``lib.afml.pbo.compute_pbo``
# (AFML Ch 11) estimates the probability the discovery-selected grid cell
# underperforms out-of-sample by re-slicing each candidate's return series into
# combinatorially-symmetric in/out halves (the plan's "OOS slices"). This is a
# REPORTED DIAGNOSTIC only: it never feeds ``evaluate_gate``, never changes a
# verdict, and touches no gate constant (LOCK-027). The manual (§0 invariant 4,
# §5.8) mandates PBO for promotion; LOCK-027 operationalized the gate without it,
# so this closes the report-only half without a gate-constant change.
#
# The candidate series are built from the DISCOVERY legs only -- grid SELECTION
# (BH-FDR) happens on discovery, so that is where selection multiplicity lives,
# and CSCV forms its own in/out slices from them. The campaign's disjoint-OOS
# window is left untouched, reserved for the confirmatory delta-1 gate (#113).
def _grid_pbo(cell_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Report-only CSCV PBO across a grid family's cells (AFML Ch 11).

    Each grid cell is one candidate configuration; its return series is the
    per-day book PnL over the UNION of the family's discovery event days
    (0.0 on a day a cell did not fire -- flat / no position), so cells that
    trade rarely dilute to a lower Sharpe exactly as a real book would. The
    aligned per-cell series feed :func:`compute_pbo`.

    Records ``value=None`` with a ``reason`` -- NEVER a fabricated number --
    when the family cannot support CSCV (<2 cells, or too few aligned event
    days). ``compute_pbo``'s own ``ValueError`` guards are caught and surfaced
    as a reason for the same fail-quiet-honest disposition.
    """
    n_configs = len(cell_rows)
    block: dict[str, Any] = {
        "value": None,
        "n_configs": n_configs,
        "n_days": 0,
        "method": "cscv",
        "reason": None,
    }
    if n_configs < 2:
        block["reason"] = f"CSCV needs >=2 grid cells; family has {n_configs}"
        return block

    import pandas as pd

    from optionsr.lib.afml.pbo import compute_pbo

    # Per-cell daily book return: sum a day's per-event net-PnLs (>1 only when
    # several tickers fire the same day; the LOCK-031 dedup keeps one event per
    # (ticker, trade_date)). Keying on the day makes the alignment robust to
    # same-day multi-ticker events, which a bare timestamp union would collide.
    per_cell_daily: list[dict[Any, float]] = []
    for row in cell_rows:
        daily: dict[Any, float] = {}
        for when, pnl in zip(row["event_times"], row["net_pnls"], strict=True):
            daily[when] = daily.get(when, 0.0) + float(pnl)
        per_cell_daily.append(daily)
    all_days = sorted({when for daily in per_cell_daily for when in daily})
    block["n_days"] = len(all_days)
    if len(all_days) < 4:
        block["reason"] = f"CSCV needs >=4 aligned discovery event-days; family has {len(all_days)}"
        return block

    folds = [pd.Series([daily.get(day, 0.0) for day in all_days]) for daily in per_cell_daily]
    try:
        block["value"] = float(compute_pbo(folds))
    except ValueError as exc:  # compute_pbo re-guards T>=4 / >=2 strategies
        block["reason"] = f"CSCV declined: {exc}"
    return block


# PR-SIM-01 sim dispatch: structure -> (override-attr, default-factory-attr). The
# override attr is an optional injected sim (hermetic CI seam); when None the
# default factory lazy-imports the production sim. _STRUCTURES_WITH_ENGINE is the
# set of structures with a wired engine — an edge whose structure is absent stays
# blocked_on_engine (butterfly / calendar / diagonal until their PRs land).
_SIM_DISPATCH: dict[str, tuple[str, str]] = {
    "iron_condor": ("_ic_sim", "_default_ic_sim"),
    "debit_vertical": ("_dv_sim", "_default_dv_sim"),
    "long_call": ("_lc_sim", "_default_lc_sim"),
    "long_put": ("_lp_sim", "_default_lp_sim"),
    "put_debit_vertical": ("_pdv_sim", "_default_pdv_sim"),
    "call_credit_vertical": ("_ccv_sim", "_default_ccv_sim"),
    "put_credit_vertical": ("_pcv_sim", "_default_pcv_sim"),
}
_STRUCTURES_WITH_ENGINE: frozenset[str] = frozenset(_SIM_DISPATCH)


def _cache_bypassing_iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> Any:
    """Read a lake dataset directly from S3 with ``data/cache/orats_lake``
    BYPASSED (``cache_dir=None``) — the DF-1 materialisation probe must reflect
    S3, never the stale local cache it exists to distrust. Lazy import mirrors
    :meth:`EdgeCampaignRunner._default_iv_loader` (keeps module import S3-free).
    """
    from optionsr.data.orats_lake import load_iv

    return load_iv(ticker, dataset, start=start, end=end, cache_dir=None)


class EdgeCampaignRunner:
    """Run an edge campaign over the lake; return raw series (no verdict)."""

    def __init__(
        self,
        *,
        discovery_window: tuple[dt.date, dt.date],
        oos_window: tuple[dt.date, dt.date],
        iv_loader: Callable[..., Any] | None = None,
        system_loader: Callable[..., Any] | None = None,
        chain_loader: Callable[[str, dt.date], Any | None] | None = None,
        underlying_loader: Callable[[str, dt.date], float | None] | None = None,
        bars_loader: Callable[[str, dt.date, dt.date], Any] | None = None,
        cost_model: Any | None = None,
        ic_sim: Callable[..., Any] | None = None,
        dv_sim: Callable[..., Any] | None = None,
        lc_sim: Callable[..., Any] | None = None,
        lp_sim: Callable[..., Any] | None = None,
        pdv_sim: Callable[..., Any] | None = None,
        ccv_sim: Callable[..., Any] | None = None,
        pcv_sim: Callable[..., Any] | None = None,
        gex_history_available: Callable[[str], bool] | None = None,
        dataset_materialized: Callable[[str], bool] | None = None,
        artifact_dir: Path | None = None,
        binom_test: Callable[..., float] | None = None,
        drift_null: float = _DRIFT_NULL,
        coverage_registry_path: Path | None = None,
        universe_resolver: Callable[[dt.date], Any] | None = None,
    ) -> None:
        # Assert the two windows are disjoint in BOTH directions (#113): a single
        # cross-contaminating overlap silently leaks discovery into OOS.
        d0, d1 = discovery_window
        o0, o1 = oos_window
        if not (d1 < o0 or o1 < d0):
            raise ValueError(
                f"discovery {discovery_window} and OOS {oos_window} windows must be disjoint "
                "in both directions (#113): no overlap permitted."
            )
        self._discovery = discovery_window
        self._oos = oos_window
        # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: resolves a spec's named
        # universe_policy to concrete tickers as-of the discovery-window end.
        # Injectable seam (hermetic tests); None -> the constitutional
        # liquid_chain resolver (LOCK-048 D2 + Charter §6.1), sharing the
        # loop's per-cycle cache file so one cycle pays the bars sweep once.
        self._universe_resolver = universe_resolver
        self._policy_universe_cache: dict[str, tuple[str, ...]] = {}
        self._iv_loader = iv_loader
        self._system_loader = system_loader
        self._chain_loader = chain_loader
        self._underlying_loader = underlying_loader
        # R1: daily-bars seam for the managed-exit engine's S rules
        # ((ticker, start, end) -> OHLC frame); None -> the production
        # load_daily_bars cache path, mirroring the other loader seams.
        self._bars_loader = bars_loader
        self._cost_model = cost_model
        self._ic_sim = ic_sim
        self._dv_sim = dv_sim
        self._lc_sim = lc_sim
        self._lp_sim = lp_sim
        self._pdv_sim = pdv_sim
        self._ccv_sim = ccv_sim
        self._pcv_sim = pcv_sim
        self._gex_available = gex_history_available or (lambda _ticker: False)
        # DF-1 (§12A) honest data-gate seam: predicate answering "is this lake
        # dataset materialised in S3?". None -> the default cache-bypassing S3
        # probe (:meth:`_materialized_probe`); hermetic tests inject a fake.
        self._dataset_materialized = dataset_materialized
        self._materialization_memo: dict[str, tuple[bool, str]] = {}
        self._artifact_dir = artifact_dir or _DEFAULT_ARTIFACT_DIR
        self._binom_test = binom_test
        self._drift_null = drift_null
        # PR-DATA-TRUST-048: known-gap registry for the coverage report (None ->
        # the module default config/data_coverage.yaml; a missing file means no
        # known gaps -> coverage UNKNOWN -> covered, the pre-048 behaviour).
        self._coverage_registry = coverage_registry_path

    # -- public protocol ------------------------------------------------------
    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        """Run one campaign. Returns raw series; the loop's gate disposes.

        ``regime_conditioning`` is honoured by the loop (OFF unless GREEN); the
        engine is regime-agnostic for now (a documented future conditioner), so
        the flag is accepted and recorded but does not branch the series build.
        """
        spec = self._resolve_spec(hypothesis)
        cid = hypothesis.params.get("correlation_id")
        correlation_id = str(cid) if cid else f"CAMP-{uuid.uuid4().hex[:16]}"

        blocked = self._blocked_reason(spec)
        if blocked is not None:
            return self._blocked_result(hypothesis, correlation_id, *blocked)
        # Universe-policy expansion runs AFTER the blocked-disposition check so
        # a blocked edge never pays (or crashes on) the liquid_chain
        # resolution; everything downstream of this point reads concrete
        # tickers. (_blocked_reason needs no universe for policy specs: the
        # DEALER_FLOW GEX probe is the only universe consumer there, and a
        # policy-declared dealer-flow edge with universe=() conservatively
        # blocks on data — no such edge exists today.)
        spec = self._expand_universe_policy(spec)

        # DF-1 honest data-gate (§12A DATA FOUNDATION REBUILD): fail-CLOSED block
        # when the trigger DATASET is not materialised in the S3 research lake, so
        # the loop never "runs" a campaign degenerately off the stale SPY-warm
        # local cache (data/cache/orats_lake) while the lake is empty for that
        # dataset (the SESSION-16 CAMP-9159 false negative). Dataset-level only:
        # a missing trigger COLUMN on a materialised dataset still routes through
        # the honest missing-column block below. Runs after universe expansion so
        # the probe sees concrete tickers, and covers BOTH the single-threshold
        # and grid paths (the grid branch returns just below this check).
        mat_block = self._materialization_block(spec)
        if mat_block is not None:
            return self._blocked_result(
                hypothesis,
                correlation_id,
                *mat_block,
                coverage=self._blocked_coverage_report(spec),
            )

        # R1: resolve the managed-exit bundle (params managed: true — the
        # EDGE-13/15 re-run form). None -> the unmanaged path, byte-identical.
        # An unruled system/structure blocks LOUD; a params-declared policy
        # divergence raises (never a silent unmanaged fallback).
        managed = self._resolve_managed(hypothesis, spec)
        if isinstance(managed, tuple):
            return self._blocked_result(hypothesis, correlation_id, *managed)

        # PR-GATE-GRID-045: a pre-registered threshold grid takes the grid path
        # (BH-FDR across the cell family, n_study = grid size). A bare
        # trigger_threshold continues below on the UNTOUCHED single-threshold
        # path (regression-pinned byte-identical).
        if spec.trigger_threshold_grid is not None:
            return self._run_grid(
                spec,
                hypothesis,
                correlation_id,
                regime_conditioning=regime_conditioning,
                managed=managed,
            )

        # 1. build the trigger event series across the full [discovery, OOS] span.
        start = min(self._discovery[0], self._oos[0])
        end = max(self._discovery[1], self._oos[1])
        triggers, missing_col, coverage_attrs, attrition = self._build_triggers(
            spec, start=start, end=end
        )
        if missing_col:
            source = (
                "the system-score registry"
                if spec.dataset.startswith(SYSTEM_DATASET_PREFIX)
                else "the lake"
            )
            return self._blocked_result(
                hypothesis,
                correlation_id,
                BLOCKED_DATA,
                f"trigger column {spec.dataset}.{spec.trigger_column} not in {source} "
                f"for any ticker in {_universe_repr(spec.universe)}: blocked-on-data",
                coverage=self._blocked_coverage_report(spec),
            )

        # 2. split into discovery / disjoint-OOS by trade_date.
        disc = self._slice(triggers, self._discovery)
        oos = self._slice(triggers, self._oos)
        # #57: the final intake step — the deduped span frame is partitioned into
        # the two disjoint windows; rows whose signal date falls in the gap
        # between discovery-end and OOS-start are dropped from the priced sample.
        attrition = [
            *attrition,
            _attrition_step(
                "window_partition",
                len(triggers),
                len(triggers) - (len(disc) + len(oos)),
                "signal date fell outside both the discovery and OOS windows",
            ),
        ]

        # 3. price via the reused simulator (per structure). The skips frames
        #    carry the R-8 delisting-mid-hold disposition (see _price) and are
        #    surfaced into the artifact — never silently discarded.
        disc_pnl, disc_skips = self._price(spec, disc)
        oos_pnl, oos_skips = self._price(spec, oos)
        sim_skips = {
            "discovery": _skip_reason_counts(disc_skips),
            "oos": _skip_reason_counts(oos_skips),
        }

        # R1 managed path: the SENSITIVITY leg prices first off the ORIGINAL
        # frames (report-only; never touches the gate series), then the
        # PRIMARY policy REPLACES each leg's net_pnl/exit columns — every
        # downstream consumer (series build, per_trial, gate) then reads the
        # managed series unchanged, preserving the B3 invariant that the
        # artifact records what the gate consumed.
        managed_block = None
        managed_sensitivity_block = None
        if managed is not None:
            if managed.sensitivity_policy is not None:
                s_disc, s_disc_block = self._price_managed(
                    spec, disc_pnl, managed.sensitivity_policy, log_label="sensitivity discovery"
                )
                s_oos, s_oos_block = self._price_managed(
                    spec, oos_pnl, managed.sensitivity_policy, log_label="sensitivity oos"
                )
                managed_sensitivity_block = {
                    "system": managed.system,
                    "policy": managed.sensitivity_dict,
                    "policy_sha256": managed.sensitivity_sha256,
                    "discovery": s_disc_block,
                    "oos": s_oos_block,
                    "eod_marks_disclosure": managed.eod_disclosure,
                }
            unmanaged_ref = {
                "discovery": {"net_pnls": [float(x) for x in disc_pnl["net_pnl"]]}
                if len(disc_pnl)
                else {"net_pnls": []},
                "oos": {"net_pnls": [float(x) for x in oos_pnl["net_pnl"]]}
                if len(oos_pnl)
                else {"net_pnls": []},
            }
            disc_pnl, disc_block = self._price_managed(
                spec, disc_pnl, managed.policy, log_label="primary discovery"
            )
            oos_pnl, oos_block = self._price_managed(
                spec, oos_pnl, managed.policy, log_label="primary oos"
            )
            managed_block = {
                "system": managed.system,
                "policy": managed.policy_dict,
                "policy_sha256": managed.policy_sha256,
                "reference_lots": managed.policy.reference_lots,
                "units": _MANAGED_UNITS_NOTE,
                "discovery": disc_block,
                "oos": oos_block,
                "unmanaged": unmanaged_ref,
                "eod_marks_disclosure": managed.eod_disclosure,
            }

        # B3: tickers/exit_reasons now ride the series; OOS edges are KEPT
        # (previously discarded — the audit's finding 3).
        net_pnls, edges, event_times, exit_times, tickers, exit_reasons = self._series(
            disc, disc_pnl
        )
        oos_net, oos_edges, oos_times, oos_exit_times, oos_tickers, oos_exit_reasons = self._series(
            oos, oos_pnl
        )

        # 4. binom_p: drift-null binomial input statistic on the OOS sample
        #    (NOT a gate verdict). evaluate_gate feeds campaign.binom_p into the
        #    DISJOINT-OOS delta-1 verdict, so it MUST be computed on the OOS
        #    series (not discovery) — else an in-sample statistic leaks into the
        #    OOS confirmation and partially defeats #113 (auditor F2).
        binom_p = self._binom_p(oos_net)

        # 5. one structural cell (the cemetery burial target on an overall gate
        #    FAIL — the loop buries verdict=="FAIL" cells only when it FAILs).
        n_study = 1  # single structure; grid sweeps would raise this (every cell counted)
        cells = [
            CampaignCell(
                cell_id=f"{spec.edge_id}-primary",
                signal_id=spec.edge_id,  # burial blocks re-proposal of this edge
                sleeve_id=hypothesis.sleeve_id,
                verdict="FAIL",  # bury-on-fail target; the runner computes NO advancement verdict
                p_value=binom_p,
                metrics={
                    "n_events_discovery": float(len(net_pnls)),
                    "n_events_oos": float(len(oos_net)),
                },
            )
        ]

        coverage = self._coverage_report(spec, coverage_attrs)
        # B5 Stage 1: the null-versioning block — the null the runner ACTUALLY
        # used (the injectable ctor default; ZERO gate change) on EVERY
        # artifact; managed campaigns add the population-labeled tape drift
        # table (their bars seam is guaranteed; unmanaged/hermetic paths never
        # touch a bars loader).
        binom_null_block = self._binom_null_block(
            universe=[str(u) for u in coverage.get("universe", [])],
            managed_active=managed is not None,
        )
        artifact_uri = self._write_artifact(
            spec=spec,
            hypothesis=hypothesis,
            correlation_id=correlation_id,
            net_pnls=net_pnls,
            oos_net=oos_net,
            regime_conditioning=regime_conditioning,
            coverage=coverage,
            sim_skips=sim_skips,
            attrition=attrition,
            event_times=event_times,
            exit_times=exit_times,
            oos_times=oos_times,
            oos_exit_times=oos_exit_times,
            edges=edges,
            oos_edges=oos_edges,
            tickers=tickers,
            oos_tickers=oos_tickers,
            exit_reasons=exit_reasons,
            oos_exit_reasons=oos_exit_reasons,
            feature_snapshot=_feature_snapshot_block([triggers]),
            managed_block=managed_block,
            managed_sensitivity_block=managed_sensitivity_block,
            binom_null=binom_null_block,
        )

        # B1: population accounting + the managed memo echo ride the RESULT
        # (report-only, coverage/pbo pattern) so the memo composer renders
        # them without re-parsing the artifact. ``priced`` is the length of
        # the GATE-CONSUMED series built above (managed campaigns already
        # excluded censored events from it).
        population = {
            "cells": [
                {
                    "cell": "primary",
                    "gate": True,
                    "discovery": _phase_population(
                        triggered=len(disc),
                        priced=len(net_pnls),
                        sim_skipped=sim_skips["discovery"],
                        managed_leg=None if managed_block is None else managed_block["discovery"],
                    ),
                    "oos": _phase_population(
                        triggered=len(oos),
                        priced=len(oos_net),
                        sim_skipped=sim_skips["oos"],
                        managed_leg=None if managed_block is None else managed_block["oos"],
                    ),
                }
            ]
        }
        managed_memo = None
        if managed_block is not None:
            managed_memo = _managed_memo_record(
                system=managed_block["system"],
                policy_sha256=managed_block["policy_sha256"],
                reference_lots=managed_block["reference_lots"],
                eod_marks_disclosure=managed_block["eod_marks_disclosure"],
                discovery_leg=managed_block["discovery"],
                oos_leg=managed_block["oos"],
                sensitivity_policy_sha256=(
                    None
                    if managed_sensitivity_block is None
                    else managed_sensitivity_block["policy_sha256"]
                ),
            )

        return CampaignResult(
            hypothesis_id=hypothesis.hypothesis_id,
            sleeve_id=hypothesis.sleeve_id,
            correlation_id=correlation_id,
            artifact_uri=artifact_uri,
            n_study=n_study,
            net_pnls=net_pnls,
            edges=edges,
            event_times=event_times,
            oos_net_stopfill=oos_net,
            oos_event_times=oos_times,
            binom_p=binom_p,
            cells=cells,
            status="ok",
            coverage=coverage,
            population=population,
            managed_memo=managed_memo,
            binom_null=binom_null_block,
            # B3: per-event labels + the OOS edge series ride the result so the
            # memo layer (empirics per-ticker split) reads them without
            # re-parsing the artifact.
            event_tickers=tickers,
            oos_event_tickers=oos_tickers,
            oos_edges=oos_edges,
            # PR-GATE-GLOBAL-MULTIPLICITY: carry the edge's generated-family
            # provenance to the loop (the n_study deflation owner). n_study above
            # stays the LOCAL count (1) — the loop sources the effective floor.
            generated=spec.generated,
            # D1.3: the pre-registered maximum holding horizon rides to the gate
            # verbatim. The runner never computes it from the realized series.
            h_max=spec.h_max,
        )

    def _coverage_report(self, spec: EdgeSpec, coverage_attrs: dict[str, str]) -> dict[str, object]:
        """The PR-DATA-TRUST-048 coverage report for this campaign's windows.

        Composes the known-gap registry with the 039 runtime tripwire attrs
        collected from the loaded frames. Attached to the campaign artifact,
        the :class:`CampaignResult`, and (via the loop) the edge report; the
        loop's FAIL branch routes on ``covered``.
        """
        return windows_fully_covered(
            spec.dataset,
            spec.universe,
            self._discovery,
            self._oos,
            registry_path=self._coverage_registry,
            runtime_coverage_end=coverage_attrs,
        ).as_dict()

    # -- pre-registered threshold grid (PR-GATE-GRID-045) ----------------------
    def _run_grid(
        self,
        spec: EdgeSpec,
        hypothesis: Hypothesis,
        correlation_id: str,
        *,
        regime_conditioning: bool,
        managed: _ManagedBundle | None = None,
    ) -> CampaignResult:
        """Run one campaign over a pre-registered threshold grid.

        Chartered behavior, not new doctrine: LOCK-030 D3 requires "BH-FDR
        across the campaign's cells", LOCK-031 D2 pre-recorded that "grid
        sweeps would raise it [n_study]" (every cell counted), and operator
        decision #2 (RESTRUCTURE_PLAN 2026-06-09) declared the system-score
        trigger "gridded under BH-FDR". Mechanics:

        - every grid cell runs the EXACT single-threshold pipeline (trigger
          build with LOCK-031 dedup per cell, slice, price, series) via
          ``dataclasses.replace(spec, trigger_threshold=cell)``;
        - cell selection is deterministic and pre-declared: Benjamini-Hochberg
          (``lib.afml.gates.benjamini_hochberg``, q = ``BH_FDR_Q``) over the
          DISCOVERY legs' drift-null binomial p-values, then the BH-surviving
          cell with the LARGEST threshold (the most conservative pre-declared
          rule -- no metric shopping). The disjoint-OOS leg stays out of the
          selection entirely: the selected cell's OOS series + OOS binom_p
          feed ``evaluate_gate`` exactly as the single-threshold path does;
        - ``n_study = len(grid)`` so DSR / minBTL deflate honestly in BOTH
          gate helpers (``stage_b_gate(n_study=...)`` /
          ``delta1_oos_verdict(n_trials=...)``);
        - no BH survivor -> nothing was selected, so no discovery significance
          may be forwarded to the confirmatory leg: the result carries the
          family's BEST-SAMPLED cell (max discovery n_events, larger threshold
          on ties -- power-based, never performance-based) with
          ``binom_p = 1.0`` (the established no-significance input value, not
          a verdict), and the existing gate semantics route the campaign to
          UNDERPOWERED (even the best-sampled cell below minBTL) or FAIL (the
          family was powered and showed no BH-surviving significance) --
          never ADVANCE;
        - ``cells`` carries the WHOLE family (id ``<edge>-thr<value>``) so the
          Board and the report see every cell, not just the winner. Exactly
          ONE cell -- the gate-series cell -- is the bury-on-fail target
          (verdict "FAIL", signal_id = edge id, the full grid recorded in its
          metrics): an overall gate FAIL buries the EDGE once, never
          per-threshold rows (a threshold value is not a signal).
        """
        # Canonical family-wise helper; lazy like the module's other heavy
        # imports (gates.py pulls pandas/scipy at module scope).
        from optionsr.lib.afml.gates import BH_FDR_Q, benjamini_hochberg

        grid = spec.trigger_threshold_grid or ()
        start = min(self._discovery[0], self._oos[0])
        end = max(self._discovery[1], self._oos[1])

        cell_rows: list[dict[str, Any]] = []
        # B3: every cell's deduped trigger frame feeds the campaign-level
        # feature snapshot (union, re-deduped at write time — cells
        # threshold-slice the same day rows).
        trigger_frames: list[Any] = []
        coverage_attrs: dict[str, str] = {}
        for cell_index, threshold in enumerate(grid, start=1):
            # Report-only progress heartbeat (addendum-47 lesson: a 1,110-ticker
            # grid campaign ran ~6h with zero observable progress; these lines
            # make wall-clock attributable per cell from the dispatch log).
            logger.info(
                "campaign %s: grid cell %d/%d (threshold=%s) — building triggers "
                "over %d tickers",
                spec.edge_id,
                cell_index,
                len(grid),
                threshold,
                len(spec.universe),
            )
            cell_spec = dataclasses.replace(
                spec, trigger_threshold=float(threshold), trigger_threshold_grid=None
            )
            triggers, missing_col, cell_attrs, cell_attrition = self._build_triggers(
                cell_spec, start=start, end=end
            )
            logger.info(
                "campaign %s: grid cell %d/%d — %d trigger events after dedup",
                spec.edge_id,
                cell_index,
                len(grid),
                len(triggers),
            )
            # Coverage attrs are threshold-independent (the same frames load for
            # every cell); keep the first non-empty collection.
            if cell_attrs and not coverage_attrs:
                coverage_attrs = cell_attrs
            if missing_col:
                # Column presence is threshold-independent: identical for every
                # cell, so the whole campaign blocks exactly like today.
                source = (
                    "the system-score registry"
                    if spec.dataset.startswith(SYSTEM_DATASET_PREFIX)
                    else "the lake"
                )
                return self._blocked_result(
                    hypothesis,
                    correlation_id,
                    BLOCKED_DATA,
                    f"trigger column {spec.dataset}.{spec.trigger_column} not in {source} "
                    f"for any ticker in {_universe_repr(spec.universe)}: blocked-on-data",
                    coverage=self._blocked_coverage_report(spec),
                )
            disc = self._slice(triggers, self._discovery)
            oos = self._slice(triggers, self._oos)
            # #57: append this cell's window_partition step (its threshold shapes
            # a distinct family, so the intake waterfall is per-cell).
            cell_attrition = [
                *cell_attrition,
                _attrition_step(
                    "window_partition",
                    len(triggers),
                    len(triggers) - (len(disc) + len(oos)),
                    "signal date fell outside both the discovery and OOS windows",
                ),
            ]
            disc_pnl, disc_skips = self._price(cell_spec, disc)
            oos_pnl, oos_skips = self._price(cell_spec, oos)
            # R1 managed path (per cell, identical to the single path):
            # sensitivity first off the ORIGINAL frames, then the PRIMARY
            # policy replaces net_pnl/exit columns feeding everything below.
            cell_managed_block = None
            cell_sens_block = None
            if managed is not None:
                cell_label = f"cell {cell_index}/{len(grid)}"
                if managed.sensitivity_policy is not None:
                    _sd, sd_block = self._price_managed(
                        cell_spec,
                        disc_pnl,
                        managed.sensitivity_policy,
                        log_label=f"{cell_label} sensitivity discovery",
                    )
                    _so, so_block = self._price_managed(
                        cell_spec,
                        oos_pnl,
                        managed.sensitivity_policy,
                        log_label=f"{cell_label} sensitivity oos",
                    )
                    cell_sens_block = {"discovery": sd_block, "oos": so_block}
                cell_unmanaged = {
                    "discovery": {"net_pnls": [float(x) for x in disc_pnl["net_pnl"]]}
                    if len(disc_pnl)
                    else {"net_pnls": []},
                    "oos": {"net_pnls": [float(x) for x in oos_pnl["net_pnl"]]}
                    if len(oos_pnl)
                    else {"net_pnls": []},
                }
                disc_pnl, md_block = self._price_managed(
                    cell_spec, disc_pnl, managed.policy, log_label=f"{cell_label} primary discovery"
                )
                oos_pnl, mo_block = self._price_managed(
                    cell_spec, oos_pnl, managed.policy, log_label=f"{cell_label} primary oos"
                )
                cell_managed_block = {
                    "discovery": md_block,
                    "oos": mo_block,
                    "unmanaged": cell_unmanaged,
                }
            # B3: keep every aligned series; OOS edges are no longer discarded.
            net_pnls, edges, event_times, exit_times, tickers, exit_reasons = self._series(
                disc, disc_pnl
            )
            oos_net, oos_edges, oos_times, oos_exit_times, oos_tickers, oos_exit_reasons = (
                self._series(oos, oos_pnl)
            )
            trigger_frames.append(triggers)
            cell_rows.append(
                {
                    "threshold": float(threshold),
                    "managed_block": cell_managed_block,
                    "sensitivity_block": cell_sens_block,
                    "n_triggers_discovery": len(disc),
                    "n_triggers_oos": len(oos),
                    "net_pnls": net_pnls,
                    "edges": edges,
                    "event_times": event_times,
                    "exit_times": exit_times,
                    "tickers": tickers,
                    "exit_reasons": exit_reasons,
                    "oos_net": oos_net,
                    "oos_edges": oos_edges,
                    "oos_times": oos_times,
                    "oos_exit_times": oos_exit_times,
                    "oos_tickers": oos_tickers,
                    "oos_exit_reasons": oos_exit_reasons,
                    # R-8: per-cell sim-skip reason counts (delisting-mid-hold
                    # disposition among them) — ledger-visible in the artifact.
                    "sim_skips_discovery": _skip_reason_counts(disc_skips),
                    "sim_skips_oos": _skip_reason_counts(oos_skips),
                    # #57: this cell's ordered intake cleaning-attrition waterfall.
                    "attrition": cell_attrition,
                    # Selection statistic: the DISCOVERY leg's drift-null
                    # binomial p. The OOS p is computed per cell for the record
                    # but only the SELECTED cell's OOS p feeds the gate.
                    "binom_p_discovery": self._binom_p(net_pnls),
                    "binom_p_oos": self._binom_p(oos_net),
                }
            )

        bh_pass = benjamini_hochberg([row["binom_p_discovery"] for row in cell_rows], q=BH_FDR_Q)
        survivors = [i for i, rejected_null in enumerate(bh_pass) if rejected_null]
        # Grid is strictly ascending (EdgeSpec validation), so max-by-threshold
        # is well-defined; keyed explicitly anyway (defense over index order).
        selected_idx = (
            max(survivors, key=lambda i: cell_rows[i]["threshold"]) if survivors else None
        )
        if selected_idx is not None:
            gate_idx = selected_idx
        else:
            # No BH survivor: the family still owes the gate an answer, and the
            # honest UNDERPOWERED-vs-FAIL representative is the family's
            # BEST-SAMPLED cell (max discovery n_events, larger threshold on
            # ties) -- selection on SAMPLE SIZE, never on performance. A
            # well-sampled null family resolves FAIL (an answer); only a family
            # whose best cell is below minBTL is honestly UNDERPOWERED. Routing
            # through the emptiest cell instead would read a 100+-event null
            # family as "not enough data". Nothing can advance on this branch:
            # binom_p = 1.0 below forwards no discovery significance.
            gate_idx = max(
                range(len(cell_rows)),
                key=lambda i: (len(cell_rows[i]["net_pnls"]), cell_rows[i]["threshold"]),
            )
        gate_row = cell_rows[gate_idx]
        binom_p = gate_row["binom_p_oos"] if selected_idx is not None else 1.0

        n_study = len(grid)  # every cell counted (LOCK-031 D2)
        cells: list[CampaignCell] = []
        for i, row in enumerate(cell_rows):
            metrics: dict[str, float] = {
                "threshold": row["threshold"],
                "n_triggers_discovery": float(row["n_triggers_discovery"]),
                "n_triggers_oos": float(row["n_triggers_oos"]),
                "n_events_discovery": float(len(row["net_pnls"])),
                "n_events_oos": float(len(row["oos_net"])),
                "binom_p_discovery": float(row["binom_p_discovery"]),
                "binom_p_oos": float(row["binom_p_oos"]),
                "bh_fdr_pass": 1.0 if bool(bh_pass[i]) else 0.0,
                "selected": 1.0 if i == selected_idx else 0.0,
            }
            if i == gate_idx:
                # The single burial target carries the whole pre-registered
                # grid (threshold -> discovery binom_p), so a cemetery
                # retirement reason records the family it died with.
                for other in cell_rows:
                    metrics[f"grid_thr_{other['threshold']:g}"] = float(other["binom_p_discovery"])
            cells.append(
                CampaignCell(
                    cell_id=f"{spec.edge_id}-thr{row['threshold']:g}",
                    signal_id=spec.edge_id,  # burial blocks re-proposal of this edge
                    verdict="FAIL" if i == gate_idx else "REPORTED",
                    sleeve_id=hypothesis.sleeve_id,
                    p_value=float(row["binom_p_discovery"]),
                    metrics=metrics,
                )
            )

        coverage = self._coverage_report(spec, coverage_attrs)
        # B5 Stage 1: the null-versioning block (see the single-path note).
        binom_null_block = self._binom_null_block(
            universe=[str(u) for u in coverage.get("universe", [])],
            managed_active=managed is not None,
        )
        # P-2: CSCV PBO across the grid family's cells — REPORTED DIAGNOSTIC
        # (never feeds the gate; the value or null-reason rides the artifact and
        # the result exactly as ``coverage`` does).
        pbo = _grid_pbo(cell_rows)
        artifact_uri = self._write_grid_artifact(
            spec=spec,
            hypothesis=hypothesis,
            correlation_id=correlation_id,
            cell_rows=cell_rows,
            bh_pass=[bool(b) for b in bh_pass],
            bh_fdr_q=BH_FDR_Q,
            selected_idx=selected_idx,
            gate_row=gate_row,
            regime_conditioning=regime_conditioning,
            coverage=coverage,
            pbo=pbo,
            feature_snapshot=_feature_snapshot_block(trigger_frames),
            managed=managed,
            binom_null=binom_null_block,
        )

        # B1: per-cell population accounting + the managed memo echo (the
        # counts are the GATE cell's — the series the gate consumed; the
        # per-cell table carries the rest).
        population = {
            "cells": [
                {
                    "cell": f"thr={row['threshold']:g}",
                    # "gate" = the gate-consumed representative (gate_idx),
                    # NOT the artifact cells' BH-survivor "selected" metric —
                    # the two disagree on the no-BH-survivor branch (review
                    # semantics-collision fix; the key name carries the claim).
                    "gate": i == gate_idx,
                    "discovery": _phase_population(
                        triggered=int(row["n_triggers_discovery"]),
                        priced=len(row["net_pnls"]),
                        sim_skipped=row["sim_skips_discovery"],
                        managed_leg=(
                            None
                            if managed is None
                            else (row.get("managed_block") or {}).get("discovery")
                        ),
                    ),
                    "oos": _phase_population(
                        triggered=int(row["n_triggers_oos"]),
                        priced=len(row["oos_net"]),
                        sim_skipped=row["sim_skips_oos"],
                        managed_leg=(
                            None if managed is None else (row.get("managed_block") or {}).get("oos")
                        ),
                    ),
                }
                for i, row in enumerate(cell_rows)
            ]
        }
        managed_memo = None
        if managed is not None:
            gate_managed = gate_row.get("managed_block") or {}
            managed_memo = _managed_memo_record(
                system=managed.system,
                policy_sha256=managed.policy_sha256,
                reference_lots=managed.policy.reference_lots,
                eod_marks_disclosure=managed.eod_disclosure,
                discovery_leg=gate_managed.get("discovery"),
                oos_leg=gate_managed.get("oos"),
                sensitivity_policy_sha256=managed.sensitivity_sha256,
            )

        return CampaignResult(
            hypothesis_id=hypothesis.hypothesis_id,
            sleeve_id=hypothesis.sleeve_id,
            correlation_id=correlation_id,
            artifact_uri=artifact_uri,
            n_study=n_study,
            net_pnls=gate_row["net_pnls"],
            edges=gate_row["edges"],
            event_times=gate_row["event_times"],
            oos_net_stopfill=gate_row["oos_net"],
            oos_event_times=gate_row["oos_times"],
            binom_p=binom_p,
            cells=cells,
            status="ok",
            coverage=coverage,
            population=population,
            managed_memo=managed_memo,
            binom_null=binom_null_block,
            # B3: the gate cell's per-event labels + OOS edges ride the result
            # (same cell whose series feed the gate above).
            event_tickers=gate_row["tickers"],
            oos_event_tickers=gate_row["oos_tickers"],
            oos_edges=gate_row["oos_edges"],
            # PR-GATE-GLOBAL-MULTIPLICITY: n_study above stays len(grid) (the
            # LOCAL grid multiplicity); the loop raises it to the cumulative
            # generated-family floor when this edge is generated (LOCK-035).
            generated=spec.generated,
            # P-2: the report-only CSCV PBO diagnostic across the grid family.
            pbo=pbo,
            # D1.3: the pre-registered maximum holding horizon rides to the gate
            # verbatim. The runner never computes it from the realized series.
            h_max=spec.h_max,
        )

    def _write_grid_artifact(
        self,
        *,
        spec: EdgeSpec,
        hypothesis: Hypothesis,
        correlation_id: str,
        cell_rows: list[dict[str, Any]],
        bh_pass: list[bool],
        bh_fdr_q: float,
        selected_idx: int | None,
        gate_row: dict[str, Any],
        regime_conditioning: bool,
        coverage: dict[str, object] | None = None,
        pbo: dict[str, Any] | None = None,
        feature_snapshot: dict[str, Any] | None = None,
        managed: _ManagedBundle | None = None,
        binom_null: dict[str, Any] | None = None,
    ) -> str:
        """Grid-campaign artifact: the single-threshold payload + the family."""
        self._artifact_dir.mkdir(parents=True, exist_ok=True)
        path = self._artifact_dir / f"CAMPAIGN-{correlation_id}.json"
        thresholds = [row["threshold"] for row in cell_rows]
        payload = {
            "correlation_id": correlation_id,
            "edge_id": spec.edge_id,
            "hypothesis_id": hypothesis.hypothesis_id,
            "sleeve_id": hypothesis.sleeve_id,
            "structure": spec.structure,
            "trigger": f"{spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
            f"grid{thresholds}",
            "discovery_window": [self._discovery[0].isoformat(), self._discovery[1].isoformat()],
            "oos_window": [self._oos[0].isoformat(), self._oos[1].isoformat()],
            "n_events_discovery": len(gate_row["net_pnls"]),
            "n_events_oos": len(gate_row["oos_net"]),
            "regime_conditioning": regime_conditioning,
            # PR-DATA-TRUST-048: the deterministic coverage report rides on the
            # artifact so the disposition is auditable from the artifact alone.
            "coverage": coverage,
            # P-2: report-only CSCV PBO across the grid family (value or an
            # honest null-reason). Diagnostic only — NOT a gate (LOCK-027).
            "pbo": pbo,
            # R-8: the GATE cell's per-window sim-skip reason counts (the series
            # the gate consumes), mirroring the single-threshold artifact shape;
            # per-cell counts ride on grid.cells below.
            "sim_skips": {
                "discovery": gate_row["sim_skips_discovery"],
                "oos": gate_row["sim_skips_oos"],
            },
            # #57: the GATE cell's ordered intake cleaning-attrition waterfall
            # (the series the gate consumes), mirroring the sim_skips shape; each
            # cell's own waterfall rides on grid.cells below. Additive only.
            "attrition": gate_row["attrition"],
            "structure_params": {
                "long_delta": spec.long_delta,
                "short_delta": spec.short_delta,
                "target_dte": spec.target_dte,
                "target_dte_low": spec.target_dte_low,
                "target_dte_high": spec.target_dte_high,
            },
            # PR-GATE-GRID-045: the whole pre-registered family, auditable
            # against the etch amendment.
            "grid": {
                "thresholds": thresholds,
                "n_study": len(cell_rows),
                "bh_fdr_q": bh_fdr_q,
                "selected_threshold": (
                    None if selected_idx is None else cell_rows[selected_idx]["threshold"]
                ),
                # Which cell's series fed the gate, and why -- so the
                # UNDERPOWERED-vs-FAIL representative is auditable from the
                # artifact alone (review finding, PR-GATE-GRID-045).
                "gate_threshold": gate_row["threshold"],
                "gate_basis": ("bh_selected" if selected_idx is not None else "best_sampled"),
                "cells": [
                    {
                        "threshold": row["threshold"],
                        "n_triggers_discovery": row["n_triggers_discovery"],
                        "n_triggers_oos": row["n_triggers_oos"],
                        "n_events_discovery": len(row["net_pnls"]),
                        "n_events_oos": len(row["oos_net"]),
                        "binom_p_discovery": row["binom_p_discovery"],
                        "binom_p_oos": row["binom_p_oos"],
                        "bh_fdr_pass": passed,
                        "sim_skips_discovery": row["sim_skips_discovery"],
                        "sim_skips_oos": row["sim_skips_oos"],
                        # #57: this cell's ordered intake cleaning-attrition
                        # waterfall (raw -> ... -> window_partition).
                        "attrition": row["attrition"],
                        # P-1 + B3: EVERY configuration (grid cell) durably
                        # records its raw per-event series — now incl. edges,
                        # tickers, exit reasons — + unrounded per-trial Sharpe
                        # (unrecoverable retroactively; E1 consumes them later).
                        "per_trial": {
                            "discovery": _per_trial_leg(
                                row["net_pnls"],
                                row["event_times"],
                                row["exit_times"],
                                edges=row["edges"],
                                tickers=row["tickers"],
                                exit_reasons=row["exit_reasons"],
                            ),
                            "oos": _per_trial_leg(
                                row["oos_net"],
                                row["oos_times"],
                                row["oos_exit_times"],
                                edges=row["oos_edges"],
                                tickers=row["oos_tickers"],
                                exit_reasons=row["oos_exit_reasons"],
                            ),
                        },
                    }
                    for row, passed in zip(cell_rows, bh_pass, strict=True)
                ],
            },
        }
        # B3: same conditional feature-snapshot block as _write_artifact.
        if feature_snapshot is not None:
            payload["feature_snapshot"] = feature_snapshot
        # B5 Stage 1: the null-versioning block (see _write_artifact).
        if binom_null is not None:
            payload["binom_null"] = binom_null
        # R1: the grid managed record — policy echo once, per-cell event
        # detail (threshold-keyed, aligned with grid.cells). Conditional so
        # unmanaged grid artifacts stay byte-identical.
        if managed is not None:
            payload["managed"] = {
                "system": managed.system,
                "policy": managed.policy_dict,
                "policy_sha256": managed.policy_sha256,
                "reference_lots": managed.policy.reference_lots,
                "units": _MANAGED_UNITS_NOTE,
                "eod_marks_disclosure": managed.eod_disclosure,
                "cells": [
                    {"threshold": row["threshold"], **(row.get("managed_block") or {})}
                    for row in cell_rows
                ],
            }
            if managed.sensitivity_policy is not None:
                payload["managed_sensitivity"] = {
                    "system": managed.system,
                    "policy": managed.sensitivity_dict,
                    "policy_sha256": managed.sensitivity_sha256,
                    "eod_marks_disclosure": managed.eod_disclosure,
                    "cells": [
                        {"threshold": row["threshold"], **(row.get("sensitivity_block") or {})}
                        for row in cell_rows
                    ],
                }
        # G2(a) stopfill honesty — same conditional flag as the
        # single-threshold artifact (see _write_artifact). R1 review-round
        # fix: a MANAGED campaign PRICED its management — the unpriced flag
        # would assert the opposite in the same durable artifact; the
        # managed block IS the disclosure there.
        unpriced = unpriced_management_artifact_block(spec.stops)
        if unpriced is not None and managed is None:
            payload["unpriced_management"] = unpriced
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return f"file://{path.resolve()}"

    # -- spec / blocking ------------------------------------------------------
    def _expand_universe_policy(self, spec: EdgeSpec) -> EdgeSpec:
        """Materialise a policy-declared universe (SYSTEM_UNIVERSE_POLICY_AMENDMENT).

        A spec with ``universe_policy`` set carries ``universe=()`` (enforced by
        ``EdgeSpec.__post_init__``); this resolves the policy to concrete
        tickers as-of the discovery-window end — the resolved set is what the
        prereg document and campaign artifact record. Fail-LOUD: an empty
        resolution raises (it would mean the coverage manifest or bars
        substrate is broken — never silently run a zero-ticker campaign).
        """
        policy = spec.universe_policy
        if policy is None:
            return spec
        if policy not in self._policy_universe_cache:
            resolver = self._universe_resolver
            if resolver is None:

                def resolver(on_date: dt.date) -> Any:
                    from optionsr.data.universe import resolve_liquid_chain_universe

                    # Repo-anchored (NOT cwd-relative): under launchd the cwd
                    # is not guaranteed to be the repo root, and this must be
                    # the SAME file run_loop_cycle caches its per-cycle
                    # resolution to (same (as_of, w, max_candidates) key), so
                    # one cycle pays the bars sweep exactly once.
                    repo_root = Path(__file__).resolve().parents[4]
                    return resolve_liquid_chain_universe(
                        on_date=on_date,
                        cache_path=repo_root
                        / "optionsr_logs"
                        / "research"
                        / "liquid_universe.json",
                    )

            resolved = tuple(sorted({str(t).upper() for t in resolver(self._discovery[1])}))
            if not resolved:
                raise ValueError(
                    f"{spec.edge_id}: universe_policy {policy!r} resolved to ZERO "
                    f"tickers as of {self._discovery[1]} — refusing to run a "
                    "zero-ticker campaign (broken coverage manifest or bars "
                    "substrate; fail-LOUD per P0.4)"
                )
            self._policy_universe_cache[policy] = resolved
        return dataclasses.replace(
            spec, universe=self._policy_universe_cache[policy], universe_policy=None
        )

    # -- R1: the managed-exit pricing path ------------------------------------

    def _binom_null_block(self, *, universe: list[str], managed_active: bool) -> dict[str, Any]:
        """B5 Stage 1: the null-versioning block (packet §2.1 deliverable 1).

        Core fields on EVERY campaign: the version tag + the p0 the runner
        ACTUALLY used on each leg (the injectable ctor ``drift_null`` — the
        replication forward reads these back). The tape drift table is
        computed ONLY on managed campaigns: their bars seam is guaranteed
        present, and unmanaged/hermetic/golden paths must never grow a bars
        dependency. REPORT-ONLY throughout — no gate statistic reads this.
        """
        from optionsr.agents.research.binom_null import (
            NULL_VERSION_V0,
            NULL_VERSION_V0_FIXED,
            load_drift_null_config,
            tape_drift_table,
        )

        # The tag never contradicts the value fields: "v0-half" certifies
        # p0 == 0.5 exactly; any injected symmetric scalar is "v0-fixed"
        # with the value carried by p0_discovery/p0_oos.
        p0 = float(self._drift_null)
        block: dict[str, Any] = {
            "null_version": NULL_VERSION_V0 if p0 == 0.5 else NULL_VERSION_V0_FIXED,
            "p0_discovery": p0,
            "p0_oos": p0,
        }
        if managed_active:
            cfg = load_drift_null_config()
            block["reported_drift"] = tape_drift_table(
                universe=universe,
                windows={"discovery": self._discovery, "oos": self._oos},
                bars_loader=self._bars_loader or self._default_bars_loader(),
                holds=tuple(int(h) for h in cfg["disclosure"]["holds_trading_days"]),
            )
        return block

    def _default_bars_loader(self) -> Callable[..., Any]:  # pragma: no cover - cache path
        from optionsr.sleeves._bars import load_daily_bars

        def _load(ticker: str, start: dt.date, end: dt.date) -> Any:
            return load_daily_bars(ticker, start, end)

        return _load

    def _resolve_managed(self, hypothesis: Hypothesis, spec: EdgeSpec) -> Any:
        """None (unmanaged) | (status, reason) blocked | a _ManagedBundle.

        Managed pricing is requested by ``params managed: true`` (the ruled
        EDGE-13/15 re-run form). The policy resolves from
        ``config/exit_policies.yaml`` by SYSTEM id; an unruled system or an
        unsupported structure blocks LOUD (never a silent unmanaged
        fallback); a params-declared ``exit_policy`` reconciles against the
        config (the B2 divergence family — identity passes, absent passes).
        """
        if not hypothesis.params.get("managed"):
            return None
        import json as _json

        from optionsr.agents.research.exit_policies import (
            build_policy,
            load_exit_policy_dict,
        )
        from optionsr.sleeves._common.managed_exit import EOD_MARKS_DISCLOSURE

        system = system_id_for(spec.dataset)
        if system is None:
            return (
                "blocked_on_engine",
                f"managed pricing requires a system: dataset with a ruled exit policy; "
                f"dataset={spec.dataset!r} resolves no system id",
            )
        try:
            policy_dict, policy_sha = load_exit_policy_dict(system)
        except KeyError as exc:
            return (
                "blocked_on_engine",
                f"no ruled exit policy for system {system!r} in "
                f"config/exit_policies.yaml (add.18 transcriptions): {exc}",
            )
        if spec.structure not in _MANAGED_STRUCTURES:
            return (
                "blocked_on_engine",
                f"managed pricing supports structures {sorted(_MANAGED_STRUCTURES)}; "
                f"structure={spec.structure!r} is not yet ruled/wired",
            )
        declared = hypothesis.params.get("exit_policy")
        if declared is not None and _json.dumps(declared, sort_keys=True) != _json.dumps(
            policy_dict, sort_keys=True
        ):
            raise ExitPolicyPreregDivergenceError(
                f"{hypothesis.edge_id}: hypothesis.params declares an exit_policy that "
                f"differs from the ratified config for system {system!r} "
                "(config/exit_policies.yaml). The prereg registers the declared policy "
                "while the engine prices the config policy — divergence would commit a "
                "pre-registration that misstates the exit parameters (R1/B2). Declare "
                "the config policy verbatim (the dispatcher does) and re-propose."
            )
        try:
            sens_dict, sens_sha = load_exit_policy_dict(system, sensitivity=True)
            sens_policy = build_policy(sens_dict)
        except KeyError:
            sens_dict, sens_sha, sens_policy = None, None, None
        return _ManagedBundle(
            system=system,
            policy_dict=policy_dict,
            policy_sha256=policy_sha,
            policy=build_policy(policy_dict),
            sensitivity_dict=sens_dict,
            sensitivity_sha256=sens_sha,
            sensitivity_policy=sens_policy,
            eod_disclosure=EOD_MARKS_DISCLOSURE,
        )

    @staticmethod
    def _managed_entry(structure: str, row: Any) -> tuple[list[dict[str, Any]], float, bool]:
        """(legs, entry_net signed, is_credit) reconstructed from a priced row."""
        import json as _json

        if structure == "put_credit_vertical":
            legs = [
                {"type": leg["type"], "side": leg["side"], "strike": float(leg["strike"])}
                for leg in _json.loads(row["legs_json"])
            ]
            return legs, float(row["entry_credit_or_debit"]), True
        if structure == "debit_vertical":
            legs = [
                {"type": "C", "side": "buy", "strike": float(row["long_K"])},
                {"type": "C", "side": "sell", "strike": float(row["short_K"])},
            ]
            return legs, -float(row["entry_debit"]), False
        raise ValueError(f"managed pricing has no entry mapping for {structure!r}")

    def _price_managed(
        self, spec: EdgeSpec, pnl_df: Any, policy: Any, *, log_label: str = "managed"
    ) -> tuple[Any, dict]:
        """Price one leg's entries through ``policy``; return the REPLACED
        frame (net_pnl = managed $ per spread; exit_date/exit_reason set;
        censored rows EXCLUDED) + the leg's managed block.

        ``log_label`` names the leg (and grid cell) in the progress lines —
        REPORT-ONLY logging (audit wf_5fba81c9: the walk dominated real
        dispatch wall-clock in silence); nothing statistical changes.

        Units: the gate series stays $ PER SPREAD
        (``net_managed_total / reference_lots``) so managed and unmanaged
        series are unit-comparable; the block records ``reference_lots`` and
        the per-event tranche detail for the taught-position view.
        """
        import pandas as pd

        from optionsr.sleeves._common.managed_exit import price_managed_exits

        raw_chain_loader = self._chain_loader or self._default_chain_loader()

        def chain_loader(tkr: str, day: dt.date) -> Any | None:
            # The runner-level chain contract is the LONG lake format; the
            # engine marks off the sims' WIDE shape — pivot per day exactly
            # as the entry path does (_lake_long_to_wide_chain). An
            # already-wide frame passes through (defensive: hermetic
            # fixtures wired at the runner seam).
            raw = raw_chain_loader(tkr, day)
            if raw is None or len(raw) == 0:
                return None
            if "putBidPrice" in getattr(raw, "columns", ()):
                return raw
            return _lake_long_to_wide_chain(raw, day)

        underlying = self._underlying_loader or self._default_underlying_loader()
        bars_loader = self._bars_loader or self._default_bars_loader()
        cost_model = self._cost_model or self._default_cost_model()
        window_start = min(self._discovery[0], self._oos[0])

        events: list[dict[str, Any]] = []
        kept: list[Any] = []
        censored_reasons: list[str] = []
        bars_cache: dict[tuple[str, dt.date], Any] = {}

        # Review-round fix: the priced rows carry the SIGNAL date (the R9
        # restore maps entries back for the record) while the position FILLED
        # at the spec's entry timing — the engine's walk and its ATR anchor
        # must start from the FILL day, exactly as _price computes it.
        if spec.entry_timing == ENTRY_TIMING_SAME_CLOSE:
            entry_shift = 0
        else:
            entry_shift = _entry_shift_days(spec.dataset)

        import time as _time

        n_entries = len(pnl_df)
        logger.info("managed pricing [%s]: %d entries — walking exits", log_label, n_entries)
        walk_started = _time.monotonic()
        for walked, (_, row) in enumerate(pnl_df.iterrows(), start=1):
            if _MANAGED_LOG_EVERY and walked % _MANAGED_LOG_EVERY == 0:
                logger.info(
                    "managed pricing [%s]: %d/%d walked (%.0fs elapsed)",
                    log_label,
                    walked,
                    n_entries,
                    _time.monotonic() - walk_started,
                )
            ticker = str(row["ticker"])
            expiry = pd.Timestamp(row["expiry"]).date()
            signal_date = pd.Timestamp(row["trade_date"]).date()
            entry_date = _next_weekday(signal_date, entry_shift) if entry_shift else signal_date
            legs, entry_net, is_credit = self._managed_entry(spec.structure, row)
            key = (ticker, expiry)
            if key not in bars_cache:
                bars_cache[key] = bars_loader(ticker, window_start, expiry)
            result = price_managed_exits(
                ticker=ticker,
                entry_date=entry_date,
                expiry=expiry,
                legs=legs,
                entry_net=entry_net,
                is_credit=is_credit,
                policy=policy,
                chain_loader=chain_loader,
                underlying_bars=bars_cache[key],
                cost_model=cost_model,
                settlement_close=underlying(ticker, expiry),
            )
            if result.censored:
                censored_reasons.append(
                    f"{ticker}@{entry_date.isoformat()}: {result.censored_reason}"
                )
                continue
            # Review-round BLOCKING fix: the engine's total nets EXIT costs
            # only; the SIM's entry leg costs (row cost_dollars — entry-only
            # for both wired structures, whose intrinsic-expiry settlement
            # charges no exit transaction) must net here or every managed
            # event is inflated by exactly the entry cost and the
            # managed-vs-unmanaged comparison mixes cost bases.
            entry_cost_per_spread = float(row["cost_dollars"])
            per_spread = result.net_managed_total / policy.reference_lots - entry_cost_per_spread
            if result.remainder_lots > 0:
                final_date, final_reason = expiry, "settlement"
            else:
                final = result.tranches[-1]
                final_date, final_reason = final.exit_date, final.reason
            new_row = row.copy()
            new_row["net_pnl"] = per_spread
            new_row["exit_date"] = pd.Timestamp(final_date)
            new_row["exit_reason"] = final_reason
            kept.append(new_row)
            events.append(
                {
                    "ticker": ticker,
                    "trade_date": entry_date.isoformat(),
                    "net_managed_per_spread": per_spread,
                    "unmanaged_net_pnl": float(row["net_pnl"]),
                    "entry_cost_per_spread": entry_cost_per_spread,
                    "remainder_lots": result.remainder_lots,
                    "settlement_pnl_per_spread": result.settlement_pnl_per_spread,
                    "tranches": [
                        {
                            "exit_date": t.exit_date.isoformat(),
                            "reason": t.reason,
                            "lots": t.lots,
                            "exit_value": t.exit_value,
                            "exit_cost": t.exit_cost,
                            "pnl_per_spread": t.pnl_per_spread,
                            "deferral_days": t.deferral_days,
                        }
                        for t in result.tranches
                    ],
                }
            )

        logger.info(
            "managed pricing [%s]: done: %d priced, %d censored in %.0fs",
            log_label,
            len(kept),
            len(censored_reasons),
            _time.monotonic() - walk_started,
        )
        if kept:
            replaced = pd.DataFrame(kept).reset_index(drop=True)
        else:
            replaced = pnl_df.iloc[0:0].copy()
        block = {
            "n_priced": len(kept),
            "censored_count": len(censored_reasons),
            "censored_reasons": censored_reasons,
            "events": events,
        }
        return replaced, block

    def _resolve_spec(self, hypothesis: Hypothesis) -> EdgeSpec:
        spec = spec_for(hypothesis.edge_id)
        if spec is not None:
            # The curated-seed reconciliation chain (the PR #313 B2 shape):
            # every params-declared value the prereg renders must equal the
            # seed-spec value the campaign actually uses, or fail LOUD.
            return self._reconcile_seed_entry_timing(
                self._reconcile_seed_stops(
                    self._reconcile_seed_pricing_params(
                        self._reconcile_seed_h_max(spec, hypothesis), hypothesis
                    ),
                    hypothesis,
                ),
                hypothesis,
            )
        # The agent may propose an edge not in the seed table; build a spec from
        # its params (defaults to a blocked-on-engine structure if unparseable).
        p = hypothesis.params
        if p.get("trigger_threshold") is not None and p.get("trigger_threshold_grid") is not None:
            # A prereg that declares two incompatible trigger contracts must
            # fail loudly, never be silently reinterpreted (the prereg document
            # is written from these params verbatim).
            raise ValueError(
                f"{hypothesis.edge_id}: params declare both trigger_threshold and "
                "trigger_threshold_grid (pre-registered scalar XOR pre-registered "
                "grid; PR-GATE-GRID-045)"
            )
        return EdgeSpec(
            edge_id=hypothesis.edge_id,
            title=str(p.get("title", hypothesis.edge_id)),
            family=str(p.get("family", DEALER_FLOW)),
            readiness=str(p.get("readiness", BLOCKED_DATA)),
            mechanism=hypothesis.mechanism,
            dataset=str(p.get("dataset", "")),
            trigger_column=str(p.get("trigger_column", "")),
            trigger_op=str(p.get("trigger_op", ">")),
            # PR-GATE-GRID-045: a params-declared grid takes precedence over the
            # scalar default (EdgeSpec enforces the XOR; the scalar fallback 0.0
            # applies only to gridless proposals, unchanged).
            trigger_threshold=(
                None
                if p.get("trigger_threshold_grid") is not None
                else float(p.get("trigger_threshold", 0.0))
            ),
            trigger_threshold_grid=(
                None
                if p.get("trigger_threshold_grid") is None
                else tuple(float(t) for t in p["trigger_threshold_grid"])
            ),
            structure=str(p.get("structure", "")),
            confirmation=str(p.get("confirmation", "")),
            stops=str(p.get("stops", "")),
            sample_target=int(p.get("sample_target", 25)),
            # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: an agent-proposed
            # edge may declare universe_policy instead of an explicit list;
            # EdgeSpec validates the policy name and the mutual exclusion, and
            # _expand_universe_policy resolves it before anything downstream
            # reads spec.universe.
            universe_policy=(str(p["universe_policy"]) if p.get("universe_policy") else None),
            universe=(() if p.get("universe_policy") else tuple(p.get("universe", ()) or ("SPY",))),
            # PR-SIM-01: let an agent-proposed edge override strike deltas too (the
            # seed-table path sets these directly); None -> the sim's own default.
            long_delta=(None if p.get("long_delta") is None else float(p["long_delta"])),
            short_delta=(None if p.get("short_delta") is None else float(p["short_delta"])),
            # PR-SIM-DV-FIX: same for the expiry-selection policy (target DTE +
            # eligibility band); None -> the sim's own frozen default.
            target_dte=(None if p.get("target_dte") is None else int(p["target_dte"])),
            target_dte_low=(None if p.get("target_dte_low") is None else int(p["target_dte_low"])),
            target_dte_high=(
                None if p.get("target_dte_high") is None else int(p["target_dte_high"])
            ),
            # PR-GATE-GLOBAL-MULTIPLICITY: an agent-proposed edge declares its
            # generated-family membership in params (049). Default False keeps
            # every gridless/curated proposal byte-identical.
            generated=bool(p.get("generated", False)),
            # P0 fix (d): the declared fill-timing convention round-trips from
            # the prereg'd params; EdgeSpec validates the literal, requires
            # the ruling citation for same_close, and refuses it on generated
            # edges. Defaults keep every existing spec byte-identical.
            entry_timing=str(p.get("entry_timing", "t+1")),
            entry_timing_ruling=str(p.get("entry_timing_ruling", "")),
            # D1.3 (STAGED LOCK-027 amendment 001): the pre-registered maximum
            # holding horizon in trading days, round-tripped from the prereg'd
            # params. None -> the gate's published default; EdgeSpec rejects a
            # non-positive declaration.
            h_max=(None if p.get("h_max") is None else int(p["h_max"])),
        )

    def _reconcile_seed_h_max(self, spec: EdgeSpec, hypothesis: Hypothesis) -> EdgeSpec:
        """D1.3 (STAGED LOCK-027 am-001) prereg/gate ``h_max`` reconciliation.

        On a curated seed edge the gate legs receive ``spec.h_max`` (via
        ``CampaignResult.h_max``), while the prereg's declared value renders
        from ``hypothesis.params`` — so the two must be IDENTICAL or the
        committed prereg lies about the bandwidth. Identity (both absent, or
        both the same positive integer) passes; any divergence raises
        :class:`HMaxPreregDivergenceError` naming both values. Nothing is
        silently overlaid: an overlay would let a post-hoc params edit move a
        pre-registered gate parameter without touching the seed table.
        """
        from optionsr.lib.afml.gates import DEFAULT_H_MAX_TRADING_DAYS

        declared_raw = hypothesis.params.get("h_max")
        if declared_raw is None and spec.h_max is None:
            return spec
        declared = None if declared_raw is None else int(declared_raw)
        if declared is not None and spec.h_max is not None and declared == spec.h_max:
            return spec
        raise HMaxPreregDivergenceError(
            f"{hypothesis.edge_id}: hypothesis.params declares h_max={declared_raw!r} "
            f"but the curated seed spec carries h_max={spec.h_max!r} "
            f"(None -> the gate's published default, "
            f"DEFAULT_H_MAX_TRADING_DAYS={DEFAULT_H_MAX_TRADING_DAYS}). The prereg "
            "renders the params value while both gate legs receive the seed "
            "spec's value, so running would commit a pre-registration that "
            "misstates the Newey-West bandwidth the gate actually uses (D1.3, "
            "STAGED LOCK-027 amendment 001; PR #313 B2). Declare the same value "
            "in both, or in neither, and re-propose."
        )

    @staticmethod
    def _reconcile_seed_pricing_params(spec: EdgeSpec, hypothesis: Hypothesis) -> EdgeSpec:
        """B2: params-declared pricing fields must equal the seed spec's.

        Same discipline as :meth:`_reconcile_seed_h_max`: a DECLARED value
        must be identical to the seed spec's (the prereg renders params, the
        sims price the spec); an ABSENT key passes (hand-built hypotheses;
        the dispatcher's ``spec_to_params`` emits every spec-carried field by
        construction, so real dispatches always declare). Nothing is silently
        overlaid in either direction.
        """

        def _diverged(key: str, declared: object, spec_value: object) -> None:
            raise PricingParamsPreregDivergenceError(
                f"{hypothesis.edge_id}: hypothesis.params declares {key}={declared!r} "
                f"but the curated seed spec carries {key}={spec_value!r}. The prereg's "
                "priced-object block renders the params value while the sims price the "
                "seed spec's value, so running would commit a pre-registration that "
                "misstates the priced object (B2; the EDGE-15 audit's incompleteness "
                "finding). Declare the same value in both (spec_to_params does this by "
                "construction) and re-propose."
            )

        for key in (
            "long_delta",
            "short_delta",
            "target_dte",
            "target_dte_low",
            "target_dte_high",
        ):
            if key not in hypothesis.params:
                continue
            declared = hypothesis.params[key]
            spec_value = getattr(spec, key)
            if declared is not None and spec_value is not None:
                # try/except (review fix): an unparseable declaration ('abc')
                # must raise the NAMED divergence error, not a bare ValueError.
                try:
                    if float(declared) == float(spec_value):  # type: ignore[arg-type]
                        continue
                except (TypeError, ValueError):
                    pass
            elif declared is None and spec_value is None:
                continue
            _diverged(key, declared, spec_value)
        # Review fix: the priced-object block renders structure and universe
        # under "what the sims will price" — they reconcile too (declared
        # must equal the seed's; absent passes).
        if "structure" in hypothesis.params:
            declared_structure = str(hypothesis.params["structure"])
            if declared_structure != spec.structure:
                _diverged("structure", declared_structure, spec.structure)
        # Verifier fix (reproduced on the LIVE EDGE-15 artifact): on a
        # POLICY-universe seed (universe=() + a named policy — the
        # SYSTEM_UNIVERSE_POLICY_AMENDMENT registration form) the replay
        # params legitimately carry the policy's RESOLVED as-of ticker set,
        # which is the policy's OUTPUT, not a divergent declaration. The
        # reconciliation binds the POLICY there (checked below); the ticker
        # list reconciles only on explicit-universe seeds.
        if "universe" in hypothesis.params and spec.universe_policy is None:
            declared_universe = tuple(str(t) for t in hypothesis.params["universe"] or ())
            if declared_universe != tuple(str(t) for t in spec.universe):
                _diverged("universe", declared_universe, spec.universe)
        if "universe_policy" in hypothesis.params:
            declared_policy = hypothesis.params["universe_policy"]
            if declared_policy != spec.universe_policy:
                _diverged("universe_policy", declared_policy, spec.universe_policy)
        return spec

    @staticmethod
    def _reconcile_seed_stops(spec: EdgeSpec, hypothesis: Hypothesis) -> EdgeSpec:
        """B2: a params-declared exit policy must equal the seed spec's, verbatim.

        The prereg commits the exit policy verbatim + sha256 (the un-HARKable
        anchor); a divergent declaration would register one policy while the
        seed's etched policy governs pricing. Declared-and-identical passes;
        absent passes; divergence fails LOUD.
        """
        if "stops" not in hypothesis.params:
            return spec
        declared = str(hypothesis.params["stops"])
        if declared == spec.stops:
            return spec
        raise StopsPreregDivergenceError(
            f"{hypothesis.edge_id}: hypothesis.params declares an exit policy that "
            f"differs from the curated seed spec's. declared sha256="
            f"{hashlib.sha256(declared.encode('utf-8')).hexdigest()[:16]}… vs spec "
            f"sha256={hashlib.sha256(spec.stops.encode('utf-8')).hexdigest()[:16]}…. "
            "The prereg registers the exit policy verbatim + hash (B2, R1 design §4 — "
            "un-HARKable exit parameters); declare the seed's text (spec_to_params "
            "does this by construction) and re-propose."
        )

    @staticmethod
    def _reconcile_seed_entry_timing(spec: EdgeSpec, hypothesis: Hypothesis) -> EdgeSpec:
        """The B2 reconciliation for the fill convention (P0 review finding).

        The prereg renders ``entry_timing`` from ``hypothesis.params`` (only
        when declared — the default t+1 is omitted for byte-identity) while a
        curated seed edge fills at the SEED spec's declared timing. Identity
        passes; divergence raises :class:`EntryTimingPreregDivergenceError`
        naming both values — never a silent overlay in either direction.
        """
        declared = str(hypothesis.params.get("entry_timing", ENTRY_TIMING_T_PLUS_1))
        if declared == spec.entry_timing:
            return spec
        raise EntryTimingPreregDivergenceError(
            f"{hypothesis.edge_id}: hypothesis.params declares "
            f"entry_timing={declared!r} but the curated seed spec carries "
            f"entry_timing={spec.entry_timing!r}. The prereg renders the params "
            "value while the campaign fills at the seed spec's declared timing, "
            "so running would commit a pre-registration that misstates the fill "
            "convention (the PR #313 B2 shape). Declare the same value in both "
            "(spec_to_params does this by construction) and re-propose."
        )

    def _blocked_reason(self, spec: EdgeSpec) -> tuple[str, str] | None:
        """Return ``(status, reason)`` if the edge cannot be tested, else None.

        No simulator for the structure -> blocked-on-engine (always). A
        dealer-flow edge is blocked-on-data UNLESS GEX history is available (then
        it runs the engine; a still-missing column blocks later, honestly). A
        non-dealer-flow edge flagged BLOCKED_DATA in the seed table (e.g. an
        event-calendar edge) has no availability override -> blocked-on-data.

        Readiness is resolved via :func:`effective_readiness` (PR-SYS-CORE-042):
        identical to ``spec.readiness`` for lake datasets, registry-resolved
        for ``system:`` datasets (RUNNABLE only while the id is registered in
        ``SYSTEM_SCORES``; an unregistered id is blocked-on-engine with an
        explicit registration reason, never a crash).
        """
        readiness = effective_readiness(spec)
        # P0 review fix (dual-review blocking finding, 2026-08-07): the runner
        # is the LAST enforcement line for an operator-pending seed. Without
        # this branch a BLOCKED_OPERATOR edge reaching run() directly would
        # fall through every check below and price a campaign on the sims'
        # frozen defaults — the untaught-variant trial (D2 audit C2c/d) the
        # readiness exists to prevent. The upstream refusals
        # (next_candidate_edge, run_backlog_campaign.resolve_edge_spec) remain;
        # this makes the block mechanism at every layer.
        if readiness == BLOCKED_OPERATOR:
            return (BLOCKED_OPERATOR, spec.blocked_reason)
        if readiness == BLOCKED_ENGINE or spec.structure not in _STRUCTURES_WITH_ENGINE:
            if spec.structure in _STRUCTURES_WITH_ENGINE and spec.dataset.startswith(
                SYSTEM_DATASET_PREFIX
            ):
                # The structure IS wired; what is missing is the system's score
                # function — say so instead of the misleading generic text.
                return (
                    BLOCKED_ENGINE,
                    f"system id {system_id_for(spec.dataset)!r} (dataset {spec.dataset!r}) "
                    "is not registered in SYSTEM_SCORES: blocked-on-engine",
                )
            return (BLOCKED_ENGINE, spec.blocked_reason or f"no engine for {spec.structure!r}")
        if spec.family == DEALER_FLOW:
            if not any(self._gex_available(t) for t in spec.universe):
                return (
                    BLOCKED_DATA,
                    spec.blocked_reason
                    or "UW dealer-flow / GEX history not in the historical store: blocked-on-data",
                )
            return None  # GEX available -> run the engine (a missing column blocks later)
        if readiness == BLOCKED_DATA:
            return (BLOCKED_DATA, spec.blocked_reason or "blocked-on-data")
        return None

    def _materialization_block(self, spec: EdgeSpec) -> tuple[str, str] | None:
        """DF-1 honest data-gate: block if ``spec.dataset`` is not materialised in
        the S3 research lake. Returns ``(BLOCKED_DATA, reason)`` or None.

        Scoped to S3 lake datasets (:func:`data_gate.is_gated_dataset`);
        ``system:`` scores and dealer-flow/UW datasets are gated upstream in
        :meth:`_blocked_reason` and skipped here. The default probe reads S3
        directly, cache-bypassed, so a stale SPY-warm ``data/cache/orats_lake``
        partition can never mask an empty lake (SESSION-16 false negative).
        """
        if not is_gated_dataset(spec.dataset):
            return None
        if self._dataset_materialized is not None:
            materialized = self._dataset_materialized(spec.dataset)
            reason = "" if materialized else "injected data-gate reports it absent from S3"
        else:
            materialized, reason = self._materialized_probe(spec)
        if materialized:
            return None
        detail = f": {reason}" if reason else ""
        return (
            BLOCKED_DATA,
            f"trigger dataset {spec.dataset!r} ({spec.dataset}.{spec.trigger_column}) is not "
            f"materialised in the S3 research lake — honest data-gate (DF-1, §12A)"
            f"{detail}: blocked-on-data",
        )

    def _materialized_probe(self, spec: EdgeSpec) -> tuple[bool, str]:
        """Default S3-materialisation probe for :meth:`_materialization_block`.

        Only POSITIVE (materialised=True) verdicts are memoised. A True is a
        genuine dataset-level fact (some ticker has the dataset in S3) that is safe
        to share across campaigns. A False is UNIVERSE-scoped — this campaign's
        sample found nothing — so it is re-probed every time, never cached: caching
        it would let a data-less universe on a reused runner poison a later
        data-bearing campaign of the same dataset with a stale false-block.

        Window choice is deliberate:

        * **Injected loader (hermetic).** Reuse it over the FULL campaign span —
          the exact ``[min(disc,oos)_start, max(disc,oos)_end]`` that
          :meth:`_build_triggers` queries — so the gate passes iff the campaign
          would find data. Any injected fixture that serves the campaign also
          satisfies the gate; the gate only fires when the fixture is genuinely
          empty across the universe (or a fake ``dataset_materialized`` says so).
        * **Default S3 loader (production).** Read S3 with the local cache
          BYPASSED (``cache_dir=None``) — the "ignore data/cache/orats_lake" half
          of DF-1 — over a bounded recent slice of the discovery window, so a
          truly-absent dataset costs a cheap probe instead of a full-history scan.
        """
        cached = self._materialization_memo.get(spec.dataset)
        if cached is not None:
            return cached
        if self._iv_loader is not None:
            probe_loader = self._iv_loader
            window = (
                min(self._discovery[0], self._oos[0]),
                max(self._discovery[1], self._oos[1]),
            )
        else:
            probe_loader = _cache_bypassing_iv_loader
            disc_lo, disc_hi = self._discovery
            window = (
                max(disc_lo, disc_hi - dt.timedelta(days=DEFAULT_PROBE_WINDOW_DAYS)),
                disc_hi,
            )
        probe = probe_materialized(spec.dataset, spec.universe, loader=probe_loader, window=window)
        verdict = (probe.materialized, probe.reason)
        if probe.materialized:  # cache positives only (negatives are universe-scoped)
            self._materialization_memo[spec.dataset] = verdict
        return verdict

    def _blocked_result(
        self,
        hypothesis: Hypothesis,
        correlation_id: str,
        status: str,
        reason: str,
        *,
        coverage: dict[str, object] | None = None,
    ) -> CampaignResult:
        return CampaignResult(
            hypothesis_id=hypothesis.hypothesis_id,
            sleeve_id=hypothesis.sleeve_id,
            correlation_id=correlation_id,
            artifact_uri=f"blocked://{hypothesis.edge_id}",
            n_study=0,
            net_pnls=[],
            edges=[],
            event_times=[],
            oos_net_stopfill=[],
            oos_event_times=[],
            binom_p=1.0,
            cells=[],
            status=status,
            blocked_reason=reason,
            coverage=coverage,
        )

    def _blocked_coverage_report(self, spec: EdgeSpec) -> dict[str, object] | None:
        """P3.4 blocked-on-data coverage: is the missing column a KNOWN gap?

        A trigger column absent from the lake is only routed to the retest queue
        (BLOCKED-PROVISIONAL, re-armable) when the KNOWN-GAP REGISTRY positively
        records a gap for this edge's dataset over its windows — the same
        deterministic predicate the FAIL-PROVISIONAL path uses
        (:func:`data_coverage.windows_fully_covered`), so both dispositions share
        one re-arm rule. Sourced from the registry ALONE (empty runtime attrs): a
        wholly-absent column has no meaningful per-column ``*_coverage_end``
        tripwire, so the durable operator-maintained ``gaps:`` block is the only
        honest signal.

        Returns ``covered=False`` only on a positively known gap (-> the loop
        parks + re-arms it); ``covered=True``/UNKNOWN for a dataset the registry
        does not describe — INCLUDING the frozen ``cores`` vocabulary, which the
        loop then leaves in the discovery inbox for a fresh ``iv_surface``-
        vocabulary re-proposal rather than a cores retest that can never re-arm
        (P1.4 alias liveness limit; GATE 3 C-4 disclosure). No known gap -> None
        (UNKNOWN), so a hermetic/registry-absent block buries the inbox path
        exactly as pre-P3.4.
        """
        report = windows_fully_covered(
            spec.dataset,
            spec.universe,
            self._discovery,
            self._oos,
            registry_path=self._coverage_registry,
            runtime_coverage_end=None,
        )
        if report.covered:
            # UNKNOWN or covered -> no positively-known gap to re-arm against.
            # Return None (not the covered=True dict) so the loop's blocked
            # branch takes the unchanged discovery-inbox path.
            return None
        return report.as_dict()

    # -- trigger build / slicing ---------------------------------------------
    def _build_triggers(
        self, spec: EdgeSpec, *, start: dt.date, end: dt.date
    ) -> tuple[Any, bool, dict[str, str], list[dict[str, Any]]]:
        """Return ``(triggers_df, missing_column, coverage_attrs, attrition)``.

        ``triggers_df`` has columns ``ticker, trade_date, _edge`` where ``_edge``
        is the signed distance past the threshold (the per-event signal
        strength). ``missing_column`` is True when NO ticker carries the trigger
        column (-> blocked-on-data). ``coverage_attrs`` surfaces the 039 lake
        tripwire (PR-DATA-TRUST-048): every ``*_coverage_end`` DataFrame attr the
        loaders set (``orats_lake.iv_fcst_ratio_coverage_end``), keeping the
        EARLIEST end across tickers per attr — the binding constraint the
        coverage report evaluates against the requested windows.

        Datasets prefixed ``system:`` (PR-SYS-CORE-042, LOCK-034 D2) resolve
        through the system-score registry (``optionsr.sleeves.registry``)
        instead of the ORATS lake; everything downstream of the loader call —
        threshold mask, edge magnitude, LOCK-031 dedup — is identical for both
        paths, so the seam supplies a column and nothing else changes.

        The returned frame carries AT MOST ONE row per ``(ticker, trade_date)``
        (deduped via :func:`_one_trigger_per_trade_date`, LOCK-031): a trade-day
        is a single iron-condor/debit-vertical entry, the structural unit the
        simulator prices. The lake's per-(ticker,trade_date) datasets emit MANY
        rows per day (e.g. ``monies_forecast`` ~725 (expiry, delta-bucket) rows),
        and pricing/joining one event per row inflated ``n_events`` to millions
        and Sharpe/DSR to non-physical values.

        ``attrition`` (#57) is the ORDERED per-step intake cleaning waterfall —
        ``loaded -> missing_trigger_column -> threshold_filter ->
        dedup_per_trade_date`` — where each step records ``(n_in, n_dropped,
        reason)``. The caller appends the ``window_partition`` step (it needs
        the discovery/OOS slice counts). Additive persistence only; the record
        rides the campaign artifact under ``attrition`` and feeds no gate.
        """
        import pandas as pd

        if spec.dataset.startswith(SYSTEM_DATASET_PREFIX):
            load_series = self._system_loader or self._default_system_loader()
            source = "the system-score registry"
        else:
            load_series = self._iv_loader or self._default_iv_loader()
            source = "the ORATS lake"
        cmp = _OPS.get(spec.trigger_op, operator.gt)
        frames: list[Any] = []
        any_column = False
        coverage_attrs: dict[str, str] = {}
        # #57 cleaning attrition: accumulate the per-step intake counts. Rows
        # loaded across the universe (``n_raw``) shed at the column check
        # (``n_no_column``), then the trigger predicate (``n_threshold_dropped``),
        # then the per-day dedup (below). Counts only — no gate consumer.
        n_raw = 0
        n_no_column = 0
        n_threshold_dropped = 0
        for ticker in spec.universe:
            df = load_series(ticker, spec.dataset, start=start, end=end)
            if df is None or len(df) == 0:
                continue
            n_raw += len(df)
            # Collect the 039 tripwire attrs BEFORE the column check: a frame
            # that loaded but lacks the trigger column still reports coverage.
            for attr, value in dict(getattr(df, "attrs", {}) or {}).items():
                if not str(attr).endswith("_coverage_end"):
                    continue
                text = str(value)[:10]
                prior = coverage_attrs.get(str(attr))
                if prior is None or text < prior:  # ISO dates compare lexically
                    coverage_attrs[str(attr)] = text
            if spec.trigger_column not in df.columns:
                n_no_column += len(df)
                continue
            any_column = True
            col = df[spec.trigger_column]
            mask = cmp(col, spec.trigger_threshold)
            hit = df[mask].copy()
            # Rows failing the predicate (incl. NaN, which compares False) drop
            # here — counted even for a ticker with zero survivors.
            n_threshold_dropped += len(df) - len(hit)
            if len(hit) == 0:
                continue
            edge = (col[mask] - spec.trigger_threshold).abs()
            out = pd.DataFrame(
                {
                    "ticker": ticker,
                    "trade_date": pd.to_datetime(hit["trade_date"]).dt.date,
                    "_edge": edge.to_numpy(dtype=float),
                }
            )
            # B3 feature snapshot: carry the at-trigger feature values through
            # the trigger frame (thin, NOT a feature store). ``system:``
            # datasets carry their score frame's full feature set (the score +
            # its registered FEATURE_COLUMNS — the P2 meta-labeler substrate);
            # lake datasets carry only the trigger column (lake frames may
            # hold arbitrarily many dataset columns — snapshotting those is a
            # deliberate NON-goal). Names that collide with bookkeeping
            # columns are skipped.
            if "system_score" in df.columns:
                capture = [c for c in df.columns if c not in ("ticker", "trade_date")]
            else:
                capture = [spec.trigger_column]
            for c in capture:
                if c in ("ticker", "trade_date", "_edge") or c not in hit.columns:
                    continue
                out[c] = hit[c].to_numpy()
            frames.append(out)
        if not frames:
            triggers = pd.DataFrame(columns=["ticker", "trade_date", "_edge"])
        else:
            triggers = _one_trigger_per_trade_date(pd.concat(frames, ignore_index=True))
        n_hit = n_raw - n_no_column - n_threshold_dropped  # rows passing the predicate
        n_dedup = len(triggers)
        attrition = [
            _attrition_step(
                "loaded",
                n_raw,
                0,
                f"rows loaded from {source} across the resolved universe " "(pre-cleaning intake)",
            ),
            _attrition_step(
                "missing_trigger_column",
                n_raw,
                n_no_column,
                f"ticker dataset lacked the trigger column "
                f"{spec.dataset}.{spec.trigger_column}",
            ),
            _attrition_step(
                "threshold_filter",
                n_raw - n_no_column,
                n_threshold_dropped,
                f"signal did not cross the trigger predicate "
                f"{spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
                f"{spec.trigger_threshold}",
            ),
            _attrition_step(
                "dedup_per_trade_date",
                n_hit,
                n_hit - n_dedup,
                "multiple same-day threshold crossings collapsed to one entry "
                "per (ticker, trade_date) (LOCK-031)",
            ),
        ]
        # ``any_column`` False -> no ticker carried the trigger column (frames
        # empty, triggers empty); the missing_column flag routes the caller to
        # blocked-on-data exactly as before (that path writes no JSON artifact).
        if not any_column:
            return (triggers, True, coverage_attrs, attrition)
        return (triggers, False, coverage_attrs, attrition)

    def _slice(self, triggers: Any, window: tuple[dt.date, dt.date]) -> Any:
        lo, hi = window
        if len(triggers) == 0:
            return triggers
        td = triggers["trade_date"]
        return triggers[(td >= lo) & (td <= hi)].reset_index(drop=True)

    # -- report-only priced-panel seam (R5 payoff-transport) -----------------
    def price_discovery_panel(
        self, hypothesis: Hypothesis, window: tuple[dt.date, dt.date] | None = None
    ) -> tuple[Any, Any]:
        """Return ``(panel_df, skips_df)`` — the priced sim panel :meth:`run`
        computes for one window and then DISCARDS after :meth:`_series`.

        ADDITIVE and report-only (R5). Composes the same private building blocks
        :meth:`run` uses — ``_resolve_spec`` -> ``_expand_universe_policy`` ->
        ``_build_triggers`` (over the full [discovery, OOS] span, exactly as
        ``run``) -> ``_slice`` (defaulting to the discovery window) -> ``_price``
        — so the returned panel's ``net_pnl`` column matches ``run``'s discovery
        ``net_pnls`` for the SAME spec. ``run``'s signature and byte-output are
        untouched (regression-pinned).

        The panel columns are STRUCTURE-SPECIFIC (they are the sim's own output,
        not a uniform schema): the iron-condor sim emits the full
        ``iron_condor_sim.PNL_COLUMNS`` (``ticker/trade_date/entry_credit/
        cost_dollars/net_pnl/...``); the directional / vertical sims emit the
        shared ``sim_helpers.PNL_COLUMNS``. Every structure now charges the
        shared per-leg CostModel schedule (config/costs.yaml), so
        ``spread_stress.panel_pricer`` re-prices ANY of these panels on the
        single ``per_leg_half_spread`` basis. This method never mutates ``run``
        state and computes no verdict.
        """
        spec = self._resolve_spec(hypothesis)
        spec = self._expand_universe_policy(spec)
        win = self._discovery if window is None else window
        start = min(self._discovery[0], self._oos[0])
        end = max(self._discovery[1], self._oos[1])
        triggers, _missing_col, _coverage_attrs, _attrition = self._build_triggers(
            spec, start=start, end=end
        )
        sliced = self._slice(triggers, win)
        return self._price(spec, sliced)

    # -- pricing (reuse the proven simulators) -------------------------------
    def _price(self, spec: EdgeSpec, triggers: Any) -> tuple[Any, Any]:
        """Price ``triggers`` via the structure's sim; return ``(pnl_df, skips_df)``.

        R-8 delisting-mid-hold convention (pinned): a held position whose
        settlement print is absent at the sim's exit date — the delisting /
        merger / acquisition shape, where the name's chain/bars end between
        entry and the chosen expiry — is EXCLUDED from the PnL sample by the
        sims as a structured fail-loud skip (``missing_underlying_close`` /
        ``missing_expiry_underlying`` / ``missing_settlement_underlying``).
        It is never terminal-return modeled and never carried at a stale mark.
        The skips frame is returned (not discarded) so the disposition is
        ledger-visible: the campaign artifact records ``sim_skips`` reason
        counts per window, and the A1 known-debt flags disclose the exclusion
        bias (delistings correlate with extreme moves, so exclusion can
        flatter short-premium PnL and understate long-premium tail wins).
        """
        import pandas as pd

        if len(triggers) == 0:
            return (
                pd.DataFrame(columns=["ticker", "trade_date", "net_pnl"]),
                pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"]),
            )
        chain_loader = self._chain_loader or self._default_chain_loader()
        underlying_loader = self._underlying_loader or self._default_underlying_loader()
        sim_triggers = triggers[["ticker", "trade_date"]].copy()

        # R9 entry-time hygiene: an EOD-derived trigger observed at the day-t
        # close ENTERS at t+1 (next trading day). Shift the ENTRY date handed to
        # the sim; keep the signal date so the priced rows rejoin the trigger
        # frame (windows, dedup, edges, event_times all key on the signal date —
        # the observation is at t, the fill is at t+1). ``signal_date`` maps each
        # shifted entry back for the merge; a next-weekday collision (Fri+Mon
        # both mapping cleanly) cannot occur because trade_date is already unique
        # per (ticker, signal) and the shift is a monotonic per-row function.
        # P0 fix (d): a spec DECLARING the operator-ruled same-close fill
        # (EdgeSpec.entry_timing == "same_close", ruling citation required at
        # construction) enters at t+0 — the ruled convention honored
        # EXPLICITLY, never a silent remap in either direction. The default
        # stays the R9-conservative dataset shift.
        if spec.entry_timing == ENTRY_TIMING_SAME_CLOSE:
            shift = 0
        else:
            shift = _entry_shift_days(spec.dataset)
        signal_by_entry: dict[tuple[str, dt.date], dt.date] = {}
        if shift:
            entry_dates: list[Any] = []
            for _i, row in sim_triggers.iterrows():
                tk = str(row["ticker"]).upper()
                sig = pd.Timestamp(row["trade_date"]).date()
                entry = _next_weekday(sig, shift)
                signal_by_entry[(tk, entry)] = sig
                entry_dates.append(entry)
            sim_triggers = sim_triggers.assign(trade_date=entry_dates)

        # Resolve the sim for the structure via the dispatch table (PR-SIM-01):
        # an injected override (CI seam) else the lazy default factory.
        override_attr, default_attr = _SIM_DISPATCH[spec.structure]
        sim = getattr(self, override_attr, None) or getattr(self, default_attr)()

        if spec.structure == "iron_condor":
            # The condor sim keeps its ``orats_chain_loader`` kwarg and its
            # wing-delta strike shape (no single ``long_delta``); its COSTS
            # flow exactly like every other structure — the shared CostModel
            # (config/costs.yaml via ``from_yaml`` when uninjected).
            pnl_df, skips = sim(
                sim_triggers,
                orats_chain_loader=chain_loader,
                underlying_loader=underlying_loader,
                cost_model=self._cost_model or self._default_cost_model(),
            )
        elif spec.structure in ("debit_vertical", "put_credit_vertical"):
            # PR-SIM-DV-FIX (debit_vertical) / PR-SYS-WIRES-046
            # (put_credit_vertical): these sims take the None-defaulting
            # expiry policy on top of the PR-SIM-01 configurable deltas
            # (None -> the sims' frozen defaults: 0.50/0.30 @ 18-28/23 for
            # the debit vertical; 0.30/0.15 @ 25-45/35 for the put credit
            # vertical), so a campaign prices the deltas/DTE its spec
            # pre-registered (EDGE-13: 0.40/0.20 at ~30 DTE; EDGE-15:
            # 0.30/0.15 in the 7-14 weekly band). The runner's
            # [ticker, trade_date] frame (the LOCK-031 structural unit)
            # carries no exit_date — the sim self-determines the hold
            # (to the chosen expiry), like every other wired structure.
            pnl_df, skips = sim(
                sim_triggers,
                chain_loader=chain_loader,
                underlying_loader=underlying_loader,
                cost_model=self._cost_model or self._default_cost_model(),
                long_delta=spec.long_delta,
                short_delta=spec.short_delta,
                target_dte=spec.target_dte,
                target_dte_low=spec.target_dte_low,
                target_dte_high=spec.target_dte_high,
            )
        else:
            # The remaining four PR-SIM-01 structures share one signature and
            # accept the edge's configurable strike deltas AND, since the P0
            # fix package (D2 audit C2d), the None-defaulting expiry policy —
            # the sims' DTE params joined the debit-vertical convention, so a
            # long_call/long_put/put_debit/call_credit campaign prices the
            # DTE its spec pre-registered instead of silently reverting to
            # the frozen ~35-DTE default (the TM/tenx hazard).
            pnl_df, skips = sim(
                sim_triggers,
                chain_loader=chain_loader,
                underlying_loader=underlying_loader,
                cost_model=self._cost_model or self._default_cost_model(),
                long_delta=spec.long_delta,
                short_delta=spec.short_delta,
                target_dte=spec.target_dte,
                target_dte_low=spec.target_dte_low,
                target_dte_high=spec.target_dte_high,
            )
        return (self._restore_signal_dates(pnl_df, shift, signal_by_entry), skips)

    @staticmethod
    def _restore_signal_dates(
        pnl_df: Any, shift: int, signal_by_entry: dict[tuple[str, dt.date], dt.date]
    ) -> Any:
        """Map priced ``trade_date`` (the t+1 entry) back to the t signal date.

        No-op when ``shift == 0`` (t+0 datasets). A priced row whose entry has no
        recorded signal (should not happen — every entry came from a signal) is
        DROPPED: the downstream signal-keyed merge (``_series``) is a LEFT join
        on the priced frame, so a kept row would survive it as a phantom
        zero-edge event stamped with the wrong (entry) date.
        """
        import pandas as pd

        if not shift or pnl_df is None or len(pnl_df) == 0:
            return pnl_df
        out = pnl_df.copy()
        restored: list[Any] = []
        keep: list[bool] = []
        for _i, row in out.iterrows():
            tk = str(row["ticker"]).upper()
            entry = pd.Timestamp(row["trade_date"]).date()
            signal = signal_by_entry.get((tk, entry))
            keep.append(signal is not None)
            restored.append(signal if signal is not None else entry)
        out["trade_date"] = restored
        return out[keep]

    def _series(
        self, triggers: Any, pnl_df: Any
    ) -> tuple[list[float], list[float], list[Any], list[Any], list[str], list[str | None]]:
        """Join priced events back to their edge magnitude; return aligned series.

        B3: also returns the per-event ``tickers`` (concentration
        auditability) and ``exit_reasons`` (the priced frame's optional
        ``exit_reason`` column, else its ``settle_mode`` — the debit
        vertical's exit disposition — else null), aligned with ``net_pnls``.
        """
        import pandas as pd

        if pnl_df is None or len(pnl_df) == 0:
            return ([], [], [], [], [], [])
        priced = pnl_df.copy()
        priced["trade_date"] = pd.to_datetime(priced["trade_date"]).dt.date
        # B3 review fix (dual-review MAJOR, verified by reproduction): merge
        # ONLY the bookkeeping columns. The trigger frame now also carries
        # feature columns for the snapshot; merging the full frame made a
        # score-frame column named net_pnl crash the campaign and one named
        # exit_date/settle_mode/exit_reason silently corrupt the persisted
        # exit record via pandas suffix collisions. The full frame feeds
        # _feature_snapshot_block ONLY.
        merged = priced.merge(
            triggers[["ticker", "trade_date", "_edge"]],
            on=["ticker", "trade_date"],
            how="left",
        ).sort_values("trade_date")
        net_pnls = [float(x) for x in merged["net_pnl"].to_numpy()]
        edges = [float(x) for x in merged["_edge"].fillna(0.0).to_numpy()]
        tickers = [str(t) for t in merged["ticker"]]
        reason_col = next((c for c in ("exit_reason", "settle_mode") if c in merged.columns), None)
        exit_reasons: list[str | None] = (
            [None if pd.isna(r) else str(r) for r in merged[reason_col]]
            if reason_col is not None
            else [None] * len(net_pnls)
        )
        event_times = [
            dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC) for d in merged["trade_date"]
        ]
        # P-1 per-trial persistence: carry the priced frame's OPTIONAL
        # ``exit_date`` column (today only the debit-vertical sim reports one;
        # the other sims self-determine the hold and report none) so the
        # artifact can persist per-event exit timestamps. Aligned per event;
        # None where absent/NaT. Artifact-only — no gate consumes exits.
        if "exit_date" in merged.columns:
            exit_times = [
                None
                if pd.isna(x)
                else dt.datetime(
                    pd.Timestamp(x).year,
                    pd.Timestamp(x).month,
                    pd.Timestamp(x).day,
                    tzinfo=dt.UTC,
                )
                for x in merged["exit_date"]
            ]
        else:
            exit_times = [None] * len(net_pnls)
        return (net_pnls, edges, event_times, exit_times, tickers, exit_reasons)

    # -- statistics -----------------------------------------------------------
    def _binom_p(self, net_pnls: list[float]) -> float:
        """One-sided drift-null binomial p (wins vs the drift null); 1.0 if empty.

        The null is ``self._drift_null`` (default 0.5, the no-directional-edge
        null) and is INJECTABLE: a tape-drift-aware null
        (``lib.afml.gates.drift_null_prob`` over the unconditional underlying
        forward-return population, per LOCK-027 §1) can be supplied once that
        population is surfaced to the runner. This is an input statistic the OOS
        delta-1 verdict consumes, never an advancement verdict.
        """
        if not net_pnls:
            return 1.0
        wins = sum(1 for p in net_pnls if p > 0)
        n = len(net_pnls)
        if self._binom_test is not None:
            return float(self._binom_test(wins, n, self._drift_null))
        from scipy import stats  # lazy; scipy is a first-party dependency

        return float(stats.binomtest(wins, n, self._drift_null, alternative="greater").pvalue)

    # -- artifact -------------------------------------------------------------
    def _write_artifact(
        self,
        *,
        spec: EdgeSpec,
        hypothesis: Hypothesis,
        correlation_id: str,
        net_pnls: list[float],
        oos_net: list[float],
        regime_conditioning: bool,
        coverage: dict[str, object] | None = None,
        sim_skips: dict[str, dict[str, int]] | None = None,
        attrition: list[dict[str, Any]] | None = None,
        event_times: list[Any],
        exit_times: list[Any],
        oos_times: list[Any],
        oos_exit_times: list[Any],
        edges: list[float] | None = None,
        oos_edges: list[float] | None = None,
        tickers: list[str] | None = None,
        oos_tickers: list[str] | None = None,
        exit_reasons: list[str | None] | None = None,
        oos_exit_reasons: list[str | None] | None = None,
        feature_snapshot: dict[str, Any] | None = None,
        managed_block: dict[str, Any] | None = None,
        managed_sensitivity_block: dict[str, Any] | None = None,
        binom_null: dict[str, Any] | None = None,
    ) -> str:
        self._artifact_dir.mkdir(parents=True, exist_ok=True)
        path = self._artifact_dir / f"CAMPAIGN-{correlation_id}.json"
        payload = {
            "correlation_id": correlation_id,
            "edge_id": spec.edge_id,
            "hypothesis_id": hypothesis.hypothesis_id,
            "sleeve_id": hypothesis.sleeve_id,
            "structure": spec.structure,
            "trigger": f"{spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
            f"{spec.trigger_threshold}",
            "discovery_window": [self._discovery[0].isoformat(), self._discovery[1].isoformat()],
            "oos_window": [self._oos[0].isoformat(), self._oos[1].isoformat()],
            "n_events_discovery": len(net_pnls),
            "n_events_oos": len(oos_net),
            "regime_conditioning": regime_conditioning,
            # PR-DATA-TRUST-048: the deterministic coverage report rides on the
            # artifact so the disposition is auditable from the artifact alone.
            "coverage": coverage,
            # R-8: per-window sim-skip reason counts, so honest sample loss —
            # including the delisting-mid-hold exclusion (see _price) — is
            # auditable from the artifact alone, never a silent drop.
            "sim_skips": sim_skips or {"discovery": {}, "oos": {}},
            # #57: the ordered per-step cleaning-attrition waterfall (raw intake
            # -> missing_trigger_column -> threshold_filter -> dedup_per_trade_date
            # -> window_partition). Additive persistence only; each step records
            # (n_in, n_dropped, reason) and reconciles to the priced sample. NO
            # gate consumer — the four-metric ship rule reads none of it. The
            # downstream sim-stage settlement exclusions are accounted separately
            # under "sim_skips" above (the delisting-mid-hold convention).
            "attrition": attrition or [],
            # PR-SIM-DV-FIX: record the priced structure policy so a campaign
            # artifact is auditable against its pre-registration (EDGE-13 is
            # the first seed to price non-default deltas/DTE; None -> the
            # sim's own frozen default).
            "structure_params": {
                "long_delta": spec.long_delta,
                "short_delta": spec.short_delta,
                "target_dte": spec.target_dte,
                "target_dte_low": spec.target_dte_low,
                "target_dte_high": spec.target_dte_high,
            },
            # P-1 + B3: the trial's raw per-event evidence (net-PnL + edges +
            # tickers + event/exit times + exit reasons + unrounded per-trial
            # Sharpe) — unrecoverable retroactively; additive persistence only
            # (no gate/ledger consumer today). B3 makes AUC/path-IC
            # recomputable from the artifact alone (EDGE-15 audit finding 3)
            # and P&L concentration auditable (finding 9).
            "per_trial": {
                "discovery": _per_trial_leg(
                    net_pnls,
                    event_times,
                    exit_times,
                    edges=edges,
                    tickers=tickers,
                    exit_reasons=exit_reasons,
                ),
                "oos": _per_trial_leg(
                    oos_net,
                    oos_times,
                    oos_exit_times,
                    edges=oos_edges,
                    tickers=oos_tickers,
                    exit_reasons=oos_exit_reasons,
                ),
            },
        }
        # B5 Stage 1: the null-versioning block (absent on results written by
        # legacy fixtures that omit it — those replay as v0 by default).
        if binom_null is not None:
            payload["binom_null"] = binom_null
        # B3: the campaign-level per-event feature snapshot (thin; the P2
        # meta-labeler's training substrate). Key present only with content.
        if feature_snapshot is not None:
            payload["feature_snapshot"] = feature_snapshot
        # R1: the managed record (policy echo + sha, per-event tranche
        # detail, unmanaged reference series, deferral/censoring populations,
        # PRICED-AT-EOD-MARKS). Conditional — unmanaged artifacts are
        # byte-identical (the golden pin proves it).
        if managed_block is not None:
            payload["managed"] = managed_block
        if managed_sensitivity_block is not None:
            payload["managed_sensitivity"] = managed_sensitivity_block
        # G2(a) stopfill honesty (BACKTEST_WFV_AUDIT_2026-08-04): a spec that
        # pre-registers stop/management prose gets the loud UNPRICED-MANAGEMENT
        # block — the sims priced no stop path; the gate series is
        # hold-to-settlement (honest alias ``oos_net_unmanaged``). Flag-only,
        # never a rejection (reject-mode is an operator option — see
        # ``research.unpriced_management``); conditional so artifacts of specs
        # without stops prose stay byte-identical.
        # R1 review-round fix: a MANAGED campaign PRICED its management —
        # the unpriced flag would assert the opposite in the same durable
        # artifact; the managed block IS the disclosure there.
        unpriced = unpriced_management_artifact_block(spec.stops)
        if unpriced is not None and managed_block is None:
            payload["unpriced_management"] = unpriced
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return f"file://{path.resolve()}"

    # -- production default seams (lazy; never touched in hermetic CI) --------
    def _default_iv_loader(self) -> Callable[..., Any]:  # pragma: no cover - network/S3
        from optionsr.data.orats_lake import load_iv

        def _load(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> Any:
            try:
                return load_iv(ticker, dataset, start=start, end=end)
            except Exception:
                return None

        return _load

    def _default_system_loader(self) -> Callable[..., Any]:
        """Registry-backed loader for ``system:`` datasets (mirrors the lake seam).

        Exceptions (unknown id, a score-fn bug) -> ``None`` -> the standard
        missing-column block, exactly like the lake loader's failure shape. The
        registry path is hermetic (lake-only score functions), so this default
        IS exercised in CI via a monkeypatched ``SYSTEM_SCORES`` — no pragma.
        """
        from optionsr.sleeves.registry import load_system_scores

        def _load(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> Any:
            try:
                return load_system_scores(ticker, dataset, start=start, end=end)
            except Exception:
                return None

        return _load

    def _default_chain_loader(self) -> Callable[[str, dt.date], Any | None]:  # pragma: no cover
        from optionsr.data.orats_lake import load_chain

        def _loader(ticker: str, trade_date: dt.date) -> Any | None:
            try:
                long_df = load_chain(ticker, start=trade_date, end=trade_date)
            except Exception:
                return None
            if long_df is None or len(long_df) == 0:
                return None
            return _lake_long_to_wide_chain(long_df, trade_date)

        return _loader

    def _default_underlying_loader(
        self,
    ) -> Callable[[str, dt.date], float | None]:  # pragma: no cover
        # RAW (unadjusted) bars: option strikes are raw, so the settlement spot
        # MUST be raw too (never the split-adjusted dailies). load_raw_bars is the
        # LOCK-045 bars lake's contemporaneous-print entry point — its own
        # docstring pins it as the loader "for an option sim pricing against raw
        # chains" (massive_bars_lake.py).
        from optionsr.data.massive_bars_lake import load_raw_bars

        def _loader(ticker: str, on_date: dt.date) -> float | None:
            try:
                panel = load_raw_bars([ticker], start=on_date, end=on_date)
            except Exception:
                return None
            if panel is None or len(panel) == 0 or "close" not in panel.columns:
                return None
            return float(panel["close"].iloc[-1])

        return _loader

    def _default_ic_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl

        return simulate_iron_condor_pnl

    def _default_dv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl

        return simulate_debit_vertical_pnl

    def _default_lc_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl

        return simulate_long_call_pnl

    def _default_lp_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.long_put_sim import simulate_long_put_pnl

        return simulate_long_put_pnl

    def _default_pdv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.put_debit_vertical_sim import simulate_put_debit_vertical_pnl

        return simulate_put_debit_vertical_pnl

    def _default_ccv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.call_credit_vertical_sim import simulate_call_credit_vertical_pnl

        return simulate_call_credit_vertical_pnl

    def _default_pcv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl

        return simulate_put_credit_vertical_pnl

    def _default_cost_model(self) -> Any:  # pragma: no cover - io
        from optionsr.sleeves.A.debit_vertical_sim import CostModel

        return CostModel.from_yaml()


def _attrition_step(step: str, n_in: int, n_dropped: int, reason: str) -> dict[str, Any]:
    """One ordered entry in a campaign's cleaning-attrition waterfall (#57).

    ``n_in`` rows/events entered the step; ``n_dropped`` were removed for
    ``reason``; ``n_in - n_dropped`` survive into the next step (each step's
    ``n_in`` equals the prior step's survivor count, so the record reconciles
    from the raw intake down to the priced sample). Additive persistence only —
    the ordered list rides the campaign artifact under ``attrition`` and feeds
    NO gate verdict, gate constant, DSR input, or ledger schema (the
    four-metric ship rule reads none of it). Institutional criterion #57:
    "published step-by-step cleaning rules with attrition accounting".
    """
    return {"step": step, "n_in": int(n_in), "n_dropped": int(n_dropped), "reason": reason}


def _skip_reason_counts(skips_df: Any) -> dict[str, int]:
    """Aggregate a sim skips frame to ``{reason: count}`` (R-8 ledger visibility).

    The delisting-mid-hold shape (settlement print absent because the name
    delisted / merged / was acquired between entry and the sim's exit) arrives
    here as the sims' structured settlement skips (``missing_underlying_close``
    from the iron-condor sim, ``missing_expiry_underlying`` /
    ``missing_exit_underlying`` from the debit/put-credit vertical sims,
    ``missing_settlement_underlying`` from the PR-SIM-01 shared helpers). The
    counts ride on the campaign artifact so honest sample loss is auditable
    from the artifact alone.
    """
    if skips_df is None or len(skips_df) == 0:
        return {}
    counts = skips_df["reason"].value_counts()
    return {str(reason): int(n) for reason, n in counts.items()}


def _one_trigger_per_trade_date(triggers: Any) -> Any:
    """Collapse a trigger frame to ONE row per ``(ticker, trade_date)`` (LOCK-031).

    A trade-day is at most one entry per (ticker, trade_date) — the structural
    unit the iron-condor / debit-vertical simulator was designed for (it prices
    ONE structure per ticker-date). Lake datasets keyed below the trade-day
    (``monies_forecast`` has ~725 (expiry, delta-bucket) rows per ticker-date) emit
    many threshold-crossing rows on the same day; left un-deduped the runner
    (a) prices ~725 identical condors per day and (b) self-joins them in
    :meth:`EdgeCampaignRunner._series` into a near-cartesian (~725x725/day)
    blow-up. That is the exact leakage the three-Opus Board flagged on
    ``CAMP-14b3bce9484748dc``: ``n_events`` 7.4M discovery / 34.6M OOS, net
    Sharpe 101 / OOS 1287, DSR pegged at 1.0000 — all artifacts of counting one
    "event" per option-chain row instead of per condor entry.

    The kept row is the one with the **strongest edge magnitude** (max
    ``|signal - threshold|``): the structure priced is identical for every row of
    a given ticker-date, so the only thing the choice affects is the ``_edge``
    value carried as the event's signal strength (AUC / path-IC inputs), and the
    strongest-edge reading is the honest per-day signal. A stable sort makes the
    tie-break deterministic. This is a pure transform (no I/O) so the regression
    test (``test_campaign_runner_dedup.py``) drives it directly.
    """
    import pandas as pd

    if triggers is None or len(triggers) == 0:
        return triggers
    return (
        pd.DataFrame(triggers)
        .sort_values("_edge", ascending=False, kind="stable")
        .drop_duplicates(subset=["ticker", "trade_date"], keep="first")
        .reset_index(drop=True)
    )


def _lake_long_to_wide_chain(long_df: Any, trade_date: dt.date) -> Any | None:
    """Pivot the lake ``strikes`` long format into the wide format the sims expect.

    Lake ``strikes`` is one row per (strike, expiry, option_type C/P) with
    ``bid/ask/mid_iv/delta/expir_date``. The strategy_005 / sleeve-A simulators
    expect one row per (strike, expiry) carrying BOTH the call and put quotes
    plus the call delta: ``strike, delta, callBidPrice, callAskPrice,
    putBidPrice, putAskPrice, expirDate, dte``. Returns None if the long frame
    lacks the expected columns (-> the sim skips that event).
    """
    import pandas as pd

    needed = {"strike", "option_type", "bid", "ask", "delta", "expir_date"}
    if not needed <= set(long_df.columns):
        return None
    df = long_df.copy()
    df["option_type"] = df["option_type"].astype(str).str.upper().str[0]
    calls = df[df["option_type"] == "C"]
    puts = df[df["option_type"] == "P"]
    wide = calls.merge(
        puts,
        on=["expir_date", "strike"],
        how="outer",
        suffixes=("_c", "_p"),
    )
    expir = pd.to_datetime(wide["expir_date"]).dt.date
    out = pd.DataFrame(
        {
            "strike": wide["strike"].astype(float),
            "delta": wide["delta_c"].astype(float),  # call delta (put delta = call - 1)
            "callBidPrice": wide["bid_c"].astype(float),
            "callAskPrice": wide["ask_c"].astype(float),
            "putBidPrice": wide["bid_p"].astype(float),
            "putAskPrice": wide["ask_p"].astype(float),
            "expirDate": expir,
            "dte": [(e - trade_date).days for e in expir],
        }
    )
    # Per-leg liquidity (R5 gate inputs, O-5): the sim checks OI/volume at the
    # ACTUAL traded legs; names failing are excluded, never fantasy-filled.
    for lake_col, wide_col, suffix in (
        ("open_interest", "callOpenInterest", "_c"),
        ("volume", "callVolume", "_c"),
        ("open_interest", "putOpenInterest", "_p"),
        ("volume", "putVolume", "_p"),
    ):
        src_col = f"{lake_col}{suffix}"
        if src_col in wide.columns:
            out[wide_col] = wide[src_col].fillna(0).astype(float)
    return out.dropna(subset=["strike", "delta"]).reset_index(drop=True)
