# PR-LOCK-019-RESOLUTION — Schema Gate Resolution + Memo Spec Correction

**Branch:** `lock-019-schema-resolution`
**Source:** LOCK-019.md §3 (open Q1/Q2) + repo grep evidence (this session)
**Type:** Docs + indicator contract fix (no new LOCK; updates LOCK-019.md in place)

## Standing rules
- NO `Co-Authored-By: Claude` trailer; NO `🤖 Generated with Claude Code`
- Leave ~50-file pre-existing formatter drift alone
- Use `.venv/bin/python` for all Python; use `gh pr create`, not the MCP
- Do NOT merge — open PR only, wait for explicit approval

## Background — what we proved by grep

Phase 1 schema gate on LOCK-019 was flagged INCONCLUSIVE because the agent shell had no AWS creds. Resolved by reading the **ingest source** (primary truth — schema is whatever the parser writes):

### Q1: Does `orFcst20d` exist in the OptionsRR ORATS pipeline?
**No.** Zero hits in `src/`, `scripts/`, `config/` outside `ts_vrp.py` itself.
- `_SUMMARIES` schema (`src/optionsr/ingest/orats/schemas.py:200`): `iv_30d_smv`, `iv_60d_smv`, `iv_90d_smv`, `dlt25Iv30d`, `dlt75Iv30d` — no forecast fields.
- `_parse_summaries` (`src/optionsr/ingest/orats/pullers.py:385`): same set.
- The only forecast endpoint is `/hist/monies/forecast` (`_parse_monies_forecast`, line 345) which emits `iv_forecast` (wide → long melt), **not** `orFcst20d`.
- `/hist/hvs` parser emits the `orHv*` family — **realized** HV, not forecasted: `orHv5d`, `orHv10d`, `orHv20d`, `orHv30d`, `orHv60d`, `orHv90d` (probe values confirmed percent-point units, normalized to decimal as `hv_5d`..`hv_90d`).

### Q2: Is `atmIv60d` an explicit column?
**Neither. The indicator's column names don't match the persisted parquet schema.** The cores parser maps:
- raw `iv30d` → persisted `atm_iv_30d` (decimal, snake_case, with `atmIvM1` fallback)
- raw `iv60d` → persisted `atm_iv_60d` (decimal, snake_case, with `atmIvM2` fallback)
- raw `iv90d` → persisted `atm_iv_90d`

Summaries parser maps:
- raw `iv30d` → persisted `iv_30d_smv` (already decimal, no normalization)
- raw `iv60d` → persisted `iv_60d_smv`
- raw `iv90d` → persisted `iv_90d_smv`

So **no parquet anywhere in the system has columns named `atmIv30d`, `atmIv60d`, `iv30d`, or `orFcst20d`**. The indicator code we shipped in LOCK-019 will never bind against real data without an adapter.

### Memo §LOCK-013 spec correction (medium-risk)
The memo's "VRP-adjusted z-score = iv30d / orFcst20d" appears to be a **typo/misread**. The canonical VRP construction in this repo (`src/optionsr/signals/S_IV/f5c.py`, ratified by §12 row f5c with Appendix E citation) is:

```
vrp_30d = iv30d - orHv30d
```

That is: forward-looking implied (30d) minus realized HV (30d, ORATS open-to-open close-to-close). Bollerslev/AFML canonical. **`orFcst20d` is not an ORATS field.** The memo most likely meant `iv30d / orHv30d` (or `iv_30d_smv / hv_30d` in normalized form).

---

## Plan

Three changes, one PR:

### Change 1: Update `LOCK-019.md` §3 from INCONCLUSIVE → RESOLVED
Section header: "Phase 1 schema gate — RESOLVED via repo grep (2026-05-24)"
Document:
- Verdict per ratio: `ts_vrp_ratio` = **Case A** (data exists under different column name; needs adapter). `vrp_adj_zscore` = **Case C-spec** (memo field `orFcst20d` does not exist; spec correction below).
- Memo §LOCK-013 correction logged: denominator should be `orHv30d` (realized HV), not `orFcst20d` (does not exist). Sign convention preserved (positive ratio = vol-seller's regime).
- Reference the grep evidence trail: `_SUMMARIES`, `_CORES`, `_parse_summaries`, `_parse_cores`, and `f5c.py` Appendix E mapping.
- Reaffirm citation: Simon-Campasano (2014) for `ts_vrp_ratio`; Bollerslev/AFML §18 (existing f5c) for `vrp_adj_zscore`.

### Change 2: Update `tests/data/orats_cores_schema.txt`
Replace the INCONCLUSIVE artifact with the resolved schema map:
```
=== Cores parquet (normalized schema) ===
trade_date, ticker, atm_iv_30d, atm_iv_60d, atm_iv_90d, iv_pctile_1y, skew_30d
Source: src/optionsr/ingest/orats/schemas.py:_CORES

=== Summaries parquet (normalized schema) ===
trade_date, ticker, iv_30d_smv, iv_60d_smv, iv_90d_smv, dlt25Iv30d, dlt75Iv30d
Source: src/optionsr/ingest/orats/schemas.py:_SUMMARIES

=== HVS parquet ===
trade_date, ticker, hv_5d, hv_10d, hv_20d, hv_30d, hv_60d, hv_90d
Source: src/optionsr/ingest/orats/schemas.py:_HVS
Raw ORATS names: orHv5d..orHv90d (normalized: pct → decimal, snake_case)

=== Field NOT present anywhere ===
orFcst20d — does not exist in any ORATS endpoint this repo touches.
Memo §LOCK-013 spec correction: use orHv30d (realized) as denominator.
```

### Change 3: Update `src/optionsr/indicators/ts_vrp.py` — column-name adapter + spec correction

The indicator class currently expects 4 raw camelCase columns. Update its contract to:
- Accept **normalized snake_case** column names that match the persisted parquets.
- Replace `orFcst20d` with `hv_30d` (the persisted name for `orHv30d`).
- Keep the math identical; only column names change.

New required columns:
```python
required = {"atm_iv_30d", "atm_iv_60d", "iv_30d_smv", "hv_30d"}
```

New computation:
```python
ts_vrp_ratio = df["atm_iv_30d"] / df["atm_iv_60d"]   # was atmIv30d / atmIv60d
vrp_adj_zscore = z(df["iv_30d_smv"] / df["hv_30d"])  # was iv30d / orFcst20d
```

Update the module docstring to cite the memo correction explicitly:
```
Memo §LOCK-013 wrote the denominator as `orFcst20d`, but that field does
not exist in any ORATS endpoint. The canonical VRP construction in this
repo (f5c.py, ratified under §12 row f5c) pairs forward-looking implied
with realized HV: iv30d - orHv30d. We use the ratio form (iv_30d_smv /
hv_30d) consistent with the memo's z-score intent. See LOCK-019.md §3
for the full grep-evidence trail and the spec correction.
```

Update the docstring's "Raw ORATS names" cross-reference table.

### Change 4: Update tests `tests/indicators/test_ts_vrp.py`
- Rename all column references in fixtures: `atmIv30d` → `atm_iv_30d`, `atmIv60d` → `atm_iv_60d`, `iv30d` → `iv_30d_smv`, `orFcst20d` → `hv_30d`.
- The math expectations stay identical (it's just a rename); all 15 tests should still pass.
- Add ONE new test: `test_required_columns_match_persisted_schema` — loads the schema artifact `tests/data/orats_cores_schema.txt` and asserts every column in `TSVRPIndicator.REQUIRED_COLUMNS` is mentioned in the artifact. Cheap drift detection.

### Change 5: Update `lock_manifest.txt`
LOCK-019.md was modified, so its sha256 changes. Recompute and replace the existing entry in place (do NOT add a new line). Verify all 20 entries pass `shasum -c`.

### Change 6: Append PROGRESS.md + MASTER_LOG.md stubs
Same closeout pattern as the prior 4 PRs.

---

## Execute

```bash
git checkout main && git pull --ff-only
git checkout -b lock-019-schema-resolution
```

Then edit the 4 source files + 2 docs files + manifest. Run:
```bash
.venv/bin/python -m pytest tests/indicators/test_ts_vrp.py -v
.venv/bin/python -m pytest tests/indicators/ -v   # full suite still passes
cd optionsr_logs/decisions && shasum -a 256 -c ../lock_manifest.txt && cd ../..
```

Commit:
```bash
git add src/optionsr/indicators/ts_vrp.py \
        tests/indicators/test_ts_vrp.py \
        tests/data/orats_cores_schema.txt \
        optionsr_logs/decisions/LOCK-019.md \
        lock_manifest.txt \
        PROGRESS.md optionsr_logs/MASTER_LOG.md

git commit -m "LOCK-019 resolution: Q1/Q2 schema gate + memo §LOCK-013 column-name correction

Phase 1 schema gate (flagged INCONCLUSIVE at LOCK-019 ship) resolved via
ingest-source grep:

Q1: orFcst20d does not exist in any ORATS endpoint this repo touches.
    Memo §LOCK-013 spec correction: use orHv30d (realized HV) — canonical
    VRP denominator per f5c.py / Appendix E. Repo persists as hv_30d.

Q2: atmIv30d/atmIv60d/iv30d are persisted in normalized snake_case:
    atm_iv_30d, atm_iv_60d (cores), iv_30d_smv (summaries). Adapter
    contract aligned.

Indicator math unchanged; only column-name contract updated to bind
against persisted parquet schema. All 15 LOCK-019 tests pass after
rename; added 1 drift-detection test.

LOCK-019.md §3 backfilled INCONCLUSIVE → RESOLVED.
tests/data/orats_cores_schema.txt rewritten with persisted schema map.
lock_manifest.txt re-pinned (LOCK-019.md sha256 updated in place)."

git push -u origin lock-019-schema-resolution

gh pr create \
  --title "LOCK-019 resolution: schema gate + memo §LOCK-013 column-name correction" \
  --body "$(cat <<'EOF'
Resolves the INCONCLUSIVE schema gate flagged in LOCK-019.md §3 at ship
time. Phase 1 was unable to probe S3 cores parquets (no AWS creds in
agent shell); resolved instead via primary-source grep of ingest code.

## Findings

**Q1: orFcst20d does not exist in this repo's ORATS pipeline.**
- Zero hits in src/, scripts/, config/ outside ts_vrp.py
- _SUMMARIES schema: iv_30d_smv, iv_60d_smv, iv_90d_smv, dlt25Iv30d, dlt75Iv30d
- /hist/hvs emits orHv5d..orHv90d (realized; normalized to hv_5d..hv_90d)
- /hist/monies/forecast emits iv_forecast (different field, different shape)

**Q2: atmIv30d/atmIv60d/iv30d are persisted under different column names.**
- Cores: raw iv30d/iv60d → persisted atm_iv_30d/atm_iv_60d (decimal, snake_case)
- Summaries: raw iv30d → persisted iv_30d_smv (decimal, already)

## Memo §LOCK-013 spec correction (medium risk)

The memo's denominator \`orFcst20d\` is most likely a typo/misread. The
canonical VRP construction in this repo (\`f5c.py\`, ratified under §12 row
f5c with Appendix E citation) pairs forward implied with realized HV:
\`iv30d - orHv30d\`. We adopt the ratio form (\`iv_30d_smv / hv_30d\`)
consistent with the memo's z-score intent. Sign convention preserved
(positive ratio = vol-seller's regime).

## Changes

- LOCK-019.md §3: INCONCLUSIVE → RESOLVED with grep-evidence trail
- ts_vrp.py: required columns renamed to match persisted parquet schema
- test_ts_vrp.py: fixtures renamed (math unchanged); +1 drift test
- tests/data/orats_cores_schema.txt: rewritten with resolved schema map
- lock_manifest.txt: LOCK-019.md sha256 re-pinned in place

## Verification

- 16/16 tests pass (15 renamed + 1 new drift test)
- Full indicators suite green
- 20/20 manifest entries verify
- No Claude trailers; pre-existing formatter drift untouched

## Downstream impact

Strategy 005 un-hold (memo §4) and LOCK-020 (S-SKEW) can now bind
\`ts_vrp_ratio\` / \`vrp_adj_zscore\` against the real persisted column
names without an adapter layer.
EOF
)"
```

Do NOT merge. Wait for explicit approval.

---

## Done criteria
- [ ] LOCK-019.md §3 backfilled (INCONCLUSIVE → RESOLVED)
- [ ] `tests/data/orats_cores_schema.txt` rewritten with persisted schema
- [ ] `ts_vrp.py` columns renamed to persisted snake_case; spec-correction note added
- [ ] `test_ts_vrp.py` fixtures renamed; 1 new drift test; all pass
- [ ] `lock_manifest.txt` LOCK-019.md sha256 updated **in place** (not appended)
- [ ] PROGRESS.md + MASTER_LOG.md closeout stubs
- [ ] PR opened, 9/9 CI green, NOT merged
- [ ] No Claude trailers
