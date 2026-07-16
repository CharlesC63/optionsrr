#!/usr/bin/env python
"""D-1 namespace-collision scan + marker-exclusion re-derivation (operator job).

Operator decision D-1 (2026-07-15, ``optionsr_logs/build_2026_07_10/
P15_RUN2_TRIAGE.md`` option (ii), marker-exclusion re-derivation): lowercase
marker instruments (preferred ``p``, rights ``r``, sibling share classes) were
folded onto real common tickers by ``safe_ticker``'s ``.upper()`` and silently
interleaved by the ingest's ``keep='last'`` date-dedup. The ingest now drops
marker rows at source (``paths.is_equity_lake_ticker`` inside
``source.download_day_frame``); this driver enumerates every folded key the
collision ever touched and rebuilds ONLY those keys' by-ticker year files from
the raw day-file mirror.

Pass 1 (scan): stream every raw day file under ``massive/us_stocks_sip/
day_aggs_v1/`` in ``[start, end]``, parse VERBATIM tickers only, and build
``{folded_key: {verbatim variant: stats}}``. Affected keys = >= 2 variants
ever seen. The enumeration artifact is written to
``optionsr_logs/build_2026_07_10/D1_COLLISION_KEYS.json``.

Pass 2 (re-derive): for each affected key, rebuild its (ticker, year) files
from the raw day files through the SAME conversion path the ingest uses —
``source.download_day_frame`` (which applies the D-1 filter) +
``ingest.canonical_partition_frame`` + ``ingest.partition_parquet_bytes`` — so
schema/dtypes/dedup are byte-compatible with ``BARS_SCHEMA`` by construction.
Affected year files are OVERWRITTEN as an explicit logged versioned-derived
event (R3': re-derivation with a version note in the run log, never silent); a
year where only marker variants ever traded has its stale partition DELETED.
The affected lines of the ``_manifests/massive-stocks.sha256`` manifest are
updated read-modify-write (no per-line writer exists in ``ingest.py`` — only
the full-rehash ``write_manifest`` — so :func:`update_manifest_lines` edits
only the affected keys' lines and passes every other line through untouched).
Year ``_ingest_state`` done-markers are NOT touched (this is a re-derivation,
not an ingest).

Rails: S3Budget (R4) with CLI ceilings; every lake write is atomic
(write-then-read-back-verify); ``--dry-run`` does pass 1 + prints the
re-derive plan without any lake write (the local enumeration artifact is still
refreshed); resumable — a key/year whose freshly re-derived bytes already
match the lake object is skipped; every action is logged to stdout.

NOT executed by CI or tests. Operator run:

    PYTHONPATH=src python scripts/ingest/rederive_collision_keys.py --dry-run
    PYTHONPATH=src python scripts/ingest/rederive_collision_keys.py \
        --budget-requests 10000 --budget-gb 6
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.ingest.massive_bars import source as src
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import (
    canonical_partition_frame,
    partition_parquet_bytes,
)
from optionsr.ingest.massive_bars.paths import (
    BarPartition,
    is_equity_lake_ticker,
    manifest_relkey,
    parse_lake_uri,
    safe_ticker,
)
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_START = date(2016, 7, 5)
DEFAULT_END = date(2026, 7, 2)
DEFAULT_BUDGET_REQUESTS = 10_000
DEFAULT_BUDGET_GB = 4.0
DEFAULT_ARTIFACT = REPO_ROOT / "optionsr_logs" / "build_2026_07_10" / "D1_COLLISION_KEYS.json"
DEFAULT_RUN_LOG_DIR = REPO_ROOT / "optionsr_logs" / "build_2026_07_10"

#: R3' version note stamped into the run log — the re-derivation is never silent.
VERSION_NOTE = (
    "D-1 marker-exclusion re-derivation (R3' versioned-derived event): collision-key "
    "by-ticker year files rebuilt from the raw day-file mirror with the "
    "is_equity_lake_ticker ingest filter; operator decision D-1 2026-07-15, "
    "optionsr_logs/build_2026_07_10/P15_RUN2_TRIAGE.md."
)


def _log(msg: str) -> None:
    print(f"[d1-rederive] {msg}", flush=True)


class BudgetedS3Client:
    """Counting proxy: charges the budget BEFORE each S3 call it forwards.

    Local mirror of ``scripts/ingest/backfill_bars_budgeted.BudgetedS3Client``
    (cross-script imports are not importable under a bare
    ``python scripts/ingest/...`` invocation), extended with ``delete_object``
    for the marker-only-year partition removals.
    """

    def __init__(self, inner: Any, budget: S3Budget) -> None:
        self._inner = inner
        self._budget = budget

    def get_object(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        resp = self._inner.get_object(**kw)
        self._budget.charge(requests=0, nbytes=int(resp.get("ContentLength", 0) or 0))
        return resp

    def put_object(self, **kw: Any) -> Any:
        body = kw.get("Body", b"")
        self._budget.charge(
            requests=1, nbytes=len(body) if isinstance(body, bytes | bytearray) else 0
        )
        return self._inner.put_object(**kw)

    def delete_object(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        return self._inner.delete_object(**kw)

    def head_object(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        return self._inner.head_object(**kw)

    def list_objects_v2(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        return self._inner.list_objects_v2(**kw)

    def get_paginator(self, *a: Any, **kw: Any) -> Any:
        inner_paginator = self._inner.get_paginator(*a, **kw)
        budget = self._budget

        class _P:
            def paginate(self, **pkw: Any) -> Any:
                for page in inner_paginator.paginate(**pkw):
                    budget.charge(requests=1)
                    yield page

        return _P()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


# --- pass 1: scan ------------------------------------------------------------


def _line_verbatim_ticker(line: str) -> str:
    """The VERBATIM ticker of one raw day-file DATA line, '' for a header line.

    Structural header detection (second field must parse as a number) —
    mirrors the audit driver's ``_raw_line_verbatim``: a vintage headed
    ``Ticker,...``/``symbol,...`` can never inject its label as a ticker, and
    a real one-letter data ticker like ``T`` is never dropped. No case fold:
    the scan needs marker names (``CpK``) verbatim.
    """
    fields = line.split(",", 2)
    if len(fields) < 2:
        return ""
    try:
        float(fields[1])
    except ValueError:
        return ""  # non-numeric second field: a header (or malformed) line
    return fields[0].strip()


@dataclass
class VariantStat:
    """Per-verbatim-variant scan stats within one folded key."""

    first_day: str
    last_day: str
    n_days: int = 0
    years: dict[int, int] = field(default_factory=dict)  # year -> day count

    def record(self, day: date) -> None:
        iso = day.isoformat()
        self.first_day = min(self.first_day, iso)
        self.last_day = max(self.last_day, iso)
        self.n_days += 1
        self.years[day.year] = self.years.get(day.year, 0) + 1


def scan_day_file(body: bytes, day: date, stats: dict[str, dict[str, VariantStat]]) -> None:
    """Fold one raw day file's verbatim names into the per-key variant stats."""
    seen: set[str] = set()
    with gzip.open(io.BytesIO(body), mode="rt", encoding="utf-8") as fh:
        for line in fh:
            name = _line_verbatim_ticker(line)
            if not name or name in seen:
                continue
            seen.add(name)
            variants = stats.setdefault(safe_ticker(name), {})
            stat = variants.get(name)
            if stat is None:
                stat = variants[name] = VariantStat(
                    first_day=day.isoformat(), last_day=day.isoformat()
                )
            stat.record(day)


def _months_in_year(year: int, start: date, end: date) -> list[int]:
    lo = start.month if year == start.year else 1
    hi = end.month if year == end.year else 12
    return list(range(lo, hi + 1))


def _iter_day_keys(client: Any, bucket: str, prefix: str, start: date, end: date):
    """Yield (day, s3_key) for every in-window raw day file, ascending."""
    for year in range(start.year, end.year + 1):
        for month in _months_in_year(year, start, end):
            for key in src.list_day_keys(client, bucket, prefix, year, month):
                day = src.date_from_key(key)
                if start <= day <= end:
                    yield day, key


def scan_collision_keys(
    client: Any, bucket: str, prefix: str, start: date, end: date
) -> tuple[dict[str, dict[str, VariantStat]], int]:
    """Pass 1: stream every raw day file, verbatim tickers only. Returns (stats, n_files)."""
    stats: dict[str, dict[str, VariantStat]] = {}
    n_files = 0
    for day, key in _iter_day_keys(client, bucket, prefix, start, end):
        body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
        n_files += 1
        scan_day_file(body, day, stats)
        if n_files % 250 == 0:
            _log(f"scan: {n_files} day files through {day.isoformat()}")
    _log(f"scan complete: {n_files} day files, {len(stats)} folded keys")
    return stats, n_files


def affected_collision_keys(
    stats: dict[str, dict[str, VariantStat]],
) -> dict[str, dict[str, VariantStat]]:
    """Folded keys that ever saw >= 2 distinct verbatim variants, sorted."""
    return {key: stats[key] for key in sorted(stats) if len(stats[key]) >= 2}


def enumeration_artifact(
    affected: dict[str, dict[str, VariantStat]],
    *,
    start: date,
    end: date,
    n_day_files: int,
) -> dict[str, Any]:
    """The D1_COLLISION_KEYS.json payload: key -> sorted variants + per-variant stats."""
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "decision": "D-1 marker-exclusion re-derivation (P15_RUN2_TRIAGE.md, 2026-07-15)",
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "n_day_files_scanned": n_day_files,
        "n_affected_keys": len(affected),
        "keys": {
            key: {
                "variants": {
                    name: {
                        "first_day": stat.first_day,
                        "last_day": stat.last_day,
                        "n_days": stat.n_days,
                        "ingestible": is_equity_lake_ticker(name),
                    }
                    for name, stat in sorted(variants.items())
                }
            }
            for key, variants in sorted(affected.items())
        },
    }


# --- pass 2: plan + re-derive --------------------------------------------------

#: Plan actions. REBUILD = exactly one ingestible variant traded that year (the
#: partition is rebuilt equity-only). DELETE_IF_PRESENT = only marker variants
#: traded that year (any existing partition is pure marker substrate — remove).
#: SKIP_UNRESOLVABLE = >= 2 INGESTIBLE variants fold together that year (e.g. a
#: slash-mapping collision) — not repairable by marker exclusion; left for d2
#: to FAIL loudly, never knowingly rewritten.
REBUILD = "REBUILD"
DELETE_IF_PRESENT = "DELETE_IF_PRESENT"
SKIP_UNRESOLVABLE = "SKIP_UNRESOLVABLE"


@dataclass(frozen=True)
class PlanItem:
    """One (folded key, year) re-derivation target."""

    key: str
    year: int
    ingestible_variants: tuple[str, ...]
    marker_variants: tuple[str, ...]

    @property
    def action(self) -> str:
        if len(self.ingestible_variants) > 1:
            return SKIP_UNRESOLVABLE
        if self.ingestible_variants:
            return REBUILD
        return DELETE_IF_PRESENT

    def describe(self) -> str:
        return (
            f"{self.action}: {self.key}/{self.year}.parquet "
            f"(ingestible={list(self.ingestible_variants)}, "
            f"marker={list(self.marker_variants)})"
        )


def build_plan(affected: dict[str, dict[str, VariantStat]]) -> list[PlanItem]:
    """One PlanItem per (affected key, year any variant traded), deterministic order."""
    items: list[PlanItem] = []
    for key, variants in sorted(affected.items()):
        years = sorted({y for stat in variants.values() for y in stat.years})
        for year in years:
            ingestible = tuple(
                sorted(
                    name
                    for name, stat in variants.items()
                    if year in stat.years and is_equity_lake_ticker(name)
                )
            )
            marker = tuple(
                sorted(
                    name
                    for name, stat in variants.items()
                    if year in stat.years and not is_equity_lake_ticker(name)
                )
            )
            items.append(
                PlanItem(key=key, year=year, ingestible_variants=ingestible, marker_variants=marker)
            )
    return items


def collect_affected_rows(
    client: Any, bucket: str, prefix: str, start: date, end: date, keys: set[str]
) -> dict[str, dict[int, list[pd.DataFrame]]]:
    """Stream the raw day files once more, keeping only the affected keys' equity rows.

    Reads through :func:`source.download_day_frame` — the ingest's ONLY day-frame
    read path — so the D-1 marker filter, the float volume parse, and the
    date-from-key guard all apply exactly as they do on a normal ingest.
    """
    out: dict[str, dict[int, list[pd.DataFrame]]] = defaultdict(lambda: defaultdict(list))
    n_files = 0
    for day, key in _iter_day_keys(client, bucket, prefix, start, end):
        frame = src.download_day_frame(client, bucket, key)
        n_files += 1
        if frame.empty:
            continue
        folded = frame["ticker"].map(safe_ticker)
        hit = frame[folded.isin(keys)]
        if hit.empty:
            continue
        for fk, grp in hit.groupby(folded[hit.index], sort=False):
            out[str(fk)][day.year].append(grp)
        if n_files % 250 == 0:
            _log(f"collect: {n_files} day files through {day.isoformat()}")
    _log(f"collect complete: {n_files} day files, rows for {len(out)} affected key(s)")
    return out


# --- lake I/O (atomic: write-then-verify) --------------------------------------


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _lake_key(lake_uri: str, relkey: str) -> str:
    base = parse_lake_uri(lake_uri)[2].strip("/")
    return f"{base}/{relkey}" if base else relkey


def _lake_get(lake_uri: str, relkey: str, dest_client: Any) -> bytes | None:
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    key = _lake_key(lake_uri, relkey)
    if is_s3:
        try:
            resp = dest_client.get_object(Bucket=bucket, Key=key)
        except S3BudgetExceededError:
            raise
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404", "NotFound"):
                return None
            raise
        return bytes(resp["Body"].read())
    assert local_base is not None
    p = local_base / key
    return p.read_bytes() if p.is_file() else None


def _lake_put_verified(
    lake_uri: str,
    relkey: str,
    body: bytes,
    dest_client: Any,
    *,
    storage_class: str | None,
) -> None:
    """Atomic-by-verification write: PutObject then read back and byte-compare."""
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    key = _lake_key(lake_uri, relkey)
    if is_s3:
        if storage_class:
            src.put_lake_object(
                dest_client, bucket=bucket, key=key, body=body, storage_class=storage_class
            )
        else:
            dest_client.put_object(Bucket=bucket, Key=key, Body=body)
    else:
        assert local_base is not None
        path = local_base / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    fetched = _lake_get(lake_uri, relkey, dest_client)
    if fetched != body:
        raise RuntimeError(f"write verification failed at {relkey} — read-back != written bytes")


def _lake_delete_verified(lake_uri: str, relkey: str, dest_client: Any) -> None:
    """Delete a lake object and verify it is gone."""
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    key = _lake_key(lake_uri, relkey)
    if is_s3:
        dest_client.delete_object(Bucket=bucket, Key=key)
    else:
        assert local_base is not None
        (local_base / key).unlink(missing_ok=True)
    if _lake_get(lake_uri, relkey, dest_client) is not None:
        raise RuntimeError(f"delete verification failed at {relkey} — object still present")


# --- manifest read-modify-write -------------------------------------------------


def update_manifest_lines(text: str, updates: dict[str, str | None]) -> str:
    """Read-modify-write of the two-space sha256 manifest — only ``updates`` change.

    ``updates`` maps lake-relative key -> new 64-hex digest, or ``None`` to
    remove the line (a deleted partition). Every untouched line passes through
    byte-identical; the result stays sorted by relkey with a trailing newline
    (the LOCK-045 §4.4 canonical form ``build_manifest_bytes`` produces).
    """
    entries: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        digest, sep, rel = line.partition("  ")
        if not sep or not rel or len(digest) != 64:
            raise ValueError(f"malformed manifest line: {line!r}")
        entries[rel] = digest
    for rel, digest in updates.items():
        if digest is None:
            entries.pop(rel, None)
        else:
            entries[rel] = digest
    lines = [f"{digest}  {rel}" for rel, digest in sorted(entries.items())]
    return ("\n".join(lines) + "\n") if lines else ""


def apply_manifest_updates(lake_uri: str, dest_client: Any, updates: dict[str, str | None]) -> bool:
    """GET the manifest, splice the affected lines, PUT back (verified). True if written."""
    relkey = manifest_relkey()
    existing = _lake_get(lake_uri, relkey, dest_client)
    text = existing.decode("utf-8") if existing is not None else ""
    new_text = update_manifest_lines(text, updates)
    if new_text == text:
        _log(f"manifest unchanged ({len(updates)} affected line(s) already current)")
        return False
    # The manifest stays in the default (Standard) tier — it is the small
    # index, not by-ticker data (Path A does not apply; mirrors write_manifest).
    _lake_put_verified(lake_uri, relkey, new_text.encode(), dest_client, storage_class=None)
    _log(f"manifest updated: {len(updates)} affected line(s) spliced")
    return True


# --- re-derive -------------------------------------------------------------------


def rederive(
    plan: list[PlanItem],
    rows_by_key_year: dict[str, dict[int, list[pd.DataFrame]]],
    *,
    lake_uri: str,
    dest_client: Any,
    storage_class: str | None,
) -> tuple[dict[str, int], dict[str, str | None]]:
    """Execute the plan. Returns (summary counters, manifest line updates)."""
    summary = {
        "rebuilt": 0,
        "unchanged": 0,
        "deleted": 0,
        "delete_absent": 0,
        "skipped_unresolvable": 0,
    }
    manifest_updates: dict[str, str | None] = {}
    for item in plan:
        relkey = BarPartition(ticker=item.key, year=item.year).s3_key("")
        if item.action == SKIP_UNRESOLVABLE:
            summary["skipped_unresolvable"] += 1
            _log(
                f"ERROR {item.describe()} — >=2 INGESTIBLE variants fold together; not "
                "repairable by the D-1 marker exclusion, partition left untouched for d2 to FAIL"
            )
            continue
        if item.action == DELETE_IF_PRESENT:
            existing = _lake_get(lake_uri, relkey, dest_client)
            if existing is None:
                summary["delete_absent"] += 1
                _log(f"DELETE noop (absent): {relkey}")
                continue
            _lake_delete_verified(lake_uri, relkey, dest_client)
            manifest_updates[relkey] = None
            summary["deleted"] += 1
            _log(f"DELETED {relkey} — only marker variants traded in {item.year}")
            continue
        # REBUILD
        frames = rows_by_key_year.get(item.key, {}).get(item.year, [])
        if not frames:
            raise RuntimeError(
                f"pass-2 drift: plan expects equity rows for {item.key}/{item.year} "
                "but the collect pass found none — raw mirror changed between passes?"
            )
        rows = canonical_partition_frame(pd.concat(frames, ignore_index=True))
        new_bytes = partition_parquet_bytes(rows)
        digest = _sha256_hex(new_bytes)
        existing = _lake_get(lake_uri, relkey, dest_client)
        manifest_updates[relkey] = digest  # manifest is trued up even on a byte-match
        if existing == new_bytes:
            summary["unchanged"] += 1
            _log(f"SKIP unchanged (resume): {relkey} rows={len(rows)} sha256={digest[:12]}")
            continue
        _lake_put_verified(lake_uri, relkey, new_bytes, dest_client, storage_class=storage_class)
        summary["rebuilt"] += 1
        _log(
            f"REBUILT {relkey} rows={len(rows)} sha256={digest[:12]} "
            f"(was {'absent' if existing is None else _sha256_hex(existing)[:12]})"
        )
    return summary, manifest_updates


# --- entry point -------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START)
    ap.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END)
    ap.add_argument("--budget-requests", type=int, default=DEFAULT_BUDGET_REQUESTS)
    ap.add_argument("--budget-gb", type=float, default=DEFAULT_BUDGET_GB)
    ap.add_argument("--artifact", type=Path, default=DEFAULT_ARTIFACT)
    ap.add_argument(
        "--run-log",
        type=Path,
        default=None,
        help="R3' run-log JSON path (default: DEFAULT_RUN_LOG_DIR/D1_REDERIVE_RUNLOG_<date>.json)",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="pass 1 + plan print only; no lake write (the local artifact IS refreshed)",
    )
    args = ap.parse_args(argv)

    cfg = load_config()
    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 1024**3))
    source_client = BudgetedS3Client(
        src.make_source_s3_client(endpoint=cfg.source_endpoint), budget
    )
    _log(
        f"window {args.start}..{args.end} | source s3://{cfg.source_bucket}/"
        f"{cfg.day_aggs_prefix} | lake {cfg.lake_uri} | budget {budget.snapshot()}"
    )

    try:
        # ---- pass 1: scan ----------------------------------------------------
        stats, n_files = scan_collision_keys(
            source_client, cfg.source_bucket, cfg.day_aggs_prefix, args.start, args.end
        )
        affected = affected_collision_keys(stats)
        artifact = enumeration_artifact(
            affected, start=args.start, end=args.end, n_day_files=n_files
        )
        args.artifact.parent.mkdir(parents=True, exist_ok=True)
        args.artifact.write_text(json.dumps(artifact, indent=2) + "\n")
        _log(f"enumeration artifact: {len(affected)} affected key(s) -> {args.artifact}")

        plan = build_plan(affected)
        for item in plan:
            _log(f"plan {item.describe()}")
        if args.dry_run:
            _log(f"DRY RUN: {len(plan)} plan item(s), no lake write | budget {budget.snapshot()}")
            return 0

        # ---- pass 2: re-derive -------------------------------------------------
        dest_client = BudgetedS3Client(src.make_dest_s3_client(region_name=cfg.region), budget)
        rows_by_key_year = collect_affected_rows(
            source_client,
            cfg.source_bucket,
            cfg.day_aggs_prefix,
            args.start,
            args.end,
            set(affected),
        )
        summary, manifest_updates = rederive(
            plan,
            rows_by_key_year,
            lake_uri=cfg.lake_uri,
            dest_client=dest_client,
            storage_class=cfg.storage_class,
        )
        manifest_written = apply_manifest_updates(cfg.lake_uri, dest_client, manifest_updates)
    except S3BudgetExceededError as exc:
        _log(f"HALT (R4): {exc}")
        return 3

    run_log_path = args.run_log or (
        DEFAULT_RUN_LOG_DIR / f"D1_REDERIVE_RUNLOG_{date.today().isoformat()}.json"
    )
    run_log_path.parent.mkdir(parents=True, exist_ok=True)
    run_log_path.write_text(
        json.dumps(
            {
                "version_note": VERSION_NOTE,
                "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "window": {"start": args.start.isoformat(), "end": args.end.isoformat()},
                "n_day_files_scanned": n_files,
                "affected_keys": sorted(affected),
                "plan": [item.describe() for item in plan],
                "summary": summary,
                "manifest_lines_updated": sorted(manifest_updates),
                "manifest_written": manifest_written,
                "budget": budget.snapshot(),
            },
            indent=2,
        )
        + "\n"
    )
    _log(f"run log (R3' version note): {run_log_path}")
    _log(f"done: {summary} | budget {budget.snapshot()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
