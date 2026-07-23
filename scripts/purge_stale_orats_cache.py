"""Purge the stale SPY-warm ORATS lake cache (DF-1, §12A DATA FOUNDATION REBUILD).

The read-through local cache ``data/cache/orats_lake`` mirrors S3 partitions on
first read and NEVER refreshes them (``orats_lake`` short-circuits on
``cache_path.is_file()``). SESSION-16 left it holding vendor-EOD datasets — most
visibly ``hvs`` and ``dailies`` — materialised for **SPY only**, while those
datasets are absent from S3 entirely. That is the false-negative trap the DF-1
data-gate closes at campaign time; this script is its companion, removing the
stale partitions from disk so that when DF-3 lands the real ``hvs``/``dailies``
in S3 the loader cannot short-circuit onto the superseded local copy.

Staleness is decided by the SAME criterion as the gate: a cached dataset is
"stale" iff it is NOT materialised in S3 (probed cache-bypassed). A dataset that
IS in S3 (``iv_surface``/``strikes``/``underlying_features``) is a legitimate
mirror and is left alone. Pass ``--datasets`` to purge an explicit set and skip
the probe.

SAFE BY DEFAULT: dry-run (reports what it would remove). ``--apply`` performs the
deletion — operator-run, coordinated with DF-3, because for the S3-absent
datasets the local cache is the only copy on disk.
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

from optionsr.agents.research.data_gate import MaterializationProbe, probe_materialized

LOG = logging.getLogger("purge_stale_orats_cache")

DEFAULT_CACHE_DIR = Path("data/cache/orats_lake")
#: Tickers sampled per dataset when probing S3 for materialisation.
DEFAULT_PROBE_SAMPLE = 6
#: A reference window INSIDE every lake dataset's coverage (verified 2026-07-22:
#: iv_surface/strikes/underlying_features present, hvs/dailies absent). Anchored,
#: not today-relative, so a present-but-lagging dataset is never mis-flagged as
#: stale (which on --apply would delete a legitimate S3 mirror). Overridable.
DEFAULT_PROBE_START = date(2023, 1, 1)
DEFAULT_PROBE_END = date(2023, 12, 31)

#: Probe callable: (dataset, tickers) -> (materialised, reason).
ProbeFn = Callable[[str, tuple[str, ...]], MaterializationProbe]


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )


def discover_cached_datasets(cache_dir: Path) -> dict[str, list[Path]]:
    """Map ``dataset -> [per-ticker dataset dirs]`` under ``cache_dir/historical``.

    Layout is ``historical/{TICKER}/{dataset}/...``. Returns an empty map when the
    cache (or its ``historical`` root) is absent — a no-op, never an error.
    """
    root = cache_dir / "historical"
    out: dict[str, list[Path]] = {}
    if not root.is_dir():
        return out
    for ticker_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for ds_dir in sorted(p for p in ticker_dir.iterdir() if p.is_dir()):
            out.setdefault(ds_dir.name, []).append(ds_dir)
    return out


def _tickers_for(dataset_dirs: list[Path], sample: int) -> tuple[str, ...]:
    """A bounded ticker sample (the parent dir names) for the S3 probe."""
    return tuple(d.parent.name for d in dataset_dirs[:sample])


def select_stale(
    cached: dict[str, list[Path]],
    *,
    probe: ProbeFn,
    explicit: frozenset[str] | None,
    sample: int = DEFAULT_PROBE_SAMPLE,
) -> dict[str, tuple[str, list[Path]]]:
    """Return ``dataset -> (reason, dirs)`` for the stale (purge-eligible) datasets.

    With ``explicit`` set, those datasets (that are actually cached) are selected
    without probing. Otherwise each cached dataset is probed against S3 and
    selected only when **confirmed absent** — every probed ticker returned a clean
    empty frame with ZERO probe errors. This is deliberately fail-SAFE (NOT the
    gate's fail-CLOSED rule): the destructive purge must never delete a dataset's
    only local copy on a transient probe error, so an *unconfirmed* probe (any
    error) is left in place, never selected.
    """
    stale: dict[str, tuple[str, list[Path]]] = {}
    for dataset, dirs in sorted(cached.items()):
        if explicit is not None:
            if dataset in explicit:
                stale[dataset] = (f"{dataset}: explicitly selected via --datasets", dirs)
            continue
        result = probe(dataset, _tickers_for(dirs, sample))
        if result.confirmed_absent:
            stale[dataset] = (result.reason, dirs)
    return stale


def _dir_size_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def purge(stale: dict[str, tuple[str, list[Path]]], *, apply: bool) -> tuple[int, int]:
    """Report (and, when ``apply``, delete) the stale dataset dirs.

    Returns ``(n_dirs, total_bytes)``. Idempotent: a dir already gone is skipped.
    """
    total_dirs = 0
    total_bytes = 0
    for dataset, (reason, dirs) in stale.items():
        ds_bytes = sum(_dir_size_bytes(d) for d in dirs if d.is_dir())
        n = sum(1 for d in dirs if d.is_dir())
        total_dirs += n
        total_bytes += ds_bytes
        verb = "REMOVING" if apply else "would remove"
        LOG.info(
            "%s %s: %d ticker-partition dir(s), %.1f MiB — %s",
            verb,
            dataset,
            n,
            ds_bytes / (1024 * 1024),
            reason,
        )
        if apply:
            for d in dirs:
                if d.is_dir():
                    shutil.rmtree(d)
    return total_dirs, total_bytes


def _default_probe(window: tuple[date, date]) -> ProbeFn:
    """Build the real cache-bypassing S3 materialisation probe over ``window``."""
    from optionsr.agents.research.campaign_runner import _cache_bypassing_iv_loader

    def _probe(dataset: str, tickers: tuple[str, ...]) -> MaterializationProbe:
        return probe_materialized(
            dataset, tickers, loader=_cache_bypassing_iv_loader, window=window
        )

    return _probe


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="delete the stale dirs (default: dry-run report only)",
    )
    parser.add_argument(
        "--datasets",
        nargs="*",
        default=None,
        help="explicit dataset names to purge; skips the S3 probe",
    )
    parser.add_argument(
        "--probe-start",
        type=date.fromisoformat,
        default=DEFAULT_PROBE_START,
        help="S3 materialisation probe window start (ISO date)",
    )
    parser.add_argument(
        "--probe-end",
        type=date.fromisoformat,
        default=DEFAULT_PROBE_END,
        help="S3 materialisation probe window end (ISO date)",
    )
    parser.add_argument("--probe-sample", type=int, default=DEFAULT_PROBE_SAMPLE)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    configure_logging()
    args = parse_args(argv)
    cached = discover_cached_datasets(args.cache_dir)
    if not cached:
        LOG.info("no cached datasets under %s — nothing to purge", args.cache_dir)
        return 0
    LOG.info("cached datasets under %s: %s", args.cache_dir, ", ".join(sorted(cached)))
    explicit = frozenset(args.datasets) if args.datasets is not None else None
    probe = _default_probe((args.probe_start, args.probe_end)) if explicit is None else _no_probe
    stale = select_stale(cached, probe=probe, explicit=explicit, sample=args.probe_sample)
    if not stale:
        LOG.info("no stale (S3-absent) datasets found — cache is coherent with S3")
        return 0
    n_dirs, n_bytes = purge(stale, apply=args.apply)
    mode = "APPLIED" if args.apply else "DRY-RUN (no files deleted; pass --apply to purge)"
    LOG.info(
        "%s: %d stale dataset(s), %d ticker-partition dir(s), %.1f MiB",
        mode,
        len(stale),
        n_dirs,
        n_bytes / (1024 * 1024),
    )
    return 0


def _no_probe(_dataset: str, _tickers: tuple[str, ...]) -> MaterializationProbe:
    # Unreached: with --datasets, select_stale never probes. Present so the type
    # of `probe` is uniform.
    return MaterializationProbe(False, False, "explicit selection")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
