# LLM Spend Ledger Pollution Census — 2026-07-30

Status: CENSUS + PROPOSAL. The production ledger was READ, never written.
Excision is an operator decision (the ledger is append-only by doctrine and
the file is the substrate of the P3.3 monthly budget rail).

## Incident

On 2026-07-30 an unisolated `pytest` run of
`tests/agents/research/test_generated_hypothesis.py` appended 18 fabricated
spend rows to the PRODUCTION spend ledger
`optionsr_logs/research/llm_spend_ledger.jsonl`. The mechanism:

- The ledger default path is derived from `__file__`
  (`src/optionsr/agents/research/spend_ledger.py:34-36`); the env seam
  `RESEARCH_LLM_SPEND_LEDGER` (`spend_ledger.py:38`) is consulted at call
  time by `resolve_spend_ledger_path()` (`spend_ledger.py:87-93`). With the
  env var unset, the production writers
  (`src/optionsr/agents/research/auth.py:356`,
  `src/optionsr/agents/research/quant_runner.py:340`) write the REAL file.
- Both durable ledgers are gitignored (`.gitignore:80` activity,
  `.gitignore:84` spend), so pollution never appears in `git status`.
- Both are S3-mirrored (`src/optionsr/lib/persist.py:91` mirrors
  `optionsr_logs/activity/`; `persist.py:102` mirrors the spend ledger), so
  phantom rows propagate off-machine on the next mirror push.

The same run pattern had been depositing rows since 2026-07-13. The fix
(same commit as this memo) is a suite-wide autouse fixture in
`tests/conftest.py` routing both env seams to per-test tmp paths, plus a
session-scoped regression guard asserting the real ledger's (size, mtime)
is unchanged across the session.

## Census

POPULATION: all 1,333 rows of
`optionsr_logs/research/llm_spend_ledger.jsonl` as read on 2026-07-30
(md5 `84cd1ff9160ffa4a717f16eb9fe8b26e`, unchanged before/after the fixed
suite runs). Every row is timestamped in calendar month 2026-07 — the whole
file is one rail month. Numbers below were recomputed from the file by this
session, not copied from the scout.

PHANTOM PREDICATE: `prompt_sha256` in the 5-fingerprint set observed in
today's 18-row burst (the ledger's final 18 rows, all 2026-07-30). Every
matching row also has `model = claude-opus-4-8` and a `GEN-*` or `HYP-*`
correlation_id — both families are emitted by
`tests/agents/research/test_generated_hypothesis.py`; no `quant-*` or
`LIT-H-*` row matches. The fingerprints:

```
2344abf31147f536d7c9e83eb70fa27085b82a4313f93a85bc656599e2c2699f
6343b592f0cd81862553014c518b1f9781b050fc9479c32aa84c827e95e34c4d
91927fbab313a8193e2ae4b5b67b7452f55aa996313243bdcebb5ed50c974afd
9f52a6e66004e7180b2885e74c3d186599a967770b19a232879abd01d51f4367
a07ed4fd8957541dbba206273169f8ae0a42cc7f83a5ebc374a6d19a63474371
```

| Class | Rows | Cost (USD) | Correlation families |
| --- | --- | --- | --- |
| Phantom (fingerprint match) | 756 | $1.3230 | 714 `GEN-*`, 42 `HYP-*` |
| Real | 577 | $179.1363 | 571 `quant-202607*`, 6 `LIT-H-*` |
| Total | 1,333 | $180.4593 | |

Phantom rows by day (POPULATION: the 756 fingerprint-matched rows):
2026-07-13: 234, 07-15: 36, 07-17: 72, 07-18: 108, 07-27: 126, 07-28: 72,
07-29: 54, 07-30: 54.

LOWER BOUND caveat: 756 matches the prompts the CURRENT test code emits.
Earlier versions of the test file could have emitted different prompt
bodies (different sha256), which this predicate would not catch. Any
unexplained sub-dollar `claude-opus-4-8` burst rows outside the
`quant-*`/`LIT-H-*` families deserve the same suspicion.

Note on the scout's phrasing: the scout described the phantoms as "all
correlation_id GEN-*". Verified against the file, 42 of the 756 are
`HYP-*`; the per-day and total counts reconcile exactly once they are
included. Same test file, same fingerprint set, same model.

## Consequences

1. **The rail over-reports.** `monthly_status()` over the whole file
   reports July spend of $180.46; true spend is $179.14. The direction is
   conservative-safe (the rail halts EARLY, never late), but the safety
   record is wrong, and had pollution continued, the $300.00 ceiling
   (`spend_ledger.py:37`) would eventually have been breached by fabricated
   rows — halting the (currently HARD-PAUSED) loop on fiction.
2. **The S3 mirror carries the phantoms.** `persist.py:102` mirrors the
   ledger file whole, so the current mirror object contains all 756 rows.
   Any excision must be reconciled against the mirror or the next push
   re-diverges the two records (see procedure below).
3. **Latent test-suite time bomb (now defused).**
   `src/optionsr/agents/research/controls.py:122` falls back to the REAL
   ledger when `SafetyControls` gets no `llm_spend_ledger` injection and no
   `monthly_spend_status_fn`. Ten test files construct `SafetyControls`
   with neither (verified: none of them mentions `spend_ledger` or
   `monthly_spend_status_fn`):

   - `tests/agents/research/test_cemetery_lifts.py`
   - `tests/agents/research/test_generated_hypothesis.py`
   - `tests/agents/research/test_generated_manifest_durability.py`
   - `tests/agents/research/test_generated_multiplicity.py`
   - `tests/agents/research/test_loop.py`
   - `tests/agents/research/test_loop_blocked_reentry.py`
   - `tests/agents/research/test_loop_coverage_routing.py`
   - `tests/agents/research/test_loop_falsification.py`
   - `tests/agents/research/test_loop_team_wiring.py`
   - `tests/agents/research/test_reports_upgrade.py`

   The moment the real ledger's monthly total crosses the $300 ceiling —
   from real spend or from continued pollution — every such test that
   expects a clear preflight starts failing, on developer machines only
   (CI escapes via ephemeral checkouts). The `tests/conftest.py` fixture
   defuses this: `controls.py:122` resolves through the env seam, which now
   always points at an empty per-test tmp ledger.

## PROPOSED excision procedure (operator decision — do not delegate)

The ledger is append-only and charter-protected; no LLM session should
touch it. If the operator chooses to excise:

1. Freeze: confirm the loop is still HARD-PAUSED (no concurrent writer)
   and re-check the file md5 against this memo's
   (`84cd1ff9160ffa4a717f16eb9fe8b26e`); if it moved, re-run the census.
2. Identify: rows where `prompt_sha256` is in the 5-fingerprint set above.
   Corroborate every matched row before removal: `model ==
   claude-opus-4-8`, correlation_id `GEN-*`/`HYP-*`, and membership in one
   of the eight burst days listed above. Expect exactly 756 rows / $1.3230.
3. Preserve: copy the removed rows to a quarantine file (e.g.
   `optionsr_logs/research/llm_spend_ledger.EXCISED-2026-07-30.jsonl`) so
   the excision itself is auditable, and record the action in a LOCK or
   PROGRESS entry with before/after row counts and md5s.
4. Reconcile the mirror: check the S3 mirror object's state BEFORE pushing
   (the mirror carries the pre-excision file); after excision, force the
   next mirror push so local and S3 agree, and note the mirror version
   transition in the same record.
5. Verify: post-excision `monthly_status()` should report 577 entries /
   $179.1363 for 2026-07.

Alternative (also operator-eligible): leave the rows in place and accept
the $1.32 overstatement — the rail errs conservative — relying on the new
fixture to stop further growth. This trades a permanently wrong safety
record for zero touch of an append-only file; the census above keeps the
correction auditable either way.
