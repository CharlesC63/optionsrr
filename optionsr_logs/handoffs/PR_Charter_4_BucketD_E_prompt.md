# PR-Charter-4: Bucket D + Bucket E etch (Strategies 025–030) — campaign closeout

**Branch:** `feat/strategy-charter-4-bucket-d-e`
**Campaign:** Strategy Charter etching (4 of 4) — CLOSEOUT
**Depends on:** PR-Charter-3 (`feat/strategy-charter-3-bucket-b-t2-c`) merged first.
**Purpose:** Etch all 3 Bucket D single-layer benchmarks (025–027) and all 3 Bucket E macro overlays (028–030). After this PR merges, all 30 strategies are etched under LOCK-023.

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

Etch the final 6 strategies into the charter, closing out the Strategy Charter campaign.

**Bucket D — Single-layer benchmarks (025–027):**
- Never go live (`maximum_promotion: current_paper`, `benchmark_only: true`).
- Used as ablation baselines — what does a pure L1 / pure L2 / pure L3 strategy do?
- Sub-LOCK-018 metrics are expected and acceptable. The YAMLs note this in `gate_notes:`.

**Bucket E — Macro overlays (028–030):**
- Path-IC exempt (`path_ic_exempt: true`) — assessed at portfolio/sleeve level, not standalone.
- Require LOCK-006 (Regime Agent) validation.
- Bucket E `maximum_promotion: current_live` is permitted because they are governance/risk-management overlays, not alpha strategies (except 030 which is alpha-bearing).

---

## Deliverables

### 1. Copy 6 YAMLs from sandbox

Copy the following from `/home/user/workspace/charter_drafts/` to `feature_registry/strategy_charter/`:

```
strategy_025_l1_momentum_baseline.yaml
strategy_026_l2_vrp_baseline.yaml
strategy_027_l3_flow_baseline.yaml
strategy_028_m_tailhedge_vix.yaml
strategy_029_m_regimepause_d.yaml
strategy_030_m_congress_sectorrotate.yaml
```

Plus: `bucket_D_E_summary.md`.

### 2. lock_manifest.txt hash-pins

```bash
for f in feature_registry/strategy_charter/strategy_02{5,6,7,8,9}_*.yaml \
         feature_registry/strategy_charter/strategy_030_*.yaml \
         feature_registry/strategy_charter/bucket_D_E_summary.md; do
    shasum -a 256 "$f" >> lock_manifest.txt
done
```

Verify with `shasum -c lock_manifest.txt`.

### 3. Charter closeout decision record

Create `optionsr_logs/decisions/LOCK-023_closeout_all_30_strategies_etched.md`:

```markdown
# LOCK-023 Closeout — All 30 strategies etched

**Date:** <today YYYY-MM-DD>
**Campaign:** Strategy Charter etching (PR-Charter-1 through 4)

## What

All 30 OptionsRR strategies are now etched under LOCK-023 in
`feature_registry/strategy_charter/` and hash-pinned in `lock_manifest.txt`.

## Roster (final)

### Bucket A — Four-Stack (4 strategies, Tier 1)
- 001 B3-CapRev-4Stack
- 002 SM-Congress-4Stack
- 003 OPEX-Pin-4Stack
- 004 DISP-ShortCorr-4Stack

### Bucket B Tier-1 — Triple-Stack (9 strategies, Tier 1)
- 005 VRP-IC-Index (Vol-Sell)
- 006 A-CallSpread-Fire
- 007 A2-PutSpread-Fire
- 008 B1-DipBuy-DP
- 009 0DTE-GexDir-FIRE
- 010 0DTE-PC-GexPos
- 011 I39-ORB-GEX
- 012 TS-VRP-Calendar
- 013 I78-GammPin-IFly

### Bucket B Tier-2 — Triple-Stack (2 strategies, Tier 2)
- 014 A-FlowPersist-5D
- 015 ERN-Calendar-Crush

### Bucket C — Double-Stack (9 strategies, Tier 2 or 3)
- 016 QB-OBExtreme-Fade
- 017 MR-SkewRevert (UW-blocked)
- 018 DP-Block-B1 (UW-blocked)
- 019 A195-Sweep-Dir
- 020 Post-Earnings-Drift
- 021 FOMC-PreDrift
- 022 Vanna-Squeeze (Tier 3, UW-blocked, research only)
- 023 Sector-Breadth-Div
- 024 Index-Rebalance (Tier 3, research only)

### Bucket D — Single-Layer Benchmarks (3 strategies, never-live)
- 025 Pure-L1
- 026 Pure-L2
- 027 Pure-L3

### Bucket E — Macro Overlays (3 strategies, path-IC exempt)
- 028 Tail-Hedge
- 029 VRP-Pause
- 030 Congress-Meta-Overlay

## Counts

| Bucket | Count | Confluence | LOCK-018 standard? |
|--------|-------|------------|--------------------|
| A | 4 | Four-stack | yes |
| B T1 | 9 | Triple-stack | yes |
| B T2 | 2 | Triple-stack | yes |
| C | 9 | Double-stack | yes |
| D | 3 | Single-layer | lightweight ablation gate (separate) |
| E | 3 | Overlay | path-IC exempt, sleeve-level only |
| **Total** | **30** | | |

## Next steps post-etch

The charter is now the canonical specification. Future work:
1. **PR: Vol-Sell AFML Run** — first real LOCK-018 verdict against Strategy 005.
2. Per-strategy build PRs (analogous to PR: Vol-Sell Extractors / AFML Run) for the remaining 29.
3. Build-pipeline migration — switch from `feature_cards/` to `feature_registry/strategy_charter/` as the data source.

## Amendment procedure (cumulative)

See LOCK-023 root document at
`optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md`.
```

### 4. PROGRESS.md update

```
## Strategy Charter campaign (etching all 30 strategies) — COMPLETE

- [x] PR-Charter-1: Bucket A (001-004) + LOCK-023 + drift gate
- [x] PR-Charter-2: Bucket B Tier-1 (005-013)
- [x] PR-Charter-3: Bucket B Tier-2 + Bucket C (014-024)
- [x] PR-Charter-4 (this PR): Bucket D + Bucket E (025-030) — CLOSEOUT

All 30 strategies are now etched under LOCK-023.
See closeout decision record:
`optionsr_logs/decisions/LOCK-023_closeout_all_30_strategies_etched.md`
```

---

## Acceptance criteria

1. 6 new YAMLs + 1 summary file in `feature_registry/strategy_charter/`.
2. `lock_manifest.txt` has 8 new entries (6 YAMLs + 1 summary + 1 closeout decision record) — verify with `shasum -c lock_manifest.txt`.
3. `tests/test_strategy_charter_drift.py` runs green — now parameterized over **all 30 charter YAMLs**.
4. Total charter YAML count = 30 (verify: `ls feature_registry/strategy_charter/strategy_*.yaml | wc -l`).
5. `optionsr_logs/decisions/LOCK-023_closeout_all_30_strategies_etched.md` exists.
6. Full `pytest tests/ -v` green.
7. `PROGRESS.md` updated to "COMPLETE".
8. PR description includes the closeout banner:
   ```
   Strategy Charter campaign:  4 of 4 — CLOSEOUT
     ✅ PR-Charter-1   Bucket A + LOCK-023 + drift gate
     ✅ PR-Charter-2   Bucket B Tier-1 (005-013)
     ✅ PR-Charter-3   Bucket B Tier-2 + Bucket C (014-024)
     ✅ PR-Charter-4   Bucket D + Bucket E (025-030) ← this PR

   All 30 strategies etched under LOCK-023.
   ```
9. Each commit message that modifies `feature_registry/strategy_charter/*` files contains: `LOCK-023 charter amendment per decision record`
10. No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.
11. Draft PR; do NOT merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR-Charter-3 is merged.
2. Branch `feat/strategy-charter-4-bucket-d-e`.
3. `pc pull` the 6 YAMLs + summary from sandbox to Mac.
4. Commit: `LOCK-023 charter amendment per decision record — etch Bucket D + Bucket E (025-030)`
5. Write the closeout decision record. Commit: `LOCK-023 closeout — all 30 strategies etched`
6. Append hash-pins to `lock_manifest.txt`. Commit: `LOCK-023 hash-pin Bucket D + Bucket E charter YAMLs + closeout record`
7. Run full pytest. Fix any issues.
8. Update `PROGRESS.md` to COMPLETE. Commit: `LOCK-023 PROGRESS.md — Strategy Charter campaign COMPLETE (4/4)`
9. Push branch.
10. `gh pr create --draft --title "PR-Charter-4: Bucket D + E etch (025-030) — campaign closeout"`
11. CI must pass.
12. Report back: PR URL, CI status, total charter YAML count (must be 30), manifest verification output.
13. STOP. Await approval.

---

## Verification checklist

```bash
ls feature_registry/strategy_charter/strategy_*.yaml | wc -l   # must be 30
shasum -c lock_manifest.txt
pytest tests/test_strategy_charter_drift.py -v
pytest tests/ -v

git log feat/strategy-charter-4-bucket-d-e --pretty=format:'%B' | grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK"
```

---

## DO NOT

- Do NOT edit the YAML contents — etch as-is.
- Do NOT modify any LOCK contract.
- Do NOT modify `tests/test_strategy_charter_drift.py` — it auto-discovers via `glob("strategy_*.yaml")`.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do NOT merge. Await approval.
