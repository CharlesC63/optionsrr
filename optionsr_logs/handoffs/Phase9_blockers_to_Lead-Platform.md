> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

---
from: lead-a
to: lead-platform
date: 2026-05-21
phase: 9
sleeve: A v0.1.0
status: blocking-preflight
---

# Phase 9 Sleeve A — Lead-Platform blockers (preflight STOP)

## Summary

Two Lead-Platform-owned questions block the Phase 9 Sleeve A v0.1.0 preflight in `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`. The first is a cross-sleeve methodology decision (Blocker 3): all 113 per-ticker `frac_diff: d` blocks are empty, and the kickoff prompt is ambiguous about whether the sleeve subagent fits `d` on cold cache or a centralized script owns pre-population. The second is a canonical-name decision with infrastructure consequences (Blockers 4a + 4b): the ORATS historical data is currently in `s3://optionsr-research-raw-2026/` (singular `r`) but the kickoff prompt + Manual specify `s3://optionsrr-orats-569016464204/` (double `r`); the canonical name must be fixed and a LOCK authored. The kickoff prompt's STOP rule ("Any required input file is missing or stale — ask before writing ship-run JSON") surfaced both at Lead-A preflight on 2026-05-21.

---

## Blocker 3 — Per-ticker `frac_diff: d` ownership decision

### Description

All 113 per-ticker yaml files under `feature_registry/per_ticker/*.yaml` carry an empty `frac_diff: {}` block. The Phase 9 kickoff prompt §"Pipeline (AFML §5, LOCKED)" says: *"Frac-diff `d` per ticker from `feature_registry/per_ticker/`. Re-fit only if a ticker has no entry; otherwise read-only."* With 100% empty entries, that clause flips Sleeve A's first run from a read-only consumer into a 113-ticker fitter — and a fitter with no LOCK pinning the algorithm.

Two readings of the clause:

| Reading | Implication |
|---|---|
| (i) Sleeve-local re-fit on cold cache IS canonical | First sleeve writes `d`; later sleeves consume. Risk: ordering-dependent canonical values; Sleeve A's bar-construction shapes `d` for every later sleeve; later overwrites silent. |
| (ii) Sleeve-local re-fit is one-shot only; pre-population belongs elsewhere | Each sleeve fits its own `d` for that sleeve's run only; a separate dedicated `scripts/fit_per_ticker_d.py` populates the yamls canonically. No ordering risk; clean read-only consumer model. |

`src/optionsr/lib/afml/frac_diff.py` exists with a fitter implementation and is unit-tested, but has no canonical caller wired to `feature_registry/per_ticker/`.

### Why it blocks Sleeve A

Sleeve A is the template every other strategy sleeve copies. If Sleeve A writes its own `d` values, every later sleeve copies that pattern by reference. The first time two sleeves disagree on `d` for a given ticker, there is no LOCK to point to and no audit trail explaining why the values differ. Lead-A cannot proceed in good conscience without Lead-Platform's call on whether Sleeve A is the canonical fitter or a read-only consumer.

### Proposed approach (two options; Lead-Platform decides)

**Option (i): Sleeve subagent re-fits on cold cache.**

- Sleeve A subagent calls `optionsr.lib.afml.frac_diff.fit_d_for_ticker(ticker, bars)` for each of the 113 tickers during data-prep, writes back into the yamls. Later sleeves read.
- **Pros:** zero new infrastructure; clause honoured literally; existing `frac_diff.py` is canonical.
- **Cons:** ordering-dependent canonical values; Sleeve A's dollar-bar threshold silently shapes `d` for every later sleeve; later runs overwrite without notice. No LOCK pins the fit algorithm.

**Option (ii): Dedicated `scripts/fit_per_ticker_d.py` owns pre-population.**

- Lead-Platform authors `scripts/fit_per_ticker_d.py` that reads `config/universe.yaml`, pulls historical bars from the ORATS backfill (depends on Blockers 2 + 4a), fits `d` per ticker with **locked** parameters (suggested: ADF p-value ≤ 0.01, FFD threshold = 1e-5, search grid `np.linspace(0, 1, 41)`), writes back into the yamls.
- `scripts/fit_per_ticker_d.py` becomes the **sole legal writer** to the `frac_diff:` block — parallel to LOCK-002 for `models/registry.yaml` via `scripts/promote.py`, and proposed LOCK-011 for the trial manifest via `scripts/log_trial.py` (see Lead-Infra handoff).
- A new LOCK pins the fit algorithm + sole-writer rule. CI guard in `scripts/per_ticker_lint.py` (already exists) rejects any PR mutating `frac_diff:` without `X-Frac-Diff-Fit-By: fit_per_ticker_d.py` git trailer.
- **Pros:** ordering-independent; canonical `d` is universe-version-bound and reproducible; LOCK prevents drift; CI enforces; sleeves become true read-only consumers as the kickoff prompt clause originally implied.
- **Cons:** one more script to author + LOCK + CI gate. Depends on Blockers 2 + 4a for input data. Sleeve A delayed by one Lead-Platform PR.

### Lead-A advisory recommendation (Lead-Platform decides)

**Option (ii).** The pattern of sole-legal-writer-plus-LOCK is established twice already (LOCK-002 + proposed LOCK-011). Per-ticker `d` is a third write target with the same shape — auditable, ordering-sensitive, cross-guild-consumed. Treating it the same way reduces conceptual surface area. The calendar cost is small: `fit_per_ticker_d.py` can be authored in parallel with Blocker 2 (the 34-ticker backfill) and executed once Blocker 2 completes.

### LOCK implications

If Option (i): no LOCK strictly required, but recommend authoring one anyway to pin fit-algorithm parameters so different Quants leads do not fit different `d` values.

If Option (ii): new LOCK required. Number depends on what LOCK-011 lands as — claim the next-free integer (likely LOCK-013 if LOCK-011 is the trial manifest and LOCK-012 is the bucket-canonicalization lock authored in Blocker 4b below). LOCK pins:

- `scripts/fit_per_ticker_d.py` is sole legal writer to `frac_diff:`.
- Fit algorithm parameters (ADF p-value cutoff, FFD threshold, search grid, training-window start/end).
- Universe-version binding: `frac_diff` values valid only for the matching `universe_version` field in the same yaml.
- Git trailer `X-Frac-Diff-Fit-By: fit_per_ticker_d.py` parallel to `X-Promoted-By` and `X-Trial-Logged-By`.

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight after Lead-Platform's decision lands; "per-ticker frac-diff" line passes iff:

- A decision is recorded in `optionsr_logs/decisions/` (LOCK file if Option (ii), an ADR if Option (i)) and references this handoff.
- If Option (ii): `scripts/fit_per_ticker_d.py` exists; running it populates all 113 yamls' `frac_diff:` blocks with real values; `scripts/per_ticker_lint.py` exits 0; new LOCK ACTIVE.
- If Option (i): the kickoff prompt is amended to make the sleeve-as-fitter pattern explicit so future sleeves do not re-litigate.

### Suggested PR name

**PR-Q.0.3** — `feat(platform): per-ticker frac_diff ownership decision + scripts/fit_per_ticker_d.py + LOCK-NN (Phase 9 unblocker)`.

---

## Blocker 4a — Bucket canonicalization: singular `r` vs double `r`

### Description

ORATS historical data has been **partially** backfilled (79 of 113 LOCK-009 tickers) into:

- **Actual location (singular `r`):** `s3://optionsr-research-raw-2026/orats_data/`

The Phase 9 kickoff prompt and Manual §10 reference:

- **Documented canonical location (double `r`):** `s3://optionsrr-orats-569016464204/` — and this bucket is **empty**.

All 79 in-bucket tickers are in-universe. Zero stragglers. The choice is:

- **(a) Migrate** the 79 already-backfilled tickers from `optionsr-research-raw-2026/orats_data/` → `optionsrr-orats-569016464204/historical/` (rename to match documented canonical name; preserves all upstream documentation references). **Charles-recommended.**
- **(b) Pin** `optionsr-research-raw-2026/orats_data/` as canonical (amend the kickoff prompt + Manual to drop the double-`r` references).

### Why it blocks Sleeve A

Blocker 2 (Lead-Infra's 34-ticker backfill) cannot start until the destination bucket is fixed. Backfilling to the wrong bucket name doubles the cleanup work later. Lead-A's data-loading code (`src/optionsr/data/historical/cli.py`) reads from a bucket constant somewhere in the codebase; that constant must point to the canonical name, and the canonical name must match the data.

### Lead-A recommendation: **migrate (a)** — concurs with Charles

Three reasons:

1. The double-`r` name `optionsrr-orats-569016464204/` is already referenced in the kickoff prompt, Manual §10 Step 9.2, and (likely) several Devs-Infra Terraform / IAM / S3 policy artifacts. Migrating the data is a one-time S3 sync; amending all the documentation in the other direction is many edits across many files with higher risk of misses.
2. The double-`r` name embeds the AWS account number `569016464204`, suggesting it was provisioned with the canonical OptionsRR naming convention in mind from the start. The singular-`r` name `optionsr-research-raw-2026` looks like a research-staging bucket that pre-dates the OptionsRR project naming standard.
3. Models artifact bucket `s3://optionsrr-models-569016464204/` already uses the double-`r` + account-number convention. Aligning the data bucket to the same convention is internally consistent.

### Proposed approach (migration path)

1. Confirm the double-`r` bucket `optionsrr-orats-569016464204` exists and Lead-Infra has write access.
2. `aws s3 sync s3://optionsr-research-raw-2026/orats_data/ s3://optionsrr-orats-569016464204/historical/` (note the partition-prefix rename `orats_data/` → `historical/` if needed to match the Manual §10 spec `s3://optionsrr-orats/historical/{ticker}/year=YYYY/month=MM/`).
3. Verify partition counts match pre-/post-sync.
4. Update the bucket constant in `src/optionsr/data/historical/cli.py` (and anywhere else it appears) and `scripts/backfill_orats.py` (when authored under Blocker 2) defaults to the double-`r` name.
5. Decommission singular-`r` bucket access (read-only retention OR delete; Lead-Platform decides — recommend read-only retention for 30 days then delete).

### LOCK implications

LOCK author belongs to Blocker 4b (below).

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight; "canonical bucket" line passes iff:

- `aws s3 ls s3://optionsrr-orats-569016464204/historical/` lists all 79 already-backfilled tickers.
- `src/optionsr/data/historical/cli.py` reads from the double-`r` bucket constant.
- Every doc / script reference (kickoff prompt, Manual, `scripts/backfill_orats.py` defaults) matches the chosen bucket name.
- Singular-`r` bucket either marked read-only or has a deprecation date.

### Suggested PR name

Combined with 4b — see below.

---

## Blocker 4b — Author LOCK-012 pinning the bucket-canonicalization decision

### Description

Whichever bucket name Lead-Platform pins in Blocker 4a must be codified in a LOCK file so no future PR can silently change it. LOCK-012 is reserved-pending for this purpose; Lead-Platform claims it on author (or claims the next-free integer if LOCK-011 / LOCK-012 are already taken).

### Why it blocks Sleeve A

Without the LOCK, the bucket name is implicit knowledge held in `src/optionsr/data/historical/cli.py` constants. A future cleanup PR could rename the bucket and silently break Sleeve A's data path. The data-bucket name is a load-bearing infrastructure constant on the same tier as the registry path (LOCK-002) and the trial manifest path (proposed LOCK-011).

### Proposed approach

Author `optionsr_logs/decisions/LOCK-012.md`. Content (per LOCK template):

- **Decision.** The canonical ORATS historical bucket is `s3://optionsrr-orats-569016464204/` (if migration option (a) was chosen) OR `s3://optionsr-research-raw-2026/` (if pin option (b) was chosen).
- **Partition layout.** `<bucket>/historical/{ticker}/year=YYYY/month=MM/*.parquet`.
- **Sole legal writer.** `scripts/backfill_orats.py` (when authored under Blocker 2).
- **Evidence.** Reference this handoff + Phase 9 kickoff prompt + Manual §10.
- **Universe binding.** References back to LOCK-009 (universe sha256 `9163e1e4...`).
- **Revoke conditions.** If the AWS account is rotated or the bucket-naming convention is changed project-wide, a successor LOCK is authored.
- **Status.** ACTIVE.

Update `src/optionsr/data/historical/cli.py` and any other bucket-constant locations to reference the LOCK-012 canonical name. CI: consider adding a `bucket_lock.yml` workflow paralleling `universe_lock.yml`, but this is optional — the LOCK file itself + grep-able constant is probably sufficient for now.

### LOCK implications

**Authors LOCK-012** (or next-free if LOCK-011 is claimed for trial manifest and LOCK-012 is already taken; Lead-Platform claims and announces the actual number).

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight; "bucket LOCK" line passes iff:

- `optionsr_logs/decisions/LOCK-012.md` (or successor integer) exists, status ACTIVE, codifies the canonical bucket name and references LOCK-009 for universe binding.
- `src/optionsr/data/historical/cli.py` bucket constant matches the LOCK.
- `lock_integrity.yml` CI green.

### Suggested PR name

**PR-Q.0.4** — `feat(platform): canonical ORATS bucket migration + LOCK-012 (Phase 9 unblocker)`. Bundles 4a + 4b in a single PR because they are tightly coupled.

---

## Sequencing

- **Blocker 3** independent — can run in parallel with everything.
- **Blocker 4a** must merge before Lead-Infra's Blocker 2 (34-ticker backfill) starts.
- **Blocker 4b** in the same PR as 4a.

Recommended order: 4a + 4b together (single PR) early so Blocker 2 unblocks; Blocker 3 independent thread.

---

## Source-of-truth references

- Phase 9 Lead-A kickoff prompt: `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`
- Companion Lead-Infra handoff (Blockers 1, 2, 5): `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Infra.md`
- Preflight transcript: `optionsr_logs/handoffs/Phase9_preflight_summary.md`
- Manual §5 (AFML methodology, frac-diff treatment): `docs/manual/OptionsRR_CLAUDE_MANUAL.md`
- Manual §10 Phase 9 (Sleeve A end-to-end + Step 9.2 backfill spec referencing double-`r` bucket): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 995-1044
- LOCK-002 (registry write-path; sole-legal-writer pattern precedent for both Blocker 3 and Blocker 4b): `optionsr_logs/decisions/LOCK-002.md`
- LOCK-009 (113-ticker universe; binds `universe_version: v1-2026-05` referenced in `frac_diff` LOCK and the bucket LOCK): `optionsr_logs/decisions/LOCK-009.md`
- Existing fitter implementation: `src/optionsr/lib/afml/frac_diff.py`
- Existing per-ticker lint: `scripts/per_ticker_lint.py`
- Existing historical data CLI (bucket constant location): `src/optionsr/data/historical/cli.py`
