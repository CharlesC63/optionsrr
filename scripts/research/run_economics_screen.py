#!/usr/bin/env python3
"""Driver for the B2 economics screen (report-only; charges no trials).

Resolves the discovery window from the coverage registry with ``env={}``
EXPLICITLY (ambient ``RESEARCH_*`` window overrides would otherwise silently
re-window the survey — precedent tests/agents/research/test_windows.py:219),
enumerates the universe from the LOCAL strikes mirror, derives the monthly
entry grid, runs the screen, and writes the three report files. See the module
docstring of ``src/optionsr/research_screens/economics_screen.py`` for the
full report-only / zero-charge / no-gate-import contract (this driver is bound
by the same rail test).

Disclosure: ONE ``log_activity`` call per run (event
``research.economics_screen_run``), logged at run START so even a crashed run
is disclosed. ``--no-disclose`` suppresses it (pilot runs from a worktree).

Worktree guard: a DISCLOSED run must execute from the main checkout — the
activity ledger resolves under the repo the script runs from, and a run from
``.claude/worktrees/**`` would strand the disclosure in a throwaway tree (the
activity-root trap). The guard refuses disclosed runs from a worktree path;
``--no-disclose`` runs (pilots) are exempt because they write no ledger line.
"""

from __future__ import annotations

import argparse
import datetime as dt
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from optionsr.agents.research.data_coverage import windows_fully_covered  # noqa: E402
from optionsr.agents.research.windows import resolve_windows  # noqa: E402
from optionsr.lib.activity_log import log_activity  # noqa: E402
from optionsr.research_screens.economics_screen import (  # noqa: E402
    STRUCTURES,
    discover_universe,
    monthly_entry_grid,
    run_economics_screen,
)

DEFAULT_OUTPUT_DIRNAME = "ECON_SCREEN_2026-07-31"


def _weekday_count(start: dt.date, end: dt.date) -> int:
    n = 0
    d = start
    while d <= end:
        if d.weekday() < 5:
            n += 1
        d += dt.timedelta(days=1)
    return n


def _truncated_day_disclosure(repo_root: Path, window: tuple[dt.date, dt.date]) -> dict[str, Any]:
    """Truncated-zip mirror days inside the window, from the operator sidecar
    disclosure ``config/truncated_strike_days.txt`` (holiday-naive weekday
    denominator — the cemetery convention). This is DISTINCT from the
    registry-driven ``windows_fully_covered`` blind-day count: the discovery
    -window truncated days are disclosed in that file but are not registered
    as ``gaps:`` entries, so the registry report can show 0 while this shows
    the sidecar truth. Both are reported."""
    path = repo_root / "config" / "truncated_strike_days.txt"
    days: list[str] = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                d = dt.date.fromisoformat(line)
            except ValueError:
                continue
            if window[0] <= d <= window[1]:
                days.append(d.isoformat())
    return {
        "source": "config/truncated_strike_days.txt",
        "n_truncated_days_in_discovery": len(days),
        "truncated_days_in_discovery": days,
        "discovery_weekday_population": _weekday_count(window[0], window[1]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--tickers-sample",
        type=int,
        default=0,
        help="Price a random sample of N tickers (0 = the full mirror universe).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20260731,
        help="RNG seed for --tickers-sample (stated in every output).",
    )
    parser.add_argument(
        "--structures",
        default=",".join(STRUCTURES),
        help=f"Comma-separated structure subset (default: all 7 = {','.join(STRUCTURES)}).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help=f"Output directory (default: optionsr_logs/reports/{DEFAULT_OUTPUT_DIRNAME}).",
    )
    parser.add_argument(
        "--no-disclose",
        action="store_true",
        help="Suppress the log_activity disclosure (pilot runs only).",
    )
    parser.add_argument(
        "--entry-grid",
        choices=["monthly"],
        default="monthly",
        help="Entry-grid mode (v1 supports monthly only).",
    )
    parser.add_argument(
        "--lake-root",
        type=Path,
        default=REPO_ROOT / "data" / "cache" / "orats_lake" / "historical",
        help="Local ORATS strikes mirror root (the historical/ directory).",
    )
    parser.add_argument(
        "--bars-root",
        type=Path,
        default=REPO_ROOT / "data" / "cache" / "massive_bars" / "massive-stocks" / "by-ticker",
        help="Local Massive daily-bars by-ticker mirror root.",
    )
    parser.add_argument(
        "--calendar-ticker",
        default="SPY",
        help="Trading-calendar proxy ticker for the monthly grid.",
    )
    parser.add_argument(
        "--shard-size",
        type=int,
        default=1024,
        help="Tickers per in-memory shard (bounds the chain cache).",
    )
    args = parser.parse_args(argv)

    # Worktree guard (activity-root trap): a DISCLOSED run must come from the
    # main checkout. --no-disclose pilots are exempt (no ledger write).
    here = str(Path.cwd().resolve()) + "|" + str(REPO_ROOT)
    if not args.no_disclose and ".claude/worktrees" in here:
        print(
            "REFUSING: disclosed economics-screen runs must execute from the "
            "main checkout, not a .claude/worktrees path (the activity ledger "
            "would land in a throwaway tree). Re-run from the main checkout, "
            "or pass --no-disclose for a pilot.",
            file=sys.stderr,
        )
        return 2

    if not args.lake_root.is_dir():
        print(f"lake root not found: {args.lake_root}", file=sys.stderr)
        return 2
    if not args.bars_root.is_dir():
        print(f"bars root not found: {args.bars_root}", file=sys.stderr)
        return 2

    # env={} EXPLICITLY: ambient RESEARCH_* window vars must not silently
    # override the survey window (tests/agents/research/test_windows.py:219).
    registry = REPO_ROOT / "config" / "data_coverage.yaml"
    windows = resolve_windows(registry, env={})
    windows_dict = windows.as_dict()

    coverage_report = windows_fully_covered(
        "strikes", ["*"], windows.discovery, windows.oos, registry_path=registry
    )
    coverage = {
        "registry_report": {
            "covered": coverage_report.covered,
            "status": coverage_report.status,
            "blind_trading_days": dict(coverage_report.blind_trading_days),
            "gaps": [dict(g) for g in coverage_report.gaps],
        },
        "truncated_day_disclosure": _truncated_day_disclosure(REPO_ROOT, windows.discovery),
    }

    universe = discover_universe(args.lake_root)
    if not universe:
        print(f"no tickers with a strikes mirror under {args.lake_root}", file=sys.stderr)
        return 2
    universe_n = len(universe)
    sample_seed: int | None = None
    tickers = universe
    if args.tickers_sample and args.tickers_sample < universe_n:
        sample_seed = args.seed
        tickers = sorted(random.Random(sample_seed).sample(universe, args.tickers_sample))

    entry_dates, empty_months = monthly_entry_grid(
        args.lake_root, args.calendar_ticker, windows.discovery
    )
    if not entry_dates:
        print("monthly grid derivation produced no entry dates", file=sys.stderr)
        return 2

    structures = tuple(s.strip() for s in args.structures.split(",") if s.strip())
    output_dir = (
        args.output_dir
        if args.output_dir is not None
        else REPO_ROOT / "optionsr_logs" / "reports" / DEFAULT_OUTPUT_DIRNAME
    )
    run_id = f"ECONSCR-{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}"

    print(f"[econ] run_id={run_id}")
    print(f"[econ] windows={windows_dict}")
    print(
        f"[econ] universe={universe_n} priced={len(tickers)} "
        f"(sample_seed={sample_seed}) entry_dates={len(entry_dates)} "
        f"empty_months={empty_months} structures={list(structures)}"
    )

    if not args.no_disclose:
        log_activity(
            "research.economics_screen_run",
            domain="research",
            env="research",
            actor="economics_screen",
            correlation_id=run_id,
            windows=windows_dict,
            universe_n=universe_n,
            entry_dates_n=len(entry_dates),
            structures=list(structures),
            output_dir=str(output_dir),
        )

    result = run_economics_screen(
        lake_root=args.lake_root,
        bars_root=args.bars_root,
        windows_dict=windows_dict,
        tickers=tickers,
        entry_dates=entry_dates,
        output_dir=output_dir,
        structures=structures,
        run_id=run_id,
        universe_n=universe_n,
        sample_seed=sample_seed,
        calendar_ticker=args.calendar_ticker,
        coverage=coverage,
        shard_size=args.shard_size,
        progress=print,
    )
    print(f"[econ] events={len(result.events)} cells={len(result.cells)} -> {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
