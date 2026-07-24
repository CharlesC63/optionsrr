"""scripts/research/sigma_trial_baseline.py — cross-trial Sharpe dispersion baseline.

sigma_trial context
-------------------
``sigma_trial`` — the cross-trial standard deviation of per-trial Sharpe
ratios — is the single number that decides programme viability
(CONSOLIDATED_PLAN_2026-07-16.md Phase D3, ratified under LOCK-048 am-002
A3.2): ~0.23 → viable at ~100-150 clustered trials on the 19y panel;
~0.5 → the DSR bar is unreachable and the operator must be told.

This script publishes the *baseline* estimate from the append-only research
activity ledger (``optionsr_logs/activity/research/*.jsonl``): it extracts
``research.gate_result`` events (one per adjudicated campaign, metrics
rounded to 4dp at emission — see ``src/optionsr/agents/research/loop.py``),
de-duplicates them, and prints n / mean / std(ddof=1) / min / max for
``net_sharpe`` and, where present, ``oos_net_sharpe``.

UNITS WARNING (R9(a), LOCK-035 amendment 002 D1/D3)
---------------------------------------------------
``net_sharpe`` / ``oos_net_sharpe`` are sqrt(events/yr)-ANNUALIZED (LOCK-027
section 3; ``src/optionsr/lib/afml/gates.py:266-274``
``_annualized_sharpe``) and are rounded to 4dp at emission.
``src/optionsr/lib/afml/dsr.deflated_sharpe`` works in PER-EVENT Sharpe units,
so the ``sigma_trial`` printed here MUST NOT be fed to
``deflated_sharpe(trial_sharpes=...)``: doing so inflates the selection-bias
hurdle by ~sqrt(events/yr) (8.5-15.9x) and drives the DSR to ~0 for every
candidate. The correct per-event source for that wiring is the campaign
artifact's ``per_trial.<leg>.sharpe_per_event``
(``src/optionsr/agents/research/campaign_runner.py:121-141``), NOT this ledger
column. ``dsr.assert_trial_sharpe_units`` enforces this at the call site.

De-duplication rule (deterministic, disclosed in output)
--------------------------------------------------------
Files are read in sorted-filename order, lines in file order (the ledger is
append-only, so this is chronological). The FIRST ``research.gate_result``
event per ``correlation_id`` is kept; later events with the same
``correlation_id`` are dropped and listed.

Separately, ``research.trial_logged`` events whose ``n`` (trial-manifest
counter) is claimed by more than one ``correlation_id`` are DISCLOSED as
ambiguous trial numbering — they are not gate_result duplicates and no
metric row is dropped for them.

Re-runnable each cycle-batch (plan D3). Stdlib only; no third-party deps.

Usage
-----
    PYTHONPATH=src .venv/bin/python scripts/research/sigma_trial_baseline.py \
        --ledger-dir optionsr_logs/activity/research
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_LEDGER_DIR = _REPO_ROOT / "optionsr_logs" / "activity" / "research"

GATE_EVENT = "research.gate_result"
TRIAL_EVENT = "research.trial_logged"


def load_events(ledger_dir: Path) -> tuple[list[dict[str, Any]], int]:
    """Read all *.jsonl files in *ledger_dir* (sorted by name, lines in order).

    Returns ``(records, files_scanned)``. Lines that fail to parse are
    skipped — the ledger is best-effort append-only and one real 2026-06-09
    line carries a bare ``NaN`` token (which ``json.loads`` tolerates); any
    other malformed line must not crash a baseline read.
    """
    records: list[dict[str, Any]] = []
    files = sorted(ledger_dir.glob("*.jsonl"))
    for path in files:
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(obj, dict):
                records.append(obj)
    return records, len(files)


def dedup_gate_results(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Keep the FIRST gate_result per correlation_id; return (kept, dropped_cids)."""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    dropped: list[str] = []
    for rec in records:
        if rec.get("event") != GATE_EVENT:
            continue
        cid = str(rec.get("correlation_id", "<missing>"))
        if cid in seen:
            dropped.append(cid)
            continue
        seen.add(cid)
        kept.append(rec)
    return kept, dropped


def trial_number_collisions(records: list[dict[str, Any]]) -> dict[int, list[str]]:
    """Trial-manifest numbers claimed by >1 correlation_id in trial_logged events."""
    claims: dict[int, list[str]] = {}
    for rec in records:
        if rec.get("event") != TRIAL_EVENT:
            continue
        n = rec.get("n")
        if not isinstance(n, int):
            continue
        claims.setdefault(n, []).append(str(rec.get("correlation_id", "<missing>")))
    return {n: cids for n, cids in sorted(claims.items()) if len(set(cids)) > 1}


def metric_values(events: list[dict[str, Any]], key: str) -> tuple[list[float], int]:
    """Finite float values of *key* across events; also count non-finite skips."""
    values: list[float] = []
    skipped = 0
    for rec in events:
        v = rec.get(key)
        if isinstance(v, int | float) and not isinstance(v, bool):
            if math.isfinite(v):
                values.append(float(v))
            else:
                skipped += 1
    return values, skipped


def format_stats_block(name: str, values: list[float], skipped: int, total: int) -> str:
    lines = [f"metric: {name} (present+finite on {len(values)}/{total} events"]
    lines[0] += f", non-finite skipped: {skipped})" if skipped else ")"
    lines.append(f"  n:                         {len(values)}")
    if not values:
        lines.append("  mean/std/min/max:          n/a (no values)")
        return "\n".join(lines)
    lines.append(f"  mean:                      {statistics.fmean(values):.4f}")
    if len(values) >= 2:
        lines.append(f"  std(ddof=1) [sigma_trial]: {statistics.stdev(values):.4f}")
    else:
        lines.append("  std(ddof=1) [sigma_trial]: n/a (n<2)")
    lines.append(f"  min:                       {min(values):.4f}")
    lines.append(f"  max:                       {max(values):.4f}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--ledger-dir",
        type=Path,
        default=_DEFAULT_LEDGER_DIR,
        help=f"activity ledger directory of *.jsonl files (default: {_DEFAULT_LEDGER_DIR})",
    )
    args = parser.parse_args(argv)

    ledger_dir: Path = args.ledger_dir
    if not ledger_dir.is_dir():
        print(f"ERROR: ledger dir not found: {ledger_dir}", file=sys.stderr)
        return 2

    records, files_scanned = load_events(ledger_dir)
    kept, dropped = dedup_gate_results(records)
    collisions = trial_number_collisions(records)

    print("sigma_trial baseline — cross-trial Sharpe dispersion from the activity ledger")
    print(f"ledger_dir: {ledger_dir}")
    print(f"files_scanned: {files_scanned}")
    print(f"gate_result_events_raw: {len(kept) + len(dropped)}")
    print(f"gate_result_events_after_dedup: {len(kept)}")
    print("dedup_rule: keep-first per correlation_id (files sorted by name, lines in file order)")
    print(f"duplicates_dropped: {dropped if dropped else 'none'}")
    if collisions:
        for n, cids in collisions.items():
            print(
                f"trial_logged n-collision (ambiguous trial number, disclosed only): "
                f"n={n} claimed by {', '.join(cids)}"
            )
    else:
        print("trial_logged n-collisions: none")
    print()
    print(
        "UNITS (R9(a)): net_sharpe / oos_net_sharpe are sqrt(events/yr)-ANNUALIZED "
        "(LOCK-027 section 3) and 4dp-rounded. NOT feedable to "
        "deflated_sharpe(trial_sharpes=...), which consumes PER-EVENT Sharpes "
        "(campaign artifact per_trial.<leg>.sharpe_per_event)."
    )
    print(format_stats_block("net_sharpe", *metric_values(kept, "net_sharpe"), len(kept)))
    print()
    print(format_stats_block("oos_net_sharpe", *metric_values(kept, "oos_net_sharpe"), len(kept)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
