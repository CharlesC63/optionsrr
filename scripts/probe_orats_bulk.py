#!/usr/bin/env python3
"""Read-only survey harness for the ORATS historical strikes bulk.

This script intentionally does not implement production ingest behavior. It scans
local zip files, records empirical schema/data-quality observations, and writes
operator-facing probe artifacts for later doctrine decisions.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import multiprocessing as mp
import re
import statistics
import sys
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from random import Random
from typing import Any, TypedDict

PROBE_DATE = "2026-06-29"
OUTPUT_STEM = f"orats_bulk_probe_{PROBE_DATE}"
DEFAULT_OUTPUT_DIR = Path("optionsr_logs/probes")
EXPECTED_WIDTHS = {37, 39}
NUMERIC_SAMPLE_SEED = 20260629
DEFAULT_NUMERIC_SAMPLE_COUNT = 50
DATE_8_RE = re.compile(r"(?P<yyyymmdd>(?:19|20)\d{6})")
NO_LEADING_ZERO_MDY_RE = re.compile(
    r"^(?P<month>[1-9]|1[0-2])/(?P<day>[1-9]|[12]\d|3[01])/(?P<year>\d{4})$"
)
MISSING_VALUES = {"", "nan", "null", "none"}
SENTINEL_VALUES = {"-999", "-999.0", "9999", "9999.0", "inf", "+inf", "-inf", "infinity", "-infinity"}
RANGE_FIELDS = ("stkPx", "strike", "yte")
IV_FIELDS = ("cMidIv", "pMidIv", "smoothSmvVol")
BID_ASK_PAIRS = (("cBidPx", "cAskPx"), ("pBidPx", "pAskPx"))

PUBLIC_JSONL_KEYS = tuple(
    sorted(
        (
            "cOpra_pos",
            "dead_letter_detail",
            "dead_letter_reason",
            "file",
            "file_date",
            "file_size",
            "filename_date_match",
            "has_cOpra",
            "has_pOpra",
            "header_sig",
            "inner_csv_member",
            "internal_first_ticker",
            "internal_trade_date",
            "pOpra_pos",
            "row_count",
            "row_width_dist",
            "status",
            "width",
        )
    )
)


class Task(TypedDict):
    bulk_root: str
    numeric_sample: bool
    path: str


class ProbeHaltError(RuntimeError):
    """Raised after artifacts are written when full-bulk HALT facts fail."""


class ProbeResult(TypedDict):
    columns: list[str] | None
    date_samples: dict[str, dict[str, Any]]
    numeric_anomalies: dict[str, Any] | None
    record: dict[str, Any]
    tickers: list[str]


@dataclass(frozen=True)
class ProbeOutputs:
    jsonl_path: Path
    markdown_path: Path
    header_signatures_path: Path


def parse_file_date(path: Path) -> str | None:
    """Extract YYYY-MM-DD from the first 8-digit date in a zip filename/path."""
    match = DATE_8_RE.search(path.name)
    if not match:
        match = DATE_8_RE.search(path.as_posix())
    if not match:
        return None
    raw = match.group("yyyymmdd")
    try:
        parsed = date(int(raw[0:4]), int(raw[4:6]), int(raw[6:8]))
    except ValueError:
        return None
    return parsed.isoformat()


def parse_mdy(value: str | None) -> date | None:
    if value is None:
        return None
    match = NO_LEADING_ZERO_MDY_RE.match(value.strip())
    if not match:
        return None
    try:
        return date(
            int(match.group("year")),
            int(match.group("month")),
            int(match.group("day")),
        )
    except ValueError:
        return None


def is_no_leading_zero_mdy(value: str | None) -> bool:
    return parse_mdy(value) is not None


def signature_for_columns(columns: Iterable[str]) -> str:
    canonical = sorted(set(columns))
    payload = json.dumps(canonical, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _is_macos_sidecar(name: str) -> bool:
    """True for macOS AppleDouble resource-fork sidecars, never real data members.

    Zipping ORATS CSVs on macOS interleaves ``__MACOSX/._<name>`` AppleDouble
    entries (and bare ``._<name>`` basenames). These are filesystem metadata, not
    data; counting them as CSV members would falsely dead-letter an otherwise
    healthy single-CSV zip as ``found 2``. At least one real bulk file
    (``ORATS_SMV_Strikes_20130419.zip``) ships such a sidecar.
    """
    posix = name.replace("\\", "/")
    if posix.startswith("__MACOSX/") or "/__MACOSX/" in posix:
        return True
    return posix.rsplit("/", 1)[-1].startswith("._")


def canonical_columns(columns: Iterable[str]) -> list[str]:
    return sorted(set(columns))


def discover_zip_files(bulk_root: Path) -> list[Path]:
    return sorted(
        (path for path in bulk_root.rglob("*.zip") if path.is_file()),
        key=lambda item: (parse_file_date(item) or "9999-99-99", item.as_posix()),
    )


def _is_default_bulk_root(bulk_root: Path) -> bool:
    """Strict full-archive checks arm on the canonical archive NAME, wherever
    it lives (H3, addendum 55: the archive moves machines/volumes — a
    machine-baked path comparison would silently disarm the 4903-count halt
    reasons after migration)."""
    return bulk_root.name == "ORATS_Historical_Bulk"


def _full_bulk_halt_reasons(records: list[dict[str, Any]], zip_count: int) -> list[str]:
    reasons: list[str] = []
    if zip_count != 4903:
        reasons.append(f"expected 4903 zip files, found {zip_count}")

    first_39 = min(
        (str(record["file_date"]) for record in records if record.get("width") == 39 and record.get("file_date")),
        default=None,
    )
    if first_39 != "2021-03-12":
        reasons.append(f"expected first 39-column date 2021-03-12, observed {first_39}")

    last_37 = max(
        (str(record["file_date"]) for record in records if record.get("width") == 37 and record.get("file_date")),
        default=None,
    )
    if last_37 != "2021-05-27":
        reasons.append(f"expected last 37-column date 2021-05-27, observed {last_37}")

    bad_zip_count = sum(1 for record in records if record.get("dead_letter_reason") == "bad_zip")
    if abs(bad_zip_count - 81) > 81 * 0.05:
        reasons.append(f"expected BadZipFile count within 5% of 81, observed {bad_zip_count}")

    unexpected_widths = sorted(
        {int(record["width"]) for record in records if record.get("width") not in (None, 37, 39)}
    )
    if unexpected_widths:
        reasons.append(f"unexpected schema widths observed: {unexpected_widths}")
    return reasons


def _base_record(path: Path, bulk_root: Path) -> dict[str, Any]:
    try:
        rel_file = path.relative_to(bulk_root).as_posix()
    except ValueError:
        rel_file = path.as_posix()
    return {
        "cOpra_pos": None,
        "dead_letter_detail": None,
        "dead_letter_reason": None,
        "file": rel_file,
        "file_date": parse_file_date(path),
        "file_size": path.stat().st_size if path.exists() else None,
        "filename_date_match": None,
        "has_cOpra": None,
        "has_pOpra": None,
        "header_sig": None,
        "inner_csv_member": None,
        "internal_first_ticker": None,
        "internal_trade_date": None,
        "pOpra_pos": None,
        "row_count": None,
        "row_width_dist": None,
        "status": "dead_letter",
        "width": None,
    }


def _dead_letter_result(
    path: Path,
    bulk_root: Path,
    reason: str,
    detail: str | None = None,
    *,
    record_updates: dict[str, Any] | None = None,
) -> ProbeResult:
    record = _base_record(path, bulk_root)
    record["dead_letter_reason"] = reason
    record["dead_letter_detail"] = detail
    if record_updates:
        record.update(record_updates)
    return {
        "columns": None,
        "date_samples": {},
        "numeric_anomalies": None,
        "record": record,
        "tickers": [],
    }


def _find_index(header: list[str], candidates: Iterable[str]) -> int | None:
    for candidate in candidates:
        if candidate in header:
            return header.index(candidate)
    lowered = {name.lower(): index for index, name in enumerate(header)}
    for candidate in candidates:
        index = lowered.get(candidate.lower())
        if index is not None:
            return index
    return None


def _value_at(row: list[str], index: int | None) -> str | None:
    if index is None or index >= len(row):
        return None
    return row[index]


def _safe_float(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned or cleaned.lower() in {"nan", "null", "none", "inf", "+inf", "-inf", "infinity", "-infinity"}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _update_min_max(stats: dict[str, dict[str, float | None]], field: str, value: str | None) -> None:
    parsed = _safe_float(value)
    if parsed is None:
        return
    field_stats = stats.setdefault(field, {"min": None, "max": None})
    current_min = field_stats["min"]
    current_max = field_stats["max"]
    field_stats["min"] = parsed if current_min is None else min(current_min, parsed)
    field_stats["max"] = parsed if current_max is None else max(current_max, parsed)


def _sample_value(counter: dict[str, Any], value: str | None) -> None:
    total = int(counter.get("sampled", 0))
    if total >= 100:
        return
    text = "" if value is None else value.strip()
    counter["sampled"] = total + 1
    if is_no_leading_zero_mdy(text):
        counter["m_d_yyyy_no_leading_zero"] = int(counter.get("m_d_yyyy_no_leading_zero", 0)) + 1
    else:
        counter["other"] = int(counter.get("other", 0)) + 1
        examples = list(counter.get("other_examples", []))
        if text not in examples and len(examples) < 10:
            examples.append(text)
        counter["other_examples"] = sorted(examples)


def _empty_numeric_stats() -> dict[str, Any]:
    return {
        "bid_gt_ask_rows": 0,
        "iv_ranges": {},
        "missing_required_non_opra_rows": 0,
        "range_fields": {},
        "rows_scanned": 0,
        "sentinel_rows": 0,
    }


def _scan_zip(task: Task) -> ProbeResult:
    path = Path(task["path"])
    bulk_root = Path(task["bulk_root"])
    numeric_sample = task["numeric_sample"]
    record = _base_record(path, bulk_root)

    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        return _dead_letter_result(path, bulk_root, "bad_zip", str(exc))
    except OSError as exc:
        return _dead_letter_result(path, bulk_root, "zip_open_error", str(exc))

    with archive:
        csv_members = [
            info
            for info in archive.infolist()
            if not info.is_dir()
            and info.filename.lower().endswith(".csv")
            and not _is_macos_sidecar(info.filename)
        ]
        if len(csv_members) != 1:
            names = [info.filename for info in csv_members]
            return _dead_letter_result(
                path,
                bulk_root,
                f"expected 1 csv member, found {len(csv_members)}",
                json.dumps(names, separators=(",", ":")),
            )

        member = csv_members[0]
        record["inner_csv_member"] = member.filename
        if member.file_size == 0:
            return _dead_letter_result(
                path,
                bulk_root,
                "empty_csv_member",
                f"member={member.filename}",
                record_updates={"inner_csv_member": member.filename},
            )

        try:
            with archive.open(member) as raw:
                text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
                reader = csv.reader(text)
                header = next(reader, None)
                if header is None:
                    return _dead_letter_result(
                        path,
                        bulk_root,
                        "empty_csv_no_header",
                        f"member={member.filename}",
                        record_updates={"inner_csv_member": member.filename},
                    )

                width = len(header)
                c_opra_pos = header.index("cOpra") if "cOpra" in header else None
                p_opra_pos = header.index("pOpra") if "pOpra" in header else None
                trade_date_idx = _find_index(header, ("trade_date", "tradeDate"))
                expir_date_idx = _find_index(header, ("expirDate", "expir_date"))
                ticker_idx = 0
                row_widths: Counter[int] = Counter()
                tickers: set[str] = set()
                date_samples: dict[str, dict[str, Any]] = {
                    "expirDate": {"m_d_yyyy_no_leading_zero": 0, "other": 0, "other_examples": [], "sampled": 0},
                    "trade_date": {"m_d_yyyy_no_leading_zero": 0, "other": 0, "other_examples": [], "sampled": 0},
                }
                numeric_stats = _empty_numeric_stats() if numeric_sample else None
                field_indices = {name: _find_index(header, (name,)) for name in (*RANGE_FIELDS, *IV_FIELDS)}
                bid_ask_indices = [
                    (_find_index(header, (bid,)), _find_index(header, (ask,)))
                    for bid, ask in BID_ASK_PAIRS
                ]
                required_non_opra_indices = [
                    index for index, name in enumerate(header) if name not in {"cOpra", "pOpra"}
                ]

                first_row: list[str] | None = None
                row_count = 0
                for row in reader:
                    row_count += 1
                    row_widths[len(row)] += 1
                    if first_row is None:
                        first_row = row
                    ticker_value = _value_at(row, ticker_idx)
                    if ticker_value:
                        tickers.add(ticker_value.strip())
                    _sample_value(date_samples["trade_date"], _value_at(row, trade_date_idx))
                    _sample_value(date_samples["expirDate"], _value_at(row, expir_date_idx))

                    if numeric_stats is not None:
                        numeric_stats["rows_scanned"] = int(numeric_stats["rows_scanned"]) + 1
                        missing_required = False
                        for index in required_non_opra_indices:
                            value = row[index].strip() if index < len(row) else ""
                            if value.lower() in MISSING_VALUES:
                                missing_required = True
                                break
                        if missing_required:
                            numeric_stats["missing_required_non_opra_rows"] = (
                                int(numeric_stats["missing_required_non_opra_rows"]) + 1
                            )

                        sentinel_seen = any(
                            cell.strip().lower() in SENTINEL_VALUES for cell in row
                        )
                        if sentinel_seen:
                            numeric_stats["sentinel_rows"] = int(numeric_stats["sentinel_rows"]) + 1

                        for field in RANGE_FIELDS:
                            _update_min_max(
                                numeric_stats["range_fields"],
                                field,
                                _value_at(row, field_indices[field]),
                            )
                        for field in IV_FIELDS:
                            _update_min_max(
                                numeric_stats["iv_ranges"],
                                field,
                                _value_at(row, field_indices[field]),
                            )

                        bid_ask_bad = False
                        for bid_idx, ask_idx in bid_ask_indices:
                            bid_value = _safe_float(_value_at(row, bid_idx))
                            ask_value = _safe_float(_value_at(row, ask_idx))
                            if bid_value is not None and ask_value is not None and bid_value > ask_value:
                                bid_ask_bad = True
                        if bid_ask_bad:
                            numeric_stats["bid_gt_ask_rows"] = int(numeric_stats["bid_gt_ask_rows"]) + 1
        except (csv.Error, OSError, RuntimeError, zipfile.BadZipFile) as exc:
            return _dead_letter_result(
                path,
                bulk_root,
                "csv_read_error",
                str(exc),
                record_updates={"inner_csv_member": member.filename},
            )

    header_sig = signature_for_columns(header)
    internal_trade_date = _value_at(first_row or [], trade_date_idx)
    filename_date = record["file_date"]
    internal_date = parse_mdy(internal_trade_date)
    filename_date_match = None
    if filename_date is not None and internal_date is not None:
        filename_date_match = filename_date == internal_date.isoformat()

    row_width_dist = dict(sorted(row_widths.items()))
    status = "ok"
    reason = None
    detail = None
    if row_count == 0:
        status = "dead_letter"
        reason = "empty_csv_header_only"
        detail = f"member={member.filename}; header_width={width}"
    elif width not in EXPECTED_WIDTHS:
        status = "dead_letter"
        reason = "unexpected_width"
        detail = f"header_width={width}; expected={sorted(EXPECTED_WIDTHS)}"
    elif len(row_width_dist) != 1 or next(iter(row_width_dist)) != width:
        status = "dead_letter"
        reason = "non_uniform_row_width"
        detail = f"header_width={width}; row_width_dist={row_width_dist}"
    elif filename_date_match is False:
        status = "dead_letter"
        reason = "date_mismatch"
        detail = f"file_date={filename_date}; internal_trade_date={internal_trade_date}"

    record.update(
        {
            "cOpra_pos": c_opra_pos,
            "dead_letter_detail": detail,
            "dead_letter_reason": reason,
            "filename_date_match": filename_date_match,
            "has_cOpra": c_opra_pos is not None,
            "has_pOpra": p_opra_pos is not None,
            "header_sig": header_sig,
            "inner_csv_member": member.filename,
            "internal_first_ticker": _value_at(first_row or [], ticker_idx),
            "internal_trade_date": internal_trade_date,
            "pOpra_pos": p_opra_pos,
            "row_count": row_count,
            "row_width_dist": row_width_dist,
            "status": status,
            "width": width,
        }
    )
    return {
        "columns": canonical_columns(header),
        "date_samples": date_samples,
        "numeric_anomalies": numeric_stats,
        "record": record,
        "tickers": sorted(tickers),
    }


def choose_numeric_sample(paths: list[Path], sample_count: int = DEFAULT_NUMERIC_SAMPLE_COUNT) -> set[Path]:
    """Choose a deterministic seeded sample, with at least one file per year when possible."""
    if sample_count <= 0 or not paths:
        return set()
    rng = Random(NUMERIC_SAMPLE_SEED)
    by_year: dict[str, list[Path]] = defaultdict(list)
    for path in paths:
        file_date = parse_file_date(path)
        year = file_date[:4] if file_date else "unknown"
        by_year[year].append(path)

    chosen: set[Path] = set()
    for year in sorted(by_year):
        if len(chosen) >= sample_count:
            break
        candidates = sorted(by_year[year], key=lambda item: item.as_posix())
        chosen.add(rng.choice(candidates))

    remaining = sorted((path for path in paths if path not in chosen), key=lambda item: item.as_posix())
    rng.shuffle(remaining)
    for path in remaining:
        if len(chosen) >= min(sample_count, len(paths)):
            break
        chosen.add(path)
    return chosen


def _sort_results(results: list[ProbeResult]) -> list[ProbeResult]:
    return sorted(
        results,
        key=lambda result: (
            result["record"].get("file_date") or "9999-99-99",
            result["record"].get("file") or "",
        ),
    )


def _public_record(record: dict[str, Any]) -> dict[str, Any]:
    return {key: record.get(key) for key in PUBLIC_JSONL_KEYS}


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")


def build_header_signature_rows(results: list[ProbeResult]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for result in results:
        columns = result["columns"]
        if columns is None:
            continue
        record = result["record"]
        signature = record["header_sig"]
        file_date = record["file_date"]
        if signature not in grouped:
            grouped[signature] = {
                "column_count": len(columns),
                "columns": columns,
                "first_seen_date": file_date,
                "last_seen_date": file_date,
                "occurrence_count": 0,
                "signature_sha256": signature,
            }
        entry = grouped[signature]
        entry["occurrence_count"] = int(entry["occurrence_count"]) + 1
        if file_date is not None:
            if entry["first_seen_date"] is None or file_date < entry["first_seen_date"]:
                entry["first_seen_date"] = file_date
            if entry["last_seen_date"] is None or file_date > entry["last_seen_date"]:
                entry["last_seen_date"] = file_date
    return sorted(
        grouped.values(),
        key=lambda item: (item["first_seen_date"] or "9999-99-99", item["signature_sha256"]),
    )


def _year_from_record(record: dict[str, Any]) -> str:
    file_date = record.get("file_date")
    return str(file_date)[:4] if file_date else "unknown"


def _records_by_year(results: list[ProbeResult]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for result in results:
        grouped[_year_from_record(result["record"])].append(result["record"])
    return dict(sorted(grouped.items()))


def _median(values: list[int]) -> float | None:
    if not values:
        return None
    return float(statistics.median(values))


def _format_number(value: int | float | None) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.2f}"
    return str(int(value))


def _markdown_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    output = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        output.append("| " + " | ".join(str(cell) for cell in row) + " |")
    if not rows:
        output.append("| " + " | ".join("n/a" for _ in headers) + " |")
    return output


def _combine_date_samples(results: list[ProbeResult]) -> dict[str, dict[str, dict[str, Any]]]:
    combined: dict[str, dict[str, dict[str, Any]]] = defaultdict(
        lambda: defaultdict(lambda: {"m_d_yyyy_no_leading_zero": 0, "other": 0, "other_examples": [], "sampled": 0})
    )
    for result in results:
        year = _year_from_record(result["record"])
        for field, stats in result["date_samples"].items():
            dest = combined[year][field]
            dest["sampled"] = int(dest["sampled"]) + int(stats.get("sampled", 0))
            dest["m_d_yyyy_no_leading_zero"] = int(dest["m_d_yyyy_no_leading_zero"]) + int(
                stats.get("m_d_yyyy_no_leading_zero", 0)
            )
            dest["other"] = int(dest["other"]) + int(stats.get("other", 0))
            examples = set(dest.get("other_examples", []))
            examples.update(str(item) for item in stats.get("other_examples", []))
            dest["other_examples"] = sorted(examples)[:10]
    return {year: dict(fields) for year, fields in sorted(combined.items())}


def _ticker_universes(results: list[ProbeResult]) -> dict[str, set[str]]:
    universes: dict[str, set[str]] = defaultdict(set)
    for result in results:
        record = result["record"]
        if record.get("row_count") is None:
            continue
        universes[_year_from_record(record)].update(result["tickers"])
    return dict(sorted(universes.items()))


def _range_summary(values: dict[str, Any]) -> str:
    if not values:
        return "n/a"
    parts = []
    for key in sorted(values):
        stats = values[key]
        parts.append(f"{key}=[{_format_number(stats.get('min'))},{_format_number(stats.get('max'))}]")
    return "; ".join(parts)


def build_markdown_report(results: list[ProbeResult], header_rows: list[dict[str, Any]]) -> str:
    records = [result["record"] for result in results]
    records_by_year = _records_by_year(results)
    ok_records = [record for record in records if record["status"] == "ok"]
    dead_records = [record for record in records if record["status"] == "dead_letter"]
    lines: list[str] = [f"# ORATS Bulk Probe — {PROBE_DATE}", ""]

    width_counter = Counter(record.get("width") for record in records if record.get("width") is not None)
    first_39 = min((record["file_date"] for record in records if record.get("width") == 39 and record.get("file_date")), default="n/a")
    last_37 = max((record["file_date"] for record in records if record.get("width") == 37 and record.get("file_date")), default="n/a")
    bad_zip_count = sum(1 for record in records if record.get("dead_letter_reason") == "bad_zip")
    zero_byte_count = sum(1 for record in records if record.get("dead_letter_reason") == "empty_csv_member")

    lines.extend(
        [
            f"Scanned zip files: **{len(records)}**.",
            f"Successful files: **{len(ok_records)}**. Dead-letter files: **{len(dead_records)}**.",
            f"Observed width counts: **{dict(sorted(width_counter.items()))}**.",
            f"First observed 39-column file date: **{first_39}**. Last observed 37-column file date: **{last_37}**.",
            f"Bad zip count: **{bad_zip_count}**. Zero-byte CSV member count: **{zero_byte_count}**.",
            "",
            "## Section 1 — Width and schema inventory",
        ]
    )
    width_rows = []
    for year, year_records in records_by_year.items():
        year_widths = Counter(record.get("width") for record in year_records if record.get("width") is not None)
        c_opra = sum(1 for record in year_records if record.get("has_cOpra") is True)
        p_opra = sum(1 for record in year_records if record.get("has_pOpra") is True)
        width_rows.append([year, len(year_records), dict(sorted(year_widths.items())), c_opra, p_opra])
    lines.extend(_markdown_table(["Year", "Files", "Width distribution", "cOpra files", "pOpra files"], width_rows))
    lines.append("")

    lines.append("## Section 2 — Corruption and edge cases")
    reason_counts = Counter(record.get("dead_letter_reason") for record in dead_records)
    reason_rows = [[reason, count] for reason, count in sorted(reason_counts.items(), key=lambda item: str(item[0]))]
    lines.extend(_markdown_table(["Dead-letter reason", "Count"], reason_rows))
    detail_rows = [
        [record.get("file"), record.get("dead_letter_reason"), record.get("dead_letter_detail") or ""]
        for record in dead_records[:100]
    ]
    lines.append("")
    lines.extend(_markdown_table(["File", "Reason", "Detail"], detail_rows))
    lines.append("")

    lines.append("## Section 3 — Column-name evolution")
    signature_rows = [
        [
            row["signature_sha256"][:12],
            row["column_count"],
            row["first_seen_date"],
            row["last_seen_date"],
            row["occurrence_count"],
        ]
        for row in header_rows
    ]
    lines.extend(
        _markdown_table(
            ["Signature", "Column count", "First seen", "Last seen", "Files"], signature_rows
        )
    )
    lines.append("")
    by_year_sig_rows = []
    for year, year_records in records_by_year.items():
        signatures = sorted(
            {
                str(record["header_sig"])
                for record in year_records
                if record.get("header_sig") is not None
            }
        )
        by_year_sig_rows.append([year, len(signatures), ", ".join(signature[:12] for signature in signatures)])
    lines.extend(_markdown_table(["Year", "Distinct signatures", "Signature prefixes"], by_year_sig_rows))
    lines.append("")

    lines.append("## Section 4 — Date format consistency")
    date_rows = []
    for year, fields in _combine_date_samples(results).items():
        for field in ("trade_date", "expirDate"):
            date_stats = fields.get(field, {})
            sampled = int(date_stats.get("sampled", 0))
            ok_count = int(date_stats.get("m_d_yyyy_no_leading_zero", 0))
            other = int(date_stats.get("other", 0))
            examples = ", ".join(date_stats.get("other_examples", []))
            date_rows.append([year, field, sampled, ok_count, other, examples])
    lines.extend(_markdown_table(["Year", "Field", "Sampled", "M/D/YYYY no leading zero", "Other", "Examples"], date_rows))
    lines.append("")

    lines.append("## Section 5 — Row-count distribution")
    row_count_rows = []
    low_anomalies: list[list[Any]] = []
    high_anomalies: list[list[Any]] = []
    for year, year_records in records_by_year.items():
        counts = [int(record["row_count"]) for record in year_records if record.get("row_count") is not None]
        median = _median(counts)
        row_count_rows.append([
            year,
            _format_number(min(counts) if counts else None),
            _format_number(median),
            _format_number(max(counts) if counts else None),
        ])
        if median and median > 0:
            for record in year_records:
                row_count = record.get("row_count")
                if row_count is None:
                    continue
                if row_count < median * 0.10:
                    low_anomalies.append([record["file"], year, row_count, _format_number(median)])
                if row_count > median * 5.0:
                    high_anomalies.append([record["file"], year, row_count, _format_number(median)])
    lines.extend(_markdown_table(["Year", "Min rows", "Median rows", "Max rows"], row_count_rows))
    lines.append("")
    lines.append("Low row-count anomalies (<10% yearly median):")
    lines.extend(_markdown_table(["File", "Year", "Rows", "Year median"], low_anomalies[:100]))
    lines.append("")
    lines.append("High row-count anomalies (>500% yearly median):")
    lines.extend(_markdown_table(["File", "Year", "Rows", "Year median"], high_anomalies[:100]))
    lines.append("")

    lines.append("## Section 6 — Ticker universe evolution")
    universes = _ticker_universes(results)
    ticker_rows = []
    prior: set[str] = set()
    for year, universe in universes.items():
        new_tickers = sorted(universe - prior)[:50]
        dropped_tickers = sorted(prior - universe)[:50]
        ticker_rows.append([
            year,
            len(universe),
            ", ".join(new_tickers),
            ", ".join(dropped_tickers),
        ])
        prior = universe
    lines.extend(_markdown_table(["Year", "Distinct tickers", "Top 50 added", "Top 50 dropped"], ticker_rows))
    lines.append("")

    lines.append("## Section 7 — Numeric anomalies (sampled)")
    numeric_rows = []
    for result in results:
        numeric_stats = result["numeric_anomalies"]
        if numeric_stats is None:
            continue
        record = result["record"]
        numeric_rows.append(
            [
                record["file"],
                numeric_stats["rows_scanned"],
                numeric_stats["missing_required_non_opra_rows"],
                numeric_stats["sentinel_rows"],
                _range_summary(numeric_stats["range_fields"]),
                _range_summary(numeric_stats["iv_ranges"]),
                numeric_stats["bid_gt_ask_rows"],
            ]
        )
    lines.extend(
        _markdown_table(
            ["File", "Rows", "Missing required rows", "Sentinel rows", "stkPx/strike/yte", "IV ranges", "Bid>ask rows"],
            numeric_rows,
        )
    )
    lines.append("")

    lines.append("## Section 8 — Intra-file row-width consistency")
    non_uniform_rows = []
    for record in records:
        dist = record.get("row_width_dist")
        width = record.get("width")
        if not dist or width is None:
            continue
        if len(dist) != 1 or str(width) not in {str(key) for key in dist}:
            non_uniform_rows.append([record["file"], width, dist])
    lines.extend(_markdown_table(["File", "Header width", "Row width distribution"], non_uniform_rows[:100]))
    lines.append("")

    lines.append("## Section 9 — Filename-vs-content date mismatches")
    mismatch_rows = [
        [record["file"], record["file_date"], record["internal_trade_date"], record.get("dead_letter_detail") or ""]
        for record in records
        if record.get("filename_date_match") is False
    ]
    lines.extend(_markdown_table(["File", "Filename date", "Internal trade_date", "Detail"], mismatch_rows[:100]))
    lines.append("")

    lines.append("## Operator doctrine questions")
    lines.extend(
        [
            "1. **Schema-width handling** — Data shows the observed width distribution and boundary dates above. Question: should 37-column and 39-column files share one normalized contract or remain separate raw-schema families? Candidate answers: normalize into one production schema (simpler queries, more NULLs) or keep schema-family partitions (clearer lineage, more query complexity).",
            "2. **Transition-period 39-column files** — Data shows any 39-column files before the stable 2021-05-28 boundary in the width inventory. Question: should pre-stable 39-column files be treated as production data or quarantined? Candidate answers: accept with lineage tags (more coverage) or quarantine until manually ratified (lower data-quality risk).",
            "3. **Dead-letter policy** — Data shows dead-letter reason counts above. Question: should production ingest fail fast on these files or write a dead-letter manifest? Candidate answers: fail fast (operator visibility, brittle runs) or manifest and continue (complete datasets, requires downstream filters).",
            "4. **Date-label mismatch policy** — Data shows filename/internal date mismatches above. Question: should partition dates come from filenames, internal trade_date, or should mismatches be rejected? Candidate answers: filename authority (stable layout), internal authority (content truth), or reject mismatches (safest but loses rows).",
            "5. **Header-signature doctrine** — Data shows distinct header signatures and date ranges above. Question: should signatures become explicit allow-listed raw contracts? Candidate answers: hard allow-list (drift protection) or soft warning (less maintenance).",
            "6. **Ticker universe semantics** — Data shows yearly added/dropped ticker sets. Question: should production outputs include delisted/survivorship metadata or leave universe drift implicit? Candidate answers: include lineage tables (more work, better research validity) or defer (faster ingest, more analyst burden).",
            "7. **Numeric-anomaly policy** — Data shows sampled missing/sentinel/range/bid-ask anomalies above. Question: should numeric sentinels convert to NULL, dead-letter rows, or remain raw? Candidate answers: NULL conversion (query safe, alters raw), row quarantine (strict, data loss), or raw preservation with quality flags (faithful, more columns).",
        ]
    )
    lines.append("")
    return "\n".join(lines)


def _write_markdown(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def run_probe(
    bulk_root: Path,
    output_dir: Path,
    *,
    workers: int = 4,
    limit: int | None = None,
    numeric_sample_count: int = DEFAULT_NUMERIC_SAMPLE_COUNT,
) -> ProbeOutputs:
    bulk_root = bulk_root.expanduser().resolve()
    output_dir = output_dir.expanduser()
    if workers < 1:
        raise ValueError("workers must be >= 1")
    if not bulk_root.exists():
        raise FileNotFoundError(f"bulk root does not exist: {bulk_root}")

    paths = discover_zip_files(bulk_root)
    if not paths:
        raise FileNotFoundError(f"no zip files found under bulk root: {bulk_root}")
    enforce_full_bulk_facts = limit is None and _is_default_bulk_root(bulk_root)
    if enforce_full_bulk_facts and len(paths) != 4903:
        raise ProbeHaltError(f"expected 4903 zip files, found {len(paths)}")
    original_zip_count = len(paths)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be >= 1 when provided")
        paths = paths[:limit]

    sample_paths = choose_numeric_sample(paths, numeric_sample_count)
    tasks: list[Task] = [
        {"bulk_root": str(bulk_root), "numeric_sample": path in sample_paths, "path": str(path)}
        for path in paths
    ]

    results: list[ProbeResult] = []
    total = len(tasks)
    if workers == 1:
        for processed, task in enumerate(tasks, start=1):
            results.append(_scan_zip(task))
            _maybe_log_progress(processed, total)
    else:
        with mp.Pool(processes=workers) as pool:
            for processed, result in enumerate(pool.imap_unordered(_scan_zip, tasks), start=1):
                results.append(result)
                _maybe_log_progress(processed, total)

    sorted_results = _sort_results(results)
    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = output_dir / f"{OUTPUT_STEM}.jsonl"
    markdown_path = output_dir / f"{OUTPUT_STEM}.md"
    header_signatures_path = output_dir / f"{OUTPUT_STEM}_header_signatures.jsonl"

    public_records = [_public_record(result["record"]) for result in sorted_results]
    header_rows = build_header_signature_rows(sorted_results)
    _write_jsonl(jsonl_path, public_records)
    _write_jsonl(header_signatures_path, header_rows)
    _write_markdown(markdown_path, build_markdown_report(sorted_results, header_rows))

    if enforce_full_bulk_facts:
        halt_reasons = _full_bulk_halt_reasons(public_records, original_zip_count)
        if halt_reasons:
            raise ProbeHaltError("; ".join(halt_reasons))

    return ProbeOutputs(
        jsonl_path=jsonl_path,
        markdown_path=markdown_path,
        header_signatures_path=header_signatures_path,
    )


def _maybe_log_progress(processed: int, total: int) -> None:
    if processed % 100 != 0 and processed != total:
        return
    event = {"event": "probe_progress", "processed": processed, "total": total}
    print(json.dumps(event, sort_keys=True, separators=(",", ":")), file=sys.stderr, flush=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Read-only ORATS strikes bulk survey harness")
    parser.add_argument(
        "--bulk-root",
        type=Path,
        required=True,
        help="Bulk archive root (H3, addendum 55: no machine-baked default)",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None, help="scan only the first N sorted zip files")
    parser.add_argument(
        "--numeric-sample-count",
        type=int,
        default=DEFAULT_NUMERIC_SAMPLE_COUNT,
        help="deterministic sampled-file count for numeric anomaly checks",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        outputs = run_probe(
            args.bulk_root,
            args.output_dir,
            workers=args.workers,
            limit=args.limit,
            numeric_sample_count=args.numeric_sample_count,
        )
    except (FileNotFoundError, ProbeHaltError, ValueError) as exc:
        event = {"event": "halt", "reason": str(exc)}
        print(json.dumps(event, sort_keys=True, separators=(",", ":")), file=sys.stderr)
        return 2

    event = {
        "event": "probe_complete",
        "header_signatures_path": str(outputs.header_signatures_path),
        "jsonl_path": str(outputs.jsonl_path),
        "markdown_path": str(outputs.markdown_path),
    }
    print(json.dumps(event, sort_keys=True, separators=(",", ":")), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
