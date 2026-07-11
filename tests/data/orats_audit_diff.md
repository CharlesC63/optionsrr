# ORATS Audit Diff — A (raw) vs B (parser) vs C (persisted)

Per-endpoint Dropped / Phantom / Renames / Units / Case. For
endpoints lacking a live probe (S-IV client restricts non-S-IV
endpoints), A is set equal to B (parser reads) as a grep-fallback;
re-run after a live probe to populate the true Dropped/Phantom sets.

## hist/cores (source_key `cores`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['atmIvM1', 'atmIvM2', 'atmIvM3', 'iv30d', 'iv60d', 'iv90d', 'ivPctile1y', 'slope', 'ticker', 'tradeDate']
- **Persisted columns (C):** ['atm_iv_30d', 'atm_iv_60d', 'atm_iv_90d', 'iv_pctile_1y', 'skew_30d', 'ticker', 'trade_date']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `tradeDate` → `trade_date` (str)
- `ticker` → `ticker` (str)
- `iv30d (fallback atmIvM1)` → `atm_iv_30d` (percent->decimal)
- `iv60d (fallback atmIvM2)` → `atm_iv_60d` (percent->decimal)
- `iv90d (fallback atmIvM3)` → `atm_iv_90d` (percent->decimal)
- `ivPctile1y` → `iv_pctile_1y` (float)
- `slope` → `skew_30d` (float)

### Units

- Raw ORATS values are **percent-point** (0..100); parser divides by 100.

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/dailies (source_key `dailies`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['close', 'clsPx', 'hiPx', 'high', 'loPx', 'low', 'open', 'openPx', 'stockVolume', 'ticker', 'tradeDate', 'volume']
- **Persisted columns (C):** ['close', 'high', 'low', 'open', 'ticker', 'trade_date', 'volume']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `tradeDate` → `trade_date` (str)
- `ticker` → `ticker` (str)
- `openPx (fallback open)` → `open` (float)
- `hiPx (fallback high)` → `high` (float)
- `loPx (fallback low)` → `low` (float)
- `clsPx (fallback close)` → `close` (float)
- `stockVolume (fallback volume)` → `volume` (int)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/divs (source_key `divs`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['divAmt', 'exDate', 'ticker']
- **Persisted columns (C):** ['dividend', 'ex_date', 'ticker']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `exDate` → `ex_date` (str)
- `ticker` → `ticker` (str)
- `divAmt` → `dividend` (float)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/earnings (source_key `earnings`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['anncTod', 'earnDate', 'ticker']
- **Persisted columns (C):** ['am_pm', 'report_date', 'ticker']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `earnDate` → `report_date` (str)
- `ticker` → `ticker` (str)
- `am_pm` ← computed (no direct raw)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/hvs (source_key `hvs`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['orHv10d', 'orHv180d', 'orHv20d', 'orHv30d', 'orHv365d', 'orHv5d', 'orHv60d', 'orHv90d', 'ticker', 'tradeDate']
- **Persisted columns (C):** ['hv_10d', 'hv_180d', 'hv_20d', 'hv_30d', 'hv_360d', 'hv_5d', 'hv_60d', 'hv_90d', 'ticker', 'trade_date']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `tradeDate` → `trade_date` (str)
- `ticker` → `ticker` (str)
- `orHv5d` → `hv_5d` (percent->decimal)
- `orHv10d` → `hv_10d` (percent->decimal)
- `orHv20d` → `hv_20d` (percent->decimal)
- `orHv30d` → `hv_30d` (percent->decimal)
- `orHv60d` → `hv_60d` (percent->decimal)
- `orHv90d` → `hv_90d` (percent->decimal)
- `orHv180d` → `hv_180d` (percent->decimal)
- `orHv365d` → `hv_360d` (percent->decimal)

### Units

- Raw ORATS values are **percent-point** (0..100); parser divides by 100.

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/ivrank (source_key `ivrank`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['ivPct1y', 'ivRank1y', 'ticker', 'tradeDate']
- **Persisted columns (C):** ['iv_pct', 'iv_rank', 'ticker', 'trade_date']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `tradeDate` → `trade_date` (str)
- `ticker` → `ticker` (str)
- `ivRank1y` → `iv_rank` (float)
- `ivPct1y` → `iv_pct` (float)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/monies/forecast (source_key `monies_forecast`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['expirDate', 'ticker', 'tradeDate', 'vol0', 'vol10', 'vol100', 'vol15', 'vol20', 'vol25', 'vol30', 'vol35', 'vol40', 'vol45', 'vol5', 'vol50', 'vol55', 'vol60', 'vol65', 'vol70', 'vol75', 'vol80', 'vol85', 'vol90', 'vol95']
- **Persisted columns (C):** ['iv_fcst_ratio', 'iv_fcst_ratio_pctile_1y', 'iv_forecast', 'moneyness', 'tenor_days', 'ticker', 'trade_date']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `trade_date` ← computed (no direct raw)
- `ticker` ← computed (no direct raw)
- `tenor_days` ← computed (no direct raw)
- `moneyness` ← computed (no direct raw)
- `iv_forecast` ← computed (no direct raw)
- `iv_fcst_ratio` ← computed (no direct raw)
- `iv_fcst_ratio_pctile_1y` ← computed (no direct raw)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/monies/implied (source_key `monies_implied`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['expirDate', 'ticker', 'tradeDate', 'vol0', 'vol10', 'vol100', 'vol15', 'vol20', 'vol25', 'vol30', 'vol35', 'vol40', 'vol45', 'vol5', 'vol50', 'vol55', 'vol60', 'vol65', 'vol70', 'vol75', 'vol80', 'vol85', 'vol90', 'vol95']
- **Persisted columns (C):** ['iv', 'moneyness', 'tenor_days', 'ticker', 'trade_date']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `trade_date` ← computed (no direct raw)
- `ticker` ← computed (no direct raw)
- `tenor_days` ← computed (no direct raw)
- `moneyness` ← computed (no direct raw)
- `iv` ← computed (no direct raw)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/splits (source_key `splits`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['divisor', 'splitDate', 'ticker']
- **Persisted columns (C):** ['ex_date', 'ratio_den', 'ratio_num', 'ticker']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `splitDate` → `ex_date` (str)
- `ticker` → `ticker` (str)
- `ratio_num` ← computed (no direct raw)
- `ratio_den` ← computed (no direct raw)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/strikes (source_key `strikes`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['callAskPrice', 'callBidPrice', 'callDelta', 'callMidIv', 'callOpenInterest', 'callVolume', 'delta', 'expirDate', 'gamma', 'putAskPrice', 'putBidPrice', 'putDelta', 'putMidIv', 'putOpenInterest', 'putVolume', 'strike', 'theta', 'ticker', 'tradeDate', 'vega']
- **Persisted columns (C):** ['ask', 'bid', 'delta', 'expir_date', 'gamma', 'mid_iv', 'open_interest', 'option_type', 'strike', 'theta', 'ticker', 'trade_date', 'vega', 'volume']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `trade_date` ← computed (no direct raw)
- `ticker` → `ticker` (str)
- `expir_date` ← computed (no direct raw)
- `strike` ← computed (no direct raw)
- `option_type` ← computed (no direct raw)
- `bid` ← computed (no direct raw)
- `ask` ← computed (no direct raw)
- `mid_iv` ← computed (no direct raw)
- `delta` ← computed (no direct raw)
- `gamma` ← computed (no direct raw)
- `theta` ← computed (no direct raw)
- `vega` ← computed (no direct raw)
- `open_interest` ← computed (no direct raw)
- `volume` ← computed (no direct raw)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

## hist/summaries (source_key `summaries`)

- **Diff method:** grep-fallback (live probe unavailable; A defined as B)
- **Parser-read raw keys (B):** ['dlt25Iv30d', 'dlt75Iv30d', 'iv30d', 'iv60d', 'iv90d', 'ticker', 'tradeDate']
- **Persisted columns (C):** ['dlt25Iv30d', 'dlt75Iv30d', 'iv_30d_smv', 'iv_60d_smv', 'iv_90d_smv', 'ticker', 'trade_date']

### Dropped (A − B): ORATS emits, parser ignores

_None recorded (grep-fallback; re-run after live probe)._

### Phantom (B − A): parser reads, ORATS does not emit

_None recorded in grep-fallback. Live probe will reveal any._

### Renames (raw → persisted)

- `tradeDate` → `trade_date` (str)
- `ticker` → `ticker` (str)
- `iv30d` → `iv_30d_smv` (float)
- `iv60d` → `iv_60d_smv` (float)
- `iv90d` → `iv_90d_smv` (float)
- `dlt25Iv30d` → `dlt25Iv30d` (float)
- `dlt75Iv30d` → `dlt75Iv30d` (float)

### Units

- Raw ORATS values are **decimal** (parser passes through).

### Case discipline

- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).

