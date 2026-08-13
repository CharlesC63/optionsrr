#!/usr/bin/env python
"""Feedback seed #11 CLI: render the read-only TCA report (D5 rung 5).

READ-ONLY and NETWORK-FREE: reads the local reconciliation ledger
(``state.db``) and, optionally, ``config/costs.yaml`` for the assumptions
block; writes one markdown artifact under ``optionsr_logs/runtime/tca/``.
No venue interaction of any kind — this is the ledger reporting on itself.

    PYTHONPATH=src .venv/bin/python scripts/broker/tca_report.py
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from optionsr.agents.broker.tca_report import build_tca_report, render_markdown

_REPO = Path(__file__).resolve().parents[2]
_DEFAULT_DB = _REPO / "src" / "optionsr" / "agents" / "broker" / "state.db"
_DEFAULT_COSTS = _REPO / "config" / "costs.yaml"
_DEFAULT_OUT_DIR = _REPO / "optionsr_logs" / "runtime" / "tca"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=_DEFAULT_DB)
    parser.add_argument("--costs", type=Path, default=_DEFAULT_COSTS)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    costs = None
    if args.costs.is_file():
        import yaml

        raw = yaml.safe_load(args.costs.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            # carry only the assumption blocks the report compares against
            costs = {k: raw[k] for k in ("fees", "slippage") if k in raw}

    report = build_tca_report(args.db, costs=costs)
    md = render_markdown(report)

    out = args.out
    if out is None:
        _DEFAULT_OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = _DEFAULT_OUT_DIR / f"tca_{datetime.now(UTC).date().isoformat()}.md"
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"\n[written: {out}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
