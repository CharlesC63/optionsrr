"""Deterministic data-coverage predicate for campaign dispositions (PR-DATA-TRUST-048).

A FAIL measured on partially-covered data is an artifact, not a falsification
(operator decision 2026-06-12; DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md). This
module answers ONE mechanical question: do a campaign's declared windows overlap
a KNOWN data gap? It is composed from two sources, both deterministic:

- the **039 runtime tripwire attrs** (``*_coverage_end`` DataFrame attrs set by
  ``optionsr.data.orats_lake``, surfaced through the campaign runner); and
- the versioned **known-gap registry** ``config/data_coverage.yaml`` (maintained
  by harvest PRs; the loop reads it, never writes it).

Fail-safe direction (LOCK-027's no-FAIL-without-power spirit, inverted for
coverage): when coverage status is UNKNOWN — the dataset appears in neither
source — the report says ``covered=True`` so the FAIL branch buries exactly as
today. Only a POSITIVELY KNOWN gap routes a FAIL to the retest queue. The
four-metric gate itself is untouched: this module changes WHERE a FAIL routes,
never WHETHER it fails.

Day counts are holiday-naive weekdays — the same convention as the cemetery's
252-trading-day moratorium arithmetic (``cemetery._add_trading_days``). The
measured NYSE-session counts live in the registry notes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

__all__ = [
    "DEFAULT_COVERAGE_REGISTRY",
    "CoverageReport",
    "load_known_gaps",
    "weekday_count",
    "window_covered",
    "windows_fully_covered",
]

DEFAULT_COVERAGE_REGISTRY = Path("config") / "data_coverage.yaml"

Window = tuple[date, date]


@dataclass(frozen=True)
class CoverageReport:
    """The deterministic coverage verdict attached to a campaign artifact.

    ``covered`` is the routing predicate: True -> the FAIL branch buries exactly
    as today (includes the UNKNOWN fail-safe); False -> FAIL-PROVISIONAL (data
    coverage) -> retest queue. ``gaps`` carries every matched gap with its
    per-window overlap; ``blind_trading_days`` is the merged weekday count of
    gap overlap per window (holiday-naive, cemetery convention).
    """

    covered: bool
    status: str  # "covered" | "gapped" | "unknown"
    dataset: str
    universe: tuple[str, ...]
    discovery_window: tuple[str, str]
    oos_window: tuple[str, str]
    gaps: list[dict[str, object]] = field(default_factory=list)
    blind_trading_days: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        """JSON-serialisable form for the campaign artifact / edge report."""
        return {
            "covered": self.covered,
            "status": self.status,
            "dataset": self.dataset,
            "universe": list(self.universe),
            "discovery_window": list(self.discovery_window),
            "oos_window": list(self.oos_window),
            "gaps": list(self.gaps),
            "blind_trading_days": dict(self.blind_trading_days),
        }


def weekday_count(start: date, end: date) -> int:
    """Inclusive weekday (Mon-Fri) count — holiday-naive, cemetery convention."""
    if end < start:
        return 0
    n = 0
    d = start
    while d <= end:
        if d.weekday() < 5:
            n += 1
        d += timedelta(days=1)
    return n


def load_known_gaps(registry_path: Path | None = None) -> list[dict[str, object]]:
    """The registry's gap entries; ``[]`` when the file is absent or empty.

    A missing registry is NOT an error: it means no gap is known, so every
    dataset resolves UNKNOWN -> covered (the conservative default that
    preserves pre-048 burial behaviour).
    """
    path = registry_path or DEFAULT_COVERAGE_REGISTRY
    if not Path(path).is_file():
        return []
    import yaml

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return []  # malformed registry == no known gaps (bury fail-safe holds;
        # the re-arm/lift direction fails CLOSED in window_covered below)
    if not isinstance(raw, dict):
        return []
    gaps = raw.get("gaps") or []
    if not isinstance(gaps, list):
        return []
    return [g for g in gaps if isinstance(g, dict)]


def _parse_date(raw: object) -> date | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _gap_applies(gap: Mapping[str, object], dataset: str, universe: Sequence[str]) -> bool:
    """Does this registry entry describe ``dataset`` for any ticker in ``universe``?"""
    if str(gap.get("status", "open")).strip().lower() == "closed":
        return False
    if str(gap.get("dataset", "")) != dataset:
        return False
    tickers = gap.get("tickers", "*")
    if tickers in ("*", None, ""):
        return True
    if isinstance(tickers, str):
        return tickers in set(universe)
    tset = {str(t) for t in tickers}
    return "*" in tset or bool(tset & set(universe))  # ["*"] is the wildcard too


def _overlap(gap_start: date | None, gap_end: date | None, window: Window) -> Window | None:
    """Intersection of [gap_start, gap_end] with ``window``; None when empty.

    An absent gap_start/gap_end is open-ended on that side (clamped to the
    window), failing safe toward a LARGER overlap.
    """
    w0, w1 = window
    lo = max(gap_start or w0, w0)
    hi = min(gap_end or w1, w1)
    if hi < lo:
        return None
    return (lo, hi)


def _merged_weekdays(intervals: list[Window]) -> int:
    """Weekday count over the UNION of intervals (no double-count on overlap)."""
    if not intervals:
        return 0
    ordered = sorted(intervals)
    merged: list[list[date]] = [[ordered[0][0], ordered[0][1]]]
    for lo, hi in ordered[1:]:
        last = merged[-1]
        if lo <= last[1] + timedelta(days=1):
            last[1] = max(last[1], hi)
        else:
            merged.append([lo, hi])
    return sum(weekday_count(lo, hi) for lo, hi in merged)


def windows_fully_covered(
    spec_dataset: str,
    universe: Sequence[str],
    discovery_window: Window,
    oos_window: Window,
    *,
    registry_path: Path | None = None,
    runtime_coverage_end: Mapping[str, object] | None = None,
) -> CoverageReport:
    """The coverage predicate: deterministic, documented, fail-safe-to-covered.

    Composes (a) the known-gap registry and (b) the 039 runtime tripwire attrs
    (``runtime_coverage_end``: attr name -> ISO date, e.g.
    ``{"iv_fcst_ratio_coverage_end": "2025-04-30"}`` — a coverage end EARLIER
    than a window's end is a blind tail on that window). Returns a
    :class:`CoverageReport`; ``covered=True`` for both the fully-covered and
    the UNKNOWN case (the conservative default — bury), ``covered=False`` only
    on a positively known gap overlap.
    """
    windows = {"discovery": discovery_window, "oos": oos_window}
    matched: list[dict[str, object]] = []
    per_window: dict[str, list[Window]] = {name: [] for name in windows}

    for gap in load_known_gaps(registry_path):
        if not _gap_applies(gap, spec_dataset, universe):
            continue
        g0 = _parse_date(gap.get("gap_start"))
        g1 = _parse_date(gap.get("gap_end"))
        overlaps: dict[str, list[str]] = {}
        for name, window in windows.items():
            ov = _overlap(g0, g1, window)
            if ov is None:
                continue
            per_window[name].append(ov)
            overlaps[name] = [ov[0].isoformat(), ov[1].isoformat()]
        if overlaps:
            matched.append(
                {
                    "id": str(gap.get("id", "")),
                    "dataset": spec_dataset,
                    "source": str(gap.get("source", "registry")),
                    "gap_start": gap.get("gap_start"),
                    "gap_end": gap.get("gap_end"),
                    "overlap": overlaps,
                }
            )

    saw_runtime_attr = False
    for attr, raw_end in (runtime_coverage_end or {}).items():
        end = _parse_date(raw_end)
        if end is None:
            continue
        saw_runtime_attr = True
        overlaps = {}
        for name, window in windows.items():
            if end >= window[1]:
                continue
            blind_lo = max(end + timedelta(days=1), window[0])
            ov = _overlap(blind_lo, None, window)
            if ov is None:
                continue
            per_window[name].append(ov)
            overlaps[name] = [ov[0].isoformat(), ov[1].isoformat()]
        if overlaps:
            matched.append(
                {
                    "id": f"runtime:{attr}",
                    "dataset": spec_dataset,
                    "source": "039 tripwire (runtime DataFrame attr)",
                    "gap_start": (end + timedelta(days=1)).isoformat(),
                    "gap_end": None,
                    "overlap": overlaps,
                }
            )

    blind = {name: _merged_weekdays(per_window[name]) for name in windows}
    if matched:
        status = "gapped"
    elif saw_runtime_attr or any(
        _gap_applies(g, spec_dataset, universe) for g in load_known_gaps(registry_path)
    ):
        status = "covered"
    else:
        status = "unknown"  # fail-safe: treated as covered -> bury (pre-048 behaviour)

    return CoverageReport(
        covered=not matched,
        status=status,
        dataset=spec_dataset,
        universe=tuple(universe),
        discovery_window=(discovery_window[0].isoformat(), discovery_window[1].isoformat()),
        oos_window=(oos_window[0].isoformat(), oos_window[1].isoformat()),
        gaps=matched,
        blind_trading_days=blind,
    )


def window_covered(
    datasets: Sequence[str],
    universe: Sequence[str],
    window: Window,
    *,
    registry_path: Path | None = None,
) -> bool:
    """True when the registry POSITIVELY covers ``window`` for ALL ``datasets``.

    This is the retest-condition / lift check ("coverage_end >= oos_end"): a
    retest-queue entry or cemetery lift re-arms exactly when the gaps that
    parked it are closed in the CURRENT registry (harvest PRs close them).

    Unlike :func:`windows_fully_covered` (whose UNKNOWN fails safe toward
    BURY), this direction fails CLOSED: a dataset the registry has never
    described — including every entry parked on a runtime-tripwire-only gap,
    and the missing/malformed-registry case — is NOT covered, so the edge
    stays parked and a lift stays inert until a harvest/operator PR records
    the dataset in the registry. The registry is the re-arm instrument;
    nothing re-arms by silence.
    """
    gaps = load_known_gaps(registry_path)
    known_datasets = {str(g.get("dataset", "")) for g in gaps}
    for dataset in datasets:
        if dataset not in known_datasets:
            return False  # fail-closed: re-arm requires the registry to know it
        for gap in gaps:
            if not _gap_applies(gap, dataset, universe):
                continue
            if _overlap(_parse_date(gap.get("gap_start")), _parse_date(gap.get("gap_end")), window):
                return False
    return True
