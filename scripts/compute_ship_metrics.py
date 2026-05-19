"""PR-N — Phase-8 ship-metrics CLI (replaces PR-M stub).

Orchestrates PR-G..PR-L end-to-end: load config → load features (PR-G) →
load labels (PR-I) → build TrainingMatrix (PR-J) → walk-forward (PR-K) →
compute_ship_metrics (PR-L) → serialize ShipMetricsReport JSON.

phase8.md §9.1 is the CLI surface; §9.2 the strictness contract; §8.2
the aggregator signature.  SOFT mode (PR-N only) overrides happen inside
``compute_ship_metrics``; the CLI is a pass-through for ``--mode``.

Refs: phase8.md §8.2, §9.1, §9.2, §11; PR-N.md §3, §13 (locks 1-11).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pyarrow.compute as pc
import pyarrow.dataset as pds
import yaml
from sklearn.base import BaseEstimator

from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.pipeline.stitch import build_training_matrix
from optionsr.pipeline.walk_forward import walk_forward
from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel

__all__ = ["main"]


# --- §13.11 lock: hard-coded sleeve registry (Phase-8 PoC) -------------------
# Each value is a zero-arg callable returning a sklearn-compatible estimator
# — mirrors tests/sleeves/S_FLOW_meta/test_integration.py:243-246.
SLEEVE_MODEL_FACTORIES: dict[str, Callable[[], BaseEstimator]] = {
    "S_FLOW_meta": SFlowMetaModel,
}


def _resolve_model_factory(sleeve: str) -> Callable[[], BaseEstimator]:
    try:
        return SLEEVE_MODEL_FACTORIES[sleeve]
    except KeyError:
        raise SystemExit(
            f"Unknown sleeve {sleeve!r}. Known sleeves: "
            f"{sorted(SLEEVE_MODEL_FACTORIES)}. Register the sleeve in "
            f"SLEEVE_MODEL_FACTORIES in scripts/compute_ship_metrics.py."
        ) from None


def _resolve_git_sha() -> str:
    """Resolve git SHA for provenance. git rev-parse → GITHUB_SHA → 'unknown'."""
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        sha = os.environ.get("GITHUB_SHA", "").strip()
        if sha:
            return sha
        warnings.warn("git_sha unresolved; using 'unknown'", stacklevel=2)
        return "unknown"


def _resolve_tickers(spec: Any, *, signal_sleeve: str) -> tuple[str, ...] | None:
    """Resolve a ``ticker_universe`` spec into a tuple of upper-case tickers."""
    if spec is None or spec == "ALL":
        return None
    if isinstance(spec, list):
        return tuple(str(t).upper() for t in spec)
    if isinstance(spec, str):
        if spec == "ALL_S_FLOW_ELIGIBLE":
            from optionsr.sleeves.S_FLOW_meta import resolve_all_s_flow_eligible

            return tuple(resolve_all_s_flow_eligible())
        # Treat as comma-separated tickers.
        return tuple(t.strip().upper() for t in spec.split(",") if t.strip())
    raise SystemExit(f"unsupported ticker_universe spec: {spec!r}")


def _autodetect_asof_window(
    *, features_root: Path, signal_sleeve: str, features: list[str]
) -> tuple[dt.datetime, dt.datetime]:
    """Scan the features dataset min/max ``as_of`` when CLI args are absent."""
    sleeve_dir = features_root / signal_sleeve
    if not sleeve_dir.is_dir():
        raise SystemExit(
            f"features-root sleeve directory missing: {sleeve_dir} "
            f"(cannot auto-detect --asof-start/--asof-end)"
        )
    dataset = pds.dataset(sleeve_dir, partitioning="hive", format="parquet")
    table = dataset.to_table(columns=["as_of"], filter=pc.field("feature").isin(list(features)))
    if table.num_rows == 0:
        raise SystemExit(
            f"no features found under {sleeve_dir} for features={features} "
            f"(cannot auto-detect --asof-start/--asof-end)"
        )
    asof_min = pc.min(table.column("as_of")).as_py()
    asof_max = pc.max(table.column("as_of")).as_py()
    return asof_min, asof_max


def _parse_iso(value: str) -> dt.datetime:
    """Parse ISO-8601; naive input is treated as UTC."""
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.UTC)
    return parsed


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Phase-8 ship-metrics CLI (PR-N; phase8.md §9.1).",
        allow_abbrev=False,
    )
    parser.add_argument("--sleeve", required=True, help="sleeve name (e.g. S_FLOW_meta)")
    parser.add_argument("--config", type=Path, default=None, help="config.yaml override")
    parser.add_argument("--features", nargs="+", default=None, help="features override")
    parser.add_argument("--label-name", default=None, help="label_name override")
    parser.add_argument("--tickers", default=None, help="comma-sep tickers override")
    parser.add_argument("--asof-start", type=_parse_iso, default=None)
    parser.add_argument("--asof-end", type=_parse_iso, default=None)
    parser.add_argument("--features-root", type=Path, default=Path("data/_features"))
    parser.add_argument("--labels-root", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=None, help="ship-runs JSON path")
    parser.add_argument(
        "--strict", action="store_true", help="exit 1 iff ship_rule.passed == false"
    )
    parser.add_argument(
        "--mode",
        choices=("hard", "soft"),
        default="hard",
        help="hard (default) or soft (PR-N bring-up; loosens DSR + cost only)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    # §13.9 lock: unknown args are silently dropped, not an error
    # (preserves PR-M stub precedent).
    args, _ignored = parser.parse_known_args(argv)

    # --- §13.2 config bootstrap: argparse → derive --config → load yaml -----
    config_path = args.config or Path("src/optionsr/sleeves") / args.sleeve / "config.yaml"
    if not config_path.is_file():
        raise SystemExit(f"config.yaml not found: {config_path}")
    with config_path.open() as fh:
        cfg: dict[str, Any] = yaml.safe_load(fh) or {}

    signal_sleeve = cfg.get("signal_sleeve", args.sleeve)
    features = list(args.features) if args.features else list(cfg.get("features") or [])
    label_name = args.label_name or cfg.get("label_name")
    if not features:
        raise SystemExit("features must be provided via --features or config.yaml")
    if not label_name:
        raise SystemExit("label_name must be provided via --label-name or config.yaml")

    tickers_spec = args.tickers if args.tickers is not None else cfg.get("ticker_universe")
    tickers = _resolve_tickers(tickers_spec, signal_sleeve=signal_sleeve)

    asof_start = args.asof_start
    asof_end = args.asof_end
    if asof_start is None or asof_end is None:
        auto_start, auto_end = _autodetect_asof_window(
            features_root=args.features_root,
            signal_sleeve=signal_sleeve,
            features=features,
        )
        asof_start = asof_start or auto_start
        asof_end = asof_end or auto_end

    # --- §3 build order: PR-J → PR-K → PR-L ---------------------------------
    matrix = build_training_matrix(
        sleeve=signal_sleeve,
        features=features,
        label_name=label_name,
        tickers=tickers,
        asof_start=asof_start,
        asof_end=asof_end,
        features_root=args.features_root,
        labels_root=args.labels_root,
    )

    wf_cfg = cfg.get("walk_forward") or {}
    factory = _resolve_model_factory(args.sleeve)
    wf_report = walk_forward(
        matrix=matrix,
        model_factory=factory,
        n_groups=int(wf_cfg.get("n_groups", 6)),
        n_test_groups=int(wf_cfg.get("n_test_groups", 2)),
        embargo_pct=float(wf_cfg.get("embargo_pct", 0.01)),
    )

    cost_bps = float(cfg.get("cost_bps", 5.0))
    n_trials_cfg = cfg.get("n_trials")
    n_trials = int(n_trials_cfg) if n_trials_cfg is not None else None

    report = compute_ship_metrics(
        wf_report=wf_report,
        matrix=matrix,
        sleeve=args.sleeve,
        git_sha=_resolve_git_sha(),
        labels_root=args.labels_root,
        n_trials=n_trials,
        cost_bps=cost_bps,  # aggregator overrides to 0.0 if mode == "soft"
        mode=args.mode,
    )

    # --- Serialize (pydantic handles tz-aware datetimes) --------------------
    if args.out is None:
        raise SystemExit("--out is required (CI workflow always passes it)")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.loads(report.model_dump_json())
    args.out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

    # --- §9.2 strictness contract -------------------------------------------
    if args.strict and not report.ship_rule.passed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
