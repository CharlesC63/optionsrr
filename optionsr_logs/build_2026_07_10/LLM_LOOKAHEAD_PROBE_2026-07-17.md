# LLM parametric-look-ahead control — post-cutoff subsample + parametrization robustness (GAP 6)

- Generated (UTC): `2026-07-17T23:50Z`
- Repo HEAD: `d1c77a551bd982b079f8641c23c3e2ec86d328c7`
- Harness: `optionsr.agents.research.lookahead` via `scripts/research/llm_lookahead_probe.py`
- Cutoff config: `config/model_knowledge_cutoffs.yaml` (NOT the operator-only registry)

> **Scope (honest).** This is a DETECTION / REPORTING control, NOT proof of the
> absence of LLM parametric look-ahead. A clean result narrows, it does not close,
> the gap. The probe never advances a survivor, never writes a gate verdict, and
> touches no `lib/afml` gate constant (LOCK-027). It reads campaign `per_trial`
> blocks (P-1) READ-ONLY and never re-touches the lake. It is COMPLEMENTARY to the
> P-6 shuffled/shift leakage probes (`LEAKAGE_PROBES_2026-07-17.md`) — those test
> signal-decorrelation, this tests memorization specifically.

## Cutoff sourcing / fail-loud

The generating model is `claude-fable-5` (registry `claude_models.hypothesis_agent.primary`,
fallback `claude-opus-4-8`). No knowledge-cutoff date is sourceable for
`claude-fable-5`, so its config entry is `null` (《confirm》 pending) and the probe
REFUSES to run for it without an explicit `--cutoff` — it never invents a date:

```
$ llm_lookahead_probe.py --artifact-path CAMPAIGN-CAMP-fbf485b4d7cb49db.json --model-id claude-fable-5
FAIL-LOUD: model 'claude-fable-5' has no sourced knowledge_cutoff in config/model_knowledge_cutoffs.yaml (《confirm》 pending); pass --cutoff YYYY-MM-DD to run the probe
exit=2
```

The fallback `claude-opus-4-8` carries a conservative, self-reported-but-UNCONFIRMED
`2026-01-31` value (loud-flagged in every report until the operator confirms it).

## RUN — real campaign `CAMP-fbf485b4d7cb49db` (edge `GEN-ivstress-pcs-01`)

This is today's real armed-tick campaign for the `GEN-ivstress-pcs-01` edge (the same
edge id as manifest entry `CAMP-6b6a0dc05fcd4eca`), a POWERED grid: disc window
`2016-07-05 … 2025-02-14`, OOS window `2025-04-21 … 2026-04-20`. Literal output
(`--model-id claude-opus-4-8`, config cutoff `2026-01-31`, gate cell threshold `95.0`):

- **Probe 1 (post-cutoff subsample): `CLEAN`** (memorization_suspected: `False`)
  - Boundary: events dated > `2026-01-31` are POST-cutoff.
  - Reason: PRE-cutoff Sharpe `0.0055` < `1.0` — nothing ship-worthy on seen data to
    have been memorized. (POST performance is in fact worse, but the guard correctly
    declines to call an edge that was never strong PRE a "memorization" case.)

  | metric | PRE-cutoff | POST-cutoff |
  | --- | --- | --- |
  | n_events | 1273 | 46 |
  | mean net-PnL | 0.3213 | -20.0257 |
  | net Sharpe | 0.0055 | -0.8352 |
  | DSR | 0.1503 | 0.0739 |
  | hit-rate | 0.7863 | 0.7609 |
  | underpowered | False | True |

- **Probe 2 (parametrization robustness): `ROBUST`** (brittle: `False`)
  - Peak mean net-PnL `4.4006` at `thr=90.0`; `1` of `3` neighbouring thresholds retains
    `>= 0.5x` it (`thr=70.0` retains `0.683`) => degrades across the neighbourhood, not an
    isolated hand-picked spike.

  | setting | n_events | mean net-PnL | net Sharpe | retained |
  | --- | --- | --- | --- | --- |
  | thr=70.0 | 6063 | 3.0052 | 0.1230 | 0.683 |
  | thr=80.0 | 4213 | -0.8765 | -0.0283 | -0.199 |
  | thr=90.0 | 2283 | 4.4006 | 0.1093 | 1.000 |
  | thr=95.0 | 1319 | -0.3883 | -0.0067 | -0.088 |

## RUN — small-n real campaign `CAMP-2839de0851a4447f` (edge `GEN-skewrich-putcredit-h2-01`)

The task-anticipated small-n case (gate cell threshold `0.03`, 5 pooled events, all dated
`2021 … 2025-08`, all PRE the `2026-01-31` cutoff):

- **Probe 1: `UNDERPOWERED`** (memorization_suspected: `None`) — "subsample too small to
  distinguish decay from noise (pre n=5 < 30; post n=0 < 30); reporting UNDERPOWERED, NOT
  an all-clear". This is the honest outcome, reported verbatim — a `None` flag (unknown),
  never a false `False` (clean).
- **Probe 2: `NO_POSITIVE_EDGE`** — peak mean net-PnL `-1.0899` <= 0 across all 4 grid
  thresholds; there is no positive edge to be brittle about.

## Reproduce

```
PYTHONPATH=src python scripts/research/llm_lookahead_probe.py \
  --artifact-path optionsr_logs/research/artifacts/CAMPAIGN-CAMP-fbf485b4d7cb49db.json \
  --model-id claude-opus-4-8 \
  --out-json <scratch>/report.json --out-md <scratch>/report.md
```
