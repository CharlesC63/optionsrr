# FIRST_CYCLE_EVIDENCE — the one authorized zero-seed Quant-Army cycle

**Cycle:** re-arm of 2026-07-10 (operator `proceed GATE 2` re-confirmation; second
and final arming per R6 after the first arming's R4 budget halt).
**Armed:** 2026-07-10 12:27:58 EDT · **Exited:** 12:40:57 EDT · rc=0 (13 min).
**Repo state at arm time:** main @ `7e53fbb` == origin/main (LOCK-048 ratified at
`b11201e`; PR #215 token-efficiency fixes included).
**Transcript:** `optionsr_logs/build_2026_07_10/d1_cycle_transcript.log` (segment
after `=== D-1 ARMED 2026-07-10 12:27:58 EDT ===`).
**Arm script (with window-refresh + R6 provenance):**
`optionsr_logs/build_2026_07_10/arm_d1_once.sh`
sha256 `a34b15a56b24182df85801aa599b3f44d7baa207b0a8726067fde57539e8efdb`.

## Outcome (honest, unvarnished)

| Stage | Result |
|---|---|
| Quants spawned | 3 (books H1/H2/H3), spawn-stamped, six-tool harness |
| Memos admitted | 1 — `H-42dc821f` / edge `GEN-h3-elevated-iv-downdrift-pdv` (H3 quant, 4th submit; cid QNT-430f797fa397, 16:35:42Z) |
| Quants halted | h1-0 and h2-1 on `max_turns` (16-turn cap), 7 and 9 memo_submit attempts, all rejected with machine-readable reasons |
| Prereg | committed BEFORE campaign (`research.prereg_committed` 16:40:16.607Z) |
| Campaign | `CAMP-54e484f5a8b54505` launched 16:40:45Z → **BLOCKED-ON-DATA** |
| Block reason (verbatim) | `trigger column cores.atm_iv_30d not in the lake for any ticker in ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'NFLX', 'JPM', 'BAC', 'XOM', 'CVX', 'UNH', 'LLY', 'CAT', 'BA', 'COST', 'WMT', 'DIS', 'CRM', 'ORCL', 'INTC', 'QCOM', 'GE']: blocked-on-data` |
| Four-metric gate | did not run (campaign blocked before evaluation) — no verdict fabricated |
| Board | not requested (nothing gate-passed to adjudicate) |
| A1 | none (no survivor) — `optionsr_logs/reports/promotion/` untouched |
| Disposition | logged to `optionsr_logs/discovery_inbox.md` (NOT cemeteried; eligible again once single-name cores/summaries land in the lake) |

**LLM budget (R4, from the transcript):**
`quant-army: llm budget {'calls': 42, 'max_calls': 120, 'tokens': 786011, 'max_tokens': 1500000}`
— 786k counted tokens vs the first arming's 1.64M halt; slightly above the
~350–700k projection's top end, well under the unchanged 1.5M ceiling. The
PR #215 fixes (prompt caching, weighted budget, trimmed tool results, 16-turn
cap, auditable rejection previews) demonstrably worked: rejections now carry
`result_preview` reasons and quants converged to a valid admission in ≤4 turns
of iteration (h3-2).

## Windows

- **Cycle envs (arm script):** discovery 2023-01-01→2023-12-31, OOS
  2024-01-01→2025-05-31. OOS end refreshed at re-arm per HANDOFF condition:
  strikes sidecar coverage had moved 34 months (→2024-10) → 44 months
  (→2025-08); same 3-month settlement-runway convention as the first arming.
- **Memo/prereg-declared windows (quant-proposed):** discovery
  2022-01-03..2024-12-31, disjoint OOS 2025-01-02..2026-07-01. The campaign
  blocked before evaluation, so no window arbitration occurred; recorded here
  for fidelity.

## ⚠️ SURVIVORSHIP CAVEAT (mandatory, LOCK-048 D2.5)

The working strikes window is 2022-01→present: until the O-3 deep backfill
(2007→2021) lands, the research universe contains **only names optionable
during 2022+** — i.e., currently/recently optionable names. Any conclusion
drawn from this window carries universe survivorship bias. O-3 is running
(chained behind O-2 completion, forbid-window guard active); post-O-3 cycles
lift this caveat for pre-2022 windows.

## Data-coverage finding (durable, feeds the next data expansion)

LOCK-048 expanded **strikes** (option chains) to the full optionable market;
the **cores/summaries IV datasets** remain legacy 22-ETF-only. The cycle's one
admitted hypothesis triggered on `cores.atm_iv_30d` over 25 liquid single
names — exactly the seam between the two universes — and blocked honestly.
This is the second data-blocked family in `discovery_inbox.md` (after
EDGE-01's `monies_forecast.iv_fcst_ratio`). Candidate next data unit:
transcode ORATS cores/summaries for the wide universe (would unblock
CAMP-54e484f5a8b54505 verbatim).

## Artifact inventory (paths + sha256)

| Artifact | Path | sha256 |
|---|---|---|
| Terminal memo (blocked) | `optionsr_logs/research/memos/CAMP-54e484f5a8b54505_blocked.md` | `e9f1a47154ae6557678b205a6f8de47a1b7b18bc9c89b57629903463f8496faf` |
| Prereg (committed first) | `optionsr_logs/research/prereg/PREREG-CAMP-54e484f5a8b54505.md` | `01efed26c64af225b65644c5b9541d9ffdcb496a8e8f8ad5df1cba5c2616569a` |
| Edge report | `optionsr_logs/reports/EDGE_GEN-h3-elevated-iv-downdrift-pdv_2026-07-10.md` | `16aa242840c20204d4650225a2552b5f4deabb95fe31d9de078b1b5cac503b72` |
| Generated-edges registry | `optionsr_logs/research/generated_edges.json` | `d406a21e4bbf78d4f8d3502c0a7a1b0ebef590d8ff397d3b1c973b52b75d8098` |
| h1-0 spawn stamp | `optionsr_logs/research/quant_scratchpads/quant-20260710T162801-2d9c37-h1-0/spawn_stamp.json` | `fa93dd21aa0f143003a5abcf1c3546f8a45fe6f45a34736d1f8e2d28038cc80d` |
| h1-0 tool log | `…/quant-20260710T162801-2d9c37-h1-0/tool_log.jsonl` | `f323fc2909ff04273db475e3ff5ab3723ec441c3d3b7ca93a516bf25fbb6f5dd` |
| h2-1 spawn stamp | `…/quant-20260710T162801-2d9c37-h2-1/spawn_stamp.json` | `af15266b72eb5fdef1b22b60a04f62af3b35552de26d5bb37ef0cbb7c7ede8f7` |
| h2-1 tool log | `…/quant-20260710T162801-2d9c37-h2-1/tool_log.jsonl` | `b798616df62fa5fe124150c5f30d3dd22e7332e851be7aee04274025ff193e5b` |
| h3-2 spawn stamp | `…/quant-20260710T162801-2d9c37-h3-2/spawn_stamp.json` | `a2ce5da5c702c1834fc01c2102c6cc56c3ebfa6dbb559decd2c1dc6288461ecd` |
| h3-2 tool log | `…/quant-20260710T162801-2d9c37-h3-2/tool_log.jsonl` | `170994d554ac00cdff167b908a7dc096395f323b5721b891f121c32bf62f9cfa` |
| Activity log (research) | `optionsr_logs/activity/research/2026-07-10.jsonl` | `317afb6c6b7afbf8fa5454688499a9f167405ded797212c1626ad06f441d29eb` |
| GATE 2 credit smoke | `optionsr_logs/build_2026_07_10/gate2_credit_smoke_transcript.txt` | `71ea96f71f7c4855168924fbf69dee853767c585d79e1c257156cd9974af2ceb` |

Plus appended-in-place: `optionsr_logs/research/EDGE_BACKLOG.md` (Generated
edges section; tracked — diff visible in the logs commit that carries this
file) and `optionsr_logs/discovery_inbox.md` (local-only via
`.git/info/exclude`; preserved on disk). The inbox entry, verbatim for
durability:

> - [2026-07-10] GEN-h3-elevated-iv-downdrift-pdv (sleeve GEN-h3-elevated-iv-downdrift-pdv, cid CAMP-54e484f5a8b54505): blocked_on_data — trigger column cores.atm_iv_30d not in the lake for any ticker in ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'NFLX', 'JPM', 'BAC', 'XOM', 'CVX', 'UNH', 'LLY', 'CAT', 'BA', 'COST', 'WMT', 'DIS', 'CRM', 'ORCL', 'INTC', 'QCOM', 'GE']: blocked-on-data

Note: the memo/prereg/scratchpad/report files above are local-only
(`.git/info/exclude` lines 29/34/35, `.gitignore` for activity + `*.log`) —
their sha256 pins in this table make them tamper-evident; this file and
COMPLETION_REPORT.md carry the verbatim critical excerpts.

## Tool usage per quant (from tool_log.jsonl)

- h1-0: query_lake 6 · compute 4 · cite 1 · cemetery_search 2 · retest_queue_check 2 · memo_submit 7 (all rejected; e.g. `{"accepted": false, "reasons": ["unknown_column", "bad_op"], "detail": "daily.ret is not a runnable inventory column; dataset 'daily' is unknown; …"}`)
- h2-1: query_lake 6 · compute 3 · cite 1 · cemetery_search 1 · retest_queue_check 1 · memo_submit 9 (all rejected)
- h3-2: query_lake 3 · cite 1 · cemetery_search 1 · retest_queue_check 1 · memo_submit 4 (4th ADMITTED). Cemetery discipline visible in the admitted memo's `cemetery_ack`: explicit distinctions from EDGE-01 (moratorium until 2027-05-27) and EDGE-13 (retest queue).

## R6 statement

This was the operator-authorized second and final arming. **No further arming
occurs without a fresh operator gate.** The loop is disarmed (env-only arming;
no ENABLED file exists).
