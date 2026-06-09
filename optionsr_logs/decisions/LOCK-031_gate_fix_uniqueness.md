# LOCK-031 — Trigger-row deduplication (one event per ticker-trade-date) for the campaign runner

**Date:** 2026-06-09
**Lock ID:** LOCK-031
**Status:** ACTIVE
**Scope:** `src/optionsr/agents/research/campaign_runner.py` (the deterministic edge-campaign
trigger build). No change to `lib/afml/gates.py`, `models/registry.yaml`, `agents/swarm/**`,
or `infra/**`.
**Tagline (commit):** LOCK-031 gate fix — trigger-row dedup kills the n_events self-join leak
**Authority:** Three-Opus Board unanimously FAIL/BLOCKed campaign `CAMP-14b3bce9484748dc`
(EDGE-01-ivfcst-revert-short) on physically impossible advancement-gate metrics; this record
captures the root-cause fix per the `PR-GATE-FIX-031` handoff.
**Numbering note:** LOCK-029 remains RESERVED for the future live-risk charter (see LOCK-030);
this record takes 031.

---

## Decision

### D1 — One trade per `(ticker, trade_date)` at the trigger source (the fix)

`EdgeCampaignRunner._build_triggers` now collapses its concatenated trigger frame to **at
most one row per `(ticker, trade_date)`** via the pure helper
`_one_trigger_per_trade_date(df)`, keeping the row with the **strongest edge magnitude**
(`max |signal − threshold|`) as the event's signal strength. A trade-day is a single
iron-condor / debit-vertical entry — the structural unit the reused simulators price (ONE
structure per ticker-date) — so the gate must consume ONE event per ticker-date. This is the
only architecturally correct fix: the simulator and the gate already assume per-trade-day
events; only the trigger build was emitting sub-day rows.

### D2 — `min_btl_events == 0` is correct-by-design for `n_study == 1` (NOT a CPCV pathology)

The Board provisionally read `min_btl_events = 0.0000` as a degenerate purged-CPCV fold with
zero events. It is not. `stage_b_gate` computes `min_btl_events` from
`false_strategy_min_backtest_length(n_trials=n_study, …)`, and that function **returns `0.0`
whenever `n_trials == 1`** (the False-Strategy Theorem has no selection-bias floor over a
single ungridded trial — `minbtl.py:139–141`). The campaign runner sets `n_study = 1` (a
single structure; grid sweeps would raise it). `PurgedCPCV` is **not on the Stage-B gate
path** at all. Therefore `min_btl_events` stays `0.0` after this fix too, and that is the
honest value — it does not gate-bind because the power check falls through to
`n < STAGE_A_MIN_EVENTS (30)` and `np.isfinite(dsr)`, both of which DO bind. **No change to
`minbtl.py` / `cpcv.py`.**

### D3 — AFML §4 concurrency weighting is de-overlapped at the COUNT level here; the residual N_eff Sharpe adjustment is a Platform-scope follow-up

The Board's primary methodology ask — *"count one P&L observation per condor entry, not per
bar/row"* (AFML §4.5–4.6 sample uniqueness / sequential bootstrap) — is satisfied by D1: the
event COUNT is now one-per-condor-entry, not one-per-chain-row, which is what inflated every
downstream statistic. The *residual* refinement (down-weighting the 25–45 DTE holds that
overlap in calendar time so the Sharpe annualizes by an effective `N_eff/year` rather than
`events/year`) lives in `lib/afml/gates.py:events_per_year` / `_annualized_sharpe`, which
LOCK-027 §7 reserves to the canonical single-source gate (no module outside `lib/afml/` may
hand-roll an advancement metric) and which this PR's allow-list and out-of-scope list both
exclude. It is **not required for plausibility**: post-dedup the honest Sharpe is already
0.22 (discovery) / 1.27 (OOS), and a concurrency adjustment can only shrink `N_eff` →
*lower* the annualization factor → *more* conservative, never produce a false ADVANCE.
Recorded here as a Devs-Platform follow-up against `gates.py`, to be carried under its own
LOCK if it touches the gate's public surface.

## Why (cause)

The lake's `monies_forecast` dataset is keyed **below** the trade-day: ORATS emits ≈725 rows
per `(ticker, trade_date)` (one per expiry × delta-bucket), and the derived `iv_fcst_ratio`
is a day-level ratio replicated across all of them. `_build_triggers` applied
`iv_fcst_ratio > 1.15` and returned **every** crossing row, so for the EDGE-01 windows it
emitted 12,306 discovery / 53,865 OOS trigger rows that map to only 21 / 87 distinct
trade-days. Two compounding bugs followed:

1. **`_price` over-prices.** It passed the duplicated `(ticker, trade_date)` rows to the
   iron-condor simulator, pricing ~725 identical condors per crossing day.
2. **`_series` self-joins.** It merged the priced frame back onto the trigger frame on
   `["ticker", "trade_date"]` with duplicates on **both** sides → a near-cartesian explosion
   of `Σ kᵢ²` rows (kᵢ = crossing rows for day i).

`Σ kᵢ²` over the discovery groups equals **7,435,260 exactly** — the reported
`n_events` (OOS `Σ kᵢ² = 34,736,247 ≈` the reported 34,577,046; the small delta is the one
2025-H1 day that lacked cached strikes to price). That inflated `n_events`:

- drove `events_per_year = n / span_years` into the millions, so the honest Sharpe
  `mean/std · √(events/yr)` annualized by `√(2.96M) ≈ 1720` → net 101.38 / OOS 1287.33;
- collapsed the DSR estimator variance `Var[ŜR] ∝ 1/(T−1)` toward zero at `T = 7.4M`, pegging
  `Φ(·) = DSR` at exactly 1.0000 (and OOS 1.0000).

The only honest numbers (AUC 0.583, hit-rate 0.579) were mathematically inconsistent with a
Sharpe of 1287 — the tell the Board caught.

## Evidence

Reference campaign: `CAMP-14b3bce9484748dc` (2026-06-09 03:10 EDT). Board reports:
`optionsr_logs/audits/BOARD-{tester-8515f571abce,auditor-4e634d360d8d,risk-dee70bb1ee61}.md`
(tester FAIL, auditor FAIL/BLOCK, risk FAIL/BLOCK). Edge report:
`optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md`.

Re-running the fixed `EdgeCampaignRunner` over the documented windows (discovery
2023-01-01..2024-06-30, OOS 2024-07-01..2025-06-30, universe SPY/QQQ/IWM/DIA) on the
**cached** lake (no new fetches) through `evaluate_gate`:

| Metric | BEFORE (CAMP-14b3bce9…) | AFTER (LOCK-031 dedup) |
|---|---|---|
| n_events (discovery) | 7,435,260 | **21** |
| n_events (OOS) | 34,577,046 | **86** |
| net Sharpe √(events/yr) | 101.3807 | **0.2160** |
| OOS net Sharpe | 1287.3271 | **1.2659** |
| DSR (discovery) | 1.0000 (pegged) | **NaN → UNDERPOWERED** (n=21 < 30) |
| OOS DSR | 1.0000 (pegged) | **0.8307** (un-pegged) |
| min_btl_events | 0.0 | 0.0 (correct for n_study=1; see D2) |
| AUC / OOS hit-rate | 0.5829 / 0.579 | 0.692 / 0.547 |
| gate verdict | ADVANCE (advanced=True) | **FAIL** (stage_b UNDERPOWERED, delta1 FAIL) |

The post-fix verdict is **gate FAIL** — discovery is underpowered (21 < 30 events) and the
disjoint-OOS delta-1 does not survive (OOS DSR 0.831 < 0.95). Per the handoff this is the
acceptable, informative outcome: the fix is correctness, not a thumb on the scale toward
ADVANCE. (AUC/path-IC rise vs. before because they are now estimated on 21 points rather than
7.4M leaked ones — small-sample noise, not edge.)

## Invariants

- `_build_triggers` returns at most one row per `(ticker, trade_date)`; pinned by
  `tests/agents/research/test_campaign_runner_dedup.py` (1000 rows / 50 pairs → 50;
  `keep="first"` selects max `_edge`; the key is `(ticker, trade_date)` not date alone —
  distinct tickers on the same day both survive; end-to-end 700 rows/day → 1 event/day).
- `_one_trigger_per_trade_date` is a **pure transform** (no I/O), so it is exercised directly
  in CI; the real lake/sim path runs only in the operator smoke.
- No module outside `lib/afml/` hand-rolls a gate metric or literal (LOCK-027 §7 unchanged);
  this PR only feeds the canonical gate correct inputs.
- `n_study` stays 1 for a single ungridded structure; `min_btl_events = 0.0` follows.

## Manifest re-pins (governance)

- This record, `LOCK-031_gate_fix_uniqueness.md`, is appended to
  `optionsr_logs/decisions/lock_manifest.txt` (sha256, two-space sha256sum-style) in this same
  PR, as `lock_integrity.yml` requires for every new `LOCK-*.md`.
- `campaign_runner.py` is not hash-pinned, so editing it requires no manifest re-pin.

## Cross-references

- LOCK-027 — `lib/afml/gates.py` single-source gate + §7 no-hand-rolled-literals tripwire
  (the boundary D3 respects).
- LOCK-030 — autonomous research loop; this fix restores honest inputs to its binding gate.
- `optionsr_logs/handoffs/PR-GATE-FIX-031_Lead_prompt.md` — the build spec for this PR.

## Conditions (revoke / amend if)

- If a future campaign legitimately needs **multiple** entries per `(ticker, trade_date)`
  (e.g. an intraday structure), this one-event-per-trade-day invariant must be revisited and
  this LOCK superseded — the simulators and the gate would also need to change in lockstep.
- If the Devs-Platform N_eff concurrency adjustment (D3) is wired into `gates.py`, it carries
  its own LOCK; this record is the cross-reference.

## Rollback plan

Single-commit revert: delete `_one_trigger_per_trade_date` and restore the
`pd.concat(frames, ignore_index=True)` return in `_build_triggers`; remove
`tests/agents/research/test_campaign_runner_dedup.py`; drop this file's line from
`lock_manifest.txt`. The change is additive and isolated to one function + one helper, so the
revert is mechanical and cannot affect any other sleeve, signal, or the gate math. Reverting
re-introduces the `Σ k²` self-join leak (do not revert without a replacement de-overlap).
