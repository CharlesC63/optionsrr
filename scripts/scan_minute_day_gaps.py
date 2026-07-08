"""PR-DATA-SCAN-001 — minute_aggs vs day_aggs rollup-gap scan.

Generalizes the SIVB 2023-03-10 defect class (Phase 3.5 synthesis line 32):
ticker-dates where minute bars exist in the vendor mirror but the daily
rollup row is silently absent. Emits a classified gap manifest (parquet),
a human summary (markdown), and a provenance record (JSON).

Substrate: the LOCK-045 am-002/am-003 vendor mirror
(``s3://{OPTIONSRR_RESEARCH_BUCKET}/massive/us_stocks_sip/...``). The Lead
prompt's ``optionsrr-massive-flatfiles`` bucket does not exist — corrected
per deviation note in PR-DATA-SCAN-001's PR body.

Usage (full mirror scan):

    PYTHONPATH=src ~/.local/bin/uv run --no-sync python \
        scripts/scan_minute_day_gaps.py

Prefixes accept ``s3://bucket/prefix`` or a local directory (used by the
test fixture). Allowlisted in tests/test_lake_access_allowlist.py.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

DEFAULT_MINUTE_PREFIX = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/massive/us_stocks_sip/minute_aggs_v1/"
DEFAULT_DAY_PREFIX = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/massive/us_stocks_sip/day_aggs_v1/"

_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\.csv\.gz$")
ADJACENCY_WINDOW = 5  # trading days each side

GAP_CLASSES = (
    "delisted_final_day",
    "halt_partial_day",
    "pre_ipo_leak",
    "isolated",
    "unknown",
)

_print_lock = threading.Lock()


def _log(msg: str) -> None:
    with _print_lock:
        print(f"[scan-001] {msg}", file=sys.stderr, flush=True)


@dataclass(frozen=True)
class _Source:
    """One enumerable substrate prefix — S3 or local directory."""

    is_s3: bool
    bucket: str
    prefix: str
    local_root: Path | None


def _parse_prefix(uri: str) -> _Source:
    if uri.startswith("s3://"):
        without = uri[len("s3://") :]
        bucket, _, prefix = without.partition("/")
        return _Source(True, bucket, prefix, None)
    return _Source(False, "", "", Path(uri))


def _enumerate_files(src: _Source, start: date, end: date, s3=None) -> dict[date, str]:
    """Map trading date -> object key / file path within [start, end]."""
    out: dict[date, str] = {}
    if src.is_s3:
        paginator = s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=src.bucket, Prefix=src.prefix):
            for obj in page.get("Contents", []):
                m = _DATE_RE.search(obj["Key"])
                if not m:
                    continue
                d = date.fromisoformat(m.group(1))
                if start <= d <= end:
                    out[d] = obj["Key"]
    else:
        for p in sorted(src.local_root.rglob("*.csv.gz")):
            m = _DATE_RE.search(p.name)
            if not m:
                continue
            d = date.fromisoformat(m.group(1))
            if start <= d <= end:
                out[d] = str(p)
    return out


def _read_frame(src: _Source, key: str, columns: list[str], s3=None) -> pd.DataFrame:
    if src.is_s3:
        # Retry transient network failures (shared-link congestion is expected
        # while ingest jobs run concurrently) — same 3x exponential policy as
        # scripts/ingest_massive_flatfiles.py.
        attempt = 0
        while True:
            try:
                body = s3.get_object(Bucket=src.bucket, Key=key)["Body"].read()
                break
            except Exception as exc:
                if attempt >= 3:
                    raise
                _log(f"{type(exc).__name__} reading {key} (attempt {attempt + 1}/3); retrying")
                time.sleep(2**attempt)
                attempt += 1
        raw = gzip.decompress(body)
        return pd.read_csv(io.BytesIO(raw), usecols=columns, keep_default_na=False, na_values=[])
    with gzip.open(key, "rb") as fh:
        return pd.read_csv(fh, usecols=columns, keep_default_na=False, na_values=[])


def _day_ticker_set(src: _Source, key: str, s3=None) -> set[str]:
    return set(_read_frame(src, key, ["ticker"], s3)["ticker"].astype(str))


def _window_presence(
    idx: int, dates: list[date], day_sets: dict[date, set[str]], ticker: str, direction: int
) -> tuple[bool, bool]:
    """(present_in_window, window_nonempty) over ADJACENCY_WINDOW trading days."""
    lo = idx + direction
    picks = []
    step = direction
    j = lo
    while 0 <= j < len(dates) and len(picks) < ADJACENCY_WINDOW:
        picks.append(dates[j])
        j += step
    if not picks:
        return False, False
    present = any(ticker in day_sets[d] for d in picks)
    return present, True


def _classify(prior: bool, forward: bool, prior_ok: bool, forward_ok: bool) -> str:
    if not (prior_ok and forward_ok):
        return "unknown"
    if prior and not forward:
        return "delisted_final_day"
    if prior and forward:
        return "halt_partial_day"
    if not prior and forward:
        return "pre_ipo_leak"
    return "isolated"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--minute-prefix", default=DEFAULT_MINUTE_PREFIX)
    ap.add_argument("--day-prefix", default=DEFAULT_DAY_PREFIX)
    ap.add_argument("--start-date", type=date.fromisoformat, default=date(2016, 7, 5))
    ap.add_argument("--end-date", type=date.fromisoformat, default=date(2026, 7, 4))
    ap.add_argument("--output-manifest", default="data/audits/minute_day_gap_manifest.parquet")
    ap.add_argument(
        "--output-summary", default="optionsr_logs/audits/phase3.5/minute_day_gap_summary.md"
    )
    ap.add_argument("--output-provenance", default="data/manifests/scan_minute_day_2026-07-06.json")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--profile", default="optionsrr")
    ap.add_argument("--region", default="us-east-1")
    args = ap.parse_args()

    started = time.monotonic()
    invoked_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    minute_src = _parse_prefix(args.minute_prefix)
    day_src = _parse_prefix(args.day_prefix)
    s3 = None
    if minute_src.is_s3 or day_src.is_s3:
        import boto3

        s3 = boto3.Session(profile_name=args.profile).client("s3", region_name=args.region)

    _log("enumerating substrate files…")
    minute_files = _enumerate_files(minute_src, args.start_date, args.end_date, s3)
    day_files = _enumerate_files(day_src, args.start_date, args.end_date, s3)
    _log(f"minute files: {len(minute_files)}; day files: {len(day_files)}")

    # Phase 1 — preload every day-agg ticker set (small files, concurrent).
    day_sets: dict[date, set[str]] = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(_day_ticker_set, day_src, key, s3): d for d, key in day_files.items()}
        for fut, d in futs.items():
            day_sets[d] = fut.result()
    _log(f"day ticker sets loaded: {len(day_sets)}")

    day_dates = sorted(day_sets)
    day_index = {d: i for i, d in enumerate(day_dates)}

    # Phase 2 — stream minute files; compute gap rows per date.
    records: list[dict] = []
    missing_day_dates: list[date] = []

    def _process_minute(d: date, key: str) -> tuple[date, list[dict]]:
        frame = _read_frame(minute_src, key, ["ticker", "window_start"], s3)
        frame["ticker"] = frame["ticker"].astype(str)
        minute_set = set(frame["ticker"])
        dset = day_sets.get(d)
        if dset is None:
            return d, [{"__missing_day_file__": True}]
        gaps = minute_set - dset
        rows: list[dict] = []
        if gaps:
            sub = frame[frame["ticker"].isin(gaps)]
            agg = sub.groupby("ticker")["window_start"].agg(["count", "min", "max"])
            for ticker, (cnt, ts_min, ts_max) in agg.iterrows():
                rows.append(
                    {
                        "ticker": ticker,
                        "date": d,
                        "minute_bar_count": int(cnt),
                        "first_minute_ts": pd.Timestamp(int(ts_min), unit="ns", tz="UTC"),
                        "last_minute_ts": pd.Timestamp(int(ts_max), unit="ns", tz="UTC"),
                    }
                )
        return d, rows

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(_process_minute, d, k): d for d, k in sorted(minute_files.items())}
        done = 0
        for fut in futs:
            d, rows = fut.result()
            done += 1
            if done % 250 == 0:
                _log(f"processed {done}/{len(minute_files)} minute files")
            if rows and rows[0].get("__missing_day_file__"):
                missing_day_dates.append(d)
                continue
            records.extend(rows)

    # Phase 3 — classify.
    for rec in records:
        d = rec["date"]
        idx = day_index.get(d)
        if idx is None:
            rec["prior_window_present"] = False
            rec["forward_window_present"] = False
            rec["gap_class"] = "unknown"
            continue
        prior, prior_ok = _window_presence(idx, day_dates, day_sets, rec["ticker"], -1)
        forward, forward_ok = _window_presence(idx, day_dates, day_sets, rec["ticker"], +1)
        rec["prior_window_present"] = prior
        rec["forward_window_present"] = forward
        rec["gap_class"] = _classify(prior, forward, prior_ok, forward_ok)

    records.sort(key=lambda r: (r["date"], r["ticker"]))
    manifest = pd.DataFrame.from_records(
        records,
        columns=[
            "ticker",
            "date",
            "minute_bar_count",
            "day_bar_present",
            "gap_class",
            "prior_window_present",
            "forward_window_present",
            "first_minute_ts",
            "last_minute_ts",
        ],
    )
    manifest["day_bar_present"] = False
    manifest["minute_bar_count"] = manifest["minute_bar_count"].astype("uint32")
    manifest["gap_class"] = manifest["gap_class"].astype("category")

    out_manifest = Path(args.output_manifest)
    out_manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.to_parquet(out_manifest, index=False)
    manifest_sha = hashlib.sha256(out_manifest.read_bytes()).hexdigest()

    class_counts = manifest["gap_class"].value_counts().to_dict()
    class_counts = {str(k): int(v) for k, v in class_counts.items()}
    for cls in GAP_CLASSES:
        class_counts.setdefault(cls, 0)

    # Summary markdown.
    top = (
        manifest.groupby("ticker")
        .agg(
            gaps=("date", "count"),
            classes=("gap_class", lambda s: ",".join(sorted(set(map(str, s))))),
        )
        .sort_values("gaps", ascending=False)
        .head(20)
    )
    sivb = manifest[(manifest["ticker"] == "SIVB") & (manifest["date"] == date(2023, 3, 10))]
    if len(sivb):
        row = sivb.iloc[0]
        sivb_text = (
            f"**DETECTED** — `SIVB 2023-03-10` present with `gap_class={row['gap_class']}`, "
            f"`minute_bar_count={row['minute_bar_count']}` "
            "(matches Phase 3.5 synthesis line 32 reference case)."
        )
    else:
        sivb_text = (
            "**NOT DETECTED** — SIVB 2023-03-10 absent from manifest; "
            "investigate before trusting this scan."
        )

    total = len(manifest)
    lines = [
        "# minute_aggs vs day_aggs rollup-gap scan — summary",
        "",
        f"**Scan id:** minute_day_gap_2026-07-06 · **invoked:** {invoked_at} · "
        "**invoker:** cursor-agent (PR-DATA-SCAN-001)",
        "",
        "## 1. Executive summary",
        "",
        f"- Total `(ticker, date)` gaps: **{total}**",
        f"- Date range covered: {min(day_dates)} → {max(day_dates)} "
        f"({len(day_dates)} trading days; {len(minute_files)} minute files scanned)",
        f"- Class histogram: {json.dumps(class_counts)}",
        f"- Dates with minute file but NO day file at all: "
        f"{[d.isoformat() for d in sorted(missing_day_dates)] or 'none'}",
        "",
        "## 2. Top offenders (by gap count)",
        "",
        "| ticker | gaps | classes |",
        "|---|---|---|",
    ]
    for ticker, r in top.iterrows():
        lines.append(f"| {ticker} | {int(r['gaps'])} | {r['classes']} |")
    lines += [
        "",
        "## 3. SIVB reference case",
        "",
        sivb_text,
        "",
        "## 4. Gap-class distribution",
        "",
        "| class | count | % |",
        "|---|---|---|",
    ]
    for cls in GAP_CLASSES:
        n = class_counts.get(cls, 0)
        pct = (100.0 * n / total) if total else 0.0
        lines.append(f"| {cls} | {n} | {pct:.1f}% |")
    lines += [
        "",
        "## 5. Recommended remediation per class",
        "",
        "- `delisted_final_day` → forward-fill guard in backtest engine (accept ticker exit)",
        "- `halt_partial_day` → treat as missing-day observation, do not synthesize",
        "- `pre_ipo_leak` → exclude ticker until first day_agg date",
        "- `isolated` → escalate to LOCK-047 (Data Validation Doctrine, pending)",
        "- `unknown` → escalate individually (includes scan-boundary dates with truncated windows)",
        "",
        "## 6. Provenance",
        "",
        f"- Manifest: `{args.output_manifest}` · SHA256 `{manifest_sha}`",
        f"- Run: {invoked_at} · invoker cursor-agent · "
        f"runtime {time.monotonic() - started:.1f}s",
        "- Upstream reference: Phase 3.5 synthesis line 32 "
        "(`optionsr_logs/audits/phase3.5/OptionsRR_DataAudit_Phase3.5_Report.md`)",
        "",
    ]
    out_summary = Path(args.output_summary)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_summary.write_text("\n".join(lines))
    summary_sha = hashlib.sha256(out_summary.read_bytes()).hexdigest()

    provenance = {
        "scan_id": "minute_day_gap_2026-07-06",
        "invoked_at": invoked_at,
        "invoker": "cursor-agent",
        "s3_minute_prefix": args.minute_prefix,
        "s3_day_prefix": args.day_prefix,
        "date_range": [args.start_date.isoformat(), args.end_date.isoformat()],
        "minute_files_scanned": len(minute_files),
        "day_files_scanned": len(day_files),
        "total_gaps": total,
        "gap_class_counts": class_counts,
        "manifest_sha256": manifest_sha,
        "summary_sha256": summary_sha,
        "runtime_seconds": round(time.monotonic() - started, 2),
    }
    out_prov = Path(args.output_provenance)
    out_prov.parent.mkdir(parents=True, exist_ok=True)
    out_prov.write_text(json.dumps(provenance, indent=2) + "\n")

    _log(
        f"DONE gaps={total} classes={class_counts} "
        f"runtime={provenance['runtime_seconds']}s manifest_sha={manifest_sha[:12]}…"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
