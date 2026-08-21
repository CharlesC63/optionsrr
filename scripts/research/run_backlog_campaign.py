#!/usr/bin/env python3
"""Operator-run dispatcher for ANY admitted backlog edge (F6, LOCK-052 D3.4).

FIFTY_DOLLAR_POSTMORTEM_2026-08-06 FIX 2: 18 edges — 12 admitted generated +
6 runnable curated — permanently fence the trigger surface yet are unreachable
by every in-loop path (the retest queue is a skip set with no dispatcher;
``memo_submit`` rejects their ids as collisions and their triggers as
moratorium overlaps; the curated proposer is unrouted under ``QUANT_ARMY=1``).
This generalizes the ``run_retest_campaign.py`` precedent (kept as-is — it is
the historical artifact of the 2026-08-06 GEN-ivstress dispatch) from one
hardcoded edge to ``--edge-id``, with the same governance seams and $0 LLM.

**The dispatch CHARGES A TRIAL when run — by design, and operator-run ONLY.**
``loop.run_cycle`` commits a prereg FIRST, runs the deterministic campaign +
gate, increments the global trial manifest (+1) and, for a generated edge,
appends grid-sized generated-family manifest rows (LOCK-035/036 monotonic
counters). Do not invoke this to "look at" an edge; every invocation is a
statistical event on the permanent record.

Edge sources (the durable, committed records — VERBATIM, never re-derived):

* ``GEN-*`` ids — two records written at admission and only then:
  1. ``optionsr_logs/research/generated_edges.json`` (the append-only
     registry, ``append_generated_registry`` shape): ``{"entries": [{edge_id,
     dataset, trigger_column, trigger_op, trigger_threshold_grid, structure,
     universe, admitted_at, correlation_id}]}`` — the trigger identity.
  2. The ``EDGE_BACKLOG.md`` generated section block (``append_edge_backlog``
     shape): ``### <edge_id> — <title>`` then ``- **Family:**``,
     ``- **Mechanism:**``, ``- **Sample target:** <n>; ...`` bullets — the
     mechanism/title/family/sample-target of record. Both must parse or the
     dispatch REFUSES (fail-closed; a partial rebuild is not the admitted
     edge). Per-leg delta / DTE overrides are NOT part of these durable
     records (they lived only in the prereg of the original campaign): the
     rebuilt spec declares none, so the engine applies its frozen structure
     defaults — exactly as for any proposal that declared none. An edge whose
     original prereg declared overrides (e.g. GEN-ivstress-pcs-01) should be
     dispatched from that prereg instead (run_retest_campaign.py precedent).
* ``EDGE-NN-*`` ids — the curated backlog source is the static ``EDGE_SPECS``
  table (``edge_backlog.py``), full fidelity; ``effective_readiness`` must be
  RUNNABLE (a blocked edge cannot produce a valid campaign).

Refusals (all fail-closed, before any prereg/trial side effect):
ids absent from their source; a GEN id whose backlog block is missing or
unparseable; a blocked curated edge; and any edge whose dataset cannot be
POSITIVELY shown covered over the resolved discovery+OOS windows —
``data_coverage.window_covered``, the retest re-arm predicate, which also
refuses a dataset the registry's gap section has never described ("nothing
re-arms by silence").

Run (operator, MAIN checkout, repo root; ANTHROPIC_API_KEY unset -> $0: the
Board fires only on ADVANCE and degrades to board_blocked/NEEDS-REVIEW; the
memo literature call degrades to an honest weak-prior note)::

    PYTHONPATH=src .venv/bin/python scripts/research/run_backlog_campaign.py \\
        --edge-id EDGE-02-ivpctile-extreme-short

``--managed`` (R1, the ruled EDGE-13/15 re-run form) sets ``params managed:
true`` + the ruled ``exit_policy`` dict verbatim from
``config/exit_policies.yaml`` (``load_exit_policy_dict`` — the runner's own
loader and sha256 canonicalization), so ``loop._write_prereg`` registers the
policy + its hash BEFORE dispatch and the runner's B2 identity reconciliation
passes. Fail-closed refusals BEFORE any side effect mirror the runner's
blocked_on_engine conditions: no ``system:`` dataset, no ruled policy for the
system, or a structure outside the runner's managed-entry mapping.

Windows are the loop's own auto-derived, embargo-checked P2.5 windows
(fail-LOUD on an unreadable registry); ``RESEARCH_*`` env overrides remain the
operator's explicit act and are disclosed in the activity row either way.
Disclosure: one ``log_activity`` call (event ``research.backlog_campaign_run``)
BEFORE the cycle so even a crashed run is disclosed. Worktree guard per the
run_economics_screen.py / run_retest_campaign.py precedent: refuses to run
outside the main checkout (the activity ledger and statistical record must
land there).
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

_REPO = Path(__file__).resolve().parents[2]


def acquire_dispatch_cycle_lock(**kwargs: object) -> tuple[object | None, str | None]:
    """Module-level seam over the crash_recovery lock acquisition (lazy
    import per this script's style; module-level so tests patch it here)."""
    from optionsr.agents.research.crash_recovery import (
        acquire_dispatch_cycle_lock as _acquire,
    )

    return _acquire(**kwargs)  # type: ignore[arg-type]


_RESEARCH_DIR = _REPO / "optionsr_logs" / "research"
_GENERATED_EDGES_REGISTRY = _RESEARCH_DIR / "generated_edges.json"
_EDGE_BACKLOG_MD = _RESEARCH_DIR / "EDGE_BACKLOG.md"
_COVERAGE_REGISTRY = _REPO / "config" / "data_coverage.yaml"

_EDGE_NN_RE = re.compile(r"^EDGE-\d{2}-[a-z0-9-]+$", re.IGNORECASE)
# The append_edge_backlog block grammar (generated section) this parser reads.
_BACKLOG_HEADER_RE = re.compile(r"^###\s+(GEN-[a-z0-9-]+)\s+—\s+(.*)$")
_BACKLOG_FAMILY_RE = re.compile(r"^-\s+\*\*Family:\*\*\s+(.+)$")
_BACKLOG_MECHANISM_RE = re.compile(r"^-\s+\*\*Mechanism:\*\*\s+(.+)$")
_BACKLOG_SAMPLE_RE = re.compile(r"^-\s+\*\*Sample target:\*\*\s+(\d+)\s*;")


class BacklogDispatchError(RuntimeError):
    """A fail-closed refusal: the edge cannot be dispatched as admitted."""


def _worktree_refusal(repo: Path | None = None) -> str | None:
    """The run_retest_campaign.py worktree guard, as a testable seam."""
    parts = (repo if repo is not None else _REPO).parts
    if ".claude" in parts or "worktrees" in parts:
        return (
            "run_backlog_campaign: refusing to run from a worktree — the "
            "activity ledger and statistical record must land in the main "
            "checkout."
        )
    return None


def _parse_backlog_block(backlog_md_path: Path, edge_id: str) -> dict[str, object]:
    """Title/family/mechanism/sample_target VERBATIM from the admission block.

    The block was written by ``generated_hypothesis.append_edge_backlog`` at
    admission (the audit trail); every field must parse or the dispatch
    refuses — the dispatcher never fills a gap in the record.
    """
    path = Path(backlog_md_path)
    if not path.is_file():
        raise BacklogDispatchError(
            f"{edge_id}: EDGE_BACKLOG generated-section record not found at {path} — "
            "a GEN dispatch rebuilds VERBATIM from the admission audit trail"
        )
    lines = path.read_text(encoding="utf-8").splitlines()
    title: str | None = None
    fields: dict[str, object] = {}
    in_block = False
    for line in lines:
        header = _BACKLOG_HEADER_RE.match(line.strip())
        if header is not None:
            if in_block:
                break  # next edge's block — stop
            if header.group(1) == edge_id:
                in_block = True
                title = header.group(2).strip()
            continue
        if not in_block:
            continue
        for key, pattern in (
            ("family", _BACKLOG_FAMILY_RE),
            ("mechanism", _BACKLOG_MECHANISM_RE),
        ):
            match = pattern.match(line.strip())
            if match is not None:
                fields[key] = match.group(1).strip()
        sample = _BACKLOG_SAMPLE_RE.match(line.strip())
        if sample is not None:
            fields["sample_target"] = int(sample.group(1))
    if title is None:
        raise BacklogDispatchError(
            f"{edge_id}: no '### {edge_id} — <title>' block in the EDGE_BACKLOG "
            f"generated section at {path}"
        )
    missing = [k for k in ("family", "mechanism", "sample_target") if k not in fields]
    if missing:
        raise BacklogDispatchError(
            f"{edge_id}: EDGE_BACKLOG block is missing {missing} — refusing a "
            "partial rebuild (the record must be verbatim or the dispatch is off)"
        )
    fields["title"] = title
    return fields


def _generated_spec(edge_id: str, registry_path: Path, backlog_md_path: Path):
    from optionsr.agents.research.edge_backlog import RUNNABLE, EdgeSpec
    from optionsr.agents.research.generated_hypothesis import read_generated_registry

    entry = next(
        (e for e in read_generated_registry(registry_path) if e.get("edge_id") == edge_id),
        None,
    )
    if entry is None:
        raise BacklogDispatchError(
            f"{edge_id} is not an admitted generated edge in {registry_path} — "
            "the dispatcher runs ONLY edges already on the admitted backlog"
        )
    block = _parse_backlog_block(backlog_md_path, edge_id)
    grid = tuple(float(x) for x in entry.get("trigger_threshold_grid") or ())
    if not grid:
        raise BacklogDispatchError(f"{edge_id}: registry entry carries no trigger grid")
    # Mirror proposal_to_edge_spec: readiness RUNNABLE, generated=True, the
    # generated-edge confirmation/stops defaults, no delta/DTE overrides (not
    # part of the durable record — the engine's frozen defaults apply).
    return EdgeSpec(
        edge_id=edge_id,
        title=str(block["title"]),
        family=str(block["family"]),
        readiness=RUNNABLE,
        mechanism=str(block["mechanism"]),
        dataset=str(entry.get("dataset", "")),
        trigger_column=str(entry.get("trigger_column", "")),
        trigger_op=str(entry.get("trigger_op", ">")),
        trigger_threshold=None,
        trigger_threshold_grid=grid,
        structure=str(entry.get("structure", "")),
        confirmation="(generated edge — no confirmation declared)",
        stops="(generated edge — sim's own hold/exit semantics)",
        sample_target=int(block["sample_target"]),
        universe=tuple(str(t) for t in entry.get("universe") or ()),
        generated=True,
    )


def resolve_edge_spec(
    edge_id: str,
    *,
    registry_path: Path = _GENERATED_EDGES_REGISTRY,
    backlog_md_path: Path = _EDGE_BACKLOG_MD,
):
    """The admitted edge's EdgeSpec, or a fail-closed :class:`BacklogDispatchError`."""
    if edge_id.startswith("GEN-"):
        return _generated_spec(edge_id, registry_path, backlog_md_path)
    if _EDGE_NN_RE.match(edge_id):
        from optionsr.agents.research.edge_backlog import (
            RUNNABLE,
            effective_readiness,
            spec_for,
        )

        spec = spec_for(edge_id)
        if spec is None:
            raise BacklogDispatchError(
                f"{edge_id} is not in the curated EDGE_SPECS table (edge_backlog.py) — "
                "the dispatcher runs ONLY edges already on the admitted backlog"
            )
        readiness = effective_readiness(spec)
        if readiness != RUNNABLE:
            raise BacklogDispatchError(
                f"{edge_id} is blocked (effective readiness {readiness}): "
                f"{spec.blocked_reason or 'not runnable'}"
            )
        return spec
    raise BacklogDispatchError(
        f"unrecognized edge id {edge_id!r}: expected GEN-<slug> (generated registry) "
        "or EDGE-NN-<slug> (curated EDGE_SPECS)"
    )


def coverage_refusal(
    spec, discovery, oos, *, registry_path: Path = _COVERAGE_REGISTRY
) -> str | None:
    """Fail-closed gap refusal reusing the retest re-arm predicate.

    ``window_covered`` refuses on an OPEN overlapping gap AND on a dataset the
    registry's gap section has never described (nothing dispatches by
    silence). For a policy-declared universe (``spec.universe`` empty) the
    per-ticker gap filter has nothing to match, so ANY open gap on the
    dataset overlapping a window refuses — conservative by construction.
    """
    from optionsr.agents.research.data_coverage import (
        _overlap,
        _parse_date,
        load_known_gaps,
        window_covered,
    )

    universe = list(spec.universe) or ["*"]
    for window_name, window in (("discovery", discovery), ("oos", oos)):
        if not window_covered([spec.dataset], universe, window, registry_path=registry_path):
            return (
                f"{spec.edge_id}: dataset {spec.dataset!r} cannot be POSITIVELY shown "
                f"covered over the {window_name} window {window[0]}..{window[1]} "
                "(window_covered is FAIL-CLOSED: an open overlapping gap, or a dataset "
                "the coverage registry's gap section has never described). Close/REGISTER "
                "the gap in config/data_coverage.yaml before dispatching."
            )
        if not spec.universe:  # policy universe: any-ticker open gap refuses
            for gap in load_known_gaps(registry_path):
                if str(gap.get("status", "open")).strip().lower() == "closed":
                    continue
                if str(gap.get("dataset", "")) != spec.dataset:
                    continue
                if _overlap(
                    _parse_date(gap.get("gap_start")), _parse_date(gap.get("gap_end")), window
                ):
                    return (
                        f"{spec.edge_id}: open gap {gap.get('id')!r} on {spec.dataset!r} "
                        f"overlaps the {window_name} window and the universe is "
                        "policy-resolved — refusing (fail-closed)"
                    )
    return None


class ManagedDispatchPolicy(NamedTuple):
    """The resolved managed-dispatch registration surface (R1 / task #10a)."""

    system: str
    policy_dict: dict[str, object]
    policy_sha256: str


def managed_dispatch_params(spec, *, config_path: Path | None = None) -> ManagedDispatchPolicy:
    """The ruled exit policy a ``--managed`` dispatch registers, fail-closed.

    Resolves the spec's system id and loads its RULED policy verbatim from
    ``config/exit_policies.yaml`` via the SAME loader + sha256
    canonicalization the runner and the managed artifact use (single source;
    the dispatcher sets no value — D6.1). Refusals fire BEFORE any prereg/
    activity side effect, so a doomed managed campaign never writes a prereg:
    no system id, no ruled policy, a structure outside the runner's
    managed-entry mapping (``_MANAGED_STRUCTURES`` — imported, never
    mirrored), a missing/malformed config, and a policy that loads but
    cannot BUILD (``build_policy`` pre-flight, primary AND sensitivity — the
    runner would crash on these AFTER the prereg commit, review fix) all
    raise :class:`BacklogDispatchError`.
    """
    from optionsr.agents.research.campaign_runner import _MANAGED_STRUCTURES
    from optionsr.agents.research.exit_policies import (
        ExitPolicyConfigError,
        build_policy,
        load_exit_policy_dict,
    )
    from optionsr.sleeves.registry import system_id_for

    system = system_id_for(spec.dataset)
    if system is None:
        raise BacklogDispatchError(
            f"{spec.edge_id}: --managed requires a system: dataset with a ruled "
            f"exit policy; dataset={spec.dataset!r} resolves no system id "
            "(managed pricing is the ruled EDGE-13/15 re-run form)"
        )
    try:
        policy_dict, policy_sha = load_exit_policy_dict(system, config_path=config_path)
    except KeyError as exc:
        raise BacklogDispatchError(
            f"{spec.edge_id}: no ruled exit policy for system {system!r} in "
            "config/exit_policies.yaml (add.18 transcriptions) — the dispatcher "
            f"never invents one (D6.1): {exc}"
        ) from exc
    except ExitPolicyConfigError as exc:
        raise BacklogDispatchError(
            f"{spec.edge_id}: managed dispatch refused — {exc} (fail-closed; fix "
            "the config before dispatching)"
        ) from exc
    if spec.structure not in _MANAGED_STRUCTURES:
        raise BacklogDispatchError(
            f"{spec.edge_id}: managed pricing supports structures "
            f"{sorted(_MANAGED_STRUCTURES)}; structure={spec.structure!r} is not "
            "yet ruled/wired (extending the set is part of transcribing a new "
            "system's ruled policy)"
        )
    # Pre-flight BUILD of the primary + (if ruled) sensitivity policy: the
    # runner constructs both mid-run with ExitPolicyConfigError outside its
    # KeyError catch, i.e. AFTER the prereg commit — a loadable-but-
    # unbuildable transcription must refuse HERE instead (review fix, both
    # lenses). The built objects are discarded; the registration surface
    # stays the verbatim dict + sha.
    try:
        build_policy(policy_dict)
        try:
            sens_dict, _sens_sha = load_exit_policy_dict(
                system, sensitivity=True, config_path=config_path
            )
        except KeyError:
            sens_dict = None
        if sens_dict is not None:
            build_policy(sens_dict)
    except ExitPolicyConfigError as exc:
        raise BacklogDispatchError(
            f"{spec.edge_id}: ruled exit policy for system {system!r} loads but "
            f"cannot BUILD — {exc}; refusing before any prereg side effect "
            "(the runner would crash on it mid-campaign)"
        ) from exc
    return ManagedDispatchPolicy(system=system, policy_dict=policy_dict, policy_sha256=policy_sha)


def build_backlog_hypothesis(
    spec, *, now: datetime, managed_policy: ManagedDispatchPolicy | None = None
):
    """The Hypothesis exactly as the retest driver / production paths build it:
    ``spec_to_params`` params, mechanism verbatim, sleeve==edge id, and a
    deterministic ``H-<sha256(edge_id)[:8]>-BACKLOG`` id.

    A managed dispatch (R1) additionally sets ``params managed: true`` + the
    ruled ``exit_policy`` dict VERBATIM, so ``loop._write_prereg`` registers
    the policy + its sha256 BEFORE the campaign runs and the runner's B2
    identity reconciliation passes (declared == config). Conditional — an
    unmanaged dispatch's params stay byte-identical (the file's convention).
    """
    from optionsr.agents.research.hypothesis import spec_to_params
    from optionsr.agents.research.types import Hypothesis

    params = spec_to_params(spec)
    if managed_policy is not None:
        params["managed"] = True
        params["exit_policy"] = managed_policy.policy_dict
    digest = hashlib.sha256(spec.edge_id.encode("utf-8")).hexdigest()[:8]
    return Hypothesis(
        hypothesis_id=f"H-{digest}-BACKLOG",
        sleeve_id=spec.edge_id,
        edge_id=spec.edge_id,
        mechanism=spec.mechanism,
        as_of=now,
        params=params,
    )


def _dispatch_detail(spec, discovery, oos, managed_policy: ManagedDispatchPolicy | None) -> str:
    """The activity-ledger disclosure line (unmanaged wording unchanged; a
    managed dispatch appends its system + registered policy sha256)."""
    detail = (
        f"operator-run backlog dispatch of {spec.edge_id} "
        f"({'generated registry + EDGE_BACKLOG block' if spec.generated else 'curated EDGE_SPECS'}); "
        f"trigger={spec.dataset}.{spec.trigger_column} {spec.trigger_op} {spec.trigger_display}; "
        f"structure={spec.structure}; windows discovery={discovery[0]}..{discovery[1]} "
        f"oos={oos[0]}..{oos[1]}; ANTHROPIC_API_KEY unset ($0 contract); "
        "CHARGES A TRIAL (global manifest +1; generated-family rows for GEN edges)"
    )
    if managed_policy is not None:
        # Prospective wording (review fix): this row is written BEFORE
        # run_cycle, which can halt before the prereg exists — state what
        # params DECLARE (true at write time), never a registration as fact.
        detail += (
            f"; MANAGED dispatch (R1): params declare exit policy "
            f"system={managed_policy.system} sha256={managed_policy.policy_sha256} "
            "for prereg registration at campaign start (B2)"
        )
    return detail


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Operator-run dispatcher for one admitted backlog edge (GEN-* or "
            "EDGE-NN-*) through the full governed loop cycle at $0 LLM. "
            "CHARGES A TRIAL on the permanent statistical record."
        )
    )
    parser.add_argument(
        "--edge-id",
        required=True,
        help="Admitted edge id: GEN-<slug> (generated registry) or EDGE-NN-<slug> (EDGE_SPECS)",
    )
    parser.add_argument(
        "--managed",
        action="store_true",
        help=(
            "Managed dispatch (R1, the ruled EDGE-13/15 re-run form): sets "
            "params managed:true + the ruled exit_policy dict verbatim from "
            "config/exit_policies.yaml, so the prereg registers policy+sha256 "
            "BEFORE dispatch. Fail-closed refusal for any edge without a "
            "ruled system policy / supported structure."
        ),
    )
    return parser.parse_args(argv)


def _configure_logging() -> None:
    """INFO-level stderr logging so the runner's per-cell heartbeats print
    (addendum 49: a 6h grid campaign ran with zero observable progress
    because nothing configured a handler)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        stream=sys.stderr,
    )


def main(argv: Sequence[str] | None = None) -> int:
    _configure_logging()
    args = _parse_args(argv)

    refusal = _worktree_refusal()
    if refusal is not None:
        sys.stderr.write(refusal + "\n")
        return 2
    if os.environ.get("ANTHROPIC_API_KEY"):
        sys.stderr.write(
            "run_backlog_campaign: ANTHROPIC_API_KEY is set — unset it; the $0 "
            "contract requires zero vendor-call capability.\n"
        )
        return 2

    try:
        spec = resolve_edge_spec(args.edge_id)
        # R1 managed dispatch: resolve the ruled policy HERE, fail-closed,
        # before windows/coverage/activity — a refused managed dispatch
        # leaves zero side effects (the script's refusal doctrine).
        managed_policy = managed_dispatch_params(spec) if args.managed else None
    except BacklogDispatchError as exc:
        sys.stderr.write(f"run_backlog_campaign: REFUSED — {exc}\n")
        return 2

    # Audit wf_5fba81c9: the dispatcher takes the TICK'S OWN cycle lock —
    # mutual exclusion in both directions (a live tick refuses this dispatch
    # exactly as this dispatch makes the tick SKIPPED_LOCKED). The 2026-08-20
    # transactional window needed an ad-hoc pid-watcher precisely because
    # this seam was missing. Acquired BEFORE window resolution / the activity
    # row / run_cycle so a lock refusal leaves zero side effects; released in
    # the finally so a crashed cycle never leaks a lock that would
    # SKIPPED_LOCKED every future tick.
    research_dir = _REPO / "optionsr_logs" / "research"
    lease, lock_reason = acquire_dispatch_cycle_lock(
        lock_path=research_dir / "CYCLE.lock",
        repo_root=_REPO,
        cycle_ledger_path=research_dir / "CYCLES_LEDGER.md",
        cid=f"DISPATCH-{args.edge_id}",
    )
    if lease is None:
        sys.stderr.write(f"run_backlog_campaign: REFUSED — {lock_reason}\n")
        return 2
    try:
        sys.path.insert(0, str(_REPO / "scripts" / "research"))
        from run_loop_cycle import _loop_windows, build_loop_config

        from optionsr.agents.research.loop import run_cycle
        from optionsr.agents.research.quant_runner import PrebuiltHypothesisAgent
        from optionsr.lib.activity_log import log_activity

        # P2.5: the loop's own auto-derived, embargo-checked windows
        # (fail-LOUD on an unreadable registry) — the same windows run_cycle
        # will resolve.
        windows = _loop_windows()
        discovery, oos = windows.discovery, windows.oos
        gap_refusal = coverage_refusal(spec, discovery, oos)
        if gap_refusal is not None:
            sys.stderr.write(f"run_backlog_campaign: REFUSED — {gap_refusal}\n")
            return 2

        hyp = build_backlog_hypothesis(spec, now=datetime.now(UTC), managed_policy=managed_policy)
        detail = _dispatch_detail(spec, discovery, oos, managed_policy)
        log_activity(
            "research.backlog_campaign_run",
            domain="research",
            env="research",
            actor="backlog_dispatch_operator",
            correlation_id=hyp.hypothesis_id,
            detail=detail,
        )
        print(f"run_backlog_campaign: {detail}")
        outcome = run_cycle(
            build_loop_config(enabled=True, hypothesis_agent=PrebuiltHypothesisAgent(hyp))
        )
        print(f"backlog outcome: stage={outcome.stage} cid={outcome.correlation_id}")
        return 0
    finally:
        lease.release()


if __name__ == "__main__":
    sys.exit(main())
