# PR-REGIME-001 — Lead-Quant execution prompt (R2)

> **Round 2.** Round 1 was invalidated after a verification-protocol miss: I had searched for the dangling card under `src/optionsr/feature_registry/` and incorrectly concluded fugu had hallucinated, when the card actually lives at the repo-root `feature_registry/cards/regime_state.yaml`. Fugu R2 (`PR-REGIME-001_fugu_opinion_v2.md`, 2026-06-26 15:52 ET) re-audited all three competing surfaces with the corrected facts and returned **R2-clean (high confidence)**. Operator ratified fugu's recommendations on Q1–Q4 of fugu §G. This prompt encodes that design.
>
> **HEAD at draft time:** `main@4a5cfd8` (PR #176, M1.2 Massive indices sole-writer). Lineage: `4a5cfd8 ← 0258670 (M1.1) ← 011aacd (M1.0) ← 81bc4fe (LOCK-045) ← 19b4a95b (M0.3 CI-baseline)`.

---

## 1. Mission

Land **PR-REGIME-001** as the **M1.3 Regime Feature Surface** milestone of `OptionsRR_BuildCampaign_RESCOPE_v2.md`.

This is an **additive** PR that introduces a new EOD deterministic feature surface for the regime axes the M2–M3 stack needs to consume — **without** touching the validated `agents/regime.py` HMM+LightGBM classifier or the locked `MarketState` / `RegimeState` contracts.

### Two-role reconciliation (definitive)

The repo currently exhibits three regime-coded artifacts. After this PR they resolve into **two roles and one snapshot**:

| Role | Source | Output | Lock | Status |
|---|---|---|---|---|
| **Role 1 — Classifier (preserved)** | `src/optionsr/agents/regime.py` HMM+LightGBM `regime_v0_1_0` | `RegimeState` 5-label (`trend_up / trend_down / chop / high_vol / crisis`) + distribution | LOCK-003, LOCK-006 | Untouched; sole authority for M2.3 Risk veto label |
| **Role 2 — EOD Regime Feature Surface (new, this PR)** | `indicators/regime_axes.py` (math) + `agents/regime_features.py` (orchestration + writer) | `RegimeFeatures` Pydantic + `RegimeSnapshot` wrapper, serialized to `optionsr_logs/runtime/regime-state.json` | New LOCK (assigned by operator at merge) | This PR ships v1 |
| **Card (rewrite-renamed)** | `feature_registry/cards/regime_state.yaml` (6-vec live-intraday, 0/6 EOD-computable) | n/a | n/a | Renamed to `regime_features.yaml`, rewritten to declare Role 2 |

The card rename is required because `scripts/feature_card_lint.py:138-143` requires `feature_id == filename stem`, and `regime_state` is dangerously confusable with the locked `RegimeState` classifier. The card was never CI-enforced for URI resolution (`feature_card_lint.py` line 81 only checks non-empty string), so this rename is elective coherence, not a CI gate.

---

## 2. Hard rules (read before any edit)

These are bright lines. Violating any of them must abort the PR and ping the operator.

1. **`MarketState` (LOCK-015, v1.2.0) is byte-frozen.** Do not add fields. Do not change defaults. Do not import it into the new computer except as a read-only reference for cross-checking provenance — and even that is optional.
2. **`RegimeState` (LOCK-003) is byte-frozen.** Do not add fields. Do not change the 5-label set. Do not extend the distribution.
3. **`src/optionsr/agents/regime.py` (LOCK-006, `regime_v0_1_0`) is the sole authority for the discrete regime label.** Do not deprecate, merge, or wrap it. The new computer runs **parallel**, not downstream.
4. **`src/optionsr/data/market_state_producer.py` is parked** (PR-CLEAN-002 §1.3 will `git mv` it to `_dormant_market_state_producer.py`). This PR must **not** import it, modify it, or extend it. Role 2 reads `data/massive_indices_lake.py` directly.
5. **No AI attribution in any commit message, code comment, or doctrine entry.** No `Co-Authored-By: Claude`. No `🤖 Generated with Claude Code`.
6. **No use of the banned 8-letter word starting with "promo"** in code, comments, prompts, or commit messages. Use "advancement gate" or "LOCK-N gate". `.claude/hooks/ship-rule-check.sh` will block.
7. **GPG signing is broken.** Use `-c commit.gpgSign=false` on every commit. Do not pass `-S`.
8. **`optionsr_logs/decisions/**` and `LOCK-*.md` are operator-write-only (D40).** If the PR needs to reference a new LOCK, draft the LOCK body inline and ask the operator to inscribe — do not add it yourself.
9. **All commits are operator-merged at the terminal.** This prompt produces branch + PR, not merge.
10. **No `Polygon`, `ThetaData`, or `ib_async` imports.** ORATS for options analytics; Massive for stocks/indices; `tastytrade` cert sandbox + Alpaca paper for broker.

---

## 3. Operator-ratified decisions (from fugu R2 §G)

| # | Question | Decision |
|---|---|---|
| Q1 | `state.json` composition | **Composite** — one artifact with classifier label block + 4-axis feature block + calendar block. L6 freshness and M2/M3 consumers read one file. |
| Q2 | `skew` axis v1 source | **`^SKEW` index proxy with provenance** — `skew_source: "cboe_skew_index"` field on the axis block. Upgrades to ORATS-strikes-derived skew at M1.5 without contract change. |
| Q3 | Runtime artifact path | **`optionsr_logs/runtime/regime-state.json`** — under existing logs/runtime tree; no collision with existing `agents/regime.py` module. (Directory does not exist yet; create it as part of this PR.) |
| Q4 | Axis-math layer | **`indicators/regime_axes.py`** — matches RESCOPE-v2 forward-compat #1 ("L1–L6 consume `optionsr.indicators.*` + EOD `state.json` only"); precedent `indicators/b3_ensemble.py`. |
| Q5 | Contract governance | **New locked `RegimeFeatures` + `RegimeSnapshot` Pydantic** in `src/optionsr/contracts.py`, added to `__all__`, with golden schema fixtures at `tests/contracts/golden/RegimeFeatures.json` and `RegimeSnapshot.json`. `MarketState` and `RegimeState` untouched. |

---

## 4. Layer split (LOCK-007 forward-compat verified)

```
indicators/regime_axes.py       <- pure axis math (trend, vol, skew_proxy, gamma-stub)
                                   imports: data/massive_indices_lake, lib/, contracts (read)
agents/regime_features.py       <- orchestration + state.json writer
                                   imports: indicators/regime_axes, data/massive_indices_lake,
                                            data/regime_calendar (this PR), contracts
data/regime_calendar.py         <- pure deterministic expiry/calendar helpers
                                   imports: lib/ only (no upward deps)
                                   NOTE: M1.5 expiry-calendar service will subsume this
                                   without changing the contract
data/massive_indices_lake.py    <- already in main (PR #176 M1.2); reader only, no edits
contracts.py                    <- add RegimeFeatures, RegimeSnapshot to __all__; golden JSON
feature_registry/cards/
  regime_state.yaml             -> git rm
  regime_features.yaml          <- git add (new content, feature_id=regime_features)
optionsr_logs/runtime/          <- mkdir; .gitkeep
  regime-state.json             <- runtime artifact, gitignored
```

LOCK-007 graph (`pyproject.toml:182-190`): `agents → sleeves → signals → indicators → validation → data → lib`. All imports above respect this. No inversion.

---

## 5. Contract specification

Add to `src/optionsr/contracts.py`. Place between `RegimeState` and `TradingState`. Use the existing `@stable_contract(version=..., lock=...)` decorator pattern.

```python
@stable_contract(version="1.0.0", lock="LOCK-046")  # operator to ratify LOCK number
class RegimeAxis(BaseModel):
    """One axis of the EOD regime feature surface."""

    value: float | None = Field(
        description="Numeric axis reading; None when source is unavailable.",
    )
    available: bool = Field(
        description="True iff the axis was computable from the substrate this EOD.",
    )
    source: str = Field(
        description=(
            "Provenance tag identifying the substrate slice and method, e.g. "
            "'massive_indices/^VIX', 'cboe_skew_index', 'orats_cores/iv30d'."
        ),
    )


@stable_contract(version="1.0.0", lock="LOCK-046")
class RegimeFeatures(BaseModel):
    """EOD regime feature surface — 4 axes with typed availability."""

    trend: RegimeAxis = Field(description="^SPX/^NDX/^RUT consensus trend reading.")
    vol: RegimeAxis = Field(description="VIX-complex + ^VVIX + realized vol composite.")
    skew: RegimeAxis = Field(description="^SKEW index proxy (v1); ORATS-strikes-derived at M1.5.")
    gamma: RegimeAxis = Field(description="GEX placeholder; gamma_available=False until lake-backed source.")


@stable_contract(version="1.0.0", lock="LOCK-046")
class RegimeCalendar(BaseModel):
    """Calendar fields produced alongside regime features (deterministic)."""

    as_of: date = Field(description="EOD trade date for this snapshot.")
    next_opex: date = Field(description="Next monthly opex expiry (3rd Friday).")
    next_quarterly_opex: date = Field(description="Next quarterly opex expiry.")
    days_to_next_opex: int = Field(description="Calendar days until next_opex.")
    is_opex_week: bool = Field(description="True iff as_of is in the week of next_opex.")


@stable_contract(version="1.0.0", lock="LOCK-046")
class RegimeSnapshot(BaseModel):
    """Composite EOD regime artifact (Q1=composite per operator ratification).

    Serialized to optionsr_logs/runtime/regime-state.json by
    agents.regime_features.write_snapshot.
    """

    as_of: datetime = Field(description="UTC timestamp of snapshot construction.")
    features: RegimeFeatures
    calendar: RegimeCalendar
    classifier_label: Literal["trend_up", "trend_down", "chop", "high_vol", "crisis"] | None = Field(
        default=None,
        description=(
            "Current RegimeState label embedded for one-read consumption. "
            "Sole authority remains agents/regime.py; this is a read-through copy."
        ),
    )
    classifier_distribution: dict[str, float] | None = Field(
        default=None,
        description="Read-through copy of the classifier distribution.",
    )
    schema_version: Literal["1.0.0"] = Field(default="1.0.0")
```

Add to `__all__`: `"RegimeAxis", "RegimeCalendar", "RegimeFeatures", "RegimeSnapshot"`.

Generate golden schema fixtures via the existing golden-schema test machinery (mirror the `MarketState.json` / `RegimeState.json` pattern at `tests/contracts/golden/`).

---

## 6. Axis-math specification (`indicators/regime_axes.py`)

Each axis function is **pure** — takes a DataFrame slice from `data/massive_indices_lake.py`, returns a `RegimeAxis`. No I/O. No global state.

### 6.1 `trend`
- Inputs: ^SPX, ^NDX, ^RUT daily close from Massive indices lake
- Method: z-score of 20d log-return per index → consensus = mean of three z-scores
- `available=True` when all three indices have ≥30 days of data ending on `as_of`
- `source="massive_indices/^SPX+^NDX+^RUT_consensus_z20"`

### 6.2 `vol`
- Inputs: ^VIX9D, ^VIX, ^VIX3M, ^VIX6M, ^VVIX, ^SPX (for realized)
- Method: composite reading — current ^VIX level + term-structure slope (^VIX9D vs ^VIX3M) + 20d realized vol from ^SPX log returns
- `available=True` when ^VIX and ^SPX have ≥30 days ending on `as_of`; ^VIX9D/^VIX3M/^VVIX optional (degrade gracefully)
- `source="massive_indices/vix_complex_composite"`

### 6.3 `skew`
- Inputs: ^SKEW daily close
- Method: 1y percentile of ^SKEW current value (raw level for v1)
- `available=True` when ^SKEW has ≥252 days ending on `as_of`
- `source="cboe_skew_index"` ← per operator Q2 ratification

### 6.4 `gamma`
- v1: stub — `value=None, available=False, source="not_yet_available"`
- Reason: no lake-backed GEX source until UW gamma writer exists (post-M1.5)
- Forward-compat: when source lands, only `regime_axes.gamma()` changes; contract is stable

All four functions are exercised by unit tests at `tests/indicators/test_regime_axes.py`.

---

## 7. Orchestration + writer (`agents/regime_features.py`)

```python
def build_snapshot(as_of: date, *, lake: MassiveIndicesLake, classifier: RegimeAgent | None = None) -> RegimeSnapshot:
    """Compute the EOD RegimeSnapshot for as_of.

    classifier is optional: if provided, the latest RegimeState label/distribution
    is read-through into the snapshot (composite per Q1). If None, classifier_*
    fields are left None.
    """


def write_snapshot(snapshot: RegimeSnapshot, *, runtime_dir: Path = Path("optionsr_logs/runtime")) -> Path:
    """Serialize RegimeSnapshot to {runtime_dir}/regime-state.json.

    Returns the written path. Uses model_dump_json(indent=2). Atomic write
    via temp file + rename. Creates runtime_dir with parents=True, exist_ok=True.
    """
```

Tests at `tests/agents/test_regime_features.py`: end-to-end fixture run on a small Massive indices Parquet sample, asserting the resulting `state.json` round-trips through `RegimeSnapshot.model_validate_json`.

---

## 8. Calendar helpers (`data/regime_calendar.py`)

Pure functions. No I/O.

```python
def next_monthly_opex(as_of: date) -> date: ...
def next_quarterly_opex(as_of: date) -> date: ...
def days_to_next_opex(as_of: date) -> int: ...
def is_opex_week(as_of: date) -> bool: ...
def build_calendar(as_of: date) -> RegimeCalendar: ...
```

Monthly opex = 3rd Friday. Quarterly opex = 3rd Friday of Mar/Jun/Sep/Dec.

Tests at `tests/data/test_regime_calendar.py` against a 5-year hand-checked table.

---

## 9. Card rewrite-rename

`git rm feature_registry/cards/regime_state.yaml`
`git add feature_registry/cards/regime_features.yaml` with new content:

```yaml
feature_id: regime_features
sub_part: vol_gamma_trend_skew
timeframe: 1d
lineage:
  - Massive indices (^SPX, ^NDX, ^RUT, ^VIX-complex, ^VVIX, ^SKEW)
  - EOD-derived ORATS (post-M1.5)
implementation_uri: src/optionsr/agents/regime_features.py::build_snapshot
description: |
  EOD deterministic regime feature surface — 4 axes (trend/vol/skew/gamma)
  with typed availability flags, calendar fields, and read-through classifier
  label block. Serialized to optionsr_logs/runtime/regime-state.json.
  Parallel to (not replacement for) the LOCK-006 RegimeState classifier.
trial_count: 0
```

Verify `scripts/feature_card_lint.py` passes on the new card.

---

## 10. Branch + PR workflow

```sh
git checkout main
git pull --ff-only origin main
git checkout -b PR-REGIME-001-regime-feature-surface

# ... edits per §4-§9 ...

git add -A
git -c commit.gpgSign=false commit -m "PR-REGIME-001: M1.3 EOD regime feature surface

- New RegimeFeatures/RegimeSnapshot contract (additive; MarketState/RegimeState untouched)
- indicators/regime_axes.py: trend, vol, skew (^SKEW proxy), gamma (stub, available=False)
- agents/regime_features.py: orchestration + composite state.json writer
- data/regime_calendar.py: deterministic opex calendar helpers
- feature_registry: rewrite-rename regime_state.yaml -> regime_features.yaml
- Runtime artifact: optionsr_logs/runtime/regime-state.json (gitignored)
- Golden schemas: tests/contracts/golden/RegimeFeatures.json + RegimeSnapshot.json

Preserves: LOCK-003 RegimeState, LOCK-006 regime_v0_1_0, LOCK-015 MarketState v1.2.0.
Independent of PR-CLEAN-002 (does not import market_state_producer.py).
Tracks: OptionsRR_BuildCampaign_RESCOPE_v2.md M1.3
References: fugu_opinion_v2.md verdict R2-clean (2026-06-26)"

git push -u origin PR-REGIME-001-regime-feature-surface
gh pr create --base main --title "PR-REGIME-001: M1.3 EOD regime feature surface" \
  --body-file optionsr_logs/handoffs/PR-REGIME-001_pr_body.md
```

(Write the PR body to `optionsr_logs/handoffs/PR-REGIME-001_pr_body.md` as part of the PR — summarize §1–§9 in ~200 lines for reviewer context.)

---

## 11. CI / advancement gate checklist (must pass before requesting merge)

- [ ] `ruff check src/optionsr/` clean
- [ ] `mypy src/optionsr/contracts.py src/optionsr/indicators/regime_axes.py src/optionsr/agents/regime_features.py src/optionsr/data/regime_calendar.py` clean
- [ ] `pytest tests/indicators/test_regime_axes.py tests/agents/test_regime_features.py tests/data/test_regime_calendar.py tests/contracts/` all green
- [ ] `python scripts/feature_card_lint.py` clean (validates rewritten card)
- [ ] `.claude/hooks/ship-rule-check.sh` clean (no banned 8-letter word)
- [ ] Golden schema fixtures generated, committed, and round-trip in tests
- [ ] PR body references `fugu_opinion_v2.md` verdict and the 4 ratified operator decisions
- [ ] No imports of `market_state_producer`, `polygon`, `thetadata`, `ib_async`
- [ ] No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` in commit messages
- [ ] `.gitignore` includes `optionsr_logs/runtime/regime-state.json`

---

## 12. Out of scope (deferred to later milestones)

- Real ORATS-strikes-derived skew → M1.5 (`PR-ORATS-INGEST-001`). When it lands, only `indicators/regime_axes.skew()` changes; contract stable.
- Lake-backed GEX source → post-M1.5 separate PR. When it lands, only `indicators/regime_axes.gamma()` changes and `gamma_available` flips to True.
- `agents/regime/` Python package — explicitly **not created** in this PR; `agents/regime.py` keeps the module name.
- Wiring `RegimeSnapshot` into L1 Intent / L2 Sizing / M2.3 Risk — those happen in M2.1–M2.7 milestones. This PR ships the producer only.
- M1.5 expiry-calendar service will later subsume `data/regime_calendar.py`. No contract change required at that subsumption — only the implementation swaps.

---

## 13. Verification protocol (four-probe rule — durable memory)

Before declaring any cited path absent from the repo, run **all four** probes:

1. `ls <exact-cited-path>`
2. `find . -name "<basename>"` from repo root (broad)
3. `find . -name "<parent-dir>" -type d` from repo root (broad)
4. `grep -rn "<symbol>" .` from repo root (cross-reference)

Only after all four return empty may the path be declared absent. If any of the four matches, fugu / cited source is presumed correct on path claims. **Lead prompts are auto-invalidated if a disagreement verdict is revised after this protocol is applied.**

This rule was installed in durable memory after the R1 mis-verification.

---

## 14. Closeout

When the PR is merged, the operator will:

1. Inscribe `LOCK-046` (or operator-chosen number) for the new contracts in `optionsr_logs/decisions/LOCK-046_regime_feature_surface.md`
2. Update `OptionsRR_BuildCampaign_RESCOPE_v2.md` M1.3 status
3. Add a §14.5 status-log row in `OptionsRR_MasterPlan_v2_S14_decisions_debt.md`
4. Mark task #16 complete in the session todo list
5. Sequence M1.4 (`PR-ORATS-LIB-001` query_lake facade + 7 derived helpers)

---

**End of Lead R2 prompt.**
