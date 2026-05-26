#!/usr/bin/env python3
"""Run the PR #95 walk-forward harness on the 23-ETF pilot universe.

Same frozen variant (wing=0.08, dte=21, close_at_30pct), same fold layout,
same shuffle seed — only the training universe expands from
TRAINING_UNIVERSE_3 (SPY/QQQ/IWM) to PILOT_UNIVERSE_23 (all 23 pilot ETFs).

The hypothesis from PR #95: f2's borderline Sharpe (0.487) was small-
sample noise rather than a genuinely weak fold. Expanding training to
23 tickers ~triples the per-fold trade count and should shrink per-fold
Sharpe standard error by √3 ≈ 1.7×, pulling f2 above the 0.5 cutoff if
the noise hypothesis is correct.

Usage::

    AWS_PROFILE=optionsrr PYTHONPATH=src \\
        .venv/bin/python scripts/strategy_005/run_walk_forward_expanded.py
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
    PILOT_UNIVERSE_23,
)
from optionsr.strategies.strategy_005_vrp_ic_index.walk_forward import (  # noqa: E402
    DEFAULT_FOLD_BOUNDARIES,
    bootstrap_sharpe_ci,
    walk_forward_validate,
)

LOGGER = logging.getLogger("strategy_005.run_walk_forward_expanded")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2021, 12, 1))
    p.add_argument("--end", type=dt.date.fromisoformat, default=None)
    p.add_argument(
        "--summary-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_expanded_summary_2026-05-26.parquet"
        ),
    )
    p.add_argument(
        "--shuffle-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_expanded_shuffle_2026-05-26.parquet"
        ),
    )
    p.add_argument(
        "--events-out",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_expanded_events_2026-05-26.parquet"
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
        "building feature panel: training=PILOT_UNIVERSE_23 (%d tickers), window=%s → %s",
        len(PILOT_UNIVERSE_23),
        args.start,
        end,
    )
    panel = build_live_feature_panel(PILOT_UNIVERSE_23, start=args.start, end=end)
    panel = panel[panel.index.get_level_values("ticker").isin(PILOT_UNIVERSE_23)]
    trigger = apply_primary_rule(panel)
    triggered_idx = panel.index[trigger.astype(bool)]
    triggers_df = pd.DataFrame(index=triggered_idx).reset_index()
    LOGGER.info("triggers (23 ETFs): %d", len(triggers_df))

    last_trigger = pd.Timestamp(triggered_idx.get_level_values("trade_date").max()).date()
    ohlcv = load_massive_panel(
        PILOT_UNIVERSE_23,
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
    print("\n=== Per-fold (23 ETFs) ===")
    print(per_fold[cols].round(4).to_string(index=False))
    print("\n=== Shuffle-control (23 ETFs) ===")
    print(shuffle[cols].round(4).to_string(index=False))

    # Bootstrap 95% CI on f2's Sharpe — the PR #95 breach fold.
    f2_events = events[events["fold_id"] == "f2"]
    if not f2_events.empty:
        f2_pnl = f2_events["net_pnl"].astype(float)
        # Span ~1 year for f2.
        f2_span = max(0.1, (pd.Timestamp("2025-05-31") - pd.Timestamp("2024-06-01")).days / 365.25)
        point, lo, hi = bootstrap_sharpe_ci(f2_pnl, span_years=f2_span, n_iters=1000, seed=20260526)
        print(
            f"\n=== f2 Sharpe bootstrap (n={len(f2_pnl)}, span={f2_span:.2f}yr) ===\n"
            f"point estimate = {point:.4f}\n"
            f"95% CI         = [{lo:.4f}, {hi:.4f}]"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
