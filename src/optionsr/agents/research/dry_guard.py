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

**F2 stalled-attempt / cool-down mechanisms (FIFTY_DOLLAR_POSTMORTEM_2026-08-06
FIX 4; RETEST_DISPATCH_PACKET_2026-08-06 §2 mechanisms A+B).** The fail-open
design above has a proven failure mode: a coverage ADVANCE whose army
deterministically HALTS never rebases the fingerprint (HALTED rows are
token-less by design), so every tick re-runs the identical ~$15.7 evaluation
until success or credit death — three armies did exactly that on 2026-08-06.
Two additional, operator-armed brakes close it:

(A) **Stalled-attempt memory** — every army row (including HALTED) now also
    records the fingerprint it ATTEMPTED under the DISTINCT
    ``coverage_attempt=`` token (completed-record semantics untouched). In the
    coverage-advanced RUN branch, once ``stalled_attempts_required``
    consecutive HALTED attempts have mined the SAME current fingerprint since
    the last completed record, the tick parks as :data:`SKIPPED_STALLED`.
(B) **Army cool-down** — a would-be RUN parks as :data:`SKIPPED_COOLDOWN`
    while ``now - newest ARMY-* row timestamp < army_cooldown_seconds``.

Both knobs live in ``config/dry_guard.yaml`` and the OPERATOR sets them
(LOCK-040 §D6.1 — no LLM may set a value); an absent file, absent key, or
malformed/non-positive value leaves the mechanism INACTIVE and the guard
byte-identical to the pre-F2 guard (test-pinned). The failure direction stays
toward RUNNING.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from optionsr.agents.research.windows import load_dataset_coverage

__all__ = [
    "DRY_CYCLES_REQUIRED",
    "SKIPPED_COOLDOWN",
    "SKIPPED_DRY",
    "SKIPPED_STALLED",
    "CompletedCycleRecord",
    "DryGuardDecision",
    "DryGuardKnobs",
    "coverage_advanced",
    "evaluate_dry_guard",
    "fingerprint_token",
    "load_dry_guard_knobs",
    "parse_fingerprint_token",
    "read_completed_cycle_records",
    "read_coverage_fingerprint",
    "read_last_army_row_time",
    "read_stalled_attempt_streak",
]

#: Amendment-2 dry threshold: consecutive completed zero-novel cycles required
#: (together with no coverage advance) before a tick may park as SKIPPED_DRY.
DRY_CYCLES_REQUIRED = 3

#: The new P3.2 disposition for an amendment-2 parked tick. Distinct from the
#: preflight "SKIPPED" (not armed / kill / cap / monthly rail) and the flock
#: "SKIPPED_LOCKED" (another tick already running).
SKIPPED_DRY = "SKIPPED_DRY"

#: F2 mechanism A parked tick: the coverage-advanced RUN branch found
#: ``stalled_attempts_required`` consecutive HALTED army attempts already
#: recorded at TODAY's exact fingerprint — running again would re-buy a
#: deterministic halt. Operator-clearable by any completed cycle, a further
#: coverage advance, or unsetting the knob.
SKIPPED_STALLED = "SKIPPED_STALLED"

#: F2 mechanism B parked tick: the newest ARMY-* row is younger than
#: ``army_cooldown_seconds`` — a spend-RATE bound, never terminal alone.
SKIPPED_COOLDOWN = "SKIPPED_COOLDOWN"

#: Coverage fingerprint: dataset -> (coverage_start, coverage_end).
Fingerprint = dict[str, tuple[date, date]]

_TOKEN_COVERAGE = re.compile(r"coverage_asof=([^;|]+)")
_TOKEN_NOVEL = re.compile(r"novel_admits=(\d+)")
#: F2 mechanism A: the fingerprint an army tick ATTEMPTED (present on every
#: army row, HALTED included — distinct from coverage_asof by design so the
#: completed-record semantics stay untouched).
_TOKEN_ATTEMPT = re.compile(r"coverage_attempt=([^;|]+)")
_PREREG_COMMITTED = re.compile(r"\*\*Committed:\*\*\s*(\d{4}-\d{2}-\d{2})")
#: The P3.2 ledger writer's timestamp format (cycle_ledger._utc_stamp).
_LEDGER_TS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

#: Ledger dispositions that can never be a completed-cycle record even if a
#: future writer accidentally attaches both tokens (belt-and-suspenders; the
#: primary filter is token presence — see :func:`read_completed_cycle_records`).
#: SKIPPED_NO_SURFACE is the F3c army reachability park (run_loop_cycle):
#: nothing ran, so it must never rebase the dry-guard baseline.
_NEVER_COMPLETED = frozenset(
    {
        "SKIPPED_LOCKED",
        SKIPPED_DRY,
        SKIPPED_STALLED,
        SKIPPED_COOLDOWN,
        "SKIPPED_NO_SURFACE",
        "CRASHED",
        "HALTED",
    }
)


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
    #: Ledger disposition for a parked (``run=False``) tick. Defaults to the
    #: pre-F2 :data:`SKIPPED_DRY` so every existing construction/comparison is
    #: unchanged; the F2 parks set :data:`SKIPPED_STALLED` /
    #: :data:`SKIPPED_COOLDOWN`. Meaningless when ``run=True``.
    disposition: str = SKIPPED_DRY


@dataclass(frozen=True)
class DryGuardKnobs:
    """Operator-set F2 guard knobs (``config/dry_guard.yaml``).

    ``None`` means INACTIVE — the corresponding mechanism does not run and the
    guard is byte-identical to the pre-F2 guard. LOCK-040 §D6.1: only the
    operator sets a value, by ordinary PR on the config file.
    """

    stalled_attempts_required: int | None = None
    army_cooldown_seconds: float | None = None


def load_dry_guard_knobs(path: Path | str | None) -> DryGuardKnobs:
    """Read the F2 knobs; every uncertainty resolves to INACTIVE.

    An absent path/file, unreadable/malformed yaml, absent key, wrong-typed
    value, or non-positive value all deactivate that mechanism (module
    doctrine: the failure direction is toward RUNNING — a config mistake may
    fail open, never park a tick). Booleans are rejected as values: YAML
    ``true`` is an ``int`` subclass and must not read as ``1``.
    """
    if path is None:
        return DryGuardKnobs()
    import yaml

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return DryGuardKnobs()
    if not isinstance(raw, dict):
        return DryGuardKnobs()

    def _positive_int(key: str) -> int | None:
        value = raw.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        return value if value > 0 else None

    def _positive_number(key: str) -> float | None:
        value = raw.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        return float(value) if value > 0 else None

    return DryGuardKnobs(
        stalled_attempts_required=_positive_int("stalled_attempts_required"),
        army_cooldown_seconds=_positive_number("army_cooldown_seconds"),
    )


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


def read_stalled_attempt_streak(ledger_path: Path | str, *, coverage_token: str) -> int:
    """Consecutive HALTED army attempts at ``coverage_token`` since the last
    completed record (F2 mechanism A).

    Scanned newest -> oldest over ``cycle_tick`` rows:

    * a token-bearing completed record (the exact
      :func:`read_completed_cycle_records` predicate: both amendment-2 tokens
      present AND disposition outside :data:`_NEVER_COMPLETED`) TERMINATES the
      scan — a completed cycle rebases the fingerprint, so it bounds the stall
      window and resets the streak;
    * a ``HALTED`` row stamped ``coverage_attempt=`` at the SAME token COUNTS;
    * a ``HALTED`` row stamped at a DIFFERENT fingerprint TERMINATES (the
      attempts are no longer consecutive at today's fingerprint — a further
      coverage advance resets the streak);
    * every other row — preflight refusals (token-less HALTED),
      HALTED-CREDIT ticks, CRASHED, SKIPPED_* — neither counts nor breaks:
      only mechanism-stamped attempt rows carry positive knowledge, and a
      skip therefore requires positive knowledge (module doctrine).

    Legacy token-less HALTED army rows predate the mechanism and are treated
    like any other unstamped row (fail-open toward RUN).
    """
    path = Path(ledger_path)
    if not path.is_file():
        return 0
    streak = 0
    for line in reversed(path.read_text(encoding="utf-8").splitlines()):
        cells = _split_ledger_row(line)
        if cells is None:
            continue
        _ts, _cid, _admits, _halts, _budget, disposition, event, detail = cells
        if event != "cycle_tick":
            continue
        if (
            disposition not in _NEVER_COMPLETED
            and _TOKEN_COVERAGE.search(detail) is not None
            and _TOKEN_NOVEL.search(detail) is not None
        ):
            break  # the last completed record bounds the stall window
        attempt = _TOKEN_ATTEMPT.search(detail)
        if disposition == "HALTED" and attempt is not None:
            if attempt.group(1).strip() == coverage_token:
                streak += 1
            else:
                break  # consecutive-at-this-fingerprint broken
    return streak


def read_last_army_row_time(ledger_path: Path | str) -> datetime | None:
    """UTC timestamp of the newest ``ARMY-*`` row, ANY disposition (F2 B).

    ``ARMY-`` cids cover both the army summary rows and the ``ARMY-ERR-*``
    crash/credit rows — every one marks a funded army attempt, which is what
    the cool-down rate-limits. ``None`` (no such row, or an unparseable
    timestamp) deactivates the cool-down for this tick: no positive knowledge,
    fail open toward RUN.
    """
    path = Path(ledger_path)
    if not path.is_file():
        return None
    for line in reversed(path.read_text(encoding="utf-8").splitlines()):
        cells = _split_ledger_row(line)
        if cells is None:
            continue
        ts, cid = cells[0], cells[1]
        if not cid.startswith("ARMY-"):
            continue
        try:
            return datetime.strptime(ts, _LEDGER_TS_FORMAT).replace(tzinfo=UTC)
        except ValueError:
            continue  # unparseable stamp: keep scanning older rows
    return None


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
    knobs_path: Path | str | None = None,
    now: datetime | None = None,
) -> DryGuardDecision:
    """Evaluate the amendment-2 two-condition guard for one scheduled tick.

    Raises :class:`WindowDerivationError` when the coverage registry is
    unreadable (fail-LOUD, P2.5 — the same tick could not derive windows
    either). Every OTHER uncertainty fails open toward RUN.

    ``knobs_path``/``now`` arm the F2 mechanisms (module docstring): with the
    config keys absent — the shipped state — every decision below is
    byte-identical to a call without these arguments. ``now`` exists for the
    cool-down's hermetic tests; production passes neither and gets real UTC.
    """
    knobs = load_dry_guard_knobs(knobs_path)
    now_utc = now if now is not None else datetime.now(UTC)
    current = read_coverage_fingerprint(registry_path)
    token = fingerprint_token(current)
    records = read_completed_cycle_records(ledger_path)

    def _cooled(decision: DryGuardDecision) -> DryGuardDecision:
        """F2 mechanism B: park a would-be RUN inside the operator cool-down."""
        if not decision.run or knobs.army_cooldown_seconds is None:
            return decision
        last_army = read_last_army_row_time(ledger_path)
        if last_army is None:
            return decision
        age_seconds = (now_utc - last_army).total_seconds()
        if age_seconds >= knobs.army_cooldown_seconds:
            return decision
        return DryGuardDecision(
            run=False,
            reason=(
                f"newest ARMY row at {last_army.strftime(_LEDGER_TS_FORMAT)} is "
                f"{age_seconds:.0f}s old < army_cooldown_seconds="
                f"{knobs.army_cooldown_seconds:g} (operator-set, config/dry_guard.yaml) "
                "— cooling down; ticks re-open when the cool-down elapses "
                "(F2 mechanism B)"
            ),
            coverage_token=token,
            coverage_advanced=decision.coverage_advanced,
            consecutive_zero_novel=decision.consecutive_zero_novel,
            baseline=decision.baseline,
            disposition=SKIPPED_COOLDOWN,
        )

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
        return _cooled(
            DryGuardDecision(
                run=True,
                reason=f"no positive coverage baseline ({baseline}) — first tick RUNS (fail-open)",
                coverage_token=token,
                coverage_advanced=None,
                consecutive_zero_novel=streak,
                baseline=baseline,
            )
        )
    if advanced:
        # F2 mechanism A (the coverage-advanced RUN branch is exactly where the
        # 2026-08-06 re-mining lived): with the operator knob set, park once
        # enough consecutive HALTED attempts have already mined THIS fingerprint.
        if knobs.stalled_attempts_required is not None:
            attempts = read_stalled_attempt_streak(ledger_path, coverage_token=token)
            if attempts >= knobs.stalled_attempts_required:
                return DryGuardDecision(
                    run=False,
                    reason=(
                        f"coverage advanced since {baseline}, but {attempts} consecutive "
                        f"HALTED army attempts already mined this exact fingerprint "
                        f"(>= stalled_attempts_required="
                        f"{knobs.stalled_attempts_required}, operator-set, "
                        "config/dry_guard.yaml) — parking instead of re-buying a "
                        "deterministic halt; a completed cycle or a further coverage "
                        "advance re-opens ticks (F2 mechanism A)"
                    ),
                    coverage_token=token,
                    coverage_advanced=True,
                    consecutive_zero_novel=streak,
                    baseline=baseline,
                    disposition=SKIPPED_STALLED,
                )
        return _cooled(
            DryGuardDecision(
                run=True,
                reason=f"coverage advanced since {baseline} — mine the new window",
                coverage_token=token,
                coverage_advanced=True,
                consecutive_zero_novel=streak,
                baseline=baseline,
            )
        )
    if streak < dry_cycles_required:
        return _cooled(
            DryGuardDecision(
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
