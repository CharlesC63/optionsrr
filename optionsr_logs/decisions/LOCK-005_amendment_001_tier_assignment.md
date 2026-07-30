# LOCK-005 amendment 001 — explicit tier assignment keys + XSP entry + default_tier

Date: 2026-07-30
Status: RATIFIED on operator merge of the staging PR (`ratify/costs-tier-xsp-default`).
Authority: operator ruling 2026-07-30 (in-session: recommendation accepted, "proceed"),
per `config/costs.yaml:3` ("edited only via PR + LOCK approval"). LOCK-005
(`optionsr_logs/decisions/LOCK-005.md:7`) locks the file's STRUCTURE and gives
numeric revisions a successor-LOCK recipe; this change is structural (three
membership keys, zero numeric revisions), for which LOCK-005 prescribes no
recipe — this record IS the successor record for that structural addition,
recording old and new side-by-side in the same spirit.

## What changes (no numeric constant changes)

LOCK-005 locked the slippage structure; this amendment adds three membership
keys to the slippage block and re-tiers exactly one name (XSP) via membership.
Every `half_spread_cents_per_contract` / `max_spread_cents` value is unchanged.

| Surface | OLD (pre-2026-07-30) | NEW |
|---|---|---|
| Flat fallback for undeclared tickers | `large_cap` (2.5c) — EMERGENT, hardcoded in `half_spread_dollars`, written for the pilot sector-ETF population | `default_tier: mid_cap` (5.0c) — DECLARED in config; the file's own "universe baseline" tier |
| Pilot ETF roster (DIA, IWM, XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV, XLY) | large_cap via silent fallback | large_cap via explicit `large_cap.tickers` — pricing UNCHANGED |
| XSP (canary underlying) | large_cap 2.5c via silent fallback | mid_cap 5.0c via `mid_cap.tickers` |
| Mega-cap 9 (SPY, QQQ, AAPL, MSFT, NVDA, AMZN, META, GOOGL, TSLA) | mega_cap 1.0c | UNCHANGED |
| Every other ticker (~12,239 names: the 12,252-name economics-screen universe minus the 13 declared above; XSP counted separately) | large_cap 2.5c | mid_cap 5.0c |

## Measured before/after (population: per-contract per-leg half-spread, iv_rank multiplier 1.0)

Re-priced names: half-spread $2.50 -> $5.00 per contract per leg (+$2.50).
A 2-leg defined-risk round turn (4 leg-crossings): slippage component
$10.00 -> $20.00 per contract (+$10.00). Population caveat: that is the
generic 4-crossing figure; the PR-SIM-01 sims settle mark-to-intrinsic and
charge NO exit cost on intrinsic expiry (`sim_helpers.py:19-23`), so their
realized delta for a held-to-expiry 2-leg is entry-only: +$5.00/contract.
Unchanged: mega_cap 9 ($1.00/leg), pilot roster 13 ($2.50/leg). XSP:
$2.50 -> $5.00/leg.

## Evidence basis (derive-and-propose; operator set the disposition)

- XSP width band $0.05–0.15 => half-spread 2.5c–7.5c
  (`optionsr_logs/memos/COMPLETION_PLAN_2026-07-30_v2_audited.md:117-119`,
  planning estimate, not lake-measured). Option B (mid of band = existing
  mid_cap constant) selected by the operator; revisit with measured TCA
  `arrival_quotes` rows once canary cycles produce them.
- Default-tier population fact: the 2.5c fallback described the pilot
  sector-ETF population (pre-change docstring, `git show
  4352705:src/optionsr/sleeves/_common/sim_helpers.py` lines 163-165); the
  economics screen runs over all 12,252 ORATS chain-bearing tickers
  (`config/data_coverage.yaml:46`). Full derivation:
  `optionsr_logs/memos/COSTS_TIER_PROPOSAL_2026-07-30.md`.
- Pilot roster source: LOCK-009 v2 tier_1 broad ETFs (SPY/QQQ already
  mega_cap) + all 11 SPDR sector ETFs (`config/universe_v2.yaml`).

## Consequences acknowledged

- Sims and any cost path WITHOUT a per-name width overlay now price undeclared
  names at 5.0c; this is deliberate conservatism — the screen's per-name ORATS
  width overlay remains the empirically-grounded friction path for the 12k
  population.
- `tests/sleeves/_common/test_cost_model_tiers.py` pins the ratified state in
  the same commit (XSP mid_cap, default mid_cap, pilot roster large_cap).
- Membership lists extend only by operator PR; duplicate membership fails at
  config load (`CostModel.__post_init__`).
