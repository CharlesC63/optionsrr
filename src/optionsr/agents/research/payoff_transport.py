"""R5 — payoff-transport validation campaign (REPORT-ONLY, config-gated).

R5 answers one Board-visible question: *does a delta-hedged idiosyncratic-vol
edge survive the payoff transport when it is re-expressed as a defined-risk
options structure priced at REAL crossed-spread fills?*

It is a PRE-REGISTERED, ONE-family campaign anchored on
``underlying_features.idio_vol_21d`` (Cao & Han 2013; the bars-derived local
feature, ``optionsr.ingest.massive_bars.underlying_features``, readable via the
local ORATS lake since it is in ``orats_lake.DATASETS``). It has three legs:

1. :func:`delta_hedged_baseline` — a mid-quote, ZERO-COST, held-to-expiry
   static-delta-hedged ATM straddle return computed from the trigger events
   (the academic, before-cost number). This is a reference CONTROL that consumes
   NO standalone alpha trial. It is a STATIC-at-entry hedge held to expiry, so it
   reproduces the SIGN of the Cao-Han delta-hedged idio-vol result, NOT its
   daily-rebalanced Sharpe>2 MAGNITUDE — the emitted report banners this so the
   baseline is never read as a literal replication or as tradeable.

2. The defined-risk transport at real fills — the identical signal run through
   :class:`~optionsr.agents.research.campaign_runner.EdgeCampaignRunner` as a
   crossed-spread defined-risk structure (default ``iron_condor``). This is the
   single alpha trial.

3. Spread-stress re-price of the transport panel at 1.0/0.75/0.50 of its modeled
   execution cost, via the merged
   :mod:`~optionsr.agents.research.spread_stress` harness reused UNCHANGED.

Boundary (BINDING). This module NEVER touches ``gates.py``, never changes the
four-metric ship-rule verdict (AUC>=0.55 / path-IC>=0.04 / DSR>0.95 /
Sharpe>1.0), and never promotes / arms / buries anything. It reuses
``spread_stress`` (which only READS the gate's metric *definitions* via
``stage_b_gate``) and reads its survival-descriptor cutoffs from
``config/payoff_transport.yaml`` (methodology DATA, mirroring
``config/generated_multiplicity.yaml`` — never a gate constant, never in
``gates.py``). :func:`survival_descriptor` returns inert report text; with the
config default ``binding: false`` nothing consumes it into any gate, Board,
cemetery, or registry path.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from optionsr.agents.research.campaign_runner import _next_weekday
from optionsr.agents.research.spread_stress import (
    DEFAULT_SPREAD_MULTS,
    SpreadStressSummary,
    cost_basis_for,
    panel_pricer,
    quoted_legs_for,
    run_spread_stress,
)
from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE
from optionsr.lib.afml.gates import stage_b_gate
from optionsr.sleeves._common.sim_helpers import (
    CONTRACT_MULTIPLIER,
    CostModel,
    OptionSimSkip,
    _require_quote,
    load_entry_chain,
    pick_call_by_delta,
    settle_underlying_close,
)

__all__ = [
    "BaselineSummary",
    "PayoffTransportSpec",
    "TransportReport",
    "TransportRow",
    "delta_hedged_baseline",
    "load_payoff_transport_config",
    "render_transport_markdown",
    "run_payoff_transport",
    "survival_descriptor",
]

# The R5 transport spread-stress ladder (tighter fills only; the harness's own
# default is reused so the ladder never drifts from the merged module).
TRANSPORT_SPREAD_MULTS: tuple[float, ...] = tuple(DEFAULT_SPREAD_MULTS)

# Descriptor labels — REPORT-ONLY, non-binding.
SURVIVES = "SURVIVES"
ATTENUATED = "ATTENUATED"
DOES_NOT_TRANSPORT = "DOES_NOT_TRANSPORT"
# An empty (or, once a positive floor is pre-registered, an under-populated)
# panel is a DATA FACT, not a negative result. LOCK-035 am-003 §3.
INCONCLUSIVE = "INCONCLUSIVE"


# --------------------------------------------------------------------------- #
# Config (methodology DATA — never a gate constant)
# --------------------------------------------------------------------------- #
def load_payoff_transport_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load ``config/payoff_transport.yaml`` (methodology DATA). ``None`` -> the
    repo default. Missing file -> the conservative report-only defaults so the
    feature is inert rather than crashing."""
    if path is None:
        path = Path(__file__).resolve().parents[4] / "config" / "payoff_transport.yaml"
    p = Path(path)
    if not p.is_file():
        return {
            "schema_version": 1,
            "report_only": True,
            "binding": False,
            "baseline": {
                "atm_straddle_delta": 0.50,
                "hold_to_expiry": True,
                "target_dte": 30,
                "target_dte_low": 18,
                "target_dte_high": 45,
            },
            "transport": {"structure": "iron_condor"},
            "survival": {"attenuation_sharpe_ratio": 0.5},
        }
    with p.open() as fh:
        return dict(yaml.safe_load(fh) or {})


# --------------------------------------------------------------------------- #
# Spec + report dataclasses
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class PayoffTransportSpec:
    """The pre-registered R5 family (ONE family, ONE alpha trial).

    ``dataset``/``trigger_column``/``trigger_op``/``trigger_threshold`` anchor the
    idio-vol family; ``structure`` is the single defined-risk transport alpha
    trial; the ``baseline_*`` fields parametrise the CONTROL straddle.
    """

    edge_id: str
    dataset: str = "underlying_features"
    trigger_column: str = "idio_vol_21d"
    trigger_op: str = ">"
    trigger_threshold: float = 0.0
    # NO DEFAULT UNIVERSE. This used to be ("SPY",) — and SPY is FACTOR_TICKER
    # (ingest/massive_bars/underlying_features.py:191) whose idio_vol_21d is
    # pinned to 0.0 by a structural tripwire, so the default could never trigger
    # and produced a vacuous DOES_NOT_TRANSPORT. LOCK-035 am-003 §4.1.
    universe: tuple[str, ...] = ()
    universe_policy: str | None = None
    # transport (the alpha trial). Execution costs come from the sims' shared
    # CostModel (config/costs.yaml) — never a spec field.
    structure: str = "iron_condor"
    # baseline (the control)
    baseline_atm_delta: float = 0.50
    baseline_target_dte: int = 30
    baseline_target_dte_low: int = 18
    baseline_target_dte_high: int = 45

    def __post_init__(self) -> None:
        """Fail LOUD on a spec that can price nothing (LOCK-035 am-003 §4.1).

        An empty ``universe`` with no ``universe_policy`` resolves to an empty
        panel, which the descriptor used to report as DOES_NOT_TRANSPORT — a
        confident negative on zero evidence. Read-only validation, so it is safe
        on a frozen dataclass.
        """
        if not self.universe and not self.universe_policy:
            raise ValueError(
                "PayoffTransportSpec requires a non-empty `universe` or a "
                "`universe_policy`: an empty universe prices no events and "
                "cannot support a transport claim in either direction."
            )

    @classmethod
    def from_config(
        cls,
        edge_id: str,
        cfg: Mapping[str, Any],
        *,
        trigger_threshold: float,
        universe: tuple[str, ...] = (),
        universe_policy: str | None = None,
    ) -> PayoffTransportSpec:
        base = dict(cfg.get("baseline", {}))
        trans = dict(cfg.get("transport", {}))
        return cls(
            edge_id=edge_id,
            trigger_threshold=float(trigger_threshold),
            universe=universe,
            universe_policy=universe_policy,
            structure=str(trans.get("structure", "iron_condor")),
            baseline_atm_delta=float(base.get("atm_straddle_delta", 0.50)),
            baseline_target_dte=int(base.get("target_dte", 30)),
            baseline_target_dte_low=int(base.get("target_dte_low", 18)),
            baseline_target_dte_high=int(base.get("target_dte_high", 45)),
        )

    def hypothesis_params(self) -> dict[str, Any]:
        """Params dict for a :class:`Hypothesis` the runner resolves into an
        EdgeSpec (the ``_resolve_spec`` params path). VOL_PRICING family (NOT
        dealer-flow) + RUNNABLE readiness so the idio-vol edge is runnable."""
        params: dict[str, Any] = {
            "title": f"R5 payoff transport — {self.trigger_column}",
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": self.dataset,
            "trigger_column": self.trigger_column,
            "trigger_op": self.trigger_op,
            "trigger_threshold": self.trigger_threshold,
            "structure": self.structure,
        }
        if self.universe_policy:
            params["universe_policy"] = self.universe_policy
        else:
            params["universe"] = list(self.universe)
        return params

    def anchor_label(self) -> str:
        return f"{self.dataset}.{self.trigger_column} {self.trigger_op} {self.trigger_threshold:g}"


@dataclass(frozen=True)
class BaselineSummary:
    """The delta-hedged idio-vol CONTROL. Mid-quote, ZERO transaction cost,
    static-at-entry hedge to expiry — reproduces the SIGN, not the daily-hedged
    Sharpe>2 magnitude. NOT tradeable; report-only reference."""

    n_events: int
    mean_return: float
    net_sharpe: float
    dsr: float
    zero_cost: bool = True
    static_to_expiry: bool = True


@dataclass(frozen=True)
class TransportRow:
    """One re-priced row of the defined-risk transport sensitivity table."""

    spread_mult: float
    n_events: int
    mean_net_pnl: float
    net_sharpe: float
    dsr: float


@dataclass(frozen=True)
class TransportReport:
    """Board-visible R5 transport verdict. Report-only; changes no gate."""

    anchor: str
    structure: str
    cost_basis: str
    n_study: int
    baseline: BaselineSummary
    transport_rows: tuple[TransportRow, ...]
    binding: bool = False

    def full_cost_row(self) -> TransportRow | None:
        """The conservative full-cost (1.0x) transport row the ship gate would
        evaluate (the harness always gates the 1.0x net); ``None`` if absent."""
        for row in self.transport_rows:
            if abs(row.spread_mult - 1.0) < 1e-12:
                return row
        return None


# --------------------------------------------------------------------------- #
# Leg 1 — delta-hedged baseline (the academic CONTROL)
# --------------------------------------------------------------------------- #
def _one_delta_hedged_gain(
    ticker: str,
    entry_date: dt.date,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    *,
    atm_delta: float,
    target_dte: int,
    low: int,
    high: int,
    quote_filter: Any | None,
) -> float:
    """Cao-Han static delta-hedged gain for ONE ATM straddle entry, at MID, with
    ZERO transaction cost. Raises :class:`OptionSimSkip` on any missing chain /
    quote / settlement (the R-8 exclusion convention — the event is dropped, not
    stale-marked)."""
    exp_chain, expiry, _dte = load_entry_chain(
        chain_loader,
        ticker=ticker,
        trade_date=entry_date,
        low=low,
        high=high,
        target=target_dte,
        quote_filter=quote_filter,
    )
    atm = pick_call_by_delta(exp_chain, target_delta=atm_delta)
    call_mid = (
        _require_quote(atm, "callBidPrice", "atm_call")
        + _require_quote(atm, "callAskPrice", "atm_call")
    ) / 2.0
    put_mid = (
        _require_quote(atm, "putBidPrice", "atm_put")
        + _require_quote(atm, "putAskPrice", "atm_put")
    ) / 2.0
    straddle_mid = call_mid + put_mid
    strike = float(atm["strike"])
    call_delta = float(atm["delta"])
    # ORATS ``delta`` is the CALL delta; put delta = call_delta - 1. The straddle
    # net entry delta is (near) zero at ATM, so the static hedge is smallest.
    net_delta = call_delta + (call_delta - 1.0)

    spot_entry = settle_underlying_close(underlying_loader, ticker, entry_date)
    spot_expiry = settle_underlying_close(underlying_loader, ticker, expiry.date())
    # Straddle intrinsic at expiry = |S_T - K| (max(S_T-K,0) call + max(K-S_T,0) put).
    intrinsic = max(spot_expiry - strike, 0.0) + max(strike - spot_expiry, 0.0)

    # Cao-Han static-delta-hedged gain (per share), at MID, NO transaction cost:
    #   [ intrinsic - straddle_mid ] - net_delta * (S_T - S_0)
    gain_per_share = (intrinsic - straddle_mid) - net_delta * (spot_expiry - spot_entry)
    return gain_per_share * CONTRACT_MULTIPLIER


def delta_hedged_baseline(
    events: pd.DataFrame,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    *,
    atm_delta: float = 0.50,
    target_dte: int = 30,
    target_dte_low: int = 18,
    target_dte_high: int = 45,
    entry_shift: int = 1,
    quote_filter: Any | None = None,
) -> tuple[list[float], list[dt.datetime]]:
    """Delta-hedged ATM-straddle CONTROL over ``events`` (columns ``ticker`` +
    ``trade_date`` = SIGNAL date). Returns ``(gains, event_times)``.

    R9 t+1 entry: an EOD-derived signal at day-t close ENTERS at t+1 (``entry_shift``
    weekdays forward), the SAME shift the runner applies (``campaign_runner``
    ``_price``). ``event_times`` are keyed on the SIGNAL date (like the runner's
    series) so DSR annualization matches. Missing chain / quote / settlement is
    the R-8 :class:`OptionSimSkip` -> the event is EXCLUDED, never stale-marked.
    """
    gains: list[float] = []
    times: list[dt.datetime] = []
    if events is None or len(events) == 0:
        return gains, times
    for _i, ev in events.iterrows():
        ticker = str(ev["ticker"]).upper()
        signal_date = pd.Timestamp(ev["trade_date"]).date()
        entry_date = _next_weekday(signal_date, entry_shift) if entry_shift else signal_date
        try:
            gain = _one_delta_hedged_gain(
                ticker,
                entry_date,
                chain_loader,
                underlying_loader,
                atm_delta=atm_delta,
                target_dte=target_dte,
                low=target_dte_low,
                high=target_dte_high,
                quote_filter=quote_filter,
            )
        except OptionSimSkip:
            continue
        gains.append(float(gain))
        times.append(
            dt.datetime(signal_date.year, signal_date.month, signal_date.day, tzinfo=dt.UTC)
        )
    return gains, times


def _summarize_baseline(gains: Sequence[float], times: Sequence[dt.datetime]) -> BaselineSummary:
    """Gate-faithful baseline metrics via :func:`stage_b_gate` (definitions only —
    NO verdict, NO ship-rule threshold applied)."""
    arr = np.asarray(list(gains), dtype=float)
    if arr.size == 0:
        return BaselineSummary(n_events=0, mean_return=0.0, net_sharpe=0.0, dsr=0.0)
    res = stage_b_gate(
        net_pnls=arr,
        edges=np.zeros(arr.size, dtype=float),
        event_times=list(times) if times else None,
        n_study=1,
    )
    return BaselineSummary(
        n_events=res.n_events,
        mean_return=res.mean_pnl,
        net_sharpe=res.net_sharpe,
        dsr=res.dsr,
    )


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def run_payoff_transport(
    spec: PayoffTransportSpec,
    runner: Any,
    *,
    hypothesis: Any,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cfg: Mapping[str, Any],
    discovery_window: tuple[dt.date, dt.date] | None = None,
    cost_model: Any | None = None,
) -> TransportReport:
    """Orchestrate R5: price the transport discovery panel (the additive
    ``runner.price_discovery_panel`` seam), run the delta-hedged CONTROL on the
    IDENTICAL surviving event frame, spread-stress the transport panel at
    1.0/0.75/0.50, and assemble a :class:`TransportReport`.

    Report-only: nothing here reads a gate constant, applies a ship-rule threshold,
    or emits a verdict. The transport metrics come from ``spread_stress``
    (gate-definitions only)."""
    panel, _skips = runner.price_discovery_panel(hypothesis, discovery_window)

    # Leg 1 — delta-hedged CONTROL on the SAME surviving events (byte-identical
    # ticker/date frame as the priced transport panel).
    if panel is not None and len(panel) > 0:
        events = panel[["ticker", "trade_date"]].copy()
    else:
        events = pd.DataFrame(columns=["ticker", "trade_date"])
    gains, base_times = delta_hedged_baseline(
        events,
        chain_loader,
        underlying_loader,
        atm_delta=spec.baseline_atm_delta,
        target_dte=spec.baseline_target_dte,
        target_dte_low=spec.baseline_target_dte_low,
        target_dte_high=spec.baseline_target_dte_high,
    )
    baseline = _summarize_baseline(gains, base_times)

    # Leg 3 — spread-stress the transport panel (harness reused UNCHANGED).
    # Every wired structure charges the shared per-leg CostModel schedule, so
    # the basis is per_leg_half_spread with the structure's quoted-leg count
    # (iron_condor crosses FOUR entry legs). ``cost_model`` None -> the
    # ratified config/costs.yaml, the same default the sims resolve.
    basis = cost_basis_for(spec.structure)
    n_legs = quoted_legs_for(spec.structure)
    summary = _spread_stress_transport(
        panel,
        structure=spec.structure,
        cost_basis=basis,
        n_legs=n_legs,
        cost_model=cost_model if cost_model is not None else CostModel.from_yaml(),
    )
    rows = tuple(
        TransportRow(
            spread_mult=r.spread_mult,
            n_events=r.n_events,
            mean_net_pnl=r.mean_net_pnl,
            net_sharpe=r.net_sharpe,
            dsr=r.dsr,
        )
        for r in summary.rows
    )

    return TransportReport(
        anchor=spec.anchor_label(),
        structure=spec.structure,
        cost_basis=basis,
        n_study=1,
        baseline=baseline,
        transport_rows=rows,
        binding=bool(cfg.get("binding", False)),
    )


def _spread_stress_transport(
    panel: pd.DataFrame,
    *,
    structure: str,
    cost_basis: str,
    n_legs: int,
    cost_model: Any | None,
) -> SpreadStressSummary:
    """Build the ``panel_pricer`` seam and run the harness at the R5 ladder.
    Empty panel -> an empty summary (callers splice unconditionally)."""
    if panel is None or len(panel) == 0:
        return SpreadStressSummary(
            rows=(), structure=structure, n_legs=n_legs, n_study=1, cost_basis=cost_basis
        )
    pricer = panel_pricer(
        panel,
        structure=structure,
        cost_model=cost_model,
        cost_basis=cost_basis,
        n_legs=n_legs,
    )
    return run_spread_stress(
        pricer,
        structure=structure,
        n_legs=n_legs,
        n_study=1,
        cost_basis=cost_basis,
        spread_mults=TRANSPORT_SPREAD_MULTS,
    )


# --------------------------------------------------------------------------- #
# Survival descriptor (NON-BINDING report text)
# --------------------------------------------------------------------------- #
def survival_descriptor(report: TransportReport, cfg: Mapping[str, Any]) -> str:
    """NON-BINDING label {SURVIVES | ATTENUATED | DOES_NOT_TRANSPORT |
    INCONCLUSIVE} from sign-preservation + net-mean-PnL at full cost.

    Read from ``config/payoff_transport.yaml``
    (``survival.attenuation_sharpe_ratio``, ``survival.min_events``), NEVER a
    gate constant. Inert report text: with the config default ``binding: false``
    nothing consumes it into a gate/Board/registry/cemetery path. Rule: no
    full-cost row, or zero events on either leg (or fewer than the
    pre-registered ``min_events``) -> INCONCLUSIVE, because an empty panel is a
    DATA fact and not a negative result (LOCK-035 am-003 §3); full-cost
    transport sign flips (or is <= 0 against a nonzero baseline) ->
    DOES_NOT_TRANSPORT; sign preserved but net-Sharpe collapses below
    ``attenuation_sharpe_ratio * |baseline Sharpe|`` -> ATTENUATED; else
    SURVIVES."""
    survival = dict(cfg.get("survival", {}))
    ratio_thresh = float(survival.get("attenuation_sharpe_ratio", 0.5))
    # 0 == the structural rule only (empty panel). Any POSITIVE floor is a
    # pre-registration decision and lives in the YAML, never here.
    min_events = int(survival.get("min_events", 0))
    row = report.full_cost_row()
    if row is None or row.n_events == 0 or report.baseline.n_events == 0:
        return INCONCLUSIVE
    if row.n_events < min_events or report.baseline.n_events < min_events:
        return INCONCLUSIVE
    base_mean = report.baseline.mean_return
    base_sharpe = report.baseline.net_sharpe
    t_mean = row.mean_net_pnl
    t_sharpe = row.net_sharpe

    base_sign = 0 if base_mean == 0 else (1 if base_mean > 0 else -1)
    t_sign = 0 if t_mean == 0 else (1 if t_mean > 0 else -1)
    if base_sign == 0 or t_sign == 0 or t_sign != base_sign:
        return DOES_NOT_TRANSPORT
    # Sign preserved. Attenuated if the transport net-Sharpe has collapsed
    # relative to the (zero-cost) baseline.
    if base_sharpe and abs(t_sharpe) < ratio_thresh * abs(base_sharpe):
        return ATTENUATED
    return SURVIVES


# --------------------------------------------------------------------------- #
# Board-visible markdown
# --------------------------------------------------------------------------- #
def _fmt(x: float, places: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x:.{places}f}"


def render_transport_markdown(
    report: TransportReport, cfg: Mapping[str, Any] | None = None
) -> list[str]:
    """Board-visible R5 transport table.

    An EMPTY report renders an explicit INCONCLUSIVE banner rather than ``[]``,
    so a run that priced nothing is VISIBLE in the Board packet instead of
    silently absent (LOCK-035 am-003 §3). Callers that have no report at all
    still splice unconditionally — they pass ``None`` upstream and never reach
    here (``memo/composer.py`` ``_transport_section``)."""
    if not report.transport_rows and report.baseline.n_events == 0:
        return [
            "### 5.8 Payoff transport (R5, report-only)",
            "",
            f"**Anchor:** `{report.anchor}`  ·  **Transport structure:** "
            f"`{report.structure}` ({report.cost_basis})",
            "",
            f"**Survival descriptor (REPORT-ONLY, NON-BINDING): `{INCONCLUSIVE}`**",
            "",
            "The transport panel is EMPTY — no trigger event was priced. This is "
            "a DATA fact, not a negative result: NO transport claim is made in "
            "either direction (LOCK-035 am-003 §3).",
        ]
    descriptor = survival_descriptor(report, cfg or {})
    lines = [
        "### 5.8 Payoff transport (R5, report-only)",
        "",
        f"**Anchor:** `{report.anchor}`  ·  **Transport structure:** "
        f"`{report.structure}` ({report.cost_basis})",
        "",
        "**Delta-hedged baseline (CONTROL — academic before-cost number):**",
        "",
        "| n_events | mean_return | net_sharpe | dsr |",
        "| --- | --- | --- | --- |",
        f"| {report.baseline.n_events} | {_fmt(report.baseline.mean_return)} | "
        f"{_fmt(report.baseline.net_sharpe, 3)} | {_fmt(report.baseline.dsr, 4)} |",
        "",
        "**Defined-risk transport at real fills (spread-stress ladder):**",
        "",
        "| spread_mult | n_events | mean_net_pnl | net_sharpe | dsr |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in report.transport_rows:
        lines.append(
            f"| {_fmt(r.spread_mult, 2)} | {r.n_events} | {_fmt(r.mean_net_pnl)} | "
            f"{_fmt(r.net_sharpe, 3)} | {_fmt(r.dsr, 4)} |"
        )
    lines += [
        "",
        f"_{SIGMA_SR_BASIS_NOTE}_",
        "",
        f"**Survival descriptor (NON-BINDING):** `{descriptor}`",
        "",
        "_The delta-hedged baseline is a mid-quote, ZERO-transaction-cost, "
        "STATIC-at-entry-hedge-held-to-expiry ATM straddle — it reproduces the "
        "SIGN of the Cao-Han (2013) delta-hedged idio-vol result, NOT its "
        "daily-rebalanced Sharpe>2 MAGNITUDE, and is NOT tradeable. The transport "
        "row at 1.0x is the conservative full-cost fill the ship gate evaluates; "
        "0.75/0.50 model tighter fills. REPORT-ONLY — this table and the survival "
        "descriptor change NO gate verdict and the config binding:false default "
        "keeps them inert (R5, LOCK-035 one-family / one-alpha-trial; the "
        "delta-hedged baseline is a CONTROL that consumes no standalone trial)._",
        "",
    ]
    return lines
