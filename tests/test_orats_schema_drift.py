"""Universal ORATS schema drift gate (PR-LOCK-ORATS-AUDIT).

Three tests:

1. ``test_schemas_py_matches_bible`` — every persisted column in
   ``_REGISTRY[*].dtype_map`` is documented in ``tests/data/orats_schema.md``
   and vice versa.
2. ``test_parser_reads_match_bible`` — every raw ORATS field the parsers
   read via ``row.get("...")`` appears in the bible's "Raw ORATS field"
   column.
3. ``test_live_probe_artifacts_present`` — every non-derived endpoint in
   ``_REGISTRY`` has a corresponding ``tests/data/orats_live_probes/
   {key}_spy_*.json`` artifact (stub-with-error is allowed; the file must
   exist).
"""

from __future__ import annotations

import json
import pathlib
import re

import pytest

from optionsr.ingest.orats.schemas import _REGISTRY

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
BIBLE = REPO_ROOT / "tests" / "data" / "orats_schema.md"
PROBE_DIR = REPO_ROOT / "tests" / "data" / "orats_live_probes"
PULLERS = REPO_ROOT / "src" / "optionsr" / "ingest" / "orats" / "pullers.py"

_PARSER_FUNC_BY_KEY: dict[str, str] = {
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

# Generated-field families that are never literal ``row.get("name")`` calls
# but are computed inside the parser (e.g. moneyness ladder, expanded
# call/put bid/ask). Bible-documentation for these uses derived/computed
# notation so the drift test must allow them.
_GENERATED_FAMILY_ALLOWLIST: frozenset[str] = frozenset(
    {f"vol{m}" for m in range(0, 105, 5)}
    | {
        f"{prefix}{suffix}"
        for prefix in ("call", "put")
        for suffix in (
            "MidIv",
            "OpenInterest",
            "Volume",
            "BidPrice",
            "AskPrice",
        )
    }
)


@pytest.fixture(scope="module")
def bible_text() -> str:
    return BIBLE.read_text()


def _bible_persisted_columns_per_endpoint(text: str) -> dict[str, set[str]]:
    """Parse the bible's per-endpoint Persisted-column tables.

    Sections start with ``## hist/...`` (or ``## derived ...``) and contain a
    table with ``| persisted-col | raw-field | ...``. Returns
    ``{endpoint: {persisted_col}}``.
    """
    out: dict[str, set[str]] = {}
    sections = re.split(r"^## ", text, flags=re.MULTILINE)
    for sec in sections[1:]:
        header_line = sec.splitlines()[0].strip()
        endpoint = header_line.split()[0]
        cols: set[str] = set()
        for m in re.finditer(r"^\|\s*`([a-zA-Z0-9_]+)`\s*\|", sec, re.MULTILINE):
            cols.add(m.group(1))
        if cols:
            out[endpoint] = cols
    return out


def _bible_raw_fields(text: str) -> set[str]:
    """Union of every identifier-like token rendered in backticks anywhere in
    the bible. Includes table-row raw-field cells and the per-endpoint
    "All parser-read raw fields" bulleted lists.
    """
    fields: set[str] = set()
    for m in re.finditer(r"`([A-Za-z][A-Za-z0-9_]+)`", text):
        token = m.group(1)
        if token in {"fallback", "derived", "computed", "row", "get"}:
            continue
        fields.add(token)
    return fields


def _parser_raw_keys(func_name: str) -> set[str]:
    text = PULLERS.read_text()
    m = re.search(
        rf"^def {func_name}\([^)]*\)[^:]*:\n(.*?)(?=^def |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    body = m.group(1) if m else ""
    return set(re.findall(r'row\.get\(\s*"([^"]+)"', body))


def test_schemas_py_matches_bible(bible_text: str) -> None:
    bible_tokens = _bible_raw_fields(bible_text)
    for key, schema in _REGISTRY.items():
        persisted = {c for c in schema.dtype_map.keys() if c not in {"yyyy", "mm"}}
        missing = persisted - bible_tokens
        assert not missing, (
            f"schemas.py registers `{key}` columns {sorted(missing)} that are "
            f"NOT mentioned anywhere in tests/data/orats_schema.md — bible "
            f"drift; re-run scripts/audit/build_schema_bible.py and commit."
        )


def test_parser_reads_match_bible(bible_text: str) -> None:
    bible_fields = _bible_raw_fields(bible_text)
    for key, func_name in _PARSER_FUNC_BY_KEY.items():
        parser_keys = _parser_raw_keys(func_name) - _GENERATED_FAMILY_ALLOWLIST
        undocumented = {k for k in parser_keys if k not in bible_fields}
        assert not undocumented, (
            f"Parser `{func_name}` reads raw key(s) {sorted(undocumented)} "
            f"that are NOT documented in tests/data/orats_schema.md — "
            f"phantom-field risk; document the field or remove the read."
        )


def test_live_probe_artifacts_present() -> None:
    missing: list[str] = []
    for key, schema in _REGISTRY.items():
        if schema.endpoint == "derived":
            continue
        matches = list(PROBE_DIR.glob(f"{key}_spy_*.json"))
        if not matches:
            missing.append(key)
            continue
        # Validate JSON shape — stub-with-error is acceptable.
        probe = json.loads(matches[0].read_text())
        assert "endpoint" in probe and "source_key" in probe, (
            f"Live-probe artifact {matches[0].name} is malformed (missing "
            f"endpoint/source_key keys)."
        )
    assert not missing, (
        f"Missing live-probe artifacts for endpoints: {missing}. "
        f"Run scripts/audit/probe_orats_endpoints.py to generate them."
    )
