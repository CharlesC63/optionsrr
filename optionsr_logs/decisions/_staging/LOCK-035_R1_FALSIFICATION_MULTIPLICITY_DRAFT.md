# LOCK-035 (DRAFT — R1 falsification battery / family-wise multiplicity) — OPERATOR-ONLY

> **STAGING DRAFT.** This lives under `optionsr_logs/decisions/_staging/` and is NOT
> a ratified decision. `optionsr_logs/decisions/**` is operator-only; only the
> operator promotes a `_staging` draft into a numbered `LOCK-NN.md`. No code path
> reads this file.

## Summary

R1 adds a **falsification-audit harness**
(`src/optionsr/agents/research/falsification_audit.py`) that runs the pipeline's
own selection + gate machinery over **five seeded synthetic NULL environments**
(white-noise, regime-switching vol, bid-ask-bounce placebo, zero-alpha factor,
GARCH(1,1)) and produces a **Bonferroni-corrected family-wise falsification
verdict**. It is wired into `loop.py` at the ADVANCE branch, **report-only and
config-gated**, behind two `LoopConfig` seams that both default inert.

## D1 — A control, not an alpha trial (no ledger increment)

The falsification battery **consumes NO standalone alpha trial** and increments
**NEITHER the trial ledger NOR the generated-family ledger**. It proposes no
strategy, writes no campaign artifact, and touches no manifest. This mirrors the
architectural rationale of the P-6 leakage probes
(`scripts/research/leakage_probes.py:318` — "a null probe cannot advance a trial
ledger"): the audit only READS the locked gate (`stage_b_gate`,
`delta1_oos_verdict`) on synthetic winners and records a diagnostic verdict.

## D2 — Internal Bonferroni K=5 family-wise correction

Within the audit, the family is the **K=5 null environments**. The family-wise
budget is `alpha_fw = nominal_alpha / K` (default `0.05 / 5 = 0.01`). Per
environment, the audit draws `M` replications of `N` candidate series, selects
the in-sample-Sharpe winner, and evaluates it on a **disjoint** out-of-sample
window through the real gate; `FPR_e = clears / M`. An environment is
**FALSIFIED** iff a one-sided binomial test rejects `H0: FPR_e ≤ alpha_fw` at the
0.05 level (the observed clear-rate is significantly ABOVE the family-wise
budget). The pipeline is FALSIFIED iff **any** environment is falsified.

The winner's `(1 - alpha_fw)` empirical OOS-Sharpe quantile vs `SHIP_SHARPE_MIN`
is recorded as a **secondary readout** only. **Open — operator to confirm which
statistic is BINDING** when/if the flag is flipped: the primary `FPR_e` vs
`alpha_fw` binomial test, or the winner-quantile readout.

## D3 — Constant-edge / Sharpe+DSR-only placebo gate

Synthetic null series carry no natural edge, so the gate is fed a **constant**
`edges` array. Per LOCK-027 `_constant_edge`, this makes AUC and path-IC
N/A-by-design, collapsing the advancement legs to the **Sharpe + DSR** pair — the
correct reading for an edge-less null. The mandatory `binom_p` for
`delta1_oos_verdict` is synthesized as a **one-sided drift-null binomial** on the
winner's OOS win-rate against the in-sample drift null (`drift_null_prob`), so a
genuine null (OOS win-rate ~ IS win-rate) yields `binom_p ~ 0.5` and never trips
the binomial leg. `gates.py` is imported and CALLED read-only, never edited
(LOCK-027: gate constants live ONLY in `gates.py`).

## D4 — Report-only default; binding is a SEPARATE operator flip

- `LoopConfig.falsification_audit_fn` defaults `None` and
  `LoopConfig.falsification_binding` defaults `False` — every hermetic config is
  byte-identical to pre-R1.
- Production `build_loop_config` wires the fn **report-only**: it computes +
  hash-logs the verdict (a `FALSIFICATION-<cid>.md` record with a `HASHLOG.txt`
  digest, mirroring the auto-promotion record) and attaches it to
  `CycleOutcome.falsification`, but the ADVANCE survivor proceeds to the Board and
  promotes exactly as today.
- Binding is enabled ONLY by the operator setting
  `RESEARCH_FALSIFICATION_BINDING` in `('1','true','yes')` (an exact mirror of the
  `RESEARCH_BOARD_EVERY_CYCLE` pattern). When binding AND a FALSIFIED verdict, the
  survivor is routed to human review (`NEEDS-REVIEW-<cid>.md`), a **non-critical**
  anomaly is recorded, and the Board is NOT consulted. Binding never touches the
  ENABLED flag, the KILL file, the launchd plist, or `models/registry.yaml`.

**Recommended path:** observe the FPR distribution across many report-only cycles
BEFORE binding is ever considered, so over-sensitive defaults cannot falsify the
live pipeline the moment the flag is flipped.

## D5 — Monte-Carlo budget (runs on the live ADVANCE path)

Defaults are concrete and conservative with a **hard wall-clock cap**:
`DEFAULT_N_REPLICATIONS=40`, `DEFAULT_N_FAMILY=8`, series length `630 + 630`
(OOS exceeds `minBTL(N=8, SR*=1.0)` so the deflated clean gate is POWERED),
`DEFAULT_MAX_SECONDS=20.0` checked between environments (on cap:
`timed_out=True`, remaining envs uncomputed — safe while non-binding). Measured
clean run ≈ 0.5 s. A `RESEARCH_FALSIFICATION_REPS` override MAY be added later.
