#!/usr/bin/env python3
"""Null / alternative calibration of the repo's own CSCV PBO statistic.

WHY THIS EXISTS
---------------
The Fable-5 audit (R11(c)) asks the fund to pre-register ONE PBO threshold.
A threshold is only meaningful next to the statistic's behaviour under a
known null. This script measures that behaviour by Monte-Carlo against
``optionsr.lib.afml.pbo.compute_pbo`` -- the exact function the campaign
runner calls (`campaign_runner.py:225`) -- so the numbers quoted in any
decision packet or LOCK are reproducible from this repo rather than from a
session scratchpad.

It is a standalone OFFLINE calibration utility:
  * it has ZERO importers anywhere in ``src/``, ``tests/`` or ``scripts/``;
  * it reads no market data, no lake, no cache, no credentials;
  * it writes nothing unless ``--out`` is given;
  * it changes no gate, no verdict, no constant.

REPRODUCIBILITY CONTRACT
------------------------
Every reported figure is a function of exactly ``(--seed, --reps, --t,
--drift, --n-configs)`` plus the pinned ``compute_pbo``.  ``numpy``'s
``default_rng`` (PCG64) stream is version-stable, so re-running the printed
command reproduces the printed digits bit-for-bit on any platform.

Monte-Carlo error is REPORTED, never hidden: each probability is a binomial
proportion over ``reps`` draws, so its standard error is
``sqrt(p*(1-p)/reps)`` -- about +/-0.029 at p=0.5 with reps=300 and about
+/-0.005 with reps=10000.  Do not quote a third decimal place that the
standard error does not support.

USAGE
-----
    # the calibration cited by the PBO decision packet (2026-07-23):
    uv run python scripts/research/pbo_null_calibration.py \
        --seed 20260723 --reps 10000 --t 150 --drift 0.15 \
        --n-configs 2 3 4 5 6 8 --out /tmp/pbo_calibration.json

STRUCTURAL FACT THIS MEASURES
-----------------------------
``pbo.py:94`` scores the in-sample winner's OOS relative rank as
``(argsort(argsort(oos_sharpes))[winner] + 1) / n_strategies`` and
``pbo.py:97`` counts a "loss" when that rank is ``<= 0.5``.  Over only ``n``
admissible ranks {1/n, 2/n, ..., 1} the achievable loss-fraction is
quantised, and the NULL CENTRE therefore depends on ``n``:
approximately 1/2 for even ``n`` and (n-1)/(2n) for odd ``n``.  A single
scalar PBO threshold consequently does NOT mean the same thing at n=3 as it
does at n=4 -- which is the whole point of running this before ratifying a
number.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# Import the repo's own implementation -- never a re-implementation.
_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:  # allow `python scripts/research/...` without an install
    sys.path.insert(0, str(_SRC))

from optionsr.lib.afml.pbo import compute_pbo  # noqa: E402


def _one_draw(rng: np.random.Generator, n_configs: int, t: int, drift: float) -> float:
    """One CSCV PBO draw over ``n_configs`` iid candidates of length ``t``.

    ``drift`` is the per-bar mean added to candidate 0 only, in units of the
    candidate's own unit standard deviation.  ``drift == 0.0`` is the PURE
    NULL (no candidate has any edge); ``drift > 0`` is the ALTERNATIVE (one
    genuinely-better cell), which measures the leg's TRUE-positive rate.
    """
    mat = rng.standard_normal((t, n_configs))
    if drift:
        mat[:, 0] += drift
    folds = [pd.Series(mat[:, k]) for k in range(n_configs)]
    return float(compute_pbo(folds))


def _binom_se(p: float, reps: int) -> float:
    return math.sqrt(max(p * (1.0 - p), 0.0) / reps) if reps > 0 else float("nan")


def calibrate(*, n_configs: int, reps: int, t: int, drift: float, seed: int) -> dict[str, Any]:
    """Measured PBO distribution for one grid width.  Deterministic in ``seed``."""
    rng = np.random.default_rng(seed)
    values = np.array([_one_draw(rng, n_configs, t, drift) for _ in range(reps)])
    p_le_050 = float(np.mean(values <= 0.50))
    p_lt_020 = float(np.mean(values < 0.20))
    return {
        "n_configs": n_configs,
        "reps": reps,
        "t": t,
        "drift": drift,
        "seed": seed,
        "mean_pbo": round(float(np.mean(values)), 4),
        "median_pbo": round(float(np.median(values)), 4),
        "p_pbo_le_0.50": round(p_le_050, 4),
        "p_pbo_le_0.50_se": round(_binom_se(p_le_050, reps), 4),
        "p_pbo_lt_0.20": round(p_lt_020, 4),
        "p_pbo_lt_0.20_se": round(_binom_se(p_lt_020, reps), 4),
        # `<=` vs `<` at exactly 0.50 -- the boundary-convention question.
        "p_pbo_eq_0.50": round(float(np.mean(values == 0.50)), 4),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Monte-Carlo calibration of lib/afml/pbo.compute_pbo (CSCV)."
    )
    ap.add_argument("--seed", type=int, required=True, help="PCG64 seed (reproducibility key)")
    ap.add_argument("--reps", type=int, default=10000, help="Monte-Carlo replications per width")
    ap.add_argument("--t", type=int, default=150, help="series length T (aligned event-days)")
    ap.add_argument(
        "--drift",
        type=float,
        default=0.0,
        help="per-bar drift added to candidate 0, in sigma units. 0.0 = PURE NULL.",
    )
    ap.add_argument(
        "--n-configs",
        type=int,
        nargs="+",
        default=[2, 3, 4, 5, 6, 8],
        help="grid widths to calibrate",
    )
    ap.add_argument("--out", type=Path, default=None, help="optional JSON output path")
    args = ap.parse_args(argv)

    rows = [
        # Each width gets its own derived seed so widths are independent yet
        # the whole run is a pure function of --seed.
        calibrate(
            n_configs=n,
            reps=args.reps,
            t=args.t,
            drift=args.drift,
            seed=args.seed + 1000 * n,
        )
        for n in args.n_configs
    ]
    payload = {
        "generator": "scripts/research/pbo_null_calibration.py",
        "statistic": "optionsr.lib.afml.pbo.compute_pbo (CSCV, AFML Ch 11)",
        "argv": {
            "seed": args.seed,
            "reps": args.reps,
            "t": args.t,
            "drift": args.drift,
            "n_configs": args.n_configs,
        },
        "note": (
            "Probabilities are binomial proportions over --reps draws; the "
            "accompanying _se fields are their Monte-Carlo standard errors. "
            "Do not quote digits finer than the standard error supports."
        ),
        "rows": rows,
    }
    text = json.dumps(payload, indent=2, sort_keys=True)
    print(text)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover - offline utility
    raise SystemExit(main())
