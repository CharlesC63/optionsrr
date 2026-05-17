"""Initialise an empty cemetery.parquet with the v1 schema.

Run once via: ``uv run python scripts/init_cemetery.py``

The cemetery is the immutable record of every retired signal. The schema is
locked at v1 and lives at ``schemas/cemetery_entry.v1.json``. Every column
matches a property in that JSON schema, with type mappings chosen to round-trip
through pandas / pyarrow without loss.
"""

from __future__ import annotations

import pyarrow as pa
import pyarrow.parquet as pq

OUT_PATH = "data/cemetery.parquet"

SCHEMA = pa.schema(
    [
        pa.field("trace_id", pa.string(), nullable=False),
        pa.field("schema_version", pa.int32(), nullable=False),
        pa.field("emitted_at", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("signal_id", pa.string(), nullable=False),
        pa.field("sleeve_id", pa.string(), nullable=False),
        pa.field("retirement_date", pa.date32(), nullable=False),
        pa.field("retirement_reason", pa.string(), nullable=False),
        pa.field("moratorium_until_date", pa.date32(), nullable=False),
        pa.field("triggering_detector", pa.string(), nullable=False),
        pa.field("s3_certificate_path", pa.string(), nullable=False),
        pa.field("final_sharpe_252d", pa.string(), nullable=True),
        pa.field("total_live_trades", pa.int64(), nullable=True),
        pa.field("total_pnl", pa.string(), nullable=True),
        pa.field("final_kelly_tier", pa.string(), nullable=True),
    ]
)


def main() -> None:
    table = pa.Table.from_pylist([], schema=SCHEMA)
    pq.write_table(table, OUT_PATH, compression="snappy")
    print(f"Wrote empty cemetery: {OUT_PATH}")
    print(f"  rows: {table.num_rows}")
    print(f"  columns: {len(SCHEMA)}")


if __name__ == "__main__":
    main()
