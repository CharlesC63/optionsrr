# PR-Charter-2: Bucket B Tier-1 etch (Strategies 005–013)

**Branch:** `feat/strategy-charter-2-bucket-b-t1`
**Campaign:** Strategy Charter etching (2 of 4)
**Depends on:** PR-Charter-1 (`feat/strategy-charter-1-bucket-a-lock023`) merged first.
**Purpose:** Etch all 9 Bucket B Tier-1 triple-stack strategies into the charter under LOCK-023.

---

## Standing rules (verbatim)

- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR.
- Leave the ~50-file pre-existing formatter drift alone.
- ORATS for options; NEVER Polygon/ThetaData.
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- No emojis unless user asks.
- `.claude/hooks/ship-rule-check.sh` blocks word starting with "promo" (8 letters). Write "advancement gate" or "LOCK-018 gate" in commits/PR body.
- `.claude/hooks/charter-immutable.sh` requires `LOCK-023 charter amendment per decision record` for charter modifications — INCLUDE this string in the etch commit message.
- Open as draft PR; DO NOT merge until user approval.

---

## Objective

Etch all 9 Bucket B Tier-1 strategies (triple-stack confluence) into `feature_registry/strategy_charter/` and hash-pin in `lock_manifest.txt`.

This PR also **migrates Strategy 005** from `feature_cards/strategy_005_vrp_ic_index.yaml` to `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`. The card-system stays in place for any in-flight builds (e.g. PR: Vol-Sell Extractors / AFML Run); the charter is the new canonical home.

---

## Deliverables

### 1. Copy 9 YAMLs from sandbox

Copy the following from `/home/user/workspace/charter_drafts/` to `feature_registry/strategy_charter/`:

```
strategy_005_vrp_ic_index.yaml          # Vol-Sell (matches existing card; reconcile differences)
strategy_006_a_callspread_fire.yaml
strategy_007_a2_putspread_fire.yaml
strategy_008_b1_dipbuy_dp.yaml
strategy_009_0dte_gexdir_fire.yaml
strategy_010_0dte_pc_gexpos.yaml
strategy_011_i39_orb_gex.yaml
strategy_012_ts_vrp_calendar.yaml
strategy_013_i78_gamm_pin_ifly.yaml
```

Plus: `bucket_B_T1_summary.md`.

### 2. Strategy 005 reconciliation

`feature_cards/strategy_005_vrp_ic_index.yaml` already exists and is pinned (LOCK-016).
The new `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` is the canonical version going forward.

Reconciliation rules:
- **The charter version supersedes the card version.** If they differ in any field, the charter is the source of truth.
- **Do NOT delete the card file.** PR: Vol-Sell Extractors and PR: Vol-Sell AFML Run reference the card path. Keep it in place; treat it as the "operational" copy.
- **Add a header comment** to `feature_cards/strategy_005_vrp_ic_index.yaml`:
  ```
  # NOTE: This card is the operational copy. The canonical charter is at
  # feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml (LOCK-023).
  # Any divergence: the charter wins.
  ```
- In a follow-up PR (NOT this one), the build pipeline will read from the charter instead. For now, both exist.

If the YAML draft and the existing card differ in non-trivial ways, write a brief reconciliation note in `optionsr_logs/decisions/LOCK-023_amendment_001_strategy_005_card_reconciliation.md` documenting which version was kept and why.

### 3. lock_manifest.txt hash-pins

```bash
for f in feature_registry/strategy_charter/strategy_00{5,6,7,8,9}_*.yaml \
         feature_registry/strategy_charter/strategy_01{0,1,2,3}_*.yaml \
         feature_registry/strategy_charter/bucket_B_T1_summary.md; do
    shasum -a 256 "$f" >> lock_manifest.txt
done
```

Verify with `shasum -c lock_manifest.txt`.

### 4. PROGRESS.md update

Update the "Strategy Charter campaign" section:

```
## Strategy Charter campaign (etching all 30 strategies)

- [x] PR-Charter-1: Bucket A (001-004) + LOCK-023 + drift gate
- [x] PR-Charter-2 (this PR): Bucket B Tier-1 (005-013)
- [ ] PR-Charter-3: Bucket B Tier-2 + Bucket C (014-024)
- [ ] PR-Charter-4: Bucket D + Bucket E (025-030)
```

---

## Acceptance criteria

1. 9 new YAMLs + 1 summary file in `feature_registry/strategy_charter/`.
2. `lock_manifest.txt` has 10 new entries — verify with `shasum -c lock_manifest.txt`.
3. `tests/test_strategy_charter_drift.py` runs green (now parameterized over 13 YAMLs: 4 from PR-Charter-1 + 9 from this PR).
4. `feature_cards/strategy_005_vrp_ic_index.yaml` has the header comment pointing to the charter.
5. Full `pytest tests/ -v` green.
6. `PROGRESS.md` updated.
7. PR description includes the campaign progress block (2 of 4).
8. Each commit message that modifies `feature_registry/strategy_charter/*` files contains: `LOCK-023 charter amendment per decision record`
9. No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.
10. Draft PR; do NOT merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR-Charter-1 is merged.
2. Branch `feat/strategy-charter-2-bucket-b-t1`.
3. `pc pull` the 9 YAMLs + summary from sandbox to Mac, OR write them directly from the source in the sandbox via `cat /home/user/workspace/charter_drafts/strategy_005_*.yaml`.
4. Commit (with the LOCK-023 tagline):
   - `LOCK-023 charter amendment per decision record — etch Bucket B Tier-1 (005-013)`
5. Reconcile Strategy 005:
   - Diff `feature_cards/strategy_005_vrp_ic_index.yaml` vs the new charter version.
   - Add header comment to the card file.
   - If there are non-trivial differences, write the reconciliation decision record.
6. Commit: `LOCK-023 strategy 005 card → charter reconciliation`
7. Append hash-pins to `lock_manifest.txt`.
8. Commit: `LOCK-023 hash-pin Bucket B Tier-1 charter YAMLs`
9. Run full pytest. Fix any issues.
10. Update `PROGRESS.md`. Commit: `LOCK-023 PROGRESS.md — Strategy Charter 2/4`
11. Push branch.
12. `gh pr create --draft --title "PR-Charter-2: Bucket B Tier-1 etch (005-013)"`
13. CI must pass.
14. Report back: PR URL, CI status, manifest verification output, reconciliation summary for Strategy 005.
15. STOP. Await approval.

---

## Verification checklist

```bash
ls feature_registry/strategy_charter/strategy_0{05..13}_*.yaml | wc -l   # should be 9
shasum -c lock_manifest.txt
pytest tests/test_strategy_charter_drift.py -v
pytest tests/ -v

git log feat/strategy-charter-2-bucket-b-t1 --pretty=format:'%B' | grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK"
```

---

## DO NOT

- Do NOT edit the contents of the YAML drafts — they are memo-compliant. Etch as-is.
- Do NOT delete `feature_cards/strategy_005_vrp_ic_index.yaml` — only add the header comment.
- Do NOT modify LOCK-023 itself or any other LOCK contract.
- Do NOT modify `tests/test_strategy_charter_drift.py` — it is parameterized and will auto-discover new YAMLs.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do NOT merge. Await approval.
