# OptionsRR Pre-Flight Triage — Step 0.6

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Generated:** 2026-05-16 23:02 EDT
**Scope:** AWS, GitHub (CharlesC63), and three local Mac paths:
- `/Users/charleslyding/optionsr_research`
- `/Users/charleslyding/optionsr-data`
- `/Users/charleslyding/Documents/GitHub/optionsr-platform`

**Target repo (NEW):** `/Users/charleslyding/Documents/Projects/optionsrr/` (created — currently contains only `optionsrr_preflight.md`)

---

## 1. Executive Summary

| Manual artifact (Step 0.6 expectation) | Status in legacy code |
|---|---|
| `LOCK-1` … `LOCK-24` files | **Not present as discrete files** — actual locks are numbered "Decision Lock 2/4/5/7–12" inside two consolidated markdown files |
| `L01` … `L05` titles | **Not present** — equivalents exist as `experiments/sleeve_a/000_overview.md` … `010_first_week_throttle.md` (11 design docs) |
| `config/costs.yaml` (sha256) | **DOES NOT EXIST** in any of the three paths or AWS — there is no costs.yaml committed anywhere yet |
| `data/cemetery.parquet` (row count) | **DOES NOT EXIST** — cemetery is a markdown-based archive (README + schema JSON, zero entries yet) |
| 9 indicator implementations | **PRESENT (canonical version in `optionsr-platform/libs/optionsr_core`)** — clean dual copy in `optionsr_research/src` |
| 9 indicator test files | **PRESENT — exact 1:1 match with implementations** |

**Decision:** The manual's `LOCK-1..LOCK-24 + L01..L05` schema is aspirational — the legacy repos use a different naming convention. The 9 canonical indicators + tests are real and reusable.

---

## 2. Canonical Indicator Source Files (use `optionsr-platform` — newer, cleaner)

All 9 manual-required indicators present in `libs/optionsr_core/src/optionsr_core/indicators/`:

| # | Indicator | Implementation (absolute path) | Test file |
|---|---|---|---|
| 1 | squeeze_ultra | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/squeeze_ultra.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_squeeze_ultra.py` |
| 2 | ready_aim_fire | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/ready_aim_fire.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_ready_aim_fire.py` |
| 3 | hi_lo_pro | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/hi_lo_pro.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_hi_lo_pro.py` |
| 4 | ema_fib_stack | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/ema_fib_stack.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_ema_fib_stack.py` |
| 5 | momentum_continuation | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/momentum_continuation.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_momentum_continuation.py` |
| 6 | b3_ensemble | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/b3_ensemble.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_b3_ensemble.py` |
| 7 | quant_pivots | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/quant_pivots.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_quant_pivots.py` |
| 8 | ten_x_bars | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/ten_x_bars.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_ten_x_bars.py` |
| 9 | reversal_signals | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/src/optionsr_core/indicators/reversal_signals.py` | `/Users/charleslyding/Documents/GitHub/optionsr-platform/libs/optionsr_core/tests/test_reversal_signals.py` |

**Shared helper:** `libs/optionsr_core/src/optionsr_core/indicators/_base.py`
**Test fixtures:** `libs/optionsr_core/tests/conftest.py` + `libs/optionsr_core/tests/test_fixtures/`

**Backup copy (older):** `/Users/charleslyding/optionsr_research/src/optionsr_research/indicators/` has the same 9 files plus extras (`trend_rotation.py`, `squeeze_rotation_multi_tf.py`, `_helpers.py`). Use this only as a reference, not the import source.

---

## 3. Decision Locks (actual files, NOT LOCK-1..LOCK-24)

Located in `/Users/charleslyding/Documents/GitHub/optionsr-platform/optionsr_logs/decisions/`:

| File | Locks covered |
|---|---|
| `2026-05-01_sleeve_a_design_locks.md` (referenced but file itself not yet found in optionsr_logs/decisions/ — likely earlier branch) | Locks 1–4 |
| `2026-05-01_universe_lock.md` | Lock 5 — universe scope (spec-target 150–200 names) |
| `2026-05-01_b3_locks_7_to_12.md` | Locks 7–12 — IV rank ceiling, sector breadth floor, B3 universe, ensemble threshold, Kelly tier |
| `2026-05-01_multi_agent_architecture.md` | Architecture decision (not numbered) |

**Discovered Lock numbers in source-of-truth:** 2, 4, 5, 7, 8, 9, 10, 11, 12 (Lock 6 appears skipped; Locks 1, 3 referenced but not found in current files).

**Recommendation:** Treat these 4 markdown files as the canonical lock ledger; rename the manual's `LOCK-1..LOCK-24` schema to match this real numbering when codifying.

---

## 4. Design Spec Docs (closest analog to "L01..L05")

`/Users/charleslyding/Documents/GitHub/optionsr-platform/experiments/sleeve_a/`:

```
000_overview.md
001_hypothesis.md
002_data_spec.md
003_backtest_design.md
004_walk_forward_design.md
005_cpcv_design.md
006_optuna_search_space.md
007_ev_gates.md
008_kill_conditions.md
009_validation_checklist.md
010_first_week_throttle.md
```

Plus `experiments/hypotheses/001_ema_stack_dominance.md` + `template.md`.

**Recommendation:** The 11 sleeve_a docs are the practical equivalent of the manual's `L01..L05`. Reuse them verbatim; renumber/regroup only if the new ORATS plan changes them.

---

## 5. costs.yaml — DOES NOT EXIST

Searched all three paths + AWS S3 buckets. No `costs.yaml`, `costs.yml`, `costs_*.yaml`, or yaml file containing `slippage`/`commission`/`cost_model` strings.

**Closest config files that do exist** (in `optionsr-platform`):
- `libs/optionsr_compute/configs/b1_grid.yaml` (B1 sweep grid)
- `libs/optionsr_compute/configs/smoke_grid.yaml` (smoke-test grid)

**Action for Phase 1:** Author `config/costs.yaml` fresh in `~/Documents/Projects/optionsrr/` — there is no legacy version to migrate. Use ORATS/IBKR fee model + cents-per-contract slippage.

**sha256 placeholder:** `<NOT_APPLICABLE — file does not exist yet>`

---

## 6. cemetery.parquet — DOES NOT EXIST

Searched all three paths + S3. No `cemetery.parquet`, `cemetery.csv`, or `cemetery.json`.

**What does exist:**
- `~/Documents/GitHub/optionsr-platform/experiments/cemetery/README.md` (2,226 bytes) — describes the cemetery concept
- `~/Documents/GitHub/optionsr-platform/libs/optionsr_agent/src/optionsr_agent/schemas/cemetery_entry.v1.json`
  - sha256: `897f95d502f9057deeb64bd2f0e02008cd6df02b130160030c47e6d2b4e06861`

**Row count:** `0` (no entries written yet — the cemetery has only the schema and README, no data file)

**Action for Phase 1:** Create `data/cemetery.parquet` in OptionsRR with schema from the v1 JSON file; start with 0 rows.

---

## 7. AWS Inventory (Step 0.6 component)

**Account:** `569016464204`
**Region:** `us-east-1`
**IAM user:** `optionsrr` (AdministratorAccess, MFA = check)

### S3 buckets (all versioning + AES-256 + public-access blocked)
- `optionsrr-models-569016464204`
- `optionsrr-data-569016464204`
- `optionsrr-orats-569016464204`

### Secrets Manager
**Active (OptionsRR):**
| Secret name | Token len | Live test |
|---|---|---|
| `optionsr/prod/orats/token` | 36 | ✅ HTTP 200 `/datav2/cores?ticker=SPY` |
| `optionsr/prod/unusual_whales/token` | 36 | ✅ HTTP 200 `/api/stock/SPY/greek-exposure` |

**Legacy carry-forward (audit/delete in Phase 11):**
- `optionsr/prod/thetadata/token` — DELETE (ThetaData removed from stack)
- `optionsr/prod/modal/token_id`, `optionsr/prod/modal/token_secret` — review
- `optionsr/prod/ibkr/username`, `optionsr/prod/ibkr/password` — keep (IBKR is now market-data + execution path)

**Security action items still outstanding:**
- 🔐 Rotate AWS access key `AKIAYI7AGGNGG3KFYCSF` (was leaked in CSV upload)
- 🔐 Rotate ORATS token (pasted in chat earlier)
- 🔐 Rotate Unusual Whales token (pasted in chat earlier)

---

## 8. GitHub Inventory (`CharlesC63`)

Relevant repos (all private):

| Repo | Last commit | Verdict |
|---|---|---|
| `optionsr-platform` | May 9 | **Canonical** — use this as the primary legacy source for indicators, locks, design docs |
| `optionsr_research` | May 12 | Research / pilot artifacts. Older indicator copies; feature matrix parquets. Reference only. |
| `OptionsZenith` | Apr 11 | Earlier hedge-fund scaffolding with `compliance/decision_memos/sprint*_promotion.md`. Archive only. |
| `OptionsR` | Apr 22 | Pre-restructure version of optionsr-platform. Archive only. |
| `OptionsUltimate` | Apr 7 | Older still. Archive only. |

GitHub repos do not contain `costs.yaml` or `cemetery.parquet` either.

---

## 9. ~/optionsr-data — Data Cache Only

3.6 GB ThetaData + 160 MB Massive cache + 1.4 MB sweep logs + sqlite pull-state. **No code, no configs, no LOCK files, no costs.yaml.**

```
_meta/      1.4 MB   ← sweep logs + pull_state.sqlite (resume metadata)
m11_sweep/  348 KB   ← sweep results
massive/    160 MB   ← Polygon/Massive cache (LEGACY — being removed)
theta/      3.6 GB   ← ThetaData cache (LEGACY — being removed)
```

**Action for Phase 1:**
- Keep `_meta/pull_state.sqlite` if it has resumable backfill state worth preserving.
- Delete or archive `massive/` and `theta/` (replaced by ORATS).

---

## 10. Recommended next-step ordering

1. **Phase 1 / Step 1.1** — `mkdir -p ~/Documents/Projects/optionsrr && cd $_ && git init`. Then copy `libs/optionsr_core/src/optionsr_core/indicators/*.py` + tests as the starter import.
2. **Author fresh** `config/costs.yaml` (ORATS + IBKR fee schedule, no legacy version exists).
3. **Initialise empty** `data/cemetery.parquet` from the v1 JSON schema.
4. **Renumber locks**: copy the four decision-lock markdowns into `~/Documents/Projects/optionsrr/docs/locks/` and renumber to `LOCK-001..LOCK-012` if the manual schema is being kept; or update the manual to match the real numbering (recommended).
5. **Reuse design docs verbatim**: copy `experiments/sleeve_a/000..010_*.md` into `~/Documents/Projects/optionsrr/docs/design/`.
6. **Rotate leaked credentials** (AWS access key + ORATS + UW tokens) before any commit.
