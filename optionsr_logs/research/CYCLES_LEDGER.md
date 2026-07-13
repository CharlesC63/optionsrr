# OptionsRR Research Cycle Ledger

P3.2 appends one row for every scheduled research-loop tick (including SKIPPED and CRASHED ticks) with cid, admits, halts, budget, and disposition. P3.5 crash-recovery cleanup rows use the same ledger.

| ts_utc | cid | admits | halts | budget | disposition | event | detail |
|---|---:|---:|---:|---|---|---|---|
