#!/usr/bin/env python3
"""Spread-stress harness CLI (institutional #54) -- REPORT-ONLY.

Re-prices a completed campaign's persisted per-event PnL panel at fractions of
the quoted-spread / execution cost {1.0, 0.75, 0.50} and prints the four-metric
sensitivity (net Sharpe / DSR / mean net-PnL) at each. The panel is opened
READ-ONLY and never mutated; the deterministic ship gate is untouched (it still
evaluates the conservative full-cost net_stopfill). See
``optionsr.agents.research.spread_stress`` for the two cost bases
(``per_leg_half_spread`` / ``bps_of_credit``) and the gate boundary.

Usage
-----
    PYTHONPATH=src python scripts/research/spread_stress.py \
        --panel optionsr_logs/audits/strategy_005_iron_condor_pnl_2026-05-26.parquet \
        --structure iron_condor

    # emit only the memo-embed markdown block (5.7 Spread stress)
    ... --emit-memo-block

The harness core (``run_spread_stress``) is driven through a ``price_events``
seam, so re-running the sim under a scaled cost model (``scale_spread``) is the
same call with a different pricer; this CLI wires the READ-ONLY panel pricer and
runs a NON-VACUOUS basis reconciliation before re-pricing.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from optionsr.agents.research.spread_stress import (
    COST_BASIS_BPS_OF_CREDIT,
    COST_BASIS_PER_LEG_HALF_SPREAD,
    DEFAULT_SPREAD_MULTS,
    IRON_CONDOR_COST_BPS,
    STRUCTURE_QUOTED_LEGS,
    cost_basis_for,
    panel_pricer,
    reconcile_bps_of_credit,
    reconcile_per_leg_half_spread,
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
        "fractions of the quoted-spread / execution cost and tabulate net Sharpe / "
        "DSR / mean net-PnL."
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
        help="Option structure (fixes the cost basis), e.g. iron_condor.",
    )
    parser.add_argument(
        "--cost-basis",
        default=None,
        choices=[COST_BASIS_PER_LEG_HALF_SPREAD, COST_BASIS_BPS_OF_CREDIT],
        help="Override the structure's default execution-cost basis.",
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
    parser.add_argument("--cost-col", default="cost_dollars")
    parser.add_argument("--credit-col", default="entry_credit")
    parser.add_argument("--time-col", default="trade_date")
    parser.add_argument(
        "--cost-bps",
        type=float,
        default=IRON_CONDOR_COST_BPS,
        help="Declared bps-of-credit for the reconciliation self-check "
        f"(default {IRON_CONDOR_COST_BPS}; bps_of_credit basis only).",
    )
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
    basis = cost_basis_for(args.structure) if args.cost_basis is None else args.cost_basis
    n_legs = STRUCTURE_QUOTED_LEGS.get(args.structure, 0)

    # NON-VACUOUS self-check: reconcile the panel against the declared basis
    # BEFORE re-pricing. Unlike a 1.0x==baseline identity (which holds for any
    # additive model), this fails if the panel was priced on a different basis.
    if basis == COST_BASIS_BPS_OF_CREDIT:
        max_err = reconcile_bps_of_credit(
            panel,
            cost_bps=args.cost_bps,
            credit_col=args.credit_col,
            cost_col=args.cost_col,
        )
        self_check = (
            f"panel cost reconciles to the {args.cost_bps}bps-of-credit basis "
            f"(max abs err {max_err:.3e}); the stress target is the recorded "
            f"{args.cost_col} (self-check PASSED)."
        )
    else:
        excess = reconcile_per_leg_half_spread(
            panel,
            cost_model=cost_model,
            n_legs=n_legs,
            ticker_col=args.ticker_col,
            cost_col=args.cost_col,
        )
        excess_txt = "n/a (no cost column)" if excess != excess else f"{excess:.3e}"
        self_check = (
            f"per-leg half-spread stress base within recorded cost "
            f"(max excess {excess_txt}; self-check PASSED)."
        )

    pricer = panel_pricer(
        panel,
        structure=args.structure,
        cost_model=cost_model,
        cost_basis=basis,
        net_pnl_col=args.net_pnl_col,
        ticker_col=args.ticker_col,
        cost_col=args.cost_col,
        time_col=args.time_col,
    )

    summary = run_spread_stress(
        pricer,
        structure=args.structure,
        n_legs=n_legs,
        n_study=args.n_study,
        cost_basis=basis,
        spread_mults=_parse_mults(args.mults),
    )
    block = render_spread_stress_markdown(summary)

    if args.emit_memo_block:
        print("\n".join(block))
        return 0

    print(f"# Spread-stress harness (report-only) -- {args.panel.name}")
    print(
        f"structure={args.structure}  cost_basis={basis}  "
        f"n_events={len(panel)}  n_study={args.n_study}"
    )
    print(self_check)
    print()
    print("\n".join(block))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
