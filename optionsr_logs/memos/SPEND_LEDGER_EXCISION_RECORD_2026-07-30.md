# Spend-ledger excision record — phantom test rows (EXECUTED 2026-07-30)

Decision: operator ruled 2026-07-30 (in-session, "proceed" on the excise
recommendation): the 756 fingerprint-matched phantom test rows are to be
EXCISED from `optionsr_logs/research/llm_spend_ledger.jsonl`.

Rationale (short form; full census + predicate:
`optionsr_logs/memos/LEDGER_POLLUTION_CENSUS_2026-07-30.md`):

- The append-only invariant's threat model is the LOOP cooking its own budget
  rail — not operator repair of documented test pollution. Precedent shape:
  trial vacations via ratified record naming data evidence (LOCK-052 D3).
- A record knowingly 57% fabricated (756 of 1333 rows) contradicts the §8a
  provenance discipline more than a documented excision does.
- Identification is precise today (5 prompt_sha256 fingerprints + model +
  GEN-*/HYP-* corroboration, memo-listed) and decays as context fades.

Mechanics: `scripts/research/excise_phantom_spend_rows.py` — dry-run census by
default; `--execute` writes a timestamped gitignored backup PLUS the
COMMITTABLE quarantine file of the removed rows
(`llm_spend_ledger.EXCISED-<date>.jsonl` — memo step 3; commit it with this
record so the excision is auditable off-machine), then an atomic fsync+rename
rewrite and post-verify. ABORTS if: any fingerprint-matched row fails the
THREE-part corroboration (model, GEN-*/HYP-* lineage, membership in the eight
burst days — predicate drift); the ledger md5 differs from the census-pinned
`84cd1ff9160ffa4a717f16eb9fe8b26e` (override: `--allow-md5-drift`, which also
skips the exact post-state assertions); the KILL file is absent (loop not
provably paused; override: `--allow-live-loop`); or post-verify fails (under
the pinned md5, post-state must be exactly 577 rows / $179.1363).

S3 mirror: still holds the pre-excision bytes until the next persist push
(loop HARD-PAUSED — reconciles at A1 lift, or operator runs the mirror
manually). The backup file and rewrite temp are gitignored
(`llm_spend_ledger.pre-excision-*.jsonl`, `llm_spend_ledger.jsonl.tmp-excision`);
the quarantine file deliberately is NOT.

Known limitation (inscribed): the fingerprint set is a LOWER BOUND — earlier
test-code versions could have emitted different prompt bodies; any residue
would need its own evidence-named excision.

## Execution record (operator-directed "proceed", executed 2026-07-30)

The census-pinned md5 matched, all three corroboration guards held, and the
post-verify reproduced the exact expected post-state (577 rows / $179.1363).
`monthly_status()` verified immediately after:
`MonthlySpendStatus(month='2026-07', total_usd=179.136259, ceiling_usd=300.0,
entries=577, unknown_cost_entries=0)` — the rail now reports true spend.

```json
{
  "executed_utc": "20260730T233616Z",
  "ledger": "/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/research/llm_spend_ledger.jsonl",
  "md5_before": "84cd1ff9160ffa4a717f16eb9fe8b26e",
  "md5_after": "ece8cc221f0f3043be8a3b850bc41976",
  "md5_matched_census_pin": true,
  "rows_before": 1333,
  "rows_after": 577,
  "rows_excised": 756,
  "cost_excised_usd": "1.3230",
  "kept_cost_usd": "179.1363",
  "backup": "/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/research/llm_spend_ledger.pre-excision-20260730T233616Z.jsonl",
  "quarantine": "/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/research/llm_spend_ledger.EXCISED-20260730.jsonl"
}
```
