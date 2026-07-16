"""P1.5 audit harness — shared result types, context, and report rendering.

The six-dimension institutional AFML data audit (RESEARCH_COMPLETE P1.5) is a
GATE 4 prerequisite. Every check declares its threshold BEFORE the run (the
``Threshold`` it reports is the pre-declared constant from its dimension
module, never derived from the measured data), every violating row/day lands
in the exceptions frame (addressable, not summarized away), and the overall
verdict is PASS only when every dimension passes — a FAIL is a repair item,
never a caveat.

Severity model: binary PASS/FAIL per check (plus SKIPPED with a stated
reason — a skipped check can never satisfy a PASS gate silently: dimensions
with any SKIPPED check report ``PASS-WITH-SKIPS`` and the run says so).
This is deliberately stricter than the legacy ``lake_audit`` GREEN/AMBER/RED
sampler, which stays in place for its original scope.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

#: Columns of the exceptions frame — every violating row/day is addressable.
EXCEPTION_COLUMNS: tuple[str, ...] = (
    "dimension",
    "check_id",
    "dataset",
    "ticker",
    "date",
    "key",
    "detail",
)

PASS = "PASS"
FAIL = "FAIL"
SKIPPED = "SKIPPED"


@dataclass(frozen=True)
class Threshold:
    """A pre-declared acceptance threshold (declared in code, before the run)."""

    check_id: str
    description: str
    value: str
    rationale: str


@dataclass(frozen=True)
class CheckResult:
    """One check's outcome: pre-declared threshold vs measured value."""

    check_id: str
    status: str  # PASS | FAIL | SKIPPED
    threshold: str  # the pre-declared acceptance criterion, human-readable
    measured: str  # what was actually measured
    detail: str = ""
    n_exceptions: int = 0

    def __post_init__(self) -> None:
        if self.status not in (PASS, FAIL, SKIPPED):
            raise ValueError(f"status {self.status!r} not in (PASS, FAIL, SKIPPED)")


@dataclass(frozen=True)
class DimensionResult:
    """One audit dimension's checks + its exception rows."""

    dimension: str  # "d1_completeness" .. "d6_afml"
    title: str
    checks: tuple[CheckResult, ...]
    exceptions: pd.DataFrame = field(default_factory=lambda: empty_exceptions())

    @property
    def status(self) -> str:
        if any(c.status == FAIL for c in self.checks):
            return FAIL
        if any(c.status == SKIPPED for c in self.checks):
            return "PASS-WITH-SKIPS"
        return PASS


@dataclass(frozen=True)
class AuditRun:
    """The full six-dimension run."""

    as_of: str
    dimensions: tuple[DimensionResult, ...]

    @property
    def verdict(self) -> str:
        if any(d.status == FAIL for d in self.dimensions):
            return FAIL
        if any(d.status == "PASS-WITH-SKIPS" for d in self.dimensions):
            return "PASS-WITH-SKIPS"
        return PASS

    def all_exceptions(self) -> pd.DataFrame:
        frames = [d.exceptions for d in self.dimensions if len(d.exceptions)]
        if not frames:
            return empty_exceptions()
        return pd.concat(frames, ignore_index=True)[list(EXCEPTION_COLUMNS)]


@dataclass(frozen=True)
class AuditContext:
    """Injectable seams for hermetic tests + one live wiring in the driver.

    Every dimension module consumes ONLY this context — no dimension imports
    an S3 client directly, so the whole engine tests hermetically and the
    driver decides local-mirror-first vs S3 per seam. ``None`` seams mean the
    capability is unavailable in this run: dimensions must emit SKIPPED checks
    (with the reason) rather than raising or silently passing.
    """

    as_of: str
    start: date
    end: date
    out_dir: Path
    # --- calendar ---
    trading_sessions: Callable[[date, date], Sequence[date]]
    # --- lake readers (orats_lake.load_iv / massive_bars_lake.load_raw_bars shapes) ---
    load_iv: Callable[..., pd.DataFrame] | None = None
    load_bars: Callable[..., pd.DataFrame] | None = None
    # --- manifests (already-loaded frames; driver resolves local vs S3) ---
    strikes_manifest: pd.DataFrame | None = None  # ticker, yyyy, mm, n_days, n_rows
    iv_surface_manifest: pd.DataFrame | None = None  # + derivation_version
    bars_sha256_lines: Sequence[str] | None = None  # "<sha>  <relkey>" lines
    month_sidecars: dict[str, dict[str, Any]] | None = None  # "YYYY-MM" -> sidecar dict
    # --- reference tables ---
    corpactions: dict[str, pd.DataFrame] | None = None  # {"splits": df, "dividends": df}
    cemetery: pd.DataFrame | None = None
    trial_manifest: dict[str, Any] | None = None
    # --- cross-source recon seam (d5): yields (ticker, trade_date, stk_px) rows,
    #     plus a spot_px column when the raw source carries it ---
    smv_spot_sampler: Callable[..., pd.DataFrame] | None = None
    # --- d5 split_registration operator-adjudicated event-day allowlist:
    #     (ticker, ISO-date) pairs the operator adjudicated as REAL market
    #     events (not splits) with one-line evidence each, loaded by the driver
    #     from config/audit_split_event_allowlist.yaml (P1.5 H-7). Allowlisted
    #     pairs are skipped by the check and counted in measured; None means no
    #     allowlist this run (every candidate is evaluated — loud, never a
    #     silent pass). ---
    split_event_allowlist: Sequence[tuple[str, str]] | None = None
    # --- raw vendor day-file seam (d1/d6 raw-reconciliation): the set of
    #     tickers present in the raw mirror day file for one session, or None
    #     when that day file is absent/unreadable (unverifiable — disclosed in
    #     measured, never a silent pass or fail). The SIP publishes no daily
    #     bar on a zero-trade day, so the XNYS calendar is only a PROXY for
    #     vendor presence; this seam is the ground truth that separates
    #     provable lake loss (raw-present, derived-missing) from vendor
    #     no-trade sparsity. Driver-injected through the SAME R4-budgeted
    #     client; None -> the consuming reconciliation SKIPs with its reason. ---
    raw_day_tickers: Callable[[date], set[str] | None] | None = None
    # --- verbatim twin of raw_day_tickers (same fetch, same cache, NO
    #     safe_ticker fold): d2 uses it to detect distinct SIP instruments
    #     (CpK vs CPK) colliding onto one by-ticker lake key. ---
    raw_day_verbatim_tickers: Callable[[date], set[str] | None] | None = None
    # --- per-ticker CLOSE twin of raw_day_tickers (same fetch, same cache,
    #     same D-1 is_equity_lake_ticker filter + safe_ticker fold; close
    #     parsed as the 4th CSV field ticker,volume,open,close,...): d3 uses
    #     it to verify a leak-fingerprint group against the raw vendor day
    #     files — lake close == raw close (rel tol 1e-9) on BOTH bracket days
    #     proves the lake byte-mirrors the vendor, so an adjustment leak is
    #     impossible by construction (the registered split row itself is the
    #     anomaly). None for an absent/unreadable day file — the consuming
    #     group KEEPS its FAIL (absence must not launder). ---
    raw_day_closes: Callable[[date], dict[str, float] | None] | None = None
    # --- d6 alias seam: the DATA layer may not import the agents layer
    #     (LOCK-007 one-way chain), so the driver — a script, outside the layer
    #     contract — provides a probe returning the occupied moratorium keys
    #     for a synthetic legacy row ('cores','atm_iv_30d','>='). d6 asserts
    #     the fold; None -> SKIPPED. ---
    alias_fold_probe: Callable[[], Sequence[tuple[str, str, str]]] | None = None
    # --- iv_surface validation appendix (existing gate report), if present ---
    iv_surface_validation: dict[str, Any] | None = None
    # --- sampling knobs (pre-declared; recorded in the report) ---
    sample_tickers: int = 25
    sample_days: int = 24
    # --- known, disclosed residuals the audit reconciles against (not excuses) ---
    known_truncated_days: tuple[str, ...] = ()


def empty_exceptions() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="object") for c in EXCEPTION_COLUMNS})


def exceptions_frame(rows: Sequence[dict[str, Any]]) -> pd.DataFrame:
    """Build a conforming exceptions frame (missing fields become '')."""
    if not rows:
        return empty_exceptions()
    normalized = [{c: str(r.get(c, "")) for c in EXCEPTION_COLUMNS} for r in rows]
    return pd.DataFrame(normalized, columns=list(EXCEPTION_COLUMNS))


def stratified_sample(items: Sequence[Any], k: int) -> list[Any]:
    """At most ``k`` items evenly stratified across ``items``, endpoints always included.

    ``items`` must be sorted; with ``len(items) > k >= 2`` the picks are strictly
    increasing indices ``round(i * (n - 1) / (k - 1))``, so the first and last
    items are always selected and the interior is evenly spread. Deterministic
    by construction (no RNG) — the audit's ONLY sanctioned way to draw a ticker
    or day sample. A head-slice (``pool[:k]``) is NOT a sample: run 1
    (2026-07-15) drew AAAD..AACPU — 16 of 25 were the SPAC unit/warrant/right
    cluster at the top of the alphabet, the sparsest-trading class in the lake.
    """
    n = len(items)
    if n <= k:
        return list(items)
    if k <= 1:
        return [items[0]] if items else []
    picks = sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})
    return [items[i] for i in picks]


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------
def render_markdown(run: AuditRun, *, thresholds: Sequence[Threshold]) -> str:
    lines = [
        f"# DATA_AUDIT_703 — {run.as_of}",
        "",
        f"**Verdict: {run.verdict}**",
        "",
        "Six-dimension institutional AFML data audit (RESEARCH_COMPLETE P1.5; "
        "GATE 4 prerequisite). Thresholds were declared in code before the run; "
        "every violating row/day is in `exceptions.parquet`.",
        "",
        "## Dimension verdicts",
        "",
        "| Dimension | Status | Checks | Exceptions |",
        "|---|---|---:|---:|",
    ]
    for d in run.dimensions:
        lines.append(
            f"| {d.dimension} — {d.title} | {d.status} | {len(d.checks)} | {len(d.exceptions)} |"
        )
    lines += ["", "## Checks", ""]
    lines += [
        "| Check | Status | Pre-declared threshold | Measured | Exceptions |",
        "|---|---|---|---|---:|",
    ]
    for d in run.dimensions:
        for c in d.checks:
            lines.append(
                f"| `{c.check_id}` | {c.status} | {c.threshold} | {c.measured} | {c.n_exceptions} |"
            )
    lines += ["", "## Pre-declared thresholds (verbatim constants)", ""]
    lines += ["| Check | Threshold | Rationale |", "|---|---|---|"]
    for t in thresholds:
        lines.append(f"| `{t.check_id}` | {t.description} = {t.value} | {t.rationale} |")
    details = [
        (d.dimension, c) for d in run.dimensions for c in d.checks if c.detail and c.status != PASS
    ]
    if details:
        lines += ["", "## Non-PASS detail", ""]
        for dim, c in details:
            lines.append(f"- **{dim} / `{c.check_id}` ({c.status})** — {c.detail}")
    lines.append("")
    return "\n".join(lines)


def to_json(run: AuditRun) -> str:
    payload = {
        "as_of": run.as_of,
        "verdict": run.verdict,
        "dimensions": [
            {
                "dimension": d.dimension,
                "title": d.title,
                "status": d.status,
                "checks": [dataclasses.asdict(c) for c in d.checks],
                "n_exceptions": int(len(d.exceptions)),
            }
            for d in run.dimensions
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
