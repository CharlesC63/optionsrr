# PR-LOCK-017 — Lead Prompt: Confluence-Score Primary-Model Architecture Ratification (memo §LOCK-014)

**Status:** Ready to execute (post PR #68 / LOCK-016 merge on main `ca1dd92`)
**Estimated effort:** 1 session, ~3 hours
**Risk:** Medium — architectural decision that constrains all future sleeves
**Approval gate:** Per-PR approval per standing rules

---

## ⚠️ Numbering collision — READ FIRST

The research memo (v2.0 Part 5) labels this rule **"LOCK-014"**. In the repo `optionsr_logs/decisions/`, **LOCK-014 is already RATIFIED** for the Confluence-score architecture (2026-05-21). This PR therefore ships in-repo as **LOCK-017** — the next free repo slot after LOCK-016 (visual-only demotion, merged 2026-05-24 via PR #68).

Memo source citation is preserved verbatim ("Research_Memo_v2.0 Part 5 §LOCK-014") inside the LOCK file. Same renumbering pattern as PR #68.

**Broader collision flag (do NOT fix in this PR):** memo LOCK-009 through LOCK-015 all collide with already-ratified repo LOCKs covering different topics. A separate Board-level housekeeping pass will map the full set. Future memo-§LOCK ratifications will continue picking the next free repo slot and citing the memo number as source — same as LOCK-016 and now LOCK-017.

---

## Mission

Ratify memo §LOCK-014 as repo **LOCK-017**: the ≤5-feature primary-model rule, with the confluence score relegated to meta-labeler input only. This LOCK must ratify **before** further memo-§LOCK-009/010/011/013 sleeve-spec ratifications.

Two key triage corrections to apply:

1. **Citation fix.** Memo cites "AFML Ch. 3" for the ≤5-feature rule. Ch. 3 covers labeling and meta-labeling architecture — not a feature-count rule. Correct grounds: **Ch. 3 (meta-labeling architecture) + Ch. 11–12 (CPCV / overfitting)**. The substance is sound; citation must be precise.
2. **Per-sleeve feature register.** Triage found DISP and TS-VRP-Calendar both hit exactly 5 with zero slack. A `feature_slots.yml` registry is mandatory to make compliance enforceable, not aspirational.

---

## Why this LOCK matters

- **Primary model parsimony.** AFML CPCV separation degrades when primary-model dimensionality exceeds the effective sample-size-per-fold. ≤5 features keeps CPCV valid for OptionsRR's signal-frequency profile.
- **Two-tier architecture.** Primary model = rule-based binary entry signal. Meta-labeler = consumes confluence score + stack count + per-layer scores + primary signal output → outputs probability `p` → fractional Kelly `f = 0.25 × (2Φ(p) − 1)`. Confluence is NEVER a primary feature; it is filter (binary gate via `min_stack`) and sizing dial (continuous via meta-labeler).
- **Cross-LOCK pressure.** Without this rule in place, future memo-§LOCK-013 (TS-VRP) ratification could legitimately add 2 primary features to a sleeve already at 3 — quietly breaching parsimony. The cap must precede the candidates.

---

## Branch + commit hygiene

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main
git pull --ff-only
git checkout -b lock-017-feature-cap
```

**Commit message:**
```
LOCK-017: ratify ≤5-feature primary model + meta-labeler architecture

- Hard cap of 5 features per strategy primary model
- Confluence score relegated to meta-labeler input only (never primary)
- Add feature_slots.yml registry (per-sleeve slot accounting)
- Add slot-budget linter at strategy registration
- Cite Ch. 3 (meta-labeling) + Ch. 11-12 (CPCV/overfitting) — corrected from Ch. 3 only

Numbered LOCK-017 in repo (memo Part 5 'LOCK-014' collides with the
already-ratified Confluence-architecture LOCK-014 from 2026-05-21). See PR
description for the broader memo-vs-repo numbering collision flag.

Refs: Research_Memo_v2.0 Part 5 §LOCK-014; AFML Ch. 3, 11, 12
```

**Standing rules:** no `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`, leave pre-existing formatter drift untouched, open PR but DO NOT merge — wait for "merge it".

---

## Files to create / modify

### 1. `optionsr_logs/decisions/LOCK-017.md` (NEW)

NOTE: file lives under `optionsr_logs/decisions/` (NOT `docs/locks/`) — matches repo convention used by all 16 prior LOCKs.

```markdown
# LOCK-017 · Confluence-Score Primary-Model Architecture
Date: <YYYY-MM-DD>
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-014 (memo-internal numbering)
Methodology basis: AFML Ch. 3 (meta-labeling architecture); Ch. 11 (CPCV); Ch. 12 (overfitting / DSR)

> Numbering note: the research memo labels this rule "LOCK-014". In the repo
> `optionsr_logs/decisions/`, LOCK-014 is already taken by the Confluence
> architecture decision (ratified 2026-05-21). This LOCK is therefore filed as
> LOCK-017 in the repo while citing §LOCK-014 of the memo. See PR description
> for the broader memo-vs-repo numbering collision flag.

## 1. Rule

A strategy's PRIMARY MODEL — the rule-based component that generates the binary
entry signal — MUST contain at most **5 features**.

The confluence score `C_t` and `stack_count` are NEVER primary-model features.
They are inputs to the META-LABELER, which consumes the primary signal output
and the confluence telemetry to produce a calibrated probability `p`, fed into
the fractional Kelly sizing rule `f = 0.25 × (2Φ(p) − 1)`.

## 2. Two-tier architecture

```
              ┌─────────────────────────────────────────┐
              │           PRIMARY MODEL                 │
              │  Rule-based, ≤5 features                │
              │  Output: binary {0, 1} entry signal     │
              └────────────────────┬────────────────────┘
                                   │
                                   ▼
              ┌─────────────────────────────────────────┐
              │           META-LABELER                  │
              │  Inputs: primary signal +               │
              │    stack_count, C_t,                    │
              │    L1/L2/L3/L4 scores,                  │
              │    regime label (LOCK-006)              │
              │  Output: calibrated probability p       │
              └────────────────────┬────────────────────┘
                                   │
                                   ▼
              ┌─────────────────────────────────────────┐
              │  Position sizing: f = 0.25 × (2Φ(p)−1)  │
              └─────────────────────────────────────────┘
```

The Hypothesis Agent (LOCK-004) is firewalled from confluence outputs to
preserve a selection-bias-free reference.

## 3. Feature-slot accounting

Each strategy declares its primary-model features in `config/feature_slots.yml`:

```yaml
strategies:
  strategy_001_b3_caprev:
    sleeve: B3
    grade: four_stack
    primary_features:
      - s_iv_ivrank_band      # L2
      - s_skew_put25_z        # L2 (memo §LOCK-010, pending repo ratification)
      - s_flow_persist_score  # L3 (memo §LOCK-011, pending repo ratification)
      - b3_ensemble_score     # L1 (composite, counts as 1 slot)
      - insider_buy_30d       # L4
    slot_count: 5  # AT CAP
    notes: "Adding a 6th feature requires LOCK-017 amendment vote."
```

The `slot_count` MUST equal `len(primary_features)`. The linter enforces this.

## 4. Composite features = 1 slot

A composite indicator (e.g., `b3_ensemble_score` aggregating 25 sub-parts)
counts as ONE primary-model slot regardless of internal complexity, PROVIDED:

- The composite is computed deterministically from its inputs at bar T (LOCK-016 §4 parity test).
- The composite is named with a single feature identifier in `feature_slots.yml`.
- The composite is NOT decomposed into its sub-parts inside the primary model.

Memo §LOCK-011's `s_flow_persist_score` (rolling count + premium sum + decay-weighted
score) is treated as ONE composite slot. The three sub-features may all be
exposed to the meta-labeler.

## 5. Regime label placement

The regime label produced by LOCK-006 / MarketState v1.2.0 (repo LOCK-015) enters the
META-LABELER, not the primary model. Rationale: regime is a state variable
applied as a multiplicative weight (see Part 4 of the memo, crisis override
shifts L3 weight to 0.50), not a directional feature.

Exception: a sleeve MAY use regime as a primary feature only if it frees up a
more informative slot AND the substitution is documented in
`feature_slots.yml` notes. This exception requires explicit reviewer approval
on the strategy's ratification PR.

## 6. Enforcement

`src/optionsr/strategies/validator.py::validate_strategy_spec()` is called
at strategy ratification time. It:

1. Loads `config/feature_slots.yml`.
2. For each strategy entry: assert `len(primary_features) ≤ 5`.
3. Assert no feature in `primary_features` is `stack_count`, `confluence_score`,
   `C_t`, or any per-layer score (`L1_score`, `L2_score`, etc.).
4. Assert composite features are listed as a single identifier.

CI runs `validate_strategy_spec()` against every PR that modifies
`feature_slots.yml`.

## 7. Sub-feature counting clarification

For memo §LOCK-011 specifically: `s_flow_persist_score` is the canonical composite
slot. Sleeves consuming flow persistence MUST use the composite as their
primary-model slot; the raw `repeat_sweep_count_5d` and `sweep_prem_total_5d`
go to the meta-labeler ONLY.

## 8. Cross-LOCK conflicts (HIGH visibility list)

The following strategies are AT CAP under current designs:

| Strategy | Sleeve | Slots used | Slack |
|---|---|---|---|
| 001 B3-CapRev-4Stack | B3 | 5 | 0 |
| 004 DISP-ShortCorr-4Stack | DISP | 5 | 0 |
| 012 TS-VRP-Calendar | D | 5 | 0 |

Any 6th-feature variant of these strategies requires formal LOCK-017 amendment.

## 9. Revoke / amend conditions

Amendment requires Board ratification. The ≤5 cap may be revisited if and
only if OptionsRR's effective sample-size-per-CPCV-fold materially exceeds
AFML Ch. 11 thresholds for higher-dimensional primary models (currently
not the case at 252d × 23 tickers).

## 10. References

- AFML (López de Prado 2018), Ch. 3 (meta-labeling), Ch. 11 (CPCV), Ch. 12 (DSR)
- LOCK-004 (Hypothesis Agent firewall)
- LOCK-006 (Regime label / MarketState)
- LOCK-008 (Discovery Swarm reproducibility)
- LOCK-016 (Visual-only demotion list; §4 parity test referenced in §4 above)
- Memo §LOCK-015 (Promotion gate — consumes meta-labeler output for sizing; pending repo ratification under a future LOCK slot)
```

### 2. `optionsr_logs/decisions/lock_manifest.txt` — APPEND

After writing `LOCK-017.md`, compute its sha256 and append exactly one line:

```bash
shasum -a 256 optionsr_logs/decisions/LOCK-017.md >> optionsr_logs/decisions/lock_manifest.txt
```

Then verify all 18 entries from repo root:

```bash
cd optionsr_logs/decisions && shasum -a 256 -c lock_manifest.txt
# expected: 18× "OK", exit 0
cd ../..
```

(Run shasum from inside `optionsr_logs/decisions/` because manifest filenames are bare basenames, not paths — same gotcha PR #68 hit.)

### 3. `config/feature_slots.yml` (NEW)

Seed the registry with the strategies referenced in Memo v2.0 Part 6 Top-10.
Fill in the primary-feature lists from the memo's pseudocode where available;
mark TBD where the strategy hasn't been built yet (most of them). Example
entries for the at-cap strategies — reconcile against the actual memo content
for any inconsistencies:

```yaml
# config/feature_slots.yml
# LOCK-017 — per-strategy primary-model feature accounting
# (memo §LOCK-014; renumbered to LOCK-017 in repo due to collision)
# Hard cap: 5 features per primary model. Composite features = 1 slot.

version: 1
governance: LOCK-017

strategies:

  strategy_001_b3_caprev_4stack:
    sleeve: B3
    grade: four_stack
    priority: 1
    status: planned
    primary_features:
      - b3_ensemble_score        # L1 composite (counts as 1)
      - s_iv_ivrank_band         # L2 — LOCK-001/008 era
      - s_skew_put25_z           # L2 — memo §LOCK-010 (pending repo)
      - s_flow_persist_score     # L3 composite — memo §LOCK-011 (pending repo)
      - insider_buy_30d          # L4
    slot_count: 5
    at_cap: true
    notes: "AT CAP. Adding a 6th feature requires LOCK-017 amendment."

  strategy_004_disp_shortcorr_4stack:
    sleeve: DISP
    grade: four_stack
    priority: 10
    status: held_2027
    primary_features:
      - crp_spread               # L2 — memo §LOCK-009 (pending repo)
      - s_skew_put25_z           # L2 — memo §LOCK-010 (pending repo)
      - s_flow_index_put_ratio   # L3
      - gate_index_rangebound    # L1
      - ts_vrp_ratio             # L2 — memo §LOCK-013 (pending repo)
    slot_count: 5
    at_cap: true
    notes: "AT CAP. Held for 2027 — pilot universe expansion required."

  strategy_005_vrp_ic_index:
    sleeve: D
    grade: triple_stack
    priority: 2
    status: ship_ready
    primary_features:
      - vrp_adj_zscore           # L2 — memo §LOCK-013 (pending repo)
      - ivrank_1y_pct            # L2
      - gex_net_sign             # L3
      - oscillator_state         # L1
    slot_count: 4
    at_cap: false
    notes: "Headroom for 1 future feature."

  strategy_012_ts_vrp_calendar:
    sleeve: D
    grade: triple_stack
    priority: 7
    status: planned
    primary_features:
      - ts_vrp_ratio             # L2 — memo §LOCK-013 (pending repo)
      - vrp_adj_zscore           # L2 — memo §LOCK-013 (pending repo)
      - compression_state        # L1
      - tide_neutral_flow        # L3
      - regime_anchor            # L1 (regime-as-primary exception per §5)
    slot_count: 5
    at_cap: true
    notes: |
      AT CAP. Uses regime-as-primary-feature exception (LOCK-017 §5);
      substitution approved because regime materially gates the calendar
      structure entry timing. Document in ratification PR.

  # Add remaining top-10 entries (006, 007, 008, 009, 010, 011) as `tbd`
  # entries — placeholder strategies that will be filled in at build time.
```

### 4. `src/optionsr/strategies/validator.py` — extend (or create)

Add `validate_strategy_spec()` (or create the file if absent). Must implement §6 enforcement:

```python
"""Strategy-spec validator with LOCK-017 enforcement.

LOCK-017 (≤5-feature primary-model cap, memo §LOCK-014) enforces hard
constraints on `config/feature_slots.yml` at strategy ratification time.
"""

from __future__ import annotations

from pathlib import Path

import yaml

_FEATURE_SLOTS_PATH = Path("config/feature_slots.yml")
_MAX_PRIMARY_FEATURES = 5
_FORBIDDEN_PRIMARY = frozenset({
    "stack_count", "confluence_score", "c_t",
    "l1_score", "l2_score", "l3_score", "l4_score",
})


def validate_strategy_spec(spec_path: Path = _FEATURE_SLOTS_PATH) -> None:
    """LOCK-017 enforcement. Raises ValueError on first violation.

    See optionsr_logs/decisions/LOCK-017.md for the full rule.
    """
    with spec_path.open() as f:
        spec = yaml.safe_load(f)

    if spec.get("governance") != "LOCK-017":
        raise ValueError(
            f"{spec_path}: governance header must be 'LOCK-017'"
        )

    for sid, sdata in spec.get("strategies", {}).items():
        features = sdata.get("primary_features", [])
        slot_count = sdata.get("slot_count")

        # Rule 1: ≤5 features
        if len(features) > _MAX_PRIMARY_FEATURES:
            raise ValueError(
                f"LOCK-017 violation in {sid}: "
                f"{len(features)} primary features (max {_MAX_PRIMARY_FEATURES}). "
                f"See optionsr_logs/decisions/LOCK-017.md"
            )

        # Rule 2: slot_count matches list length
        if slot_count != len(features):
            raise ValueError(
                f"LOCK-017 violation in {sid}: "
                f"slot_count={slot_count} does not match "
                f"len(primary_features)={len(features)}"
            )

        # Rule 3: forbidden confluence-telemetry primaries
        for feat in features:
            if feat.lower() in _FORBIDDEN_PRIMARY:
                raise ValueError(
                    f"LOCK-017 violation in {sid}: "
                    f"'{feat}' is meta-labeler input only, never primary"
                )

        # Rule 4: at_cap flag consistency
        if len(features) == _MAX_PRIMARY_FEATURES:
            if not sdata.get("at_cap", False):
                raise ValueError(
                    f"LOCK-017 violation in {sid}: "
                    f"primary_features at cap (5) but at_cap flag is false"
                )
```

If `src/optionsr/strategies/` does not exist, create it with an `__init__.py`.
If `src/optionsr/strategies/__init__.py` already exists, do NOT modify it.

### 5. `tests/test_lock_017_validator.py` (NEW)

```python
"""LOCK-017 enforcement tests (memo §LOCK-014)."""
import textwrap
from pathlib import Path
import pytest
import yaml

from optionsr.strategies.validator import validate_strategy_spec


def _write_spec(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "feature_slots.yml"
    p.write_text(textwrap.dedent(body))
    return p


class TestLock017Pass:
    def test_minimal_compliant_spec(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              test_strat:
                sleeve: D
                grade: triple_stack
                priority: 99
                status: planned
                primary_features: [a, b, c]
                slot_count: 3
                at_cap: false
        """)
        validate_strategy_spec(spec)  # no raise

    def test_at_cap_compliant(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              cap_strat:
                primary_features: [a, b, c, d, e]
                slot_count: 5
                at_cap: true
        """)
        validate_strategy_spec(spec)  # no raise


class TestLock017Fail:
    def test_six_features_rejected(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              bloated:
                primary_features: [a, b, c, d, e, f]
                slot_count: 6
                at_cap: true
        """)
        with pytest.raises(ValueError, match="6 primary features"):
            validate_strategy_spec(spec)

    def test_slot_count_mismatch_rejected(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              wrong_count:
                primary_features: [a, b, c]
                slot_count: 4
                at_cap: false
        """)
        with pytest.raises(ValueError, match="slot_count=4"):
            validate_strategy_spec(spec)

    def test_confluence_as_primary_rejected(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              illegal:
                primary_features: [a, b, stack_count]
                slot_count: 3
                at_cap: false
        """)
        with pytest.raises(ValueError, match="meta-labeler input only"):
            validate_strategy_spec(spec)

    def test_l2_score_as_primary_rejected(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              illegal:
                primary_features: [a, L2_score]
                slot_count: 2
                at_cap: false
        """)
        with pytest.raises(ValueError, match="meta-labeler input only"):
            validate_strategy_spec(spec)

    def test_at_cap_flag_missing_rejected(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-017
            strategies:
              capped_no_flag:
                primary_features: [a, b, c, d, e]
                slot_count: 5
                at_cap: false
        """)
        with pytest.raises(ValueError, match="at_cap flag is false"):
            validate_strategy_spec(spec)

    def test_missing_governance_header_rejected(self, tmp_path):
        spec = _write_spec(tmp_path, """
            version: 1
            strategies: {}
        """)
        with pytest.raises(ValueError, match="governance header"):
            validate_strategy_spec(spec)

    def test_wrong_governance_header_rejected(self, tmp_path):
        # Catch accidental "LOCK-014" instead of "LOCK-017"
        spec = _write_spec(tmp_path, """
            version: 1
            governance: LOCK-014
            strategies: {}
        """)
        with pytest.raises(ValueError, match="governance header"):
            validate_strategy_spec(spec)


class TestLock017RealConfig:
    def test_committed_config_passes(self):
        """The actual config/feature_slots.yml committed to the repo must pass."""
        validate_strategy_spec()
```

### 6. CI hook

If `pyproject.toml` / `pytest.ini` defines a test discovery path, ensure
`tests/test_lock_017_validator.py` is collected. If there is a separate CI
script that runs validators on every PR, add a step:

```bash
python -c "from optionsr.strategies.validator import validate_strategy_spec; validate_strategy_spec()"
```

If the repo uses `tests/features/` for LOCK-016 and you want symmetry, you may
place this at `tests/strategies/test_lock_017_validator.py` instead — but match
whatever conftest.py expects.

---

## PR description template

```
## LOCK-017 — Confluence-Score Primary-Model Architecture Ratification

Ratifies the ≤5-feature primary-model rule from **Research Memo v2.0 Part 5**
(labelled §LOCK-014 in the memo; filed as **LOCK-017** in-repo — see Numbering
note below). Hard cap of 5 features per strategy primary model, with confluence
score / stack count relegated to meta-labeler input only.

### What this LOCK does
- Two-tier architecture: rule-based primary model (≤5 features) →
  meta-labeler (consumes confluence telemetry) → fractional Kelly sizing
- Per-strategy `feature_slots.yml` registry with at-cap flagging
- CI-enforced validator (`validate_strategy_spec()`)
- Documents 3 at-cap strategies (001, 004, 012); 1 uses regime-as-primary
  exception (012) with documented rationale

### AFML basis
- **Ch. 3 (meta-labeling):** architectural separation of primary signal and probability calibration
- **Ch. 11 (CPCV):** primary-model dimensionality must stay below effective-sample-size-per-fold
- **Ch. 12 (DSR / overfitting):** parsimony reduces overfit-probability surface

### Why now
Cap must precede candidates. Without LOCK-017 in place, future memo-§LOCK-013
ratification could legitimately push DISP and TS-VRP-Calendar past 5 features.

### Numbering note (memo vs repo)
The handoff prompt and Research Memo v2.0 both label this rule "LOCK-014".
However, `optionsr_logs/decisions/LOCK-014.md` is already RATIFIED for the
Confluence architecture (2026-05-21). To preserve all downstream references,
this PR uses the next free repo slot: **LOCK-017**. The memo source citation
is preserved verbatim ("Research_Memo_v2.0 Part 5 §LOCK-014") inside the LOCK
file.

**Broader collision flag** (not fixed in this PR): the memo's LOCK-009 through
LOCK-015 numbering overlaps with already-ratified repo LOCKs covering different
topics. Future memo-§LOCK ratifications should pick the next free repo slot and
cite the memo number as the source. A separate housekeeping pass can map the
full collision set; this PR only touches LOCK-017. Pattern is identical to
PR #68 (LOCK-016, memo §LOCK-012).

### Triage corrections applied
- Citation: AFML Ch. 3 (meta-labeling) + Ch. 11 (CPCV) + Ch. 12 (DSR);
  memo's "Ch. 3 only" was imprecise
- Per-sleeve feature register added (memo did not enforce; triage flagged
  as compliance gap)
- Composite-feature slot rule clarified (memo §LOCK-011 's_flow_persist_score' = 1 slot)
- Sub-features → meta-labeler only

### Files
- `optionsr_logs/decisions/LOCK-017.md` (NEW)
- `optionsr_logs/decisions/lock_manifest.txt` (append sha256)
- `config/feature_slots.yml` (NEW)
- `src/optionsr/strategies/validator.py` (new function `validate_strategy_spec`)
- `tests/test_lock_017_validator.py` (NEW)

### Test plan
- [x] `pytest tests/test_lock_017_validator.py -v` — green locally
- [x] `shasum -a 256 -c optionsr_logs/decisions/lock_manifest.txt` — all 18 entries OK
- [x] Real config passes: `validate_strategy_spec()` no-raise
- [x] CI hook runs validator on every PR

### LOCK-016 attestation (self-check)
This PR does NOT register any new feature via `register_feature()` — it only
defines the slot-cap rule and the feature_slots.yml registry. LOCK-016
attestation N/A.

Refs: Research_Memo_v2.0 Part 5 §LOCK-014; AFML Ch. 3, 11, 12
```

---

## Acceptance criteria

1. `optionsr_logs/decisions/LOCK-017.md` exists with all 10 sections; citation corrected to Ch. 3 + Ch. 11 + Ch. 12.
2. `optionsr_logs/decisions/lock_manifest.txt` appended with LOCK-017.md sha256; full manifest verifies (18 entries OK).
3. `config/feature_slots.yml` exists with at minimum strategies 001, 004, 005, 012; remaining top-10 entries seeded as `tbd`.
4. `validate_strategy_spec()` rejects: >5 features, slot_count mismatch, confluence-telemetry-as-primary, at-cap-flag inconsistency, missing governance header, wrong governance header (e.g., "LOCK-014").
5. Tests pass with ≥10 test cases across pass/fail/real-config classes.
6. CI green; real `feature_slots.yml` passes validator.
7. No `Co-Authored-By: Claude` / `🤖 Generated with Claude Code`.
8. Pre-existing ~50-file formatter drift on main untouched.

---

## Halt conditions

- Memo's primary-feature lists for at-cap strategies differ materially from what's drafted here → reconcile to memo as source of truth, document deviation.
- Existing strategy code already uses `stack_count` as a primary feature → flag the violation in `optionsr_logs/handoffs/PR-LOCK-017_blocker.md` and propose migration plan; do not force merge.
- `validator.py` does not exist and creating a new file conflicts with directory structure → use `src/optionsr/strategies/validator.py`; if that path doesn't fit, ask in handoff doc.
- If you find that the existing repo `LOCK-014.md` (Confluence architecture) is materially DIFFERENT from what the memo §LOCK-014 describes, STOP and surface the discrepancy — do not force renumber over an actually-divergent concept.

---

## Post-merge

- MASTER_LOG row: `| <date> | LOCK-017 (memo §LOCK-014) | <PR#> | Ratified ≤5-feature cap + feature_slots.yml; at-cap: 001/004/012; CI 9/9 PASS |`
- Update PROGRESS.md session summary (the .claude/hooks/progress-required.sh hook will block the closeout commit otherwise — same gotcha PR #68 hit).
- Update LOCK INDEX if it exists.
- The next memo-§LOCK ratification (likely §LOCK-015 promotion gate) can now consume the validated `feature_slots.yml` and will ship as repo **LOCK-018**.

---

## Tooling gotchas (carried forward from PR #68)

- Repo uses Python 3.14 via `.venv/bin/python`. System `python` is not on PATH; system `python3` doesn't have repo deps. Use `.venv/bin/python -m pytest ...`.
- `shasum -a 256 -c lock_manifest.txt` must be run from inside `optionsr_logs/decisions/` because manifest entries are bare basenames.
- `.claude/hooks/progress-required.sh` blocks the post-merge closeout commit unless `PROGRESS.md` is updated. Add the session-summary block BEFORE the merge.
- `.claude/hooks/ruff-after-edit.sh` may fire and reorganize blank lines — that's fine, content stays intact, just re-check the file before commit.
