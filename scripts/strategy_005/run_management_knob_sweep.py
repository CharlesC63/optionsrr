#!/usr/bin/env python3
"""Run the 10-variant management-knob fine sweep on the 775 primary-rule
triggered events. Holds wing=0.08, dte=21 fixed (PR #93 rank-1 region);
varies the close-at-NN% threshold across 9 grid points plus a
hold-to-expiry baseline.

Usage::

    AWS_PROFILE=optionsrr PYTHONPATH=src \\
        .venv/bin/python scripts/strategy_005/run_management_knob_sweep.py
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import pathlib
import sys

import pandas as pd

_SRC = pathlib.Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule  # noqa: E402
from optionsr.strategies.strategy_005_vrp_ic_index.base_edge_sweep import (  # noqa: E402
    sweep_management_knob,
)
from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import (  # noqa: E402
    make_cached_chain_loader,
)
from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (  # noqa: E402
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (  # noqa: E402
    load_massive_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (  # noqa: E402
    TRAINING_UNIVERSE_3,
)

LOGGER = logging.getLogger("strategy_005.run_management_knob_sweep")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2021, 12, 1))
    p.add_argument("--end", type=dt.date.fromisoformat, default=None)
    p.add_argument(
        "--summary-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_management_knob_sweep_summary_2026-05-26.parquet"
        ),
    )
    p.add_argument(
        "--events-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_management_knob_sweep_events_2026-05-26.parquet"
        ),
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args(argv)
    end = args.end or dt.date.today()

    LOGGER.info(
        "building feature panel: training=%s, window=%s → %s",
        TRAINING_UNIVERSE_3,
        args.start,
        end,
    )
    panel = build_live_feature_panel(TRAINING_UNIVERSE_3, start=args.start, end=end)
    panel = panel[panel.index.get_level_values("ticker").isin(TRAINING_UNIVERSE_3)]
    trigger = apply_primary_rule(panel)
    triggered_idx = panel.index[trigger.astype(bool)]
    triggers_df = pd.DataFrame(index=triggered_idx).reset_index()
    LOGGER.info("triggers: %d", len(triggers_df))

    last_trigger = pd.Timestamp(triggered_idx.get_level_values("trade_date").max()).date()
    ohlcv = load_massive_panel(
        TRAINING_UNIVERSE_3,
        start=args.start,
        end=last_trigger + dt.timedelta(days=60),
        asset_class="equities",
    )
    close_lookup = ohlcv["close"].dropna()

    def _underlying_loader(ticker, day):
        key = (pd.Timestamp(day), ticker.upper())
        try:
            return float(close_lookup.loc[key])
        except (KeyError, TypeError):
            return None

    chain_loader = make_cached_chain_loader(
        dte_low=18, dte_high=28, cache_dir=pathlib.Path("data/cache/orats")
    )

    summary, events = sweep_management_knob(
        triggers_df,
        orats_chain_loader=chain_loader,
        underlying_loader=_underlying_loader,
        wing_delta=0.08,
        target_dte=21,
        exit_thresholds_pct=(15, 20, 25, 30, 35, 40, 50, 60, 75),
        include_hold_to_expiry_baseline=True,
    )
    summary = summary.sort_values("base_sharpe", ascending=False).reset_index(drop=True)

    args.summary_out.parent.mkdir(parents=True, exist_ok=True)
    args.events_out.parent.mkdir(parents=True, exist_ok=True)
    summary.to_parquet(args.summary_out, index=False)
    events.to_parquet(args.events_out, index=False)
    LOGGER.info("wrote summary → %s", args.summary_out)
    LOGGER.info("wrote events  → %s", args.events_out)

    pd.set_option("display.max_rows", 100)
    pd.set_option("display.width", 220)
    cols = [
        "exit_threshold_pct",
        "management_style",
        "n_events",
        "n_skips",
        "win_rate",
        "mean_pnl",
        "total_pnl",
        "max_drawdown",
        "base_sharpe",
        "sortino",
        "profit_factor",
        "avg_days_held",
        "pct_mtm_target_hit",
    ]
    print(summary[cols].round(4).to_string(index=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
