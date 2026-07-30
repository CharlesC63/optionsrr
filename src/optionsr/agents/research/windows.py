"""Auto-derive discovery/OOS windows from the coverage registry (P2.5, R9+R10).

The standing loop must NOT mine hardcoded date windows: it derives them from the
data it actually has, and it enforces the embargo inequalities in CODE so a
window that would leak a label across the discovery/OOS boundary — or reach past
the end of coverage — can never run.

Sources (binding):
- ``config/data_coverage.yaml`` ``datasets:`` block — the per-dataset
  ``coverage_start`` / ``coverage_end`` stamps. These stamps ARE the mirror of
  the strikes / iv_surface coverage manifests
  (``orats/_manifests/{strikes,iv_surface}_universe.parquet``): each is
  re-stamped by the evidence PR of the derivation/top-up that advanced the
  manifest edge (see the YAML header + the ``iv_surface`` / ``strikes`` notes).
  The loop reads this file; it never writes it.

R10 — embargo between discovery and OOS (code-checked inequalities, not
conventions):

    OOS_start  - discovery_end  >= max_label_horizon        (no label leaks discovery -> OOS)
    coverage_end - OOS_end      >= max_label_horizon        (no OOS label reaches past coverage)

where ``max_label_horizon`` is the WORST CASE a generated spec can carry:
``MAX_TARGET_DTE_HIGH`` (the constitutional ceiling on a generated edge's expiry
band, enforced at generation admission) + ``MANAGEMENT_HOLD_BUFFER_DAYS`` (the
management runway a deck can hold past nominal expiry — GTC ladders / ATR
scale-outs / credit buybacks / expiry-week exits, LOCK-034 D6). Calendar days
throughout: ``target_dte`` is calendar-DTE, and a calendar-day embargo is the
conservative bound (>= the trading-day requirement).

Fail-LOUD (binding): an unreadable / malformed registry, a missing required
dataset stamp, or a coverage span too short to fit the windows RAISES
:class:`WindowDerivationError`. There is NO fall-back to stale hardcoded
windows — a loop that cannot honestly derive a window must not run.

Env overrides may remain (``RESEARCH_DISCOVERY_START`` / ``_DISCOVERY_END`` /
``RESEARCH_OOS_START`` / ``_OOS_END``) but are validated by the SAME
inequalities (and must lie within coverage); a partial override set (some but
not all four) is a fail-LOUD config error.

The OOS span itself is an EMPIRICAL PARAMETER, not code (LOCK-052 D4.2; the
1-year confirmatory window is on the D4.5 under-review register): it is read
FAIL-LOUD from ``config/research_windows.yaml`` (``oos_span_days``) via
:func:`optionsr.lib.afml.research_windows.load_oos_span_days` — the retired
``DEFAULT_OOS_SPAN_DAYS = 365`` code literal has no successor literal here. A
missing/malformed config raises :class:`WindowDerivationError`; there is no
hardcoded fallback, for exactly the same reason there is no stale-window
fallback.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from optionsr.lib.afml.research_windows import (
    RESEARCH_WINDOWS_CONFIG_PATH,
    ResearchWindowsConfigError,
    load_oos_span_days,
)

__all__ = [
    "MANAGEMENT_HOLD_BUFFER_DAYS",
    "MAX_LABEL_HORIZON_DAYS",
    "MAX_TARGET_DTE_HIGH",
    "DEFAULT_BINDING_DATASETS",
    "DatasetCoverage",
    "Windows",
    "WindowDerivationError",
    "derive_windows",
    "load_dataset_coverage",
    "oos_span_days_in_force",
    "resolve_windows",
    "validate_windows",
]

# --- label-horizon ceiling (R10) ---------------------------------------------

#: Constitutional ceiling on a generated edge's expiry band, in calendar DTE.
#: The H3 position book tops out at "30-45(-60) DTE" (docs/sleeves/catalog.md),
#: so 60 is the widest expiry any generated spec may pre-register; the generation
#: admission gate (``generated_hypothesis.validate_generated_proposal``) rejects a
#: ``target_dte_high`` above this so the loop's window embargo can never be
#: silently under-sized by a spec that reaches further than the reserved buffer.
MAX_TARGET_DTE_HIGH: int = 60

#: Management runway a deck may hold PAST nominal expiry before the position is
#: fully closed (GTC entry ladders, ATR scale-outs, credit buybacks, expiry-week
#: exits — LOCK-034 D6). Added on top of the expiry ceiling so the embargo covers
#: the whole label, entry through management close, plus the t+1 entry shift (R9).
MANAGEMENT_HOLD_BUFFER_DAYS: int = 5

#: The worst-case label horizon, in CALENDAR days. Both R10 inequalities use it.
MAX_LABEL_HORIZON_DAYS: int = MAX_TARGET_DTE_HIGH + MANAGEMENT_HOLD_BUFFER_DAYS

#: The datasets whose coverage intersection bounds the standing loop's windows:
#: the make-do go-forward trigger surface (``iv_surface``), the chain the sims
#: price against (``strikes``), and the bars behind the system-score primaries
#: (``bars``). Per-dataset gaps in the FROZEN legacy datasets (cores/summaries)
#: are handled downstream by the per-campaign coverage report (data_coverage.py),
#: not by the window bounds.
DEFAULT_BINDING_DATASETS: tuple[str, ...] = ("iv_surface", "strikes", "bars")


def oos_span_days_in_force(config_path: Path | str | None = None) -> int:
    """The confirmatory OOS span (calendar days) currently in force — from config.

    This replaces the retired ``DEFAULT_OOS_SPAN_DAYS = 365`` code literal: the
    span is an empirical parameter (LOCK-052 D4.2; the 1-year confirmatory
    window is UNDER REVIEW per D4.5), so it lives in
    ``config/research_windows.yaml`` and is read FAIL-LOUD. Config errors are
    translated to :class:`WindowDerivationError` — a loop that cannot honestly
    resolve its window span must not run, exactly as it must not run on a
    stale hardcoded window (R10).
    """
    try:
        return load_oos_span_days(config_path)
    except ResearchWindowsConfigError as exc:
        raise WindowDerivationError(
            f"cannot resolve oos_span_days from "
            f"{config_path if config_path is not None else RESEARCH_WINDOWS_CONFIG_PATH}: {exc}"
        ) from exc


class WindowDerivationError(RuntimeError):
    """The windows cannot be honestly derived/validated — the loop must not run.

    Raised on an unreadable/malformed coverage registry, a missing required
    dataset stamp, a coverage span too short to fit the windows, or an env
    override that violates the R10 inequalities / coverage bounds. There is no
    stale-window fall-back by design (P2.5 / RESEARCH_COMPLETE R10).
    """


@dataclass(frozen=True)
class DatasetCoverage:
    """One dataset's ``[coverage_start, coverage_end]`` stamp from the registry."""

    dataset: str
    coverage_start: date
    coverage_end: date


@dataclass(frozen=True)
class Windows:
    """A derived (or validated) discovery/OOS window pair with its provenance."""

    discovery: tuple[date, date]
    oos: tuple[date, date]
    coverage_start: date
    coverage_end: date
    horizon_days: int
    binding_datasets: tuple[str, ...]
    source: str  # "derived" | "env-override"

    def as_dict(self) -> dict[str, object]:
        return {
            "discovery_window": [self.discovery[0].isoformat(), self.discovery[1].isoformat()],
            "oos_window": [self.oos[0].isoformat(), self.oos[1].isoformat()],
            "coverage_start": self.coverage_start.isoformat(),
            "coverage_end": self.coverage_end.isoformat(),
            "horizon_days": self.horizon_days,
            "binding_datasets": list(self.binding_datasets),
            "source": self.source,
        }


def _parse_date(raw: object, *, where: str) -> date:
    text = str(raw).strip()
    try:
        return date.fromisoformat(text[:10])
    except (ValueError, TypeError) as exc:
        raise WindowDerivationError(f"{where}: unparseable date {raw!r}") from exc


def load_dataset_coverage(
    registry_path: Path | str,
    *,
    binding_datasets: tuple[str, ...] = DEFAULT_BINDING_DATASETS,
) -> dict[str, DatasetCoverage]:
    """Read the registry ``datasets:`` block for the binding datasets (fail-LOUD).

    Unlike ``data_coverage.load_known_gaps`` (which fails SOFT because a missing
    gap registry legitimately means "no known gap"), window derivation fails
    LOUD: a registry we cannot read, or that lacks a required dataset stamp,
    means we cannot honestly bound a window — and R10 forbids a stale fall-back.

    Raises:
        WindowDerivationError: file missing/unreadable/malformed, ``datasets:``
            block absent, a binding dataset missing, or a stamp unparseable /
            inverted (start > end).
    """
    path = Path(registry_path)
    if not path.is_file():
        raise WindowDerivationError(
            f"coverage registry {path} is missing — cannot derive windows (R10: no "
            f"stale-window fall-back)"
        )
    import yaml

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise WindowDerivationError(
            f"coverage registry {path} is unreadable/malformed: {exc}"
        ) from exc
    if not isinstance(raw, dict):
        raise WindowDerivationError(f"coverage registry {path} is not a mapping")
    datasets = raw.get("datasets")
    if not isinstance(datasets, dict) or not datasets:
        raise WindowDerivationError(
            f"coverage registry {path} has no non-empty 'datasets:' block — cannot bound windows"
        )

    out: dict[str, DatasetCoverage] = {}
    for name in binding_datasets:
        block = datasets.get(name)
        if not isinstance(block, dict):
            raise WindowDerivationError(
                f"coverage registry {path}: binding dataset {name!r} missing from 'datasets:' "
                f"block (present: {sorted(datasets)})"
            )
        if "coverage_start" not in block or "coverage_end" not in block:
            raise WindowDerivationError(
                f"coverage registry {path}: dataset {name!r} missing coverage_start/coverage_end"
            )
        start = _parse_date(block["coverage_start"], where=f"{name}.coverage_start")
        end = _parse_date(block["coverage_end"], where=f"{name}.coverage_end")
        if start > end:
            raise WindowDerivationError(
                f"coverage registry {path}: dataset {name!r} has coverage_start {start} > "
                f"coverage_end {end}"
            )
        out[name] = DatasetCoverage(dataset=name, coverage_start=start, coverage_end=end)
    return out


def _intersect_coverage(
    coverage: Mapping[str, DatasetCoverage],
    binding_datasets: tuple[str, ...],
) -> tuple[date, date]:
    """Intersect the binding datasets' coverage; fail-LOUD if empty/absent."""
    if not binding_datasets:
        raise WindowDerivationError("no binding datasets given for coverage intersection")
    missing = [d for d in binding_datasets if d not in coverage]
    if missing:
        raise WindowDerivationError(f"coverage missing for binding datasets {missing}")
    start = max(coverage[d].coverage_start for d in binding_datasets)
    end = min(coverage[d].coverage_end for d in binding_datasets)
    if start >= end:
        raise WindowDerivationError(
            f"binding-dataset coverage intersection is empty/degenerate: "
            f"start {start} >= end {end} (datasets {list(binding_datasets)})"
        )
    return start, end


def validate_windows(
    discovery: tuple[date, date],
    oos: tuple[date, date],
    *,
    coverage_start: date,
    coverage_end: date,
    horizon_days: int = MAX_LABEL_HORIZON_DAYS,
) -> None:
    """Assert the R10 inequalities + basic ordering + within-coverage (fail-LOUD).

    Checks (all code-enforced):
      * each window is ordered (start <= end);
      * discovery precedes OOS with an embargo:
        ``OOS_start - discovery_end >= horizon_days``;
      * a tail buffer past OOS: ``coverage_end - OOS_end >= horizon_days``;
      * both windows lie within ``[coverage_start, coverage_end]``.

    Raises:
        WindowDerivationError: any check fails.
    """
    d0, d1 = discovery
    o0, o1 = oos
    if d0 > d1:
        raise WindowDerivationError(f"discovery window is inverted: {d0} > {d1}")
    if o0 > o1:
        raise WindowDerivationError(f"OOS window is inverted: {o0} > {o1}")
    if d0 < coverage_start:
        raise WindowDerivationError(
            f"discovery_start {d0} precedes coverage_start {coverage_start}"
        )
    if o1 > coverage_end:
        raise WindowDerivationError(f"OOS_end {o1} exceeds coverage_end {coverage_end}")
    if not d1 < o0:
        raise WindowDerivationError(
            f"discovery must end strictly before OOS starts (disjoint #113): "
            f"discovery_end {d1} vs OOS_start {o0}"
        )
    embargo = (o0 - d1).days
    if embargo < horizon_days:
        raise WindowDerivationError(
            f"R10 embargo violated: OOS_start - discovery_end = {embargo}d "
            f"< max label horizon {horizon_days}d (discovery_end {d1}, OOS_start {o0})"
        )
    tail = (coverage_end - o1).days
    if tail < horizon_days:
        raise WindowDerivationError(
            f"R10 tail buffer violated: coverage_end - OOS_end = {tail}d "
            f"< max label horizon {horizon_days}d (OOS_end {o1}, coverage_end {coverage_end})"
        )


def derive_windows(
    coverage: Mapping[str, DatasetCoverage],
    *,
    binding_datasets: tuple[str, ...] = DEFAULT_BINDING_DATASETS,
    horizon_days: int = MAX_LABEL_HORIZON_DAYS,
    oos_span_days: int | None = None,
    min_discovery_days: int = 180,
) -> Windows:
    """Derive R10-valid discovery/OOS windows from the coverage intersection.

    Layout (recent OOS, long discovery history)::

        coverage_start .......... discovery ......<embargo>.. OOS ..<tail>.. coverage_end

    * ``OOS_end   = coverage_end - horizon``      (tail buffer, R10 #2)
    * ``OOS_start = OOS_end - oos_span + 1 day``  (fixed recent confirmation window)
    * ``discovery_end   = OOS_start - horizon - 1 day``  (embargo, R10 #1)
    * ``discovery_start = coverage_start``        (all available history)

    ``oos_span_days=None`` (the standing-loop path) resolves the span from
    ``config/research_windows.yaml`` via :func:`oos_span_days_in_force` —
    FAIL-LOUD, no code-literal fallback (LOCK-052 D4.2). An explicit integer is
    honoured as given (study drivers that pre-register their own span).

    Raises:
        WindowDerivationError: the span config is missing/invalid, or the
            coverage span cannot fit a positive OOS span, the embargo, the
            tail, and at least ``min_discovery_days`` of discovery. The derived
            windows are re-validated before return.
    """
    if horizon_days < 0:
        raise WindowDerivationError(f"horizon_days must be >= 0, got {horizon_days}")
    if oos_span_days is None:
        oos_span_days = oos_span_days_in_force()
    if oos_span_days <= 0:
        raise WindowDerivationError(f"oos_span_days must be > 0, got {oos_span_days}")
    cov_start, cov_end = _intersect_coverage(coverage, binding_datasets)

    oos_end = cov_end - timedelta(days=horizon_days)
    oos_start = oos_end - timedelta(days=oos_span_days - 1)
    discovery_end = oos_start - timedelta(days=horizon_days + 1)
    discovery_start = cov_start

    if discovery_end <= discovery_start:
        raise WindowDerivationError(
            f"coverage span [{cov_start} .. {cov_end}] too short to fit an OOS span of "
            f"{oos_span_days}d + 2xhorizon ({horizon_days}d): discovery_end {discovery_end} "
            f"<= discovery_start {discovery_start}"
        )
    discovery_days = (discovery_end - discovery_start).days
    if discovery_days < min_discovery_days:
        raise WindowDerivationError(
            f"derived discovery window is only {discovery_days}d (< min {min_discovery_days}d): "
            f"coverage span [{cov_start} .. {cov_end}] is too short for a "
            f"{oos_span_days}d OOS + 2x{horizon_days}d embargo/tail. Advance the mirrors or "
            f"shorten oos_span_days via config - the loop refuses to mine a thin window."
        )

    discovery = (discovery_start, discovery_end)
    oos = (oos_start, oos_end)
    # Defence in depth: the derived layout must pass the same validator env
    # overrides face.
    validate_windows(
        discovery,
        oos,
        coverage_start=cov_start,
        coverage_end=cov_end,
        horizon_days=horizon_days,
    )
    return Windows(
        discovery=discovery,
        oos=oos,
        coverage_start=cov_start,
        coverage_end=cov_end,
        horizon_days=horizon_days,
        binding_datasets=tuple(binding_datasets),
        source="derived",
    )


_ENV_KEYS = (
    "RESEARCH_DISCOVERY_START",
    "RESEARCH_DISCOVERY_END",
    "RESEARCH_OOS_START",
    "RESEARCH_OOS_END",
)


def resolve_windows(
    registry_path: Path | str,
    *,
    env: Mapping[str, str] | None = None,
    binding_datasets: tuple[str, ...] = DEFAULT_BINDING_DATASETS,
    horizon_days: int = MAX_LABEL_HORIZON_DAYS,
    oos_span_days: int | None = None,
    min_discovery_days: int = 180,
) -> Windows:
    """Resolve the loop's windows: env override (validated) else derived (validated).

    Env override policy (RESEARCH_COMPLETE R10 — "env overrides may remain but
    must be validated by the same inequalities"): if ALL FOUR ``RESEARCH_*``
    window vars are set they are validated against the SAME R10 inequalities and
    coverage bounds; a PARTIAL set (some but not all four) is a fail-LOUD config
    error (a half-derived / half-overridden window could silently break the
    embargo). No env vars -> auto-derive.

    ``oos_span_days=None`` resolves the span from
    ``config/research_windows.yaml`` (fail-LOUD) inside :func:`derive_windows`;
    an env override supplies its own explicit window and does not read the span
    config at all.

    Raises:
        WindowDerivationError: coverage unreadable, span config
            missing/invalid on the derivation path, override invalid/partial,
            or derivation impossible.
    """
    env = os.environ if env is None else env
    coverage = load_dataset_coverage(registry_path, binding_datasets=binding_datasets)
    cov_start, cov_end = _intersect_coverage(coverage, binding_datasets)

    present = [k for k in _ENV_KEYS if str(env.get(k, "")).strip()]
    if present and len(present) != len(_ENV_KEYS):
        missing = [k for k in _ENV_KEYS if k not in present]
        raise WindowDerivationError(
            f"partial window env override: set {present} but not {missing}. Set ALL FOUR "
            f"{list(_ENV_KEYS)} to override, or NONE to auto-derive (R10: no half-override)."
        )
    if present:
        discovery = (
            _parse_date(env["RESEARCH_DISCOVERY_START"], where="RESEARCH_DISCOVERY_START"),
            _parse_date(env["RESEARCH_DISCOVERY_END"], where="RESEARCH_DISCOVERY_END"),
        )
        oos = (
            _parse_date(env["RESEARCH_OOS_START"], where="RESEARCH_OOS_START"),
            _parse_date(env["RESEARCH_OOS_END"], where="RESEARCH_OOS_END"),
        )
        validate_windows(
            discovery,
            oos,
            coverage_start=cov_start,
            coverage_end=cov_end,
            horizon_days=horizon_days,
        )
        return Windows(
            discovery=discovery,
            oos=oos,
            coverage_start=cov_start,
            coverage_end=cov_end,
            horizon_days=horizon_days,
            binding_datasets=tuple(binding_datasets),
            source="env-override",
        )

    return derive_windows(
        coverage,
        binding_datasets=binding_datasets,
        horizon_days=horizon_days,
        oos_span_days=oos_span_days,
        min_discovery_days=min_discovery_days,
    )
