# OptionsRR Research Cycle Ledger

P3.2 appends one row for every scheduled research-loop tick (including SKIPPED and CRASHED ticks) with cid, admits, halts, budget, and disposition. P3.5 crash-recovery cleanup rows use the same ledger.

| ts_utc | cid | admits | halts | budget | disposition | event | detail |
|---|---:|---:|---:|---|---|---|---|
| 2026-07-17T22:43:58Z | ARMY-20260717T224358Z | 3 | 0 | cycle_calls=31; cycle_tokens=662296; cycle_cost_usd=7.393068 | COMPLETED | cycle_tick | quant_army; spawns=3; outcomes={'gate_fail': 1, 'gate_underpowered': 1, 'blocked': 1}; coverage_asof=bars:2016-07-05..2026-07-02,iv_surface:2007-01-03..2026-06-24,strikes:2007-01-03..2026-06-24; novel_admits=3 |
