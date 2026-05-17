# Signal Sleeve Catalog — The 6 Canonical Signal Sleeves

> Source: `OptionsRR_CLAUDE_MANUAL.md` §2. **RULE.** Signal sleeves are feature/signal modules, not strategies. They never trade. They produce features and primary-model probabilities that the 12 strategy sleeves consume.

## The roster

| ID | Signal family | Horizon | Rating | Key UW endpoints | Feeds strategy sleeves |
|---|---|---|---|---|---|
| **S-IV** | IV-surface state (ORATS) | swing (2+ wk) | ★★★★★ | ORATS `Summaries` + `Cores` + `Strikes` + `Monies Implied` | A, A2, B1, D |
| **S-FLOW** | Aggressive flow (strict filters) | 1–5 days | ★★★★ | `/option-trades/flow-alerts`, `/screener/option-contracts`, `/stock/{ticker}/flow-recent` | A, A2, B1, QB |
| **S-GEX** | GEX dealer positioning | all horizons | ★★★★★ | `/stock/{ticker}/spot-exposures/strike`, `/greek-exposure/strike` | I39, I78, 0DTE, A, A2, M (regime) |
| **S-NETP** | Net premium / market tide | 5min – daily | ★★★ | `/net-prem-ticks`, `/market-tide` | I39, I78, 0DTE, M |
| **S-DP** | Dark pool confirmation | 1–5 days | ★★ | `/darkpool/recent`, `/darkpool/{ticker}` | B1, QB, A2 (confirming) |
| **S-SM** | Smart money (insider + congress) | swing (2+ wk) | ★★★ | `/insider/transactions`, `/congress/recent-trades` | A, B1 (fundamental quality filter) |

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
