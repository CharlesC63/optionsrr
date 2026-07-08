# PR-LOCK-012 — Lead Prompt: Visual-Only Demotion List Ratification

**Status:** Ready to execute (post Q.4 merge)
**Estimated effort:** 1 session, ~2 hours
**Risk:** Low — pure governance, no data pipeline changes
**Approval gate:** Per-PR approval per standing rules ("merge it" / "approved" / "merge PR #N")

---

## Mission

Ratify **LOCK-012** from `OptionsRR_Strategy_Research_v2.0.pdf` (Part 5): a permanent, explicit ban on visual-only/scanner-tool indicators entering the feature store. The three founding entries are **HiLoElite**, **SamCloud**, and **SwingLevels**, plus a standing registry-pattern rule covering any future visual-only tool.

This PR delivers three artifacts:
1. The LOCK-012 markdown file (governance doc).
2. A `register_feature()` linter that blocks contaminated names at the feature-store boundary.
3. Tests for the linter.

## Why this LOCK matters (commit-message-grade rationale)

Three compounding failure modes are addressed:

- **Look-ahead contamination (SwingLevels).** SwingLevels confirms a swing high at bar T using price from bars T+1…T+N in its visual rendering. Training labels derived from this visual embed future information; a causal Python re-implementation diverges by construction, producing AUC inflation that collapses in live trading — the canonical AFML Ch. 7 data-snooping failure.
- **Unverifiable specification / implementation drift (HiLoElite, SamCloud).** Proprietary Pine Script with undocumented multi-timeframe lookbacks (HiLoElite) and unpublished Ichimoku parameters (SamCloud) cannot be replicated to parity in a deterministic Python pipeline; feature drift between backtest and live is guaranteed.
- **Non-reproducible pipeline contamination (scanner tools).** TOS Scanner outputs depend on server-side filtering and refresh latency that cannot be replicated. Allowing any scanner export into `feature_registry` breaks LOCK-008's reproducibility invariant for the entire Discovery Swarm.

All three risks are regime-independent — the ban is permanent.

---

## Branch + commit hygiene

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main
git pull
git checkout -b lock-012-visual-demote
```

**Commit message format:**
```
LOCK-012: ratify visual-only demotion list

- Ban HiLoElite, SamCloud, SwingLevels from feature store
- Add register_feature() linter with prefix-match + named-tool guard
- Add registry-pattern clause so future visual tools demote administratively
- Tests cover blocked names, allowed names, and prefix-match cases

Refs: Research_Memo_v2.0 Part 5 §LOCK-012; AFML Ch. 3, Ch. 7
```

**Standing rules:**
- NO `Co-Authored-By: Claude`
- NO `🤖 Generated with Claude Code`
- Leave the ~50-file pre-existing formatter drift alone
- Wait for explicit "merge it" before merging

---

## Files to create / modify

### 1. `docs/locks/LOCK-012_visual_only_demotion.md` (NEW)

```markdown
# LOCK-012 — Visual-Only Demotion List

**Status:** RATIFIED
**Ratified:** <YYYY-MM-DD>
**Source:** OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-012
**Methodology basis:** AFML Ch. 3 (labeling), Ch. 7 (data-snooping/look-ahead)

## 1. Rule

The following indicators are PERMANENTLY BANNED from the OptionsRR feature store
(`feature_registry`):

| Tool | Failure mode |
|---|---|
| **HiLoElite** | Unverifiable specification — proprietary Pine Script with undocumented multi-timeframe lookbacks; implementation drift between backtest and live is guaranteed |
| **SamCloud** | Unverifiable specification — modified Ichimoku with unpublished parameters |
| **SwingLevels** | Look-ahead contamination — confirms swing high at bar T using bars T+1…T+N in visual rendering; causal Python re-implementation diverges by construction |

Any indicator originating from a chart-rendering tool, broker scanner export, or
visual confirmation pattern that cannot meet the parity test in §4 is
automatically demoted under the registry-pattern rule in §5 — no Board vote
required.

## 2. Enforcement

Primary control: `register_feature()` linter in `src/optionsr/features/registry.py`
fires at the moment of registration. Zero overhead for compliant features;
actionable `ValueError` for any prefix-match or named-tool hit.

Secondary control: PR attestation checklist (see §6).

## 3. Scope

- Applies to: every entry into `feature_registry`.
- Does NOT apply to: human analyst review, discretionary commentary, or
  visualizations consumed outside the model pipeline (e.g., dashboards).

## 4. Parity test (for §5 registry-pattern rule)

An indicator is admissible only if ALL of the following hold:

1. **Causal:** Computed at bar T using only data from bars ≤ T.
2. **Deterministic:** Reproducible bit-exact from raw OHLCV/options/flow inputs.
3. **Specified:** Full mathematical/algorithmic specification available; no
   "see vendor docs" hand-waves.
4. **Verifiable:** Two independent implementations match to <1e-6 numerical
   tolerance on a 252-bar sample.

Failure of ANY criterion ⇒ visual-only demotion under §5.

## 5. Registry-pattern rule (founding members + open class)

The three named entries above are the founding membership. Any future indicator
that fails §4 is added to the registry by the feature-store maintainer via PR,
attested under §6. **No Board vote is required** to demote a non-compliant tool —
the rule is on the principle, not the specific list.

Removal from the demotion list requires Board ratification.

## 6. PR attestation checklist

Every PR that calls `register_feature()` must include in its description:

```
LOCK-012 attestation:
- [ ] Feature does not originate from HiLoElite / SamCloud / SwingLevels
- [ ] Feature does not originate from any chart-rendering or scanner tool
- [ ] Feature passes §4 parity test (causal, deterministic, specified, verifiable)
- [ ] Feature name does not begin with `visual_`
```

## 7. Revoke condition

This LOCK does not have a revoke condition — the AFML principles it enforces
are timeless. Amendment requires Board ratification per standard governance.

## 8. References

- AFML (López de Prado 2018), Ch. 3 (labeling) and Ch. 7 (data-snooping)
- LOCK-008 (Discovery Swarm reproducibility invariant)
```

### 2. `src/optionsr/features/registry.py` — extend `register_feature()`

Add the linter at the top of the existing function (or create the function if it doesn't exist). The linter must:

```python
# At module scope
_BANNED_TOOLS = frozenset({
    # LOCK-012 founding members
    "hiloelite", "hilo_elite", "hiloelitepro",
    "samcloud", "sam_cloud",
    "swinglevels", "swing_levels",
})

_BANNED_PREFIXES = ("visual_",)  # LOCK-012 §5 catch-all


def _lock_012_lint(feature_name: str) -> None:
    """
    LOCK-012 enforcement.

    Raises ValueError if the candidate feature name matches a banned tool
    or a banned prefix. Case-insensitive on tool names; case-sensitive on
    prefixes (snake_case convention).
    """
    name_lower = feature_name.lower()

    # Named-tool guard
    for banned in _BANNED_TOOLS:
        if banned in name_lower:
            raise ValueError(
                f"LOCK-012 violation: feature name '{feature_name}' "
                f"references banned tool '{banned}'. "
                f"See docs/locks/LOCK-012_visual_only_demotion.md"
            )

    # Prefix guard (catch-all for future visual tools)
    for prefix in _BANNED_PREFIXES:
        if feature_name.startswith(prefix):
            raise ValueError(
                f"LOCK-012 violation: feature name '{feature_name}' "
                f"begins with reserved prefix '{prefix}'. "
                f"See docs/locks/LOCK-012_visual_only_demotion.md"
            )


def register_feature(name: str, ...existing args...) -> ...:
    _lock_012_lint(name)
    # ... existing logic ...
```

**If `registry.py` does not exist**, create it with:
- `register_feature(name, sleeve, dtype, source, description)` signature
- The `_lock_012_lint` enforcement at top
- A module-level `FEATURE_REGISTRY: dict[str, FeatureSpec]` dict
- A `FeatureSpec` dataclass

Look for any existing feature-registration call sites (`grep -rn "register_feature" src/`) and ensure they still pass.

### 3. `tests/test_lock_012_linter.py` (NEW)

```python
"""LOCK-012 enforcement tests."""
import pytest
from optionsr.features.registry import register_feature, _lock_012_lint


class TestLock012BannedTools:
    @pytest.mark.parametrize("name", [
        "hiloelite_signal",
        "HiLoElite_long",
        "samcloud_state",
        "SAMCLOUD_BREAK",
        "swinglevels_pivot",
        "swing_levels_high",
    ])
    def test_banned_tool_names_rejected(self, name):
        with pytest.raises(ValueError, match="LOCK-012 violation"):
            _lock_012_lint(name)


class TestLock012Prefixes:
    @pytest.mark.parametrize("name", [
        "visual_breakout",
        "visual_pivot_state",
    ])
    def test_visual_prefix_rejected(self, name):
        with pytest.raises(ValueError, match="LOCK-012 violation"):
            _lock_012_lint(name)


class TestLock012Allowed:
    @pytest.mark.parametrize("name", [
        "s_iv_iv30d",
        "s_flow_persist_score",
        "s_skew_put25_z",
        "s_gex_net_sign",
        "b3_ensemble_score",
        "ts_vrp_ratio",
        "vrp_adj_zscore",
        # Legitimate substrings that should NOT trigger
        "cloud_provider_flag",  # contains 'cloud' but not 'samcloud'
        "level_break",  # contains 'level' but not 'swinglevels'
    ])
    def test_allowed_names_pass(self, name):
        # Should not raise
        _lock_012_lint(name)


class TestLock012Integration:
    def test_register_feature_blocks_banned(self):
        with pytest.raises(ValueError, match="LOCK-012 violation"):
            register_feature(
                name="hiloelite_state",
                sleeve="L1",
                dtype="float64",
                source="chart_tool",
                description="should not register",
            )

    def test_register_feature_allows_valid(self):
        # Should succeed without exception (verify via no-raise)
        register_feature(
            name="test_s_iv_iv30d_zscore",
            sleeve="L2",
            dtype="float64",
            source="orats_summaries",
            description="test feature",
        )
```

**Verify all tests pass:** `pytest tests/test_lock_012_linter.py -v`

---

## PR description template

```
## LOCK-012 — Visual-Only Demotion List Ratification

Ratifies LOCK-012 from Research Memo v2.0 (Part 5). Bans HiLoElite, SamCloud,
and SwingLevels from the feature store and establishes a registry-pattern
rule for future visual-only tools.

### What this LOCK does
- Permanent governance ban on three named tools (founding members)
- Open-class principle: any indicator failing the parity test (§4) is
  administratively demoted — no Board vote required
- `register_feature()` linter enforces at point of contamination
- PR attestation checklist for future feature-adding PRs

### AFML basis
- Ch. 3 (labeling): forbids labels derived from non-causal visual confirmation
- Ch. 7 (data-snooping): forbids look-ahead embedded in indicator construction

### Why now (pre-Q.4-dependent strategies)
Closes the contamination window before LOCK-010/011/013 add new feature sources
to the registry. Zero data prereqs, zero Q-chain dependency.

### Files
- `docs/locks/LOCK-012_visual_only_demotion.md` (NEW)
- `src/optionsr/features/registry.py` (extended)
- `tests/test_lock_012_linter.py` (NEW)

### Test plan
- pytest tests/test_lock_012_linter.py -v  # all green
- Existing feature-registration call sites verified to still pass

### LOCK-012 attestation (self-check)
- [x] Feature does not originate from HiLoElite / SamCloud / SwingLevels
- [x] Feature does not originate from any chart-rendering or scanner tool
- [x] Feature passes §4 parity test
- [x] Feature name does not begin with `visual_`

Refs: Research_Memo_v2.0 Part 5 §LOCK-012
```

---

## Acceptance criteria

1. `docs/locks/LOCK-012_visual_only_demotion.md` exists with all 8 sections.
2. `register_feature()` rejects all banned tool names (case-insensitive) and the `visual_` prefix.
3. `tests/test_lock_012_linter.py` passes with ≥8 test cases (banned names, prefixes, allowed names, integration).
4. CI green.
5. Substring false-positives ruled out (e.g., `cloud_provider_flag` must pass).
6. No `Co-Authored-By: Claude` / `🤖 Generated with Claude Code` in commit.

---

## Halt conditions

- Tests fail and root cause is non-trivial → write findings to `optionsr_logs/handoffs/PR-LOCK-012_blocker.md`, do not force merge.
- Existing `registry.py` has a different signature than assumed → adapt the linter integration to match existing code; document the deviation in the PR body.
- Feature-name collision with an existing legitimate feature (e.g., something already uses `cloud_` substring) → triage; if the existing feature is legitimate per §4, refine the lint to be more precise (substring boundary check).

## Post-merge

- Append MASTER_LOG row: `| <date> | LOCK-012 | <PR#> | Ratified visual-only demotion ban; register_feature() linter live |`
- Update `docs/locks/INDEX.md` if it exists.
