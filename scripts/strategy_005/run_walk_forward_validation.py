#!/usr/bin/env python3
"""Run walk-forward OOS validation of the PR #93+#94 in-sample best variant.

Frozen variant: (wing_delta=0.08, target_dte=21, management=close_at_30pct).
Window: 2021-12-01 → 2026-05-26. Three expanding-window OOS folds plus
pooled OOS plus in-sample reference. Stratified 3-bucket shuffle control
for the regime-shift vs. overfitting fingerprint.

Universe: SPY/QQQ/IWM (TRAINING_UNIVERSE_3) — matches PR #94 close_at_30pct
in-sample reference so the row replays exactly.

Usage::

    AWS_PROFILE=optionsrr PYTHONPATH=src \\
        .venv/bin/python scripts/strategy_005/run_walk_forward_validation.py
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
from optionsr.strategies.strategy_005_vrp_ic_index.walk_forward import (  # noqa: E402
    DEFAULT_FOLD_BOUNDARIES,
    walk_forward_validate,
)

LOGGER = logging.getLogger("strategy_005.run_walk_forward_validation")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2021, 12, 1))
    p.add_argument("--end", type=dt.date.fromisoformat, default=None)
    p.add_argument(
        "--summary-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_summary_2026-05-26.parquet"
        ),
    )
    p.add_argument(
        "--shuffle-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_shuffle_2026-05-26.parquet"
        ),
    )
    p.add_argument(
        "--events-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_events_2026-05-26.parquet"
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

    per_fold, shuffle, events = walk_forward_validate(
        triggers_df,
        orats_chain_loader=chain_loader,
        underlying_loader=_underlying_loader,
        wing_delta=0.08,
        target_dte=21,
        management_style="close_at_30pct",
        fold_boundaries=DEFAULT_FOLD_BOUNDARIES,
        cost_bps=5.0,
        shuffle_seed=20260526,
        shuffle_buckets=3,
    )

    args.summary_out.parent.mkdir(parents=True, exist_ok=True)
    per_fold.to_parquet(args.summary_out, index=False)
    shuffle.to_parquet(args.shuffle_out, index=False)
    events.to_parquet(args.events_out, index=False)
    LOGGER.info("wrote summary → %s", args.summary_out)
    LOGGER.info("wrote shuffle → %s", args.shuffle_out)
    LOGGER.info("wrote events  → %s", args.events_out)

    pd.set_option("display.max_rows", 100)
    pd.set_option("display.width", 220)
    cols = [
        "fold_id",
        "oos_start",
        "oos_end",
        "n_events",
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
    print("\n=== Per-fold walk-forward summary ===")
    print(per_fold[cols].round(4).to_string(index=False))
    print("\n=== Shuffle-control summary ===")
    print(shuffle[cols].round(4).to_string(index=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
