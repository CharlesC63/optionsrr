"""The options EDGE-DESIGN backlog (PR-Autonomous-Team-Wiring).

An *edge* is a recurring options mispricing that pays after costs. The quant
agent proposes edge hypotheses across three mispricing sources:

1. **Vol-pricing edges** (ORATS lake): IV/Fcst mean-reversion, ``iv_pctile_1y``
   extremes, term-structure inversion → calendars, skew/slope vs positioning.
2. **Dealer-flow edges** (Unusual Whales GEX/flow): call-wall break, put-wall
   hold, net-gamma regime flip, charm imbalance, repeated-hits + GEX confluence.
3. **Behavioral / multi-signal confluence**: triple-cheap / triple-rich stacks,
   post-event vol-carry.

This module is the *machine-readable* mirror of
``optionsr_logs/research/EDGE_BACKLOG.md``. Each :class:`EdgeSpec` carries the
operationalised edge so the deterministic :class:`EdgeCampaignRunner` can build
the exact trigger event series and dispatch the exact options structure -- no
natural-language parsing on the hot path. The Claude hypothesis agent *refines*
these specs (sharpening the mechanism + trigger) but the structured fields are
the contract the engine consumes.

Boundaries (operator, 2026-06-08): EOD / swing edges only. 0DTE / intraday /
time-of-day edges are the deferred "next frontier" (0DTE paused). TrendSpider
(``indicators/tsp/``) is excluded entirely. An edge whose trigger data is not in
the historical store is *blocked-on-data* (logged to ``discovery_inbox``), never
half-tested or cemeteried.
"""

from __future__ import annotations

import itertools
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

# agents -> sleeves is the legal downward layer edge; registry.py and _spec.py
# are import-light (no pandas at module scope), so these imports are eager.
from optionsr.sleeves._spec import UNIVERSE_POLICIES, UNIVERSE_POLICY_LIQUID_CHAIN
from optionsr.sleeves.registry import SYSTEM_DATASET_PREFIX

__all__ = [
    "BLOCKED_DATA",
    "BLOCKED_ENGINE",
    "BLOCKED_OPERATOR",
    "DEALER_FLOW",
    "EDGE_SPECS",
    "ENTRY_TIMINGS",
    "ENTRY_TIMING_SAME_CLOSE",
    "ENTRY_TIMING_T_PLUS_1",
    "RUNNABLE",
    "SYSTEM_PRIMARY",
    "VOL_PRICING",
    "EdgeSpec",
    "effective_readiness",
    "load_edge_ids",
    "seed_edge_ids",
    "spec_for",
]

# --- edge families -----------------------------------------------------------
VOL_PRICING = "vol_pricing"
DEALER_FLOW = "dealer_flow"
CONFLUENCE = "confluence"
# LOCK-034 D2 deck-system primaries (PR-SYS-CORE-042): entries whose dataset
# carries the system: prefix and whose trigger column is the registry's
# continuous system_score. The system PRs add their own backlog entries; this
# module defines only the family + the registry-resolved readiness rule.
SYSTEM_PRIMARY = "system_primary"

# --- runner readiness (drives blocked-on-data routing) -----------------------
# RUNNABLE        -> the trigger data is in the ORATS backtest lake AND a
#                    simulator (iron-condor / debit-vertical) is wired.
# BLOCKED_DATA    -> the trigger data (UW dealer-flow / GEX history, an earnings
#                    calendar) is NOT in the historical store -> discovery_inbox.
# BLOCKED_ENGINE  -> the data exists but no simulator is wired for the structure
#                    (e.g. calendars) -> discovery_inbox until the engine lands.
# BLOCKED_OPERATOR -> the seed carries OPERATOR-SETS blanks (LOCK-040 §D6.1:
#                    deltas / DTE / other numbers the operator has not yet set,
#                    named verbatim in ``blocked_detail``). A HARD static block:
#                    ``effective_readiness`` never upgrades it, registry
#                    presence notwithstanding — dispatching frozen defaults
#                    instead of the operator's numbers would charge a permanent
#                    trial on an untaught variant (D2 audit C2d). Unblocking is
#                    an ordinary PR in which the operator sets the named values
#                    and flips the readiness.
RUNNABLE = "runnable"
BLOCKED_DATA = "blocked_on_data"
BLOCKED_ENGINE = "blocked_on_engine"
BLOCKED_OPERATOR = "blocked_on_operator_numbers"

# --- entry-timing declaration (P0 fix (d), D2 audit C2d) ---------------------
# The campaign's fill-timing convention is DECLARED on the spec and rendered
# into the committed prereg verbatim. ``t+1`` is the R9-conservative default
# (an EOD-observed trigger fills next session — campaign_runner applies the
# dataset shift). ``same_close`` is the operator-ruled exception channel: a
# close-of-trigger-day fill honored EXPLICITLY by the runner (no silent remap
# in either direction). Declaring it REQUIRES the ruling citation in
# ``entry_timing_ruling`` and is FORBIDDEN on generated edges — overriding R9
# doctrine is operator territory (the monster_momo precedent: PROGRESS
# SESSION-26 addendum 29 round 2, 2026-08-06).
ENTRY_TIMING_T_PLUS_1 = "t+1"
ENTRY_TIMING_SAME_CLOSE = "same_close"
ENTRY_TIMINGS = frozenset({ENTRY_TIMING_T_PLUS_1, ENTRY_TIMING_SAME_CLOSE})

# The liquid index + sector ETFs these pre-registered backlog entries were
# chartered over. NOT the chain universe: chain membership is predicate-derived
# (LOCK-048 D2 — the lake carries full-market chains, 8,000+ names; the old
# "single names have no chains" doctrine is falsified). These pinned rosters
# are the entries' PRE-REGISTERED campaign universes — changing them re-opens
# the pre-registration, so they stay pinned until a LOCK amendment says otherwise.
_INDEX_ETFS: tuple[str, ...] = ("SPY", "QQQ", "IWM", "DIA")
_SECTOR_ETFS: tuple[str, ...] = (
    "XLB",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLU",
    "XLV",
    "XLY",
)


@dataclass(frozen=True)
class EdgeSpec:
    """One fully-operationalised edge (the operator's "operationalize template").

    ``trigger_op`` + ``trigger_threshold`` are DATA, not code comparison
    literals -- the runner builds the entry mask via an operator-dispatch table,
    so no gate/screen literal ever appears in a comparison (LOCK-027 §7 tripwire
    stays green and edge thresholds stay tunable).

    PR-GATE-GRID-045: an edge declares EITHER a single pre-registered
    ``trigger_threshold`` OR a pre-registered ``trigger_threshold_grid``
    (mutually exclusive, enforced in ``__post_init__``). A grid is the
    LOCK-030 D3 / LOCK-031 D2 / operator-decision-#2 chartered form: every
    cell counts (``n_study = len(grid)``) and cell selection is BH-FDR across
    the family inside the campaign runner -- never a hand-rolled re-run sweep.
    """

    edge_id: str
    title: str
    family: str  # VOL_PRICING | DEALER_FLOW | CONFLUENCE
    readiness: str  # RUNNABLE | BLOCKED_DATA | BLOCKED_ENGINE
    mechanism: str
    dataset: str  # ORATS lake dataset for the trigger series
    trigger_column: str  # column to threshold
    trigger_op: str  # ">" | "<" | ">=" | "<="
    trigger_threshold: float | None
    structure: str  # "iron_condor" | "debit_vertical" | "calendar"
    confirmation: str
    stops: str
    sample_target: int = 25
    universe: tuple[str, ...] = field(default_factory=lambda: _INDEX_ETFS)
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: an edge declares EITHER an
    # explicit ``universe`` OR a named ``universe_policy`` (with
    # ``universe=()``), resolved to concrete tickers by the campaign runner at
    # campaign start (as-of the discovery-window end). Mirrors
    # optionsr.sleeves._spec.SystemSpec.
    universe_policy: str | None = None
    # Optional explicit reason that overrides the generic computed one. Set it
    # when the standard structure-simulator / missing-data text would be
    # inaccurate -- e.g. a blocked-on-engine edge whose structure IS wired but
    # whose trigger is a derived/cross-dataset ratio the runner cannot compute.
    blocked_detail: str = ""
    # PR-SIM-01: optional per-edge strike-selection deltas for the structure's
    # sim. Each is the |delta| target for that leg; ``None`` lets the sim use its
    # own per-structure default (long-single ~0.30; debit verticals long 0.30 /
    # short 0.15; credit verticals short 0.30 / long 0.15). Back-compat: omitting
    # them leaves every existing edge unchanged. These are internal runner inputs
    # (Devs-Runtime lane), not a cross-group @stable_contract payload.
    long_delta: float | None = None
    short_delta: float | None = None
    # PR-SIM-DV-FIX: optional per-edge expiry-selection policy — target DTE and
    # the [low, high] eligibility band (``None`` -> the sim's own frozen
    # default; the debit-vertical default is band 18-28, target 23). Forwarded
    # on the debit_vertical and put_credit_vertical branches of
    # campaign_runner._price (PR-SIM-DV-FIX; PR-SYS-WIRES-046); the remaining
    # four PR-SIM-01 sims keep their own typed DTE defaults (extending the
    # None-defaulting convention to them is a follow-up PR).
    # SYS-CORE-042's SystemSpec defines no DTE field, so a system campaign's
    # DTE policy rides here on its seed-table entry (e.g. EDGE-13's etched
    # ~30 DTE; EDGE-15's etched 7-14 weekly band).
    target_dte: int | None = None
    target_dte_low: int | None = None
    target_dte_high: int | None = None
    # D1.3 (STAGED LOCK-027 amendment 001): the edge's PRE-REGISTERED maximum
    # holding horizon in TRADING DAYS -- target DTE plus the management-hold
    # buffer, expressed in sessions rather than calendar days. It is DATA, not a
    # fitted quantity: the campaign runner forwards it verbatim onto the
    # ``CampaignResult`` and the loop commits it to the prereg BEFORE the
    # campaign runs, so the Newey-West bandwidth ``L = 2 * h_max`` that both
    # gate legs use is declared in advance and cannot be tuned after the fact.
    # ``None`` (every curated spec today) -> ``gates.DEFAULT_H_MAX_TRADING_DAYS``,
    # and every verdict publishes which of the two it used (``h_max_declared``).
    h_max: int | None = None
    # PR-GATE-GRID-045: optional pre-registered threshold grid (the LOCK-031 D2
    # "grid sweeps would raise it [n_study]" path). Mutually exclusive with a
    # bare ``trigger_threshold``; strictly ascending so the runner's
    # most-conservative-survivor selection rule (largest threshold) is
    # well-defined. The grid is declared at prereg time (etch / seed table) --
    # the runner never invents, extends, or reorders it.
    trigger_threshold_grid: tuple[float, ...] | None = None
    # PR-GATE-GLOBAL-MULTIPLICITY: provenance flag marking an edge as a member of
    # the GENERATED family (PR-HYP-GEN-049's self-proposed edges). Default False
    # -> a curated/seed edge; today every spec is False so behaviour is unchanged
    # and byte-identical. When True, the loop deflates the gate against the
    # cumulative generated-family multiplicity (LOCK-035), not just this edge's
    # own grid. An additive optional field on an internal Devs-Runtime type (NOT
    # a cross-group @stable_contract payload), so it is backward-compatible.
    generated: bool = False
    # P0 fix (d): the declared fill-timing convention (see ENTRY_TIMINGS above).
    # Default t+1 keeps every existing spec byte-identical; same_close requires
    # the operator-ruling citation and is refused on generated edges
    # (validated in __post_init__).
    entry_timing: str = ENTRY_TIMING_T_PLUS_1
    entry_timing_ruling: str = ""

    def __post_init__(self) -> None:
        if self.universe_policy is not None:
            if self.universe_policy not in UNIVERSE_POLICIES:
                raise ValueError(
                    f"{self.edge_id}: unknown universe_policy "
                    f"{self.universe_policy!r} (allowed: {sorted(UNIVERSE_POLICIES)})"
                )
            if self.universe:
                raise ValueError(
                    f"{self.edge_id}: universe_policy and an explicit universe are "
                    "mutually exclusive (policy specs carry universe=() until the "
                    "campaign runner resolves them; "
                    "SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10)"
                )
        has_scalar = self.trigger_threshold is not None
        has_grid = self.trigger_threshold_grid is not None
        if has_scalar == has_grid:
            raise ValueError(
                f"{self.edge_id}: exactly one of trigger_threshold / "
                "trigger_threshold_grid must be set (pre-registered scalar XOR "
                "pre-registered grid; PR-GATE-GRID-045)"
            )
        if has_grid:
            grid = self.trigger_threshold_grid or ()
            if len(grid) == 0:
                raise ValueError(f"{self.edge_id}: trigger_threshold_grid must be non-empty")
            if not all(isinstance(t, int | float) and math.isfinite(t) for t in grid):
                raise ValueError(
                    f"{self.edge_id}: trigger_threshold_grid must be finite numbers, got {grid!r}"
                )
            if any(b <= a for a, b in itertools.pairwise(grid)):
                raise ValueError(
                    f"{self.edge_id}: trigger_threshold_grid must be strictly "
                    f"ascending (the pre-declared selection rule keeps the largest "
                    f"surviving threshold), got {grid!r}"
                )
            if self.trigger_op not in (">", ">="):
                raise ValueError(
                    f"{self.edge_id}: trigger_threshold_grid requires trigger_op "
                    f"'>' or '>=' (the pre-declared largest-survivor rule is "
                    f"conservative only for greater-than triggers; a "
                    f"descending-direction grid needs its own pre-declared rule "
                    f"via amendment), got {self.trigger_op!r}"
                )
        # D1.3: a DECLARED holding horizon must be a positive number of trading
        # days. Fail CLOSED on nonsense rather than silently inheriting the
        # gate's default -- the whole point of pre-registering it is that the
        # reader can see which value the campaign committed to.
        if self.h_max is not None and (not isinstance(self.h_max, int) or self.h_max < 1):
            raise ValueError(
                f"{self.edge_id}: h_max must be a positive integer number of "
                f"TRADING DAYS (target DTE plus the management-hold buffer), got "
                f"{self.h_max!r}. Omit it to accept the gate's published default."
            )
        # P0 fix (e) — D2 audit C6: the sub-parts-never-trigger doctrine as
        # MECHANISM at the type boundary. Every runner path constructs an
        # EdgeSpec, so a system-dataset edge whose trigger column is anything
        # but the ratified composition's own output refuses HERE — a named
        # confirmation sub-part can never originate a trigger outside its
        # ratified composition (LOCK-034 D2; the SystemSpec layer enforces the
        # same rule on its own path, _spec.py).
        if self.dataset.startswith(SYSTEM_DATASET_PREFIX) and self.trigger_column != (
            "system_score"
        ):
            raise ValueError(
                f"{self.edge_id}: a {SYSTEM_DATASET_PREFIX}* dataset may only trigger "
                f"on 'system_score' (the ratified composition's output); got "
                f"{self.trigger_column!r}. Confirmation sub-parts are meta-labeler "
                f"features, never standalone triggers (LOCK-034 D2)."
            )
        # P0 fix (d): fill-timing declaration validation (fail-closed).
        if self.entry_timing not in ENTRY_TIMINGS:
            raise ValueError(
                f"{self.edge_id}: unknown entry_timing {self.entry_timing!r} "
                f"(allowed: {sorted(ENTRY_TIMINGS)}); a fill convention is never "
                f"silently remapped"
            )
        if self.entry_timing == ENTRY_TIMING_SAME_CLOSE:
            if self.generated:
                raise ValueError(
                    f"{self.edge_id}: a generated edge may never declare a "
                    f"same-close fill — overriding the R9 t+1 doctrine is an "
                    f"operator ruling, not a proposal surface"
                )
            if not self.entry_timing_ruling.strip():
                raise ValueError(
                    f"{self.edge_id}: entry_timing='same_close' requires the "
                    f"operator-ruling citation in entry_timing_ruling (R9 is "
                    f"ratified doctrine; the exception must cite its ruling)"
                )

    @property
    def trigger_display(self) -> str:
        """Threshold (or grid) display text for prereg/report/prompt rendering.

        Matches the campaign artifact's trigger-string style, so the prereg
        document, the edge report, and the artifact all describe the same
        pre-registration (never ``"> None"`` for a grid spec).
        """
        if self.trigger_threshold_grid is not None:
            return f"grid{[float(t) for t in self.trigger_threshold_grid]}"
        return str(self.trigger_threshold)

    @property
    def blocked(self) -> bool:
        return self.readiness != RUNNABLE

    @property
    def blocked_reason(self) -> str:
        if not self.blocked:
            return ""
        if self.blocked_detail:
            return self.blocked_detail
        if self.readiness == BLOCKED_DATA:
            return (
                f"trigger data for {self.edge_id} ({self.family}) is not in the historical "
                f"store (UW dealer-flow / GEX / event calendar not captured): blocked-on-data"
            )
        if self.readiness == BLOCKED_ENGINE:
            return (
                f"no simulator wired for structure {self.structure!r} ({self.edge_id}): "
                f"blocked-on-engine"
            )
        if self.readiness == BLOCKED_OPERATOR:
            return (
                f"{self.edge_id} carries OPERATOR-SETS blanks the operator has not "
                f"yet set (LOCK-040 §D6.1): blocked-on-operator-numbers"
            )
        return ""


# The 12 framework edges (seed backlog). Mechanisms are one-sentence stand-ins;
# the Claude hypothesis agent sharpens them (who is on the losing side, why it
# persists, the falsifiable prediction) at prereg time per the shared edge charter.
EDGE_SPECS: dict[str, EdgeSpec] = {
    spec.edge_id: spec
    for spec in (
        EdgeSpec(
            edge_id="EDGE-01-ivfcst-revert-short",
            title="IV/Forecast mean-reversion (short premium when rich)",
            family=VOL_PRICING,
            # RUNNABLE again as of PR-EDGE-01-derived-columns: `iv_fcst_ratio` is now
            # materialised as a read-time derived column in orats_lake.load_iv
            # (summaries.iv_30d_smv ÷ ATM-50 forecast interpolated to 20 DTE), so the
            # single-raw-column runner can threshold it directly — no engine change.
            readiness=RUNNABLE,
            mechanism=(
                "When implied IV runs well above the ORATS forecast, the vol risk "
                "premium is stretched; hedgers overpay for convexity and mean reversion "
                "pays the premium seller."
            ),
            dataset="monies_forecast",
            trigger_column="iv_fcst_ratio",
            trigger_op=">",
            # ORATS canon: iv30d/orFcst20d > 1.15 = rich (sell premium); see
            # docs/architecture/data_dictionary.md. The prior 1.30 was an
            # un-calibrated placeholder — unreachable in the discovery window
            # (max iv_fcst_ratio = 1.230 across 869,736 SPY/QQQ/IWM/DIA rows),
            # so campaigns reached the gate with n_events=0. At 1.15: 12,306 raw
            # discovery hits / 53,865 raw OOS hits. See PR-EDGE-01-threshold-tune.
            trigger_threshold=1.15,
            structure="iron_condor",
            confirmation="iv_pctile_1y elevated (cores) agrees with the rich read",
            stops="STOP -200% credit; SCALE +50% credit; force-close 5 DTE",
            universe=_INDEX_ETFS,
        ),
        # Queued directly after EDGE-01 (cemeteried until 2027-05-27), ahead of
        # the generic seeds: the first LOCK-034 D2 system campaign. Position in
        # this dict is the md-fallback proposal order and is pinned equal to the
        # committed EDGE_BACKLOG.md header order by test_edge_backlog.py.
        EdgeSpec(
            edge_id="EDGE-13-squeeze-ultra-system",
            title="Squeeze-Ultra system primary (H3 position book)",
            family=SYSTEM_PRIMARY,
            readiness=RUNNABLE,
            mechanism=(
                "Volatility compression (Bollinger inside the Keltner envelope) marks "
                "positioning withdrawal; the release resolves directionally because "
                "re-leveraging by systematic vol-target and momentum flows is "
                "auto-correlated, and the 8/13/21 pullback entry buys that flow where "
                "trend-following funds re-accumulate. Full prereg: "
                "sleeves/H3/squeeze_ultra/spec.yaml (etched, hash-pinned)."
            ),
            dataset="system:squeeze_ultra",
            trigger_column="system_score",
            trigger_op=">",
            # SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12 (PR-GATE-GRID-045): the
            # etched single threshold 70 was unreachable by construction
            # (CAMP-fe4072a48b4842b5: pilot-wide max system_score 69.42 -> zero
            # triggers). Amended to the pre-declared grid spanning the score's
            # construction range, original threshold included; n_study = 5 and
            # BH-FDR family control account for the multiplicity.
            trigger_threshold=None,
            trigger_threshold_grid=(50.0, 55.0, 60.0, 65.0, 70.0),
            structure="debit_vertical",
            confirmation=(
                "the score itself composes squeeze release + EMA-stack alignment + "
                "entry-zone proximity (70 = release + full alignment exactly; 50 = "
                "half-credit on all components); options-data conditioning (S-IV) is "
                "the meta-label phase, not this trigger"
            ),
            stops=(
                "deck: 1/3 off at +1.5x ATR(14), 1/3 at +2.5x ATR(14), conditions-stop "
                "on EMA-stack break — DOCUMENTED ONLY; the v1 campaign prices the "
                "wired sim's own hold/exit semantics (spec.yaml exit_policy)"
            ),
            universe=(),
            universe_policy=UNIVERSE_POLICY_LIQUID_CHAIN,
            # Deck intent for the debit vertical: buy ~delta-40 / sell ~delta-20 at
            # ~30 DTE. LIVE since PR-SIM-DV-FIX (the etch's "future engine PR"):
            # the runner passes these through to the debit_vertical sim, so the
            # campaign prices what was pre-registered. The 25-35 eligibility band
            # around the 30-DTE target mirrors the engine's frozen +/-5 convention
            # (18-28 around 23).
            long_delta=0.40,
            short_delta=0.20,
            target_dte=30,
            target_dte_low=25,
            target_dte_high=35,
        ),
        # Queued directly after EDGE-13, ahead of the generic seeds (the
        # system-campaign priority block): the H2 RAF-full system campaign.
        # Position pinned equal to the committed EDGE_BACKLOG.md header order
        # by test_edge_backlog.py.
        EdgeSpec(
            edge_id="EDGE-14-raf-full-system",
            title="RAF-full exhaustion system primary (H2 weekly book)",
            family=SYSTEM_PRIMARY,
            readiness=RUNNABLE,
            mechanism=(
                "Sequential exhaustion patterns at oscillator extremes mark forced-flow "
                "depletion: capitulating longs and margin-driven sellers finish "
                "transacting, and with no squeeze present (volatility already expanded) "
                "the marginal seller is exhausted rather than coiling; the buy arrow "
                "times the Fisher turn at the depleted extreme and the reversion "
                "target is the 21 EMA re-accumulation zone. Full prereg: "
                "sleeves/H2/raf_full/spec.yaml (etched, hash-pinned)."
            ),
            dataset="system:raf_full",
            trigger_column="system_score",
            trigger_op=">",
            # Grid from day one (the #155/#156 lessons — never a bare
            # threshold): 50 = half-credit on all three components; 70 =
            # Ready+Aim without the arrow at an exactly-threshold oscillator
            # with no squeeze (does NOT cross ">"); the textbook deck setup
            # (fresh Ready+Aim+arrow at f3 = -2.0, no squeeze) scores 95 —
            # reachability pinned by the mandatory reachability test.
            # n_study = 5 and BH-FDR family control account for the
            # multiplicity.
            trigger_threshold=None,
            trigger_threshold_grid=(50.0, 55.0, 60.0, 65.0, 70.0),
            structure="debit_vertical",
            confirmation=(
                "the score itself composes the deck's exhaustion checklist (Ready/Aim "
                "escalation + oscillator depth + no-squeeze); options-data "
                "conditioning (S-IV) is the meta-label phase, not this trigger"
            ),
            stops=(
                "deck: half off at mean-reversion to the 21 EMA; remainder toward "
                "+1 to +2 ATR — DOCUMENTED ONLY; the v1 campaign prices the wired "
                "sim's own hold/exit semantics (spec.yaml exit_policy)"
            ),
            universe=(),
            universe_policy=UNIVERSE_POLICY_LIQUID_CHAIN,
            # Deck intent for the OTM call debit spread: buy ~delta-30 / sell
            # ~delta-10 in a 10-20 DTE band (>= 3:1 reward profile noted as
            # documentation). Forwarded to the debit_vertical sim via the
            # PR-SIM-DV-FIX (#155) configurable params; target 15 is the band
            # midpoint, mirroring the engine's +/-5 convention.
            long_delta=0.30,
            short_delta=0.10,
            target_dte=15,
            target_dte_low=10,
            target_dte_high=20,
        ),
        # Queued directly after EDGE-14: the third LOCK-034 D2 system
        # campaign (H2 weekly book). Position in this dict is the md-fallback
        # proposal order and is pinned equal to the committed EDGE_BACKLOG.md
        # header order by test_edge_backlog.py.
        EdgeSpec(
            edge_id="EDGE-15-weekly-wires-system",
            title="Weekly-Wires-L1L2 system primary (H2 weekly book)",
            family=SYSTEM_PRIMARY,
            readiness=RUNNABLE,
            mechanism=(
                "Completed-period statistical levels (L1/L2) are focal points: "
                "dip-buyers, systematic rebalancers, and market-maker inventory "
                "mean-reversion supply bounce demand at first tests, while "
                "hedgers bid short-dated put premium for protection exactly "
                "there; selling the put spread at the first test monetizes that "
                "fear premium with defined risk. Full prereg: "
                "sleeves/H2/weekly_wires/spec.yaml (etched, hash-pinned)."
            ),
            dataset="system:weekly_wires",
            trigger_column="system_score",
            trigger_op=">",
            # Grid from day one (the #155/#156 lessons baked in at etch time):
            # the pre-declared family spans the score's construction range —
            # 50 = half-credit on all three components; 70 = a perfect level
            # test (full proximity + first touch) WITHOUT the trend qualifier,
            # which sums to exactly 70 and does NOT cross ">". Reachability is
            # pinned by the components suite (a textbook deck setup scores
            # >= 86.5 > every cell); n_study = 5 and BH-FDR family control
            # account for the multiplicity.
            trigger_threshold=None,
            trigger_threshold_grid=(50.0, 55.0, 60.0, 65.0, 70.0),
            structure="put_credit_vertical",
            confirmation=(
                "the score itself composes weekly-trend qualification + "
                "level-test proximity + first-touch ordinal; options-data "
                "conditioning (S-IV) is the meta-label phase, not this trigger"
            ),
            stops=(
                "deck: GTC buyback at 80% max profit, out by Wednesday of "
                "expiry week, never hold to expiration — DOCUMENTED ONLY; the "
                "v1 campaign prices the wired sim's own hold-to-expiry "
                "intrinsic settlement (spec.yaml exit_policy)"
            ),
            universe=(),
            universe_policy=UNIVERSE_POLICY_LIQUID_CHAIN,
            # OPERATOR-RULED template (P0 fix (b), transcribed verbatim from
            # PROGRESS SESSION-26 addenda 10/11, 2026-08-02): the deck's s71
            # credit-spread template is SELL the Δ50 put / BUY the Δ30 put in
            # the deck-printed 15-30 DTE band (s124/s127); point target 21
            # CONFIRMED by the operator ("Ill confirm your proposal"). The
            # prior 0.30/0.15 @ 7-14 "deck intent" attribution was proven
            # FALSE by the 2026-08-01 deck audit; commit 53417b6 realigned the
            # etching but its claimed seed update never landed here (caught by
            # the D2 audit, C2d). The operator's "not aggressive enough" note
            # is a flagged future-variant candidate, not this seed.
            long_delta=0.30,
            short_delta=0.50,
            target_dte=21,
            target_dte_low=15,
            target_dte_high=30,
        ),
        # --- P0 fix (f) (D2 audit C2c): the remaining three encoded-system
        # --- seeds, landed BLOCKED_OPERATOR with every OPERATOR-SETS blank
        # --- named in blocked_detail. Ruled values transcribed verbatim from
        # --- the 2026-08-06 ratification sitting (PROGRESS SESSION-26
        # --- addendum 29) + SYSTEM_PREREG_DRAFTS_2026-08-06.md; NO number in
        # --- these entries is LLM-chosen (LOCK-040 §D6.1). Position continues
        # --- the system-campaign priority block; header order mirrored in
        # --- EDGE_BACKLOG.md and pinned by test_edge_backlog.py.
        EdgeSpec(
            edge_id="EDGE-16-true-momentum-system",
            title="True-Momentum (TMS Pro) system primary (H3 position book)",
            family=SYSTEM_PRIMARY,
            readiness=BLOCKED_OPERATOR,
            mechanism=(
                "Multi-factor trend/momentum alignment (MA-grid structure, "
                "leak-free weekly higher-TF momentum, thrust state, ATR side, "
                "MACD sign) marks names where systematic trend-following and "
                "re-leveraging flows are already engaged; the entry zone times "
                "the fill to a pullback into the 10/20 EMA price mean, where "
                "those flows re-accumulate, rather than chasing extension. "
                "Full prereg: sleeves/H3/true_momentum/spec.yaml (etched, "
                "hash-pinned, re-pinned 22441f93 at the 2026-08-06 sitting)."
            ),
            dataset="system:true_momentum",
            trigger_column="system_score",
            trigger_op=">=",
            # The study's OWN two band bounds as the pre-declared grid — the
            # cleanest fit to the D2 letter (etching :100-115); n_study = 2.
            trigger_threshold=None,
            trigger_threshold_grid=(75.0, 95.0),
            structure="long_call",
            confirmation=(
                "the score itself composes the deck's multi-factor alignment; "
                "options-data conditioning (S-IV) is the meta-label phase, not "
                "this trigger"
            ),
            stops=(
                "deck: setup-invalidation primary exit, ATR trailing stop "
                "(modified/10/3.1 EXP), swing/fib targets — DOCUMENTED ONLY; "
                "the v1 campaign prices the wired sim's own hold/exit "
                "semantics (spec.yaml exit_policy)"
            ),
            universe=(),
            universe_policy=UNIVERSE_POLICY_LIQUID_CHAIN,
            # Deck-pinned D70 (slide 123; etching :119-120). The ruled DTE
            # grid [45, 21] (BOTH deck-printed DTEs, addendum 29 round 3) has
            # NO seed numbers here: the grid MECHANISM is an open operator
            # decision — see blocked_detail.
            long_delta=0.70,
            blocked_detail=(
                "EDGE-16 OPERATOR-SETS blanks (SYSTEM_PREREG_DRAFTS_2026-08-06 "
                "§2): DTE mechanism for the ruled [45, 21] grid (separate "
                "preregistered cells vs an engine DTE axis — D2 audit P0-5) "
                "and the numeric DTE seed; sample_target; universe/width "
                "policy (P0-7; universe_policy=liquid_chain here is the "
                "PROPOSED default and becomes the registered policy on unblock "
                "unless changed); campaign windows. Sitting-ruled (addendum 29 "
                "round 3): events band DEFER-TO-REALIZED, DTE grid [45, 21]. "
                "Etched+pinned (22441f93, operator-ratified re-pin): grid "
                "[75, 95] (the study's own band bounds), D70 (slide 123), "
                "structure long_call. Unblock = operator sets the blanks and "
                "flips readiness by ordinary PR."
            ),
        ),
        EdgeSpec(
            edge_id="EDGE-17-monster-momo-system",
            title="Monster-MOMO BuyScan system primary (H1 swing book)",
            family=SYSTEM_PRIMARY,
            readiness=BLOCKED_OPERATOR,
            mechanism=(
                "Volume-confirmed range-expansion continuation: the daily scan "
                "fires only when price pierced the 20-day/2-sigma band within "
                "the last 5 sessions AND volume runs above its 50-day average "
                "AND the MACD histogram confirms direction — a name where "
                "directional flow is strong enough to expand the daily "
                "distribution on participation, not drift; scarcity "
                "concentrates the sample in genuine expansion regimes. Full "
                "prereg: sleeves/H1/monster_momo/spec.yaml (etched, "
                "hash-pinned, re-pinned 8df95b03 at the 2026-08-06 sitting)."
            ),
            dataset="system:monster_momo",
            trigger_column="system_score",
            trigger_op=">=",
            # RULED (addendum 29 round 2): PRIMARY = SCAN BOOLEAN ALONE — the
            # indicator function's own value, n_study = 1 (ema8_above_rising
            # stays D2 confirmation; the conjunction is a future chartered
            # variant).
            trigger_threshold=1.0,
            structure="debit_vertical",
            confirmation=(
                "ema8_above_rising and the FibPocket/reversal surface are D2 "
                "confirmation features (meta-label phase), never this trigger"
            ),
            stops=(
                "deck: reversal arrow = exit, 21-EMA trail, pause-vs-exit "
                "logic — DOCUMENTED ONLY; the v1 campaign prices the wired "
                "sim's own hold/exit semantics (spec.yaml exit_policy)"
            ),
            universe=(),
            universe_policy=UNIVERSE_POLICY_LIQUID_CHAIN,
            # RULED (addendum 29 round 2): entry = CLOSE-OF-TRIGGER-DAY,
            # honored explicitly by the campaign sim — no silent t+1 remap.
            # The R9-doctrine reconciliation (exemption with a written
            # look-ahead argument vs an amended ruling) remains an operator
            # item (D2 audit P0-5); the declaration channel makes the ruling
            # executable and prereg-visible either way.
            entry_timing=ENTRY_TIMING_SAME_CLOSE,
            entry_timing_ruling=(
                "PROGRESS SESSION-26 addendum 29 round 2 (2026-08-06): entry = "
                "CLOSE-OF-TRIGGER-DAY — the same-close fill convention must be "
                "honored explicitly by the campaign sim, no silent t+1 remap"
            ),
            blocked_detail=(
                "EDGE-17 OPERATOR-SETS blanks (SYSTEM_PREREG_DRAFTS_2026-08-06 "
                "§3): long_delta/short_delta (the deck never prints deltas — "
                "RULED deferred to the campaign prereg grid, addendum 29 round "
                "2); numeric DTE seed (the ruled deck band 'swing 2-10 trading "
                "days' is a HOLD band — the calendar-DTE translation is the "
                "operator's); sample_target; universe/width policy (the ruled "
                "band sits OUTSIDE the econ screen's viable Q1 x 21-35 DTE "
                "pocket — D2 audit C7 flags the collision; "
                "universe_policy=liquid_chain here is the PROPOSED default and "
                "becomes the registered policy on unblock unless changed); "
                "campaign windows; "
                "R9 same-close reconciliation (P0-5). Ruled already: scan-alone "
                "trigger >= 1, structure debit_vertical, close-of-trigger-day "
                "fill, events band DEFER-TO-REALIZED. Unblock = operator sets "
                "the blanks and flips readiness by ordinary PR."
            ),
        ),
        EdgeSpec(
            edge_id="EDGE-18-tenx-system",
            title="10x third-bar streak system primary (book PENDING H2-vs-H3)",
            family=SYSTEM_PRIMARY,
            readiness=BLOCKED_OPERATOR,
            mechanism=(
                "Directional-control regime change, held for three bars, "
                "confirmed by swing-structure failure: the streak starts when "
                "DI+/DI- dominance flips while ADX > 20; the trigger demands "
                "control HOLD for three consecutive bars (the operator's "
                "third-bar amendment — two bars of persistence filter one-bar "
                "head-fakes), and the most recent HOLB/LOHB swing-extreme "
                "break must already point the same way at the trigger bar. "
                "Full prereg: sleeves/H2/tenx/spec.yaml (etched, third-bar "
                "re-encode pinned 2aa8ecc3; conventions 11/12 CONFIRMED at "
                "the 2026-08-06 sitting)."
            ),
            dataset="system:tenx",
            trigger_column="system_score",
            trigger_op=">=",
            # Signed indicator function's own value; LONG side only in v1 —
            # the short side ('<= -1') is its own operator prereg (etching
            # item 4), and a descending-direction grid needs its own
            # pre-declared selection rule anyway (the XOR guard above).
            trigger_threshold=1.0,
            structure="long_call",
            confirmation=(
                "conviction dots / yellow-state / adx / bars_since_holb_arrow "
                "are D2 confirmation features (meta-label phase), never this "
                "trigger"
            ),
            stops=(
                "deck: first color change = exit, 14-ATR initial stop, 89/55 "
                "EMA ladder, 2-day time stop, no earnings holds — DOCUMENTED "
                "ONLY; the v1 campaign prices the wired sim's own hold/exit "
                "semantics (spec.yaml exit_policy) — the ~17x taught-vs-simmed "
                "hold divergence is the D2 audit's C1 severity leader"
            ),
            universe=(),
            universe_policy=UNIVERSE_POLICY_LIQUID_CHAIN,
            blocked_detail=(
                "EDGE-18 OPERATOR-SETS blanks (SYSTEM_PREREG_DRAFTS_2026-08-06 "
                "§4): book H2-vs-H3 (etching item 6 — moves the annualization "
                "frame and DTE seed logic); roster formalization (LOCK-034 "
                "decision record, operator-only); long_delta (deck says 'near "
                "delta 70' — the etching seed section PROPOSES 0.70, operator "
                "confirms); DTE (the deck pins DTE by the expected-move rule, "
                "not a number); events band (etched [20,80] is an explicit "
                "placeholder); sample_target; universe/width policy "
                "(universe_policy=liquid_chain here is the PROPOSED default "
                "and becomes the registered policy on unblock unless "
                "changed); campaign windows. Unblock = operator sets the "
                "blanks and flips readiness by ordinary PR."
            ),
        ),
        EdgeSpec(
            edge_id="EDGE-02-ivpctile-extreme-short",
            title="iv_pctile_1y > 95 short-vol",
            family=VOL_PRICING,
            readiness=RUNNABLE,
            mechanism=(
                "At a 1-year IV percentile extreme, realized vol rarely keeps pace with "
                "the priced level; structural demand for crash protection overprices "
                "options and the premium seller harvests the gap."
            ),
            dataset="cores",
            trigger_column="iv_pctile_1y",
            trigger_op=">",
            trigger_threshold=95.0,
            structure="iron_condor",
            confirmation="term structure not inverted (no imminent event spike)",
            stops="STOP -200% credit; SCALE +50% credit; force-close 5 DTE",
            universe=_INDEX_ETFS + _SECTOR_ETFS,
        ),
        EdgeSpec(
            edge_id="EDGE-03-termstructure-calendar",
            title="Term-structure inversion → calendar (iv30 > iv60)",
            family=VOL_PRICING,
            readiness=BLOCKED_ENGINE,
            mechanism=(
                "Front-month IV above back-month IV signals event/stress demand that "
                "decays; a calendar is long the cheap back, short the rich front."
            ),
            dataset="summaries",
            trigger_column="iv_30d_smv",
            trigger_op=">",
            trigger_threshold=0.0,  # ratio vs iv_60d_smv; calendar engine not wired
            structure="calendar",
            confirmation="iv_pctile_1y not at a floor",
            stops="STOP -50% debit; force-close at front expiry",
        ),
        EdgeSpec(
            edge_id="EDGE-04-skew-credit-spread",
            title="Skew steepening vs positioning (credit spread)",
            family=VOL_PRICING,
            readiness=RUNNABLE,
            mechanism=(
                "When 30-day skew steepens beyond its norm, downside puts are bid by "
                "mandate-constrained hedgers; selling the rich wing harvests the skew "
                "premium when the feared move does not arrive."
            ),
            dataset="cores",
            trigger_column="skew_30d",
            trigger_op=">",
            trigger_threshold=1.10,
            structure="iron_condor",
            confirmation="iv_pctile_1y mid-to-high (skew is not a crash already underway)",
            stops="STOP -200% credit; SCALE +50% credit; force-close 5 DTE",
            universe=_INDEX_ETFS + _SECTOR_ETFS,
        ),
        EdgeSpec(
            edge_id="EDGE-05-netgamma-flip",
            title="Net-gamma regime flip -> vol expansion",
            family=DEALER_FLOW,
            readiness=BLOCKED_DATA,
            mechanism=(
                "When dealer net gamma flips negative, hedging amplifies moves; the "
                "regime shift precedes a vol expansion long options capture."
            ),
            dataset="uw_gex",
            trigger_column="gex_sign",
            trigger_op="<",
            trigger_threshold=0.0,
            structure="debit_vertical",
            confirmation="flip_strike breached intraday",
            stops="STOP -50% debit; SCALE +55% debit; force-close 5 DTE",
        ),
        EdgeSpec(
            edge_id="EDGE-06-putwall-hold",
            title="Put-wall hold (premium sell into support)",
            family=DEALER_FLOW,
            readiness=BLOCKED_DATA,
            mechanism=(
                "A large put-wall is a dealer long-gamma shelf; price tends to hold "
                "above it, so selling put premium into the wall harvests the shelf."
            ),
            dataset="uw_gex",
            trigger_column="net_gex",
            trigger_op=">",
            trigger_threshold=0.0,
            # PR-SIM-01: was iron_condor; the real mechanic is selling PUT premium
            # into the dealer put-wall shelf (a bull put credit spread), not a
            # delta-neutral condor. Still blocked_on_data until uw_gex history lands.
            structure="put_credit_vertical",
            confirmation="repeated hits at the wall without break",
            stops="STOP -200% credit; force-close 5 DTE",
        ),
        EdgeSpec(
            edge_id="EDGE-07-callwall-break",
            title="Call-wall break (gamma squeeze)",
            family=DEALER_FLOW,
            readiness=BLOCKED_DATA,
            mechanism=(
                "Through a large call-wall, dealers chase delta and amplify the move; "
                "a long-call structure rides the squeeze."
            ),
            dataset="uw_gex",
            trigger_column="net_gex",
            trigger_op="<",
            trigger_threshold=0.0,
            structure="debit_vertical",
            confirmation="break confirmed on close above the wall",
            stops="STOP -50% debit; SCALE +55% debit; force-close 5 DTE",
        ),
        EdgeSpec(
            edge_id="EDGE-08-charm-direction",
            title="Charm-imbalance direction",
            family=DEALER_FLOW,
            readiness=BLOCKED_DATA,
            mechanism=(
                "Into expiry, charm (delta decay) forces directional dealer hedging "
                "whose sign is predictable from positioning."
            ),
            dataset="uw_gex",
            trigger_column="net_gex",
            trigger_op=">",
            trigger_threshold=0.0,
            # PR-SIM-01: was debit_vertical (a call debit spread); the charm-into-
            # expiry hedging this edge fades is a directional DOWNSIDE bet, so a put
            # debit (bear put) spread expresses it. Still blocked_on_data (uw_gex).
            structure="put_debit_vertical",
            confirmation="OPEX-week timing",
            stops="STOP -50% debit; force-close at expiry",
        ),
        EdgeSpec(
            edge_id="EDGE-09-triple-cheap-long",
            title="Triple-cheap long premium (vol at a floor)",
            family=CONFLUENCE,
            readiness=RUNNABLE,
            mechanism=(
                "When IV sits at a 1-year floor, optionality is underpriced relative to "
                "the realized-vol distribution; a debit vertical is cheap convexity into "
                "a likely vol expansion."
            ),
            dataset="cores",
            trigger_column="iv_pctile_1y",
            trigger_op="<",
            trigger_threshold=10.0,
            structure="debit_vertical",
            confirmation="forecast IV above implied (cheap vs ORATS forecast)",
            stops="STOP -50% debit; SCALE +55% debit; force-close 5 DTE",
            universe=_INDEX_ETFS,
        ),
        EdgeSpec(
            edge_id="EDGE-10-triple-rich-ic",
            title="Triple-rich iron condor (vol stacked rich)",
            family=CONFLUENCE,
            readiness=RUNNABLE,
            mechanism=(
                "When IV percentile, VRP, and skew all read rich together, the premium "
                "is stacked against the buyer; an iron condor harvests the multi-signal "
                "richness with defined risk."
            ),
            dataset="cores",
            trigger_column="iv_pctile_1y",
            trigger_op=">",
            trigger_threshold=90.0,
            structure="iron_condor",
            confirmation="skew_30d steep AND iv30 > forecast",
            stops="STOP -200% credit; SCALE +50% credit; force-close 5 DTE",
            universe=_INDEX_ETFS + _SECTOR_ETFS,
        ),
        EdgeSpec(
            edge_id="EDGE-11-postevent-shortvol",
            title="Post-event short-vol carry",
            family=CONFLUENCE,
            readiness=BLOCKED_DATA,
            mechanism=(
                "After a scheduled event, implied vol stays elevated while realized "
                "collapses; selling the post-event premium harvests the crush."
            ),
            dataset="event_calendar",
            trigger_column="days_since_event",
            trigger_op="<",
            trigger_threshold=2.0,
            structure="iron_condor",
            confirmation="iv_pctile_1y still elevated post-event",
            stops="STOP -200% credit; force-close 5 DTE",
        ),
        EdgeSpec(
            edge_id="EDGE-12-repeated-hits-gex",
            title="Repeated-hits-at-wall + GEX confluence",
            family=DEALER_FLOW,
            readiness=BLOCKED_DATA,
            mechanism=(
                "Repeated tests of a GEX wall without a break mark a dealer shelf; "
                "fading the test into the wall harvests the hold."
            ),
            dataset="uw_gex",
            trigger_column="net_gex",
            trigger_op=">",
            trigger_threshold=0.0,
            structure="iron_condor",
            confirmation="≥3 hits at the wall in the lookback",
            stops="STOP -200% credit; force-close 5 DTE",
        ),
    )
}


def seed_edge_ids() -> list[str]:
    """The canonical seed-backlog edge ids, in proposal order."""
    return list(EDGE_SPECS.keys())


def spec_for(edge_id: str) -> EdgeSpec | None:
    """The structured :class:`EdgeSpec` for an edge id, or ``None`` if unknown."""
    return EDGE_SPECS.get(edge_id)


def effective_readiness(spec: EdgeSpec) -> str:
    """The runtime readiness of a spec; the registry is the truth for systems.

    Non-system specs return ``spec.readiness`` unchanged — the regression-
    pinned lake behavior. A ``system:`` dataset (PR-SYS-CORE-042) is RUNNABLE
    only while its system id is registered in
    ``optionsr.sleeves.registry.SYSTEM_SCORES``; anything else — an unknown
    id, a blank id, a registry fault — resolves ``blocked_on_engine``.
    Fail-safe by construction: never a crash, never a fabricated test, and a
    stale static ``readiness`` on a system entry can neither run an
    unregistered system nor block a registered one — with ONE deliberate
    exception (P0 fix (f), D2 audit C2c): ``BLOCKED_OPERATOR`` is a HARD
    static block. A seed carrying OPERATOR-SETS blanks stays blocked no
    matter what the registry says: registration proves the score computes,
    not that the operator has set the numbers (LOCK-040 §D6.1), and
    dispatching frozen defaults in their place would charge a permanent
    trial on an untaught variant.
    """
    if spec.readiness == BLOCKED_OPERATOR:
        return BLOCKED_OPERATOR
    if not spec.dataset.startswith(SYSTEM_DATASET_PREFIX):
        return spec.readiness
    try:
        from optionsr.sleeves import registry

        system_id = registry.system_id_for(spec.dataset)
        if system_id is not None and system_id in registry.SYSTEM_SCORES:
            return RUNNABLE
    except Exception:  # registry fault -> conservative block, never a crash
        pass
    return BLOCKED_ENGINE


_HEADER_RE = re.compile(r"^#{2,3}\s+(EDGE-\d{2}-[a-z0-9-]+)\b", re.IGNORECASE)


def load_edge_ids(path: Path | str, *, fallback: Sequence[str] | None = None) -> list[str]:
    """Parse the ``EDGE-NN-...`` ids from the EDGE_BACKLOG.md headers.

    The markdown doc is the operator-facing source of truth; this extracts the
    machine list the loop passes as ``backlog``. Falls back to the in-code
    :func:`seed_edge_ids` (or an explicit ``fallback``) when the file is absent
    or carries no recognisable headers, so the loop is never left with an empty
    backlog.
    """
    p = Path(path)
    ids: list[str] = []
    if p.is_file():
        for raw in p.read_text(encoding="utf-8").splitlines():
            m = _HEADER_RE.match(raw.strip())
            if m:
                ids.append(m.group(1))
    if ids:
        # De-duplicate, preserve first-seen order.
        seen: set[str] = set()
        ordered = [e for e in ids if not (e in seen or seen.add(e))]
        return ordered
    return list(fallback) if fallback is not None else seed_edge_ids()
