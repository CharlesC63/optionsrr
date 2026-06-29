"""Generate the placeholder golden-record fixture for QueryLake (LOCK-045 §6.5, K39).

The real fixture is ~20 (ticker, trade_date) pairs captured one-time from
ORATS ``delayed-cores`` / ``hist-eod-cores`` / ``ivrank`` by the operator
(charter §4.2 — DO NOT execute that capture in this PR). Until then this script
writes a small synthetic placeholder so the test *infrastructure* exists and
runs (skipped). Synthetic rows carry ``source_endpoint == 'PLACEHOLDER'`` so
``_real_fixture_present()`` can detect them.

Re-generate with:
    python tests/golden/_generate_placeholder.py

Schema is pinned to charter §4.1.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

FIXTURE = Path(__file__).parent / "query_lake_reference.parquet"

# Charter §4.1 schema — one row per ticker-date pair.
SCHEMA = pa.schema(
    [
        ("ticker", pa.string()),
        ("trade_date", pa.date32()),
        ("iv30d_native", pa.float64()),
        ("iv60d_native", pa.float64()),
        ("iv90d_native", pa.float64()),
        ("or_fcst_20d_native", pa.float64()),
        ("slope_30d_native", pa.float64()),
        ("deriv_30d_native", pa.float64()),
        ("contango_native", pa.float64()),
        ("iv_rank_1y_native", pa.float64()),
        ("source_endpoint", pa.string()),
        ("source_captured_at", pa.timestamp("us", tz="UTC")),
    ]
)

_PLACEHOLDER_ROWS = [
    {
        "ticker": "PLCHLD1",
        "trade_date": date(2024, 10, 17),
        "iv30d_native": 0.2000,
        "iv60d_native": 0.2100,
        "iv90d_native": 0.2200,
        "or_fcst_20d_native": 0.1900,
        "slope_30d_native": 1.0,
        "deriv_30d_native": 0.10,
        "contango_native": 0.95,
        "iv_rank_1y_native": 0.50,
        "source_endpoint": "PLACEHOLDER",
        "source_captured_at": datetime(2024, 1, 1, tzinfo=timezone.utc),
    },
    {
        "ticker": "PLCHLD2",
        "trade_date": date(2024, 10, 18),
        "iv30d_native": 0.3000,
        "iv60d_native": 0.3100,
        "iv90d_native": 0.3200,
        "or_fcst_20d_native": 0.2800,
        "slope_30d_native": 1.5,
        "deriv_30d_native": 0.20,
        "contango_native": 0.94,
        "iv_rank_1y_native": 0.60,
        "source_endpoint": "PLACEHOLDER",
        "source_captured_at": datetime(2024, 1, 1, tzinfo=timezone.utc),
    },
    {
        "ticker": "PLCHLD3",
        "trade_date": date(2024, 10, 21),
        "iv30d_native": 0.2500,
        "iv60d_native": 0.2550,
        "iv90d_native": 0.2600,
        "or_fcst_20d_native": 0.2400,
        "slope_30d_native": 0.8,
        "deriv_30d_native": 0.05,
        "contango_native": 0.96,
        "iv_rank_1y_native": 0.40,
        "source_endpoint": "PLACEHOLDER",
        "source_captured_at": datetime(2024, 1, 1, tzinfo=timezone.utc),
    },
]


def build_table(rows=_PLACEHOLDER_ROWS) -> pa.Table:
    """Build the fixture Arrow table from row dicts, pinned to SCHEMA."""
    cols = {name: [r[name] for r in rows] for name in SCHEMA.names}
    return pa.table(cols, schema=SCHEMA)


def write_placeholder(path: Path = FIXTURE) -> Path:
    table = build_table()
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)
    return path


if __name__ == "__main__":
    out = write_placeholder()
    print(f"wrote placeholder golden-record fixture: {out}")
