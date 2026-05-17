# Lessons — L01 through L05

> Carried forward from OptionsR and Phase 0 triage. Five durable lessons. Re-read at the start of every research week. Append a new lesson (L06+) only via LOCK.

## L01 — Restart the model, keep the methodology

OptionsR's M-A4 ship rule failed across three rule-based side models (`squeeze_ultra==±1`, `ready_aim_fire==±3`, `hi_lo_pro==±2`). The right response is not to abandon the side models — it is to **enrich the signal layer**. OptionsRR restarts every model weight, every SHAP-survivor lock, and every promotion status. It keeps the 9 indicators, `config/costs.yaml`, `data/cemetery.parquet`, and the AFML methodology. The point of the rebuild is to give the same side models a richer 6-signal-sleeve feature layer (S-IV, S-FLOW, S-GEX, S-NETP, S-DP, S-SM) and let the four-metric ship rule decide cleanly.

## L02 — The cemetery is non-negotiable

Before proposing any experiment, read `data/cemetery.parquet`. Every dead hypothesis carries its labels, CPCV split, and failure mode. Re-running a buried experiment under a marginally different parameterisation is the single most common waste of cycles. The cemetery is append-only and exempt from `.gitignore` for a reason. If a candidate idea overlaps a buried one, the delta must be explicit (new feature layer, new label horizon, new universe) and recorded in the new experiment's spec.

## L03 — Three legal interfaces, no other cross-talk

Group A (Build Swarm) hands artifacts to Group B (Runtime) only through `models/registry.yaml`. Group C (Governance Board) approves promotions only through LOCK files. Stable types are exchanged only via `@stable_contract` in `src/optionsr/contracts.py`. Anything else — shared globals, parallel YAML files, side-channel S3 paths — is a CI failure. The firewall is what lets three groups iterate in parallel without trampling each other. Quants never edit `models/registry.yaml`; only `scripts/promote.py` does, and only Devs Lead-Infra owns that script.

## L04 — The four-metric ship rule is mechanical

AUC ≥ 0.55 AND path-IC ≥ 0.04 AND DSR > 0.95 AND post-cost Sharpe > 1.0. All four. No "AUC is borderline but the equity curve looks great" shipping. CI enforces it. The Governance Board's Tester re-runs the metrics on a clean clone of the PR branch — not on the author's machine, not on cached results. DSR uses the trial-manifest count N, which restarts at 0 for OptionsRR. Every promoted sleeve adds 1 to N and tightens the bar for the next one. This is the cost of multiple testing, and it is paid honestly.

## L05 — `ib_async`, never `ib_insync`

The library is `ib_async`. `ib_insync` is unmaintained and will be silently rejected by import-linter and CI. This is a one-line lesson because it is a one-line failure mode that has cost real time before. Lead-Runtime owns broker integration and will reject any PR that touches `ib_insync` regardless of how the rest of the diff looks.
