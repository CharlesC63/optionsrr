# PR-LOCK-ORATS-AUDIT — Canonical ORATS schema bible + universal drift gate

**Branch:** `lock-orats-audit-schema-bible`
**Source:** Charles directive 2026-05-24 — stop the per-PR schema scramble; one audit pass produces a citable artifact every future LOCK reads from.
**Repo slot:** Not a LOCK ratification. Infrastructure PR. Lands between LOCK-019 and LOCK-020.
**Capacity unlocked:** LOCK-020, LOCK-021, LOCK-022, Strategy 005 un-hold — all four downstream PRs become "audit-confirmed columns only," no Phase 1 reconciliation needed.

## Standing rules (do NOT violate)
- NO `Co-Authored-By: Claude` trailer
- NO `🤖 Generated with Claude Code` line
- Leave ~50-file pre-existing formatter drift alone — do NOT run repo-wide ruff/black
- Use `.venv/bin/python` for all Python invocations (3.12.12)
- Use `gh pr create` via shell — NOT the MCP GitHub tool
- ORATS for options data; never Polygon / ThetaData
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- This PR DOES NOT change `pullers.py` or `schemas.py` business logic. It only
  PROBES, DOCUMENTS, and ADDS DRIFT TESTS. If the audit surfaces gaps that
  require schema changes, those gaps are FLAGGED in the audit memo for
  separate LOCK PRs — do not fix in this PR.
- Do NOT merge — open the PR only, wait for explicit approval

## Start
```bash
git checkout main && git pull
git checkout -b lock-orats-audit-schema-bible
```

---

## Objective

Produce a single, citable, in-repo schema bible (`tests/data/orats_schema.md`)
that documents every ORATS endpoint the repo touches, every persisted parquet
column, units, source raw field name, PR vintage, and a live-probe example
value. Add a universal CI drift test that fails if `schemas.py` and the bible
ever disagree. Pre-clear all column references in memo §LOCK-009..015 so
LOCK-020 / LOCK-021 / LOCK-022 land without mid-PR Phase 1 reconciliation.

## Out of scope
- No changes to `pullers.py`, `schemas.py`, or `client.py` business logic.
- No new indicator code.
- No live-trading or backtest changes.
- The audit may RECOMMEND schema additions (e.g. ex-earnings overlay fields,
  S-FLOW-PERSIST fields). Those land as separate LOCKs after this audit
  merges.

---

## Phase 1 — Endpoint inventory (READ-ONLY)

The repo registers 11 ORATS endpoints in `src/optionsr/ingest/orats/schemas.py`:

| Source key       | Endpoint                  | Schema constant       | Status      |
|------------------|---------------------------|-----------------------|-------------|
| `cores`          | `hist/cores`              | `_CORES`              | persisted   |
| `strikes`        | `hist/strikes`            | `_STRIKES`            | persisted   |
| `dailies`        | `hist/dailies`            | `_DAILIES`            | persisted   |
| `monies_implied` | `hist/monies/implied`     | `_MONIES_IMPLIED`     | persisted   |
| `monies_forecast`| `hist/monies/forecast`    | `_MONIES_FORECAST`    | persisted   |
| `summaries`      | `hist/summaries`          | `_SUMMARIES`          | persisted   |
| `hvs`            | `hist/hvs`                | `_HVS`                | persisted   |
| `ivrank`         | `hist/ivrank`             | `_IVRANK`             | persisted   |
| `divs`           | `hist/divs` (v1)          | `_DIVS`               | persisted   |
| `earnings`       | `hist/earnings`           | `_EARNINGS`           | persisted   |
| `splits`         | `hist/splits`             | `_SPLITS`             | persisted   |
| `gex_real`       | derived                   | `_GEX_REAL`           | derived     |
| `vix_slope`      | derived                   | `_VIX_SLOPE`          | derived     |

The audit covers all 11 raw ORATS endpoints. Derived sources (`gex_real`,
`vix_slope`) are documented but no live probe is required — they're computed,
not fetched.

### 1.1 Build endpoint manifest
Create `tests/data/orats_live_probes/_manifest.json` listing the 11 endpoints,
their `SourceSchema.required_columns`, `dtype_map` keys, and `primary_key`.
Generate programmatically:

```python
from optionsr.ingest.orats.schemas import _REGISTRY
import json, pathlib
out = {}
for key, s in _REGISTRY.items():
    out[key] = {
        "endpoint": s.endpoint,
        "required_columns": list(s.required_columns),
        "dtype_map_keys": list(s.dtype_map.keys()),
        "primary_key": list(s.primary_key),
        "query_mode": s.query_mode,
    }
pathlib.Path("tests/data/orats_live_probes").mkdir(parents=True, exist_ok=True)
pathlib.Path("tests/data/orats_live_probes/_manifest.json").write_text(
    json.dumps(out, indent=2, sort_keys=True)
)
```

Run via `.venv/bin/python -m scripts.audit.build_manifest` (or inline).

---

## Phase 2 — Live probe every endpoint

Probe SPY on one recent trading day for each of the 11 raw endpoints. Save
RAW JSON responses (pre-parser) to `tests/data/orats_live_probes/`.

### 2.1 Probe script — `scripts/audit/probe_orats_endpoints.py`

New file. One callable per endpoint. Uses the existing `OratsClient` from
`src/optionsr/signals/S_IV/client.py`. Reads the ORATS token from the same
secret source the live ingest uses (do NOT hardcode).

```python
"""ORATS endpoint probe — PR-LOCK-ORATS-AUDIT Phase 2.

Fetches one SPY day from every registered endpoint and saves the raw
pre-parser JSON to tests/data/orats_live_probes/{endpoint}_spy_{date}.json.

Run once. Output is checked into the repo as the live-probe baseline.
"""
from __future__ import annotations
import json, pathlib, sys
from optionsr.signals.S_IV.client import OratsClient
from optionsr.ingest.orats.schemas import _REGISTRY

PROBE_DATE = "2024-07-15"  # SPY, weekday, no expiry boundary
PROBE_TICKER = "SPY"
OUT_DIR = pathlib.Path("tests/data/orats_live_probes")

def probe_endpoint(client: OratsClient, source_key: str, schema) -> dict:
    """Fetch raw rows for one endpoint. Return {"rows": [...], "meta": {...}}."""
    # Use client's fetch path matching pullers.py — read the source there.
    # If a probe fails (auth, 404, plan limit), record the error in meta and
    # write a stub JSON with rows=[] + error string.
    ...

def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = OratsClient.from_env()
    failures = []
    for key, schema in _REGISTRY.items():
        if schema.endpoint == "derived":
            continue
        out_path = OUT_DIR / f"{key}_spy_{PROBE_DATE}.json"
        try:
            result = probe_endpoint(client, key, schema)
            out_path.write_text(json.dumps(result, indent=2, sort_keys=True))
        except Exception as e:
            failures.append((key, str(e)))
            out_path.write_text(json.dumps(
                {"rows": [], "error": str(e), "endpoint": schema.endpoint},
                indent=2
            ))
    if failures:
        print("PARTIAL: some endpoints failed:", file=sys.stderr)
        for k, e in failures:
            print(f"  {k}: {e}", file=sys.stderr)
    return 0  # non-fatal — audit memo will document gaps

if __name__ == "__main__":
    raise SystemExit(main())
```

Run:
```bash
.venv/bin/python scripts/audit/probe_orats_endpoints.py
ls -la tests/data/orats_live_probes/
```

### 2.2 If ORATS token / live access fails
**Do not block the PR.** Fall back to primary-source grep of `pullers.py`
(matching the method LOCK-019 schema resolution used in PR #72). The audit
memo §3 will be marked "GREP-AUDITED, live probe deferred" with a TODO to
re-run probes once token is available. The drift test still works against
the grep-derived schema.

If live probes succeed, document each endpoint's actual response shape and
flag any keys that the parser drops silently.

### 2.3 Probe output schema
Each `{endpoint}_spy_2024-07-15.json` must contain:
```json
{
  "endpoint": "hist/cores",
  "source_key": "cores",
  "ticker": "SPY",
  "trade_date": "2024-07-15",
  "rows": [ ... raw ORATS response rows, untouched ... ],
  "raw_field_names": ["tradeDate", "ticker", "iv30d", ...],
  "field_count": 47,
  "fetched_at": "2026-05-24T...",
  "error": null
}
```

`raw_field_names` is the sorted union of all keys across all rows. This is
the comparison surface against parser-mapped columns.

---

## Phase 3 — Diff probe vs parser

For each endpoint, compute three sets:

- **A** = `raw_field_names` from the live probe (or pullers grep fallback)
- **B** = keys the parser reads via `row.get(...)` in `_parse_<endpoint>`
- **C** = persisted parquet columns (keys of `dtype_map` in `_REGISTRY[source]`)

Then report:

- **Dropped fields:** `A − B` (ORATS emits, parser ignores). May be intentional
  or may be a gap.
- **Phantom reads:** `B − A` (parser reads, ORATS doesn't emit). These are
  bugs or stale references. `orFcst20d` was the LOCK-019 case.
- **Renames:** keys in `B` that map to a different name in `C` (e.g.
  `iv30d` raw → `atm_iv_30d` persisted in cores; `iv30d` raw → `iv_30d_smv`
  persisted in summaries — the same raw key forks based on endpoint).
- **Unit conversions:** percent vs decimal. Cores/HVS are percent → divided
  by 100 in parsers. Summaries / monies / strikes already decimal. Document
  per-endpoint.
- **Case discipline:** snake_case vs camelCase preserved. `dlt25Iv30d` is
  camelCase (PR-Q.4-fix); `atm_iv_30d` is snake_case. Document each anomaly.

Output: `tests/data/orats_audit_diff.md` — one section per endpoint, each
with a Dropped / Phantom / Renames / Units / Case subsection.

---

## Phase 4 — Reconcile against memo §LOCK-009..015

Memo Research_Memo_v2.0 Part 5 spec'd these LOCKs. For each one, list every
data field the memo references and confirm presence in the audit. Known
issues (carry forward from prior LOCKs):

| Memo § | Topic           | Memo-referenced fields                                  | Known status                                    |
|--------|-----------------|---------------------------------------------------------|-------------------------------------------------|
| §LOCK-009 | DISP sleeve  | top-30 single-name IVs (SPX dispersion)                 | Universe gap — Tier 3 hold. Audit confirms which fields, not whether hydration is done. |
| §LOCK-010 | S-SKEW       | `exErnDlt25Iv30d`, `exErnDlt75Iv30d` (hist-eod-summaries) | **Phantom in repo** — only `dlt25Iv30d` / `dlt75Iv30d` persisted. Document substitution. |
| §LOCK-011 | S-FLOW-PERSIST | `nip`, `c_dpx`, directional sweep flow                  | **Unknown** — not yet probed. Audit will reveal whether these are ORATS fields or Unusual Whales fields. |
| §LOCK-012 | visual demote | (governance LOCK, no data fields)                       | N/A                                             |
| §LOCK-013 | TS-VRP       | `atm_iv_30d`, `atm_iv_60d`, `iv_30d_smv`, `hv_30d`     | RESOLVED in PR #72. Audit confirms.            |
| §LOCK-014 | ≤5-feat cap  | (governance LOCK, no data fields)                       | N/A                                             |
| §LOCK-015 | promotion gate| (governance LOCK, no data fields)                       | N/A                                             |

For each non-N/A row, write a memo §4 entry in `optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md`
(see Phase 5) stating: (a) memo field, (b) repo persisted column or
"PHANTOM", (c) substitution if any, (d) confidence level, (e) follow-up
required.

**Critical:** for §LOCK-011 (S-FLOW-PERSIST), the audit MUST probe whether
the memo's `nip` / `c_dpx` flow fields come from ORATS or Unusual Whales.
Grep both ingest layers. If they're UW fields, that's a separate ingest
audit (out of scope for this PR but flagged). If they're nowhere, LOCK-021
will need its own Phase 1 — flag this in the audit memo so LOCK-021 prompt
is written accordingly.

---

## Phase 5 — Produce the schema bible

Create `tests/data/orats_schema.md` — the canonical source of truth. Format
(per endpoint section):

```markdown
## hist/cores

- **Source key:** `cores`
- **Endpoint:** `hist/cores`
- **Schema constant:** `_CORES` (src/optionsr/ingest/orats/schemas.py:94)
- **Parser:** `_parse_cores` (src/optionsr/ingest/orats/pullers.py:181)
- **Query mode:** per_day
- **Primary key:** `(trade_date, ticker)`
- **Units:** raw ORATS values are **percent-point**; parser divides by 100
  to produce decimal columns. Live probe value: `iv30d=10.84` →
  persisted `atm_iv_30d=0.1084`.

### Persisted columns

| Persisted column | Raw ORATS field | Unit (persisted) | PR vintage | Live-probe example (SPY 2024-07-15) | Notes |
|------------------|-----------------|------------------|------------|-------------------------------------|-------|
| `trade_date`     | `tradeDate`     | date             | initial    | `2024-07-15`                        |       |
| `ticker`         | `ticker`        | str              | initial    | `SPY`                               |       |
| `atm_iv_30d`     | `iv30d` (fallback `atmIvM1/M2`) | decimal | initial | `0.1084` | Constant-maturity interp from M1/M2 if `iv30d` absent. |
| `atm_iv_60d`     | `iv60d` (fallback `atmIvM2/M3`) | decimal | initial | `0.1156` |  |
| `atm_iv_90d`     | `iv90d` (fallback `atmIvM3/M4`) | decimal | initial | `0.1221` |  |
| `iv_pctile_1y`   | `ivPctile1y`    | decimal          | initial    | `0.62`                              |  |
| `skew_30d`       | `skew30d`       | decimal          | initial    | `-0.043`                            |  |

### Raw fields ORATS emits that the parser drops
List from Phase 3 `A − B`. Flag each as INTENTIONAL or GAP.

### Raw fields the parser reads that ORATS does not emit
List from Phase 3 `B − A`. These are bugs. (LOCK-019 fixed `orFcst20d`.)
```

Repeat for all 11 raw endpoints + 2 derived sources.

### 5.1 Cross-reference index
At the top of `orats_schema.md`, add a master index:
```markdown
## Persisted-column → endpoint index

| Persisted column | Endpoint    | Parser key |
|------------------|-------------|------------|
| `atm_iv_30d`     | hist/cores  | cores      |
| `iv_30d_smv`     | hist/summaries | summaries |
| `dlt25Iv30d`     | hist/summaries | summaries |
| ...              | ...         | ...        |
```

This is what every future LOCK indicator's `REQUIRED_COLUMNS` is checked
against by the drift test in Phase 6.

---

## Phase 6 — Universal drift test

Create `tests/test_orats_schema_drift.py`. Three test functions:

### 6.1 `test_schemas_py_matches_bible`
Parses `tests/data/orats_schema.md` (markdown tables) into a dict
`{endpoint: {persisted_column: row_dict}}`. Compares against
`_REGISTRY[source_key].dtype_map` for every registered source. Fails loudly
on any divergence — column added to `schemas.py` without bible update, or
column documented in bible without `schemas.py` backing.

### 6.2 `test_parser_reads_match_bible`
Greps each `_parse_<endpoint>` function for `row.get("<raw_field>")` calls.
Builds set `B` (parser-read raw keys) per endpoint. Compares against the
"Raw ORATS field" column in the bible. Fails if a parser reads a raw field
not documented in the bible (catches the next `orFcst20d`-style bug).

### 6.3 `test_live_probe_artifacts_present`
Asserts every non-derived endpoint in `_REGISTRY` has a corresponding
`tests/data/orats_live_probes/{key}_spy_*.json` file. Allows the JSON to
contain `"error"` (deferred probe) but the file must exist. This is the
"we did the audit" gate.

All three tests must run in `<5s` total (parse markdown + grep — no network,
no fixtures).

Run:
```bash
.venv/bin/python -m pytest tests/test_orats_schema_drift.py -v
```

### 6.4 Replace existing per-LOCK drift tests
Search for the existing drift tests:
```bash
grep -rln "orats_cores_schema\|orats_summaries_schema\|test_required_columns_match_persisted_schema" tests/
```

The LOCK-019 drift test (added in PR #72) checks `REQUIRED_COLUMNS` against
`tests/data/orats_cores_schema.txt`. Two paths:

- **Path A (recommended):** keep LOCK-019's drift test as-is. The universal
  test in 6.1/6.2/6.3 is additive — it asserts the bible, which is a
  superset of the LOCK-019 artifact. No removal.
- **Path B:** consolidate. Migrate LOCK-019's per-indicator drift test to
  read from `orats_schema.md` instead of `orats_cores_schema.txt`, then
  delete the latter.

Lead's choice — flag in PR body. Path A is lower-risk for this audit PR.

---

## Phase 7 — Audit memo

Create `optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md`. 9 sections:

```markdown
# ORATS_AUDIT_2026-05-24 — Canonical schema bible + drift gate

**Status:** Ratified
**Date:** 2026-05-24
**Source:** Charles directive 2026-05-24 — stop per-PR schema scramble.
**Branch:** lock-orats-audit-schema-bible

## §1 — Scope
Audit all 11 ORATS endpoints registered in `_REGISTRY`. Produce
canonical `tests/data/orats_schema.md`. Add universal drift test.
Pre-clear memo §LOCK-009..015 column references.

## §2 — Method
Live probe (if token available) OR primary-source grep of `pullers.py`.
Diff raw response keys vs parser-read keys vs persisted dtype_map keys.

## §3 — Endpoint coverage
[Table of 11 endpoints. For each: probed (yes/no), gaps found,
substitutions, follow-up needed.]

## §4 — Memo reconciliation (§LOCK-009..015)
[Per-LOCK rows from Phase 4 — memo field, repo persisted column,
substitution, confidence, follow-up.]

## §5 — Known phantom fields (memo says X, repo has Y)
- `orFcst20d` — RESOLVED PR #72 (LOCK-019). Repo uses `iv_30d_smv / hv_30d`.
- `exErnDlt25Iv30d` / `exErnDlt75Iv30d` — PHANTOM. Repo has `dlt25Iv30d` /
  `dlt75Iv30d` (no ex-earnings overlay). LOCK-020 to adopt non-overlay
  with earnings-mask deferred.
- [Add any new ones found in Phase 4.]

## §6 — Known dropped fields (ORATS emits, parser ignores)
[Per-endpoint list from Phase 3 `A − B`. Tag each INTENTIONAL or GAP.]

## §7 — Deferred follow-ups (separate LOCK PRs)
- LOCK-020 — adopt audit-confirmed columns for S-SKEW
- LOCK-021 — confirm `nip` / `c_dpx` source before drafting prompt
- (Any others surfaced by Phase 4.)

## §8 — Drift gate
`tests/test_orats_schema_drift.py` — three tests. Runs in CI.
Replaces ad-hoc per-LOCK drift tests going forward (LOCK-019's drift
test retained per Path A).

## §9 — Sign-off
Lock manifest entry: `ORATS_AUDIT_2026-05-24` — SHA256 pinned.
```

---

## Phase 8 — Lock manifest

Append a non-LOCK entry to `optionsr_logs/decisions/lock_manifest.txt`:
```
ORATS_AUDIT_2026-05-24.md   <sha256>   # Schema bible + drift gate
```

Verify:
```bash
cd optionsr_logs/decisions/
shasum -c lock_manifest.txt
```

---

## Phase 9 — Open PR (DO NOT MERGE)

```bash
git add -A
git status
git diff --staged --stat
.venv/bin/python -m pytest tests/test_orats_schema_drift.py -v
.venv/bin/python -m pytest tests/ -k "orats or schema or lock" -v
git commit -m "ORATS-AUDIT: canonical schema bible + universal drift gate

Audit all 11 ORATS endpoints registered in _REGISTRY. Produce
tests/data/orats_schema.md as the single source of truth: persisted
columns, raw ORATS fields, units, PR vintage, live-probe examples.

Live probes saved to tests/data/orats_live_probes/ (or grep-derived
fallback if token unavailable — flagged in audit memo §3).

Add tests/test_orats_schema_drift.py — three CI tests:
- schemas.py dtype_map matches bible
- parser row.get() reads match bible raw fields
- live probe artifacts present for every non-derived endpoint

Pre-clears memo §LOCK-010 (S-SKEW), §LOCK-011 (S-FLOW-PERSIST),
§LOCK-009 (DISP) column references. Phantom fields documented:
- orFcst20d (resolved PR #72)
- exErnDlt25/75Iv30d (LOCK-020 to adopt non-overlay)
- nip / c_dpx source TBD (LOCK-021 blocker if unresolved)

No business-logic changes to pullers.py / schemas.py / client.py.
Audit-recommended schema additions land as separate LOCK PRs.

Source: Charles directive 2026-05-24"

git push -u origin lock-orats-audit-schema-bible

gh pr create --title "ORATS-AUDIT: canonical schema bible + universal drift gate" --body "$(cat <<'BODY'
## Summary
One audit pass over all 11 ORATS endpoints to stop the per-LOCK schema
scramble. Produces \`tests/data/orats_schema.md\` as the single source of
truth and \`tests/test_orats_schema_drift.py\` as the CI gate that fails
when \`schemas.py\` and the bible diverge.

## Why now
LOCK-019 hit a phantom (\`orFcst20d\`) mid-PR; LOCK-020 pre-flight grep
found another (\`exErnDlt*\`). LOCK-021 hasn't probed \`nip\`/\`c_dpx\`.
Better to find all the gaps in one audit than discover them one-by-one
in three more PRs.

## Scope (in)
- Live-probe (or grep-audit fallback) every non-derived endpoint
- Build canonical schema bible
- Add universal drift test
- Reconcile memo §LOCK-009..015 column references
- Document every phantom and dropped field

## Scope (out)
- No business-logic changes to pullers.py / schemas.py / client.py
- No new indicators
- Audit-recommended schema additions land as SEPARATE LOCK PRs

## Findings to date (pre-PR)
- \`orFcst20d\` — phantom, RESOLVED PR #72 (LOCK-019)
- \`exErnDlt25/75Iv30d\` — phantom, repo has non-overlay; LOCK-020 to adopt substitution
- \`nip\` / \`c_dpx\` — source unconfirmed; audit Phase 4 resolves

## Unlocks
- LOCK-020 (S-SKEW) — audit-confirmed columns, no Phase 1 reconciliation
- LOCK-021 (S-FLOW-PERSIST) — \`nip\`/\`c_dpx\` source resolved
- LOCK-022 (DISP) — universe scope clarified vs available data
- Strategy 005 un-hold — dependency list final after LOCK-020/021/022

## Tests
- 3/3 universal drift tests green
- All existing LOCK / manifest / indicator tests green
- Live-probe JSON files committed (or stubs with \`error\` field if token deferred)

## Standing rules
- No \`Co-Authored-By: Claude\` trailer
- Pre-existing formatter drift untouched
- No \`pullers.py\` / \`schemas.py\` business-logic changes (audit-only)
BODY
)"
```

**STOP HERE.** Do NOT merge. Wait for Charles's explicit "approved" /
"merge it" before merging.

---

## Notes for Lead executing this prompt

- **Live probe optional, not required.** If ORATS token is not available
  in the Claude Code shell (likely — sandbox blocks `~/.aws/`), do the
  grep-audit fallback and mark each endpoint "GREP-AUDITED" in the audit
  memo. Charles can re-run live probes in the real Terminal post-merge.
- **No surprises mid-PR.** If Phase 4 surfaces a memo field whose source
  is genuinely ambiguous (e.g. `nip` could be ORATS or UW), STOP and
  document the ambiguity in the audit memo's §7 Deferred follow-ups
  section. Do NOT guess and do NOT chase the answer in this PR.
- **Bible is markdown, not YAML/JSON.** Markdown tables are grep-friendly,
  diff-friendly, and human-readable in PRs. The drift test parses tables
  with a small regex helper — keep it under 100 lines.
- **Total PR size estimate:** ~12 new files (1 audit memo, 1 schema bible,
  1 drift test, 1 probe script, ~11 probe JSONs, 1 diff doc, 1 manifest
  update). No source-tree changes.
- **Time budget:** Phase 1-2 ≈ 30 min, Phase 3-4 ≈ 45 min, Phase 5-6 ≈
  45 min, Phase 7-9 ≈ 30 min. Target ~2.5 hours total.
