# LOCK-018 · Confluence-Grade Promotion Gate
Date: 2026-05-24
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-015 (memo-internal numbering)
Methodology basis: AFML Ch. 7 (cross-validation); Ch. 14.2 (DSR); Bailey & López de Prado (2014)

> Numbering note: the research memo labels this rule "LOCK-015". In the repo
> `optionsr_logs/decisions/`, LOCK-015 is already taken by the MarketState
> v1.2.0 additive `provider_mode` + `as_of_source` bump (ratified 2026-05-24,
> unrelated topic). This LOCK is therefore filed as LOCK-018 in the repo
> while citing §LOCK-015 of the memo. See PR description for the broader
> memo-vs-repo numbering collision flag. Same pattern as LOCK-016
> (memo §LOCK-012 → repo LOCK-016) and LOCK-017 (memo §LOCK-014 → repo
> LOCK-017).

## 1. Decision

Strategies in OptionsRR cannot be promoted to `current_live` status unless
they pass four binding metrics computed on purged CPCV with embargo:

| Metric | Threshold | Source |
|---|---|---|
| AUC (meta-labeler on path labels) | >= 0.55 | memo §LOCK-015 pp. 101-102 |
| path-IC (information coefficient on triple-barrier labels) | >= 0.04 | memo §LOCK-015 |
| DSR (Deflated Sharpe Ratio, Bailey-LdP 2014) | > 0.95 strict | memo §LOCK-015; AFML §14.2 |
| Post-cost Sharpe | >= 1.0 | memo §LOCK-015 |
| History length | >= 252 trading days | memo §LOCK-015 |

DSR is computed via `src/optionsr/lib/afml/dsr.py::deflated_sharpe(returns,
trial_count, ...)`, which already exists and follows AFML §14.2 +
Bailey-LdP 2014 verbatim. `trial_count` is read from
`optionsr_logs/trial_manifest.json` via `scripts/log_trial.py` (LOCK-011).

## 2. Grade caps

| Confluence grade | Layers firing | Max status |
|---|---|---|
| single-layer | exactly 1 of {L1, L2, L3} | `current_paper` |
| double-stack | exactly 2 of {L1, L2, L3, L4} | `current_paper` |
| triple-stack | 3 layers | `current_live` (if metrics pass) |
| quadruple-stack | 4 layers (L1+L2+L3+L4) | `current_live` (if metrics pass) |
| macro-overlay | regime/hedge sleeve | `current_live` (governance route; path-IC exempt) |

Rationale: AFML CPCV requires multiple independent signal axes for stable
folds. Single-axis strategies have insufficient orthogonality to clear
DSR + path-IC simultaneously; they max at paper. Macro-overlay strategies
(Strategy 028/029/030) are sleeve-level governance and use a separate Board
promotion route — they bypass path-IC because they have no signal in the
information-coefficient sense.

## 3. Canonical config

`config/ship_rule.yaml` is the **sole** source of truth for promotion
thresholds. No code constant, no env var, no default keyword argument may
override these values. Mutation of `config/ship_rule.yaml` requires a new
LOCK (the file is hash-pinned in `lock_manifest.txt` under this LOCK).

Per Board decision **D2** on PHASE9_reconciliation_memo (2026-05-24): memo
thresholds are authoritative. The stale zipped
`feature_registry/confluence_grades.yaml` values (`dsr_min: 0.8`,
`path_ic_min: 0.05`) are **not** imported and must not be referenced.

## 4. Public API

```python
from optionsr.promotion import (
    PromotionInputs,
    PromotionResult,
    ShipRule,
    check_promotion_eligibility,
    load_ship_rule,
)
```

- `load_ship_rule(path: Path | None = None) -> ShipRule` — reads
  `config/ship_rule.yaml`, validates schema, returns a frozen dataclass.
- `check_promotion_eligibility(inputs: PromotionInputs, target_status: str,
   ship_rule: ShipRule | None = None) -> PromotionResult` — runs the four
  metric gates + grade-cap check; returns pass/fail per metric and per gate.

`PromotionInputs` carries: `auc: float`, `path_ic: float`,
`returns: pd.Series`, `post_cost_sharpe: float`, `trial_count: int`,
`confluence_grade: ConfluenceGrade`, `history_days: int`.

`PromotionResult` is a frozen dataclass with: `eligible: bool`,
`target_status: PromotionStatus`, `grade_cap: PromotionStatus`,
`failures: tuple[str, ...]`, `metrics: dict[str, float]`.

## 5. Numbering note

The research memo (v2.0 Part 5) labels this LOCK as "LOCK-015". In the
repo, LOCK-015 was already taken by the `MarketState v1.2.0 — additive
provider_mode + as_of_source` lock (2026-05-24, unrelated topic). This
LOCK ships in-repo as LOCK-018 — the next free slot after LOCK-016
(visual-only demotion) and LOCK-017 (≤5-feature cap). The memo's source
citation is preserved as the authoritative attribution of the rule's
content. See `optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2
(Board-approved 2026-05-24 D1) for the full memo↔repo collision table and
the renumber sequence for the remaining memo-§LOCK ratifications
(§LOCK-013 → LOCK-019; §LOCK-010 → LOCK-020; §LOCK-011 → LOCK-021;
§LOCK-009 → LOCK-022).

## 6. Cross-LOCK references

- LOCK-011 (`trial_manifest.json` sole-writer) — provides `trial_count`
  for DSR deflation.
- LOCK-017 (≤5-feature primary-model cap) — primary model produces the
  binary entry signal consumed by the meta-labeler; the meta-labeler's
  AUC is what this LOCK gates on.
- LOCK-016 (visual-only feature demotion) — features that flunk LOCK-016
  cannot enter the primary model; the meta-labeler may still consume them
  as auxiliary features.
- LOCK-015 (MarketState v1.2.0) — historical provider supplies the
  per-bar returns input that DSR consumes.

## 7. Test pattern

`tests/promotion/test_lock_018_promotion_gate.py` exercises:

1. All four metrics pass + triple-stack → eligible for `current_live`.
2. AUC fails (< 0.55) → eligible only for `current_paper`.
3. DSR fails (<= 0.95) → eligible only for `current_paper`.
4. path-IC fails (< 0.04) → eligible only for `current_paper`.
5. Post-cost Sharpe fails (< 1.0) → eligible only for `current_paper`.
6. History < 252 → ineligible for any status above `current_dev`.
7. Single-layer with all metrics passing → capped at `current_paper`.
8. Double-stack with all metrics passing → capped at `current_paper`.
9. Triple-stack with `target_status = current_live` and all pass → eligible.
10. Macro-overlay skips path-IC; AUC + DSR + post-cost still required.
11. `load_ship_rule` rejects schema mismatch (missing required field).
12. `load_ship_rule` rejects unknown grade-cap status value.
13. `PromotionResult.failures` lists every failing metric, not just the first.
14. DSR computation matches `deflated_sharpe` directly (round-trip sanity).

Each test seeds returns with a known skew/kurtosis to make DSR deterministic.

## 8. Revoke / amend conditions

Amendment requires Board ratification. The four thresholds may be revisited
only if the memo's underlying methodology basis (AFML §14.2 + Bailey-LdP
2014) is superseded by a documented Board decision. Threshold tightening
(stricter cuts) is always permitted via a new LOCK; threshold loosening
requires explicit cited justification.

## 9. Sign-off

- Auditor: Charles Lyding
- Tester:  Lead-Platform (pytest tests/promotion/test_lock_018_promotion_gate.py)
- Risk:    Charles Lyding

— end LOCK-018 —
