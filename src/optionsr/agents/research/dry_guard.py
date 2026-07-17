"""Mine-until-dry tick guard (P3.1 arming build, HANDOFF §SESSION-9 amendment 2).

The operator ruled (2026-07-16): the dataset is frozen until a future bulk
purchase, and the standing loop runs **daily** against the frozen window until
the novelty well runs dry. This SUPERSEDES the plain no-new-data guard from
RESEARCH_COMPLETE P3.1 ("coverage not advanced -> SKIPPED"). A scheduled tick
SKIPs only when BOTH hold:

(a) **coverage has NOT advanced** since the last RECORDED cycle's as-of —
    compared against the durable record of the last completed cycle (a cycle
    ledger row's ``coverage_asof`` token, falling back to the newest prereg
    record's Committed date for pre-token history), NEVER against the vendor
    mirror edge; and
(b) the last :data:`DRY_CYCLES_REQUIRED` (3) CONSECUTIVE completed cycles
    admitted ZERO novel hypotheses (post-dedup/cemetery/alias), all recorded
    against the SAME coverage fingerprint as today's.

When both hold the tick logs disposition :data:`SKIPPED_DRY` (a NEW
disposition, distinct from the preflight ``SKIPPED`` and the flock
``SKIPPED_LOCKED``) and exits cleanly. Any coverage advance re-opens ticks
(and the P3.4 retest lifts fire through their own existing machinery — not
rebuilt here).

Failure direction: toward RUNNING. Multiplicity honesty is the brake, not the
gate — every run still increments the trial manifests and DSR deflates against
them (LOCK-035 family counts bind). A skip therefore requires POSITIVE
knowledge of both conditions: legacy ledger rows without the tokens, a missing
prereg history, or an un-fingerprinted bootstrap state all resolve to RUN.
Only the coverage registry itself is fail-LOUD (P2.5): a tick that cannot read
``config/data_coverage.yaml`` must not run at all, because window derivation
would fail on the same file.

Durable row schema (P3.2 ledger, backward-compatible): completed-cycle rows
carry two ``key=value`` tokens INSIDE the existing 8-column ``detail`` cell —
``coverage_asof=<fingerprint>`` and ``novel_admits=<n>`` — serialized by
:func:`optionsr.agents.research.cycle_ledger.append_cycle_ledger_row` from the
optional :class:`~optionsr.agents.research.cycle_ledger.CycleLedgerRow` fields
of the same names. Existing rows simply lack the tokens and are never counted
toward dryness (fail-open to RUN).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from optionsr.agents.research.windows import load_dataset_coverage

__all__ = [
    "DRY_CYCLES_REQUIRED",
    "SKIPPED_DRY",
    "CompletedCycleRecord",
    "DryGuardDecision",
    "coverage_advanced",
    "evaluate_dry_guard",
    "fingerprint_token",
    "parse_fingerprint_token",
    "read_completed_cycle_records",
    "read_coverage_fingerprint",
]

#: Amendment-2 dry threshold: consecutive completed zero-novel cycles required
#: (together with no coverage advance) before a tick may park as SKIPPED_DRY.
DRY_CYCLES_REQUIRED = 3

#: The new P3.2 disposition for an amendment-2 parked tick. Distinct from the
#: preflight "SKIPPED" (not armed / kill / cap / monthly rail) and the flock
#: "SKIPPED_LOCKED" (another tick already running).
SKIPPED_DRY = "SKIPPED_DRY"

#: Coverage fingerprint: dataset -> (coverage_start, coverage_end).
Fingerprint = dict[str, tuple[date, date]]

_TOKEN_COVERAGE = re.compile(r"coverage_asof=([^;|]+)")
_TOKEN_NOVEL = re.compile(r"novel_admits=(\d+)")
_PREREG_COMMITTED = re.compile(r"\*\*Committed:\*\*\s*(\d{4}-\d{2}-\d{2})")

#: Ledger dispositions that can never be a completed-cycle record even if a
#: future writer accidentally attaches both tokens (belt-and-suspenders; the
#: primary filter is token presence — see :func:`read_completed_cycle_records`).
_NEVER_COMPLETED = frozenset({"SKIPPED_LOCKED", SKIPPED_DRY, "CRASHED", "HALTED"})


@dataclass(frozen=True)
class CompletedCycleRecord:
    """One completed-cycle ledger row bearing the amendment-2 tokens."""

    ts: str
    cid: str
    disposition: str
    coverage_asof: str
    novel_admits: int


@dataclass(frozen=True)
class DryGuardDecision:
    """The guard's verdict for one scheduled tick."""

    run: bool
    reason: str
    #: Today's coverage fingerprint token — the RUN tick's row records it so the
    #: NEXT tick has a positive baseline to compare against.
    coverage_token: str
    #: True/False when positively established; None on bootstrap (no baseline).
    coverage_advanced: bool | None
    consecutive_zero_novel: int
    baseline: str


def read_coverage_fingerprint(registry_path: Path | str) -> Fingerprint:
    """Read the registry ``datasets:`` stamps into a coverage fingerprint.

    The P2.5 binding datasets (iv_surface/strikes/bars) are read through
    :func:`windows.load_dataset_coverage` and therefore FAIL-LOUD
    (:class:`WindowDerivationError`) on a missing/unreadable registry or a
    missing/inverted stamp — exactly the file the window derivation would fail
    on. Any ADDITIONAL dataset that carries both stamps is included fail-soft
    (a new stamped dataset landing in the registry IS a coverage advance and
    must re-open ticks; a malformed extra stamp is ignored rather than fatal).
    """
    path = Path(registry_path)
    binding = load_dataset_coverage(path)  # fail-LOUD on the binding three
    fingerprint: Fingerprint = {
        name: (cov.coverage_start, cov.coverage_end) for name, cov in binding.items()
    }

    import yaml

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):  # pragma: no cover - load_dataset_coverage read it
        return fingerprint
    datasets = raw.get("datasets") if isinstance(raw, dict) else None
    if not isinstance(datasets, dict):
        return fingerprint
    for name, block in datasets.items():
        if name in fingerprint or not isinstance(block, dict):
            continue
        try:
            start = date.fromisoformat(str(block["coverage_start"]).strip()[:10])
            end = date.fromisoformat(str(block["coverage_end"]).strip()[:10])
        except (KeyError, ValueError, TypeError):
            continue  # fail-soft: an unstamped extra dataset is not fingerprintable
        if start <= end:
            fingerprint[str(name)] = (start, end)
    return fingerprint


def fingerprint_token(fingerprint: Fingerprint) -> str:
    """Serialize a fingerprint for the ledger detail cell (sorted, delimiter-safe)."""
    return ",".join(
        f"{name}:{span[0].isoformat()}..{span[1].isoformat()}"
        for name, span in sorted(fingerprint.items())
    )


def parse_fingerprint_token(token: str) -> Fingerprint:
    """Inverse of :func:`fingerprint_token`; raises ``ValueError`` on malformed input."""
    fingerprint: Fingerprint = {}
    for part in token.strip().split(","):
        if not part:
            continue
        name, _, span = part.partition(":")
        start_raw, sep, end_raw = span.partition("..")
        if not name or not sep:
            raise ValueError(f"malformed fingerprint part {part!r}")
        fingerprint[name.strip()] = (
            date.fromisoformat(start_raw.strip()),
            date.fromisoformat(end_raw.strip()),
        )
    if not fingerprint:
        raise ValueError(f"empty fingerprint token {token!r}")
    return fingerprint


def coverage_advanced(current: Fingerprint, recorded: Fingerprint) -> bool:
    """True when ANY dataset's coverage EXPANDED vs the recorded baseline.

    An advance is: a newly stamped dataset, an earlier ``coverage_start`` (deep
    backfill — the 2007 strikes/iv_surface window was exactly this), or a later
    ``coverage_end`` (mirror top-up). A removed or narrowed dataset is NOT an
    advance (nothing new to mine).
    """
    for name, (start, end) in current.items():
        if name not in recorded:
            return True
        rec_start, rec_end = recorded[name]
        if start < rec_start or end > rec_end:
            return True
    return False


def _split_ledger_row(line: str) -> list[str] | None:
    """Split one markdown ledger row into its 8 cells; None for non-row lines."""
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return None
    # Cells are pipe-delimited; cell content escapes pipes as ``\|`` (cycle_ledger._escape).
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", stripped)[1:-1]]
    if len(cells) != 8:
        return None
    if cells[0] in ("ts_utc", "---") or set(cells[0]) <= {"-"}:
        return None  # header / separator rows
    return cells


def read_completed_cycle_records(ledger_path: Path | str) -> list[CompletedCycleRecord]:
    """Completed-cycle records from the P3.2 ledger, oldest -> newest.

    A row counts as a completed cycle iff its detail cell carries BOTH
    amendment-2 tokens (``coverage_asof=`` and ``novel_admits=``) — the writer
    attaches them only when a cycle genuinely ran to a disposition (including
    the loop's own ``skipped_*``-stage outcomes, which ARE completed
    zero-novel cycles) — and its disposition is not in the never-completed set
    (SKIPPED_LOCKED / SKIPPED_DRY / CRASHED / HALTED). Legacy token-less rows
    are ignored, which fails open toward RUN.
    """
    path = Path(ledger_path)
    if not path.is_file():
        return []
    records: list[CompletedCycleRecord] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = _split_ledger_row(line)
        if cells is None:
            continue
        ts, cid, _admits, _halts, _budget, disposition, event, detail = cells
        if event != "cycle_tick" or disposition in _NEVER_COMPLETED:
            continue
        coverage_match = _TOKEN_COVERAGE.search(detail)
        novel_match = _TOKEN_NOVEL.search(detail)
        if coverage_match is None or novel_match is None:
            continue
        records.append(
            CompletedCycleRecord(
                ts=ts,
                cid=cid,
                disposition=disposition,
                coverage_asof=coverage_match.group(1).strip(),
                novel_admits=int(novel_match.group(1)),
            )
        )
    return records


def _newest_prereg_committed(prereg_dir: Path | str) -> date | None:
    """The newest ``**Committed:**`` date across prereg records; None when absent.

    Transitional baseline for history that predates the ledger tokens: the last
    recorded cycle before this guard shipped is the 2026-07-10 one, visible
    only through its prereg record (the production CYCLES_LEDGER.md was empty
    at build time — P3.2 landed after that cycle ran).
    """
    root = Path(prereg_dir)
    if not root.is_dir():
        return None
    newest: date | None = None
    for path in sorted(root.glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for match in _PREREG_COMMITTED.finditer(text):
            try:
                committed = date.fromisoformat(match.group(1))
            except ValueError:
                continue
            if newest is None or committed > newest:
                newest = committed
    return newest


def _registry_last_updated(registry_path: Path | str) -> date | None:
    """The registry's top-level ``last_updated`` stamp; None when absent/unparseable."""
    import yaml

    try:
        raw = yaml.safe_load(Path(registry_path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    if not isinstance(raw, dict):
        return None
    try:
        return date.fromisoformat(str(raw.get("last_updated", "")).strip()[:10])
    except ValueError:
        return None


def evaluate_dry_guard(
    *,
    registry_path: Path | str,
    ledger_path: Path | str,
    prereg_dir: Path | str,
    dry_cycles_required: int = DRY_CYCLES_REQUIRED,
) -> DryGuardDecision:
    """Evaluate the amendment-2 two-condition guard for one scheduled tick.

    Raises :class:`WindowDerivationError` when the coverage registry is
    unreadable (fail-LOUD, P2.5 — the same tick could not derive windows
    either). Every OTHER uncertainty fails open toward RUN.
    """
    current = read_coverage_fingerprint(registry_path)
    token = fingerprint_token(current)
    records = read_completed_cycle_records(ledger_path)

    advanced: bool | None
    if records:
        last = records[-1]
        try:
            recorded_fp = parse_fingerprint_token(last.coverage_asof)
        except ValueError:
            advanced = None
            baseline = f"ledger row {last.cid} @ {last.ts} (malformed coverage_asof token)"
        else:
            advanced = coverage_advanced(current, recorded_fp)
            baseline = f"ledger row {last.cid} @ {last.ts}"
    else:
        committed = _newest_prereg_committed(prereg_dir)
        last_updated = _registry_last_updated(registry_path)
        if committed is None:
            advanced = None
            baseline = "no recorded cycle (ledger tokens absent, no prereg records)"
        elif last_updated is None:
            advanced = None
            baseline = (
                f"prereg committed {committed.isoformat()} "
                "(registry last_updated absent/unparseable)"
            )
        else:
            advanced = last_updated > committed
            baseline = (
                f"prereg committed {committed.isoformat()} vs registry "
                f"last_updated {last_updated.isoformat()} (pre-token fallback)"
            )

    streak = 0
    for record in reversed(records):
        if record.novel_admits == 0 and record.coverage_asof == token:
            streak += 1
        else:
            break

    if advanced is None:
        return DryGuardDecision(
            run=True,
            reason=f"no positive coverage baseline ({baseline}) — first tick RUNS (fail-open)",
            coverage_token=token,
            coverage_advanced=None,
            consecutive_zero_novel=streak,
            baseline=baseline,
        )
    if advanced:
        return DryGuardDecision(
            run=True,
            reason=f"coverage advanced since {baseline} — mine the new window",
            coverage_token=token,
            coverage_advanced=True,
            consecutive_zero_novel=streak,
            baseline=baseline,
        )
    if streak < dry_cycles_required:
        return DryGuardDecision(
            run=True,
            reason=(
                f"coverage unchanged since {baseline} but only {streak}/"
                f"{dry_cycles_required} consecutive zero-novel cycles — mine until dry "
                "(SESSION-9 amendment 2)"
            ),
            coverage_token=token,
            coverage_advanced=False,
            consecutive_zero_novel=streak,
            baseline=baseline,
        )
    return DryGuardDecision(
        run=False,
        reason=(
            f"coverage unchanged since {baseline} AND last {streak} completed cycles "
            f"admitted zero novel hypotheses (threshold {dry_cycles_required}) — "
            "novelty well is dry; coverage advance re-opens ticks"
        ),
        coverage_token=token,
        coverage_advanced=False,
        consecutive_zero_novel=streak,
        baseline=baseline,
    )
