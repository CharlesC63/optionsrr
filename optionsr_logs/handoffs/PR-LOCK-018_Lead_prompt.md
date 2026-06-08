# PR-LOCK-018 — Lead Prompt: Confluence-Grade Promotion Gate Ratification (memo §LOCK-015)

**Status:** Ready to execute (post PR #69 / LOCK-017 merge on main `c2ca4ac`)
**Estimated effort:** 1 session, ~2.5–3 hours
**Risk:** Medium — adds binding ship-rule that gates every future strategy promotion
**Approval gate:** Per-PR approval per standing rules

---

## ⚠️ Numbering collision — READ FIRST

The research memo (v2.0 Part 5) labels this rule **"LOCK-015"**. In the repo `optionsr_logs/decisions/`, **LOCK-015 is already RATIFIED** for the `MarketState v1.2.0 — additive `provider_mode` + `as_of_source` fields` (2026-05-24). This PR therefore ships in-repo as **LOCK-018** — the next free repo slot after LOCK-017 (≤5-feature primary-model cap, merged 2026-05-24 via PR #69).

Memo source citation is preserved verbatim ("Research_Memo_v2.0 Part 5 §LOCK-015") inside the LOCK file. Same renumbering pattern as PR #68 (LOCK-016) and PR #69 (LOCK-017).

**Authoritative renumber table:** see `optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2, **approved by Board 2026-05-24 (D1)**. For this PR only the row for §LOCK-015 → LOCK-018 matters; the broader collision flag goes in the PR body for awareness but no remapping work happens here.

---

## Mission

Ratify memo §LOCK-015 as repo **LOCK-018**: the confluence-grade promotion gate. Strategies cannot be promoted to `current_live` unless they pass four binding metrics on purged CPCV. Single-layer strategies cap at `current_paper`; double-stack also caps at `current_paper`; triple-stack and above are eligible for `current_live` only if all four metrics pass.

Per **Board decisions on the reconciliation memo (2026-05-24)**:
- **D2:** memo verbatim thresholds. **DO NOT** import from the zipped `feature_registry/confluence_grades.yaml` — its values (`dsr_min: 0.8`, `path_ic_min: 0.05`) are stale.
- **D5:** Strategy 005 `iv30d_ratio_min` = (Charles to circle 1.05 vs 1.10 when un-holding Strategy 005). Not in this PR's scope.
- **D6:** `confluence_weights` are NOT part of LOCK-018. Confluence grade is binary per memo.

**Thresholds (memo §LOCK-015 pp. 101–102, verbatim):**

| Metric | Threshold |
|---|---|
| AUC (meta-labeler) | ≥ 0.55 |
| path-IC | ≥ 0.04 |
| DSR | > 0.95 (strict) |
| Post-cost Sharpe | ≥ 1.0 |
| History length | ≥ 252 trading days |

**Grade caps:**

| Grade | Max status |
|---|---|
| single-layer (L1 or L2 or L3 alone) | `current_paper` |
| double-stack (any 2 layers) | `current_paper` |
| triple-stack (3 layers, any combination) | `current_live` (if metrics pass) |
| quadruple-stack (L1+L2+L3+L4) | `current_live` (if metrics pass) |
| macro-overlay (regime/hedge) | `current_live` via governance route, exempt from path-IC |

---

## Why this LOCK matters

- **Strategy 005 (rank #2, $4M, 2-week build) is the first triple-stack candidate.** The gate MUST exist before Strategy 005 promotes. The reconciliation memo explicitly identifies LOCK-018 as the blocker.
- **DSR (`src/optionsr/lib/afml/dsr.py`) already exists** as a pure-math primitive — Bailey & López de Prado 2014 implementation. LOCK-018 wires it into a promotion check. `trial_count` reads from `LOCK-011` trial manifest (already ratified).
- **No production code reads ship-rule thresholds today** — `grep` across repo for `dsr_min|path_ic_min` returns nothing, `ship_rule.yaml` does not exist. LOCK-018 introduces the first canonical config file for promotion criteria.
- **AFML Ch. 14.2 + Ch. 7** are the methodology basis. Bailey & López de Prado (2014) "The Deflated Sharpe Ratio" is the explicit citation.

---

## Branch + commit hygiene

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main
git pull --ff-only
git checkout -b lock-018-promotion-gate
```

**Commit message:**
```
LOCK-018: ratify confluence-grade promotion gate

- Hard ship rule: AUC>=0.55, path-IC>=0.04, DSR>0.95, post-cost Sharpe>=1.0
- Single-layer + double-stack strategies cap at current_paper
- Triple-stack and quad-stack eligible for current_live if all four pass
- Macro-overlay exempt from path-IC (governance promotion route)
- New config/ship_rule.yaml as sole source of truth (no hidden defaults)
- New src/optionsr/promotion/ module: check_promotion_eligibility()
- Wraps existing deflated_sharpe() from lib/afml/dsr.py (LOCK-011 trial count)
- AFML Ch. 7 (cross-validation) + Ch. 14.2 (DSR / Bailey-Lopez de Prado 2014)

Numbered LOCK-018 in repo (memo Part 5 'LOCK-015' collides with the
already-ratified MarketState v1.2.0 LOCK-015 from 2026-05-24). See PR
description for the broader memo-vs-repo numbering collision flag and
PHASE9_reconciliation_memo.md for the authoritative renumber table
(Board-approved 2026-05-24 D1).

Refs: Research_Memo_v2.0 Part 5 §LOCK-015; AFML Ch. 7, 14.2;
Bailey & Lopez de Prado (2014); PHASE9_reconciliation_memo.md
```

**Standing rules:** no `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`, leave pre-existing formatter drift alone, open PR but **DO NOT merge** — wait for `merge it`.

---

## Files to create / modify

### 1. `optionsr_logs/decisions/LOCK-018.md` (NEW)

NOTE: file lives under `optionsr_logs/decisions/` (NOT `docs/locks/`) — matches repo convention used by all 17 prior LOCKs. Bare basename hashed into `lock_manifest.txt` (so `shasum -a 256 -c` works from inside that directory).

```markdown
# LOCK-018 · Confluence-Grade Promotion Gate
Date: <YYYY-MM-DD>
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-015 (memo-internal numbering)
Methodology basis: AFML Ch. 7 (cross-validation); Ch. 14.2 (DSR); Bailey & López de Prado (2014)

## Decision

Strategies in OptionsRR cannot be promoted to `current_live` status unless they pass
four binding metrics computed on purged CPCV with embargo:

| Metric | Threshold | Source |
|---|---|---|
| AUC (meta-labeler on path labels) | ≥ 0.55 | memo §LOCK-015 pp. 101–102 |
| path-IC (information coefficient on triple-barrier labels) | ≥ 0.04 | memo §LOCK-015 |
| DSR (Deflated Sharpe Ratio, Bailey-LdP 2014) | > 0.95 strict | memo §LOCK-015; AFML §14.2 |
| Post-cost Sharpe | ≥ 1.0 | memo §LOCK-015 |
| History length | ≥ 252 trading days | memo §LOCK-015 |

DSR is computed via `src/optionsr/lib/afml/dsr.py::deflated_sharpe(returns, trial_count, ...)`,
which already exists and follows AFML §14.2 + Bailey-LdP 2014 verbatim. `trial_count` is read
from `optionsr_logs/trial_manifest.json` via `scripts/log_trial.py` (LOCK-011).

## Grade caps

| Confluence grade | Layers firing | Max status |
|---|---|---|
| single-layer | exactly 1 of {L1, L2, L3} | `current_paper` |
| double-stack | exactly 2 of {L1, L2, L3, L4} | `current_paper` |
| triple-stack | 3 layers | `current_live` (if metrics pass) |
| quadruple-stack | 4 layers (L1+L2+L3+L4) | `current_live` (if metrics pass) |
| macro-overlay | regime/hedge sleeve | `current_live` (governance route; path-IC exempt) |

Rationale: AFML CPCV requires multiple independent signal axes for stable folds. Single-axis
strategies have insufficient orthogonality to clear DSR + path-IC simultaneously; they max at
paper. Macro-overlay strategies (Strategy 028/029/030) are sleeve-level governance and use a
separate Board promotion route — they bypass path-IC because they have no signal in the
information-coefficient sense.

## Canonical config

`config/ship_rule.yaml` is the **sole** source of truth for promotion thresholds. No code
constant, no env var, no default keyword argument may override these values. Mutation of
`config/ship_rule.yaml` requires a new LOCK (the file is hash-pinned in `lock_manifest.txt`
under this LOCK).

## Public API

```python
from optionsr.promotion import (
    PromotionResult,
    PromotionInputs,
    check_promotion_eligibility,
    load_ship_rule,
)
```

- `load_ship_rule(path: Path | None = None) -> ShipRule` — reads `config/ship_rule.yaml`,
  validates schema, returns a frozen dataclass.
- `check_promotion_eligibility(inputs: PromotionInputs, target_status: str,
   ship_rule: ShipRule | None = None) -> PromotionResult` — runs the four checks +
  grade-cap check, returns pass/fail per metric and per gate.

`PromotionInputs` carries: `auc: float`, `path_ic: float`, `returns: pd.Series`,
`trial_count: int`, `confluence_grade: Literal['single-layer', 'double-stack',
'triple-stack', 'quadruple-stack', 'macro-overlay']`, `history_days: int`, optional
`skew_override` / `kurtosis_override`.

`PromotionResult` is a frozen dataclass: `eligible: bool`,
`failures: list[str]`, `metrics: dict[str, float]`, `grade_cap_status: str`.

## Numbering note

The research memo (v2.0 Part 5) labels this LOCK as "LOCK-015". In the repo, LOCK-015 was
already taken by the `MarketState v1.2.0 — additive `provider_mode` + `as_of_source`` lock
(2026-05-24, unrelated topic). This LOCK ships in-repo as LOCK-018 — the next free slot
after LOCK-016 (visual-only demotion) and LOCK-017 (≤5-feature cap). The memo's source
citation is preserved as the authoritative attribution of the rule's content. See
`optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2 (Board-approved 2026-05-24 D1)
for the full memo↔repo collision table and the renumber sequence for the remaining
memo-§LOCK ratifications (§LOCK-013 → LOCK-019; §LOCK-010 → LOCK-020; §LOCK-011 → LOCK-021;
§LOCK-009 → LOCK-022).

## Cross-LOCK references

- LOCK-011 (`trial_manifest.json` sole-writer) — provides `trial_count` for DSR.
- LOCK-017 (≤5-feature primary-model cap) — primary model produces the binary entry signal
  consumed by the meta-labeler; meta-labeler's AUC is what this LOCK gates on.
- LOCK-016 (visual-only feature demotion) — features that flunk LOCK-016 cannot enter the
  primary model; meta-labeler may still consume them as auxiliary features.

## Test pattern

`tests/promotion/test_lock_018_promotion_gate.py` exercises:
1. All four metrics pass + triple-stack → eligible for `current_live`.
2. AUC fails (< 0.55) → eligible only for `current_paper`.
3. DSR fails (≤ 0.95) → eligible only for `current_paper`.
4. path-IC fails (< 0.04) → eligible only for `current_paper`.
5. Post-cost Sharpe fails (< 1.0) → eligible only for `current_paper`.
6. History < 252 → ineligible for any status above `current_dev`.
7. Single-layer with all metrics passing → capped at `current_paper`.
8. Double-stack with all metrics passing → capped at `current_paper`.
9. Triple-stack with `target_status = current_live` and all pass → eligible.
10. Macro-overlay skips path-IC; AUC + DSR + post-cost still required.
11. `load_ship_rule` rejects schema mismatch (missing required field).
12. `load_ship_rule` rejects threshold tampering (e.g., `dsr_min: 0.8` → ValueError or
    explicit override flag).
13. `PromotionResult.failures` lists every failing metric, not just the first.
14. DSR computation matches `deflated_sharpe` directly (round-trip sanity).

Each test seeds returns with a known skew/kurtosis to make DSR deterministic.

## Sign-off

Charles Lyding · 2026-05-24

— end LOCK-018 —
```

Replace `<YYYY-MM-DD>` with the actual date when committing.

### 2. `config/ship_rule.yaml` (NEW)

```yaml
# config/ship_rule.yaml — sole source of truth for promotion thresholds (LOCK-018)
# Hash-pinned in lock_manifest.txt under LOCK-018.
# Mutation requires a new LOCK + re-pin. Do NOT edit casually.
#
# Source: OptionsRR Research Memo v2.0 Part 5 §LOCK-015 (pp. 101-102)
# Board approval: 2026-05-24 (D2 of PHASE9_reconciliation_memo.md)

schema_version: 1
version: 1.0.0

thresholds:
  auc_min: 0.55
  path_ic_min: 0.04
  dsr_min: 0.95          # strict-greater (> 0.95, not >=)
  post_cost_sharpe_min: 1.0
  history_min_days: 252

cpcv:
  splits: 6
  embargo_pct: 0.01
  min_trades: 30

grade_caps:
  single-layer: current_paper
  double-stack: current_paper
  triple-stack: current_live
  quadruple-stack: current_live
  macro-overlay: current_live    # governance route; path-IC exempt

# Strategies with confluence_grade == "macro-overlay" skip path_ic_min.
# All other grades evaluate all four thresholds.
path_ic_exempt_grades:
  - macro-overlay
```

### 3. `src/optionsr/promotion/__init__.py` (NEW)

```python
"""Promotion-gate module — wires LOCK-018 ship-rule on top of AFML primitives.

Public API:

- ``load_ship_rule(path=None) -> ShipRule``  — read ``config/ship_rule.yaml``
- ``check_promotion_eligibility(inputs, target_status, ship_rule=None) -> PromotionResult``

This module is *thin*: all heavy lifting (DSR computation) lives in
``optionsr.lib.afml.dsr.deflated_sharpe``. This module's job is policy
enforcement and configuration loading.
"""

from __future__ import annotations

from optionsr.promotion.gate import (
    PromotionInputs,
    PromotionResult,
    ShipRule,
    check_promotion_eligibility,
    load_ship_rule,
)

__all__ = [
    "PromotionInputs",
    "PromotionResult",
    "ShipRule",
    "check_promotion_eligibility",
    "load_ship_rule",
]
```

### 4. `src/optionsr/promotion/gate.py` (NEW)

Full implementation. Use:

- `dataclasses.dataclass(frozen=True, slots=True)` for `ShipRule`, `PromotionInputs`, `PromotionResult`.
- `pyyaml` for YAML load (already a repo dependency — `grep -r "import yaml" src/` will confirm).
- `pathlib.Path` for path handling; default config path = `Path(__file__).resolve().parents[3] / "config" / "ship_rule.yaml"`.
- Validate YAML schema: required top-level keys = `{"schema_version", "version", "thresholds", "cpcv", "grade_caps", "path_ic_exempt_grades"}`. Required `thresholds` keys = `{"auc_min", "path_ic_min", "dsr_min", "post_cost_sharpe_min", "history_min_days"}`. Raise `ValueError` on missing keys, never silently default.
- Wrap `deflated_sharpe` for the DSR check; do not re-implement it.

Pseudo-skeleton (Claude Code can fill in):

```python
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pandas as pd
import yaml

from optionsr.lib.afml.dsr import deflated_sharpe

ConfluenceGrade = Literal[
    "single-layer", "double-stack", "triple-stack",
    "quadruple-stack", "macro-overlay",
]
PromotionStatus = Literal[
    "current_dev", "current_paper", "current_live",
]


@dataclass(frozen=True, slots=True)
class ShipRule:
    schema_version: int
    version: str
    auc_min: float
    path_ic_min: float
    dsr_min: float           # strict-greater gate (DSR must be > this)
    post_cost_sharpe_min: float
    history_min_days: int
    cpcv_splits: int
    cpcv_embargo_pct: float
    cpcv_min_trades: int
    grade_caps: dict[str, PromotionStatus]
    path_ic_exempt_grades: frozenset[str]


@dataclass(frozen=True, slots=True)
class PromotionInputs:
    auc: float
    path_ic: float
    returns: pd.Series       # per-bar (or per-trade) post-cost returns
    post_cost_sharpe: float
    trial_count: int         # from LOCK-011 trial_manifest.json
    confluence_grade: ConfluenceGrade
    history_days: int


@dataclass(frozen=True, slots=True)
class PromotionResult:
    eligible: bool
    target_status: PromotionStatus
    grade_cap: PromotionStatus
    failures: tuple[str, ...]
    metrics: dict[str, float]


def load_ship_rule(path: Path | None = None) -> ShipRule:
    """Load and validate config/ship_rule.yaml. Raises on schema mismatch."""
    if path is None:
        path = Path(__file__).resolve().parents[3] / "config" / "ship_rule.yaml"
    with path.open() as f:
        raw = yaml.safe_load(f)
    # Required-key validation (raise on missing); no silent defaults.
    # ... (see test 11 + 12 for required behaviour)
    return ShipRule(
        schema_version=raw["schema_version"],
        version=raw["version"],
        auc_min=raw["thresholds"]["auc_min"],
        path_ic_min=raw["thresholds"]["path_ic_min"],
        dsr_min=raw["thresholds"]["dsr_min"],
        post_cost_sharpe_min=raw["thresholds"]["post_cost_sharpe_min"],
        history_min_days=raw["thresholds"]["history_min_days"],
        cpcv_splits=raw["cpcv"]["splits"],
        cpcv_embargo_pct=raw["cpcv"]["embargo_pct"],
        cpcv_min_trades=raw["cpcv"]["min_trades"],
        grade_caps=dict(raw["grade_caps"]),
        path_ic_exempt_grades=frozenset(raw["path_ic_exempt_grades"]),
    )


def check_promotion_eligibility(
    inputs: PromotionInputs,
    target_status: PromotionStatus,
    ship_rule: ShipRule | None = None,
) -> PromotionResult:
    """Run all four metric gates + grade cap. Returns PromotionResult.

    DSR is computed by wrapping ``deflated_sharpe``; no re-implementation here.
    """
    if ship_rule is None:
        ship_rule = load_ship_rule()
    failures: list[str] = []
    metrics: dict[str, float] = {}

    # 1. AUC gate (always applies)
    if inputs.auc < ship_rule.auc_min:
        failures.append(f"AUC {inputs.auc:.3f} < {ship_rule.auc_min}")
    metrics["auc"] = inputs.auc

    # 2. path-IC gate (skip if macro-overlay)
    if inputs.confluence_grade not in ship_rule.path_ic_exempt_grades:
        if inputs.path_ic < ship_rule.path_ic_min:
            failures.append(f"path-IC {inputs.path_ic:.3f} < {ship_rule.path_ic_min}")
    metrics["path_ic"] = inputs.path_ic

    # 3. DSR gate (strict-greater)
    dsr = deflated_sharpe(inputs.returns, inputs.trial_count)
    metrics["dsr"] = dsr
    if dsr <= ship_rule.dsr_min:
        failures.append(f"DSR {dsr:.3f} <= {ship_rule.dsr_min} (strict-greater required)")

    # 4. Post-cost Sharpe gate
    if inputs.post_cost_sharpe < ship_rule.post_cost_sharpe_min:
        failures.append(
            f"post-cost Sharpe {inputs.post_cost_sharpe:.3f} < {ship_rule.post_cost_sharpe_min}"
        )
    metrics["post_cost_sharpe"] = inputs.post_cost_sharpe

    # 5. History gate
    if inputs.history_days < ship_rule.history_min_days:
        failures.append(
            f"history {inputs.history_days} days < {ship_rule.history_min_days}"
        )

    # 6. Grade cap
    grade_cap = ship_rule.grade_caps[inputs.confluence_grade]
    status_rank = {"current_dev": 0, "current_paper": 1, "current_live": 2}
    if status_rank[target_status] > status_rank[grade_cap]:
        failures.append(
            f"grade {inputs.confluence_grade} caps at {grade_cap}; "
            f"requested {target_status}"
        )

    return PromotionResult(
        eligible=not failures,
        target_status=target_status,
        grade_cap=grade_cap,
        failures=tuple(failures),
        metrics=metrics,
    )
```

### 5. `tests/promotion/test_lock_018_promotion_gate.py` (NEW)

14 tests per the test pattern in §LOCK-018.md §Test pattern above. Use:

- `pytest.fixture` for deterministic return series (`np.random.default_rng(42)`).
- `tmp_path` fixture + a helper to write a minimal `ship_rule.yaml` per test (don't hard-code paths).
- One round-trip test that calls `deflated_sharpe` directly with the same inputs and asserts equality with the gate's `metrics["dsr"]`.

### 6. `optionsr_logs/lock_manifest.txt` (MODIFY — append entry 19)

Append at end:

```
<SHA256>  LOCK-018.md
```

Compute with: `cd optionsr_logs/decisions && shasum -a 256 LOCK-018.md`.

Then verify the full file: `cd optionsr_logs/decisions && shasum -a 256 -c ../lock_manifest.txt`. All 19 entries must pass.

### 7. `optionsr_logs/PROGRESS.md` (MODIFY — append session block)

The `.claude/hooks/progress-required.sh` hook blocks closeout commits without this. Add the session block BEFORE the closeout commit, not after.

```markdown
## 2026-05-24 — LOCK-018 (memo §LOCK-015) confluence-grade promotion gate

- Ratified confluence-grade promotion gate as repo LOCK-018 (numbered away from
  memo §LOCK-015 due to MarketState-v1.2.0 LOCK-015 collision).
- `config/ship_rule.yaml` introduced as sole SoT for promotion thresholds.
- `src/optionsr/promotion/` wraps existing `lib/afml/dsr.deflated_sharpe`.
- 14 tests cover all four metric gates + 5 confluence grades + macro-overlay
  path-IC exemption.
- Strategy 005 (rank #2, $4M, triple-stack) is now unblocked from promotion.
- Refs: Research_Memo_v2.0 Part 5 §LOCK-015; AFML Ch. 7, 14.2;
  Bailey & López de Prado (2014); PHASE9_reconciliation_memo.md (Board D2).
```

### 8. `optionsr_logs/MASTER_LOG.md` (MODIFY — append row)

Add a row at the bottom of the MASTER_LOG table. Same format as the LOCK-016 and LOCK-017 rows already there.

---

## Tooling gotchas (carry forward from LOCK-017)

1. **Python runner:** repo uses `.venv/bin/python` — system `python` not on PATH, system `python3` lacks deps. Use `.venv/bin/python -m pytest tests/promotion/`.

2. **lock_manifest verify:** `shasum -a 256 -c lock_manifest.txt` must run from inside `optionsr_logs/decisions/` (manifest stores bare basenames).

3. **`.claude/hooks/progress-required.sh`** blocks the closeout commit unless `PROGRESS.md` was updated in the same commit-range. Add it BEFORE the closeout commit, not after.

4. **`.claude/hooks/ruff-after-edit.sh`** may fire and reorganize blank lines in `gate.py` — content stays intact; do not fight it.

5. **`pc bash` flags:** ONLY `--cwd` and `--timeout` (no `--device`); pass `api_credentials=["pc"]`.

6. **Mac sandbox blocks `mv`** outside its workspace. Use `pc files` write to overwrite if you need to rename.

7. **PR opening:** use `gh pr create` from inside the Mac terminal; do NOT use the GitHub MCP connector for PR creation — `gh` is more reliable for this repo's auth setup.

8. **No emojis in any committed file or commit message.** Standing rule.

---

## CI expectations

- All 9 existing CI checks must pass (universe_lock, ruff, pytest, etc.).
- New tests `tests/promotion/test_lock_018_promotion_gate.py` run under the existing `pytest` workflow — no new workflow file needed.
- `universe_lock` is unaffected (`config/universe.yaml` unchanged).
- LOCK-017's validator does NOT need to evolve for this PR — `feature_slots.yml` is untouched.

---

## Self-audit before opening PR

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr

# 1. Verify LOCK manifest
cd optionsr_logs/decisions && shasum -a 256 -c ../lock_manifest.txt && cd ../..
# Expect: 19/19 OK

# 2. Run new tests
.venv/bin/python -m pytest tests/promotion/ -v
# Expect: 14 passed

# 3. Run full repo tests (smoke)
.venv/bin/python -m pytest -x --tb=short
# Expect: green

# 4. Confirm no Claude trailers
git log -1 --pretty=format:'%B'
# Expect: no 'Co-Authored-By: Claude', no '🤖 Generated with Claude Code'

# 5. Confirm ship_rule.yaml thresholds match memo
grep -E "dsr_min|path_ic_min|auc_min" config/ship_rule.yaml
# Expect: dsr_min: 0.95   path_ic_min: 0.04   auc_min: 0.55
```

---

## PR body template

```markdown
## Summary

Ratifies confluence-grade promotion gate as repo **LOCK-018** (memo §LOCK-015).

Strategies cannot be promoted to `current_live` unless they pass:
- AUC (meta-labeler) ≥ 0.55
- path-IC ≥ 0.04
- DSR > 0.95 (strict)
- Post-cost Sharpe ≥ 1.0
- History ≥ 252 days

Single-layer + double-stack cap at `current_paper`. Macro-overlay exempt from path-IC.

## Numbering note

Memo labels this rule "LOCK-015". Repo LOCK-015 was already taken (2026-05-24, MarketState
v1.2.0). This PR ships in-repo as LOCK-018, next free slot after LOCK-017 (#69).

Pattern continues from PR #68 (LOCK-016) and PR #69 (LOCK-017). See
`optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2 for the
full memo↔repo collision table (Board-approved 2026-05-24 D1).

## Files

- `optionsr_logs/decisions/LOCK-018.md` (NEW, hashed in `lock_manifest.txt`)
- `config/ship_rule.yaml` (NEW, sole SoT for thresholds)
- `src/optionsr/promotion/{__init__.py,gate.py}` (NEW)
- `tests/promotion/test_lock_018_promotion_gate.py` (14 tests)
- `optionsr_logs/lock_manifest.txt` (+1 entry, 19 total)
- `optionsr_logs/PROGRESS.md` + `MASTER_LOG.md` (session entry)

## DSR implementation

Wraps existing `src/optionsr/lib/afml/dsr.deflated_sharpe` (AFML §14.2, Bailey-LdP 2014).
`trial_count` read from LOCK-011 `trial_manifest.json` by caller.

## Refs

- Research Memo v2.0 Part 5 §LOCK-015 (pp. 101-102)
- AFML Ch. 7 (cross-validation), Ch. 14.2 (DSR)
- Bailey & López de Prado (2014), "The Deflated Sharpe Ratio"
- `PHASE9_reconciliation_memo.md` Board decisions D1, D2

## CI

9/9 checks expected green.

— Do NOT merge. Wait for `merge it` approval.
```

---

## After this PR merges

Per `PHASE9_reconciliation_memo.md` §8 build sequence:

1. **LOCK-019** — memo §LOCK-013 TS-VRP indicator candidate (`atmIv30d/atmIv60d` + `iv30d/orFcst20d` ratios). Includes the `pyarrow.parquet.read_schema` confirmation gate on a SPY cores parquet.
2. **Strategy 005 un-hold** — patch card + prompt per reconciliation memo §4 action items (8 fixes), run LOCK-016 linter against card, then Lead-Strategy executes.
3. **LOCK-020 + LOCK-021** — memo §LOCK-010 (S-SKEW) + §LOCK-011 (S-FLOW-PERSIST) in same Board cycle.
4. **LOCK-022** — memo §LOCK-009 DISP (after citation flip + scope decision).

---

*End of prompt. Acknowledge mission + branch creation in chat; do not start writing files until explicit go-ahead.*
