# minute_aggs vs day_aggs rollup-gap scan — summary

**Scan id:** minute_day_gap_2026-07-06 · **invoked:** 2026-07-06T04:58:51Z · **invoker:** cursor-agent (PR-DATA-SCAN-001)

## 1. Executive summary

- Total `(ticker, date)` gaps: **16558**
- Date range covered: 2016-07-05 → 2026-07-02 (2513 trading days; 2513 minute files scanned)
- Class histogram: {"halt_partial_day": 13510, "isolated": 1276, "delisted_final_day": 970, "pre_ipo_leak": 793, "unknown": 9}
- Dates with minute file but NO day file at all: none

## 2. Top offenders (by gap count)

| ticker | gaps | classes |
|---|---|---|
| UKOMW | 73 | delisted_final_day,halt_partial_day,pre_ipo_leak |
| AAAA.TEST | 68 | isolated |
| OOOO.TEST | 68 | isolated |
| BBBB.TEST | 68 | isolated |
| CCCC.TEST | 68 | isolated |
| DDDD.TEST | 68 | isolated |
| EEEE.TEST | 68 | isolated |
| FFFF.TEST | 68 | isolated |
| GGGG.TEST | 68 | isolated |
| HHHH.TEST | 68 | isolated |
| IIII.TEST | 68 | isolated |
| JJJJ.TEST | 68 | isolated |
| KKKK.TEST | 68 | isolated |
| NNNN.TEST | 68 | isolated |
| LLLL.TEST | 68 | isolated |
| NSPR.WS.B | 56 | delisted_final_day,halt_partial_day,pre_ipo_leak |
| VSSYW | 53 | delisted_final_day,halt_partial_day,isolated,pre_ipo_leak |
| JFBRW | 50 | delisted_final_day,halt_partial_day,pre_ipo_leak |
| VHAQ | 49 | delisted_final_day,halt_partial_day,isolated,pre_ipo_leak |
| CYTHW | 43 | delisted_final_day,halt_partial_day,isolated,pre_ipo_leak |

## 3. SIVB reference case

**DETECTED** — `SIVB 2023-03-10` present with `gap_class=delisted_final_day`, `minute_bar_count=274` (matches Phase 3.5 synthesis line 32 reference case).

## 4. Gap-class distribution

| class | count | % |
|---|---|---|
| delisted_final_day | 970 | 5.9% |
| halt_partial_day | 13510 | 81.6% |
| pre_ipo_leak | 793 | 4.8% |
| isolated | 1276 | 7.7% |
| unknown | 9 | 0.1% |

## 5. Recommended remediation per class

- `delisted_final_day` → forward-fill guard in backtest engine (accept ticker exit)
- `halt_partial_day` → treat as missing-day observation, do not synthesize
- `pre_ipo_leak` → exclude ticker until first day_agg date
- `isolated` → escalate to LOCK-047 (Data Validation Doctrine, pending)
- `unknown` → escalate individually (includes scan-boundary dates with truncated windows)

## 6. Provenance

- Manifest: `data/audits/minute_day_gap_manifest.parquet` · SHA256 `3d885c1d098c38e94e5a19633e2b6ae1dce1d57d656a2bed7760447fbac85ed2`
- Run: 2026-07-06T04:58:51Z · invoker cursor-agent · runtime 12547.2s
- Upstream reference: Phase 3.5 synthesis line 32 (`optionsr_logs/audits/phase3.5/OptionsRR_DataAudit_Phase3.5_Report.md`)
