# LOCK-017 · Confluence-Score Primary-Model Architecture
Date: 2026-05-24
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-014 (memo-internal numbering)
Methodology basis: AFML Ch. 3 (meta-labeling architecture); Ch. 11 (CPCV); Ch. 12 (overfitting / DSR)

> Numbering note: the research memo labels this rule "LOCK-014". In the repo
> `optionsr_logs/decisions/`, LOCK-014 is already taken by the Massive
> vendor-prefix carve-out (ratified 2026-05-21). This LOCK is therefore filed
> as LOCK-017 in the repo while citing §LOCK-014 of the memo. See PR
> description for the broader memo-vs-repo numbering collision flag. Same
> pattern as LOCK-016 (memo §LOCK-012 → repo LOCK-016).

## 1. Rule

A strategy's PRIMARY MODEL — the rule-based component that generates the
binary entry signal — MUST contain at most **5 features**.

The confluence score `C_t` and `stack_count` are NEVER primary-model features.
They are inputs to the META-LABELER, which consumes the primary signal output
and the confluence telemetry to produce a calibrated probability `p`, fed
into the fractional Kelly sizing rule `f = 0.25 × (2Φ(p) − 1)`.

## 2. Two-tier architecture

```
              ┌─────────────────────────────────────────┐
              │           PRIMARY MODEL                 │
              │  Rule-based, ≤5 features                │
              │  Output: binary {0, 1} entry signal     │
              └────────────────────┬────────────────────┘
                                   │
                                   ▼
              ┌─────────────────────────────────────────┐
              │           META-LABELER                  │
              │  Inputs: primary signal +               │
              │    stack_count, C_t,                    │
              │    L1/L2/L3/L4 scores,                  │
              │    regime label (LOCK-006)              │
              │  Output: calibrated probability p       │
              └────────────────────┬────────────────────┘
                                   │
                                   ▼
              ┌─────────────────────────────────────────┐
              │  Position sizing: f = 0.25 × (2Φ(p)−1)  │
              └─────────────────────────────────────────┘
```

The Hypothesis Agent (LOCK-004) is firewalled from confluence outputs to
preserve a selection-bias-free reference.

## 3. Feature-slot accounting

Each strategy declares its primary-model features in
`config/feature_slots.yml`. The `slot_count` MUST equal
`len(primary_features)`. The linter enforces this. Composite features count
as ONE slot (see §4). Forbidden primaries (`stack_count`,
`confluence_score`, `c_t`, `l1_score`–`l4_score`) raise immediately.

## 4. Composite features = 1 slot

A composite indicator (e.g. `b3_ensemble_score` aggregating 25 sub-parts)
counts as ONE primary-model slot regardless of internal complexity,
PROVIDED:

- The composite is computed deterministically from its inputs at bar T
  (LOCK-016 §4 parity test).
- The composite is named with a single feature identifier in
  `feature_slots.yml`.
- The composite is NOT decomposed into its sub-parts inside the primary
  model.

Memo §LOCK-011's `s_flow_persist_score` (rolling count + premium sum +
decay-weighted score) is treated as ONE composite slot. The three
sub-features may all be exposed to the meta-labeler.

## 5. Regime label placement

The regime label produced by LOCK-006 / MarketState v1.2.0 (repo LOCK-015)
enters the META-LABELER, not the primary model. Rationale: regime is a state
variable applied as a multiplicative weight (see Part 4 of the memo, crisis
override shifts L3 weight to 0.50), not a directional feature.

Exception: a sleeve MAY use regime as a primary feature only if it frees up
a more informative slot AND the substitution is documented in
`feature_slots.yml` notes. This exception requires explicit reviewer
approval on the strategy's ratification PR.

## 6. Enforcement

`src/optionsr/strategies/validator.py::validate_strategy_spec()` is called
at strategy ratification time. It:

1. Loads `config/feature_slots.yml`.
2. Asserts `governance: LOCK-017` header.
3. For each strategy entry: asserts `len(primary_features) ≤ 5`.
4. Asserts no feature in `primary_features` is `stack_count`,
   `confluence_score`, `c_t`, or any per-layer score
   (`l1_score`, `l2_score`, etc.).
5. Asserts `slot_count == len(primary_features)`.
6. Asserts `at_cap` flag is `true` iff `len(primary_features) == 5`.

CI runs `validate_strategy_spec()` against the committed
`config/feature_slots.yml` via `tests/strategies/test_lock_017_validator.py`.

## 7. Sub-feature counting clarification

For memo §LOCK-011 specifically: `s_flow_persist_score` is the canonical
composite slot. Sleeves consuming flow persistence MUST use the composite
as their primary-model slot; the raw `repeat_sweep_count_5d` and
`sweep_prem_total_5d` go to the meta-labeler ONLY.

## 8. Cross-LOCK conflicts (HIGH visibility list)

The following strategies are AT CAP under current designs:

| Strategy | Sleeve | Slots used | Slack |
|---|---|---|---|
| 001 B3-CapRev-4Stack | B3 | 5 | 0 |
| 004 DISP-ShortCorr-4Stack | DISP | 5 | 0 |
| 012 TS-VRP-Calendar | D | 5 | 0 |

Any 6th-feature variant of these strategies requires formal LOCK-017
amendment.

## 9. Revoke / amend conditions

Amendment requires Board ratification. The ≤5 cap may be revisited if and
only if OptionsRR's effective sample-size-per-CPCV-fold materially exceeds
AFML Ch. 11 thresholds for higher-dimensional primary models (currently
not the case at 252d × 23 tickers).

## 10. References

- AFML (López de Prado 2018), Ch. 3 (meta-labeling), Ch. 11 (CPCV),
  Ch. 12 (DSR)
- LOCK-004 (Hypothesis Agent firewall)
- LOCK-006 (Regime label / MarketState)
- LOCK-008 (Discovery Swarm reproducibility)
- LOCK-016 (Visual-only demotion list; §4 parity test referenced in §4
  above)
- Memo §LOCK-015 (Promotion gate — consumes meta-labeler output for
  sizing; pending repo ratification under a future LOCK slot)

## Triage corrections vs memo §LOCK-014

1. **Citation fix.** Memo cited "AFML Ch. 3" only for the ≤5-feature rule.
   Ch. 3 covers labeling and meta-labeling architecture — not a
   feature-count rule. Corrected grounds: Ch. 3 (meta-labeling) + Ch. 11
   (CPCV) + Ch. 12 (DSR).
2. **Per-sleeve feature register.** Memo did not require enforcement
   tracking. Triage flagged DISP and TS-VRP-Calendar both hit exactly 5
   with zero slack; `feature_slots.yml` + linter make compliance
   enforceable rather than aspirational.
3. **Composite-feature slot rule clarified.** Memo §LOCK-011's
   `s_flow_persist_score` is one slot; sub-features → meta-labeler only.

## Signatures

- Auditor: Charles Lyding
- Tester:  Lead-Platform (pytest tests/strategies/test_lock_017_validator.py)
- Risk:    Charles Lyding
