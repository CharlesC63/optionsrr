"""Integrity audit for the ORATS research lake (the "audit the bucket" deliverable).

Pure, dependency-injected logic so it is fully unit-testable without S3: the loaders
(`load_iv`, an underlying-bar loader, and a corporate-actions loader) are passed in. The
thin CLI in ``scripts/audit_research_lake.py`` wires the real
``optionsr.data.orats_lake`` + ``optionsr.data.adjusted`` loaders and writes the outputs:

* ``optionsr_logs/audits/RESEARCH_LAKE_INTEGRITY_<date>.md`` — human report
* a machine-readable coverage manifest (JSON)

Checks (per ``RESEARCH_DATA_LAKE.md`` §"Integrity audit"):
  - per (ticker, dataset) date coverage (first/last) + row count + null rate on identity cols
  - chain completeness: chain tickers must have a non-empty ``strikes`` dataset; non-chain
    tickers must NOT (single names carry ``dailies`` only)
  - index `volume == 0` confirmation
  - split-jump scan: after back-adjustment no equity series has a registered-action-free
    split-band jump (reuses ``adjusted.detect_unregistered_splits``)
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from datetime import date
from typing import Any

import pandas as pd

from optionsr.data.adjusted import Split, detect_unregistered_splits

# Loader protocols (kept structural so tests can pass plain lambdas):
#   IvLoader(ticker, dataset, *, start, end) -> pd.DataFrame
#   BarLoader(tickers, *, start, end) -> pd.DataFrame  (MultiIndex (trade_date, ticker))
IvLoader = Callable[..., pd.DataFrame]
BarLoader = Callable[..., pd.DataFrame]

_IDENTITY_COLS = ("trade_date", "ticker")


@dataclasses.dataclass(frozen=True)
class CoverageRow:
    """Coverage stats for one (ticker, dataset)."""

    ticker: str
    dataset: str
    rows: int
    first_date: str | None
    last_date: str | None
    null_rate_identity: float  # max null fraction across identity columns


@dataclasses.dataclass(frozen=True)
class AuditFinding:
    """One non-PASS observation (a coverage gap, a chain-universe violation, a split jump)."""

    severity: str  # "RED" | "AMBER"
    category: str
    detail: str


@dataclasses.dataclass(frozen=True)
class AuditResult:
    as_of: str
    coverage: list[CoverageRow]
    findings: list[AuditFinding]
    split_scan: dict[str, int] = dataclasses.field(default_factory=dict)

    @property
    def verdict(self) -> str:
        if any(f.severity == "RED" for f in self.findings):
            return "RED"
        if any(f.severity == "AMBER" for f in self.findings):
            return "AMBER"
        return "GREEN"


def _coverage_row(df: pd.DataFrame, ticker: str, dataset: str) -> CoverageRow:
    if df.empty:
        return CoverageRow(ticker, dataset, 0, None, None, 1.0)
    null_rate = 0.0
    for col in _IDENTITY_COLS:
        if col in df.columns:
            null_rate = max(null_rate, float(df[col].isna().mean()))
        else:
            null_rate = 1.0
    td = pd.to_datetime(df["trade_date"]).dt.date
    return CoverageRow(
        ticker=ticker,
        dataset=dataset,
        rows=len(df),
        first_date=str(td.min()),
        last_date=str(td.max()),
        null_rate_identity=null_rate,
    )


def split_jump_scan(bars: pd.DataFrame, actions: dict[str, list[Split]]) -> list[AuditFinding]:
    """Flag split-band close jumps not explained by a registered corporate action."""
    findings: list[AuditFinding] = []
    for hit in detect_unregistered_splits(bars, actions):
        findings.append(
            AuditFinding(
                severity="RED",
                category="unregistered_split",
                detail=str(hit),
            )
        )
    return findings


def audit_lake(
    *,
    chain_tickers: Sequence[str],
    single_names: Sequence[str],
    index_tickers: Sequence[str],
    datasets: Sequence[str],
    start: date,
    end: date,
    load_iv: IvLoader,
    load_bars: BarLoader,
    actions: dict[str, list[Split]],
    as_of: str,
    split_scan_start: date | None = None,
    split_scan_end: date | None = None,
) -> AuditResult:
    """Run every integrity check and return a structured :class:`AuditResult`.

    All data access is via the injected ``load_iv`` / ``load_bars`` callables, so this is
    hermetic under test. ``as_of`` is passed in (callers stamp the run date) to keep the
    function deterministic.

    The split-jump scan runs on the RAW Massive bars over ``[split_scan_start,
    split_scan_end]`` (defaulting to the coverage window). It MUST cover full history —
    ORATS ``dailies`` are split-ADJUSTED and structurally blind to splits, so split
    detection only works on the raw bars and only over a window that spans the split dates.
    """
    coverage: list[CoverageRow] = []
    findings: list[AuditFinding] = []

    # --- ORATS datasets: coverage + chain-completeness -----------------------
    for ticker in chain_tickers:
        for dataset in datasets:
            df = load_iv(ticker, dataset, start=start, end=end)
            row = _coverage_row(df, ticker, dataset)
            coverage.append(row)
            if dataset == "strikes" and row.rows == 0:
                findings.append(
                    AuditFinding(
                        "RED",
                        "chain_missing",
                        f"{ticker}: chain ticker has empty 'strikes' over window",
                    )
                )
            if row.rows and row.null_rate_identity > 0:
                findings.append(
                    AuditFinding(
                        "AMBER",
                        "null_identity",
                        f"{ticker}/{dataset}: {row.null_rate_identity:.1%} null identity",
                    )
                )

    # --- single names: must carry 'dailies' (they have NO chain by construction,
    #     so we check the positive — bars present — not strikes, which the loader
    #     refuses for non-chain tickers) -------------------------------------------
    for ticker in single_names:
        dailies = load_iv(ticker, "dailies", start=start, end=end)
        if dailies.empty:
            findings.append(
                AuditFinding(
                    "AMBER",
                    "single_name_no_dailies",
                    f"{ticker}: single name missing expected 'dailies' bars",
                )
            )

    # --- indices: volume must be identically zero ----------------------------
    if index_tickers:
        idx_bars = load_bars(list(index_tickers), start=start, end=end)
        if "volume" in idx_bars.columns and (idx_bars["volume"].fillna(0) != 0).any():
            findings.append(
                AuditFinding(
                    "AMBER", "index_volume", "index bars carry non-zero volume (expected 0)"
                )
            )

    # --- split-jump scan on the RAW chain-universe equity bars, FULL history -
    #     (dailies are adjusted -> blind to splits; massive bars are raw). The scan
    #     should surface exactly the registered splits and no unregistered jumps.
    scan_start = split_scan_start or start
    scan_end = split_scan_end or end
    equity_bars = load_bars(list(chain_tickers), start=scan_start, end=scan_end)
    all_jumps = detect_unregistered_splits(equity_bars, {})
    unregistered = detect_unregistered_splits(equity_bars, actions)
    for hit in unregistered:
        findings.append(AuditFinding("RED", "unregistered_split", str(hit)))
    split_scan = {
        "jumps_total": len(all_jumps),
        "registered": len(all_jumps) - len(unregistered),
        "unregistered": len(unregistered),
    }

    return AuditResult(as_of=as_of, coverage=coverage, findings=findings, split_scan=split_scan)


def coverage_manifest(result: AuditResult) -> dict[str, Any]:
    """JSON-serialisable coverage manifest."""
    return {
        "as_of": result.as_of,
        "verdict": result.verdict,
        "split_scan": result.split_scan,
        "coverage": [dataclasses.asdict(c) for c in result.coverage],
        "findings": [dataclasses.asdict(f) for f in result.findings],
    }


def render_markdown(result: AuditResult) -> str:
    """Render the human-readable integrity report."""
    lines = [
        f"# Research Lake Integrity Audit — {result.as_of}",
        "",
        f"**Verdict: {result.verdict}**  "
        f"({len(result.coverage)} (ticker,dataset) cells, {len(result.findings)} findings)",
        "",
        "## Findings",
        "",
    ]
    if not result.findings:
        lines.append("_None — all checks pass._")
    else:
        lines.append("| Severity | Category | Detail |")
        lines.append("|---|---|---|")
        for f in result.findings:
            lines.append(f"| {f.severity} | {f.category} | {f.detail} |")
    if result.split_scan:
        ss = result.split_scan
        lines += [
            "",
            "## Split scan (raw Massive bars, full history)",
            "",
            f"- split-band jumps found: **{ss.get('jumps_total', 0)}** "
            f"(registered: {ss.get('registered', 0)}, unregistered: {ss.get('unregistered', 0)})",
            "- raw bars are the source of truth; ORATS `dailies` are adjusted (blind to splits).",
        ]
    lines += [
        "",
        "## Coverage",
        "",
        "| Ticker | Dataset | Rows | First | Last | Null(id) |",
        "|---|---|---|---|---|---|",
    ]
    for c in result.coverage:
        lines.append(
            f"| {c.ticker} | {c.dataset} | {c.rows} | {c.first_date} | {c.last_date} "
            f"| {c.null_rate_identity:.1%} |"
        )
    lines.append("")
    return "\n".join(lines)
