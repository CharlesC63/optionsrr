> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

---
from: lead-a
to: lead-infra
date: 2026-05-21
phase: 9
sleeve: A v0.1.0
status: blocking-preflight
---

# Phase 9 Sleeve A — Lead-Infra blockers (preflight STOP)

## Summary

Three Lead-Infra-owned deliverables block the Phase 9 Sleeve A v0.1.0 preflight in `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`. Specifically: (1) `scripts/log_trial.py` and the trial-manifest file it reads/writes do not exist, so DSR cannot be computed against a real `N`; (2) 34 of the 113 LOCK-009 universe tickers are missing from the canonical ORATS S3 backfill (79 are already present in a non-canonical bucket), so the AFML pipeline has no historical bar source for 30% of the universe — including SPY, QQQ, and the mega-caps; and (5) the LOCK-009 file itself is in an ambiguous state — `config/universe.yaml` self-declares "NOT YET locked under a LOCK file — LOCK-009 candidate before Phase 9" while a `LOCK-009.md` file does exist in `optionsr_logs/decisions/` (Lead-Infra inspects and reconciles). The kickoff prompt's STOP rule ("Any required input file is missing or stale — ask before writing ship-run JSON") surfaced all three at Lead-A preflight on 2026-05-21.

---

## Blocker 1 — `scripts/log_trial.py` + trial-manifest initialization

### Description

`scripts/log_trial.py` is absent. The trial-manifest file is absent. The canonical path is ambiguous between two source-of-truth documents:

| Source | Path |
|---|---|
| Phase 9 kickoff prompt §"N (trial counter)" | `data/trial_manifest.txt` |
| Manual §5 line 906 | `optionsr_logs/trial_manifest.json` |

The kickoff prompt assumes the script + manifest exist and that Lead-A will `--read` N at run start and `--increment` N before writing the ship-run JSON. Neither file is on disk; `ls scripts/` returns only `compute_ship_metrics.py`, `feature_card_lint.py`, `init_cemetery.py`, `per_ticker_lint.py`, `promote.py` (plus Finder-duplicate `*2.py` strays).

### Why it blocks Sleeve A

DSR is one of the four ship-rule gates. The DSR formula in `src/optionsr/lib/afml/dsr.py` takes `trial_count` as a parameter; without a manifest, Lead-A cannot compute DSR honestly. Hardcoding N=0 or guessing N would corrupt every future trial's DSR. The script must exist before Sleeve A's first run, because Sleeve A is the first sleeve to legitimately increment N.

### Proposed approach

1. **`scripts/log_trial.py`** with CLI surface parallel to `scripts/promote.py`:
   - `--read` — prints current N to stdout, exit 0. Initializes manifest to `{"n": 0, "history": []}` if absent.
   - `--increment` — atomically increments N (read → +1 → tempfile write → `os.replace`) under an advisory `fcntl.flock` on `<manifest>.lock` to prevent concurrent-increment races; appends history record `{n, ts, git_commit, caller}`; prints new N to stdout.
   - `--history` — prints the JSON history array.
   - No `--decrement`, no `--set`. The counter is monotonic.
2. **Manifest file** initialized to `{"n": 0, "history": []}` and committed alongside the script.
3. **Path resolution.** Lead-A advisory: pick `optionsr_logs/trial_manifest.json` (JSON is structured and atomically replaceable; `optionsr_logs/` is the audit-log root). Lead-Infra makes the final call and updates whichever source-of-truth document loses the tie.

### LOCK implications

**New LOCK required — propose LOCK-011 (next-free).** Pins:

- Canonical path for the manifest file (the path picked above).
- `scripts/log_trial.py` is the **sole legal writer** to the manifest. Parallel to LOCK-002 (`scripts/promote.py` is the sole legal writer to `models/registry.yaml`).
- Atomic-increment semantics (tempfile + `os.replace` + advisory flock).
- Manifest schema: `{"n": int, "history": [{"n": int, "ts": ISO8601, "git_commit": str, "caller": str}, ...]}`.
- N is monotonic.
- CI guard `trial_manifest_guard.yml` parallel to `registry_guard.yml`: rejects any PR mutating the manifest without an `X-Trial-Logged-By: log_trial.py` git trailer emitted by the script.

If LOCK-011 is claimed for a different purpose by another lead first, claim the next-free integer; the principle, not the number, matters.

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight; "trial manifest" line passes iff:

- `ls <canonical-path>` returns the file.
- `uv run python scripts/log_trial.py --read` prints `0`.
- `uv run python scripts/log_trial.py --increment` prints `1`; file contents reflect the increment; a second `--read` returns `1`.
- LOCK-011 (or successor integer) exists at `optionsr_logs/decisions/LOCK-NN.md`, status ACTIVE.
- CI `trial_manifest_guard.yml` (or equivalent) is wired and green.

### Suggested PR name

**PR-Q.0.1** — `feat(infra): scripts/log_trial.py + trial manifest init + LOCK-011 (Phase 9 unblocker)`.

---

## Blocker 2 — Backfill 34 missing ORATS tickers

### Description

The LOCK-009 113-ticker universe has been **partially** backfilled to ORATS S3, but to a **non-canonical bucket name** (singular `r`): `s3://optionsr-research-raw-2026/orats_data/`. 79 tickers are present there; all 79 are in-universe, zero stragglers. The canonical bucket per the Phase 9 kickoff prompt + Manual §10 is `s3://optionsrr-orats-569016464204/` (double `r`) — and that bucket is empty. **Exactly 34 tickers are absent from both buckets.**

The bucket-canonicalization question (migrate singular-`r` → double-`r` vs pin singular-`r`) is **Blocker 4a, owned by Lead-Platform** (see `Phase9_blockers_to_Lead-Platform.md`). Lead-Infra's job in Blocker 2 is the missing-ticker backfill regardless of where the canonical bucket lives — once Lead-Platform resolves 4a, Lead-Infra writes the 34 tickers to the canonical location.

### The 34 missing tickers (verbatim)

Grouped exactly as enumerated. Total = 34.

- **Index ETFs (3):** SPY QQQ IWM
- **Mega-cap singles (7):** AAPL AMZN GOOGL META MSFT NVDA TSLA
- **Sector ETFs (10):** XLB XLE XLF XLI XLK XLP XLRE XLU XLV XLY
- **Macro ETFs (4):** GLD TLT USO UUP
- **Vol ETFs (2):** UVXY VXX
- **Other large-caps (8):** BRKB HD JPM MSTR SMCI UNH V XOM

That this list contains SPY, QQQ, and the mega-caps is itself notable — Lead-A cannot run Sleeve A's primary-side EMA-stack rule on a universe missing SPY and QQQ.

### Why it blocks Sleeve A

The AFML pipeline §5 starts with dollar bars constructed from historical ORATS data. With 34/113 tickers absent (30% of the universe), Sleeve A's first stage fails before frac-diff fitting can begin. Worse, the missing list is loaded toward the highest-options-volume names (SPY, QQQ, NVDA, TSLA, AAPL), which carry the heaviest weight in any volume-weighted aggregate. A Sleeve A run on the available 79 would not be representative of the locked universe and would produce ship-rule metrics that diverge from CI's `ship-rule.yml` re-computation on a clean clone.

### Proposed approach

1. **Authoritative bucket resolved by Lead-Platform first** (Blocker 4a). Sequencing: Blocker 4a must merge before Blocker 2 starts the backfill.
2. **`scripts/backfill_orats.py`** authored as the canonical, re-runnable tool. Reads `config/universe.yaml`, accepts `--tickers <CSV>` for selective re-runs, `--start` / `--end` / `--bucket` / `--dry-run`. Paginates against the ORATS historical-tier endpoints already wired in `src/optionsr/data/historical/` (`_orats_base.py`, `orats_cores.py`, `orats_gex_real.py`). Writes one Parquet per (ticker, year, month) partition under `s3://<canonical-bucket>/historical/{ticker}/year=YYYY/month=MM/`.
3. **Run the backfill** for the 34-ticker list above against `--start 2015-01-01 --end 2026-05-20`. Expected new partition count ≈ 34 × 11 × 12 ≈ 4,488 Parquet files. Wall-clock dominated by ORATS historical-tier rate limits.
4. **Manifest.** Compute sha256 over a sorted concatenation of `(s3_key, etag, size)` triples for every partition in the canonical bucket (all 113 tickers post-backfill); write that hash, the partition count, and the LOCK-009 universe sha256 to `data/orats_backfill_manifest.txt`.
5. **Roundtrip smoke test** on one ticker from each of the six missing groups (SPY, NVDA, XLK, GLD, UVXY, JPM): dollar-bar code in `src/optionsr/lib/afml/bars.py` reads partitions and emits non-empty bars.

### LOCK implications

No new LOCK strictly required for Blocker 2 in isolation. Blocker 4a (bucket canonicalization) is where the LOCK lives (LOCK-012, owned by Lead-Platform). Blocker 5 (LOCK-009 file authorship, below) is what the manifest sha256 line will reference.

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight; "ORATS backfill" line passes iff:

- `data/orats_backfill_manifest.txt` exists; its body cites the LOCK-009 universe sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19` and a partition count covering all 113 tickers.
- 34 new ticker prefixes exist under the canonical bucket (whichever Lead-Platform picks in 4a).
- `aws s3 ls s3://<canonical-bucket>/historical/SPY/year=2024/month=12/` returns at least one Parquet (smoke test).
- Same smoke test for one ticker from each of the six missing-group regions (SPY, NVDA, XLK, GLD, UVXY, JPM) — proves all six gap regions filled.
- `scripts/backfill_orats.py` lands on `main` as the canonical re-runnable tool.

### Suggested PR name

**PR-Q.0.2** — `feat(infra): backfill 34 missing ORATS tickers + scripts/backfill_orats.py (Phase 9 unblocker)`.

---

## Blocker 5 — Author / reconcile LOCK-009 file

### Description

`config/universe.yaml` header self-declares: *"NOT YET locked under a LOCK file — LOCK-009 candidate before Phase 9."* The Phase 9 kickoff prompt treats LOCK-009 as authoritative throughout (it is named 7+ times in the prompt, including the universe sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`). But `ls optionsr_logs/decisions/` returns `LOCK-001` through `LOCK-010`, and `LOCK-009.md` IS in the listing.

This is a subtle situation: a `LOCK-009.md` file exists, but `config/universe.yaml`'s self-declaration says the LOCK is not yet authored. One of the two is wrong. Lead-Infra must inspect and reconcile:

- **Case A.** `LOCK-009.md` already codifies the 113-ticker universe + sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`. Fix is small: amend `config/universe.yaml`'s header (one-line edit) to remove the "NOT YET locked" language; delete Finder-duplicate `LOCK-009 2.md`; verify CI guards reference LOCK-009 correctly.
- **Case B.** `LOCK-009.md` is a placeholder or covers a different topic. Then the file must be authored or replaced with the 113-ticker universe lock content, universe sha256 re-computed and verified to match `9163e1e4...`, AND `config/universe.yaml` header amended, AND Finder-duplicate `LOCK-009 2.md` deleted.

### Why it blocks Sleeve A

The kickoff prompt's authority chain runs: Sleeve A ship-rule references trial manifest N → DSR formula → universe of 113 tickers anchored to LOCK-009 → sha256 verified on every Sleeve A run. If LOCK-009 is a phantom reference (cited but undefined), then every Sleeve A PR body that "references LOCK-001, LOCK-002, LOCK-007, LOCK-009 minimum" is citing a file that does not lock what the PR claims it locks. CI guards `lock_integrity.yml` and `universe_lock.yml` may pass tautologically (hashing whatever is in `LOCK-009.md` regardless of content) but the audit trail is broken.

### Proposed approach

1. **Inspect** `optionsr_logs/decisions/LOCK-009.md` first.
2. **Case A path:** amend `config/universe.yaml` header to remove the "NOT YET locked" phrase; delete `optionsr_logs/decisions/LOCK-009 2.md` (Finder duplicate); confirm `lock_integrity.yml` hashes LOCK-009.md and `universe_lock.yml` references it.
3. **Case B path:** rewrite `LOCK-009.md`. Content must include:
   - 113-ticker universe sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`.
   - The dedup'd union of all `tickers:` buckets in `config/universe.yaml` as the canonical roster (or by reference).
   - Status: ACTIVE.
   - Decision rationale + revoke conditions (per LOCK template in other LOCK-NN.md files).
   - Then perform Case A steps 2 in the same PR.
4. **Verify** `lock_integrity` CI hashes LOCK-009.md and `universe_lock` CI gates PRs touching `config/universe.yaml` against it. Run a no-op universe-change canary PR to prove both CI workflows green on the reconciled state.

### LOCK implications

**Authors / reconciles LOCK-009.** This is the LOCK file itself, not a downstream lock claim.

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight; LOCK-009 line passes iff:

- `optionsr_logs/decisions/LOCK-009.md` exists, status ACTIVE, body codifies the 113-ticker universe + sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`.
- `optionsr_logs/decisions/LOCK-009 2.md` is deleted.
- `config/universe.yaml` header no longer contains "NOT YET locked".
- `lock_integrity.yml` CI green; the workflow's hash of `LOCK-009.md` is committed to its lockfile or equivalent.
- `universe_lock.yml` CI references LOCK-009 in its denial message for any PR mutating `config/universe.yaml`.
- A no-op universe-change canary PR fails on `universe_lock.yml` citing LOCK-009.

### Suggested PR name

**PR-Q.0.5** — `docs(decisions): LOCK-009 author/reconcile + universe.yaml header amend + cleanup`.

---

## Sequencing

Lead-Infra blockers can run in parallel except for these constraints:

- **Blocker 2 depends on Blocker 4a** (Lead-Platform bucket canonicalization). Sequence: 4a → 2.
- **Blocker 5** can run in parallel with 1 and 2; no dependency.
- **Blocker 1** is independent.

Recommended order: 1 || 5 first; 4a from Lead-Platform; 2 after 4a.

---

## Source-of-truth references

- Phase 9 Lead-A kickoff prompt: `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`
- Manual §5 (AFML methodology, trial-counter semantics, DSR formula): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 906, 541, 341
- Manual §10 Phase 9 (Sleeve A end-to-end, Step 9.2 backfill spec): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 995-1044
- LOCK-002 (registry write-path; sole-legal-writer pattern precedent): `optionsr_logs/decisions/LOCK-002.md`
- Companion Lead-Platform handoff (Blockers 3, 4a, 4b): `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Platform.md`
- Preflight transcript: `optionsr_logs/handoffs/Phase9_preflight_summary.md`
