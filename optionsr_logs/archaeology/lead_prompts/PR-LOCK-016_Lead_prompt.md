# PR-LOCK-016 — Lead Prompt: Confluence-Grade Promotion Gate Ratification

**Status:** Ready to execute (post LOCK-014 merge; sequence: 012 → 014 → **016** → 010/011/013 → 009). Note: LOCK-015 was taken by Phase 9 PR-Q.4 (MarketState v1.2.0 additive bump), so this promotion-gate ratification moved to LOCK-016.
**Estimated effort:** 1 session, ~3–4 hours
**Risk:** Medium — establishes the gate every future strategy must pass
**Approval gate:** Per-PR approval per standing rules

---

## Mission

Ratify **LOCK-016** from `OptionsRR_Strategy_Research_v2.0.pdf` (Part 5, with code on pp. 98–102): the confluence-grade promotion gate governing `paper → current_paper → current_live` for every strategy sleeve.

This PR delivers:
1. The LOCK-016 governance markdown.
2. The shared CPCV + ship-rule module (`src/optionsr/promotion/`) that produces the four-metric dict every strategy will consume.
3. The promotion-gate enforcement function.
4. Tests.

**Triage corrections applied:**
- **Four metrics enumerated** from PDF pp. 101–102 `check_promotion_eligibility`: `auc ≥ 0.55`, `path_ic ≥ 0.04`, `dsr ≥ 0.95`, `post_cost_sharpe ≥ 1.0`. DSR (Deflated Sharpe Ratio) is the AFML-chosen overfitting corrector — NOT PSR or PBO.
- **Escape-hatch clause added** for non-VRP payoff profiles (e.g., correlation-premium strategies) to avoid retroactive amendment when DISP arrives.
- **Trial-count field** added to strategy registry so DSR can be calibrated.
- **CPCV parameters fixed** at module level: 6 splits × 2 groups (per memo §3.2), not per-strategy discretion.

---

## Why this LOCK matters

Strategy 005 (VRP-IC-Index, #2 build priority, 2-week build) is the first triple-stack candidate. It cannot ship `current_live` until the gate exists and the metric module is in place. Building the shared CPCV + ship-rule module here (instead of as bespoke per-strategy wiring) prevents proliferation of subtly inconsistent metric implementations.

---

## Branch + commit hygiene

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main
git pull
git checkout -b lock-016-promotion-gate
```

**Commit message:**
```
LOCK-016: ratify confluence-grade promotion gate + shared CPCV/ship-rule module

- Promotion gate: paper → current_paper → current_live by stack-grade
- Four ship-rule metrics: AUC, path_ic, DSR, post_cost_sharpe
- Shared CPCV module (6 splits × 2 groups, fixed per memo §3.2)
- DSR with trial-count input from strategy registry
- Escape-hatch clause for non-VRP payoff profiles
- Path-IC standardized at 5-bar horizon

Refs: Research_Memo_v2.0 Part 5 §LOCK-016 + pp.98-102 code;
AFML Ch. 7 (CPCV), Ch. 8 (DSR), Bailey-López de Prado 2014
```

**Standing rules:** no `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`, leave formatter drift, wait for "merge it".

---

## Files to create / modify

### 1. `docs/locks/LOCK-016_promotion_gate.md` (NEW)

```markdown
# LOCK-016 — Confluence-Grade Promotion Gate

**Status:** RATIFIED
**Ratified:** <YYYY-MM-DD>
**Source:** OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-016,
implementation on pp. 98–102
**Methodology basis:** AFML Ch. 7 (CPCV), Ch. 8 (DSR);
Bailey & López de Prado (2014) for history floor

## 1. Rule

Every strategy traverses promotion stages:

```
paper → current_paper → current_live
```

Promotion eligibility is determined by (a) declared confluence grade
(single / double / triple / four-stack) and (b) four ship-rule metrics
computed via the shared CPCV module.

## 2. Promotion table

| Grade | Max status | Ship-rule requirement | Min history (trading days) |
|---|---|---|---|
| Single-layer | current_paper (benchmark only) | AUC ≥ 0.55 | 252 |
| Double-stack | current_paper | AUC ≥ 0.55 AND path_ic ≥ 0.04 | 252 |
| Triple-stack | current_live | All 4 metrics | 252 |
| Four-stack | current_live | All 4 metrics | 504 |

## 3. The four ship-rule metrics

| # | Metric | Threshold | Definition |
|---|---|---|---|
| 1 | AUC | ≥ 0.55 | Out-of-fold ROC AUC under CPCV |
| 2 | path_ic | ≥ 0.04 | Information coefficient of predicted vs realized return over 5-bar path from entry |
| 3 | DSR | ≥ 0.95 | Deflated Sharpe Ratio (Bailey & López de Prado 2014); corrects for trial count + non-Gaussian moments |
| 4 | post_cost_sharpe | ≥ 1.0 | Annualized Sharpe of net-of-cost return series |

Path-IC horizon is FIXED at 5 bars (1 trading week for daily strategies,
1 trading hour for hourly, etc.) to prevent per-strategy gaming.

## 4. Shared CPCV parameters (fixed)

| Parameter | Value | Rationale |
|---|---|---|
| `n_splits` | 6 | Memo §3.2 |
| `n_test_groups` | 2 | Memo §3.2 |
| `embargo_pct` | 0.01 | 1% embargo to prevent leakage from label horizon |
| `purge` | True | Standard AFML purge |

Per-strategy CPCV parameter overrides are FORBIDDEN. Modifying these requires
a LOCK-016 amendment.

## 5. DSR calibration

DSR requires:
- **Trial count** (number of strategies tested from the same candidate pool).
  Tracked in `config/strategy_registry.yml` (see §7).
- **Higher moments** (skewness, kurtosis) computed from the actual return
  series, not Gaussian approximation. Options strategies have negative
  skewness and excess kurtosis (memo §3.1); using the Gaussian shortcut
  produces inflated DSR.

## 6. Escape-hatch clause (non-VRP payoff profiles)

A strategy whose economic structure differs materially from VRP/directional
payoffs (e.g., correlation-premium strategies, statistical-arbitrage,
event-driven) MAY petition for a sleeve-specific AUC floor.

Petition requirements:
- Written justification of why standard 0.55 AUC threshold is inappropriate.
- Alternative threshold proposal with empirical evidence (literature or
  prior backtest).
- Other three metrics (path_ic, DSR, post_cost_sharpe) remain UNCHANGED.

Approval: Board quorum review on the strategy's ratification PR. NO full
LOCK-016 amendment required.

Recorded in `config/strategy_registry.yml` under `auc_threshold_override`.

## 7. Strategy registry

`config/strategy_registry.yml`:

```yaml
version: 1
governance: LOCK-016
trial_count: <N>  # Total strategies tested from candidate pool; updated each addition

strategies:
  strategy_005_vrp_ic_index:
    sleeve: D
    grade: triple_stack
    status: paper
    priority: 2
    declared_features: [...]  # cross-references feature_slots.yml from LOCK-014
    promotion_log:
      - {date: 2026-MM-DD, from: planned, to: paper, reason: build_started}
    auc_threshold_override: null  # null = use default 0.55
    ship_rule_results:
      auc: null
      path_ic: null
      dsr: null
      post_cost_sharpe: null
      computed_at: null

  # ...
```

`trial_count` is incremented every time a strategy is added to the registry,
regardless of final status. This is the input to the DSR deflation.

## 8. Promotion mechanics

The `check_promotion_eligibility(strategy_id)` function:

1. Loads strategy entry from `strategy_registry.yml`.
2. Runs (or reads cached) CPCV via the shared module.
3. Computes 4 metrics.
4. Applies AUC override if present.
5. Returns `(promotable: bool, max_status: str, failures: list[str])`.

A strategy MUST NOT be promoted to a higher status until
`check_promotion_eligibility` returns `promotable=True` for that status.

## 9. History feasibility

S3 hydration (2016-05 → 2026-05, 16,351 ok parquets) satisfies:
- 252d minimum: trivially
- 504d minimum: trivially

For four-stack strategies on sparse signals (e.g., capitulation events),
empirical sample-size-per-CPCV-fold validation is required at backtest time.
AFML Ch. 11 minimum: 30 positive samples per fold. The shared CPCV module
emits a warning if any fold has < 30 samples; the strategy author must
either expand the universe (preferred) or accept reduced statistical power
in the promotion record.

## 10. Ordering risk acknowledgment

LOCK-016 ratifies before any qualifying strategy has a completed backtest.
This is acceptable because the gate is grade-agnostic — it defines criteria,
not strategy-specific parameters. Residual risk (DISP's actual signal
frequency may differ from memo assumptions) is mitigated by §9's fold-size
warning. The escape-hatch in §6 covers payoff-profile mismatches.

## 11. References

- AFML (López de Prado 2018), Ch. 7 (CPCV), Ch. 8 (DSR)
- Bailey & López de Prado (2014), "The Deflated Sharpe Ratio," *Journal of
  Portfolio Management* 40(5):94–107
- Harvey & Liu (2014), "Backtesting," (multiple-testing framework)
- LOCK-014 (feature cap — declares `feature_slots.yml` consumed here)
- LOCK-006 (Regime label)
- LOCK-008 (Discovery Swarm)
```

### 2. `src/optionsr/promotion/__init__.py` (NEW)

Package init exposing the public API:

```python
"""LOCK-016 promotion module — CPCV + ship-rule metrics + gate."""
from optionsr.promotion.cpcv import run_cpcv, CPCVConfig
from optionsr.promotion.metrics import (
    compute_auc,
    compute_path_ic,
    compute_dsr,
    compute_post_cost_sharpe,
    ShipRuleResults,
)
from optionsr.promotion.gate import check_promotion_eligibility, PromotionResult

__all__ = [
    "run_cpcv", "CPCVConfig",
    "compute_auc", "compute_path_ic", "compute_dsr", "compute_post_cost_sharpe",
    "ShipRuleResults",
    "check_promotion_eligibility", "PromotionResult",
]
```

### 3. `src/optionsr/promotion/cpcv.py` (NEW)

```python
"""Combinatorial Purged Cross-Validation per AFML Ch. 7."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator, Sequence
import numpy as np


@dataclass(frozen=True)
class CPCVConfig:
    """Fixed per LOCK-016 §4 — DO NOT override per strategy."""
    n_splits: int = 6
    n_test_groups: int = 2
    embargo_pct: float = 0.01
    purge: bool = True


def run_cpcv(
    timestamps: np.ndarray,
    labels: np.ndarray,
    label_horizons: np.ndarray | None = None,
    config: CPCVConfig | None = None,
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """
    Yield (train_idx, test_idx) tuples for CPCV.

    Parameters
    ----------
    timestamps : np.ndarray
        Sorted event timestamps (pandas datetime64 or int).
    labels : np.ndarray
        Binary or float labels aligned with timestamps.
    label_horizons : np.ndarray | None
        End-of-label times (for purging). If None, no purge applied beyond
        index-based separation.
    config : CPCVConfig | None
        Defaults to LOCK-016 standard. Strategy-level overrides forbidden.

    Implementation reference: AFML Ch. 7, pp. 103-117.
    """
    cfg = config or CPCVConfig()

    n = len(timestamps)
    if n < cfg.n_splits * 2:
        raise ValueError(
            f"CPCV requires ≥ {cfg.n_splits * 2} samples; got {n}"
        )

    # Build n_splits groups of contiguous indices
    group_size = n // cfg.n_splits
    groups = [
        np.arange(i * group_size, (i + 1) * group_size if i < cfg.n_splits - 1 else n)
        for i in range(cfg.n_splits)
    ]

    # All C(n_splits, n_test_groups) combinations
    from itertools import combinations
    for test_group_idx in combinations(range(cfg.n_splits), cfg.n_test_groups):
        test_idx = np.concatenate([groups[i] for i in test_group_idx])
        train_idx = np.concatenate([
            groups[i] for i in range(cfg.n_splits) if i not in test_group_idx
        ])

        if cfg.purge and label_horizons is not None:
            train_idx = _purge(train_idx, test_idx, timestamps, label_horizons)

        if cfg.embargo_pct > 0:
            embargo_size = int(n * cfg.embargo_pct)
            train_idx = _embargo(train_idx, test_idx, embargo_size, n)

        # Per LOCK-016 §9: warn if any fold has < 30 positives
        n_positives = int((labels[test_idx] > 0).sum())
        if n_positives < 30:
            import warnings
            warnings.warn(
                f"LOCK-016 §9: CPCV fold has only {n_positives} positives "
                f"(min recommended: 30). Reduced statistical power.",
                UserWarning,
            )

        yield train_idx, test_idx


def _purge(
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    timestamps: np.ndarray,
    label_horizons: np.ndarray,
) -> np.ndarray:
    """Drop train samples whose label horizon overlaps any test sample."""
    test_ts = timestamps[test_idx]
    test_horizons = label_horizons[test_idx]
    keep = np.ones(len(train_idx), dtype=bool)
    for i, idx in enumerate(train_idx):
        train_ts_i = timestamps[idx]
        train_h_i = label_horizons[idx]
        # Overlap test: label window [train_ts, train_h] intersects any test window
        overlap = (train_h_i >= test_ts.min()) & (train_ts_i <= test_horizons.max())
        if overlap:
            keep[i] = False
    return train_idx[keep]


def _embargo(
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    embargo_size: int,
    n: int,
) -> np.ndarray:
    """Drop train samples within embargo_size of any test sample boundary."""
    if embargo_size == 0:
        return train_idx
    test_set = set(test_idx.tolist())
    keep = []
    for idx in train_idx:
        # Check if any test idx is within embargo window AFTER this train idx
        in_embargo = any(
            (idx < t < idx + embargo_size) for t in test_set
        )
        if not in_embargo:
            keep.append(idx)
    return np.array(keep, dtype=train_idx.dtype)
```

### 4. `src/optionsr/promotion/metrics.py` (NEW)

```python
"""LOCK-016 ship-rule metrics."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy import stats


@dataclass(frozen=True)
class ShipRuleResults:
    auc: float
    path_ic: float
    dsr: float
    post_cost_sharpe: float

    def as_dict(self) -> dict:
        return {
            "auc": self.auc,
            "path_ic": self.path_ic,
            "dsr": self.dsr,
            "post_cost_sharpe": self.post_cost_sharpe,
        }


def compute_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """ROC AUC across all CPCV folds (pooled)."""
    from sklearn.metrics import roc_auc_score
    if len(np.unique(y_true)) < 2:
        raise ValueError("AUC requires both classes present")
    return float(roc_auc_score(y_true, y_score))


def compute_path_ic(
    predicted: np.ndarray,
    realized_path_returns: np.ndarray,
) -> float:
    """
    Spearman IC between predicted signal strength and realized 5-bar path return.

    LOCK-016 §3: horizon fixed at 5 bars.
    """
    if len(predicted) != len(realized_path_returns):
        raise ValueError("predicted and realized_path_returns length mismatch")
    if len(predicted) < 10:
        raise ValueError("path_ic requires ≥ 10 samples")
    rho, _ = stats.spearmanr(predicted, realized_path_returns)
    return float(rho) if not np.isnan(rho) else 0.0


def compute_dsr(
    sharpe_observed: float,
    n_trials: int,
    n_periods: int,
    skewness: float,
    kurtosis: float,
) -> float:
    """
    Deflated Sharpe Ratio (Bailey & López de Prado 2014).

    Returns probability that observed Sharpe exceeds the deflated threshold
    given n_trials tested from the same candidate pool.

    LOCK-016 §5: skewness/kurtosis from ACTUAL return series, not Gaussian.
    """
    # Expected maximum Sharpe under null (Bailey-López de Prado eq. 8)
    euler = 0.5772156649
    sr_max_null = (
        np.sqrt(2 * np.log(max(n_trials, 1)))
        - (np.log(np.log(max(n_trials, 1) + 1)) + np.log(4 * np.pi))
          / (2 * np.sqrt(2 * np.log(max(n_trials, 1))))
        + euler / np.sqrt(2 * np.log(max(n_trials, 1)))
    )
    # Adjust for non-Gaussian moments (eq. 9)
    sr_std_err = np.sqrt(
        (1 - skewness * sharpe_observed + (kurtosis - 1) / 4 * sharpe_observed ** 2)
        / (n_periods - 1)
    )
    z = (sharpe_observed - sr_max_null) / sr_std_err
    return float(stats.norm.cdf(z))


def compute_post_cost_sharpe(
    net_returns: np.ndarray,
    periods_per_year: int = 252,
) -> float:
    """Annualized Sharpe of net-of-cost return series."""
    if len(net_returns) < 30:
        raise ValueError("post_cost_sharpe requires ≥ 30 periods")
    mean = float(np.mean(net_returns))
    std = float(np.std(net_returns, ddof=1))
    if std == 0:
        return 0.0
    return mean / std * np.sqrt(periods_per_year)
```

### 5. `src/optionsr/promotion/gate.py` (NEW)

```python
"""LOCK-016 promotion gate."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import yaml

from optionsr.promotion.metrics import ShipRuleResults

_REGISTRY_PATH = Path("config/strategy_registry.yml")

_DEFAULT_AUC = 0.55
_PATH_IC_FLOOR = 0.04
_DSR_FLOOR = 0.95
_POST_COST_SHARPE_FLOOR = 1.0

# Grade → (min_history_days, ship_rule_grade)
_GRADE_SPEC = {
    "single_layer": (252, "auc_only"),
    "double_stack": (252, "auc_path_ic"),
    "triple_stack": (252, "all_four"),
    "four_stack":   (504, "all_four"),
}

# Grade → max promotable status
_MAX_STATUS = {
    "single_layer": "current_paper",  # benchmark only
    "double_stack": "current_paper",
    "triple_stack": "current_live",
    "four_stack":   "current_live",
}


@dataclass(frozen=True)
class PromotionResult:
    promotable: bool
    max_status: str
    failures: list[str]
    metrics: ShipRuleResults


def check_promotion_eligibility(
    strategy_id: str,
    results: ShipRuleResults,
    history_days: int,
    registry_path: Path = _REGISTRY_PATH,
) -> PromotionResult:
    """
    LOCK-016 enforcement.

    Parameters
    ----------
    strategy_id : str
        Key in config/strategy_registry.yml.
    results : ShipRuleResults
        Output of the shared CPCV + metrics pipeline.
    history_days : int
        Observed history length in trading days.

    Returns
    -------
    PromotionResult
    """
    with registry_path.open() as f:
        registry = yaml.safe_load(f)

    if registry.get("governance") != "LOCK-016":
        raise ValueError(
            f"{registry_path}: governance header must be 'LOCK-016'"
        )

    entry = registry.get("strategies", {}).get(strategy_id)
    if entry is None:
        raise KeyError(f"Strategy '{strategy_id}' not in registry")

    grade = entry["grade"]
    if grade not in _GRADE_SPEC:
        raise ValueError(f"Unknown grade '{grade}' for {strategy_id}")

    min_history, rule_grade = _GRADE_SPEC[grade]
    max_status = _MAX_STATUS[grade]

    # AUC threshold (may be overridden per §6)
    auc_floor = entry.get("auc_threshold_override") or _DEFAULT_AUC

    failures: list[str] = []

    if history_days < min_history:
        failures.append(
            f"history_days={history_days} < min {min_history} for {grade}"
        )

    if results.auc < auc_floor:
        failures.append(f"auc={results.auc:.4f} < {auc_floor}")

    if rule_grade in ("auc_path_ic", "all_four"):
        if results.path_ic < _PATH_IC_FLOOR:
            failures.append(f"path_ic={results.path_ic:.4f} < {_PATH_IC_FLOOR}")

    if rule_grade == "all_four":
        if results.dsr < _DSR_FLOOR:
            failures.append(f"dsr={results.dsr:.4f} < {_DSR_FLOOR}")
        if results.post_cost_sharpe < _POST_COST_SHARPE_FLOOR:
            failures.append(
                f"post_cost_sharpe={results.post_cost_sharpe:.4f} < "
                f"{_POST_COST_SHARPE_FLOOR}"
            )

    return PromotionResult(
        promotable=(len(failures) == 0),
        max_status=max_status if not failures else "paper",
        failures=failures,
        metrics=results,
    )
```

### 6. `config/strategy_registry.yml` (NEW)

```yaml
# LOCK-016 strategy registry — promotion status + ship-rule results
# trial_count is incremented every time a new strategy is added; this is
# the DSR deflation input. DO NOT decrement.

version: 1
governance: LOCK-016
trial_count: 23  # Top-10 + ~13 backlog strategies from Memo v2.0

strategies:

  strategy_005_vrp_ic_index:
    sleeve: D
    grade: triple_stack
    status: paper
    priority: 2
    declared_features: [vrp_adj_zscore, ivrank_1y_pct, gex_net_sign, oscillator_state]
    promotion_log:
      - {date: <today>, from: planned, to: paper, reason: lock_016_ratified}
    auc_threshold_override: null
    ship_rule_results: {auc: null, path_ic: null, dsr: null, post_cost_sharpe: null, computed_at: null}

  strategy_001_b3_caprev_4stack:
    sleeve: B3
    grade: four_stack
    status: planned
    priority: 1
    declared_features: [b3_ensemble_score, s_iv_ivrank_band, s_skew_put25_z, s_flow_persist_score, insider_buy_30d]
    promotion_log:
      - {date: <today>, from: research, to: planned, reason: top_10_designation}
    auc_threshold_override: null
    ship_rule_results: {auc: null, path_ic: null, dsr: null, post_cost_sharpe: null, computed_at: null}

  strategy_004_disp_shortcorr_4stack:
    sleeve: DISP
    grade: four_stack
    status: held
    priority: 10
    declared_features: [crp_spread, s_skew_put25_z, s_flow_index_put_ratio, gate_index_rangebound, ts_vrp_ratio]
    promotion_log:
      - {date: <today>, from: research, to: held, reason: pilot_universe_blocker}
    auc_threshold_override: 0.52  # Correlation-premium payoff; §6 escape hatch petition
    ship_rule_results: {auc: null, path_ic: null, dsr: null, post_cost_sharpe: null, computed_at: null}

  # Add minimal stubs for 006, 007, 008, 009, 010, 011, 012 — status: planned
```

### 7. `tests/test_lock_016_gate.py` (NEW)

```python
"""LOCK-016 promotion-gate tests."""
import textwrap
from pathlib import Path
import numpy as np
import pytest

from optionsr.promotion.cpcv import run_cpcv, CPCVConfig
from optionsr.promotion.metrics import (
    compute_auc, compute_path_ic, compute_dsr, compute_post_cost_sharpe,
    ShipRuleResults,
)
from optionsr.promotion.gate import check_promotion_eligibility


def _write_registry(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "strategy_registry.yml"
    p.write_text(textwrap.dedent(body))
    return p


class TestCPCV:
    def test_yields_correct_split_count(self):
        ts = np.arange(120)
        labels = np.random.RandomState(0).randint(0, 2, 120)
        splits = list(run_cpcv(ts, labels))
        # C(6, 2) = 15
        assert len(splits) == 15

    def test_train_test_disjoint(self):
        ts = np.arange(120)
        labels = np.random.RandomState(0).randint(0, 2, 120)
        for train, test in run_cpcv(ts, labels):
            assert len(set(train) & set(test)) == 0


class TestMetrics:
    def test_auc_perfect_classifier(self):
        y_true = np.array([0, 0, 0, 1, 1, 1])
        y_score = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
        assert compute_auc(y_true, y_score) == 1.0

    def test_path_ic_correlated_signals(self):
        pred = np.linspace(-1, 1, 50)
        realized = pred + np.random.RandomState(0).normal(0, 0.1, 50)
        ic = compute_path_ic(pred, realized)
        assert ic > 0.5

    def test_dsr_returns_probability(self):
        # Strong Sharpe with few trials
        dsr = compute_dsr(
            sharpe_observed=2.0,
            n_trials=10,
            n_periods=252,
            skewness=-0.5,
            kurtosis=4.0,
        )
        assert 0.0 <= dsr <= 1.0
        assert dsr > 0.5  # Should clear default

    def test_dsr_weakens_with_more_trials(self):
        kwargs = dict(sharpe_observed=1.0, n_periods=252, skewness=-0.5, kurtosis=4.0)
        dsr_few = compute_dsr(n_trials=5, **kwargs)
        dsr_many = compute_dsr(n_trials=500, **kwargs)
        assert dsr_few > dsr_many  # Multiple-testing deflation

    def test_post_cost_sharpe_basic(self):
        rets = np.random.RandomState(0).normal(0.001, 0.01, 252)  # ~1.6 Sharpe
        s = compute_post_cost_sharpe(rets)
        assert 0.5 < s < 3.0


class TestPromotionGate:
    def test_triple_stack_all_pass(self, tmp_path):
        reg = _write_registry(tmp_path, """
            version: 1
            governance: LOCK-016
            trial_count: 10
            strategies:
              test_strat:
                grade: triple_stack
                status: paper
                auc_threshold_override: null
        """)
        results = ShipRuleResults(auc=0.60, path_ic=0.05, dsr=0.97, post_cost_sharpe=1.2)
        out = check_promotion_eligibility("test_strat", results, 300, reg)
        assert out.promotable
        assert out.max_status == "current_live"
        assert out.failures == []

    def test_four_stack_history_short(self, tmp_path):
        reg = _write_registry(tmp_path, """
            version: 1
            governance: LOCK-016
            trial_count: 10
            strategies:
              ts2:
                grade: four_stack
                status: paper
                auc_threshold_override: null
        """)
        results = ShipRuleResults(auc=0.60, path_ic=0.05, dsr=0.97, post_cost_sharpe=1.2)
        out = check_promotion_eligibility("ts2", results, 300, reg)  # < 504
        assert not out.promotable
        assert any("history_days=300" in f for f in out.failures)

    def test_single_layer_only_auc_checked(self, tmp_path):
        reg = _write_registry(tmp_path, """
            version: 1
            governance: LOCK-016
            trial_count: 10
            strategies:
              ts3:
                grade: single_layer
                status: paper
                auc_threshold_override: null
        """)
        # path_ic, dsr, sharpe all bad — should still pass because single_layer
        results = ShipRuleResults(auc=0.56, path_ic=0.0, dsr=0.1, post_cost_sharpe=0.0)
        out = check_promotion_eligibility("ts3", results, 252, reg)
        assert out.promotable
        assert out.max_status == "current_paper"

    def test_escape_hatch_auc_override(self, tmp_path):
        reg = _write_registry(tmp_path, """
            version: 1
            governance: LOCK-016
            trial_count: 10
            strategies:
              disp_like:
                grade: triple_stack
                status: paper
                auc_threshold_override: 0.52
        """)
        results = ShipRuleResults(auc=0.53, path_ic=0.05, dsr=0.97, post_cost_sharpe=1.2)
        out = check_promotion_eligibility("disp_like", results, 252, reg)
        assert out.promotable  # 0.53 ≥ override 0.52

    def test_missing_governance_rejected(self, tmp_path):
        reg = _write_registry(tmp_path, """
            version: 1
            strategies: {}
        """)
        results = ShipRuleResults(auc=0.6, path_ic=0.05, dsr=0.97, post_cost_sharpe=1.2)
        with pytest.raises(ValueError, match="governance header"):
            check_promotion_eligibility("x", results, 252, reg)
```

---

## PR description template

```
## LOCK-016 — Confluence-Grade Promotion Gate Ratification

Ratifies the promotion gate governing paper → current_paper → current_live
for every strategy sleeve, plus the shared CPCV + ship-rule module that
produces the four-metric dict.

### Triage corrections applied
- Four metrics enumerated (AUC, path_ic, DSR, post_cost_sharpe) — DSR is
  the AFML-chosen overfitting corrector, not PSR/PBO
- Escape-hatch clause for non-VRP payoff profiles (e.g., DISP correlation-
  premium) — avoids retroactive amendment
- trial_count tracking in strategy_registry.yml for DSR deflation
- CPCV parameters fixed at module level (6 splits × 2 groups per memo §3.2)
- path_ic horizon fixed at 5 bars

### Architecture
- src/optionsr/promotion/cpcv.py — CPCVConfig + run_cpcv()
- src/optionsr/promotion/metrics.py — 4 metric functions + ShipRuleResults
- src/optionsr/promotion/gate.py — check_promotion_eligibility()
- config/strategy_registry.yml — declarative status + ship-rule cache

### Files
- docs/locks/LOCK-016_promotion_gate.md (NEW)
- src/optionsr/promotion/{__init__,cpcv,metrics,gate}.py (NEW)
- config/strategy_registry.yml (NEW)
- tests/test_lock_016_gate.py (NEW)

### Test plan
- pytest tests/test_lock_016_gate.py -v  # all green
- Manual sanity: 4-stack with all-passing metrics → promotable=True;
  history < 504 → promotable=False with history_days failure

### Sequence note
This PR is the integration target for Strategy 005's 2-week build.
Strategy 005 will be the first strategy to traverse the gate.

Refs: Research_Memo_v2.0 Part 5 §LOCK-016 + pp. 98-102;
AFML Ch. 7 (CPCV), Ch. 8 (DSR); Bailey-López de Prado 2014
```

---

## Acceptance criteria

1. `LOCK-016_promotion_gate.md` exists with all 11 sections; four metrics fully enumerated with thresholds.
2. `src/optionsr/promotion/` package contains cpcv.py, metrics.py, gate.py, __init__.py.
3. `config/strategy_registry.yml` exists with at least strategy_005, 001, 004 entries; `trial_count` field present.
4. `check_promotion_eligibility()` correctly enforces:
   - Single-layer: only AUC ≥ override-or-default
   - Double-stack: AUC + path_ic
   - Triple/four-stack: all 4 metrics
   - History floor (252 / 504) per grade
   - AUC override applied when set
5. CPCV produces C(6, 2) = 15 splits with disjoint train/test indices.
6. DSR: more trials → lower DSR (multiple-testing deflation works).
7. Tests pass with ≥10 cases covering CPCV, metrics, gate scenarios.
8. CI green.
9. No `Co-Authored-By` / `🤖 Generated with Claude Code`.

---

## Halt conditions

- `scipy.stats` or `sklearn.metrics` unavailable → halt, document in handoff (these are standard quant deps; should be present).
- DSR formula sanity-check fails (monotonicity in n_trials, sign of skewness term) → halt and verify against Bailey-López de Prado (2014) eq. 8–9 directly; do NOT ship a miscalibrated DSR.
- `config/strategy_registry.yml` schema conflicts with existing strategy tracking in repo → reconcile in handoff doc before merging.

## Post-merge

- MASTER_LOG row: `| <date> | LOCK-016 | <PR#> | Ratified promotion gate; shared CPCV/ship-rule module live (4 metrics: AUC/path_ic/DSR/post_cost_sharpe); trial_count=23 |`
- Update LOCK INDEX.
- **Strategy 005 (VRP-IC-Index) build can now begin** — it will be the first integration test of the gate. Submit LOCK-013 candidates to Discovery Swarm inbox same day.
