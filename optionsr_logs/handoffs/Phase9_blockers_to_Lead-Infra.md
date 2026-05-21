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

Two Lead-Infra-owned deliverables are missing from `main` and block the Phase 9 Sleeve A v0.1.0 preflight in `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`. Specifically: (1) `scripts/log_trial.py` and the trial-manifest file it reads/writes do not exist, so DSR cannot be computed against a real `N`; and (2) `scripts/backfill_orats.py` does not exist and `data/orats_backfill_manifest.txt` is absent, so the AFML pipeline has no historical bar source for the 113-ticker LOCK-009 universe. The kickoff prompt's STOP rule ("Any required input file is missing or stale — ask before writing ship-run JSON") surfaced both at Lead-A preflight on 2026-05-21. Sleeve A cannot honestly run end-to-end until both are cleared; this handoff queues both for Lead-Infra.

---

## Blocker A — `scripts/log_trial.py` + trial-manifest initialization

### Files involved

- `scripts/log_trial.py` — to be authored.
- `data/trial_manifest.txt` OR `optionsr_logs/trial_manifest.json` — to be initialized; canonical path is currently ambiguous (see "Path ambiguity" below).
- `optionsr_logs/decisions/LOCK-011.md` — new LOCK successor proposed (see "LOCK implications").

### What the kickoff prompt + Manual assume

- Phase 9 kickoff prompt (`optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`), §"N (trial counter)":
  > "Pull N from `data/trial_manifest.txt` at start of run via `scripts/log_trial.py --read`. Increment N atomically via `scripts/log_trial.py --increment` BEFORE writing the ship-run JSON, so DSR uses the post-increment N."
- Manual §5 line 906:
  > "`dsr.py` — `deflated_sharpe(returns, trial_count, kurtosis='pearson')`. Trial count is loaded from `optionsr_logs/trial_manifest.json`."
- Manual §5 line 541 (tree diagram of `scripts/`):
  > "`log_trial.py # increments OptionsRR-local N`"
- Manual §10 Phase 9 Step 9.3 envelope line 1028:
  > "Increment N atomically via `scripts/log_trial.py`."

### What is actually on disk

- `scripts/log_trial.py` — absent. `ls scripts/` returns only `compute_ship_metrics.py`, `feature_card_lint.py`, `init_cemetery.py`, `per_ticker_lint.py`, `promote.py` (plus Finder-duplicate `*2.py` strays).
- `data/trial_manifest.txt` — absent. `ls data/` returns only `cemetery.parquet`.
- `optionsr_logs/trial_manifest.json` — absent.

### Path ambiguity

The kickoff prompt and Manual §5 disagree on the canonical path:

| Source | Path |
|---|---|
| Kickoff prompt §"N (trial counter)" | `data/trial_manifest.txt` |
| Manual §5 line 906 | `optionsr_logs/trial_manifest.json` |

Both cannot be authoritative. Lead-Infra picks one and LOCK-011 records the choice. Lead-A recommends `optionsr_logs/trial_manifest.json` for two reasons: (i) JSON is structured and atomically replaceable via tempfile + `os.replace`, where `.txt` invites ad-hoc parsing; (ii) `optionsr_logs/` is the OptionsRR audit-log root and the trial counter is fundamentally an audit artifact, not a data artifact. Either path is defensible; the choice is Lead-Infra's.

### Proposed deliverable

1. `scripts/log_trial.py` with the following CLI surface (parallel to `scripts/promote.py`):
   - `--read` — prints current N (int) to stdout, exit 0. Initializes manifest to `{"n": 0, "history": []}` on first call if file does not exist.
   - `--increment` — atomically increments N by 1 (read → +1 → tempfile write → `os.replace`), appends a history record `{n: <new>, ts: <utc>, git_commit: <sha>, caller: <argv0>}`, prints new N to stdout, exit 0. Acquires an OS-level lockfile (`<manifest>.lock` via `fcntl.flock`) to prevent concurrent-increment races between sleeve subagents.
   - `--history` — prints the JSON history array, exit 0.
   - No `--decrement` and no `--set`. The trial counter is monotonic by design (DSR depends on it).
2. Manifest file initialized to `{"n": 0, "history": []}` and committed alongside the script in the same PR. Sleeve A will be the first to increment.
3. LOCK-011 authored (text below in "LOCK implications").

### LOCK implications

LOCK-011 (proposed title: "Trial manifest canonical path + atomic-increment semantics"). Pins:
- Canonical path for the manifest file (one of the two candidates above).
- `scripts/log_trial.py` is the **sole legal writer** to the manifest. Parallel to LOCK-002, where `scripts/promote.py` is the sole legal writer to `models/registry.yaml`. Any other writer is a violation; CI guard added to enforce.
- Atomic-increment semantics (tempfile + `os.replace` + advisory flock).
- Manifest schema: `{"n": int, "history": [{"n": int, "ts": ISO8601, "git_commit": str, "caller": str}, ...]}`.
- N is monotonic; no decrement path.
- A CI workflow (`trial_manifest_guard.yml`) parallels `registry_guard.yml`: rejects any PR that mutates the manifest without an `X-Trial-Logged-By: log_trial.py` git trailer emitted by the script.

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight checklist after this PR merges; the "trial manifest" line passes iff:

- `ls <canonical-path>` returns the file.
- `uv run python scripts/log_trial.py --read` prints `0` (or whatever N has become since LOCK-011 merged).
- `uv run python scripts/log_trial.py --increment` prints `<N+1>`, file contents update, and a second `--read` reflects the increment.
- LOCK-011 exists at `optionsr_logs/decisions/LOCK-011.md` and is ACTIVE.

---

## Blocker B — `scripts/backfill_orats.py` + 113-ticker historical backfill

### Files involved

- `scripts/backfill_orats.py` — to be authored.
- `s3://optionsrr-orats/historical/{ticker}/year=YYYY/month=MM/*.parquet` — target partitions to be populated.
- `data/orats_backfill_manifest.txt` — to be written with the sha256 of the per-ticker manifest after backfill completes.

### What the kickoff prompt + Manual assume

- Manual §10 Phase 9 Step 9.2 (line 1001-1007):
  > "**Step 9.2** `[USER]` Backfill ORATS history for the universe (via the historical tier of the API or by archive download):
  >
  > ```bash
  > uv run python scripts/backfill_orats.py --universe config/universe.yaml --start 2015-01-01 --end <yesterday>
  > ```
  >
  > Result: Parquet partitions under `s3://optionsrr-orats/historical/{ticker}/year=YYYY/month=MM/`. Lock the manifest sha256 in `data/orats_backfill_manifest.txt`."

The kickoff prompt assumes this step is complete and proceeds directly to dollar-bar construction on the 113-ticker universe. It is not complete.

### What is actually on disk

- `scripts/backfill_orats.py` — absent.
- `data/orats_backfill_manifest.txt` — absent. The only file under `data/` is `cemetery.parquet`.
- `s3://optionsrr-orats/historical/` — not verifiable from the Lead-A environment (no AWS credentials configured). Lead-Infra has the credentials.

### LOCK-009 universe binding

The backfill must target the **exact** 113-ticker roster locked under LOCK-009 (universe sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`). The roster is the dedup'd union of all buckets in `config/universe.yaml`'s `tickers:` list. Do not narrow, do not extend; CI's `universe_lock` workflow will fail any PR that mutates `config/universe.yaml`, and a backfill that targets a different roster will desync from the per-ticker frac-diff fits (Blocker handed to Lead-Platform separately).

### Proposed deliverable

1. `scripts/backfill_orats.py` reading `config/universe.yaml`, accepting `--start` / `--end` / `--universe-path` / `--bucket` / `--dry-run`, paginating against the ORATS historical-tier endpoints already wired in `src/optionsr/data/historical/` (`_orats_base.py`, `orats_cores.py`, `orats_gex_real.py`), writing one Parquet per (ticker, year, month) partition.
2. Run the backfill against `--start 2015-01-01 --end <2026-05-20>` for all 113 tickers. Expected partition count ≈ 113 × 11 × 12 ≈ 14,916 Parquet files. Wall-clock dominated by ORATS rate limits.
3. Compute sha256 over a sorted concatenation of `(s3_key, etag, size)` triples for every partition; write that hash to `data/orats_backfill_manifest.txt` along with the count and the LOCK-009 universe sha256 it was backfilled against.
4. Verify roundtrip: sleeve dollar-bar code in `src/optionsr/lib/afml/bars.py` can read partitions for a sample ticker (e.g., SPY) and produces non-empty bars.

### LOCK implications

No new LOCK is strictly required — the LOCK-009 universe binding and Manual §10 Step 9.2 specification are sufficient. However, if Lead-Infra deviates from the Manual's spec (e.g., a different partition scheme, a different S3 prefix), a LOCK successor is required to record the deviation before any sleeve consumes the data. Document the manifest schema (what columns the Parquets carry, what timezone, what coalescing rules for missing bars) in the backfill PR body so Lead-A and other Quants leads can wire against a stable contract.

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight checklist after this PR merges; the "ORATS backfill" line passes iff:

- `ls data/orats_backfill_manifest.txt` returns the file; its body cites the LOCK-009 universe sha256 `9163e1e4...`.
- `aws s3 ls s3://optionsrr-orats/historical/SPY/year=2024/month=12/` returns at least one Parquet object (smoke test on one ticker, one month).
- `uv run python -c "from optionsr.data.historical.cli import load_ticker; df = load_ticker('SPY', '2024-12-01', '2024-12-31'); print(len(df))"` returns a positive row count.
- The 113-ticker × 2015–present span has at least one Parquet per (ticker, year, month) for every NYSE trading month in range (allowing for pre-IPO gaps; flag those in the manifest).

---

## Source-of-truth references

- Phase 9 Lead-A kickoff prompt: `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`
- Manual §5 (AFML methodology, trial-counter semantics, DSR formula): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 906, 541, 341
- Manual §10 Phase 9 (Sleeve A end-to-end, Step 9.2 backfill spec): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 995-1044
- LOCK-002 (registry write-path; precedent for sole-legal-writer pattern): `optionsr_logs/decisions/LOCK-002.md`
- LOCK-009 (113-ticker universe + sha256 `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`): `optionsr_logs/decisions/LOCK-009.md`
