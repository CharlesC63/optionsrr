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
  and path-IC N/A-by-design rather than ``NaN → FAIL``. The Sharpe is computed on
  the calendar-day-aggregated series and HAC-annualized (see D1 below); the
  per-event ``√(events/year)`` reading is retained as a published diagnostic.
* **Delta-1 OOS verdict (§2/§3/§4):** minBTL/UNDERPOWERED + drift-null binomial +
  the conservative ``net_stopfill`` (true stop-level fill) column.
* **Paper protocol (§5):** the Wilson-80 %-upper-bound kill rule.

# ---- D1 (STAGED LOCK-027 amendment 001): SIZE of the Sharpe statistic ----

Both gate legs previously annualized the **per-event** net-P&L series by
``mean/std * sqrt(events_per_year)``, which treats every concurrent event as an
independent observation. On this fund's own event geometry — ~20 correlated
mega-cap legs opened per session, held 3–7 sessions — that assumption is
violated by roughly an order of magnitude, and the statistic is correspondingly
too large. MEASURED on PURE NOISE (true annualized Sharpe exactly 0) at
20 events/day, within-day correlation 0.6, 3–7-day holds, 251 business days,
400 draws: the null standard deviation of the implied t-statistic is **7.47**
(1.00 is correctly sized) and **45.5 %** of noise draws report an annualized
Sharpe above ``SHIP_SHARPE_MIN``.

D1 repairs the SIZE of the statistic and touches no threshold:

* **D1.1** both legs SUM all events sharing a trade date into a calendar-day
  series before computing ``net_sharpe`` / ``sharpe_legacy252`` / ``dsr``
  (:func:`calendar_day_aggregate`). Same-day cross-sectional concurrency is
  handled EXACTLY by the summation — no correlation assumption is made.
* **D1.2** the annualized Sharpe is
  ``sqrt(trade_dates_per_year) * mean(daily) / sqrt(LRV)`` where ``LRV`` is the
  Newey-West Bartlett long-run variance of the daily series at bandwidth
  ``L = 2 * H_max``. It REUSES :func:`newey_west_tstat`
  (:func:`hac_annualized_sharpe`); nothing is reimplemented. The amendment
  states this basis as a literal ``sqrt(252)``, which is correct exactly when
  the campaign trades every session — the dense geometry D1 was written for. On
  the sparse half of the fund's own campaign mix a literal 252 would OVER-state
  the Sharpe by ``sqrt(252 * span_years / n_trade_dates)``, MEASURED at 1.649x
  on an 86-trade-date OOS year. :func:`hac_annualized_sharpe` documents the
  measurement and the substitution.
* **D1.3** ``H_max`` is the campaign's PRE-REGISTERED maximum holding horizon in
  trading days, plumbed from the hypothesis through ``CampaignResult`` into both
  legs. It is never fitted from the data. Campaigns that declare none resolve to
  :data:`DEFAULT_H_MAX_TRADING_DAYS` (see that constant for the measurement that
  chose it).
* **D1.4** ``dsr.deflated_sharpe`` receives the AGGREGATED daily series, so its
  ``(T − 1)`` denominator counts trading days rather than concurrent events.
  Because ``deflated_sharpe`` requires ``T >= 30``, the
  ``STAGE_A_MIN_EVENTS`` minimum-observations precondition now also applies to
  the trade-date count; a series with enough events but too few distinct trade
  dates is UNDERPOWERED (reported, no FAIL, no cemetery), never FAIL.
  D1.4's "no change to ``dsr.py``" clause is SUPERSEDED by the STAGED
  amendment 003 (below): the daily series of a multi-day-hold campaign is
  daily but not independent, and the un-HAC'd DSR was measured passing pure
  noise 23–40 % (amendment-001 §3a named this the required follow-up).

# ---- STAGED LOCK-027 amendment 003: the DSR leg on the SAME HAC basis ----

Both gate legs now pass ``hac_lag = L = 2 * H_max`` into ``deflated_sharpe``,
which standardizes its observed Sharpe by the SAME Newey-West Bartlett
long-run variance the amendment-001 Sharpe leg annualizes by (one estimator,
one home: ``optionsr.lib.afml.hac.bartlett_long_run_variance``). The DSR's
``observed_sr`` is therefore EXACTLY ``net_sharpe / sqrt(trade_dates_per_year)``
— the Sharpe leg's own statistic in per-trade-date units — and its BLdP eq.-9
variance keeps its form, evaluated at that statistic with the daily-series
skew/kurtosis and ``T`` = distinct trade dates. Under the true-Sharpe-0 null
this makes the DSR probit correctly sized (measured in the amendment-003
record §2). The ``< 30`` trade-date UNDERPOWERED routing (D1.4(a)) is
unchanged. No threshold moves: ``SHIP_DSR_MIN`` stays 0.95 and the bandwidth
is the D1.2/D1.3 ``L`` already pre-registered per campaign — no new constant
anywhere.
* **D1.5** both result dataclasses publish ``h_max``, ``hac_lag`` (``L``),
  ``n_trade_dates``, the naive ``sqrt(events/yr)`` Sharpe, the HAC Sharpe and
  their RATIO. A ratio far from 1.0 is the campaign telling the reader how much
  of its apparent edge was concurrency.

**No LOCK-027 §7 constant moves.** ``SHIP_SHARPE_MIN``, ``SHIP_DSR_MIN``,
``SHIP_AUC_MIN``, ``SHIP_PATH_IC_MIN``, ``STAGE_A_MIN_EVENTS``, ``BINOM_ALPHA``
and ``TRADING_DAYS_YEAR`` keep their pre-registered values; D1 changes the
STATISTIC those thresholds are applied to, never a threshold. The amendment that
authorises this is STAGED and UNRATIFIED at the time of writing.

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
from optionsr.lib.afml.hac import bartlett_long_run_variance
from optionsr.lib.afml.minbtl import false_strategy_min_backtest_length

__all__ = [
    "BH_FDR_Q",
    "BINOM_ALPHA",
    "DEFAULT_H_MAX_TRADING_DAYS",
    "SHIP_AUC_MIN",
    "SHIP_DSR_MIN",
    "SHIP_PATH_IC_MIN",
    "SHIP_SHARPE_MIN",
    "STAGE_A_MIN_EFFECT_BPS",
    "STAGE_A_MIN_EVENTS",
    "STAGE_A_MIN_TSTAT",
    "TRADING_DAYS_YEAR",
    "DailyAggregate",
    "Delta1Verdict",
    "StageACellScreen",
    "StageBGateResult",
    "benjamini_hochberg",
    "calendar_day_aggregate",
    "delta1_oos_verdict",
    "drift_null_prob",
    "events_per_year",
    "finalize_stage_a_grid",
    "hac_annualized_sharpe",
    "max_overlapping_holds",
    "newey_west_tstat",
    "paper_protocol_kill",
    "resolve_hac_bandwidth",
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
    ``nan`` for fewer than two finite points or zero variance.

    The long-run variance itself lives in ONE place —
    :func:`optionsr.lib.afml.hac.bartlett_long_run_variance` (extracted from
    this function's body, byte-identical numerics, STAGED amendment 003) — so
    the DSR leg can standardize by the SAME estimator this leg annualizes by.
    """
    a = _finite(x)
    n = int(a.size)
    if n < 2:
        return float("nan")
    lrv = bartlett_long_run_variance(a, lag)
    if not np.isfinite(lrv):
        return float("nan")
    se = math.sqrt(lrv / n)
    if se == 0.0:
        return float("nan")
    return float(a.mean()) / se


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
    """(√(events/yr) Sharpe, √252 Sharpe) of ``arr``. Both NaN if std == 0.

    D1 NOTE: this is the NAIVE iid annualization. It is retained because D1.5
    requires the naive reading to be published next to the HAC one so the ratio
    of the two can be read off the record. It no longer decides anything —
    :func:`hac_annualized_sharpe` on the calendar-day-aggregated series does.
    """
    if arr.size < 2:
        return float("nan"), float("nan")
    mean = float(arr.mean())
    std = float(arr.std(ddof=1))
    if std <= 0.0:
        return float("nan"), float("nan")
    return mean / std * math.sqrt(epy), mean / std * math.sqrt(TRADING_DAYS_YEAR)


# --- D1: calendar-day aggregation + HAC annualization (STAGED amendment 001) --

#: D1.3 fallback maximum holding horizon, in TRADING DAYS, for a campaign whose
#: pre-registration declares no ``h_max``. It sets the Newey-West Bartlett
#: bandwidth ``L = 2 * H_max`` used to annualize the calendar-day series.
#:
#: **This is a variance-estimator bandwidth, not a ship-rule threshold.** It sets
#: no pass/fail level and appears in no comparison against a metric; the LOCK-027
#: §7 pre-registered constants above are untouched by it and by D1 generally.
#:
#: **Chosen by measurement, not by assertion, and the naive intuition is wrong.**
#: A LARGER default is NOT automatically more conservative: once ``L`` grows
#: relative to the sample the Bartlett long-run-variance estimate becomes noisy
#: and the statistic's size DEGRADES again. Measured null standard deviation of
#: ``newey_west_tstat`` on the calendar-day series of a pure-noise panel (251
#: business days, 20 names/day, within-day correlation 0.6, 600 draws, seed
#: 20260728; 1.000 == correctly sized):
#:
#:     true hold |  H=1   H=3   H=5  H=10  H=21  H=42  H=63
#:     ----------+------------------------------------------
#:          1    | 1.081 1.110 1.136 1.195 1.332 1.593 1.856
#:          3    | 1.302 1.202 1.200 1.238 1.367 1.630 1.897
#:          5    | 1.576 1.289 1.255 1.273 1.393 1.659 1.931
#:        3-7    | 1.468 1.159 1.106 1.102 1.202 1.455 1.708
#:         10    | 2.180 1.574 1.405 1.355 1.446 1.710 1.984
#:         21    | 3.260 2.254 1.896 1.586 1.579 1.830 2.120
#:         42    | 4.961 3.368 2.780 2.190 1.874 2.071 2.402
#:
#: The four holding-period books of ``docs/sleeves/catalog.md`` span intraday
#: (H0) to 2-8 weeks (H3, i.e. ~10-40 trading days), so the default must behave
#: over true holds 1..42. Over that range the WORST-CASE null sd is 1.874 at
#: H=21, against 2.190 at H=10, 2.071 at H=42 and 4.961 at H=1: **21 is the
#: minimax choice** and is also one calendar month, the standard options
#: management horizon. Nothing here is fitted to any campaign's realized returns.
DEFAULT_H_MAX_TRADING_DAYS = 21


@dataclass(frozen=True)
class DailyAggregate:
    """The D1.1 calendar-day-aggregated net-P&L series and its provenance.

    ``aggregated`` is False when the series could NOT be grouped by trade date —
    no ``event_times``, a length mismatch against the P&L array, or an
    unparseable timestamp. In that case ``daily_pnl`` is the finite per-event
    series unchanged and ``n_trade_dates == n_events``: the gate then behaves as
    if every event were its own trade date, which is the pre-D1 reading. The
    flag is PUBLISHED on both verdicts so that degradation is visible in the
    record rather than silent.
    """

    daily_pnl: _FloatArray
    n_trade_dates: int
    n_events: int
    aggregated: bool
    #: Trade dates per calendar year, measured first-date-to-last-date on the
    #: aggregated series exactly as :func:`events_per_year` measures events. This
    #: is the annualization basis of :func:`hac_annualized_sharpe`; see that
    #: function for why it is NOT a hardcoded 252.
    trade_dates_per_year: float = TRADING_DAYS_YEAR


def calendar_day_aggregate(
    net_pnls: Sequence[float] | _FloatArray,
    event_times: Sequence[dt.datetime | dt.date] | pd.Series | None,
) -> DailyAggregate:
    """D1.1 — SUM all finite net-P&L values sharing a trade date.

    Cross-sectional concurrency (N legs opened the same session on correlated
    names) is handled EXACTLY by this summation: the day's P&L is simply the
    day's P&L, and no correlation is assumed, estimated or fitted. Multi-day
    overlap is NOT handled here — that is what the HAC term of
    :func:`hac_annualized_sharpe` is for.

    Dates are ``pandas``-normalised (midnight), so intraday timestamps on the
    same session collapse together. The returned series is ordered by date.
    """
    a = np.asarray(net_pnls, dtype=np.float64).ravel()
    finite = np.isfinite(a)
    vals: _FloatArray = a[finite]
    n_events = int(vals.size)
    if event_times is None or n_events == 0:
        return DailyAggregate(vals, n_events, n_events, False, TRADING_DAYS_YEAR)
    ts = pd.to_datetime(pd.Series(list(event_times)), errors="coerce")
    if int(ts.size) != int(a.size):
        # Cannot align timestamps to P&L rows -> refuse to guess. Reported.
        return DailyAggregate(vals, n_events, n_events, False, TRADING_DAYS_YEAR)
    kept = ts.to_numpy()[finite]
    days = pd.Series(kept)
    if bool(days.isna().any()):
        # An unparseable trade date is a data defect; do not silently drop the
        # row and do not silently mis-bucket it. Report the degradation instead.
        return DailyAggregate(vals, n_events, n_events, False, TRADING_DAYS_YEAR)
    keys = (
        days.dt.tz_localize(None).dt.normalize() if days.dt.tz is not None else days.dt.normalize()
    )
    grouped = pd.Series(vals).groupby(keys.to_numpy(), sort=True).sum()
    daily: _FloatArray = grouped.to_numpy(dtype=np.float64)
    # REUSE ``events_per_year`` on the DISTINCT TRADE DATES so the daily series
    # is annualized by the same first-to-last / 365.25 rule, with the same
    # degenerate-span fallback, that LOCK-027 section 3 already ratified for the
    # per-event series.
    dpy = events_per_year(pd.Series(grouped.index))
    return DailyAggregate(daily, int(daily.size), n_events, True, float(dpy))


def resolve_hac_bandwidth(h_max: int | None) -> tuple[int, int]:
    """D1.3 — ``(H_max, L)`` for a campaign's declared maximum holding horizon.

    ``h_max`` is the PRE-REGISTERED maximum hold in TRADING DAYS (target DTE plus
    the management-hold buffer), carried on the campaign. ``None`` resolves to
    :data:`DEFAULT_H_MAX_TRADING_DAYS`; the choice is therefore always explicit
    and always visible on the verdict. ``L = 2 * H_max`` per D1.2.

    Raises:
        ValueError: if a value is declared and is not a positive integer. A
            campaign that declares nonsense fails CLOSED rather than silently
            inheriting the default.
    """
    if h_max is None:
        h = DEFAULT_H_MAX_TRADING_DAYS
    else:
        h = int(h_max)
        if h < 1:
            raise ValueError(
                f"h_max must be a positive number of TRADING DAYS, got {h_max!r}. "
                "Pass None to accept the pre-registered default "
                f"({DEFAULT_H_MAX_TRADING_DAYS})."
            )
    return h, 2 * h


def hac_annualized_sharpe(
    daily: Sequence[float] | _FloatArray,
    lag: int,
    periods_per_year: float = TRADING_DAYS_YEAR,
) -> float:
    """D1.2 — ``sqrt(periods_per_year) * mean(daily) / sqrt(LRV)`` at Bartlett ``lag``.

    REUSES :func:`newey_west_tstat`, which already computes exactly this
    Newey-West (1987) Bartlett long-run variance: it returns
    ``mean / sqrt(LRV / n)``, so the annualized Sharpe is that t multiplied by
    ``sqrt(periods_per_year / n)``. Nothing is reimplemented here and no
    constant is introduced. Returns NaN wherever ``newey_west_tstat`` does
    (fewer than two finite points, or zero variance).

    **Why ``periods_per_year`` is the MEASURED trade-date rate and not a hardcoded
    252.** The amendment's OPERATIVE D1.2/D1.2(a) clause states exactly this
    measured rate (the PARENT redraft's literal ``sqrt(252)`` basis is struck
    there as superseded — the ratified formula IS this implementation). A
    literal-252 formula is the annualized Sharpe only when ``daily`` is a
    COMPLETE trading-session series — i.e. when the campaign has a P&L row for
    every session. :func:`calendar_day_aggregate` produces one row per ACTIVE trade
    date, because those are the only dates ``event_times`` carries. Applying a
    literal 252 to an active-dates-only series annualizes a sparse campaign as
    though it traded every session, which OVER-states its Sharpe by
    ``sqrt(252 * span_years / n_trade_dates)``.

    That is not hypothetical. MEASURED on an 86-event / 86-trade-date OOS year
    (86 is one of the OOS event counts in the campaign-artifact census the
    amendment's F5 cites), span 0.9281y: the literal-252 reading annualizes by
    **1.649x** more than the trade-date rate — a NEW inflation of exactly the
    kind D1 exists to remove, on the sparse half of the fund's own campaign mix.

    Passing the measured rate ``n_trade_dates / span_years`` fixes that and is
    NOT a weakening: for a session-dense campaign (the ~20-events-per-session
    geometry D1 was written for) the measured rate IS ~252, so the statistic is
    the parent redraft's formula verbatim; for a sparse campaign it degrades
    continuously to the
    ``sqrt(events/yr)`` basis LOCK-027 section 3 already ratified. It can never
    exceed the naive statistic's own annualization factor, because distinct
    trade dates can never outnumber events.
    """
    a = _finite(daily)
    n = int(a.size)
    if n < 2:
        return float("nan")
    t = newey_west_tstat(a, lag)
    if not np.isfinite(t):
        return float("nan")
    ppy = float(periods_per_year)
    if not math.isfinite(ppy) or ppy <= 0.0:
        ppy = TRADING_DAYS_YEAR
    return float(t) * math.sqrt(ppy / n)


def _concurrency_ratio(naive: float, hac: float) -> float:
    """D1.5 — naive ÷ HAC Sharpe. NaN when either leg is non-finite or HAC is 0.

    Far from 1.0 == the campaign is telling the reader how much of its apparent
    edge was concurrency rather than edge.
    """
    if not (np.isfinite(naive) and np.isfinite(hac)) or hac == 0.0:
        return float("nan")
    return float(naive) / float(hac)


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
    net_sharpe: float  # D1.2: HAC-annualized on the calendar-day series
    sharpe_legacy252: float  # D1.1: √252 on the calendar-day series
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
    # --- D1.5 published diagnostics (defaulted so no caller breaks) ----------
    h_max: int = DEFAULT_H_MAX_TRADING_DAYS
    hac_lag: int = 2 * DEFAULT_H_MAX_TRADING_DAYS
    h_max_declared: bool = False
    n_trade_dates: int = 0
    #: Trade dates per calendar year — the D1.2 annualization basis actually used.
    trade_dates_per_year: float = TRADING_DAYS_YEAR
    calendar_aggregated: bool = False
    #: The pre-D1 √(events/yr) per-event reading, published for comparison only.
    sharpe_naive_events: float = float("nan")
    #: ``sharpe_naive_events / net_sharpe`` — how much apparent edge was concurrency.
    concurrency_ratio: float = float("nan")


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
    # D1.3 (STAGED amendment 001): the campaign's PRE-REGISTERED maximum holding
    # horizon in TRADING DAYS. Never fitted; None -> DEFAULT_H_MAX_TRADING_DAYS,
    # and which of the two was used is published on the result.
    h_max: int | None = None,
) -> StageBGateResult:
    """LOCK-027 §2/§3 Stage-B advancement gate.

    Four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net
    Sharpe > 1.0) evaluated only when ``n_events ≥ minBTL``; below that the
    verdict is UNDERPOWERED (no FAIL, no cemetery). Constant-edge cells declare
    AUC/path-IC N/A-by-design.

    D1 (STAGED amendment 001): ``net_sharpe`` / ``sharpe_legacy252`` / ``dsr``
    are computed on the CALENDAR-DAY-AGGREGATED series (D1.1/D1.4) and the
    annualization is Newey-West HAC at ``L = 2 * h_max`` (D1.2). The pre-D1
    per-event √(events/yr) reading survives as ``sharpe_naive_events`` and their
    ratio as ``concurrency_ratio`` (D1.5). ``events_per_year`` and
    ``min_btl_events`` are UNCHANGED — they still read the per-event series, so
    the minBTL span precondition is byte-identical to pre-D1.

    Amendment 003 (STAGED): the DSR is standardized by the same Bartlett
    long-run variance (``hac_lag = L`` forwarded into ``deflated_sharpe``), so
    both delta-1 economics legs now read one statistic on one basis."""
    pnl = np.asarray(net_pnls, dtype=np.float64).ravel()
    e_all = np.asarray(edges, dtype=np.float64).ravel()
    finite = np.isfinite(pnl)
    arr = pnl[finite]
    edge = e_all[finite] if e_all.size == pnl.size else _finite(edges)
    n = int(arr.size)

    epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR
    na_edge = _constant_edge(edge)
    h_used, hac_lag = resolve_hac_bandwidth(h_max)
    agg = calendar_day_aggregate(pnl, event_times)
    daily = agg.daily_pnl
    n_days = agg.n_trade_dates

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
            h_max=h_used,
            hac_lag=hac_lag,
            h_max_declared=h_max is not None,
            n_trade_dates=0,
            trade_dates_per_year=agg.trade_dates_per_year,
            calendar_aggregated=agg.aggregated,
            sharpe_naive_events=float("nan"),
            concurrency_ratio=float("nan"),
        )

    mean_pnl = float(arr.mean())
    std = float(arr.std(ddof=1)) if n > 1 else float("nan")
    sharpe_naive_events, _ = _annualized_sharpe(arr, epy)
    net_sharpe = hac_annualized_sharpe(daily, hac_lag, agg.trade_dates_per_year)
    _, sharpe_legacy252 = _annualized_sharpe(daily, TRADING_DAYS_YEAR)
    concurrency_ratio = _concurrency_ratio(sharpe_naive_events, net_sharpe)
    ci = 1.96 * std / math.sqrt(n) if (n > 0 and np.isfinite(std)) else float("nan")

    if na_edge:
        auc = float("nan")
        path_ic = float("nan")
    else:
        wins = (arr > 0).astype(int)
        path_rho, _ = spearmanr(edge, arr)
        path_ic = float(path_rho) if np.isfinite(path_rho) else float("nan")
        auc = _auc(wins, edge) if wins.min() != wins.max() else float("nan")

    # D1.4: the DSR reads the AGGREGATED daily series, so its (T-1) denominator
    # counts trading days rather than concurrent events. ``deflated_sharpe``
    # requires T >= 30, so the STAGE_A_MIN_EVENTS minimum-observations
    # precondition now also applies to the trade-date count. No new constant.
    # Amendment 003 (STAGED): the DSR standardizes by the SAME Bartlett
    # long-run variance the Sharpe leg annualizes by (``hac_lag = L``), so its
    # observed_sr is exactly ``net_sharpe / sqrt(trade_dates_per_year)``.
    dsr = (
        float(
            deflated_sharpe(
                pd.Series(daily),
                trial_count=n_study,
                kurtosis_method="pearson",
                hac_lag=hac_lag,
                trial_sharpes=trial_sharpes,
                trial_sharpes_units=trial_sharpes_units,
                trial_sharpes_periods_per_year=trial_sharpes_periods_per_year,
            )
        )
        if (n >= STAGE_A_MIN_EVENTS and n_days >= STAGE_A_MIN_EVENTS)
        else float("nan")
    )
    min_btl_events = false_strategy_min_backtest_length(
        n_trials=n_study, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy
    )

    underpowered = bool(
        n < STAGE_A_MIN_EVENTS
        or n_days < STAGE_A_MIN_EVENTS
        or n < min_btl_events
        or not np.isfinite(dsr)
    )
    diagnostics: dict[str, object] = {
        "h_max": h_used,
        "hac_lag": hac_lag,
        "h_max_declared": h_max is not None,
        "n_trade_dates": n_days,
        "trade_dates_per_year": agg.trade_dates_per_year,
        "calendar_aggregated": agg.aggregated,
        "sharpe_naive_events": sharpe_naive_events,
        "concurrency_ratio": concurrency_ratio,
    }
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
            **diagnostics,  # type: ignore[arg-type]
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
        **diagnostics,  # type: ignore[arg-type]
    )


# --- Delta-1 OOS verdict (LOCK-027 §2/§3/§4) ---------------------------------


@dataclass(frozen=True)
class Delta1Verdict:
    n_events: int
    n_trials: int
    mean_net: float
    net_sharpe: float  # D1.2: HAC-annualized on the calendar-day net_stopfill series
    sharpe_legacy252: float  # D1.1: √252 on the calendar-day series
    hit_rate: float
    dsr: float
    events_per_year: float
    min_btl_events: float
    crit_binom: bool
    crit_delta1: bool
    underpowered: bool
    verdict: str  # "SURVIVE" | "FAIL" | "UNDERPOWERED"
    # --- D1.5 published diagnostics (defaulted so no caller breaks) ----------
    h_max: int = DEFAULT_H_MAX_TRADING_DAYS
    hac_lag: int = 2 * DEFAULT_H_MAX_TRADING_DAYS
    h_max_declared: bool = False
    n_trade_dates: int = 0
    #: Trade dates per calendar year — the D1.2 annualization basis actually used.
    trade_dates_per_year: float = TRADING_DAYS_YEAR
    calendar_aggregated: bool = False
    #: The pre-D1 √(events/yr) per-event reading, published for comparison only.
    sharpe_naive_events: float = float("nan")
    #: ``sharpe_naive_events / net_sharpe`` — how much apparent edge was concurrency.
    concurrency_ratio: float = float("nan")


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
    # D1.3 (STAGED amendment 001): the campaign's PRE-REGISTERED maximum holding
    # horizon in TRADING DAYS. Never fitted; None -> DEFAULT_H_MAX_TRADING_DAYS,
    # and which of the two was used is published on the verdict.
    h_max: int | None = None,
) -> Delta1Verdict:
    """LOCK-027 §2/§3/§4 delta-1 OOS confirmatory verdict on the conservative
    ``net_stopfill`` column: minBTL/UNDERPOWERED power gate, the (drift-null,
    supplied by Stage-A) binomial, and the delta-1 economics (mean > 0 AND
    annualized Sharpe > 1.0 AND DSR > 0.95).

    D1 (STAGED amendment 001): ``net_sharpe`` / ``sharpe_legacy252`` / ``dsr``
    are computed on the CALENDAR-DAY-AGGREGATED ``net_stopfill`` series
    (D1.1/D1.4) and annualized by Newey-West HAC at ``L = 2 * h_max`` (D1.2).
    ``mean_net`` and ``hit_rate`` stay per-event (``mean`` has the same sign
    either way, so the ``mean > 0`` leg is unchanged). ``events_per_year`` and
    ``min_btl_events`` are UNCHANGED — the minBTL span precondition is
    byte-identical to pre-D1; relaxing it is D3 of the amendment and is NOT
    implemented here.

    Amendment 003 (STAGED): the DSR is standardized by the same Bartlett
    long-run variance (``hac_lag = L`` forwarded into ``deflated_sharpe``), so
    both delta-1 economics legs now read one statistic on one basis."""
    arr = _finite(net_stopfill)
    n = int(arr.size)
    epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR
    mean = float(arr.mean()) if n else float("nan")
    h_used, hac_lag = resolve_hac_bandwidth(h_max)
    agg = calendar_day_aggregate(net_stopfill, event_times)
    daily = agg.daily_pnl
    n_days = agg.n_trade_dates
    sharpe_naive_events, _ = _annualized_sharpe(arr, epy)
    net_sharpe = hac_annualized_sharpe(daily, hac_lag, agg.trade_dates_per_year)
    _, sharpe_legacy252 = _annualized_sharpe(daily, TRADING_DAYS_YEAR)
    concurrency_ratio = _concurrency_ratio(sharpe_naive_events, net_sharpe)
    hit = float(np.mean(arr > 0.0)) if n else float("nan")
    # D1.4: the DSR reads the AGGREGATED daily series (T-1 counts trading days).
    # Amendment 003 (STAGED): standardized by the SAME Bartlett long-run
    # variance the Sharpe leg annualizes by (``hac_lag = L``).
    dsr = (
        float(
            deflated_sharpe(
                pd.Series(daily),
                trial_count=n_trials,
                kurtosis_method="pearson",
                hac_lag=hac_lag,
                trial_sharpes=trial_sharpes,
                trial_sharpes_units=trial_sharpes_units,
                trial_sharpes_periods_per_year=trial_sharpes_periods_per_year,
            )
        )
        if (n >= STAGE_A_MIN_EVENTS and n_days >= STAGE_A_MIN_EVENTS)
        else float("nan")
    )
    min_btl_events = false_strategy_min_backtest_length(
        n_trials=n_trials, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy
    )
    # D1.4 consequence: too few DISTINCT TRADE DATES is a
    # not-enough-observations refusal, so it routes to UNDERPOWERED (reported,
    # no FAIL, no cemetery row) exactly as too few events already does. It must
    # NOT fall through to FAIL via the non-finite DSR.
    underpowered = bool(n < STAGE_A_MIN_EVENTS or n_days < STAGE_A_MIN_EVENTS or n < min_btl_events)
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
        h_max=h_used,
        hac_lag=hac_lag,
        h_max_declared=h_max is not None,
        n_trade_dates=n_days,
        trade_dates_per_year=agg.trade_dates_per_year,
        calendar_aggregated=agg.aggregated,
        sharpe_naive_events=sharpe_naive_events,
        concurrency_ratio=concurrency_ratio,
    )
