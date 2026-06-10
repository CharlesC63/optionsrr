# Signal Sleeve Catalog — The 6 Canonical Signal Sleeves

> Source: `OptionsRR_CLAUDE_MANUAL.md` §2, as re-chartered by **LOCK-034 D3** (2026-06-10).
> **RULE.** Signal sleeves are feature/signal modules, not strategies. They never trade.
> They produce features that the holding-period books' systems consume
> (`docs/sleeves/catalog.md`).

## Chartered role (LOCK-034 D3) — the division of labor

All six signal sleeves are **options-data** sleeves. The strategy systems are
**stock-action** primaries (they decide direction). The signal sleeves decide everything
direction cannot:

| Layer | Data | Decides |
|---|---|---|
| System primary | stock action | **WHERE/WHEN** — directional trigger + entry zone |
| Meta-labeler + signal sleeves | options data | **IF** — take or skip the trigger (IV rank/percentile, term slope, skew, GEX regime, flow) |
| Structure policy | options data | **HOW** — cheap IV → debit/long premium; rich IV → spreads/credit; strike deltas; DTE |
| Bet sizing | both | **HOW MUCH** — fractional Kelly on meta-labeler probability |

There is deliberately NO stock-technical signal sleeve: the indicator layer
(`optionsr.indicators.tos` / `.tsp`) already is the stock-action feature surface.

**Unusual Whales forward-capture mandate:** UW has no historical API. The five UW sleeves
(S-FLOW, S-GEX, S-NETP, S-DP, S-SM) are capture-dependent — from the day the subscription
resumes, every consumed endpoint is forward-captured to the lake (0DTE capture-store
pattern) so UW features become backtestable with time. Until then they are
blocked-on-data for backtests; S-IV (ORATS) is fully live against the lake.

## The roster

| ID | Signal family | Horizon | Rating | Key UW endpoints | Feeds strategy sleeves |
|---|---|---|---|---|---|
| **S-IV** | IV-surface state (ORATS) | swing (2+ wk) | ★★★★★ | ORATS `Summaries` + `Cores` + `Strikes` + `Monies Implied/Forecast` | H2, H3 (IF + structure policy); H1 (structure policy) |
| **S-FLOW** | Aggressive flow (strict filters) | 1–5 days | ★★★★ | `/option-trades/flow-alerts`, `/screener/option-contracts`, `/stock/{ticker}/flow-recent` | H1, H2 (IF) |
| **S-GEX** | GEX dealer positioning | all horizons | ★★★★★ | `/stock/{ticker}/spot-exposures/strike`, `/greek-exposure/strike` | H0 (primary context), H1–H3 (regime gate) |
| **S-NETP** | Net premium / market tide | 5min – daily | ★★★ | `/net-prem-ticks`, `/market-tide` | H0, H1 (IF) |
| **S-DP** | Dark pool confirmation | 1–5 days | ★★ | `/darkpool/recent`, `/darkpool/{ticker}` | H1, H2 (confirming only) |
| **S-SM** | Smart money (insider + congress) | swing (2+ wk) | ★★★ | `/insider/transactions`, `/congress/recent-trades` | H2, H3 (quality filter) |

## Signal-sleeve directory layout

Parallel to strategy sleeves:

```
src/optionsr/signals/
  S_IV/    S_FLOW/    S_GEX/    S_NETP/    S_DP/    S_SM/
```

Every signal sleeve contains:

```
signals/<ID>/
  __init__.py
  client.py          # thin UW client, only that sleeve's allowed endpoints
  features.py        # the feature computations this sleeve owns
  spec.yaml          # which endpoints, what horizons, what filters
  tests/
```

## Import rules — RULE

A strategy sleeve **may** import from `src/optionsr/signals/` but **never** from another strategy sleeve. A signal sleeve **may not** import from any strategy sleeve at all. CI enforces this via `import-linter`.

The full import contract chain:

```
agents → sleeves → signals → indicators → validation → data → lib
```

Each arrow is one-way only. Reverse imports are CI failures.

## Data sources by sleeve

- **S-IV** is the only signal sleeve that calls ORATS. All other signal sleeves call Unusual Whales.
- **S-IV** is the canonical source of IV-surface features for swing sleeves. Don't duplicate IV-surface features in other sleeves.
- **S-GEX** and **S-NETP** are the canonical intraday positioning signals. I39/I78/0DTE consume both.
- **S-DP** and **S-SM** are confirmation-grade (★★ and ★★★). Use them as filters or boost-features, not as primary triggers.
