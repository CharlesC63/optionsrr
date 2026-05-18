# OptionsRR — Claude Code Handoff: PR-E (S-FLOW + first per-ticker writer)

> **Run this on your Mac in the terminal Claude Code CLI** (`claude`), not
> inside VS Code. Two-window discipline: VS Code is your editor; Claude
> Code runs the agentic loop.

---

## Context recap

You are continuing **OptionsRR Phase 7** (signal sleeve build-out).
Five of six signal sleeves are merged on `main`:

| Sleeve  | Features  | Status        | Latest PR |
|---------|-----------|---------------|-----------|
| S_IV    | f1..f5    | merged        | #9        |
| S_GEX   | f6, f7    | merged        | #12       |
| **S_FLOW** | **f8, f9** | **THIS PR** | (new)     |
| S_NETP  | f10, f11  | merged        | #10       |
| S_DP    | f12       | merged        | #11       |
| S_SM    | f13       | merged        | #13       |

This PR-E ships **two things in one branch**:

1. **S_FLOW signal sleeve** — `f8 aggressive_flow`, `f9 vwks`.
2. **First per-ticker writer** — the Phase-7 scaffolding that lets
   signal sleeves emit per-ticker Parquet at `as_of` cadence (the
   `per_ticker_guard` CI check expects this layout to exist for at
   least one sleeve before Phase 8).

Branch name: **`feat/signal-S_FLOW`**.

---

## Hard rules (do not violate)

- Repo: `github.com/CharlesC63/optionsrr` (private).
- Path on disk: `/Users/charleslyding/Documents/Projects/optionsrr`.
- Python: `uv` only. Never `pip`, never `python -m venv` directly.
- Tests: `uv run pytest`. Lint: `uv run ruff check`. Imports: `uv run lint-imports`.
- **Never use `ib_insync`** — always `ib_async`. (Not relevant in this PR but worth re-stating.)
- **Never** import a strategy sleeve from a signal sleeve.
- **Never** import another signal sleeve from a signal sleeve (sleeve isolation).
- Ship rule (gate for any sleeve to be enabled in research): AUC ≥ 0.55 AND path-IC ≥ 0.04 AND DSR > 0.95 AND post-cost Sharpe > 1.0. (Not enforced in this PR — this PR only adds compute paths.)
- Six required CI checks must pass before merge: `lock_integrity` · `contract-compat` · `import_linter` · `registry_guard` · `ship-rule` · `per_ticker_guard`.

---

## Pre-flight (60 seconds)

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git fetch origin
git checkout main
git pull --ff-only origin main
git log --oneline -5
# Expect to see (in some order, most recent first):
#   9382e0e feat(signals): S-SM sleeve ...
#   <hash>  feat(signals): S-GEX sleeve ...
#   c8931cc feat(signals): S-DP sleeve ...
#   08ef782 feat(signals): S-NETP sleeve ...

uv sync                 # confirm lockfile clean
uv run pytest -q        # expect: 442 passed, 7 skipped
git checkout -b feat/signal-S_FLOW
```

Confirm `UW_API_KEY` is set in your environment (or `.envrc`) — you
only need it for **manual** smoke calls; tests must use vcrpy
cassettes / `httpx.MockTransport`.

---

## Part 1 — S_FLOW sleeve

### Feature definitions

**f8 `aggressive_flow`** — signed dollar imbalance of **aggressive**
option trades over a rolling intraday window.

```
f8(ticker, as_of) =
    sum_{t in trades}  side_sign(t) * t.notional  /  sum_{t in trades} t.notional
```

where `trades` are pulled from `/api/option-trades/flow-alerts` (or
`/api/option-contract/{chain}/flow-alerts` joined via
`/api/stock/{ticker}/option-contracts`), filtered to trades with:

- `t.executed_at <= as_of`
- `t.executed_at >= as_of - lookback` (default `lookback=timedelta(minutes=30)`)
- `t.is_aggressive == True` (i.e. crossed the NBBO mid by ≥ 1 tick)

`side_sign(t) = +1` if the trade is buy-side aggressor (lifted offer),
`-1` if sell-side aggressor (hit bid), `0` if ambiguous (drop).

If the denominator is 0 (no qualifying trades), return **`0.0`**.

**f9 `vwks`** — volume-weighted Kyle's-`lambda` slope (price impact per
dollar of signed flow) over the same window.

```
f9(ticker, as_of) =
    cov(dP, signed_dollar_flow) / var(signed_dollar_flow)
```

aggregated over **1-minute buckets** of the same trades feed. `dP` is
the mid-quote change of the **underlying** over the bucket (use the
UW `/api/stock/{ticker}/spot-exposures` feed for spot, or
`/api/stock/{ticker}/option-stock-price-levels` — pick whichever the
allow-list confirms returns a 1-minute spot series; do **not** invent
endpoints).

If `var(signed_dollar_flow) < 1e-6` or there are fewer than 5 buckets,
return **`math.nan`** (NOT 0 — `vwks` is genuinely undefined here,
unlike `aggressive_flow` which has a natural neutral value).

### Endpoint allow-list (confirm before coding)

Before writing any code, **verify these endpoints exist** by reading
the `unusual-whales-api` skill and/or hitting them once with your
`UW_API_KEY` against a benign ticker (e.g. SPY):

```
/api/option-trades/flow-alerts
/api/stock/{ticker}/option-contracts
/api/stock/{ticker}/spot-exposures      # or whichever 1-min spot endpoint actually exists
```

**If an endpoint does not exist, stop and ask** — do not hallucinate.
The allow-list pattern (`UwClient(allowed_endpoints=[...])`) will
reject hallucinations at runtime but will not protect a test fixture
built against a fictional schema.

### Files to add

```
src/optionsr/signals/S_FLOW/
  __init__.py
  client.py          # SFlowClient (thin UwClient wrapper)
  _common.py         # row extraction, side-sign inference, bucketing
  f8.py              # aggressive_flow.compute()
  f9.py              # vwks.compute()
  features.py        # public re-exports
  spec.yaml          # feature card metadata + pitfall_audit

tests/signals/S_FLOW/
  __init__.py
  conftest.py
  test_client.py
  test_features_compute.py
  fixtures/flow_alerts.json
  fixtures/spot_series.json
  cassettes/.gitkeep
```

### Pitfall audit (spec.yaml)

```yaml
pitfall_audit:
  p1_lookahead: APPLIES_HARD_GUARD        # as_of cutoff in extract_rows
  p2_survivorship: NOT_APPLICABLE         # intraday flow
  p5_nbbo_drift: APPLIES_HARD_GUARD       # side_sign uses NBBO at trade time
```

### Test coverage targets

- **f8**: empty payload → 0.0; all-buy-aggressor → +1.0; all-sell-aggressor → −1.0; mixed → hand-computed value matching fixture; `as_of` cutoff respected (trade after `as_of` dropped); `lookback` boundary; ambiguous-side trade dropped.
- **f9**: insufficient buckets → NaN; zero variance → NaN; perfect positive correlation → positive lambda; perfect negative → negative; hand-computed value for a 6-bucket fixture.
- **Client**: allow-list rejection, 401 → `UwAuthError`, 429 → `UwRateLimitError`, cache hit/miss.

Aim for **≥ 40 tests** in this sleeve (S-SM landed 46, S-DP 40, S-NETP 33).

### Coding shortcuts that worked in prior sleeves

- Force `.astype(object)` after `.dt.date` on date-like columns (the
  S-SM gotcha — all-NaT columns stay as `datetime64[ns]` and refuse
  comparison with `datetime.date`).
- Use `int | float` not `(int, float)` in `isinstance` (ruff UP038).
- Avoid Unicode in code (`—`→`-`, `×`→`x`, `σ`→`sigma`, `−`→`-`) — ruff RUF002/003.
- Cache TTL: keep f8 short (60s — flow is highly time-sensitive); f9
  can share the same client cache since it consumes the same payload.

---

## Part 2 — First per-ticker writer

The `per_ticker_guard` CI check currently passes vacuously because no
sleeve emits per-ticker output yet. This PR makes S_FLOW the first
sleeve to write per-ticker Parquet, which exercises the guard's real
code path and unblocks Phase 8.

### Layout

```
src/optionsr/io/
  per_ticker_writer.py     # NEW — shared writer used by all signal sleeves
  __init__.py              # add export
```

### Writer contract

```python
def write_per_ticker(
    *,
    sleeve: str,                  # e.g. "S_FLOW"
    feature: str,                 # e.g. "f8" or "aggressive_flow"
    ticker: str,                  # e.g. "SPY"
    as_of: dt.datetime,           # tz-aware; partition by date(as_of)
    value: float,                 # the scalar feature value
    root: Path,                   # config-provided base dir
) -> Path:
    """Append a single feature observation to the per-ticker Parquet store.

    Layout:
        {root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet

    Returns the path written.

    Idempotency:  if a file already exists at the exact (sleeve, feature,
    ticker, as_of) coordinate, OVERWRITE it (most recent compute wins).
    The per_ticker_guard relies on this — it re-runs the same as_of and
    asserts the value is bit-identical.

    Concurrency:  use a `.tmp` write then `os.replace` for atomicity.
    """
```

### Wire-up

In `src/optionsr/signals/S_FLOW/features.py`, add a sibling
`compute_and_write(...)` convenience that calls `compute(...)` then
`write_per_ticker(...)`. Do **not** make `compute()` itself write —
keep the pure function pure for backtesting.

### Test coverage

- `tests/io/test_per_ticker_writer.py` (≥ 10 tests):
  - Path layout correctness.
  - Idempotent overwrite (same key, different value → file contains new value, no duplicates).
  - Atomic write (no `.tmp` left behind on success; `.tmp` cleaned on simulated mid-write failure).
  - Reading back round-trips the value.
  - Multiple as_of on same date append (each becomes its own `part-{HHMMSS}.parquet`).
  - Cross-ticker isolation (writing SPY doesn't touch QQQ).

---

## PR body template

Save as `/tmp/PR_BODY_S_FLOW.md`:

```markdown
# feat(signals): S-FLOW sleeve (f8, f9) + first per-ticker writer

## Summary

- Adds S_FLOW signal sleeve: f8 `aggressive_flow`, f9 `vwks`.
- Adds `src/optionsr/io/per_ticker_writer.py` — the shared per-ticker
  Parquet writer used by all signal sleeves going forward.
- S_FLOW is the first sleeve to wire `compute_and_write()`, exercising
  the `per_ticker_guard` CI check's real code path.

## Sleeve coverage after this PR

| Sleeve  | Features  | Status   |
|---------|-----------|----------|
| S_IV    | f1..f5    | merged   |
| S_GEX   | f6, f7    | merged   |
| S_FLOW  | f8, f9    | **this** |
| S_NETP  | f10, f11  | merged   |
| S_DP    | f12       | merged   |
| S_SM    | f13       | merged   |

All 13 Phase-7 features land with this PR.

## Feature definitions

[Paste from this handoff doc, sections "f8 aggressive_flow" and
"f9 vwks", verbatim.]

## Pitfall audit

- p1_lookahead: APPLIES_HARD_GUARD (as_of cutoff)
- p5_nbbo_drift: APPLIES_HARD_GUARD (side-sign uses NBBO at trade time)

## Per-ticker writer

[Paste writer contract from this handoff doc.]

## Validation

uv run pytest                              → 4XX passed, 7 skipped
uv run python scripts/feature_card_lint.py → OK
uv run lint-imports                        → 3 contracts kept, 0 broken
uv run ruff check src/ tests/              → All checks passed
```

---

## End-to-end recipe (copy/paste)

```bash
# 1. branch
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main && git pull --ff-only origin main
git checkout -b feat/signal-S_FLOW

# 2. scaffold
mkdir -p src/optionsr/signals/S_FLOW
mkdir -p tests/signals/S_FLOW/fixtures tests/signals/S_FLOW/cassettes
touch tests/signals/S_FLOW/cassettes/.gitkeep
mkdir -p src/optionsr/io  # if not present
mkdir -p tests/io

# 3. write code  (use the S-SM sleeve as your template:
#    src/optionsr/signals/S_SM/ + tests/signals/S_SM/)

# 4. validate
uv run pytest -q                                       # expect ~482 passed
uv run python scripts/feature_card_lint.py             # expect OK
uv run lint-imports                                    # expect 3 kept, 0 broken
uv run ruff check src/optionsr/signals/S_FLOW/ \
                  src/optionsr/io/ \
                  tests/signals/S_FLOW/ \
                  tests/io/                            # expect All checks passed

# 5. commit + push + PR
git add -A
git commit -m "feat(signals): S-FLOW sleeve (f8, f9) + first per-ticker writer

[ paste PR body summary here, no emoji ]"
git push -u origin feat/signal-S_FLOW
gh pr create -B main -H feat/signal-S_FLOW \
  -t "feat(signals): S-FLOW sleeve (f8, f9) + first per-ticker writer" \
  -F /tmp/PR_BODY_S_FLOW.md

# 6. poll checks (60-90s typical)
gh pr checks <N> --repo CharlesC63/optionsrr --watch

# 7. squash-merge
gh pr merge <N> --repo CharlesC63/optionsrr --squash --delete-branch
```

---

## Reference: prior sleeve PRs (read these as templates)

- **S_SM** (PR #13, just merged) — best template, very recent.
  - `src/optionsr/signals/S_SM/{client,_common,f13,features}.py`
  - `tests/signals/S_SM/{conftest,test_client,test_features_compute}.py`
- **S_DP** (PR #11) — good template for trade-feed parsing (NBBO side inference).
- **S_NETP** (PR #10) — defines `src/optionsr/data/uw.py` (the shared `UwClient`).

The `UwClient` already exists. **Do not duplicate it.** S_FLOW's
`client.py` should be a thin wrapper around `UwClient` with its own
`allowed_endpoints` list, exactly like S_SM's `SSmClient`.

---

## If you get stuck

- **Endpoint returns unexpected shape**: dump one real response to
  `/tmp/uw_dump.json`, paste the keys you actually see, and adapt the
  extractor. Do **not** invent fields.
- **CI failure on `per_ticker_guard`**: read
  `.github/workflows/per_ticker_guard.yml` and the guard script — the
  expected layout is documented there.
- **Ruff RUF002/003**: replace the Unicode char with ASCII
  (`-` for em/en/minus, `x` for ×, `sigma` for σ).
- **`datetime64[ns]` vs `date` comparison**: force `.astype(object)`
  after `.dt.date`.

Ping me (drop a note in chat) if anything in this handoff is unclear
before you start — easier to clarify the spec than to unwind a wrong
implementation after the fact.

Good luck. Two windows. Ship it.
