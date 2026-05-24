# LOCK-016 · Visual-Only Demotion List
Date: 2026-05-24
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-012 (memo-internal numbering)
Methodology basis: AFML Ch. 3 (labeling), Ch. 7 (data-snooping / look-ahead)

> Numbering note: the research memo labels this rule "LOCK-012". In the repo
> `optionsr_logs/decisions/`, LOCK-012 is already taken by the ORATS canonical
> bucket decision (ratified 2026-05-21). This LOCK is therefore filed as
> LOCK-016 in the repo while citing §LOCK-012 of the memo. See PR description
> for the broader memo-vs-repo numbering collision flag.

## 1. Rule

The following indicators are PERMANENTLY BANNED from the OptionsRR feature
store (`feature_registry`):

| Tool | Failure mode |
|---|---|
| **HiLoElite** | Unverifiable specification — proprietary Pine Script with undocumented multi-timeframe lookbacks; implementation drift between backtest and live is guaranteed |
| **SamCloud** | Unverifiable specification — modified Ichimoku with unpublished parameters |
| **SwingLevels** | Look-ahead contamination — confirms swing high at bar T using bars T+1…T+N in visual rendering; causal Python re-implementation diverges by construction |

Any indicator originating from a chart-rendering tool, broker scanner export,
or visual confirmation pattern that cannot meet the parity test in §4 is
automatically demoted under the registry-pattern rule in §5 — no Board vote
required.

## 2. Enforcement

Primary control: `register_feature()` linter in
`src/optionsr/features/registry.py` fires at the moment of registration. Zero
overhead for compliant features; actionable `ValueError` for any prefix-match
or named-tool hit.

Secondary control: PR attestation checklist (see §6).

## 3. Scope

- Applies to: every entry into `feature_registry`.
- Does NOT apply to: human analyst review, discretionary commentary, or
  visualisations consumed outside the model pipeline (e.g. dashboards).

## 4. Parity test (for §5 registry-pattern rule)

An indicator is admissible only if ALL of the following hold:

1. **Causal:** Computed at bar T using only data from bars ≤ T.
2. **Deterministic:** Reproducible bit-exact from raw OHLCV / options / flow
   inputs.
3. **Specified:** Full mathematical / algorithmic specification available; no
   "see vendor docs" hand-waves.
4. **Verifiable:** Two independent implementations match to <1e-6 numerical
   tolerance on a 252-bar sample.

Failure of ANY criterion ⇒ visual-only demotion under §5.

## 5. Registry-pattern rule (founding members + open class)

The three named entries above are the founding membership. Any future
indicator that fails §4 is added to the registry by the feature-store
maintainer via PR, attested under §6. **No Board vote is required** to demote
a non-compliant tool — the rule is on the principle, not the specific list.

Removal from the demotion list requires Board ratification.

## 6. PR attestation checklist

Every PR that calls `register_feature()` must include in its description:

```
LOCK-016 attestation:
- [ ] Feature does not originate from HiLoElite / SamCloud / SwingLevels
- [ ] Feature does not originate from any chart-rendering or scanner tool
- [ ] Feature passes §4 parity test (causal, deterministic, specified, verifiable)
- [ ] Feature name does not begin with `visual_`
```

## 7. AFML basis

Three compounding failure modes are addressed:

- **Look-ahead contamination (SwingLevels).** SwingLevels confirms a swing
  high at bar T using price from bars T+1…T+N in its visual rendering.
  Training labels derived from this visual embed future information; a causal
  Python re-implementation diverges by construction, producing AUC inflation
  that collapses in live trading — the canonical AFML Ch. 7 data-snooping
  failure.
- **Unverifiable specification / implementation drift (HiLoElite, SamCloud).**
  Proprietary Pine Script with undocumented multi-timeframe lookbacks
  (HiLoElite) and unpublished Ichimoku parameters (SamCloud) cannot be
  replicated to parity in a deterministic Python pipeline; feature drift
  between backtest and live is guaranteed.
- **Non-reproducible pipeline contamination (scanner tools).** TOS Scanner
  outputs depend on server-side filtering and refresh latency that cannot be
  replicated. Allowing any scanner export into `feature_registry` breaks
  LOCK-008's reproducibility invariant for the entire Discovery Swarm.

All three risks are regime-independent — the ban is permanent.

## 8. Evidence

- OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-012
- AFML (López de Prado 2018), Ch. 3 (labeling) and Ch. 7 (data-snooping)
- LOCK-008 (Discovery Swarm reproducibility invariant)

## Revoke conditions

This LOCK does not have a revoke condition — the AFML principles it enforces
are timeless. Amendment requires Board ratification per standard governance.

## Signatures

- Auditor: Charles Lyding
- Tester:  Lead-Platform (pytest tests/features/test_lock_016_linter.py)
- Risk:    Charles Lyding
