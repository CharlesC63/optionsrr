#!/usr/bin/env python3
"""Run the 27-variant iron-condor base-strategy edge sweep on the
Strategy 005 primary-rule triggered subset.

Builds the same panel ``run_lock_018_gate.py --live`` builds, applies
the primary rule, runs the sweep, writes summary + per-event parquets.

Usage::

    AWS_PROFILE=optionsrr PYTHONPATH=src \\
        .venv/bin/python scripts/strategy_005/run_base_edge_sweep.py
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
    sweep_base_edge,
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

LOGGER = logging.getLogger("strategy_005.run_base_edge_sweep")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2021, 12, 1))
    p.add_argument("--end", type=dt.date.fromisoformat, default=None)
    p.add_argument(
        "--summary-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_base_edge_sweep_summary_2026-05-26.parquet"
        ),
    )
    p.add_argument(
        "--events-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_base_edge_sweep_events_2026-05-26.parquet"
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

    # Build per-ticker close lookup spanning the full window + 60 calendar
    # days past the last trigger (covers the longest-DTE expiry).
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

    # Build a chain loader per DTE window so each variant pulls from the
    # right strike subset. All 3 dte windows share the same trade dates.
    cache_dir = pathlib.Path("data/cache/orats")
    chain_loaders = {
        30: make_cached_chain_loader(dte_low=25, dte_high=45, cache_dir=cache_dir),
        21: make_cached_chain_loader(dte_low=18, dte_high=28, cache_dir=cache_dir),
        15: make_cached_chain_loader(dte_low=12, dte_high=20, cache_dir=cache_dir),
    }

    def _chain_loader_dispatch(target_dte: int):
        return chain_loaders[target_dte]

    # The sweep API takes a single chain_loader callable, not a dispatch;
    # but we can wrap to read target_dte from a per-variant closure via
    # patching: easiest path is to run sub-sweeps per dte.
    summaries: list[pd.DataFrame] = []
    events: list[pd.DataFrame] = []
    for dte in (30, 21, 15):
        LOGGER.info("sub-sweep at target_dte=%d", dte)
        summ, ev = sweep_base_edge(
            triggers_df,
            orats_chain_loader=chain_loaders[dte],
            underlying_loader=_underlying_loader,
            wing_deltas=(0.16, 0.12, 0.08),
            target_dtes=(dte,),
            management_styles=("hold_to_expiry", "close_at_25pct", "close_at_50pct"),
        )
        summaries.append(summ)
        events.append(ev)

    summary_df = pd.concat(summaries, ignore_index=True)
    events_df = pd.concat(events, ignore_index=True)

    summary_df = summary_df.sort_values("base_sharpe", ascending=False).reset_index(drop=True)

    args.summary_out.parent.mkdir(parents=True, exist_ok=True)
    args.events_out.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_parquet(args.summary_out, index=False)
    events_df.to_parquet(args.events_out, index=False)
    LOGGER.info("wrote summary → %s", args.summary_out)
    LOGGER.info("wrote events  → %s", args.events_out)

    # Console table of summary sorted by base_sharpe desc
    pd.set_option("display.max_rows", 100)
    pd.set_option("display.width", 200)
    cols_view = [
        "variant_id",
        "n_events",
        "n_skips",
        "win_rate",
        "mean_pnl",
        "total_pnl",
        "max_drawdown",
        "base_sharpe",
        "profit_factor",
        "mean_dte_held",
    ]
    print(summary_df[cols_view].round(4).to_string(index=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
