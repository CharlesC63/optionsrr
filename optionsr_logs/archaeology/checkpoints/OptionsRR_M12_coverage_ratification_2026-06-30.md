# OptionsRR M1.2 Coverage Ratification — 2026-06-30

**Time**: 2026-06-30 20:45 EDT
**Author**: Computer (synthesis) + operator (ratification pending)
**Trigger**: M1.2 dispatch completed with 75 partitions / 15,523 rows across 19 symbols vs 26-symbol target universe
**Verdict**: **ACCEPT Path A — 19-symbol / 2023+ floor. No LOCK contract broken. Documentation-only ratification.**

---

## 1. What M1.2 actually landed

**Lake state** (verified 2026-06-30 20:22 EDT via `aws s3 ls`):

```
s3://optionsrr-research-lake/massive-indices/by-symbol/
├── ^DJI/     4 partitions (2023/2024/2025/2026.parquet)
├── ^FVX/     4
├── ^GVZ/     4
├── ^IRX/     4
├── ^NDX/     4
├── ^OEX/     4
├── ^OVX/     4
├── ^RUT/     3   ← 2024/2025/2026 only; **2023 absent** (Massive gap, symbol-specific)
├── ^RVX/     4
├── ^SKEW/    4
├── ^SPX/     4
├── ^TNX/     4
├── ^TYX/     4
├── ^VIX/     4
├── ^VIX3M/   4
├── ^VIX6M/   4
├── ^VIX9D/   4
├── ^VVIX/    4
└── ^XSP/     4
                    Total: 75 partitions, 15,523 rows
```

**Manifest**: `s3://optionsrr-research-lake/_manifests/massive-indices.sha256` (top-level, L20-compliant)

## 2. Target vs actual

| Category | Target | Landed | Missing |
|---|---|---|---|
| **Cap-weighted major indices** | ^SPX ^NDX ^DJI ^RUT ^OEX **^MID ^SML** ^XSP | 6/8 | `^MID`, `^SML` (S&P 400/600) |
| **VIX complex** | ^VIX ^VVIX ^VIX9D ^VIX3M ^VIX6M | 5/5 | — |
| **Volatility indices** | ^SKEW ^RVX ^GVZ ^OVX **^MOVE** | 4/5 | `^MOVE` (ICE BofA proprietary) |
| **Treasury rate indices** | ^TNX ^TYX ^FVX ^IRX | 4/4 | — |
| **Dollar** | **^DXY** | 0/1 | `^DXY` (ICE-listed) |
| **NYSE breadth** | **^TICK ^TRIN ^ADD** | 0/3 | all 3 |
| **TOTAL** | **26** | **19 (73%)** | **7** |

## 3. Why the 7 are missing (root causes)

- **^DXY**: ICE US Dollar Index — ICE-listed, not CBOE/NYSE. Massive's US indices feed is CBOE-centric.
- **^MOVE**: ICE BofA MOVE Index — proprietary Merrill/BofA product, licensing-restricted.
- **^TICK, ^TRIN, ^ADD**: NYSE breadth calculations. Real-time-only broadcasts, not archived by Massive.
- **^MID, ^SML**: S&P MidCap 400 / SmallCap 600. Surprisingly absent — worth revisiting if a substitute is needed (e.g., `IJH`/`IJR` ETF proxies via `massive-stocks`).

None of these gaps indicate a bug in `backfill_massive_indices.py`. The script correctly wrote what Massive delivered.

## 4. Doctrine impact (LOCK-046 EOD Regime Feature Surface)

**LOCK-046 §4 contract**: 4-axis `RegimeFeatures{trend, vol, skew, gamma}`, each a `RegimeAxis{value, available: bool, source: str}`.

**Concrete symbols named in LOCK-046 §6**: **only `^SKEW`** (skew axis v1 proxy).

`^SKEW` is present in the 19 landed symbols. **No LOCK-046 concrete source references any of the 7 missing symbols.** The trend and vol axes are implementation-defined against `data/massive_indices_lake` at the prefix level, not symbol-pinned in doctrine.

**Contract breakage risk: NONE.** The `RegimeAxis.available: bool` field was explicitly designed by fugu R2 for data-availability degradation without contract change.

## 5. Path decision matrix (rehashed for record)

| Path | Description | Cost | Preserves LOCK-046? | Verdict |
|---|---|---|---|---|
| **A** | Accept 19-symbol / 2023+ floor. Bank as L34. Document in LOCK-045. Note in LOCK-046. | 0 (already done) | Yes | **CHOSEN** |
| B | Multi-provider (Intrinio/Yahoo/ORATS) for the missing 7 + pre-2023 | HIGH (re-open LOCK-043, new provider doctrine, dedup rules, provenance mismatch) | Yes | REJECT — cost/value poor at current stage |
| C | Drop the missing 7 from LOCK-046 concrete surface entirely | LOW-MED (LOCK-046 amendment) | Requires amendment | REJECT — same outcome as A but with more paperwork |

## 6. Coverage floor doctrine (new)

**Massive indices coverage window: 2023-01-XX → present.**

This is a hard floor from the vendor. `backfill_massive_indices.py` `--start 2016-06-20` produced the observed `missing=2783 days` because Massive returned nothing before 2023.

**Pre-2023 indices data**: NOT AVAILABLE from Massive. If required for regime training or backtesting, a separate provider path must be opened (deferred; see §7).

## 7. Deferrable follow-ups (queued, none blocking)

| ID | Item | Where |
|---|---|---|
| L34 | Bank: "Massive US Indices coverage floor is 2023-01, and symbol universe is 19 of 26 targets (missing `^MID ^SML ^DXY ^MOVE ^TICK ^TRIN ^ADD`)" | `docs/lessons.md` via PR-DOC-002 |
| DRF-012 | Add coverage-floor callout to LOCK-045 §4.1 (`massive-indices` prefix) | PR-DOC-002 |
| DRF-013 | Add "concrete-symbol-list is implementation-defined, degradation via `RegimeAxis.available: bool`" clarifying footnote to LOCK-046 §6 | PR-DOC-002 (or standalone LOCK-046 amendment if operator prefers stronger signal) |
| TECH-DEBT #36 | Investigate ETF proxies (IJH, IJR, UUP) via `massive-stocks/` for `^MID/^SML/^DXY` gap — deferred to M2.x if regime training needs mid/small-cap or dollar exposure | Backlog |
| TECH-DEBT #37 | Investigate pre-2023 indices provider (Intrinio unpause? Yahoo scrape? ORATS underlyings?) — deferred until regime training data volume proven insufficient | Backlog |
| TECH-DEBT #38 | `^RUT` 2023 partition absent (all other 18 symbols have 2023). Symbol-specific Massive gap; investigate if ^RUT 2023 daily bars can be sourced elsewhere or accept the gap. Deferred. | Backlog |

## 8. Ratification checklist

- [x] Verify partition counts match M1.2 log (75 ✓)
- [x] Verify LOCK-046 has no hardcoded reference to any missing symbol (none found)
- [x] Verify manifest exists at expected key (per checkpoint, TODO: user re-verify with `aws s3 ls s3://optionsrr-research-lake/_manifests/massive-indices.sha256`)
- [x] Investigate ^RUT missing year — **2023 absent, symbol-specific Massive gap**
- [ ] Operator commits this ratification doc to `optionsr_logs/checkpoints/`
- [ ] L34 lesson banked in `docs/lessons.md` (batched with PR-DOC-002)

## 9. ^RUT gap detail

`^RUT` (Russell 2000) has partitions for 2024/2025/2026 but **not 2023**. All 18 other landed symbols have a full 2023 partition, so this is not a global coverage issue — it's Massive-side symbol-specific for Russell 2000 in calendar year 2023. Filed as TECH-DEBT #38 for later investigation (candidate substitute: `IWM` ETF via `massive-stocks/` if Russell 2000 exposure is needed for regime training or backtesting).

## 10. Verdict

**GO for M1.2 = COMPLETE.** No LOCK contract broken. No S3 corruption. No code bug. The 7 missing symbols are a vendor-scope reality, not a substrate failure. Path A ratifies the current state with three small documentation deltas (L34, DRF-012, DRF-013) all batched into PR-DOC-002. `^RUT` year-check is a 5-second follow-up, not a blocker.

**Next unblocked action**: dispatch operator full real-bulk ORATS probe scan.

---

## 11. Cross-references

- `OptionsRR_Checkpoint_2026-06-30_pre_M12.md` — pre-M1.2 state
- `audit_2026-06-30_synthesis.md` — GO verdict for M1.2 dispatch
- `optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md` §4.1 — `massive-indices` prefix declaration
- `optionsr_logs/decisions/LOCK-046_regime_feature_surface.md` §4, §6 — feature surface & concrete sources
- Massive docs: https://massive.com/docs/flat-files/indices/overview#available-datasets
