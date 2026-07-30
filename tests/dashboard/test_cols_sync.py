"""Frontend COLS <-> RadarRow sync: a model field can never ship invisibly.

The frontend renders exactly the keys in the ``const COLS`` array of
``frontend/index.html`` — a RadarRow field absent from COLS silently never
renders, and a COLS key absent from the model renders an empty column.
These tests parse the array out of the HTML and pin both directions.
"""

from __future__ import annotations

import re
from pathlib import Path

from optionsr.dashboard.models.cards import RadarRow

INDEX_HTML = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "optionsr"
    / "dashboard"
    / "frontend"
    / "index.html"
)

#: RadarRow fields deliberately NOT rendered as radar columns: ``no_data``
#: styles the whole row, ``squeeze_label`` duplicates the ``squeeze_type``
#: formatter. Every other model field must appear in COLS — or be added here
#: with a reason.
NON_COLUMN_FIELDS = {"no_data", "squeeze_label"}


def _cols_keys() -> list[str]:
    html = INDEX_HTML.read_text()
    match = re.search(r"const COLS = \[(.*?)\];", html, flags=re.S)
    assert match, "COLS array not found in index.html"
    return re.findall(r'key:\s*"([^"]+)"', match.group(1))


def test_cols_keys_are_valid_model_fields() -> None:
    keys = _cols_keys()
    assert keys, "no COLS keys parsed out of index.html"
    assert len(keys) == len(set(keys)), "duplicate COLS keys"
    unknown = set(keys) - set(RadarRow.model_fields)
    assert not unknown, f"COLS references fields missing from RadarRow: {sorted(unknown)}"


def test_every_model_field_renders_or_is_allowlisted() -> None:
    keys = set(_cols_keys())
    hidden = set(RadarRow.model_fields) - keys - NON_COLUMN_FIELDS
    assert not hidden, (
        "RadarRow fields absent from frontend COLS "
        f"(add to COLS or to NON_COLUMN_FIELDS with a reason): {sorted(hidden)}"
    )
    stale = NON_COLUMN_FIELDS & keys
    assert not stale, f"fields allowlisted as hidden actually render: {sorted(stale)}"
