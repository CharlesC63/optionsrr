# OptionsRR Research Cycle Ledger

P3.5 seeds this ledger for crash-recovery preflight events: stale dead-pid cycle locks, staged prereg entries left by an interrupted commit, orphan `promo/*` branches with no GitHub PR, and lock-held skipped ticks. P3.2 extends this file to append one row for every scheduled tick disposition.

| ts_utc | cid | disposition | event | detail |
|---|---|---|---|---|
