"""Create or migrate the reconciliation ledger ``state.db`` (LOCK-029 amendment-1 §A6).

``state.db`` is git-ignored and local-only; this CLI reproduces it from the v1
schema on a fresh checkout. Idempotent -- run it as often as you like.

Run::

    python scripts/init_state_db.py                 # canonical path
    python scripts/init_state_db.py --db-path /tmp/x.db

Exit codes:
  0 -- db created/refreshed at schema v1, WAL on
  1 -- any error
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Make the in-tree ``optionsr`` package importable when this script is run
# directly on a fresh checkout, mirroring the repo's ``PYTHONPATH=src``
# convention without requiring the env var. parents[1] == repo root.
_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


def main(argv: list[str] | None = None) -> int:
    # Imported inside main so the sys.path bootstrap above runs first.
    from optionsr.agents.broker.reconciliation import CANONICAL_DB_PATH, init_state_db

    parser = argparse.ArgumentParser(
        description="Create/migrate the reconciliation ledger state.db (schema v1, WAL).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=CANONICAL_DB_PATH,
        help=f"Target sqlite path (default: {CANONICAL_DB_PATH}).",
    )
    args = parser.parse_args(argv)
    try:
        version = init_state_db(args.db_path)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"state.db ready: {args.db_path} (schema v{version}, WAL)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
