# PR-VolSell-LOCK-024-Amendment-3ETF — Lead Prompt

## Branch
`feature/vol-sell-lock-024-amendment-3etf`

## Objective
Execute the LOCK-024 charter amendment for Strategy 005 (Vol-Sell). This amendment formally narrows Strategy 005's universe to **SPY + QQQ + IWM** and locks the structural parameter set validated by PR #95's walk-forward pass:

- `wing_delta = 0.08`
- `target_dte = 21` with `dte_band = (18, 28)`
- `management_style = "close_at_30pct"`
- `short_delta = 0.30`
- `cost_bps = 5.0`
- `bands`: V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] (LOCK-023 amendment 004, unchanged)

The pooled OOS Sharpe of **+1.16** across three forward folds (f1=+2.03, f2=+0.49, f3=+1.32) is the locked forward-performance expectation.

## Why we are doing this
PR #96 expanded the training universe to all 23 pilot ETFs (sectors + indices) and produced a catastrophic Outcome D: pooled OOS Sharpe **-1.89**, with every shuffle bucket negative and f2/f3 deeply negative. This proved the structural parameter set does NOT generalize to sector ETFs — wide 0.08Δ wings get blown through on volatile sector names (XBI, GDX, KRE, XOP, ARKK).

PR #95 had already validated the same parameter set on SPY/QQQ/IWM with pooled OOS Sharpe +1.16 across three forward folds. That evidence is on record and is the basis for this charter amendment.

User decision (2026-05-26): scope Strategy 005 to indices only — SPY + QQQ + IWM.

## Standing Rules (read before starting)
- **NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code`** in commits or PR body.
- AWS commands MUST run in real Terminal (not via this prompt). This PR does not require any AWS calls.
- ORATS for options; never Polygon/ThetaData.
- Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- No emojis.
- `.claude/hooks/ship-rule-check.sh` blocks the 8-letter word starting with "promo" — write "advancement gate" or "LOCK-018 gate" everywhere instead.
- **Charter immutability rule:** every commit that touches `feature_registry/strategy_charter/` MUST include the tagline `LOCK-024 charter amendment per decision record` in the commit message body.
- **NEW STANDING RULE (PR #95):** "any base-strategy parameter selection touches walk-forward validation before LOCK governance." This PR satisfies that rule — PR #95's walk-forward is the validation evidence on file.

## Scope (touching the charter is intentional — read carefully)

### 1. Charter amendment
File: `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` (or the equivalent path used by prior LOCK-NNN amendments; locate it before editing).

Add a new amendment block under the existing amendment list. Use the exact pattern of prior amendments (LOCK-022, LOCK-023). Required fields:

```yaml
- id: LOCK-024
  date: 2026-05-26
  title: "Strategy 005 universe narrowed to SPY + QQQ + IWM; structural parameters locked"
  decision_record: optionsr_logs/decisions/LOCK-024_decision_record.md
  universe:
    - SPY
    - QQQ
    - IWM
  structural_lock:
    wing_delta: 0.08
    target_dte: 21
    dte_band: [18, 28]
    management_style: close_at_30pct
    short_delta: 0.30
    cost_bps: 5.0
  bands_reference: LOCK-023 amendment 004 (unchanged)
  forward_performance_expectation:
    metric: pooled_oos_sharpe
    value: 1.156
    source: PR #95 walk-forward validation (3 folds, 2023-06 through 2026-05)
    fold_sharpes:
      f1_2023_06_to_2024_05: 2.0348
      f2_2024_06_to_2025_05: 0.4870
      f3_2025_06_to_2026_05: 1.3193
  rationale: |
    PR #96 expanded training to 23-ETF pilot universe (sectors + indices) and
    produced pooled OOS Sharpe -1.89 with every shuffle bucket negative. The
    0.08-delta IC structure does not generalize to sector ETFs. PR #95 had
    already validated the parameter set on SPY/QQQ/IWM with pooled OOS Sharpe
    +1.16. Strategy 005 is therefore scoped to large/small-cap index ETFs only.
```

If the existing schema has slightly different keys (e.g. `parameter_lock` instead of `structural_lock`), conform to the existing schema — do not introduce a new vocabulary. Run the charter linter if one exists.

### 2. Decision record
File: `optionsr_logs/decisions/LOCK-024_decision_record.md` (new).

Required sections:
- **Title:** LOCK-024 — Strategy 005 universe narrowed to indices; structural parameters locked
- **Date:** 2026-05-26
- **Context:** brief summary of the PR #92 → #96 diagnostic ladder.
- **Decision:** scope Strategy 005 universe to SPY + QQQ + IWM; lock the structural parameter set from PR #94/#95.
- **Evidence:** PR #95 walk-forward table (3 folds, pooled +1.16). PR #96 counter-evidence (23-ETF pooled -1.89).
- **Forward-performance expectation:** pooled OOS Sharpe +1.16. Any production live-trading regime should treat sustained Sharpe below +0.4 over a rolling 6-month window as a degradation signal.
- **Out of scope:** per-cluster band recalibration (would require LOCK-023 two-recal ceiling override), wing-delta fine sweep (parked), L2/regime feature stack (gated on LOCK-018 advancement gate re-run with new labels).

### 3. Universe configuration code
Locate wherever the Strategy 005 universe is configured for downstream tooling (live panel, walk-forward, base-edge sweep). Likely candidates:
- `src/optionsr/strategies/strategy_005_vrp_ic_index/live_panel.py`
- `src/optionsr/strategies/strategy_005_vrp_ic_index/walk_forward.py`
- Any `UNIVERSE` constant or config dict in that package.

Narrow the canonical Strategy 005 universe to `["SPY", "QQQ", "IWM"]`. Do NOT touch the pilot 23-ETF list used by other strategies (Cap-Rev / Strategy 001). If the 23-ETF list is shared, introduce a Strategy-005-specific `STRATEGY_005_UNIVERSE = ("SPY", "QQQ", "IWM")` constant and use it everywhere Strategy 005 logic iterates the universe.

### 4. LOCK-018 advancement gate is NOT re-run in this PR
This PR does not re-run the LOCK-018 advancement gate on the winning-variant labels. That is the next step (todo item 10) but is gated on this amendment landing first.

## Acceptance criteria
1. `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` contains the LOCK-024 amendment block with all fields above.
2. `optionsr_logs/decisions/LOCK-024_decision_record.md` exists and references PR #95 evidence and PR #96 counter-evidence by number.
3. Strategy 005's runtime universe is narrowed to SPY/QQQ/IWM and a smoke test of `walk_forward.py` (or equivalent) shows it now iterates only the 3 tickers.
4. Charter linter (if present) passes.
5. Commit message body contains `LOCK-024 charter amendment per decision record`.
6. PR body summarizes the universe narrowing, the +1.16 forward expectation, and references PR #95 / PR #96 for evidence and counter-evidence.

## Out of scope (explicitly)
- Per-cluster band recalibration.
- Wing-delta fine sweep.
- Any structural parameter change (wing_delta, dte, management, short_delta, cost_bps).
- LOCK-018 advancement gate re-run.
- Any change to LOCK-023 bands.

## Branch and PR
1. Create branch `feature/vol-sell-lock-024-amendment-3etf` off `main`.
2. Implement the four changes above.
3. Commit with body containing the tagline `LOCK-024 charter amendment per decision record`.
4. Push and open a PR titled `PR-VolSell-LOCK-024-Amendment-3ETF — Strategy 005 universe narrowed to SPY/QQQ/IWM, structural parameters locked`.
5. PR body: bulletized summary of (a) what changed in the charter, (b) the +1.16 pooled OOS Sharpe forward expectation, (c) the PR #96 counter-evidence that motivated the narrowing, (d) explicit list of out-of-scope items, (e) acceptance-criteria checklist.

## Verdict format
Return one of:
- **Outcome A — Amendment landed clean:** charter updated, decision record written, universe narrowed, all acceptance criteria green, ready to squash-merge.
- **Outcome B — Amendment landed with caveats:** all acceptance criteria green except one (specify which and why).
- **Outcome C — Blocked:** charter linter failed, schema mismatch, or universe narrowing produced a downstream import / smoke-test failure. Specify the blocker and propose the minimal fix.

Do not return Outcome D for an amendment PR — that is reserved for empirical / walk-forward outcomes.
