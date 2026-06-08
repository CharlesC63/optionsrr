# PR-Charter-3: Bucket B Tier-2 + Bucket C etch (Strategies 014–024)

**Branch:** `feat/strategy-charter-3-bucket-b-t2-c`
**Campaign:** Strategy Charter etching (3 of 4)
**Depends on:** PR-Charter-2 (`feat/strategy-charter-2-bucket-b-t1`) merged first.
**Purpose:** Etch Bucket B Tier-2 (014–015) and all 9 Bucket C double-stack strategies (016–024) into the charter under LOCK-023.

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

Etch all 11 Bucket B Tier-2 + Bucket C strategies into `feature_registry/strategy_charter/` and hash-pin in `lock_manifest.txt`.

Bucket B Tier-2 (2 strategies, triple-stack but lower confluence): 014–015.
Bucket C (9 strategies, double-stack): 016–024.

Two strategies are flagged Tier-3 research (deferred live consideration): **022 Vanna-Squeeze** and **024 Index-Rebalance**. They still etch, but `tier: 3` and `notes:` reflect research-only status.

Six strategies depend on Unusual Whales infrastructure not yet on main: **017, 018, 022**. The YAMLs already flag this in `notes:` — no code blockers in this etch PR (the charter is a specification, not an implementation).

---

## Deliverables

### 1. Copy 11 YAMLs from sandbox

Copy the following from `/home/user/workspace/charter_drafts/` to `feature_registry/strategy_charter/`:

```
strategy_014_a_flowpersist_5d.yaml
strategy_015_ern_calendar_crush.yaml
strategy_016_qb_obextreme_fade.yaml
strategy_017_mr_skewrevert.yaml
strategy_018_dp_block_b1.yaml
strategy_019_a195_sweep_dir.yaml
strategy_020_ern_postdrift.yaml
strategy_021_fomc_predrift.yaml
strategy_022_mr_vannasqueeze.yaml
strategy_023_m_breadthdiv.yaml
strategy_024_rebal_drift.yaml
```

Plus: `bucket_B_T2_C_summary.md`.

### 2. lock_manifest.txt hash-pins

```bash
for f in feature_registry/strategy_charter/strategy_0{14..24}_*.yaml \
         feature_registry/strategy_charter/bucket_B_T2_C_summary.md; do
    shasum -a 256 "$f" >> lock_manifest.txt
done
```

Verify with `shasum -c lock_manifest.txt`.

### 3. PROGRESS.md update

```
## Strategy Charter campaign (etching all 30 strategies)

- [x] PR-Charter-1: Bucket A (001-004) + LOCK-023 + drift gate
- [x] PR-Charter-2: Bucket B Tier-1 (005-013)
- [x] PR-Charter-3 (this PR): Bucket B Tier-2 + Bucket C (014-024)
- [ ] PR-Charter-4: Bucket D + Bucket E (025-030)
```

---

## Acceptance criteria

1. 11 new YAMLs + 1 summary file in `feature_registry/strategy_charter/`.
2. `lock_manifest.txt` has 12 new entries — verify with `shasum -c lock_manifest.txt`.
3. `tests/test_strategy_charter_drift.py` runs green (now parameterized over 24 YAMLs).
4. Full `pytest tests/ -v` green.
5. `PROGRESS.md` updated.
6. PR description includes the campaign progress block (3 of 4).
7. PR description notes:
   - **Tier-3 research strategies (deferred live consideration):** 022 Vanna-Squeeze, 024 Index-Rebalance
   - **UW-dependent strategies (blocked on UW infra not on main):** 017 MR-SkewRevert, 018 DP-Block-B1, 022 Vanna-Squeeze
8. Each commit message that modifies `feature_registry/strategy_charter/*` files contains: `LOCK-023 charter amendment per decision record`
9. No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.
10. Draft PR; do NOT merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR-Charter-2 is merged.
2. Branch `feat/strategy-charter-3-bucket-b-t2-c`.
3. `pc pull` the 11 YAMLs + summary from `/home/user/workspace/charter_drafts/` to Mac.
4. Commit: `LOCK-023 charter amendment per decision record — etch Bucket B Tier-2 + Bucket C (014-024)`
5. Append hash-pins to `lock_manifest.txt`.
6. Commit: `LOCK-023 hash-pin Bucket B Tier-2 + Bucket C charter YAMLs`
7. Run full pytest. Fix any issues.
8. Update `PROGRESS.md`. Commit: `LOCK-023 PROGRESS.md — Strategy Charter 3/4`
9. Push branch.
10. `gh pr create --draft --title "PR-Charter-3: Bucket B Tier-2 + Bucket C etch (014-024)"`
11. CI must pass.
12. Report back: PR URL, CI status, manifest verification output.
13. STOP. Await approval.

---

## Verification checklist

```bash
ls feature_registry/strategy_charter/strategy_0{14..24}_*.yaml | wc -l   # should be 11
shasum -c lock_manifest.txt
pytest tests/test_strategy_charter_drift.py -v
pytest tests/ -v

git log feat/strategy-charter-3-bucket-b-t2-c --pretty=format:'%B' | grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK"
```

---

## DO NOT

- Do NOT edit the YAML contents — etch as-is.
- Do NOT attempt to implement UW-dependent strategies (017, 018, 022) — they are spec-only etches.
- Do NOT modify any LOCK contract.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do NOT merge. Await approval.
