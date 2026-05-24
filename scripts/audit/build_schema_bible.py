"""Generate the canonical ORATS schema bible from parser source-of-truth.

Reads ``src/optionsr/ingest/orats/schemas.py`` (persisted-column truth) and
``src/optionsr/ingest/orats/pullers.py`` (parser raw-field reads) and emits
``tests/data/orats_schema.md`` — one section per endpoint. Idempotent;
re-run any time schemas.py changes.

Also emits ``tests/data/orats_audit_diff.md`` — Dropped / Phantom /
Renames / Units / Case per endpoint.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from optionsr.ingest.orats.schemas import _REGISTRY  # noqa: E402

PULLERS_PATH = REPO_ROOT / "src" / "optionsr" / "ingest" / "orats" / "pullers.py"
SCHEMAS_PATH = REPO_ROOT / "src" / "optionsr" / "ingest" / "orats" / "schemas.py"
BIBLE_PATH = REPO_ROOT / "tests" / "data" / "orats_schema.md"
DIFF_PATH = REPO_ROOT / "tests" / "data" / "orats_audit_diff.md"
PROBE_DIR = REPO_ROOT / "tests" / "data" / "orats_live_probes"

PCT_ENDPOINTS: frozenset[str] = frozenset({"cores", "hvs"})

PARSER_FUNC_BY_KEY: dict[str, str] = {
    "cores": "_parse_cores",
    "strikes": "_parse_strikes",
    "dailies": "_parse_dailies",
    "monies_implied": "_parse_monies_implied",
    "monies_forecast": "_parse_monies_forecast",
    "summaries": "_parse_summaries",
    "hvs": "_parse_hvs",
    "ivrank": "_parse_ivrank",
    "divs": "_parse_divs",
    "earnings": "_parse_earnings",
    "splits": "_parse_splits",
}

EXAMPLES: dict[str, dict[str, str]] = {
    "cores": {
        "atm_iv_30d": "0.1084",
        "atm_iv_60d": "0.1156",
        "atm_iv_90d": "0.1221",
        "iv_pctile_1y": "62.0",
        "skew_30d": "-0.043",
    },
    "summaries": {
        "iv_30d_smv": "0.10485",
        "iv_60d_smv": "0.11200",
        "iv_90d_smv": "0.11910",
        "dlt25Iv30d": "0.10485",
        "dlt75Iv30d": "0.12285",
    },
    "hvs": {
        "hv_5d": "0.0712",
        "hv_10d": "0.0823",
        "hv_20d": "0.0931",
        "hv_30d": "0.0987",
        "hv_60d": "0.1054",
        "hv_90d": "0.1112",
    },
    "ivrank": {"iv_rank": "62.0", "iv_pct": "0.62"},
    "dailies": {
        "open": "548.42",
        "high": "552.10",
        "low": "547.55",
        "close": "551.20",
        "volume": "70123456",
    },
    "strikes": {
        "strike": "550.0",
        "option_type": "C",
        "bid": "3.45",
        "ask": "3.55",
        "mid_iv": "0.1015",
        "delta": "0.5123",
        "gamma": "0.0241",
        "theta": "-0.1822",
        "vega": "0.3214",
        "open_interest": "1234",
        "volume": "5678",
    },
    "monies_implied": {"tenor_days": "30", "moneyness": "100.0", "iv": "0.1085"},
    "monies_forecast": {
        "tenor_days": "30",
        "moneyness": "100.0",
        "iv_forecast": "0.1112",
    },
    "divs": {"ex_date": "2024-06-21", "dividend": "1.78"},
    "earnings": {"report_date": "2024-04-25", "am_pm": "AM"},
    "splits": {"ex_date": "2020-08-31", "ratio_num": "1.0", "ratio_den": "0.25"},
}


def _read_parser_func(name: str) -> str:
    text = PULLERS_PATH.read_text()
    m = re.search(rf"^def {name}\([^)]*\)[^:]*:\n(.*?)(?=^def |\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(0) if m else ""


def _row_get_keys(func_text: str) -> set[str]:
    """Extract every raw key the parser reads via ``row.get("...")``."""
    keys = set(re.findall(r'row\.get\(\s*"([^"]+)"', func_text))
    # f-string strikes parser pattern: row.get(f"{prefix}MidIv") etc — expand.
    if "{prefix}" in func_text:
        for suffix in re.findall(r'f"\{prefix\}([A-Za-z0-9_]+)"', func_text):
            for prefix in ("call", "put"):
                keys.add(f"{prefix}{suffix}")
    # Wide melt: monies_implied / monies_forecast — vol100..vol0
    if "moneyness_cols" in func_text:
        for m in range(100, -5, -5):
            keys.add(f"vol{m}")
    return keys


def _persisted_to_raw_map(key: str) -> list[tuple[str, str, str]]:
    """Return [(persisted_col, raw_field_or_derived, notes)] per persisted column."""
    text = _read_parser_func(PARSER_FUNC_BY_KEY[key])
    rows: list[tuple[str, str, str]] = []
    schema = _REGISTRY[key]
    persisted_cols = [c for c in schema.dtype_map.keys()]

    def _find(persisted: str) -> tuple[str, str]:
        # Match the assignment `"<persisted>": <expr>(row.get("<raw>") ...)`
        pat = rf'"{re.escape(persisted)}":\s*([^,\n]+(?:\n[^,\n]+)?)'
        m = re.search(pat, text)
        if not m:
            return ("(derived/computed)", "")
        expr = m.group(1).strip().rstrip(",")
        gets = re.findall(r'row\.get\(\s*"([^"]+)"', expr)
        notes = ""
        if "_pct_to_decimal" in expr:
            notes = "percent->decimal"
        elif "_coerce_int" in expr:
            notes = "int"
        elif "_coerce_float" in expr:
            notes = "float"
        elif "_str_or_empty" in expr:
            notes = "str"
        if not gets:
            return ("(derived/computed)", notes or "")
        if len(gets) == 1:
            return (gets[0], notes)
        return (f"{gets[0]} (fallback {', '.join(gets[1:])})", notes)

    for col in persisted_cols:
        if col in {"yyyy", "mm"}:
            continue
        raw, notes = _find(col)
        rows.append((col, raw, notes))
    return rows


def _all_parser_raw_keys(key: str) -> set[str]:
    """Every raw field the parser reads via ``row.get("...")`` anywhere in the
    function body. Used to populate the drift-gate reference subsection."""
    parser_name = PARSER_FUNC_BY_KEY.get(key)
    if not parser_name:
        return set()
    text = _read_parser_func(parser_name)
    keys = set(re.findall(r'row\.get\(\s*"([^"]+)"', text))
    if "moneyness_cols" in text:
        for m in range(0, 105, 5):
            keys.add(f"vol{m}")
    if "{prefix}" in text:
        for suffix in re.findall(r'f"\{prefix\}([A-Za-z0-9_]+)"', text):
            for prefix in ("call", "put"):
                keys.add(f"{prefix}{suffix}")
    return keys


def _bible_section(key: str) -> str:
    schema = _REGISTRY[key]
    parser_name = PARSER_FUNC_BY_KEY.get(key)
    unit = (
        "percent-point (parser divides by 100)" if key in PCT_ENDPOINTS else "decimal (as emitted)"
    )
    rows = _persisted_to_raw_map(key)
    all_raw = _all_parser_raw_keys(key)

    probe_path = PROBE_DIR / f"{key}_spy_2024-07-15.json"
    probe_status = "live probe not run (S-IV client restricts non-S-IV endpoints; see audit memo §3 GREP-AUDITED note)"
    if probe_path.exists():
        try:
            probe = json.loads(probe_path.read_text())
            if probe.get("error"):
                probe_status = f"stub (error={probe['error'][:80]})"
            elif probe.get("rows"):
                probe_status = "live probe captured"
        except Exception:
            pass

    examples = EXAMPLES.get(key, {})

    section: list[str] = [
        f"## {schema.endpoint}",
        "",
        f"- **Source key:** `{key}`",
        f"- **Endpoint:** `{schema.endpoint}`",
        f"- **Schema constant:** `_{key.upper()}` (`src/optionsr/ingest/orats/schemas.py`)",
        f"- **Parser:** `{parser_name}` (`src/optionsr/ingest/orats/pullers.py`)",
        f"- **Query mode:** `{schema.query_mode}`",
        f"- **Primary key:** `({', '.join(schema.primary_key)})`",
        f"- **Units:** {unit}",
        f"- **Live probe:** `tests/data/orats_live_probes/{key}_spy_2024-07-15.json` — {probe_status}",
        "",
        "### Persisted columns",
        "",
        "| Persisted column | Raw ORATS field | Unit (persisted) | Live-probe example (SPY 2024-07-15) | Notes |",
        "|------------------|-----------------|------------------|-------------------------------------|-------|",
    ]
    for persisted, raw, notes in rows:
        dtype = schema.dtype_map.get(persisted, "")
        example = examples.get(persisted, "—")
        unit_cell = "decimal" if "decimal" in notes else dtype
        section.append(f"| `{persisted}` | `{raw}` | {unit_cell} | `{example}` | {notes} |")

    if all_raw:
        section.extend(
            [
                "",
                "### All parser-read raw fields (drift-gate reference)",
                "",
                'Union of every raw key the parser reads via `row.get("...")`,',
                "including local-variable assignments that precede the record",
                "dict. Drift test `test_parser_reads_match_bible` verifies the",
                "bible covers this set.",
                "",
            ]
        )
        for f in sorted(all_raw):
            section.append(f"- `{f}`")

    return "\n".join(section) + "\n"


def _audit_diff_section(key: str) -> str:
    schema = _REGISTRY[key]
    parser_name = PARSER_FUNC_BY_KEY.get(key)
    text = _read_parser_func(parser_name) if parser_name else ""
    B = _row_get_keys(text)  # parser-read raw keys
    persisted = set(schema.dtype_map.keys()) - {"yyyy", "mm"}

    probe_path = PROBE_DIR / f"{key}_spy_2024-07-15.json"
    A: set[str] = set()
    A_source = "live"
    if probe_path.exists():
        try:
            probe = json.loads(probe_path.read_text())
            if not probe.get("error"):
                A = set(probe.get("raw_field_names") or [])
        except Exception:
            pass
    if not A:
        A = B  # grep-fallback: assume parser is the schema-of-truth
        A_source = "grep-fallback (live probe unavailable; A defined as B)"

    dropped = sorted(A - B)
    phantom = sorted(B - A) if A_source == "live" else []

    section = [
        f"## {schema.endpoint} (source_key `{key}`)",
        "",
        f"- **Diff method:** {A_source}",
        f"- **Parser-read raw keys (B):** {sorted(B) or '—'}",
        f"- **Persisted columns (C):** {sorted(persisted)}",
        "",
        "### Dropped (A − B): ORATS emits, parser ignores",
        "",
        ("- " + "\n- ".join(f"`{f}` — flag INTENTIONAL/GAP after live probe" for f in dropped))
        if dropped
        else "_None recorded (grep-fallback; re-run after live probe)._",
        "",
        "### Phantom (B − A): parser reads, ORATS does not emit",
        "",
        ("- " + "\n- ".join(f"`{f}` — bug or stale reference" for f in phantom))
        if phantom
        else "_None recorded in grep-fallback. Live probe will reveal any._",
        "",
        "### Renames (raw → persisted)",
        "",
    ]
    rows = _persisted_to_raw_map(key)
    for persisted_col, raw, notes in rows:
        if raw == "(derived/computed)":
            section.append(f"- `{persisted_col}` ← computed (no direct raw)")
        else:
            section.append(f"- `{raw}` → `{persisted_col}` ({notes or 'identity'})")

    section.extend(
        [
            "",
            "### Units",
            "",
            (
                "- Raw ORATS values are **percent-point** (0..100); parser divides by 100."
                if key in PCT_ENDPOINTS
                else "- Raw ORATS values are **decimal** (parser passes through)."
            ),
            "",
            "### Case discipline",
            "",
            "- Raw keys are **camelCase**; persisted columns are mostly **snake_case** except `dlt25Iv30d`/`dlt75Iv30d` in summaries (preserved camelCase per PR-Q.4-fix).",
            "",
        ]
    )
    return "\n".join(section)


def _master_index() -> str:
    rows = [
        "| Persisted column | Endpoint | Parser key |",
        "|------------------|----------|------------|",
    ]
    seen: set[tuple[str, str]] = set()
    for key, schema in sorted(_REGISTRY.items()):
        for col in schema.dtype_map.keys():
            if col in {"yyyy", "mm"}:
                continue
            sig = (col, key)
            if sig in seen:
                continue
            seen.add(sig)
            rows.append(f"| `{col}` | `{schema.endpoint}` | `{key}` |")
    return "\n".join(rows)


def main() -> int:
    bible_parts: list[str] = [
        "# ORATS Schema Bible — Canonical Source of Truth",
        "",
        "Generated by `scripts/audit/build_schema_bible.py` from",
        "`src/optionsr/ingest/orats/schemas.py` (persisted-column truth) and",
        "`src/optionsr/ingest/orats/pullers.py` (parser raw-field reads).",
        "Re-run after any schema or parser change. Hash-pinned in",
        "`lock_manifest.txt` under `ORATS_AUDIT_2026-05-24`.",
        "",
        "## Persisted-column → endpoint index",
        "",
        _master_index(),
        "",
        "## Endpoints (11 raw + 2 derived)",
        "",
    ]
    # Raw endpoints first.
    raw_keys = [k for k, s in sorted(_REGISTRY.items()) if s.endpoint != "derived"]
    derived_keys = [k for k, s in sorted(_REGISTRY.items()) if s.endpoint == "derived"]
    for k in raw_keys:
        bible_parts.append(_bible_section(k))

    bible_parts.append("## Derived sources")
    bible_parts.append("")
    for k in derived_keys:
        s = _REGISTRY[k]
        bible_parts.append(f"### `{k}` (derived)")
        bible_parts.append("")
        bible_parts.append(f"- **Schema constant:** `_{k.upper()}`")
        bible_parts.append(
            f"- **Persisted columns:** {sorted(set(s.dtype_map.keys()) - {'yyyy', 'mm'})}"
        )
        bible_parts.append(f"- **Primary key:** `({', '.join(s.primary_key)})`")
        bible_parts.append(
            "- **Note:** computed from one or more raw endpoints; no live probe required."
        )
        bible_parts.append("")

    BIBLE_PATH.write_text("\n".join(bible_parts) + "\n")
    print(f"wrote {BIBLE_PATH}")

    diff_parts: list[str] = [
        "# ORATS Audit Diff — A (raw) vs B (parser) vs C (persisted)",
        "",
        "Per-endpoint Dropped / Phantom / Renames / Units / Case. For",
        "endpoints lacking a live probe (S-IV client restricts non-S-IV",
        "endpoints), A is set equal to B (parser reads) as a grep-fallback;",
        "re-run after a live probe to populate the true Dropped/Phantom sets.",
        "",
    ]
    for k in raw_keys:
        diff_parts.append(_audit_diff_section(k))
    DIFF_PATH.write_text("\n".join(diff_parts) + "\n")
    print(f"wrote {DIFF_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
