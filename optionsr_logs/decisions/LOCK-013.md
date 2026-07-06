# LOCK-013 · `scripts/fit_per_ticker_d.py` is sole legal writer to `frac_diff:` blocks
> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

Date: 2026-05-21
Status: ACTIVE

## Decision

`scripts/fit_per_ticker_d.py` is the **sole legal writer** to the `frac_diff:`
block in every `feature_registry/per_ticker/<ticker>.yaml` file.

No sleeve subagent, no signal subagent, no notebook cell, and no manual
operation may populate or modify `frac_diff:` entries outside this script.

This mirrors LOCK-002 (sole-legal-writer for `models/registry.yaml` via
`scripts/promote.py`) and LOCK-011 (sole-legal-writer for the trial manifest
via `scripts/log_trial.py`). Per-ticker `d` is a third write target with the
same shape: auditable, ordering-sensitive, cross-guild-consumed.

### Decision basis (Option ii over Option i)

Two options were considered per `Phase9_blockers_to_Lead-Platform.md`:

| Option | Description | Verdict |
|---|---|---|
| (i) Sleeve subagent re-fits on cold cache | First sleeve writes d; later sleeves consume. Ordering-dependent canonical values. | Rejected |
| (ii) Dedicated `scripts/fit_per_ticker_d.py` | Sole-legal-writer + LOCK pattern. Ordering-independent. Reproducible. | **Chosen** |

Option (i) was rejected because Sleeve A is the template every other strategy
sleeve copies. If Sleeve A writes its own `d` values, every later sleeve copies
that pattern. The first time two sleeves disagree on `d` for a ticker, there is
no LOCK to point to. Option (ii) eliminates that entire class of failure.

## Sole-writer rule

`scripts/fit_per_ticker_d.py` is the only legal caller that writes `frac_diff:`
entries. Any commit that mutates a `frac_diff:` block without the git trailer
`X-Frac-Diff-Fit-By: fit_per_ticker_d.py` is rejected by CI
(`per_ticker_guard.yml`).

Sleeves and signal subagents are **read-only consumers** of `frac_diff:` values.
The clause in the Phase 9 kickoff prompt — "Re-fit only if a ticker has no
entry; otherwise read-only" — applies to the fit script itself (skip already-
populated entries unless `--force` is passed), not to sleeve subagents.

## Fit algorithm parameters (LOCKED)

These parameters are pinned in the script source. Changing them requires a
successor LOCK authored in the same PR as the parameter change.

| Parameter | Value |
|---|---|
| ADF p-value cutoff (`ADF_THRESHOLD`) | `0.01` |
| FFD kernel drop threshold (`FFD_THRESH`, mlfinpy `thresh`) | `1e-5` |
| Search grid | `np.linspace(0.0, 1.0, 41)` — 41 points, step = 0.025 |
| Minimum observations (ADF floor) | `20` |
| Input series | `log(close)` for all price-based features |
| Training window | All history available in canonical ORATS bucket (2015-01-01 onwards) |

### Why these parameters

- **ADF cutoff 0.01**: matches AFML §5.5 worked example (López de Prado).
- **FFD thresh 1e-5**: standard mlfinpy default; smaller threshold = wider
  window = more memory preserved. Consistent with AFML recommendation.
- **Grid linspace(0, 1, 41)**: step = 0.025 gives resolution sufficient for
  distinguishing materially different memory-preservation levels without
  over-fitting to ADF noise at 0.001 increments.
- **log(close)**: the standard non-stationary input for price-based indicators.
  EMA bands, Bollinger bands, pivot levels, and flow signals (f8, f9) are all
  downstream of price; fitting `d` on log(close) ensures the differenced input
  to any of these features is stationary.

## Universe binding

`frac_diff` values are valid **only** for the `universe_version` field recorded
in the same per-ticker YAML. If `config/universe.yaml` is re-locked (LOCK-009
mutation), the fit script MUST be re-run and all per-ticker YAMLs updated to
reflect the new universe version. Stale `frac_diff` entries (mismatched
`universe_version`) are rejected by `scripts/per_ticker_lint.py`.

Current universe version at authoring: `v1-2026-05`
(LOCK-009 sha256 `36fd08f8bb7fec1d01284693daebf734544e3794bd80b826d4cbe3db9ff2cf1e`,
post PR-Q.0.4 `data_status` update).

## Data dependency

The fit script reads close-price parquet files from the canonical ORATS bucket
(LOCK-012): `s3://optionsrr-orats-569016464204/historical/{ticker}/`.

PR-Q.0.3 fits 79 tickers (those available post-migration in PR-Q.0.4).
The 34 remaining LOCK-009 universe tickers (SPY, QQQ, NVDA, TSLA, AAPL, MSFT,
AMZN, GOOGL, META, GLD, TLT, USO, UUP, UVXY, VXX, BRKB, HD, JPM, MSTR,
SMCI, UNH, V, XOM, IWM, XLB, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV, XLY)
will be fitted in a gap-fill PR after Lead-Infra's PR-Q.0.2 lands the
backfill for those tickers.

## CI enforcement

`scripts/per_ticker_lint.py` is the CI guard. It validates:
- Schema correctness of every `frac_diff:` entry (Pydantic model `FracDiffEntry`)
- ADF p-value ≤ `adf_threshold` (cross-validated at lint time)
- `d` bounds [0.0, 1.0]
- `universe_version` consistency
- Empty `frac_diff: {}` is valid (tickers awaiting fit)

The CI workflow `per_ticker_guard.yml` runs `per_ticker_lint.py` on every PR.
Any PR that modifies `frac_diff:` blocks without the git trailer
`X-Frac-Diff-Fit-By: fit_per_ticker_d.py` fails the check.

## Evidence

- `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Platform.md` (Blocker 3)
- `optionsr_logs/handoffs/Phase9_LeadPlatform_unblock_kickoff_prompt.md`
- LOCK-002 (sole-legal-writer precedent: `scripts/promote.py` → `models/registry.yaml`)
- LOCK-011 (sole-legal-writer precedent: `scripts/log_trial.py` → trial manifest)
- LOCK-012 (canonical ORATS bucket: `optionsrr-orats-569016464204`)
- LOCK-009 (universe binding: `config/universe.yaml` sha256)
- `src/optionsr/lib/afml/frac_diff.py` (underlying FFD + ADF implementation)
- `scripts/per_ticker_lint.py` (validation schema; `FracDiffEntry` model)

## Revoke conditions

Revoke only if the frac_diff fit algorithm is fundamentally replaced (e.g.,
a Bayesian stationarity test supersedes ADF). A successor LOCK must be authored
in the same PR as the algorithm change. The sole-legal-writer principle
(one script, one write target) must survive any successor mechanism.

## Signatures

- Auditor: Charles Lyding
- Tester:  Lead-Platform (2026-05-21)
- Risk:    Charles Lyding
