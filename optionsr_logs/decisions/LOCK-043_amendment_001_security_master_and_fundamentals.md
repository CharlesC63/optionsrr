# LOCK-043 Amendment 001 — Security Master + Fundamentals (Selective)

**Status:** VOIDED (superseded by D56 on 2026-07-08)
**Date ratified:** 2026-06-23
**Operator:** Charles Lyding
**Authority:** LOCK-043 (Intrinio interim research substrate), Master Plan v2 §7 (substrate), §14 (decisions & debt).
**Amends:** LOCK-043 — adds a selective Intrinio security-master, company-classification, and standardized-fundamentals sanction.
**Folds:** Intrinio MCP probe `am-1` (2026-06-23): `/securities/AAPL`, `/companies/AAPL`, `/fundamentals/AAPL-income_statement-2023-FY/standardized_financials`; follow-up sector taxonomy probes over financials/REIT and non-financial representative universes.
**Superseded by:** —

---

## Context

LOCK-043 sanctioned Intrinio as the interim research substrate but did not yet pin the exact security-master and fundamentals fields that downstream code may rely on. This amendment ratifies the narrow field surface verified through the Intrinio MCP probe on 2026-06-23 and records the observed sector/industry taxonomy needed to distinguish financials from REITs while Intrinio exposes SIC-division-style sectors rather than GICS sectors.

This amendment is intentionally selective. It does not sanction every field returned by Intrinio company or security endpoints; it sanctions only the fields and derived predicates named below.

---

## A1 — `/securities/{identifier}` sanctioned security-master fields

The Intrinio `/securities/AAPL` probe returned these top-level fields on 2026-06-23:

| Field | Observed type | AAPL sample |
|---|---:|---|
| `id` | string | `sec_agjrgj` |
| `company_id` | string | `com_NX6GzO` |
| `stock_exchange_id` | string | `sxg_ozMr9y` |
| `name` | string | `Apple Inc` |
| `type` | string | `Ordinary Shares` |
| `code` | string | `EQS` |
| `share_class` | string | `AAPL` |
| `currency` | string | `USD` |
| `round_lot_size` | integer | `100` |
| `ticker` | string | `AAPL` |
| `exchange_ticker` | string | `AAPL:UW` |
| `composite_ticker` | string | `AAPL:US` |
| `alternate_tickers` | array | `[]` |
| `figi` | string | `BBG000B9Y5X2` |
| `cik` | string | `0000320193` |
| `composite_figi` | string | `BBG000B9XRY4` |
| `share_class_figi` | string | `BBG001S5N8V8` |
| `figi_uniqueid` | string | `EQ0010169500001000` |
| `primary_security` | boolean | `true` |
| `primary_listing` | boolean | `true` |
| `active` | boolean | `true` |
| `etf` | boolean | `false` |
| `delisted` | boolean | `false` |
| `first_stock_price` | date string | `1980-12-12` |
| `last_stock_price` | date string | `2026-06-23` |
| `last_stock_price_adjustment` | date string | `2026-05-11` |
| `last_corporate_action` | date string | `2026-05-12` |
| `previous_tickers` | array | `[]` |
| `listing_exchange_mic` | string | `XNAS` |

### Sanctioned canonical fields

Security-master ingestion may rely on these fields directly:

- `id`
- `company_id`
- `ticker`
- `figi`
- `composite_figi`
- `share_class_figi`
- `cik`
- `previous_tickers`
- `primary_listing`
- `primary_security`
- `active`
- `delisted`
- `etf`
- `type`
- `code`
- `currency`
- `exchange_ticker`
- `composite_ticker`
- `listing_exchange_mic`
- `first_stock_price`
- `last_stock_price`
- `last_stock_price_adjustment`
- `last_corporate_action`

### Explicit non-fields / aliases

The probe confirmed the following expected names are **not** top-level `/securities/{id}` fields:

| Requested name | Present? | Doctrine |
|---|---:|---|
| `security_type` | no | Use Intrinio field `type`; if code needs `security_type`, derive it as an internal alias from `type` and preserve the raw `type` value. |
| `delisted_security` | no | Use Intrinio field `delisted`; if code needs `delisted_security`, derive it as an internal alias from `delisted`. |
| `last_crsp_adj_date` | no | Not available from Intrinio security response; do not invent or backfill without a later LOCK amendment. |
| `sic_code` | no | Use `/companies/{id}.sic` for SIC. |

---

## A2 — `/companies/{identifier}` sanctioned company classification fields

The Intrinio `/companies/AAPL` probe returned these top-level fields on 2026-06-23:

| Field | Observed type | AAPL sample |
|---|---:|---|
| `id` | string | `com_NX6GzO` |
| `ticker` | string | `AAPL` |
| `name` | string | `Apple Inc.` |
| `lei` | string | `HWUPKR0MPOU8FGXBT394` |
| `legal_name` | string | `Apple Inc.` |
| `stock_exchange` | string | `Nasdaq` |
| `sic` | integer | `3571` |
| `short_description` | string | present |
| `long_description` | string | present |
| `ceo` | string | `Timothy D. Cook` |
| `company_url` | string | `apple.com` |
| `business_address` | string | present |
| `mailing_address` | string | present |
| `business_phone_no` | string | `(408) 996-1010` |
| `hq_address1` | string | `1 Infinite Loop` |
| `hq_address2` | null/string | `null` |
| `hq_address_city` | string | `Cupertino` |
| `hq_address_postal_code` | string | `95014` |
| `entity_legal_form` | string | `INCORPORATED` |
| `cik` | string | `0000320193` |
| `latest_filing_date` | date string | `2026-05-01` |
| `hq_state` | string | `California` |
| `hq_country` | string | `United States of America` |
| `inc_state` | string | `California` |
| `inc_country` | string | `United States of America` |
| `employees` | integer | `164000` |
| `entity_status` | string/null | `ACTIVE` |
| `sector` | string | `Manufacturing` |
| `industry_category` | string | `Computer Hardware` |
| `industry_group` | string | `Computer & Office Equipment` |
| `template` | string | `indu` |
| `standardized_active` | boolean | `true` |
| `first_fundamental_date` | date string | `2007-09-29` |
| `last_fundamental_date` | date string | `2026-03-28` |
| `first_stock_price_date` | date string | `1980-12-12` |
| `last_stock_price_date` | date string | `2026-06-23` |
| `thea_enabled` | boolean | `false` |
| `legacy_sector` | string | `Technology` |
| `legacy_industry_category` | string | `Electronics` |
| `legacy_industry_group` | string | `Diversified Electronics` |

### Sanctioned company fields

Company classification ingestion may rely on these fields directly:

- `id`
- `ticker`
- `name`
- `legal_name`
- `cik`
- `sic`
- `sector`
- `industry_category`
- `industry_group`
- `legacy_sector`
- `legacy_industry_category`
- `legacy_industry_group`
- `employees`
- `hq_country`
- `stock_exchange`
- `latest_filing_date`
- `standardized_active`
- `first_fundamental_date`
- `last_fundamental_date`

The probe confirmed that `sic_code` and `standardized_industrial_classification` are not top-level company fields. Use `sic`.

---

## A3 — Sector and REIT classification allowlist

Intrinio's `/companies/{id}.sector` field is an SIC top-level division label, not a GICS label. The exact 10-value sector taxonomy is:

1. `Agriculture, Forestry, And Fishing`
2. `Mining`
3. `Construction`
4. `Manufacturing`
5. `Transportation, Communications, Electric, Gas, And Sanitary Services`
6. `Wholesale Trade`
7. `Retail Trade`
8. `Finance, Insurance, And Real Estate`
9. `Services`
10. `Public Administration`

Financials and REITs both fall under `sector = "Finance, Insurance, And Real Estate"`. The representative probe found these `industry_category` values inside that sector:

- `Banking`
- `Insurance`
- `Trading`

REITs in the representative probe had:

- `sector = "Finance, Insurance, And Real Estate"`
- `industry_category = "Trading"`
- `industry_group = "REIT"`
- `legacy_sector = "Financial"`
- `legacy_industry_category = "Real Estate"`

The pinned machine-readable allowlist is `data/static/intrinio_sector_allowlist.yml`. That file is the versioned source for code-level allowlist checks until a later LOCK amendment supersedes it.

### Classification consequences

- Do **not** test for `sector = "Financials"` or `sector = "Real Estate"`; those strings were not observed as Intrinio sector values and are not part of the pinned 10-value taxonomy.
- Use `sector = "Finance, Insurance, And Real Estate"` plus `industry_category in {Banking, Insurance, Trading}` for broad Intrinio financial-sector inclusion.
- Use `industry_group = "REIT"` as the primary REIT discriminator.
- `sic = 6798` is allowed as a secondary REIT-supporting discriminator, but `industry_group = "REIT"` is the pinned allowlist value.
- Payment networks and processors may classify as `sector = "Services"`, `industry_category = "Business Services"` despite `legacy_sector = "Financial"` (observed: `V`, `MA`, `PYPL`). They must not be silently swept into the Intrinio SIC financial sector without an explicit strategy-level choice.
- Some financial information vendors may classify outside the Intrinio SIC financial sector (observed: `SPGI` as `Services` / `Business Services`).
- Healthcare insurers may classify under the Intrinio SIC financial sector (observed: `UNH` as `Finance, Insurance, And Real Estate` / `Insurance`) while retaining healthcare legacy labels. Strategy code must state whether it is using SIC-sector or legacy/GICS-like semantics.

---

## A4 — Standardized financials subscription gate

The K31 subscription-gate probe for `/fundamentals/AAPL-income_statement-2023-FY/standardized_financials` returned data and did **not** return 401/403. The first three returned standardized rows were:

| Row | data_tag.id | data_tag.name | data_tag.tag | data_tag.parent | sequence | factor | balance | unit | value |
|---:|---|---|---|---|---:|---|---|---|---:|
| 1 | `tag_NX6GzO` | `Operating Revenue` | `operatingrevenue` | `totalrevenue` | 1 | `+` | `credit` | `usd` | `383285000000.0` |
| 2 | `tag_0XLDXx` | `Total Revenue` | `totalrevenue` | `totalgrossprofit` | 3 | `+` | `credit` | `usd` | `383285000000.0` |
| 3 | `tag_VXWJgv` | `Operating Cost of Revenue` | `operatingcostofrevenue` | `totalcostofrevenue` | 4 | `+` | `debit` | `usd` | `214137000000.0` |

Selective standardized-fundamentals reads are therefore sanctioned for research use through Intrinio MCP/tooling, subject to these constraints:

1. Code must persist both `fundamental.id` and the requested tuple (`ticker`, `statement_code`, `fiscal_year`, `fiscal_period`) when recording an extract.
2. Code must persist `fundamental.type`, `start_date`, `end_date`, `filing_date`, `updated_date`, `standardized_signature`, and `reported_signature` when available.
3. Financial statement rows must preserve `data_tag.id`, `data_tag.tag`, `data_tag.name`, `data_tag.parent`, `sequence`, `factor`, `balance`, `unit`, and `value`.
4. No code may assume that a human-readable data-tag name is stable enough to join on; joins use `data_tag.tag` or `data_tag.id`.
5. Any later 401/403 on standardized financials reopens K31 and must be recorded as substrate debt before new fundamentals-dependent research is chartered.

---

## A5 — Ratification artifacts

This amendment adds two durable artifacts:

| Artifact | Purpose |
|---|---|
| `optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md` | Human-readable LOCK amendment ratification record. |
| `data/static/intrinio_sector_allowlist.yml` | Machine-readable taxonomy allowlist for Intrinio sector/category/group checks. |

The YAML file's `pinned_at_commit` is initially set to `TBD_at_ratification` for the ratification commit and is then updated in a follow-up self-reference commit.

---

## Debt and follow-up gates

- **K31:** If standardized financials later return 401/403, pause fundamentals-dependent research and record the subscription gap.
- **K32:** Replace SIC-division sector semantics with a canonical GICS sector map if/when a licensed source is added. Until then, code must not label Intrinio `sector` as GICS.
- **K33:** Add tests that reject unexpected Intrinio sector labels not present in `data/static/intrinio_sector_allowlist.yml`.
- **K34:** Add tests that classify REITs through `industry_group = "REIT"` rather than through `sector` or `industry_category` alone.
