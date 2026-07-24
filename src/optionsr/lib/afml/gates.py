"""LOCK-027 canonical study gate — Stage-A screen + Stage-B advancement gate.

**Single source of truth** for the 0DTE study engine's screen / advancement
verdicts. Per LOCK-027 §7, *no module outside ``lib/afml/`` may hand-roll an
advancement/screen verdict* — the study engine
(``optionsr.sims.zero_dte_study.*``) calls the functions in this module rather
than re-implementing the four-metric / minBTL / drift-null logic, which is how
the LOCK-025 gate fix was silently re-broken the day after it shipped (the 0DTE
engine hand-rolled its own gate from the un-amended manual §5 text).

The methodology amended here (basis:
``optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md``,
decision: ``optionsr_logs/decisions/LOCK-027_validation_recalibration.md``):

* **Stage-A screen (§1):** one-sided binomial vs the *in-window drift null* +
  a minimum-economic-effect leg (mean net ≥ 1 bp/event AND cluster-robust
  Newey-West t ≥ 2) + Benjamini-Hochberg FDR (q = 0.10) across the grid. The
  all-bars path-IC ≥ 0.04 arm is DEMOTED to a reported diagnostic.
* **Stage-B advancement gate (§2/§3):** the four-metric ship rule
  (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0) UNCHANGED for live
  advancement, but evaluated only when ``n_events ≥ minBTL`` (else UNDERPOWERED —
  reported, no FAIL, no cemetery). Constant-edge rule-based triggers declare AUC
  and path-IC N/A-by-design rather than ``NaN → FAIL``. Per-event Sharpe is
  annualized by ``√(events/year)`` (the legacy ``√252`` is kept for
  comparability and all gates read the honest column).
* **Delta-1 OOS verdict (§2/§3/§4):** minBTL/UNDERPOWERED + drift-null binomial +
  the conservative ``net_stopfill`` (true stop-level fill) column.
* **Paper protocol (§5):** the Wilson-80 %-upper-bound kill rule.

This module is typed; ``mypy --strict`` is required only for ``contracts.py``
(manual §0 / hard rules), but the public surface here is fully annotated.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.stats import binomtest, norm, spearmanr

from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.lib.afml.minbtl import false_strategy_min_backtest_length

__all__ = [
    "BH_FDR_Q",
    "BINOM_ALPHA",
    "SHIP_AUC_MIN",
    "SHIP_DSR_MIN",
    "SHIP_PATH_IC_MIN",
    "SHIP_SHARPE_MIN",
    "STAGE_A_MIN_EFFECT_BPS",
    "STAGE_A_MIN_EVENTS",
    "STAGE_A_MIN_TSTAT",
    "TRADING_DAYS_YEAR",
    "Delta1Verdict",
    "StageACellScreen",
    "StageBGateResult",
    "benjamini_hochberg",
    "delta1_oos_verdict",
    "drift_null_prob",
    "events_per_year",
    "finalize_stage_a_grid",
    "max_overlapping_holds",
    "newey_west_tstat",
    "paper_protocol_kill",
    "stage_a_screen",
    "stage_b_gate",
    "wilson_score_interval",
    "wilson_upper_bound",
]

# --- pre-registered thresholds (LOCK-027; defined ONCE, here) -----------------
SHIP_AUC_MIN = 0.55
SHIP_PATH_IC_MIN = 0.04
SHIP_DSR_MIN = 0.95
SHIP_SHARPE_MIN = 1.0
STAGE_A_MIN_EVENTS = 30
STAGE_A_MIN_EFFECT_BPS = 1.0  # minimum economic effect, basis points per event
STAGE_A_MIN_TSTAT = 2.0  # cluster-robust (Newey-West HAC) t on mean net
BH_FDR_Q = 0.10  # Benjamini-Hochberg false-discovery rate across the grid
BINOM_ALPHA = 0.05  # per-cell one-sided binomial level (pre-BH, reported)
TRADING_DAYS_YEAR = 252.0  # legacy annualization basis (sharpe_legacy252)

_FloatArray = npt.NDArray[np.float64]


def _finite(x: object) -> _FloatArray:
    a = np.asarray(x, dtype=np.float64).ravel()
    out: _FloatArray = a[np.isfinite(a)]
    return out


# --- family-wise / robustness primitives -------------------------------------


def benjamini_hochberg(
    pvalues: Sequence[float] | _FloatArray, q: float = BH_FDR_Q
) -> npt.NDArray[np.bool_]:
    """Benjamini-Hochberg (1995) step-up FDR control.

    Returns a boolean rejection mask aligned to the input order. Non-finite
    p-values (e.g. cells excluded from the tested family) never reject and do
    not enter the family size ``m`` (so they neither pass nor inflate the
    correction for the cells that are tested).
    """
    p = np.asarray(pvalues, dtype=np.float64).ravel()
    reject = np.zeros(p.shape, dtype=np.bool_)
    finite_idx = np.flatnonzero(np.isfinite(p))
    m = int(finite_idx.size)
    if m == 0:
        return reject
    order = finite_idx[np.argsort(p[finite_idx], kind="stable")]
    ranked = p[order]
    thresh = q * (np.arange(1, m + 1, dtype=np.float64) / m)
    below = ranked <= thresh
    if below.any():
        kmax = int(np.flatnonzero(below).max())
        reject[order[: kmax + 1]] = True
    return reject


def drift_null_prob(fwd_returns: Sequence[float] | _FloatArray) -> float:
    """Unconditional ``P(fwd_return > 0)`` over the supplied in-window population.

    This is the null success probability for the LOCK-027 §1 Stage-A binomial —
    "did this trigger beat doing-nothing-in-this-window", not "did it beat a coin
    flip" (a 0.5 null in a 0.53–0.54 drift tape is anti-conservative).
    """
    a = _finite(fwd_returns)
    if a.size == 0:
        return 0.5
    return float(np.mean(a > 0.0))


def max_overlapping_holds(
    event_positions: Sequence[int] | npt.NDArray[np.int_], hold_bars: int
) -> int:
    """Maximum number of *subsequent* events whose hold windows overlap a given
    event — the overlapping-label autocorrelation horizon used as the Newey-West
    lag (LOCK-027 §1(b)). ``event_positions`` are bar indices; two events overlap
    iff their entry positions differ by ``< hold_bars``. Returns 0 when events
    never overlap (then no HAC correction is needed)."""
    p = np.sort(np.asarray(event_positions, dtype=np.int64).ravel())
    n = int(p.size)
    if n <= 1 or hold_bars <= 1:
        return 0
    right = np.searchsorted(p, p + int(hold_bars), side="left")
    following = right - np.arange(n) - 1
    return int(max(0, following.max()))


def newey_west_tstat(x: Sequence[float] | _FloatArray, lag: int) -> float:
    """Newey-West (1987) HAC t-statistic of the **mean** of ``x`` (Bartlett
    kernel). ``lag = 0`` reduces to the plain (population-variance) t. Returns
    ``nan`` for fewer than two finite points or zero variance."""
    a = _finite(x)
    n = int(a.size)
    if n < 2:
        return float("nan")
    mean = float(a.mean())
    d = a - mean
    gamma0 = float(d @ d) / n
    if gamma0 <= 0.0:
        return float("nan")
    lrv = gamma0
    bandwidth = int(min(max(0, int(lag)), n - 1))
    for ell in range(1, bandwidth + 1):
        cov = float(d[ell:] @ d[:-ell]) / n
        weight = 1.0 - ell / (bandwidth + 1.0)
        lrv += 2.0 * weight * cov
    if lrv <= 0.0:  # HAC long-run variance can go negative in finite samples
        lrv = gamma0
    se = math.sqrt(lrv / n)
    if se == 0.0:
        return float("nan")
    return mean / se


def _wilson_bounds(successes: int, n: int, z: float) -> tuple[float, float]:
    """Wilson (1927) score interval bounds for a given z-multiplier."""
    phat = min(max(successes / n, 0.0), 1.0)
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt(phat * (1.0 - phat) / n + z * z / (4.0 * n * n))) / denom
    return (center - half, center + half)


def wilson_score_interval(successes: int, n: int, confidence: float = 0.80) -> tuple[float, float]:
    """**Two-sided** Wilson (1927) score interval for a binomial proportion at the
    given two-sided ``confidence`` (z = Φ⁻¹(0.5 + confidence/2)). The LOCK-027 §5
    kill rule does NOT use this — it uses the ONE-SIDED :func:`wilson_upper_bound`."""
    if n <= 0:
        return (0.0, 1.0)
    z = float(norm.ppf(0.5 + confidence / 2.0))
    return _wilson_bounds(successes, n, z)


def wilson_upper_bound(successes: int, n: int, confidence: float = 0.80) -> float:
    """**One-sided** Wilson (1927) upper confidence bound at ``confidence``
    (z = Φ⁻¹(confidence)). This is the "Wilson 80 % upper bound" of LOCK-027 §5 /
    the audit Finding 5 — the one-sided reading is the only one that reproduces the
    pre-registered exact-binomial calibration (N=50: false-kill ~5.7 % on a true
    60 % edge, null-kill ~44.5 %); the two-sided 80 % interval's upper edge does
    not (~1.6 % / ~24 %)."""
    if n <= 0:
        return 1.0
    z = float(norm.ppf(confidence))
    return _wilson_bounds(successes, n, z)[1]


def paper_protocol_kill(
    hits: int,
    n: int,
    cum_net: float | None = None,
    *,
    confidence: float = 0.80,
    hit_floor: float = 0.55,
) -> dict[str, float | bool | int]:
    """LOCK-027 §5 paper-protocol kill decision (evaluated one-shot at N=50 and
    N=100 by the operator). Kill iff the **one-sided** Wilson ``confidence``-upper-
    bound of the hit-rate is below ``hit_floor``; the cum-net leg kills iff
    ``cum_net < 0`` at ``n >= 100``. Supersedes the 2026-06-06 "hit < 55 % OR cum
    net < 0 at N≥30" rule (false-kill 28.6 % one-shot on a true 60 % edge → ~5.7 %
    at N=50 under the one-sided 80 % bound)."""
    hi = wilson_upper_bound(hits, n, confidence)
    kill_hit = bool(hi < hit_floor)
    kill_cum = bool(cum_net is not None and n >= 100 and cum_net < 0.0)
    return {
        "n": n,
        "hits": hits,
        "hit_rate": (hits / n) if n else float("nan"),
        "wilson_upper": hi,
        "kill_hit_rate": kill_hit,
        "kill_cum_net": kill_cum,
        "kill": bool(kill_hit or kill_cum),
    }


# --- shared annualization ----------------------------------------------------


def events_per_year(event_times: Sequence[dt.datetime | dt.date] | pd.Series) -> float:
    """Events-per-year measured on the cell's own event series (LOCK-027 §3).

    Span is first→last event timestamp. Degenerate spans (≤ 0, or < 2 events)
    fall back to the legacy 252 so the honest Sharpe never divides by zero; real
    0DTE cells span ~2 years and resolve to ~72–90 events/yr."""
    if event_times is None:
        return TRADING_DAYS_YEAR
    ts = pd.to_datetime(pd.Series(list(event_times)), errors="coerce").dropna()
    n = int(ts.size)
    if n < 2:
        return TRADING_DAYS_YEAR
    span_days = (ts.max() - ts.min()).total_seconds() / 86400.0
    span_years = span_days / 365.25
    if span_years <= 0.0:
        return TRADING_DAYS_YEAR
    return float(n / span_years)


def _annualized_sharpe(arr: _FloatArray, epy: float) -> tuple[float, float]:
    """(honest √(events/yr) Sharpe, legacy √252 Sharpe). Both NaN if std == 0."""
    if arr.size < 2:
        return float("nan"), float("nan")
    mean = float(arr.mean())
    std = float(arr.std(ddof=1))
    if std <= 0.0:
        return float("nan"), float("nan")
    return mean / std * math.sqrt(epy), mean / std * math.sqrt(TRADING_DAYS_YEAR)


# --- Stage-A screen (LOCK-027 §1) --------------------------------------------


@dataclass(frozen=True)
class StageACellScreen:
    """Per-cell Stage-A screen statistics. ``bh_fdr_pass`` / ``passed`` are NOT
    set here — they are grid-level (see :func:`finalize_stage_a_grid`)."""

    n_events: int
    hit_rate: float
    mean_ret: float
    drift_null: float
    binom_p: float  # one-sided binomial vs the drift null (the screen p-value)
    binom_p_vs_half: float  # legacy vs-0.5 (reported, not gating)
    mean_net_bps: float
    t_stat: float  # cluster-robust Newey-West HAC t on mean net
    path_ic: float  # DIAGNOSTIC ONLY (demoted, LOCK-027 §1)
    crit_n: bool
    crit_economic: bool


def stage_a_screen(
    signed_net: Sequence[float] | _FloatArray,
    *,
    drift_null: float,
    path_ic: float,
    nw_lag: int,
) -> StageACellScreen:
    """Compute the LOCK-027 §1 Stage-A screen statistics for one cell.

    ``signed_net`` is the per-event signed net return series (direction already
    applied; net of any per-event cost the caller subtracted). ``drift_null`` is
    the direction-matched in-window null success probability; ``path_ic`` is the
    demoted all-bars diagnostic; ``nw_lag`` is the overlapping-hold HAC lag.
    """
    a = _finite(signed_net)
    n = int(a.size)
    if n == 0:
        return StageACellScreen(
            n_events=0,
            hit_rate=float("nan"),
            mean_ret=float("nan"),
            drift_null=float(drift_null),
            binom_p=1.0,
            binom_p_vs_half=1.0,
            mean_net_bps=float("nan"),
            t_stat=float("nan"),
            path_ic=float(path_ic),
            crit_n=False,
            crit_economic=False,
        )
    wins = int(np.sum(a > 0.0))
    hit_rate = wins / n
    mean_ret = float(a.mean())
    p0 = float(min(max(drift_null, 1e-12), 1.0 - 1e-12))
    binom_p = float(binomtest(wins, n, p0, alternative="greater").pvalue)
    binom_p_vs_half = float(binomtest(wins, n, 0.5, alternative="greater").pvalue)
    mean_net_bps = 1e4 * mean_ret
    t_stat = newey_west_tstat(a, nw_lag)
    crit_n = n >= STAGE_A_MIN_EVENTS
    crit_economic = bool(
        mean_net_bps >= STAGE_A_MIN_EFFECT_BPS
        and np.isfinite(t_stat)
        and t_stat >= STAGE_A_MIN_TSTAT
    )
    return StageACellScreen(
        n_events=n,
        hit_rate=hit_rate,
        mean_ret=mean_ret,
        drift_null=float(drift_null),
        binom_p=binom_p,
        binom_p_vs_half=binom_p_vs_half,
        mean_net_bps=mean_net_bps,
        t_stat=t_stat,
        path_ic=float(path_ic),
        crit_n=crit_n,
        crit_economic=crit_economic,
    )


def finalize_stage_a_grid(df: pd.DataFrame, *, q: float = BH_FDR_Q) -> pd.DataFrame:
    """Apply the grid-level Benjamini-Hochberg FDR (LOCK-027 §1(c)) and set the
    final ``passed`` column.

    BH is applied to the drift-null binomial p-values of the **tested** family
    (cells with ``crit_n`` True); a cell passes iff
    ``crit_n AND crit_economic AND bh_fdr_pass``. Idempotent: safe to call on a
    per-block frame and again on the concatenated full grid (the confluence study
    finalizes once across all 320 cells)."""
    out = df.copy()
    crit_n = out["crit_n"].to_numpy(dtype=bool)
    p = np.where(crit_n, out["binom_p"].to_numpy(dtype=float), np.nan)
    bh = benjamini_hochberg(p, q)
    out["bh_fdr_pass"] = bh
    out["passed"] = crit_n & out["crit_economic"].to_numpy(dtype=bool) & bh
    return out


# --- Stage-B advancement gate (LOCK-027 §2/§3) -------------------------------


@dataclass(frozen=True)
class StageBGateResult:
    n_events: int
    n_study: int
    mean_pnl: float
    net_sharpe: float  # honest √(events/yr)
    sharpe_legacy252: float
    auc: float
    path_ic: float
    dsr: float
    events_per_year: float
    min_btl_events: float
    auc_na_by_design: bool
    path_ic_na_by_design: bool
    pnl_ci_halfwidth: float
    underpowered: bool
    advanced: bool
    verdict: str  # "ADVANCE" | "FAIL" | "UNDERPOWERED"


def _auc(y: npt.NDArray[np.int_], score: _FloatArray) -> float:
    from sklearn.metrics import roc_auc_score

    try:
        return float(roc_auc_score(y, score))
    except ValueError:
        return float("nan")


def _constant_edge(edges: _FloatArray) -> bool:
    """A rule-based trigger emits a CONSTANT edge value at fire bars ⇒ AUC and
    path-IC are undefined by construction (LOCK-027 §2: N/A-by-design, not FAIL)."""
    u = np.unique(edges[np.isfinite(edges)])
    return bool(u.size <= 1)


def stage_b_gate(
    *,
    net_pnls: Sequence[float] | _FloatArray,
    edges: Sequence[float] | _FloatArray,
    event_times: Sequence[dt.datetime | dt.date] | pd.Series | None,
    n_study: int,
    # R9(a) STAGED, INACTIVE (LOCK-035 amendment 002 D4; FUGU scoped exception
    # of 2026-07-19 lines 124-128). Per-event (``dsr.TRIAL_SHARPE_UNITS``)
    # Sharpes of the trials actually searched, plus their MANDATORY unit tags.
    # All three None -> sigma_SR = sr_std (estimation noise): today's behaviour
    # and the golden-pinned default, byte-identical. The tags are DATA carried
    # from the caller, never synthesized here, so a populator that supplies an
    # array without tagging it fails CLOSED inside
    # ``dsr.assert_trial_sharpe_units``. Activation is gated on the DF-6
    # sigma_trial precondition, the ``config/sigma_sr_empirical.yaml`` seam, and
    # a further LOCK amendment. No LOCK-027 ship-rule constant is touched.
    trial_sharpes: Sequence[float] | _FloatArray | None = None,
    trial_sharpes_units: str | None = None,
    trial_sharpes_periods_per_year: float | None = None,
) -> StageBGateResult:
    """LOCK-027 §2/§3 Stage-B advancement gate.

    Four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net
    Sharpe > 1.0) evaluated only when ``n_events ≥ minBTL``; below that the
    verdict is UNDERPOWERED (no FAIL, no cemetery). Constant-edge cells declare
    AUC/path-IC N/A-by-design. Per-event Sharpe annualized by √(events/yr) with
    the legacy √252 kept as ``sharpe_legacy252``."""
    pnl = np.asarray(net_pnls, dtype=np.float64).ravel()
    e_all = np.asarray(edges, dtype=np.float64).ravel()
    finite = np.isfinite(pnl)
    arr = pnl[finite]
    edge = e_all[finite] if e_all.size == pnl.size else _finite(edges)
    n = int(arr.size)

    epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR
    na_edge = _constant_edge(edge)

    if n == 0:
        return StageBGateResult(
            0,
            n_study,
            float("nan"),
            float("nan"),
            float("nan"),
            float("nan"),
            float("nan"),
            float("nan"),
            epy,
            float("nan"),
            na_edge,
            na_edge,
            float("nan"),
            True,
            False,
            "UNDERPOWERED",
        )

    mean_pnl = float(arr.mean())
    std = float(arr.std(ddof=1)) if n > 1 else float("nan")
    net_sharpe, sharpe_legacy252 = _annualized_sharpe(arr, epy)
    ci = 1.96 * std / math.sqrt(n) if (n > 0 and np.isfinite(std)) else float("nan")

    if na_edge:
        auc = float("nan")
        path_ic = float("nan")
    else:
        wins = (arr > 0).astype(int)
        path_rho, _ = spearmanr(edge, arr)
        path_ic = float(path_rho) if np.isfinite(path_rho) else float("nan")
        auc = _auc(wins, edge) if wins.min() != wins.max() else float("nan")

    dsr = (
        float(
            deflated_sharpe(
                pd.Series(arr),
                trial_count=n_study,
                kurtosis_method="pearson",
                trial_sharpes=trial_sharpes,
                trial_sharpes_units=trial_sharpes_units,
                trial_sharpes_periods_per_year=trial_sharpes_periods_per_year,
            )
        )
        if n >= STAGE_A_MIN_EVENTS
        else float("nan")
    )
    min_btl_events = false_strategy_min_backtest_length(
        n_trials=n_study, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy
    )

    underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events or not np.isfinite(dsr))
    if underpowered:
        return StageBGateResult(
            n,
            n_study,
            mean_pnl,
            net_sharpe,
            sharpe_legacy252,
            auc,
            path_ic,
            dsr,
            epy,
            min_btl_events,
            na_edge,
            na_edge,
            ci,
            True,
            False,
            "UNDERPOWERED",
        )

    sharpe_leg = bool(np.isfinite(net_sharpe) and net_sharpe > SHIP_SHARPE_MIN)
    dsr_leg = bool(np.isfinite(dsr) and dsr > SHIP_DSR_MIN)
    auc_leg = bool(na_edge or (np.isfinite(auc) and auc >= SHIP_AUC_MIN))
    pic_leg = bool(na_edge or (np.isfinite(path_ic) and path_ic >= SHIP_PATH_IC_MIN))
    advanced = bool(sharpe_leg and dsr_leg and auc_leg and pic_leg)
    return StageBGateResult(
        n,
        n_study,
        mean_pnl,
        net_sharpe,
        sharpe_legacy252,
        auc,
        path_ic,
        dsr,
        epy,
        min_btl_events,
        na_edge,
        na_edge,
        ci,
        False,
        advanced,
        "ADVANCE" if advanced else "FAIL",
    )


# --- Delta-1 OOS verdict (LOCK-027 §2/§3/§4) ---------------------------------


@dataclass(frozen=True)
class Delta1Verdict:
    n_events: int
    n_trials: int
    mean_net: float
    net_sharpe: float  # honest √(events/yr) on net_stopfill
    sharpe_legacy252: float
    hit_rate: float
    dsr: float
    events_per_year: float
    min_btl_events: float
    crit_binom: bool
    crit_delta1: bool
    underpowered: bool
    verdict: str  # "SURVIVE" | "FAIL" | "UNDERPOWERED"


def delta1_oos_verdict(
    *,
    net_stopfill: Sequence[float] | _FloatArray,
    binom_p: float,
    event_times: Sequence[dt.datetime | dt.date] | pd.Series | None,
    n_trials: int,
    # R9(a) STAGED, INACTIVE (LOCK-035 amendment 002 D4; FUGU scoped exception
    # of 2026-07-19 lines 124-128). Per-event (``dsr.TRIAL_SHARPE_UNITS``)
    # Sharpes of the trials actually searched, plus their MANDATORY unit tags.
    # All three None -> sigma_SR = sr_std (estimation noise): today's behaviour
    # and the golden-pinned default, byte-identical. The tags are DATA carried
    # from the caller, never synthesized here, so a populator that supplies an
    # array without tagging it fails CLOSED inside
    # ``dsr.assert_trial_sharpe_units``. Activation is gated on the DF-6
    # sigma_trial precondition, the ``config/sigma_sr_empirical.yaml`` seam, and
    # a further LOCK amendment. No LOCK-027 ship-rule constant is touched.
    trial_sharpes: Sequence[float] | _FloatArray | None = None,
    trial_sharpes_units: str | None = None,
    trial_sharpes_periods_per_year: float | None = None,
) -> Delta1Verdict:
    """LOCK-027 §2/§3/§4 delta-1 OOS confirmatory verdict on the conservative
    ``net_stopfill`` column: minBTL/UNDERPOWERED power gate, the (drift-null,
    supplied by Stage-A) binomial, and the delta-1 economics (mean > 0 AND
    √(events/yr) Sharpe > 1.0 AND DSR > 0.95)."""
    arr = _finite(net_stopfill)
    n = int(arr.size)
    epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR
    mean = float(arr.mean()) if n else float("nan")
    net_sharpe, sharpe_legacy252 = _annualized_sharpe(arr, epy)
    hit = float(np.mean(arr > 0.0)) if n else float("nan")
    dsr = (
        float(
            deflated_sharpe(
                pd.Series(arr),
                trial_count=n_trials,
                kurtosis_method="pearson",
                trial_sharpes=trial_sharpes,
                trial_sharpes_units=trial_sharpes_units,
                trial_sharpes_periods_per_year=trial_sharpes_periods_per_year,
            )
        )
        if n >= STAGE_A_MIN_EVENTS
        else float("nan")
    )
    min_btl_events = false_strategy_min_backtest_length(
        n_trials=n_trials, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy
    )
    underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events)
    crit_binom = bool(np.isfinite(binom_p) and binom_p < BINOM_ALPHA)
    crit_delta1 = bool(
        np.isfinite(mean)
        and mean > 0.0
        and np.isfinite(net_sharpe)
        and net_sharpe > SHIP_SHARPE_MIN
        and np.isfinite(dsr)
        and dsr > SHIP_DSR_MIN
    )
    if underpowered:
        verdict = "UNDERPOWERED"
    elif crit_binom and crit_delta1:
        verdict = "SURVIVE"
    else:
        verdict = "FAIL"
    return Delta1Verdict(
        n_events=n,
        n_trials=n_trials,
        mean_net=mean,
        net_sharpe=net_sharpe,
        sharpe_legacy252=sharpe_legacy252,
        hit_rate=hit,
        dsr=dsr,
        events_per_year=epy,
        min_btl_events=min_btl_events,
        crit_binom=crit_binom,
        crit_delta1=crit_delta1,
        underpowered=underpowered,
        verdict=verdict,
    )
