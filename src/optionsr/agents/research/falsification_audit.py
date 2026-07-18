"""Falsification-audit harness (R1) -- REPORT-ONLY, CONFIG-GATED.

The pipeline's four-metric ship gate (LOCK-027) is calibrated to reject on a
SINGLE null. This module adds the missing *family-wise* control: it runs the
pipeline's OWN selection + gate machinery over five seeded synthetic NULL
environments (white-noise, regime-switching vol, bid-ask-bounce placebo,
zero-alpha factor, GARCH(1,1)) and asks -- per environment -- whether the
walk-forward winner clears the REAL gate MORE often than a Bonferroni-corrected
family-wise budget ``alpha / K`` allows. If it does in ANY environment the
pipeline is FALSIFIED (its selection process manufactures a passing edge out of
noise). Nothing here proposes a strategy or consumes an alpha trial: it is a
CONTROL / validator, not a research trial (mirrors
``scripts/research/leakage_probes.py:318`` -- "a null probe cannot advance a
trial ledger").

Gate boundary (BINDING, UNCHANGED). This module reuses :func:`stage_b_gate`
and :func:`delta1_oos_verdict` PURELY READ-ONLY, exactly as
``spread_stress.py`` reuses :func:`stage_b_gate`: it evaluates the LOCKED gate
on SYNTHETIC winners and reads its verdict, never re-deriving a metric and never
comparing anything to a ``SHIP_*`` constant by hand. ``gates.py`` is imported
and called, never edited (LOCK-027: gate constants live ONLY in gates.py).

Constant-edge, by design. A synthetic null return series carries NO natural
edge signal, so :func:`stage_b_gate` is fed a CONSTANT ``edges`` array
(``np.zeros``). That makes ``na_edge=True`` (gates.py ``_constant_edge``), which
declares AUC and path-IC N/A-by-design (LOCK-027 §2) and collapses the
advancement legs to the **Sharpe + DSR** pair. The falsification placebo is
therefore a Sharpe+DSR-only gate -- the appropriate reading, since AUC/path-IC
have no meaning on an edge-less null. The mandatory ``binom_p`` for
:func:`delta1_oos_verdict` is synthesized EXPLICITLY as a one-sided drift-null
binomial on the winner's disjoint-OOS win-rate against the IN-SAMPLE drift null
(:func:`drift_null_prob`), so a genuine null (OOS win-rate ~ IS win-rate)
produces ``binom_p ~ 0.5`` and never trips the binomial leg.

Report-only / config-gated. The harness is wired into ``loop.py`` at the ADVANCE
branch behind two ``LoopConfig`` seams that BOTH default inert
(``falsification_audit_fn=None``, ``falsification_binding=False``): when the fn
is None the cycle is byte-identical to today. In production ``build_loop_config``
wires the fn REPORT-ONLY (it computes + hash-logs the verdict and attaches it to
``CycleOutcome``); binding stays OFF until the operator sets
``RESEARCH_FALSIFICATION_BINDING`` (mirroring ``RESEARCH_BOARD_EVERY_CYCLE``).

Monte-Carlo budget (runs on the live ADVANCE path even when report-only).
Concrete, conservative defaults with a HARD wall-clock cap so a slow or failing
audit can never block a survivor while non-binding:
``DEFAULT_N_REPLICATIONS=40`` reps x ``DEFAULT_N_FAMILY=8`` candidates x
``K=5`` envs, series length ``DEFAULT_IS_LEN + DEFAULT_OOS_LEN`` (630+630 -- the
OOS window exceeds ``minBTL(N=8, SR*=1.0)`` so the deflated clean gate is
POWERED, not vacuously UNDERPOWERED), and a ``DEFAULT_MAX_SECONDS=20.0`` cap
checked between environments; on cap the verdict records ``timed_out=True`` and
the remaining environments are left uncomputed (safe -- non-binding by default).
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt
from scipy.stats import binomtest

from optionsr.agents.research.types import CampaignResult
from optionsr.lib.afml.gates import (
    SHIP_SHARPE_MIN,
    delta1_oos_verdict,
    drift_null_prob,
    newey_west_tstat,
    stage_b_gate,
)
from optionsr.sleeves._common.sim_helpers import CostModel

__all__ = [
    "DEFAULT_BID_ASK_NOTIONAL",
    "DEFAULT_IS_LEN",
    "DEFAULT_MAX_SECONDS",
    "DEFAULT_NOMINAL_ALPHA",
    "DEFAULT_N_FAMILY",
    "DEFAULT_N_REPLICATIONS",
    "DEFAULT_OOS_LEN",
    "DEFAULT_SEED",
    "ENV_BID_ASK_BOUNCE",
    "ENV_FACTOR_NULL",
    "ENV_GARCH11",
    "ENV_REGIME_SWITCHING",
    "ENV_WHITE_NOISE",
    "NULL_ENVIRONMENT_NAMES",
    "EnvironmentVerdict",
    "EvaluateFn",
    "FalsificationVerdict",
    "bid_ask_bounce_returns",
    "default_gate_evaluator",
    "factor_null_returns",
    "garch11_returns",
    "regime_switching_returns",
    "render_falsification_markdown",
    "run_falsification_audit",
    "white_noise_returns",
    "write_falsification_record",
]

_FloatArray = npt.NDArray[np.float64]

# --- Monte-Carlo defaults (concrete; the fn runs on the live ADVANCE path) ----
# Reps x candidates keep the family-wise control powered while the OOS length
# exceeds minBTL(N_FAMILY, SR*=1.0) so the DEFLATED clean gate is POWERED (not
# UNDERPOWERED-by-construction). All calls are hard-capped by DEFAULT_MAX_SECONDS.
DEFAULT_N_REPLICATIONS = 40
DEFAULT_N_FAMILY = 8
DEFAULT_IS_LEN = 630
DEFAULT_OOS_LEN = 630
DEFAULT_NOMINAL_ALPHA = 0.05
DEFAULT_SEED = 20260717  # fixed integer seed (loop seed policy, loop.py:282-296)
DEFAULT_MAX_SECONDS = 20.0
# Reference per-contract notional (dollars) used to convert the pinned
# half-spread (config/costs.yaml, LOCK-005) into a per-period return drag for the
# bid-ask-bounce placebo. Only its sign/scale matter: the placebo's net-of-cost
# mean must be <= 0 (a spread-paying microstructure strategy cannot profit).
DEFAULT_BID_ASK_NOTIONAL = 500.0

# Falsification decision level: the one-sided binomial test that the observed
# per-environment clear-rate EXCEEDS the family-wise budget alpha/K.
_FALSIFICATION_SIG = 0.05

# --- the five seeded synthetic NULL environments ------------------------------
ENV_WHITE_NOISE = "white_noise"
ENV_REGIME_SWITCHING = "regime_switching"
ENV_BID_ASK_BOUNCE = "bid_ask_bounce"
ENV_FACTOR_NULL = "factor_null"
ENV_GARCH11 = "garch11"
# K = len(NULL_ENVIRONMENT_NAMES) = 5 -> Bonferroni alpha_fw = nominal_alpha / K.
NULL_ENVIRONMENT_NAMES: tuple[str, ...] = (
    ENV_WHITE_NOISE,
    ENV_REGIME_SWITCHING,
    ENV_BID_ASK_BOUNCE,
    ENV_FACTOR_NULL,
    ENV_GARCH11,
)


def white_noise_returns(
    rng: np.random.Generator, t: int, *, mu: float = 0.0, sigma: float = 0.01
) -> _FloatArray:
    """iid Gaussian white noise -- the canonical zero-edge null."""
    return np.asarray(rng.normal(mu, sigma, size=int(t)), dtype=np.float64)


def regime_switching_returns(
    rng: np.random.Generator,
    t: int,
    *,
    sigma_lo: float = 0.006,
    sigma_hi: float = 0.02,
    p_switch: float = 0.04,
    mu: float = 0.0,
) -> _FloatArray:
    """Two-state (low/high vol) Markov-switching null. Zero conditional mean, so
    the vol regimes carry NO exploitable drift -- only heteroskedasticity that a
    naive Sharpe search might mistake for signal."""
    n = int(t)
    out = np.empty(n, dtype=np.float64)
    hi = False
    switches = rng.random(n) < p_switch
    draws = rng.standard_normal(n)
    for i in range(n):
        if switches[i]:
            hi = not hi
        out[i] = mu + draws[i] * (sigma_hi if hi else sigma_lo)
    return out


def bid_ask_bounce_returns(
    rng: np.random.Generator,
    t: int,
    *,
    cost_frac: float,
    sigma: float = 0.01,
) -> _FloatArray:
    """Bid-ask-bounce placebo: a mean-zero +/- half-tick microstructure bounce
    with the pinned half-spread (config/costs.yaml, LOCK-005) CHARGED every
    period as ``cost_frac``. The net-of-cost expectation is ``-cost_frac <= 0``
    by construction: a strategy paying the spread on pure bounce cannot profit,
    so any 'edge' the pipeline finds here is manufactured."""
    n = int(t)
    bounce = (rng.integers(0, 2, size=n).astype(np.float64) * 2.0 - 1.0) * sigma
    return bounce - float(cost_frac)


def factor_null_returns(
    rng: np.random.Generator,
    t: int,
    *,
    beta: float = 1.0,
    factor_sigma: float = 0.01,
    idio_sigma: float = 0.005,
) -> _FloatArray:
    """Zero-ALPHA factor null: ``r = beta * factor + idio`` with a ZERO-drift
    factor (and zero-mean idiosyncratic noise), so there is no exploitable
    Sharpe -- exposure without alpha."""
    n = int(t)
    factor = rng.normal(0.0, factor_sigma, size=n)
    idio = rng.normal(0.0, idio_sigma, size=n)
    return np.asarray(beta * factor + idio, dtype=np.float64)


def garch11_returns(
    rng: np.random.Generator,
    t: int,
    *,
    omega: float = 1.0e-6,
    alpha: float = 0.08,
    beta: float = 0.90,
    mu: float = 0.0,
) -> _FloatArray:
    """GARCH(1,1) volatility-clustering null with zero conditional mean. The
    persistent, autocorrelated variance (alpha + beta ~ 0.98) is the hardest
    heteroskedastic placebo -- a Sharpe search over such series is the classic
    way selection luck masquerades as edge (HAC t-stat recorded per env E)."""
    n = int(t)
    out = np.empty(n, dtype=np.float64)
    z = rng.standard_normal(n)
    var = omega / max(1.0 - alpha - beta, 1e-6)  # unconditional variance
    for i in range(n):
        var = omega + alpha * (out[i - 1] ** 2 if i > 0 else 0.0) + beta * var
        out[i] = mu + z[i] * np.sqrt(var)
    return out


class _Generator(Protocol):
    def __call__(self, rng: np.random.Generator, t: int) -> _FloatArray: ...


def _build_environments(cost_model: CostModel) -> dict[str, _Generator]:
    """Bind each generator's fixed params (the bid-ask placebo binds the pinned
    half-spread from ``cost_model``) into a ``name -> (rng, t) -> series`` map."""
    # Large-cap tier half-spread (the conservative default for this universe);
    # cents-per-contract == dollars-per-contract (CostModel docstring).
    half_spread_dollars = cost_model.half_spread_dollars("XLF")
    cost_frac = float(half_spread_dollars) / DEFAULT_BID_ASK_NOTIONAL

    def _white(rng: np.random.Generator, t: int) -> _FloatArray:
        return white_noise_returns(rng, t)

    def _regime(rng: np.random.Generator, t: int) -> _FloatArray:
        return regime_switching_returns(rng, t)

    def _bounce(rng: np.random.Generator, t: int) -> _FloatArray:
        return bid_ask_bounce_returns(rng, t, cost_frac=cost_frac)

    def _factor(rng: np.random.Generator, t: int) -> _FloatArray:
        return factor_null_returns(rng, t)

    def _garch(rng: np.random.Generator, t: int) -> _FloatArray:
        return garch11_returns(rng, t)

    return {
        ENV_WHITE_NOISE: _white,
        ENV_REGIME_SWITCHING: _regime,
        ENV_BID_ASK_BOUNCE: _bounce,
        ENV_FACTOR_NULL: _factor,
        ENV_GARCH11: _garch,
    }


# --- the evaluate_fn seam -----------------------------------------------------
# A pluggable evaluator so the positive-control test can inject a KNOWN-LEAKY
# pipeline (look-ahead selection and/or no selection deflation). It receives the
# rep's N candidate (IS, OOS) series and returns whether the pipeline's winner
# CLEARS the real gate. The production default is deflating and honest.
class EvaluateFn(Protocol):
    def __call__(
        self,
        *,
        candidates_is: list[_FloatArray],
        candidates_oos: list[_FloatArray],
        n_family: int,
    ) -> bool: ...


def _simple_sharpe(arr: _FloatArray) -> float:
    """Cheap per-period Sharpe used ONLY for winner SELECTION (not the verdict)."""
    a = arr[np.isfinite(arr)]
    if a.size < 2:
        return float("-inf")
    sd = float(a.std(ddof=1))
    if not np.isfinite(sd) or sd == 0.0:
        return float("-inf")
    return float(a.mean() / sd)


def _drift_null_binom_p(is_returns: _FloatArray, oos_returns: _FloatArray) -> float:
    """One-sided drift-null binomial p on the OOS win-rate against the IN-SAMPLE
    drift null ``p0 = P(r>0)`` (:func:`drift_null_prob`), exactly the LOCK-027 §1
    'did it beat doing-nothing-in-this-window' null the real delta-1 consumes --
    here synthesized on the synthetic OOS series. A genuine null (OOS win-rate ~
    IS win-rate) yields ``binom_p ~ 0.5`` and never trips the binomial leg."""
    a = oos_returns[np.isfinite(oos_returns)]
    n = int(a.size)
    if n == 0:
        return 1.0
    p0 = float(np.clip(drift_null_prob(is_returns), 1e-6, 1.0 - 1e-6))
    wins = int(np.count_nonzero(a > 0.0))
    return float(binomtest(wins, n, p0, alternative="greater").pvalue)


def _winner_clears(
    is_w: _FloatArray,
    oos_w: _FloatArray,
    *,
    n_study: int,
    n_trials: int,
) -> bool:
    """Read the REAL gate on a winner's disjoint OOS series: Stage-B ADVANCE AND
    delta-1 SURVIVE. edges are CONSTANT -> AUC/path-IC N/A-by-design -> the
    Sharpe+DSR legs decide (see module docstring). event_times=None -> the gate's
    default 252 periods/yr annualization. NEVER hand-rolls a SHIP_* comparison."""
    sb = stage_b_gate(
        net_pnls=oos_w,
        edges=np.zeros(oos_w.size, dtype=np.float64),
        event_times=None,
        n_study=n_study,
    )
    if not sb.advanced:
        return False
    binom_p = _drift_null_binom_p(is_w, oos_w)
    d1 = delta1_oos_verdict(
        net_stopfill=oos_w,
        binom_p=binom_p,
        event_times=None,
        n_trials=n_trials,
    )
    return d1.verdict == "SURVIVE"


def default_gate_evaluator(
    *,
    candidates_is: list[_FloatArray],
    candidates_oos: list[_FloatArray],
    n_family: int,
) -> bool:
    """The production (deflating, honest) evaluator: pick the winner by IN-SAMPLE
    Sharpe, then read the real gate on its DISJOINT OOS with the selection
    deflation applied (``n_study = n_trials = n_family``). On a genuine null the
    fresh OOS carries no edge and the deflated DSR stays below the ship floor, so
    a correctly-calibrated pipeline does NOT clear -- the non-vacuous positive
    control (a KNOWN-LEAKY evaluator that selects on OOS or passes ``n_family=1``
    DOES clear)."""
    idx = int(np.argmax([_simple_sharpe(s) for s in candidates_is]))
    return _winner_clears(
        candidates_is[idx],
        candidates_oos[idx],
        n_study=n_family,
        n_trials=n_family,
    )


# --- verdict dataclasses ------------------------------------------------------
@dataclass(frozen=True)
class EnvironmentVerdict:
    """One null environment's family-wise falsification result. Report-only."""

    name: str
    n_replications: int
    clears: int
    fpr: float  # clears / n_replications
    alpha_fw: float  # Bonferroni family-wise budget (nominal_alpha / K)
    exceed_p_value: float  # 1-sided binomial p that fpr > alpha_fw
    falsified: bool
    winner_sharpe_quantile: float  # (1 - alpha_fw) empirical quantile of winner OOS Sharpe
    ship_sharpe_min: float  # SHIP_SHARPE_MIN readout (gates.py, never re-derived)
    winner_hac_tstat: float  # HAC t on the median winner (Newey-West), env-E readout
    computed: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "n_replications": self.n_replications,
            "clears": self.clears,
            "fpr": self.fpr,
            "alpha_fw": self.alpha_fw,
            "exceed_p_value": self.exceed_p_value,
            "falsified": self.falsified,
            "winner_sharpe_quantile": self.winner_sharpe_quantile,
            "ship_sharpe_min": self.ship_sharpe_min,
            "winner_hac_tstat": self.winner_hac_tstat,
            "computed": self.computed,
        }


@dataclass(frozen=True)
class FalsificationVerdict:
    """The Bonferroni-corrected falsification verdict across all K environments.

    ``falsified`` is True iff ANY computed environment is falsified. Report-only:
    the loop reads ``as_dict()['falsified']`` and only BLOCKS when the operator
    has separately set ``falsification_binding=True`` (LOCK-035 draft)."""

    environments: tuple[EnvironmentVerdict, ...]
    falsified: bool
    offending_environments: tuple[str, ...]
    nominal_alpha: float
    k_family: int
    alpha_fw: float
    n_replications: int
    n_family: int
    seed: int
    elapsed_seconds: float
    timed_out: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "falsified": self.falsified,
            "offending_environments": list(self.offending_environments),
            "nominal_alpha": self.nominal_alpha,
            "k_family": self.k_family,
            "alpha_fw": self.alpha_fw,
            "n_replications": self.n_replications,
            "n_family": self.n_family,
            "seed": self.seed,
            "elapsed_seconds": self.elapsed_seconds,
            "timed_out": self.timed_out,
            "environments": [e.as_dict() for e in self.environments],
        }


def _run_one_environment(
    generator: _Generator,
    *,
    name: str,
    rng: np.random.Generator,
    n_replications: int,
    n_family: int,
    is_len: int,
    oos_len: int,
    alpha_fw: float,
    evaluate_fn: EvaluateFn,
) -> EnvironmentVerdict:
    """Draw ``M`` reps of ``N`` candidate series, decide clears via ``evaluate_fn``
    and record the honest IS-selected winner's OOS Sharpe distribution + HAC t."""
    clears = 0
    winner_oos_sharpes: list[float] = []
    winner_hac: list[float] = []
    hac_lag = 5 if name == ENV_GARCH11 else 0
    for _ in range(n_replications):
        cand_is: list[_FloatArray] = []
        cand_oos: list[_FloatArray] = []
        for _c in range(n_family):
            series = generator(rng, is_len + oos_len)
            cand_is.append(series[:is_len])
            cand_oos.append(series[is_len:])
        if evaluate_fn(candidates_is=cand_is, candidates_oos=cand_oos, n_family=n_family):
            clears += 1
        # Honest readout (independent of the injected evaluator): the IS-Sharpe
        # winner's DISJOINT-OOS annualized Sharpe and its HAC t-stat.
        w = int(np.argmax([_simple_sharpe(s) for s in cand_is]))
        oos_w = cand_oos[w]
        sd = float(oos_w.std(ddof=1)) if oos_w.size > 1 else float("nan")
        ann = (
            float(oos_w.mean() / sd * np.sqrt(252.0))
            if np.isfinite(sd) and sd != 0.0
            else float("nan")
        )
        winner_oos_sharpes.append(ann)
        winner_hac.append(newey_west_tstat(oos_w, hac_lag))

    fpr = clears / n_replications if n_replications else float("nan")
    # 1-sided binomial test that the true clear-rate EXCEEDS the family-wise
    # budget: falsified iff observed clears are significantly above alpha_fw.
    exceed_p = float(binomtest(clears, n_replications, alpha_fw, alternative="greater").pvalue)
    falsified = bool(exceed_p < _FALSIFICATION_SIG)
    finite_sharpes = [s for s in winner_oos_sharpes if np.isfinite(s)]
    q = float(np.quantile(finite_sharpes, 1.0 - alpha_fw)) if finite_sharpes else float("nan")
    finite_hac = [h for h in winner_hac if np.isfinite(h)]
    hac = float(np.median(finite_hac)) if finite_hac else float("nan")
    return EnvironmentVerdict(
        name=name,
        n_replications=n_replications,
        clears=clears,
        fpr=fpr,
        alpha_fw=alpha_fw,
        exceed_p_value=exceed_p,
        falsified=falsified,
        winner_sharpe_quantile=q,
        ship_sharpe_min=SHIP_SHARPE_MIN,
        winner_hac_tstat=hac,
    )


def run_falsification_audit(
    campaign: CampaignResult,
    *,
    n_replications: int = DEFAULT_N_REPLICATIONS,
    n_family: int = DEFAULT_N_FAMILY,
    nominal_alpha: float = DEFAULT_NOMINAL_ALPHA,
    seed: int = DEFAULT_SEED,
    is_len: int = DEFAULT_IS_LEN,
    oos_len: int = DEFAULT_OOS_LEN,
    cost_model: CostModel | None = None,
    evaluate_fn: EvaluateFn | None = None,
    max_seconds: float = DEFAULT_MAX_SECONDS,
) -> FalsificationVerdict:
    """Run the K-environment Bonferroni falsification battery for one ADVANCE.

    ``campaign`` is accepted for provenance/seed derivation only -- the audit
    runs on IN-MEMORY synthetic nulls plus the pinned cost model (bucket-only; no
    vendor endpoint). ``evaluate_fn`` defaults to the honest, deflating gate read
    (:func:`default_gate_evaluator`); the positive-control test injects a leaky
    one. A HARD ``max_seconds`` wall-clock cap is checked BETWEEN environments so
    a slow audit never blocks a survivor while non-binding.
    """
    cm = cost_model if cost_model is not None else CostModel.from_yaml()
    ev = evaluate_fn if evaluate_fn is not None else default_gate_evaluator
    environments = _build_environments(cm)
    k = len(NULL_ENVIRONMENT_NAMES)
    alpha_fw = nominal_alpha / k

    # Derive a deterministic base seed from the fixed seed AND the campaign so
    # the audit is reproducible per cycle (loop seed policy) yet not identical
    # across unrelated campaigns.
    cid = getattr(campaign, "correlation_id", "") or ""
    mixed = int(seed) ^ (int(hashlib.sha256(cid.encode("utf-8")).hexdigest(), 16) & 0xFFFFFFFF)

    verdicts: list[EnvironmentVerdict] = []
    started = time.monotonic()
    timed_out = False
    for i, name in enumerate(NULL_ENVIRONMENT_NAMES):
        if time.monotonic() - started > max_seconds:
            timed_out = True
            break
        rng = np.random.default_rng(mixed + i)
        verdicts.append(
            _run_one_environment(
                environments[name],
                name=name,
                rng=rng,
                n_replications=n_replications,
                n_family=n_family,
                is_len=is_len,
                oos_len=oos_len,
                alpha_fw=alpha_fw,
                evaluate_fn=ev,
            )
        )
    elapsed = time.monotonic() - started
    offending = tuple(v.name for v in verdicts if v.falsified)
    return FalsificationVerdict(
        environments=tuple(verdicts),
        falsified=bool(offending),
        offending_environments=offending,
        nominal_alpha=nominal_alpha,
        k_family=k,
        alpha_fw=alpha_fw,
        n_replications=n_replications,
        n_family=n_family,
        seed=seed,
        elapsed_seconds=elapsed,
        timed_out=timed_out,
    )


def _fmt(x: float, places: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x:.{places}f}"


def render_falsification_markdown(verdict: FalsificationVerdict) -> list[str]:
    """Compact report-only markdown for the edge memo. Returns ``[]`` for an
    empty (uncomputed) verdict so callers can splice unconditionally."""
    if not verdict.environments:
        return []
    status = "FALSIFIED" if verdict.falsified else "not falsified"
    lines = [
        "### 5.8 Falsification audit (report-only)",
        "",
        f"Bonferroni family K={verdict.k_family}, nominal alpha={_fmt(verdict.nominal_alpha, 3)}, "
        f"family-wise budget alpha/K={_fmt(verdict.alpha_fw, 4)}; "
        f"M={verdict.n_replications} reps x N={verdict.n_family} candidates. "
        f"Verdict: **{status}**"
        + (
            f" (offending: {', '.join(verdict.offending_environments)})"
            if verdict.falsified
            else ""
        )
        + ".",
        "",
        "| environment | clears/M | FPR | alpha_fw | exceed_p | winner_SR_q | falsified |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in verdict.environments:
        lines.append(
            f"| {e.name} | {e.clears}/{e.n_replications} | {_fmt(e.fpr, 4)} | "
            f"{_fmt(e.alpha_fw, 4)} | {_fmt(e.exceed_p_value, 4)} | "
            f"{_fmt(e.winner_sharpe_quantile, 3)} | {'yes' if e.falsified else 'no'} |"
        )
    lines += [
        "",
        "_Five seeded synthetic NULL environments run the pipeline's own "
        "selection+gate machinery; the winner is read through the LOCKED "
        "stage_b_gate/delta1_oos_verdict (Sharpe+DSR legs, edges N/A-by-design). "
        "REPORT-ONLY -- the ship gate is unchanged and this verdict blocks nothing "
        "unless the operator sets RESEARCH_FALSIFICATION_BINDING (LOCK-035)._",
        "",
    ]
    return lines


def write_falsification_record(
    records_dir: Path,
    *,
    correlation_id: str,
    verdict: dict[str, object],
    now: datetime | None = None,
) -> Path:
    """Write the append-only, sha256-hash-logged falsification record, mirroring
    ``write_auto_promotion_record`` (board.py): the record's digest is appended
    to ``HASHLOG.txt`` so it is tamper-evident. ``verdict`` is the plain-dict
    form (``FalsificationVerdict.as_dict()``) that flows through the loop seam."""
    stamp = now or datetime.now(UTC)
    records_dir.mkdir(parents=True, exist_ok=True)
    path = records_dir / f"FALSIFICATION-{correlation_id}.md"

    falsified = bool(verdict.get("falsified", False))
    offending = [str(x) for x in (verdict.get("offending_environments") or [])]
    environments = verdict.get("environments") or []
    lines = [
        f"# FALSIFICATION-{correlation_id}",
        "",
        f"**Written:** {stamp.isoformat()}",
        f"**Correlation id:** {correlation_id}",
        f"**Verdict:** {'FALSIFIED' if falsified else 'not falsified'}",
        f"**Offending environments:** {', '.join(offending) or '(none)'}",
        f"**Family K:** {verdict.get('k_family')}; "
        f"**nominal alpha:** {verdict.get('nominal_alpha')}; "
        f"**alpha_fw:** {_fmt(float(verdict.get('alpha_fw', float('nan'))), 4)}",
        f"**Reps:** {verdict.get('n_replications')}; "
        f"**candidates:** {verdict.get('n_family')}; **seed:** {verdict.get('seed')}",
        f"**Elapsed:** {_fmt(float(verdict.get('elapsed_seconds', float('nan'))), 3)}s; "
        f"**timed_out:** {verdict.get('timed_out')}",
        "",
        "## Per-environment family-wise result",
        "",
        "| environment | clears/M | FPR | exceed_p | falsified |",
        "| --- | --- | --- | --- | --- |",
    ]
    for e in environments:
        assert isinstance(e, dict)
        lines.append(
            f"| {e.get('name')} | {e.get('clears')}/{e.get('n_replications')} | "
            f"{_fmt(float(e.get('fpr', float('nan'))), 4)} | "
            f"{_fmt(float(e.get('exceed_p_value', float('nan'))), 4)} | "
            f"{'yes' if e.get('falsified') else 'no'} |"
        )
    lines += [
        "",
        "REPORT-ONLY control (LOCK-035 draft): the falsification battery is a "
        "validator, not an alpha trial -- it consumes NO standalone trial and "
        "increments NEITHER the trial nor the generated-family ledger. It blocks "
        "no promotion unless the operator sets RESEARCH_FALSIFICATION_BINDING.",
        "",
    ]
    content = "\n".join(lines)
    path.write_text(content, encoding="utf-8")

    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    hashlog = records_dir / "HASHLOG.txt"
    with hashlog.open("a", encoding="utf-8") as fh:
        fh.write(f"{digest}  FALSIFICATION-{correlation_id}.md\n")
    return path
