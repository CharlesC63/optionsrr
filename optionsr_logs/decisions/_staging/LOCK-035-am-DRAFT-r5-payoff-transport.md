# LOCK-035 amendment (DRAFT) — R5 payoff-transport family registration

> STATUS: **DRAFT — STAGING ONLY.** `optionsr_logs/decisions/**` is
> operator-only. This draft lives in `_staging/` and wires NOTHING today; it
> requires operator ratification to move into `optionsr_logs/decisions/` and
> take effect. No agent may promote it.

## Purpose

Register the R5 payoff-transport campaign against the LOCK-035 multiplicity
ledgers so its multiple-testing surface is accounted honestly.

## Declaration

- **ONE pre-registered family:** the `underlying_features.idio_vol_21d` anchor
  (Cao & Han 2013; LOCK-048 am-002 A1b, bars-derived local feature). Not a grid
  — a single trigger family, per the LOCK-035 "one family, not a grid" rule.

- **Exactly ONE alpha trial:** the defined-risk **transport structure** (default
  `iron_condor`; a credit vertical is config-selectable). This is the single
  hypothesis the trial + family ledgers count for R5. The driver
  (`scripts/run_r5_payoff_transport.py`) increments the standalone trial ledger
  (`scripts/log_trial.py --increment`) EXACTLY ONCE for this trial.

- **The delta-hedged mid-quote baseline is a CONTROL / reference**, classified
  under the controls-and-conditioners rule: it consumes **NO standalone alpha
  trial** and triggers **NO ledger increment**. It is a zero-cost, mid-quote,
  static-at-entry-hedge-to-expiry ATM straddle that reproduces the SIGN (not the
  daily-rebalanced Sharpe>2 magnitude) of the academic delta-hedged idio-vol
  result, emitted only to contextualise the transport contrast.

## Non-binding default

R5 ships **report-only**. `config/payoff_transport.yaml` sets `report_only: true`
and `binding: false`. The survival descriptor
({SURVIVES | ATTENUATED | DOES_NOT_TRANSPORT}) is inert report text: nothing
reads it into any gate, Board promotion, cemetery, or registry path. The
four-metric ship-rule constants (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95,
Sharpe > 1.0) in `src/optionsr/lib/afml/gates.py` (LOCK-027) are UNTOUCHED and
the descriptor thresholds are methodology DATA in the YAML, never gate constants.

Flipping `binding: true` — wiring the transport verdict into any consumer — is
reserved for a FUTURE operator LOCK amendment and is out of scope for the build
that introduced this draft.

## Cemetery

`data/cemetery.parquet` carries no moratorium on `idio_vol_21d` /
`R5-idio-vol-transport` at draft time; the driver re-checks and aborts if one
exists before any campaign runs.
