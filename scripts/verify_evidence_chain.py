"""scripts/verify_evidence_chain.py — Loud evidence-chain verifier (AUDIT-DURABILITY).

Audits the durable evidence chain for the OptionsRR research loop.  Designed to
be run by the operator or CI after every session; findings are printed to stdout
and the script exits non-zero on any divergence.  It **never writes anything**.

Checks
------

(a) **Trial-manifest N vs activity-ledger count.**
    Reads every ``research.trial_logged`` event across
    ``optionsr_logs/activity/research/*.jsonl`` and compares their ``n`` values
    against the current manifest ``n``.  Flags:
    - manifest ``n`` > count of distinct trial-logged events (lost increments).
    - duplicate-N events: two or more events with the same ``n`` value — the
      S2-V6 working-tree-revert signature.

(b) **Prereg-commit reachability.**
    For every ``research.prereg_committed`` event, checks that at least one
    commit touching the ``prereg_path`` is reachable from
    ``refs/heads/research-evidence`` or ``main`` (local refs first, then
    ``origin/`` remote-tracking variants; no network fetch).  If a ref is
    absent, the finding says so rather than crashing.

(c) **Cemetery row count vs buried-event sum.**
    Loads ``data/cemetery.parquet`` and counts its rows.  Sums the ``buried``
    field across all ``research.cemetery_write`` events in the ledger.  Since
    pre-ledger rows (written before the activity log existed) will not have
    corresponding events, the check flags a divergence only when the event sum
    *exceeds* the parquet row count (impossible if accounting is correct) or
    when no cemetery file exists but cemetery_write events claim buried > 0.

Usage
-----
    # Point at the main checkout (canonical usage):
    python scripts/verify_evidence_chain.py --repo-root /path/to/optionsrr

    # Default (uses the repo containing this script):
    python scripts/verify_evidence_chain.py

Exit codes
----------
    0 — all checks clean (or findings are info-level only).
    1 — one or more divergences found.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_jsonl_tolerant(path: Path) -> list[dict[str, Any]]:
    """Read a JSONL file, skipping lines that fail to parse (e.g. bare NaN).

    The 2026-06-09 gate_result line in the real ledger contains a bare ``NaN``
    token which strict JSON parsers reject.  Python's ``json.loads`` tolerates
    it by default; we just guard against any other per-line failure too.
    """
    records: list[dict[str, Any]] = []
    if not path.is_file():
        return records
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                records.append(obj)
        except (json.JSONDecodeError, ValueError):
            # Tolerate malformed lines — don't crash the verifier.
            pass
    return records


def _all_research_records(activity_dir: Path) -> list[dict[str, Any]]:
    """Return all records from optionsr_logs/activity/research/*.jsonl."""
    research_dir = activity_dir / "research"
    if not research_dir.is_dir():
        return []
    records: list[dict[str, Any]] = []
    for p in sorted(research_dir.glob("*.jsonl")):
        records.extend(_load_jsonl_tolerant(p))
    return records


def _git_commit_reachable_from_ref(
    repo_root: Path,
    commit: str,
    ref: str,
) -> bool | None:
    """Return True if *commit* is reachable from *ref* (merge-base --is-ancestor).

    Returns ``None`` if git is unavailable, the ref does not exist, or the
    check otherwise fails (caller treats ``None`` as "unknown").
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "merge-base", "--is-ancestor", commit, ref],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return None


def _ref_exists(repo_root: Path, ref: str) -> bool:
    """Return True if *ref* resolves in the local git repo (no network)."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--verify", ref],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _commits_touching_path(repo_root: Path, ref: str, file_path: str) -> bool:
    """Return True if any commit reachable from *ref* touches *file_path*."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "log", "--oneline", ref, "--", file_path],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return bool(result.returncode == 0 and result.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        return False


# ---------------------------------------------------------------------------
# Check (a): manifest N vs trial_logged events
# ---------------------------------------------------------------------------


def check_trial_manifest(
    repo_root: Path,
    records: list[dict[str, Any]],
    findings: list[str],
) -> None:
    """Compare manifest n against research.trial_logged events."""
    manifest_path = repo_root / "optionsr_logs" / "trial_manifest.json"

    # Load manifest.
    manifest_n: int | None = None
    if manifest_path.is_file():
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("n"), int):
                manifest_n = int(data["n"])
        except (json.JSONDecodeError, ValueError):
            findings.append(f"FINDING[a]: cannot parse trial manifest at {manifest_path}")
    else:
        # Info-level only: a missing manifest on a fresh repo is not a divergence
        # and must not flip the exit code (the docstring promises exit 0 here).
        print(f"INFO[a]: trial manifest not found at {manifest_path} (expected if fresh repo)")

    # Collect trial_logged events.
    trial_events = [r for r in records if r.get("event") == "research.trial_logged"]
    n_values: list[int] = []
    for ev in trial_events:
        n = ev.get("n")
        if isinstance(n, int):
            n_values.append(n)
        elif isinstance(n, float) and not isinstance(n, bool):
            n_values.append(int(n))

    # Duplicate-N detection (S2-V6 signature).
    from collections import Counter

    counts = Counter(n_values)
    duplicates = {n: c for n, c in counts.items() if c > 1}
    if duplicates:
        for n_val, cnt in sorted(duplicates.items()):
            findings.append(
                f"FINDING[a]: duplicate trial_logged events for n={n_val} "
                f"(count={cnt}) — S2-V6 working-tree-revert signature detected"
            )

    unique_ns = sorted(set(n_values))
    event_count = len(unique_ns)

    if manifest_n is not None:
        if manifest_n > event_count:
            findings.append(
                f"FINDING[a]: manifest n={manifest_n} > unique trial_logged event count={event_count} "
                f"— {manifest_n - event_count} increment(s) missing from ledger (lost trial)"
            )
        elif manifest_n < event_count:
            findings.append(
                f"FINDING[a]: manifest n={manifest_n} < unique trial_logged event count={event_count} "
                f"— ledger has more trials than manifest claims (manifest may be stale)"
            )
        else:
            print(
                f"OK[a]: manifest n={manifest_n} matches unique trial_logged event count={event_count}"
            )
    else:
        if n_values:
            findings.append(
                f"FINDING[a]: {len(trial_events)} trial_logged events found but no manifest to compare"
            )


# ---------------------------------------------------------------------------
# Check (b): prereg-commit reachability
# ---------------------------------------------------------------------------


def check_prereg_reachability(
    repo_root: Path,
    records: list[dict[str, Any]],
    findings: list[str],
) -> None:
    """For each prereg_committed event, verify a commit touching it is reachable."""
    prereg_events = [r for r in records if r.get("event") == "research.prereg_committed"]
    if not prereg_events:
        print("OK[b]: no prereg_committed events found (nothing to check)")
        return

    # Candidate refs to check (local first, then remote-tracking).
    candidate_refs = [
        "refs/heads/research-evidence",
        "origin/research-evidence",
        "refs/heads/main",
        "origin/main",
        "main",
    ]

    for ev in prereg_events:
        prereg_path_raw = ev.get("prereg_path", "")
        if not prereg_path_raw:
            findings.append(
                f"FINDING[b]: prereg_committed event missing prereg_path field "
                f"(cid={ev.get('correlation_id', '?')})"
            )
            continue

        prereg_path = Path(str(prereg_path_raw))
        # Make path relative to repo root for git log lookup.
        try:
            rel_path = str(prereg_path.relative_to(repo_root))
        except ValueError:
            # Path not under repo_root; use basename as best effort.
            rel_path = prereg_path.name

        cid = ev.get("correlation_id", "?")
        found_in: list[str] = []
        absent_refs: list[str] = []

        for ref in candidate_refs:
            if not _ref_exists(repo_root, ref):
                absent_refs.append(ref)
                continue
            if _commits_touching_path(repo_root, ref, rel_path):
                found_in.append(ref)
                break  # one is sufficient

        if found_in:
            print(f"OK[b]: prereg {rel_path!r} (cid={cid}) reachable from {found_in[0]!r}")
        else:
            absent_note = ""
            if absent_refs:
                absent_note = f" (refs absent locally: {', '.join(absent_refs[:3])})"
            findings.append(
                f"FINDING[b]: no commit touching {rel_path!r} reachable from any checked ref"
                f"{absent_note} (cid={cid})"
            )


# ---------------------------------------------------------------------------
# Check (c): cemetery row count vs buried events
# ---------------------------------------------------------------------------


def check_cemetery(
    repo_root: Path,
    records: list[dict[str, Any]],
    findings: list[str],
) -> None:
    """Compare cemetery.parquet row count against sum of cemetery_write buried fields."""
    cemetery_path = repo_root / "data" / "cemetery.parquet"
    cemetery_write_events = [r for r in records if r.get("event") == "research.cemetery_write"]
    event_buried_sum = sum(
        int(r["buried"]) for r in cemetery_write_events if isinstance(r.get("buried"), int | float)
    )

    parquet_rows: int | None = None
    if cemetery_path.is_file():
        try:
            import pandas as pd  # type: ignore[import-untyped]

            df = pd.read_parquet(cemetery_path)
            parquet_rows = len(df)
        except Exception as exc:
            findings.append(f"FINDING[c]: cannot read cemetery.parquet: {exc}")
    else:
        if event_buried_sum > 0:
            findings.append(
                f"FINDING[c]: cemetery.parquet not found at {cemetery_path} "
                f"but cemetery_write events claim buried={event_buried_sum}"
            )
        else:
            print(
                f"INFO[c]: cemetery.parquet not found at {cemetery_path} and no cemetery_write events"
            )
        return

    if parquet_rows is not None:
        if event_buried_sum > parquet_rows:
            findings.append(
                f"FINDING[c]: cemetery_write events claim total buried={event_buried_sum} "
                f"> parquet row count={parquet_rows} — accounting error"
            )
        elif parquet_rows > event_buried_sum:
            pre_ledger = parquet_rows - event_buried_sum
            print(
                f"INFO[c]: parquet rows={parquet_rows}, ledger-attributed buried={event_buried_sum} "
                f"({pre_ledger} pre-ledger rows have no cemetery_write event — expected for "
                f"rows written before the activity log existed)"
            )
        else:
            print(
                f"OK[c]: cemetery parquet rows={parquet_rows} matches ledger buried sum={event_buried_sum}"
            )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Verify the OptionsRR research evidence chain (AUDIT-DURABILITY). "
            "Prints per-finding report to stdout; exits non-zero on any divergence."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help=(
            "Path to the repository root to inspect. "
            "Defaults to the repository containing this script."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run all evidence-chain checks; return 0 on clean, 1 on any divergence."""
    args = _parse_args(argv)

    # Resolve repo root.
    if args.repo_root is not None:
        repo_root = Path(args.repo_root).resolve()
    else:
        repo_root = Path(__file__).resolve().parents[1]

    print(f"verify_evidence_chain: repo_root={repo_root}")

    activity_dir = repo_root / "optionsr_logs" / "activity"
    if not activity_dir.is_dir():
        print(
            f"INFO: activity directory not found at {activity_dir} — " f"no ledger records to check"
        )
        records: list[dict[str, Any]] = []
    else:
        records = _all_research_records(activity_dir)
        print(f"verify_evidence_chain: loaded {len(records)} research activity records")

    findings: list[str] = []

    print("\n--- Check (a): trial manifest N vs trial_logged events ---")
    check_trial_manifest(repo_root, records, findings)

    print("\n--- Check (b): prereg-commit reachability ---")
    check_prereg_reachability(repo_root, records, findings)

    print("\n--- Check (c): cemetery row count vs buried events ---")
    check_cemetery(repo_root, records, findings)

    print()
    if findings:
        print(f"verify_evidence_chain: {len(findings)} finding(s):")
        for f in findings:
            print(f"  {f}")
        return 1
    else:
        print("verify_evidence_chain: all checks clean")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
