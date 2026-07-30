# Spend-ledger excision record — phantom test rows (DRAFT until executed)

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
default; `--execute` writes a timestamped backup alongside the ledger, does an
atomic fsync+rename rewrite, post-verifies zero surviving fingerprint rows, and
prints the completed record block. ABORTS if any fingerprint-matched row fails
corroboration (predicate drift) or if post-verify fails.

S3 mirror: still holds the pre-excision bytes until the next persist push
(loop HARD-PAUSED — reconciles at A1 lift, or operator runs the mirror
manually). The backup file is gitignored
(`optionsr_logs/research/llm_spend_ledger.pre-excision-*.jsonl`).

Known limitation (inscribed): the fingerprint set is a LOWER BOUND — earlier
test-code versions could have emitted different prompt bodies; any residue
would need its own evidence-named excision.

## Execution record (OPERATOR: paste the script's printed block here after --execute)

```json
(not yet executed)
```
