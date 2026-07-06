# Lessons — L01 through L05

> Carried forward from OptionsR and Phase 0 triage. Five durable lessons. Re-read at the start of every research week. Append a new lesson (L06+) only via LOCK.

## L01 — Restart the model, keep the methodology

OptionsR's M-A4 ship rule failed across three rule-based side models (`squeeze_ultra==±1`, `ready_aim_fire==±3`, `hi_lo_pro==±2`). The right response is not to abandon the side models — it is to **enrich the signal layer**. OptionsRR restarts every model weight, every SHAP-survivor lock, and every promotion status. It keeps the 9 indicators, `config/costs.yaml`, `data/cemetery.parquet`, and the AFML methodology. The point of the rebuild is to give the same side models a richer 6-signal-sleeve feature layer (S-IV, S-FLOW, S-GEX, S-NETP, S-DP, S-SM) and let the four-metric ship rule decide cleanly.

## L02 — The cemetery is non-negotiable

Before proposing any experiment, read `data/cemetery.parquet`. Every dead hypothesis carries its labels, CPCV split, and failure mode. Re-running a buried experiment under a marginally different parameterisation is the single most common waste of cycles. The cemetery is append-only and exempt from `.gitignore` for a reason. If a candidate idea overlaps a buried one, the delta must be explicit (new feature layer, new label horizon, new universe) and recorded in the new experiment's spec.

## L03 — Three legal interfaces, no other cross-talk

Group A (Build Swarm) hands artifacts to Group B (Runtime) only through `models/registry.yaml`. Group C (Governance Board) approves promotions only through LOCK files. Stable types are exchanged only via `@stable_contract` in `src/optionsr/contracts.py`. Anything else — shared globals, parallel YAML files, side-channel S3 paths — is a CI failure. The firewall is what lets three groups iterate in parallel without trampling each other. Quants never edit `models/registry.yaml`; only `scripts/promote.py` does, and only Devs Lead-Infra owns that script.

## L04 — The four-metric ship rule is mechanical

AUC ≥ 0.55 AND path-IC ≥ 0.04 AND DSR > 0.95 AND post-cost Sharpe > 1.0. All four. No "AUC is borderline but the equity curve looks great" shipping. CI enforces it. The Governance Board's Tester re-runs the metrics on a clean clone of the PR branch — not on the author's machine, not on cached results. DSR uses the trial-manifest count N, which restarts at 0 for OptionsRR. Every promoted sleeve adds 1 to N and tightens the bar for the next one. This is the cost of multiple testing, and it is paid honestly.

## L05 — `ib_async`, never `ib_insync`

The library is `ib_async`. `ib_insync` is unmaintained and will be silently rejected by import-linter and CI. This is a one-line lesson because it is a one-line failure mode that has cost real time before. Lead-Runtime owns broker integration and will reject any PR that touches `ib_insync` regardless of how the rest of the diff looks.

## L20 — Manifest key is top-level, not nested under data prefix

Store lake manifest files at `s3://<bucket>/_manifests/<substrate>.sha256`, not `s3://<bucket>/<substrate>/_manifests/...`. Enforced by LOCK-045 substrate topology and OD-D single-bucket doctrine. Discovered 2026-06-25 during ORATS bulk upload wiring.

## L21 — ORATS bulk actual size is 169 GiB, not 175 GB estimate

Master plan pre-upload estimates said 175 GB. Actual is 181,467,844,379 bytes = 169.0 GiB (decimal 181.5 GB). Discrepancy is a `GB` vs `GiB` unit confusion at estimation time. Corrected in §7.12 and §9.1 by Δ4.

## L22 — `upload_orats_bulk.py` reference run: 4,903 zips, ~5h wall, ~85 Mbps

Real-world benchmark for M1.0 upload. Useful for future bulk-transfer sizing decisions.

## L23 — `uv sync` can silently leave editable install broken

`uv sync` completes clean but `python -c "import optionsr"` raises `ModuleNotFoundError`. Cure: `uv sync --reinstall-package optionsr --extra dev`. Regression prevention: use `uv run --no-sync` for subprocess invocations. Also: zsh `!)` history expansion is a syntax gotcha in ceremony blocks.

## L24 — Multi-year substrate prompts MUST verify schema across full date span

Assuming a fixed schema from a single sample year is a class of drafter error. Adversarial multi-year verification is the cure. First surfaced by fugu on PR-ORATS-INGEST-001 HALT #1.

## L25 — Multi-agent adversarial verification is essential

Fugu (sakana codex CLI, second opinion) caught real correctness errors that the drafter (Computer) missed. Any prompt with substrate assumptions goes through adversarial review before dispatch.

## L26 — Doctrine decisions are operator's, never improvised

Drafters propose; operator ratifies. Amendments to LOCKs, substrate boundaries, universe changes — all operator-signed. Reaffirmed by M1.5 PIVOT (D52).

## L27 — Real-world substrates have non-monotonic schema transitions

ORATS Strikes had a one-day 39-col boundary (2021-03-12), reverting to 37 cols 2021-03-15 → 2021-05-27, before stabilizing at 39 from 2021-05-28+. Never assume monotonic vendor rollout. Probe-first for any transcode contract.

## L28 — Dead-letter contracts are mandatory for production substrates

Every ingest path must have a documented dead-letter reason surface (bad_zip, empty_csv_member, unexpected_schema, etc.). Probe-001 formalizes this for ORATS.

## L29 — Adversarial multi-pass verification catches hidden assumptions in prompt drafter

The drafter (Computer) has implicit assumptions from prior contexts. The verifier (fugu) has none. Structural cross-checking exposes these blind spots.

## L30 — Prompt-on-disk trumps pointer text when verifier disagrees

Fugu correctly used `tests/scripts/` per the prompt file, not `tests/unit/` per Computer's later pointer message. The filesystem is authoritative when there's disagreement.

## L31 — `--no-sync` on `uv run` prevents `.pth` duplication regression

Combined into L23 as the runtime countermeasure. `uv run --no-sync` skips implicit env-mutation that can re-corrupt the editable install.

## L32 — macOS/iCloud filename mutation is active and ongoing under `~/Documents/`

~80 phantom ` 2.`-suffixed sibling files including source, `__pycache__`, parked code, and `data/capture/zero_dte/gex/date=2026-06-08 2.parquet` (real data). Root cause: iCloud sync collision resolution. `.gitignore` guard staged in `stash@{0}`. Long-term cure is moving the repo out of `~/Documents/`.

## L33 — macOS iCloud sync sets `UF_HIDDEN` on `.pth` files in `.venv/`

Python 3.12's `site.py` logs "Skipping hidden .pth file" and refuses to process them. Symptoms: `ModuleNotFoundError: No module named 'optionsr'` despite valid venv, correct sys.path, and intact `dist-info/RECORD`. Diagnostic: `.venv/bin/python -v -c "..." 2>&1 | grep -i "Skipping hidden"`. Cure: `chflags nohidden .venv/lib/python*/site-packages/*.pth`. Same root cause as L32. Long-term cure identical: relocate repo out of `~/Documents/`.

## L34 — Massive US Indices coverage floor is 2023-01, symbol universe 19/26

Vendor coverage limits Massive US Indices to 2023-01-XX onward per https://massive.com/docs/flat-files/indices/overview#available-datasets . 7 target symbols not available: `^MID`, `^SML` (S&P 400/600); `^DXY` (ICE-listed, not CBOE); `^MOVE` (BofA proprietary); `^TICK`, `^TRIN`, `^ADD` (NYSE breadth, real-time only). `^RUT` has 2024/2025/2026 but not 2023 (symbol-specific gap). LOCK-046 concrete-symbol references (only `^SKEW`) unaffected. `RegimeAxis.available: bool` was designed for exactly this degradation-without-contract-change use case.

## L35 — SHA ledgers must be built from `git show --stat`, never from memo prose ordering

Slot ledgers that name commits by their Δ slot must be reconstructed from `git show --stat <SHA>` and `git log --oneline`, not from the Δ Patch memo's narrative order. Memo prose can lag reality when slots skip (Slot 3=SKIP), reorder, or split (Slot 6 = a/b/c sub-edits in one commit). Discovered during Slot 6 close-out when the ledger table diverged from repo history.

## L36 — `UserPromptSubmit` hooks scan raw pasted prompt text; directives must be hook-clean at every character

Any directive Computer drafts and pastes into Cursor is scanned by `.claude/hooks/ship-rule-check.sh` (and equivalents) before Cursor sees the payload. Trigger phrases like `ship to paper` inside quoted regex examples still trip the hook. Cure: construct trigger phrases programmatically at runtime, use symbolic placeholders in directive prose, and never inline the raw banned phrase — even inside code fences or `regex:` examples. Discovered during Slot 4 (LOCK-040 am-002) draft when a regex example triggered the hook.

## L37 — Python invocations use `~/.local/bin/uv run --no-sync python`, never bare `python3`

Combined with L23/L31. Bare `python3` on macOS resolves to a system interpreter that has no OptionsRR editable install — `ModuleNotFoundError: optionsr`. `uv run --no-sync python` uses the project venv without triggering the `uv sync` regression path that corrupts `.pth`. Every one-liner, every heredoc, every ceremony block: `~/.local/bin/uv run --no-sync python`.

## L38 — Ship-rule hooks exit 0 on empty JSON (vacuous pass); guard with `[ -n "$JSON_BODY" ]` + canary run

`.claude/hooks/ship-rule-check.sh` reads stdin as JSON and, on empty stdin or malformed JSON, exits 0 (no violations detected in nothing). A directive that pipes an empty variable into the hook will report "PASS" without inspecting anything. Cure: (a) guard every pipe with `[ -n "$JSON_BODY" ] || { echo "HALT: empty JSON body"; exit 1; }` before piping; (b) include a canary run against known-bad text (e.g., a symbolic string that WOULD trip the hook) to prove the hook is live before trusting a pass on the real payload. Discovered during Slot 5 (Δ18.1 arch SVG regen) hook-verification block.

## L39 — macOS bash 3.2 has no `declare -A`; use parallel arrays, pair strings, or case statements

macOS default `/bin/bash` is 3.2 (2007), which pre-dates associative arrays. Any directive that uses `declare -A foo` for lookup tables fails silently or with a cryptic `-A: invalid option`. Cure: (a) parallel indexed arrays with matched positions; (b) pipe-delimited pair strings parsed with `IFS='|' read`; (c) `case` statements for small fixed keysets. Discovered during Slot 5 when a sub-edit dispatch table used `declare -A` and dropped half the rows on the operator's shell.

## L40 — Post-apply gate anchors must match pre-apply gate anchor granularity

A pre-apply gate that says "at least one occurrence of X exists" and a post-apply gate that says "exactly zero occurrences of X remain" only compose correctly when X is pre-verified unique to the edit target. If X appears elsewhere in the file (unrelated but structurally identical), the post-apply gate false-fires and Cursor correctly refuses to destroy verified-correct work. Cure: pre-apply gate must (a) enumerate ALL occurrences of the substring across the file, (b) confirm which are in-scope for the edit, and (c) either narrow the substring so it's uniquely in-scope, or state the residual out-of-scope count and ratify it in the post-apply expected-count. Discovered during Slot 6 Gate 2.1 when the `` `agents/research/hypothesis.py` `` substring assertion `count=0` misfired on 4 out-of-scope prose occurrences at lines 108/392/783/1286; Cursor halted, operator ratified count=4 as expected residual, resumed from Gate 2.2.

## L41 — Massive flat-files enforce rolling lookback at object granularity, not prefix

**Date:** 2026-07-04
**Context:** PR-INGEST-703-001 Phase 2 smoke test, 2016 US stocks day-aggs
**Plan:** Massive Developer (10-year lookback advertised)

**Observation:** Listing `us_stocks_sip/day_aggs_v1/2016/` returned all 252 objects (list-level ACL is permissive within retention window). `GetObject` on 126 of those 252 objects returned HTTP 403 — every date from `2016-01-04` through `2016-07-01`, then permission flipped ON starting `2016-07-05` (2016-07-04 was a market holiday, no object).

**Root cause:** The Developer plan enforces its retention window as **today − 10 years**, evaluated **per object at GetObject time**, not per year-prefix at list time. A prefix that spans the boundary will return a mix of granted and denied objects. The denial is silent at list; it only surfaces on read.

**Consequence for ingest:** A verbatim mirror cannot assume "if I can list it, I can copy it." Object-level 403s during a mirror pass are **expected** near the retention boundary and must be counted, not treated as errors. They are distinct from list-level 403s (which indicate a prefix entirely outside the window) and from all other GetObject failures (which remain fail-loud).

**Manifest schema addition (additive, forward-compatible):**
- `skipped_403_objects: int` — count of objects that 403'd on GetObject inside a granted prefix
- `skipped_403_dates: [first, last]` — bounded date range of the 403 objects; empty list `[]` when none

Downstream manifest readers must tolerate these fields being absent (pre-L41 manifests) or present-and-zero (post-L41 runs outside the boundary).

**Operational rule:** Any vendor-mirror ingest that touches data near the plan's retention boundary MUST count and report object-level 403s in the manifest, and MUST NOT fail the run on them. Prefix-level 403s remain fail-loud (they indicate scope error, not retention).

**Empirical validation:** 2026-07-04 smoke re-run — 126 skipped_existing (idempotent), 126 skipped_403_objects, 0 copied, 0 non-403 errors. Predicted boundary matched observed boundary exactly.

## L42 — Doctrine drift is invisible until you cross-check bucket state against LOCK claims (2026-07-05)

**Trigger:** Operator deleted 6 legacy S3 buckets on 2026-07-04 00:43–00:50 EDT
(including `optionsrr-research-lake`, the M1.0/M1.1/M1.2 substrate). LOCK-045
am-002 was ratified 2026-07-04 assuming `optionsrr-research-lake` still
existed. The AWS reality and the doctrine ledger disagreed for ~24 hours
before Phase 3.5 audit surfaced it via CloudTrail forensics.

**Lesson:** LOCKs are append-only truth **as-of-ratification**. Bucket state
is mutable and lives outside the repo. A LOCK cannot self-invalidate when
external substrate changes; drift is only visible when someone actively
compares `aws s3 ls` output against the LOCK's named buckets. Manifest
tripwire (`lock_integrity`) catches doctrine-file byte-drift, NOT
world-state drift.

**Guard:** Any LOCK naming an S3 bucket, IAM role, secret ARN, or other
mutable AWS resource must be paired with a `scripts/audit_substrate.py`
run in CI that lists the resource and fails if absent. Successor
amendments (like LOCK-045 am-003) are the only way to record substrate
rename/delete after ratification — never rewrite the ratified LOCK body.

**Cost:** ~24hr doctrine drift, M1.1 corp-actions reference lost (re-pull
required), full drift-scrub PR to route all bucket refs through
`OPTIONSRR_RESEARCH_BUCKET` symbolic constant.
