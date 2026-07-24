# LOCK-035 amendment 003 — R5 payoff-transport family registration + pre-run rails

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to make LOCK fixes (SESSION-19, 2026-07-23: "I give you authority for
fixes including lock fixes. please fix."), acting on the Fable-5 institutional
audit (`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`,
Recommendation R11(a)). Ratified under that delegation via the am-002/am-003
ceremony (moved into `optionsr_logs/decisions/`, sha256 appended to
`lock_manifest.txt` in the same commit).

**Amends:** LOCK-035 (`optionsr_logs/decisions/LOCK-035_generated_family_multiplicity.md`).

**Supersedes:** the staging draft
`optionsr_logs/decisions/_staging/LOCK-035-am-DRAFT-r5-payoff-transport.md`,
which is REMOVED in the ratifying commit. Its §Purpose / §Declaration /
§Non-binding default / §Cemetery text is carried forward below in substance;
§3–§5 are new.

**Amendment sequence note:** amendment 001 (tainted pre-DF-1 trial disposition)
and amendment 002 (sigma_SR units + DSR disclosure) are allocated to sibling
items in the same governance-remediation tranche. This is 003.

---

## §1 — Multiplicity registration (carried forward from the draft)

- **ONE pre-registered family:** the `underlying_features.idio_vol_21d` anchor
  (Cao & Han 2013; LOCK-048 am-002 A1b, bars-derived local feature). Not a grid
  — a single trigger family, per the LOCK-035 "one family, not a grid" rule.

- **Exactly ONE alpha trial:** the defined-risk **transport structure** (default
  `iron_condor`, the `structure:` key of `config/payoff_transport.yaml`; a credit vertical is
  config-selectable). This is the single hypothesis the trial + family ledgers
  count for R5. The driver (`scripts/run_r5_payoff_transport.py`) invokes
  `scripts/log_trial.py --increment` EXACTLY ONCE for this trial; the rail is
  pinned by the assertion `text.count("--increment") == 1` in
  `tests/agents/research/test_payoff_transport_rails.py`.

- **The delta-hedged mid-quote baseline is a CONTROL / reference**, classified
  under the controls-and-conditioners rule: it consumes **NO standalone alpha
  trial** and triggers **NO ledger increment**. It is a zero-cost, mid-quote,
  static-at-entry-hedge-to-expiry ATM straddle that reproduces the SIGN (not the
  daily-rebalanced Sharpe>2 magnitude) of the academic delta-hedged idio-vol
  result, emitted only to contextualise the transport contrast.

## §2 — Non-binding default (carried forward from the draft)

R5 ships **report-only**. `config/payoff_transport.yaml` sets
`report_only: true` and `binding: false`. The survival descriptor is inert
report text: nothing reads it into any gate, Board promotion, cemetery, or
registry path. The four-metric ship-rule constants (AUC ≥ 0.55, path-IC ≥ 0.04,
DSR > 0.95, Sharpe > 1.0) in `src/optionsr/lib/afml/gates.py` (LOCK-027) are
UNTOUCHED and the descriptor thresholds are methodology DATA in the YAML, never
gate constants.

Recorded correction to the audit's reading: `binding: false` is not what holds
R5 non-binding. **No production code reads `TransportReport.binding` at all** —
the only reads are in `tests/agents/research/test_payoff_transport.py`
(`grep -n '\.binding' src/` is empty). R5 is
non-binding because no consumer exists. A future amendment that wants R5 to bind
must WIRE a consumer; flipping the YAML flag alone is a no-op.

## §3 — NEW: an empty panel is a DATA FACT, not a negative result

Before this amendment the descriptor vocabulary was
`{SURVIVES | ATTENUATED | DOES_NOT_TRANSPORT}` and
`survival_descriptor` returned `DOES_NOT_TRANSPORT` whenever the full-cost
transport row was absent
(pre-amendment: the `if full_cost_row is None: return "DOES_NOT_TRANSPORT"`
short-circuit in `_survival_descriptor`,
`src/optionsr/agents/research/payoff_transport.py`). An
empty panel — zero priced trigger events — was therefore reported as a
substantive negative on the single most decisive open experiment in the backlog.

The vocabulary becomes `{SURVIVES | ATTENUATED | DOES_NOT_TRANSPORT | INCONCLUSIVE}`.

**Binding rule.** A transport report with no full-cost row, or with zero events
on either the transport or the baseline leg, is labelled **INCONCLUSIVE**. No
transport claim is made in either direction, and
`render_transport_markdown` emits an explicit INCONCLUSIVE banner rather than an
empty list, so an empty run is visible in the Board packet rather than silently
absent.

`survival.min_events` is introduced in `config/payoff_transport.yaml` as
methodology DATA with the value **0**, which reproduces the structural rule above
and nothing more. **0 is the no-op value, not a pre-registration.** Any positive
minimum-event floor is a pre-registration decision and must be set by the §5
run-prereg addendum BEFORE the run, never after. It is deliberately NOT imported
from `gates.STAGE_A_MIN_EVENTS` — methodology data never reads a gate constant
(LOCK-027 §7).

## §4 — NEW: four defects that would have made an R5 run worthless

These are recorded because the Fable-5 audit's R11(a) ("run R5 now — the cheapest
decisive experiment") does not mention the driver at all, and following it
literally would have produced a confident, Board-visible, entirely vacuous
result.

1. **Factor-ticker degeneracy (fatal, silent).** `PayoffTransportSpec.universe`
   defaulted to `("SPY",)`
   (pre-amendment: the `universe: tuple[str, ...] = ("SPY",)` default on both
   `PayoffTransportSpec` and its `from_*` constructor in
   `src/optionsr/agents/research/payoff_transport.py`). SPY is `FACTOR_TICKER`
   (`src/optionsr/ingest/massive_bars/underlying_features.py:191`), and its
   `idio_vol_21d` is pinned to 0.0 by a hard structural tripwire
   (`_check_factor_self_consistency` in `underlying_features.py`, which raises
   unless `np.allclose(idio, 0.0, atol=1e-6)`). With `trigger_op`
   `">"` (`trigger_op: str = ">"` in `payoff_transport.py`) a default run triggers on NOTHING.
   **Resolution:** the degenerate default is removed (`universe` defaults to
   `()`), `PayoffTransportSpec.__post_init__` fails LOUD when neither `universe`
   nor `universe_policy` is supplied, and the driver refuses `FACTOR_TICKER` in
   an explicit universe.

2. **The driver could not express a non-SPY universe.** Its argparse exposed only
   `--threshold`, `--coverage-registry`, `--no-commit`, `--no-increment`.
   **Resolution:** `--universe` / `--universe-policy` (mutually exclusive, one
   REQUIRED) and `--dry-run` are added.

3. **The DF-1 honest data-gate was bypassed.** `run_payoff_transport` reaches the
   lake exclusively through `EdgeCampaignRunner.price_discovery_panel`
   (the sole `runner.price_discovery_panel(hypothesis, discovery_window)` call in
   `payoff_transport.py`), and `price_discovery_panel` does NOT call
   `_materialization_block` — that call lives only inside `run()`
   (the `_materialization_block` call inside `EdgeCampaignRunner.run` in
   `src/optionsr/agents/research/campaign_runner.py`). The driver did call
   `runner.run(...)` but AFTER the transport report and discarded its result.
   R5 could therefore price a panel off a partially-materialized dataset while
   the honest gate's BLOCKED verdict was computed and thrown away.
   **Resolution:** the driver runs `runner.run(...)` FIRST, binds the result, and
   ABORTS before computing any transport report if
   `CampaignResult.status != "ok"` (`blocked_on_data`,
   `src/optionsr/agents/research/edge_backlog.py:75`).

4. **Local-cache collision.** `orats_lake` cache paths default to a CWD-RELATIVE
   `data/cache/orats_lake` (`src/optionsr/data/orats_lake.py:461` and `:563`;
   `src/optionsr/ingest/orats/paths.py:51`). R5 writes no S3 object, but it does
   mirror parquet into that directory. **Resolution:** §5 R4 below.

## §5 — NEW: R5 may not run until these preconditions hold

R5 is NOT authorised to run by this amendment. It is authorised to run once ALL
of the following hold, each verified and recorded in a run-prereg addendum
ratified BEFORE the run:

| # | Precondition |
|---|---|
| R1 | The `underlying_features` v=2 derivation (LOCK-048 am-004) has completed and `config/data_coverage.yaml:171` no longer reads `status: pending-first-derivation` (the DF-5 registry reconciliation has stamped coverage). |
| R2 | An independent read-only probe confirms `idio_vol_21d` is non-null for the pre-registered universe across the discovery window, run with the cache BYPASSED (`cache_dir=None`, the DF-1 idiom). |
| R3 | The trial-ledger divergence between branches is resolved, so the working-tree `optionsr_logs/trial_manifest.json` is at or ahead of every durable `research-evidence` ref, and `scripts/log_trial.py --increment` cannot repoint a shared ref backwards. |
| R4 | The run is executed from a checkout whose CWD is NOT the live derivation's `--lake-cache` target. |
| R5 | The run parameters below are PINNED in the run-prereg addendum and hashed into `lock_manifest.txt` before the campaign starts. |

**Run parameters that MUST be pinned by the R5 addendum and are NOT decided here:**
the universe (which must exclude `FACTOR_TICKER`), the `idio_vol_21d` trigger
threshold and the method by which it is chosen, `survival.min_events` (§3), and
whether `survival.attenuation_sharpe_ratio` remains at the already-shipped
`0.5` (the `survival.attenuation_sharpe_ratio` key of
`config/payoff_transport.yaml`). The already-shipped value is left
UNTOUCHED by this amendment precisely so that it remains a value chosen before
any data was seen; re-pinning it is itself a pre-registration act and must happen
in the addendum, before the run, never after a rehearsal.

Honesty note to be carried into the R5 report: the runner supports a scalar
threshold or a pre-registered grid, not the cross-sectional quintile sort Cao &
Han actually use. An absolute threshold is a PROXY for that sort, so a null
result is weaker evidence against Cao–Han than a positive result is for it. This
sentence is mandatory in the R5 report.

## §6 — Cemetery

`data/cemetery.parquet` carries no moratorium on `idio_vol_21d` /
`R5-idio-vol-transport` at ratification time; the driver re-checks and aborts if
one exists before any campaign runs
(the cemetery-moratorium precheck in `scripts/run_r5_payoff_transport.py`).

## §7 — Code landing in the ratifying commit

- `src/optionsr/agents/research/payoff_transport.py` — `INCONCLUSIVE` label;
  `universe` default `("SPY",)` → `()` on the dataclass and on `from_config`;
  `__post_init__` empty-universe tripwire; `survival_descriptor` INCONCLUSIVE
  branch + `survival.min_events`; `render_transport_markdown` INCONCLUSIVE banner.
- `scripts/run_r5_payoff_transport.py` — `--universe` / `--universe-policy` /
  `--dry-run`; `FACTOR_TICKER` refusal; DF-1 gate BEFORE the transport report.
- `config/payoff_transport.yaml` — `survival.min_events: 0`; staging-draft
  reference re-pointed at this amendment.
- `tests/agents/research/test_payoff_transport.py`,
  `tests/agents/research/test_payoff_transport_rails.py` — updated for the
  explicit-universe contract and the fourth descriptor label.

Nothing here touches `src/optionsr/lib/afml/gates.py`, the four-metric ship rule,
`config/ship_rule.yaml`, `models/registry.yaml`, the cemetery, or any promotion
path.
