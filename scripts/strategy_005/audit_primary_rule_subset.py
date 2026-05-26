#!/usr/bin/env python3
"""Primary-rule subset audit — diagnostic 2 of 4 for Strategy 005.

For each of the 9 real L1 meta features, computes the Spearman rank
correlation against the 5-day forward straddle-PnL proxy label,
partitioned by whether the primary VRP+IV+Term rule fires on that
(trade_date, ticker) row. Adds a 1000-iter bootstrap 95% CI on each
IC so the verdict can call out features whose CI excludes 0 in one
subset but not the other (regime-mismatch signature).

Output:
    optionsr_logs/audits/strategy_005_primary_rule_subset_<DATE>.parquet

This script is **read-only** — it does not write to S3, does not
modify production code paths, and does not change any indicator,
loader, or gate runner. It calls ``build_live_feature_panel`` exactly
as the gate does (same universe, same window, same caches).

Usage::

    AWS_PROFILE=optionsrr PYTHONPATH=src \\
        .venv/bin/python scripts/strategy_005/audit_primary_rule_subset.py

Add ``--smoke`` for a 3-ticker dry run (SPY only loaded; subset counts
will not match the 775 vs 2593 production split — for wiring check
only).
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import pathlib
import sys
from typing import Final

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

_SRC = pathlib.Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from optionsr.strategies.strategy_005_vrp_ic_index import (  # noqa: E402
    apply_primary_rule,
    synthesize_straddle_paths,
)
from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (  # noqa: E402
    L1_FEATURE_COLUMNS,
)
from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (  # noqa: E402
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (  # noqa: E402
    PILOT_UNIVERSE_23,
    TRAINING_UNIVERSE_3,
)

LOGGER = logging.getLogger("strategy_005.audit_primary_rule_subset")

DEFAULT_START: Final[dt.date] = dt.date(2021, 12, 1)
DEFAULT_K_AHEAD: Final[int] = 5
DEFAULT_PATH_SEED: Final[int] = 42
BOOTSTRAP_ITERS: Final[int] = 1000
BOOTSTRAP_SEED: Final[int] = 20260526


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--start",
        type=dt.date.fromisoformat,
        default=DEFAULT_START,
        help="Inclusive start date (default 2021-12-01 — matches PR #89 baseline).",
    )
    p.add_argument(
        "--end",
        type=dt.date.fromisoformat,
        default=None,
        help="Inclusive end date (default: today UTC).",
    )
    p.add_argument(
        "--smoke",
        action="store_true",
        help="Dry-run on SPY-only; subset counts won't match production.",
    )
    p.add_argument(
        "--pilot",
        action="store_true",
        help=(
            "Load the full 23-ETF pilot universe instead of the 3-ticker "
            "training universe. Default matches `run_lock_018_gate.py --live`."
        ),
    )
    p.add_argument(
        "--out",
        type=pathlib.Path,
        default=None,
        help=(
            "Output parquet path. Default: "
            "optionsr_logs/audits/strategy_005_primary_rule_subset_<DATE>.parquet"
        ),
    )
    return p.parse_args(argv)


def _build_continuous_label(index: pd.MultiIndex, *, k_ahead: int, seed: int) -> pd.Series:
    """Synthesize per-row 5-day straddle paths → short-straddle PnL proxy.

    Returns ``(t0 - t_k) / t0`` per row — positive => short-straddle
    PnL > 0 (premium decayed). Same generative process the gate uses
    on triggered rows, just extended to the full panel index so we can
    measure feature↔label correlation on both subsets.
    """
    paths = synthesize_straddle_paths(index, k_ahead=k_ahead, seed=seed)
    t0 = paths["t0"]
    tk = paths[f"t{k_ahead}"]
    return ((t0 - tk) / t0).rename("straddle_short_ret")


def _bootstrap_spearman_ci(
    x: pd.Series,
    y: pd.Series,
    *,
    iters: int = BOOTSTRAP_ITERS,
    seed: int = BOOTSTRAP_SEED,
    ci: float = 0.95,
) -> tuple[float, float, float]:
    """Return (point_ic, ci_low, ci_high). NaN if too few obs."""
    aligned = pd.concat([x, y], axis=1).dropna()
    n = len(aligned)
    if n < 30:
        return float("nan"), float("nan"), float("nan")
    # nunique check — if either column is constant Spearman is undefined
    if aligned.iloc[:, 0].nunique() < 2 or aligned.iloc[:, 1].nunique() < 2:
        return 0.0, float("nan"), float("nan")
    point, _ = spearmanr(aligned.iloc[:, 0], aligned.iloc[:, 1])
    rng = np.random.default_rng(seed)
    idx = np.arange(n)
    samples = np.empty(iters, dtype=np.float64)
    for i in range(iters):
        boot = rng.choice(idx, size=n, replace=True)
        a = aligned.iloc[boot, 0].to_numpy()
        b = aligned.iloc[boot, 1].to_numpy()
        if np.unique(a).size < 2 or np.unique(b).size < 2:
            samples[i] = np.nan
            continue
        s, _ = spearmanr(a, b)
        samples[i] = s
    samples = samples[~np.isnan(samples)]
    if samples.size == 0:
        return float(point), float("nan"), float("nan")
    alpha = (1.0 - ci) / 2.0
    low = float(np.quantile(samples, alpha))
    high = float(np.quantile(samples, 1.0 - alpha))
    return float(point), low, high


def _audit_one_feature(
    feature: pd.Series, label: pd.Series, *, subset_name: str
) -> dict[str, float]:
    """Stats for one feature × label slice."""
    aligned = pd.concat([feature, label], axis=1).dropna()
    n = len(aligned)
    if n == 0:
        return {
            "subset": subset_name,
            "spearman_ic": float("nan"),
            "spearman_ic_ci_low": float("nan"),
            "spearman_ic_ci_high": float("nan"),
            "mean": float("nan"),
            "std": float("nan"),
            "pct_nonzero": float("nan"),
            "n": 0,
        }
    point, low, high = _bootstrap_spearman_ci(aligned.iloc[:, 0], aligned.iloc[:, 1])
    return {
        "subset": subset_name,
        "spearman_ic": point,
        "spearman_ic_ci_low": low,
        "spearman_ic_ci_high": high,
        "mean": float(aligned.iloc[:, 0].mean()),
        "std": float(aligned.iloc[:, 0].std()),
        "pct_nonzero": float((aligned.iloc[:, 0] != 0).mean()),
        "n": n,
    }


def audit(
    panel: pd.DataFrame, *, k_ahead: int = DEFAULT_K_AHEAD, seed: int = DEFAULT_PATH_SEED
) -> pd.DataFrame:
    """Run the subset audit on a feature panel.

    Returns a tidy frame with one row per (feature, subset) pair. The
    panel must contain the 9 ``L1_FEATURE_COLUMNS`` and the 5 primary
    feature columns ``apply_primary_rule`` consumes.
    """
    missing = [c for c in L1_FEATURE_COLUMNS if c not in panel.columns]
    if missing:
        raise KeyError(f"panel missing L1 feature columns: {missing}")

    trigger = apply_primary_rule(panel)
    label = _build_continuous_label(panel.index, k_ahead=k_ahead, seed=seed)

    triggered_mask = trigger.astype(bool)
    LOGGER.info(
        "panel rows=%d triggered=%d non_triggered=%d",
        len(panel),
        int(triggered_mask.sum()),
        int((~triggered_mask).sum()),
    )

    rows: list[dict] = []
    for feat in L1_FEATURE_COLUMNS:
        feature = panel[feat]
        rows.append(
            {
                "feature": feat,
                **_audit_one_feature(
                    feature[triggered_mask], label[triggered_mask], subset_name="triggered"
                ),
            }
        )
        rows.append(
            {
                "feature": feat,
                **_audit_one_feature(
                    feature[~triggered_mask],
                    label[~triggered_mask],
                    subset_name="non_triggered",
                ),
            }
        )

    out = pd.DataFrame(rows)
    cols = [
        "feature",
        "subset",
        "n",
        "spearman_ic",
        "spearman_ic_ci_low",
        "spearman_ic_ci_high",
        "mean",
        "std",
        "pct_nonzero",
    ]
    return out[cols]


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args(argv)
    end = args.end or dt.date.today()

    # Match run_lock_018_gate.py --live default: load training universe only.
    # The full 23-ETF pilot is only loaded when --pilot is set on the gate; the
    # audit's primary-rule firing happens on the same 3 tickers either way.
    if args.smoke:
        tickers = ("SPY",)
    elif args.pilot:
        tickers = PILOT_UNIVERSE_23
    else:
        tickers = TRAINING_UNIVERSE_3
    LOGGER.info(
        "loading panel: %d tickers, %s → %s (training-universe restriction = %s)",
        len(tickers),
        args.start,
        end,
        TRAINING_UNIVERSE_3,
    )
    panel = build_live_feature_panel(tickers, start=args.start, end=end)
    panel = panel[panel.index.get_level_values("ticker").isin(TRAINING_UNIVERSE_3)]
    if panel.empty:
        LOGGER.error("panel empty after training-universe restriction")
        return 2

    df = audit(panel)

    triggered_total = int(df.loc[df["subset"] == "triggered", "n"].iloc[0])
    nontrig_total = int(df.loc[df["subset"] == "non_triggered", "n"].iloc[0])
    LOGGER.info(
        "audit done: 9 features × 2 subsets; triggered_n=%d non_triggered_n=%d",
        triggered_total,
        nontrig_total,
    )

    if args.out is None:
        out_dir = pathlib.Path("optionsr_logs/audits")
        out_dir.mkdir(parents=True, exist_ok=True)
        today = dt.datetime.now(tz=dt.UTC).strftime("%Y-%m-%d")
        out = out_dir / f"strategy_005_primary_rule_subset_{today}.parquet"
    else:
        out = args.out
        out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    LOGGER.info("wrote %s", out)

    print(df.to_string(index=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
