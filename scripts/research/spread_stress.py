#!/usr/bin/env python3
"""Spread-stress harness CLI (institutional #54) -- REPORT-ONLY.

Re-prices a completed campaign's persisted per-event PnL panel at fractions of
the quoted spread {1.0, 0.75, 0.50} and prints the four-metric sensitivity
(net Sharpe / DSR / mean net-PnL) at each. The panel is opened READ-ONLY and
never mutated; the deterministic ship gate is untouched (it still evaluates the
conservative full-spread net_stopfill). See
``optionsr.agents.research.spread_stress`` for the re-price model and the gate
boundary.

Usage
-----
    PYTHONPATH=src python scripts/research/spread_stress.py \
        --panel optionsr_logs/audits/strategy_005_iron_condor_pnl_2026-05-26.parquet \
        --structure iron_condor

    # emit only the memo-embed markdown block (5.7 Spread stress)
    ... --emit-memo-block

The harness core (``run_spread_stress``) is driven through a ``price_events``
seam, so re-running the sim under a scaled cost model (``scale_spread``) is the
same call with a different pricer; this CLI wires the READ-ONLY panel pricer.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.agents.research.spread_stress import (
    DEFAULT_SPREAD_MULTS,
    panel_pricer,
    quoted_legs_for,
    render_spread_stress_markdown,
    run_spread_stress,
)
from optionsr.sleeves._common.sim_helpers import CostModel


def _parse_mults(raw: str | None) -> tuple[float, ...]:
    if not raw:
        return DEFAULT_SPREAD_MULTS
    return tuple(float(x) for x in raw.split(","))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Spread-stress harness (report-only): re-price a campaign at "
        "fractions of the quoted spread and tabulate net Sharpe / DSR / mean net-PnL."
    )
    parser.add_argument(
        "--panel",
        required=True,
        type=Path,
        help="Parquet of a completed campaign's per-event PnL panel (opened READ-ONLY).",
    )
    parser.add_argument(
        "--structure",
        required=True,
        help="Option structure (fixes the quoted-leg count), e.g. iron_condor.",
    )
    parser.add_argument(
        "--mults",
        default=None,
        help="Comma-separated spread multipliers (default: 1.0,0.75,0.50).",
    )
    parser.add_argument(
        "--n-study",
        type=int,
        default=1,
        help="Trial count for the DSR deflation (default 1; use the campaign's n_study).",
    )
    parser.add_argument("--net-pnl-col", default="net_pnl")
    parser.add_argument("--ticker-col", default="ticker")
    parser.add_argument("--time-col", default="trade_date")
    parser.add_argument(
        "--costs",
        type=Path,
        default=None,
        help="Path to costs.yaml (default: repo config/costs.yaml, LOCK-005).",
    )
    parser.add_argument(
        "--emit-memo-block",
        action="store_true",
        help="Print ONLY the memo-embed markdown block (### 5.7 Spread stress).",
    )
    args = parser.parse_args(argv)

    panel = pd.read_parquet(args.panel)
    cost_model = CostModel.from_yaml(args.costs)
    n_legs = quoted_legs_for(args.structure)
    pricer = panel_pricer(
        panel,
        structure=args.structure,
        cost_model=cost_model,
        net_pnl_col=args.net_pnl_col,
        ticker_col=args.ticker_col,
        time_col=args.time_col,
    )

    # Self-check: 1.0x must reproduce the panel's recorded net_pnl exactly.
    net_1x, _ = pricer(1.0)
    baseline = panel[args.net_pnl_col].to_numpy(dtype=float)
    if not np.allclose(np.asarray(net_1x, dtype=float), baseline):
        parser.error("1.0x re-price does not reproduce the panel baseline (bad pricer)")

    summary = run_spread_stress(
        pricer,
        structure=args.structure,
        n_legs=n_legs,
        n_study=args.n_study,
        spread_mults=_parse_mults(args.mults),
    )
    block = render_spread_stress_markdown(summary)

    if args.emit_memo_block:
        print("\n".join(block))
        return 0

    print(f"# Spread-stress harness (report-only) -- {args.panel.name}")
    print(
        f"structure={args.structure}  quoted_legs={n_legs}  "
        f"n_events={len(panel)}  n_study={args.n_study}"
    )
    print("1.0x reproduces the panel net_pnl exactly (self-check PASSED).")
    print()
    print("\n".join(block))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
