"""The autonomous research-loop orchestrator (LOCK-030 Tasks 1-3).

One cycle, in order: preflight controls -> Hypothesis agent (mechanism required,
else skip) -> cemetery check -> commit prereg FIRST -> run campaign -> evaluate
the FULL deterministic gate (binding) -> trial manifest +1 -> cemetery-write
failures -> on a gate-clearing survivor, unanimous three-reviewer Board sign-off
-> write the auto-promotion record + hand the survivor to ``promote_fn``, whose
production wiring is ALWAYS the held-promotion-record writer.

Safety invariants enforced here and proven by hermetic tests:
- the deterministic gate is the binding pass/fail; the Board is only consulted on
  an ADVANCE survivor, so an LLM verdict can NEVER override a deterministic FAIL;
- the loop NEVER writes the registry (R6', LOCK-030 am-001 A2): its only
  promotion terminal is the held-record writer
  (``optionsr_logs/research/held_promotions/<key>.json``); entry to
  ``current_paper`` happens only OUTSIDE this process, via the operator's
  squash-merge of the ``promo/<key>`` PR followed by
  ``scripts/promote.py --from-merged-manifest`` (``current_live`` is unreachable
  from research under any setting);
- the kill file is checked at the top AND mid-cycle; the promotion cap and
  halt-on-anomaly bound the self-launching loop.
"""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from optionsr.agents.research.board import run_board, write_auto_promotion_record
from optionsr.agents.research.cemetery import dead_signal_ids, write_failed_cells
from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.dry_guard import fingerprint_token, read_coverage_fingerprint
from optionsr.agents.research.falsification_audit import write_falsification_record
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.generated_manifest import GeneratedManifestResetError
from optionsr.agents.research.protocols import BoardReviewer, CampaignRunner, HypothesisAgent
from optionsr.agents.research.retest_queue import append_retest_entry, pending_retest_edge_ids
from optionsr.agents.research.sigma_sr_seam import sigma_sr_empirical_binding
from optionsr.agents.research.spend_ledger import LlmSpendLedgerError
from optionsr.agents.research.types import (
    BoardOutcome,
    CampaignResult,
    CycleOutcome,
    GateOutcome,
    Hypothesis,
)
from optionsr.agents.research.windows import WindowDerivationError
from optionsr.lib.activity_log import log_activity
from optionsr.lib.afml.gates import DEFAULT_H_MAX_TRADING_DAYS
from optionsr.sleeves.registry import SYSTEM_DATASET_PREFIX

__all__ = ["LoopConfig", "SystemFailRoutingError", "run_cycle", "run_loop"]


class SystemFailRoutingError(RuntimeError):
    """A system-campaign gate FAIL could not route to the retest queue.

    P0-1(b) pre-commitment (operator-ruled 2026-08-12, SESSION-27 addendum 6):
    the ONE forbidden disposition for a system-campaign FAIL is a cemetery
    write, so an unwired queue path fails LOUD for the operator instead of
    falling open into a burial. The campaign record (prereg, trial charge,
    gate memo) stands; only the disposition is incomplete.
    """


# P0-1(b): the capability slug system-FAIL entries are conditioned on. A NAME,
# not a value — it re-arms only via the operator-merged capabilities registry
# (retest_queue.capability_landed, fail-closed).
_MANAGED_EXIT_CAPABILITY = "managed-exit-pricing-r1"

_ACTOR = "research_loop"
_DOMAIN = "research"
_ENV = "research"


def _default_cid() -> str:
    return f"CAMP-{uuid.uuid4().hex[:16]}"


# promote_fn signature: (*, slot, key, artifact_uri, metrics, lock_ref,
#                         initiated_by, promoted_by) -> None
PromoteFn = Callable[..., None]

# report_fn signature: (*, hypothesis, campaign, gate, board, outcome,
#                       correlation_id, now) -> Path. Writes the per-campaign
# edge calibration report. The production default binds
# reports.write_edge_report to a reports dir; tests inject a recorder.
ReportFn = Callable[..., Path]

# memo_fn signature: (*, hypothesis, campaign, gate, board, stage,
#                     correlation_id, now) -> Path | None. The quant-memo
# chain seam (B-6, PR-REPORT-UPGRADE-036 modules): called once PRE-GATE
# (stage="pre_gate", gate/board None — the memo artifact exists before the
# gate adjudicates, fugu B6 acceptance) and once at every terminal outcome
# (stage=outcome, with the real gate/board). Reporting-only: a memo_fn
# failure is logged as an anomaly and NEVER changes the cycle's course.
MemoFn = Callable[..., Path | None]

# replication_fn signature: (*, campaign, prereg_path, output_dir, repo_root)
# -> mapping/dict with at least a verdict key. Production wires this to
# optionsr.agents.research.replication.replicate; tests inject a tiny dict
# seam so the pre-Board promotion ordering stays hermetic.
ReplicationFn = Callable[..., dict[str, object]]


@dataclass(kw_only=True)
class LoopConfig:
    """Everything the loop needs, with injectable seams for hermetic tests.

    ``board_on_every_cycle`` (default False) also consults the three-Opus Board on
    FAIL / UNDERPOWERED / BLOCKED cycles, report-only (PR-REPORT-UPGRADE-036): the
    verdicts enrich the edge report and the CycleOutcome but never feed promotion,
    cemetery, anomaly, or halt logic — the deterministic gate stays binding.
    """

    # injectable agents / engine
    hypothesis_agent: HypothesisAgent
    campaign_runner: CampaignRunner
    reviewers: Mapping[str, BoardReviewer]
    promote_fn: PromoteFn
    controls: SafetyControls
    backlog: Sequence[str]

    # paths
    prereg_dir: Path
    cemetery_path: Path
    auto_promo_dir: Path
    needs_human_review_dir: Path
    activity_root: Path | None = None

    # PR-DATA-TRUST-048 coverage-aware dispositions. The loop READS the lifts
    # file and the coverage registry (operator/harvest-PR-merged; no write path
    # exists here) and APPENDS to the retest queue on a FAIL whose windows
    # overlap known gaps. All three default None -> ZERO behaviour change
    # (pre-048 burial path, no skip-set change) so existing hermetic configs
    # are untouched; the production wiring (run_loop_cycle.build_loop_config)
    # passes the repo-absolute paths explicitly.
    cemetery_lifts_path: Path | None = None
    coverage_registry_path: Path | None = None
    # P0-1(b): the operator-merged capabilities registry capability-conditioned
    # retest entries re-arm against. None -> retest_queue's CWD-relative
    # default (fail-closed when unresolvable; thread an absolute path in
    # production, mirroring coverage_registry_path).
    capabilities_registry_path: Path | None = None
    retest_queue_path: Path | None = None

    # B2 (SESSION-27 add.18 B-queue): the RESOLVED discovery/OOS windows the
    # campaign will run, WITH provenance (windows.Windows.source: 'derived' |
    # 'env-override'), so _write_prereg can commit them into the
    # anti-HARKing document. None (hermetic fixtures, older callers) omits
    # the prereg block rather than fabricating provenance — production
    # callers (run_loop_cycle) thread the same resolve_windows() result the
    # runner's windows come from.
    windows: object | None = None

    # regime conditioning is OFF unless the verdict is GREEN (LOCK-030 D5)
    regime_verdict: str = "AMBER"

    # When True, the three-Opus Board is also consulted on FAIL / UNDERPOWERED /
    # BLOCKED cycles (not only on a gate ADVANCE), so the auditor / tester / risk
    # lenses sharpen those reports too (PR-REPORT-UPGRADE-036). It is REPORT-ONLY:
    # an every-cycle Board never feeds the promotion, cemetery, anomaly, or halt
    # paths. Default False -> zero behaviour change for existing callers; the gate
    # stays the binding pass/fail and an LLM can still never override a FAIL.
    board_on_every_cycle: bool = False

    # The deterministic gate. Production default routes through lib/afml/gates.py
    # (no hand-rolled literals); tests inject a known GateOutcome to exercise the
    # loop's promotion/halt logic without crafting gate-passing data.
    gate_fn: Callable[[CampaignResult], GateOutcome] = evaluate_gate

    # PR-GATE-GLOBAL-MULTIPLICITY: cumulative generated-family multiplicity
    # deflation (LOCK-035). BOTH default None -> the deflation is inert and the
    # generated manifest is never touched, so every non-generated campaign (all
    # of them today) gates BYTE-IDENTICALLY. Production wires both in
    # run_loop_cycle.build_loop_config; hermetic tests inject stubs.
    #
    # generated_family_count_fn(local_grid_size) -> the effective generated-family
    # trial count INCLUDING the current campaign (count-before-on-disk + current,
    # per config/generated_multiplicity.yaml). Read BEFORE the gate so the current
    # cycle deflates against a family count that counts itself.
    generated_family_count_fn: Callable[[int], int] | None = None
    # generated_trial_increment_fn(*, grid_size, edge_id, correlation_id) -> new
    # cumulative family count. Appends this generated campaign to the manifest
    # AFTER the gate adjudicates it (mirroring trial_increment_fn's position), so
    # the NEXT generated campaign sees it and the current one is never
    # double-counted.
    generated_trial_increment_fn: Callable[..., int] | None = None

    # optional hooks
    trial_increment_fn: Callable[[], int] | None = None
    #: Commits the prereg BEFORE the campaign runs. MUST return True only when the
    #: commit actually landed — the loop attests research.prereg_committed on that
    #: signal alone, and verify_evidence_chain.py resolves it to a real commit.
    prereg_commit_fn: Callable[[Path, str], bool] | None = None
    # EVERY campaign writes an edge report (pass / fail / blocked); a
    # blocked-on-data campaign is logged to discovery_inbox (NOT cemeteried).
    report_fn: ReportFn | None = None
    # The quant-memo chain (literature -> empirics -> charts -> critique ->
    # composer). None -> zero behaviour change; production wires the chain in
    # run_loop_cycle.build_loop_config. See MemoFn above for the contract.
    memo_fn: MemoFn | None = None
    discovery_inbox_path: Path | None = None

    # R1 falsification audit (report-only, config-gated). BOTH default inert:
    # falsification_audit_fn=None -> the audit never runs and the ADVANCE cycle
    # is BYTE-IDENTICAL to today (no verdict, no record, no CycleOutcome field
    # populated); production wires the fn REPORT-ONLY in build_loop_config. The
    # fn receives the completed CampaignResult and returns a verdict dict
    # (FalsificationVerdict.as_dict()) or None. falsification_binding=False keeps
    # the verdict NON-BLOCKING: even a FALSIFIED verdict lets the survivor reach
    # the Board and promote exactly as today. Binding is a SEPARATE operator flip
    # (RESEARCH_FALSIFICATION_BINDING) that only ever adds a report-only artifact
    # + a non-critical anomaly; it never touches ENABLED/KILL/plist/registry.
    falsification_audit_fn: Callable[[CampaignResult], dict[str, object] | None] | None = None
    falsification_binding: bool = False

    # A2 (2026-07-19): independent replication is a hard pre-Board
    # prerequisite on a gate-ADVANCE survivor. None is an inert seam for legacy
    # hermetic tests; production build_loop_config wires replication.py. Any
    # verdict other than REPRODUCED blocks before the Board.
    replication_fn: ReplicationFn | None = None

    cid_factory: Callable[[], str] = _default_cid
    now_fn: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))


def _log(cfg: LoopConfig, event: str, cid: str, **fields: object) -> None:
    log_activity(
        event,
        domain=_DOMAIN,
        env=_ENV,
        actor=_ACTOR,
        correlation_id=cid,
        activity_root=cfg.activity_root,
        **fields,
    )


def _loop_repo_root() -> Path:
    # src/optionsr/agents/research/loop.py -> repo root is parents[4].
    return Path(__file__).resolve().parents[4]


def _repo_head_commit() -> str:
    """Best-effort repo HEAD sha, pinned at campaign start. Never raises.

    Captured here because ``_write_prereg`` runs at campaign start (the loop's
    git-order discipline: prereg committed FIRST, before the campaign runs), so
    this is the true repo state a reader can check the campaign out against.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(_loop_repo_root()), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "unavailable (git rev-parse failed / not a checkout)"


def _costs_sha256() -> str:
    """sha256 of ``config/costs.yaml`` (LOCK-005). Honest note when unreadable.

    The cost model the sims price with is loaded from this file
    (``CostModel.from_yaml``); pinning its digest at campaign start makes the
    priced transaction-cost assumptions auditable against the exact bytes.
    """
    path = _loop_repo_root() / "config" / "costs.yaml"
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return "unavailable (config/costs.yaml unreadable)"


def _pythonhashseed() -> str:
    """The process ``PYTHONHASHSEED``, or an honest note when unpinned.

    Pinned so a reader knows whether hash-order-sensitive steps were reproducible
    from the environment alone; the runner's own determinism does not depend on it
    (see the seed-policy note), so an unset value is documented, not an error.
    """
    raw = os.environ.get("PYTHONHASHSEED")
    if not raw:
        return "unset (hash randomization active; runner determinism does not rely on it)"
    return raw


def _library_versions() -> dict[str, str]:
    """Key runtime library versions (python + numpy/pandas/scipy).

    Read via ``importlib.metadata`` so no heavy import is forced at prereg time;
    an unresolvable distribution is reported honestly rather than raising (the
    prereg must commit FIRST regardless, and these fields are report-only).
    """
    versions: dict[str, str] = {"python": platform.python_version()}
    for dist in ("numpy", "pandas", "scipy"):
        try:
            versions[dist] = version(dist)
        except PackageNotFoundError:
            versions[dist] = "unavailable (distribution not found)"
    return versions


def _coverage_snapshot_token(cfg: LoopConfig) -> str:
    """The coverage-registry as-of fingerprint token, or an honest note.

    Reuses the dry-guard coverage fingerprint
    (``read_coverage_fingerprint`` -> ``fingerprint_token``) so the manifest pins
    the SAME data-snapshot identity the standing loop reasons about. Best-effort /
    never-raise: a None or unreadable registry yields a documented "unavailable"
    note rather than breaking the prereg write.
    """
    if cfg.coverage_registry_path is None:
        return "unavailable (coverage_registry_path not configured)"
    try:
        return fingerprint_token(read_coverage_fingerprint(cfg.coverage_registry_path))
    except (OSError, WindowDerivationError, ValueError) as exc:
        return f"unavailable (coverage registry unreadable: {exc})"


def _reproducibility_manifest(cfg: LoopConfig) -> str:
    """The institutional #34/#71 reproducibility manifest block.

    Additive, report-only provenance for third-party recreation: pins the seed
    policy (``PYTHONHASHSEED`` + the runner's local-seed determinism), the key
    library versions, and the data-coverage snapshot the campaign runs against.
    No field enters the deterministic four-metric gate and none can change a
    verdict (BINDING RAIL); it only extends the P-3 prereg provenance surface.
    """
    libs = _library_versions()
    return (
        "## Reproducibility manifest (institutional #34/#71 — additive, report-only)\n"
        f"**PYTHONHASHSEED:** {_pythonhashseed()}\n"
        "**Process-global RNG seeding:** none — the research runner sets no "
        "process-global numpy/random seed; the pipeline's stochastic steps use "
        "explicitly-seeded local generators (``numpy.random.default_rng`` with "
        "fixed integer seeds), so results are deterministic without a process seed.\n"
        f"**Python:** {libs['python']}\n"
        f"**numpy:** {libs['numpy']}\n"
        f"**pandas:** {libs['pandas']}\n"
        f"**scipy:** {libs['scipy']}\n"
        f"**Coverage snapshot (registry as-of token):** {_coverage_snapshot_token(cfg)}\n\n"
        "Report-only provenance: this manifest pins the seed policy, environment "
        "library versions, and the data-coverage snapshot for third-party "
        "recreation; it does NOT enter the deterministic four-metric gate and "
        "changes no verdict.\n\n"
    )


def _pre_registered_gate_parameters(hypothesis: Hypothesis) -> str:
    """The D1.3 pre-registered gate-parameter block (STAGED LOCK-027 am-001).

    ``h_max`` is the maximum holding horizon in TRADING DAYS (target DTE plus the
    management-hold buffer). It sets the Newey-West bandwidth ``L = 2 * h_max``
    that BOTH gate legs use to annualize the calendar-day-aggregated P&L series
    (``lib/afml/gates.hac_annualized_sharpe``), so it must be declared BEFORE the
    campaign runs or it is a post-hoc choice. This block renders the DECLARED
    value when the hypothesis carries one and the gate's own published default
    otherwise, naming which of the two applies. It changes no threshold: the
    LOCK-027 §7 constants are untouched by D1.
    """
    declared = hypothesis.params.get("h_max")
    if declared is None:
        source = (
            f"DEFAULT — this hypothesis declares none, so the gate applies "
            f"`gates.DEFAULT_H_MAX_TRADING_DAYS` = {DEFAULT_H_MAX_TRADING_DAYS}"
        )
        value: object = DEFAULT_H_MAX_TRADING_DAYS
    else:
        source = "DECLARED by this hypothesis (params `h_max`)"
        value = declared
    return (
        "## Pre-registered gate parameters (D1.3 — STAGED LOCK-027 amendment 001)\n"
        f"**H_max (max holding horizon, TRADING DAYS):** {value} — {source}\n"
        f"**Newey-West bandwidth L = 2 * H_max:** {2 * int(value)}\n"  # type: ignore[call-overload]
        "**Use:** both gate legs SUM all events sharing a trade date and annualize "
        "the resulting calendar-day series by "
        "`sqrt(trade_dates_per_year) * mean / sqrt(LRV)` at that bandwidth, where "
        "`trade_dates_per_year` is the MEASURED trade-date rate "
        "(`n_trade_dates / span_years`; ~252 for a session-dense campaign, never "
        "a hardcoded 252 — D1.2(a)). H_max is DATA declared here in advance; it "
        "is never fitted from the campaign's realized returns, and it moves no "
        "LOCK-027 threshold.\n\n"
    )


def _pre_registered_windows(cfg: LoopConfig) -> str:
    """B2: the discovery/OOS windows the campaign will run, WITH provenance.

    The EDGE-15 audit found the committed pre-registration recorded the
    windows NOWHERE — the anti-HARKing document omitted the single most
    HARKable choice. Renders the resolved :class:`~.windows.Windows` (dates +
    ``source``: ``derived`` vs ``env-override``) when the LoopConfig carries
    it; a cfg without resolved windows (hermetic fixtures, older callers)
    omits the block rather than fabricating provenance.
    """
    windows = getattr(cfg, "windows", None)
    if windows is None:
        return ""
    # Fail-loud tie (review finding): the block claims the campaign runs
    # EXACTLY these windows — when the runner exposes its constructed
    # windows, assert identity rather than trusting the caller's threading.
    # Tolerant of stub runners (hermetic fixtures) that expose neither.
    runner = getattr(cfg, "campaign_runner", None)
    runner_disc = getattr(runner, "_discovery", None)
    runner_oos = getattr(runner, "_oos", None)
    if runner_disc is not None and tuple(runner_disc) != tuple(windows.discovery):
        raise ValueError(
            f"prereg windows/runner divergence: cfg.windows.discovery={windows.discovery} "
            f"but the campaign runner was constructed with {runner_disc} — the prereg "
            "would register windows the campaign does not run (B2 fail-loud tie)."
        )
    if runner_oos is not None and tuple(runner_oos) != tuple(windows.oos):
        raise ValueError(
            f"prereg windows/runner divergence: cfg.windows.oos={windows.oos} but the "
            f"campaign runner was constructed with {runner_oos} — the prereg would "
            "register windows the campaign does not run (B2 fail-loud tie)."
        )
    return (
        "## Pre-registered windows (B2 — the campaign runs EXACTLY these)\n"
        f"**Discovery:** {windows.discovery[0].isoformat()} .. "
        f"{windows.discovery[1].isoformat()}\n"
        f"**OOS:** {windows.oos[0].isoformat()} .. {windows.oos[1].isoformat()}\n"
        f"**Source:** {windows.source} (windows.resolve_windows provenance: "
        "'derived' = registry-derived under the R10 inequalities; "
        "'env-override' = the four RESEARCH_* env dates, validated by the "
        "same inequalities)\n\n"
    )


def _pre_registered_priced_object(hypothesis: Hypothesis) -> str:
    """B2: the FULL priced object, named field by field, + the exit policy
    verbatim WITH its sha256.

    The live EDGE-13/15 preregs carried trigger/structure/stops but omitted
    the deltas and DTE band the sims actually priced. Absent fields are NAMED
    as the sim's own frozen default — never a fabricated number (D6.1: the
    values come from the seed table/params; this block only records them).
    The stops hash is the anchor half of the managed-campaign reconciliation:
    a managed artifact will record the exit-policy hash it priced, and any
    post-hoc edit to the registered exit parameters becomes detectable
    (un-HARKable exit parameters, R1 design §4).
    """
    p = hypothesis.params

    def _field(key: str) -> str:
        value = p.get(key)
        return "sim's own frozen default (none declared)" if value is None else str(value)

    stops = p.get("stops")
    stops_block = (
        "**Exit policy (verbatim):**\n"
        f"{stops}\n"
        f"**Exit-policy sha256:** {hashlib.sha256(str(stops).encode('utf-8')).hexdigest()}\n"
        if stops is not None
        else "**Exit policy:** none declared\n"
    )
    # Review completeness fix: the fill-timing convention is registered even
    # at its default (the h_max named-default pattern) — spec_to_params emits
    # entry_timing only when non-default, so absent means t+1.
    entry_timing = p.get("entry_timing")
    entry_timing_line = (
        "**entry_timing:** t+1 (default; declared only when a seed etches a "
        "non-default fill timing — R9 dataset exemptions per the pinned "
        "Repo HEAD above)\n"
        if entry_timing is None
        else f"**entry_timing:** {entry_timing} (declared; ruling: "
        f"{p.get('entry_timing_ruling')})\n"
    )
    # R1 managed dispatch (task #10a): the managed exit policy registers
    # VERBATIM in canonical JSON with the SAME sha256 canonicalization the
    # managed artifact records (exit_policies.policy_sha256), so
    # prereg-hash == artifact-hash is checkable end-to-end. Conditional —
    # unmanaged preregs stay byte-identical; a managed flag with no declared
    # policy renders an honest config-resolution note, never a fabricated
    # hash (D6.1: this block records what params declare, nothing more).
    managed_block = ""
    if p.get("managed"):
        declared_policy = p.get("exit_policy")
        if declared_policy is not None:
            import json as _json

            from optionsr.agents.research.exit_policies import policy_sha256

            managed_block = (
                "**Managed exit pricing (R1):** params managed: true\n"
                "**Managed exit policy (verbatim, canonical JSON):**\n"
                f"{_json.dumps(declared_policy, sort_keys=True)}\n"
                f"**Managed exit-policy sha256:** {policy_sha256(declared_policy)}\n"
            )
        else:
            managed_block = (
                "**Managed exit pricing (R1):** params managed: true; no "
                "exit_policy declared in params — the runner resolves the "
                "ruled policy from config/exit_policies.yaml at run (B2 "
                "identity reconciliation; the dispatcher's --managed path "
                "always declares it)\n"
            )
    return (
        "## Pre-registered priced object (B2 — what the sims will price)\n"
        f"**Structure:** {_field('structure')}\n"
        f"**long_delta:** {_field('long_delta')}\n"
        f"**short_delta:** {_field('short_delta')}\n"
        f"**target_dte:** {_field('target_dte')}\n"
        f"**target_dte_low:** {_field('target_dte_low')}\n"
        f"**target_dte_high:** {_field('target_dte_high')}\n"
        f"{entry_timing_line}"
        f"**Universe:** {p.get('universe')} (policy: {p.get('universe_policy')})\n"
        f"{stops_block}"
        f"{managed_block}\n"
    )


def _write_prereg(cfg: LoopConfig, hypothesis: Hypothesis, cid: str) -> Path:
    cfg.prereg_dir.mkdir(parents=True, exist_ok=True)
    path = cfg.prereg_dir / f"PREREG-{cid}.md"
    # R4: render a pre-2007 mechanism-citation section ONLY when the hypothesis
    # actually carries one (params-only key, set by the generative agent under the
    # FinCAD contract). Absent -> empty string -> the prereg is byte-identical to
    # today for every curated/no-citation hypothesis (report-only default).
    citation = hypothesis.params.get("mechanism_citation")
    citation_block = (
        f"## Mechanism citation (pre-2007, required)\n{citation}\n\n" if citation else ""
    )
    body = (
        f"# PREREG {cid}\n\n"
        f"**Committed:** {cfg.now_fn().isoformat()}\n"
        f"**Hypothesis:** {hypothesis.hypothesis_id}\n"
        f"**Sleeve:** {hypothesis.sleeve_id}\n"
        f"**Edge:** {hypothesis.edge_id}\n"
        f"**Repo HEAD (campaign start):** {_repo_head_commit()}\n"
        f"**config/costs.yaml sha256 (LOCK-005):** {_costs_sha256()}\n\n"
        f"{_reproducibility_manifest(cfg)}"
        f"{_pre_registered_windows(cfg)}"
        f"{_pre_registered_gate_parameters(hypothesis)}"
        f"{_pre_registered_priced_object(hypothesis)}"
        f"## Mechanism (required)\n{hypothesis.mechanism}\n\n"
        f"{citation_block}"
        f"## Params\n{hypothesis.params}\n\n"
        "Committed FIRST, before the campaign runs (the git-order discipline). "
        "The deterministic four-metric advancement gate disposes; the Hypothesis "
        "agent has zero trading authority.\n"
    )
    path.write_text(body, encoding="utf-8")
    return path


def _board_context(hypothesis: Hypothesis, campaign: CampaignResult, gate: GateOutcome) -> str:
    metrics = ", ".join(f"{k}={v:.4f}" for k, v in sorted(gate.metrics.items()))
    return (
        f"Review sleeve {hypothesis.sleeve_id} (edge {hypothesis.edge_id}) for promotion to "
        f"current_paper.\n\nMechanism:\n{hypothesis.mechanism}\n\n"
        f"Deterministic gate: {gate.verdict} (advanced={gate.advanced}); metrics: {metrics}\n"
        f"Artifact: {campaign.artifact_uri}\nCorrelation id: {campaign.correlation_id}\n\n"
        "Return VERDICT: PASS only if AFML methodology, the recompute, and risk all clear. "
        "You may BLOCK but cannot override the deterministic gate."
    )


def _every_cycle_board(
    cfg: LoopConfig,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
) -> BoardOutcome | None:
    """Report-only Board on a non-advance cycle (``board_on_every_cycle``).

    Returns None unless the flag is set. The verdicts enrich the report and the
    CycleOutcome only -- they NEVER feed the promotion, cemetery, anomaly, or halt
    logic (the gate stays binding; this cannot promote a FAIL).
    """
    if not cfg.board_on_every_cycle:
        return None
    if campaign.status != "ok":
        detail = (
            f"BLOCKED-ON-DATA: {campaign.blocked_reason or campaign.status}. "
            "No historical test ran; review the mechanism and the data gap."
        )
    elif gate is not None:
        metrics = ", ".join(f"{k}={v:.4f}" for k, v in sorted(gate.metrics.items()))
        detail = (
            f"Deterministic gate: {gate.verdict} (advanced={gate.advanced}); metrics: {metrics}. "
            "The gate is BINDING; you cannot overturn it."
        )
    else:
        detail = "No gate result available."
    context = (
        f"Read-only critique of sleeve {hypothesis.sleeve_id} (edge {hypothesis.edge_id}) on a "
        f"NON-ADVANCE cycle.\n\nMechanism:\n{hypothesis.mechanism}\n\n{detail}\n\n"
        "Sharpen the FAIL / UNDERPOWERED / BLOCKED read. You cannot promote anything here; "
        "return VERDICT: PASS / CONCERNS / FAIL with a one-paragraph rationale."
    )
    try:
        board = run_board(cfg.reviewers, context=context)
    except LlmSpendLedgerError:
        raise
    for v in board.verdicts:
        _log(cfg, "research.board_verdict", campaign.correlation_id, role=v.role, verdict=v.verdict)
    return board


def _route_needs_human_review(
    cfg: LoopConfig, hypothesis: Hypothesis, gate: GateOutcome, cid: str, dissent: str
) -> None:
    cfg.needs_human_review_dir.mkdir(parents=True, exist_ok=True)
    path = cfg.needs_human_review_dir / f"NEEDS-REVIEW-{cid}.md"
    path.write_text(
        f"# NEEDS HUMAN REVIEW {cid}\n\n"
        f"Sleeve {hypothesis.sleeve_id} cleared the deterministic gate ({gate.verdict}) "
        f"but the Board did not unanimously PASS.\nDissent: {dissent}\n",
        encoding="utf-8",
    )


def _run_falsification_audit(
    cfg: LoopConfig, campaign: CampaignResult, cid: str
) -> dict[str, object] | None:
    """Run the R1 falsification audit (reporting-only; a failure NEVER alters the
    cycle, mirroring ``_write_memo``). Returns the verdict dict or None."""
    if cfg.falsification_audit_fn is None:
        return None
    try:
        verdict = cfg.falsification_audit_fn(campaign)
    except Exception as exc:  # report-only robustness: a slow/failing audit
        _log(cfg, "research.falsification_error", cid, error=str(exc)[:300])
        return None
    if verdict is None:
        return None
    _log(
        cfg,
        "research.falsification_verdict",
        cid,
        falsified=bool(verdict.get("falsified", False)),
        offending=",".join(str(x) for x in (verdict.get("offending_environments") or [])),
        binding=cfg.falsification_binding,
    )
    return verdict


def _write_falsification_needs_review(
    cfg: LoopConfig, hypothesis: Hypothesis, cid: str, verdict: dict[str, object]
) -> None:
    cfg.needs_human_review_dir.mkdir(parents=True, exist_ok=True)
    path = cfg.needs_human_review_dir / f"NEEDS-REVIEW-{cid}.md"
    offending = ", ".join(str(x) for x in (verdict.get("offending_environments") or []))
    path.write_text(
        f"# NEEDS HUMAN REVIEW {cid}\n\n"
        f"Sleeve {hypothesis.sleeve_id} cleared the deterministic gate but the R1 "
        f"falsification audit returned FALSIFIED with binding enabled "
        f"(RESEARCH_FALSIFICATION_BINDING).\nOffending environments: {offending}\n",
        encoding="utf-8",
    )


def _run_replication(
    cfg: LoopConfig, campaign: CampaignResult, prereg_path: Path, cid: str
) -> dict[str, object] | None:
    """Run the A2 independent-replication pre-Board prerequisite."""
    if cfg.replication_fn is None:
        return None
    out_dir = cfg.auto_promo_dir / "replication" / cid
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        report = cfg.replication_fn(
            campaign=campaign,
            prereg_path=prereg_path,
            output_dir=out_dir,
            repo_root=_loop_repo_root(),
        )
    except Exception as exc:
        report = {
            "correlation_id": cid,
            "edge_id": getattr(campaign, "sleeve_id", ""),
            "verdict": "ERROR",
            "detail": str(exc)[:500],
        }
    verdict = str(report.get("verdict", "UNKNOWN"))
    _log(cfg, "research.replication_verdict", cid, verdict=verdict)
    return report


def _write_replication_needs_review(
    cfg: LoopConfig,
    hypothesis: Hypothesis,
    cid: str,
    replication: dict[str, object],
) -> None:
    cfg.needs_human_review_dir.mkdir(parents=True, exist_ok=True)
    path = cfg.needs_human_review_dir / f"NEEDS-REVIEW-{cid}.md"
    verdict = str(replication.get("verdict", "UNKNOWN"))
    detail = str(replication.get("detail") or replication.get("notes") or "")[:1000]
    path.write_text(
        f"# NEEDS HUMAN REVIEW {cid}\n\n"
        f"Sleeve {hypothesis.sleeve_id} cleared the deterministic gate but the "
        f"A2 independent-replication prerequisite did not return REPRODUCED.\n"
        f"Replication verdict: {verdict}\n\n{detail}\n",
        encoding="utf-8",
    )


def _route_discovery_inbox(
    cfg: LoopConfig, hypothesis: Hypothesis, campaign: CampaignResult, cid: str
) -> None:
    """Append a blocked-on-data edge to the discovery inbox (NOT the cemetery)."""
    if cfg.discovery_inbox_path is None:
        return
    cfg.discovery_inbox_path.parent.mkdir(parents=True, exist_ok=True)
    if not cfg.discovery_inbox_path.exists():
        cfg.discovery_inbox_path.write_text(
            "# Discovery inbox — edges blocked on data/engine capture\n\n"
            "Edges whose trigger data is not in the historical store (or whose "
            "structure has no simulator wired). NOT cemeteried — eligible again "
            "once the data/engine lands.\n\n",
            encoding="utf-8",
        )
    entry = (
        f"- [{cfg.now_fn().date().isoformat()}] {hypothesis.edge_id} "
        f"(sleeve {hypothesis.sleeve_id}, cid {cid}): {campaign.status} — "
        f"{campaign.blocked_reason}\n"
    )
    with cfg.discovery_inbox_path.open("a", encoding="utf-8") as fh:
        fh.write(entry)


def _park_provisional_retest(
    cfg: LoopConfig,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    cid: str,
    *,
    verdict: str,
    stamped: str,
    human_condition: str,
) -> tuple[list[dict[str, object]], dict[str, object]] | None:
    """Append ONE provisional retest entry from ``campaign.coverage`` (P3.4).

    The single seam both provisional dispositions share: a gate FAIL measured on
    a known gap (FAIL-PROVISIONAL) and a blocked-on-data edge whose absent
    trigger column maps to a known gap (BLOCKED-PROVISIONAL). Parking is
    attempted only when the deterministic coverage report positively says
    ``covered is False`` AND a queue path is wired; otherwise returns None (the
    caller takes its unchanged non-provisional path). The recorded
    ``retest_condition`` (datasets x universe x window) is what re-arms the
    entry — via the SAME fail-closed :func:`data_coverage.window_covered`
    predicate for both dispositions — so ``verdict``/``stamped`` are disposition
    LABELS only and never change the re-arm math. Returns ``(gaps, blind)`` for
    the caller's log line when it parked.
    """
    coverage = campaign.coverage or {}
    if coverage.get("covered") is not False or cfg.retest_queue_path is None:
        return None
    gaps = [g for g in coverage.get("gaps", []) if isinstance(g, dict)]
    condition_datasets = sorted({str(g.get("dataset", "")) for g in gaps} - {""})
    append_retest_entry(
        cfg.retest_queue_path,
        edge_id=hypothesis.edge_id,
        sleeve_id=hypothesis.sleeve_id,
        correlation_id=cid,
        verdict=verdict,
        gaps=gaps,
        condition_datasets=condition_datasets,
        universe=[str(t) for t in coverage.get("universe", [])],
        window=(
            str(coverage.get("discovery_window", ["", ""])[0]),
            str(coverage.get("oos_window", ["", ""])[1]),
        ),
        human_condition=human_condition,
        queued_by=_ACTOR,
        now=cfg.now_fn(),
        stamped=stamped,
    )
    blind = coverage.get("blind_trading_days", {})
    return gaps, blind if isinstance(blind, dict) else {}


def _write_memo(
    cfg: LoopConfig,
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    gate: GateOutcome | None,
    board: BoardOutcome | None,
    stage: str,
    cid: str,
) -> None:
    """Run the memo chain (reporting-only; a failure never alters the cycle)."""
    if cfg.memo_fn is None:
        return
    try:
        path = cfg.memo_fn(
            hypothesis=hypothesis,
            campaign=campaign,
            gate=gate,
            board=board,
            stage=stage,
            correlation_id=cid,
            now=cfg.now_fn(),
        )
    except LlmSpendLedgerError:
        raise
    except Exception as exc:
        _log(cfg, "research.memo_chain_error", cid, stage=stage, error=str(exc)[:300])
        return
    if path is not None:
        _log(cfg, "research.memo_written", cid, memo_path=str(path), stage=stage)


def _write_report(
    cfg: LoopConfig,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
    board: BoardOutcome | None,
    outcome: str,
    cid: str,
) -> None:
    """Write the per-campaign edge report (every campaign, pass / fail / blocked)."""
    # The FINAL memo rides every terminal outcome, whether or not an edge
    # report is also configured (memo_fn None -> no-op).
    _write_memo(cfg, hypothesis, campaign, gate, board, outcome, cid)
    if cfg.report_fn is None:
        return
    path = cfg.report_fn(
        hypothesis=hypothesis,
        campaign=campaign,
        gate=gate,
        board=board,
        outcome=outcome,
        correlation_id=cid,
        now=cfg.now_fn(),
    )
    _log(cfg, "research.edge_report_written", cid, report_path=str(path), outcome=outcome)


def run_cycle(cfg: LoopConfig) -> CycleOutcome:
    """Run one full loop cycle. Returns the outcome; never raises on a Board error."""
    cid = cfg.cid_factory()

    # 1. preflight controls (enable flag, kill file at top, cap, anomaly)
    halt = cfg.controls.preflight_halt_reason()
    if halt:
        _log(cfg, "research.loop_halt", cid, reason=halt)
        return CycleOutcome(stage="halted", correlation_id=cid, halt_reason=halt)

    # 2. hypothesis (mechanism required, else skip). The skip set is the
    #    cemetery moratoria (lift-aware, PR-DATA-TRUST-048) UNION the pending
    #    retest queue: provisional is NOT free-to-re-propose on the same blind
    #    data — a queued edge re-arms only when its recorded gaps close.
    dead = dead_signal_ids(
        cfg.cemetery_path,
        lifts_path=cfg.cemetery_lifts_path,
        coverage_registry_path=cfg.coverage_registry_path,
        retest_queue_path=cfg.retest_queue_path,
    )
    pending_retest = (
        pending_retest_edge_ids(
            cfg.retest_queue_path,
            registry_path=cfg.coverage_registry_path,
            capabilities_path=cfg.capabilities_registry_path,
        )
        if cfg.retest_queue_path is not None
        else []
    )
    skip = sorted(set(dead) | set(pending_retest))
    hypothesis = cfg.hypothesis_agent.propose(backlog=cfg.backlog, cemetery_signal_ids=skip)
    if hypothesis is None:
        _log(
            cfg,
            "research.hypothesis_skipped",
            cid,
            reason="no admissible hypothesis / no mechanism",
        )
        return CycleOutcome(stage="skipped_no_mechanism", correlation_id=cid)
    _log(
        cfg,
        "research.hypothesis_drafted",
        cid,
        sleeve=hypothesis.sleeve_id,
        hypothesis_id=hypothesis.hypothesis_id,
        edge=hypothesis.edge_id,
    )

    # 3. cemetery / retest-queue check (skip dead or queued cells)
    if hypothesis.sleeve_id in pending_retest or hypothesis.edge_id in pending_retest:
        _log(cfg, "research.retest_queue_skip", cid, signal=hypothesis.edge_id)
        return CycleOutcome(stage="skipped_retest_queue", correlation_id=cid, hypothesis=hypothesis)
    if hypothesis.sleeve_id in dead or hypothesis.edge_id in dead:
        _log(cfg, "research.cemetery_skip", cid, signal=hypothesis.edge_id)
        return CycleOutcome(stage="skipped_cemetery", correlation_id=cid, hypothesis=hypothesis)

    # B3 cid unification: hand THIS cycle's correlation id to the runner via
    # the params seam it already honors (campaign_runner.run reads
    # params["correlation_id"] before minting its own). Without this the
    # artifact file was named by a SECOND uuid and linked to the
    # prereg/memo/charts only through hypothesis_id (true of both live
    # EDGE-13/15 records). Set BEFORE the prereg write so the pre-registered
    # params and the params the runner receives are the SAME object state —
    # one cycle, one id, everywhere.
    hypothesis.params["correlation_id"] = cid

    # 4. write + commit the prereg FIRST (git-order discipline; the audit trail)
    prereg_path = _write_prereg(cfg, hypothesis, cid)
    # `research.prereg_committed` is the anti-HARKing attestation that
    # scripts/verify_evidence_chain.py resolves to a reachable commit, so it may
    # be emitted ONLY when a commit actually landed. It was previously emitted
    # unconditionally — even when prereg_commit_fn was None — which made the
    # ledger assert commits that never happened. A failure is reported as its
    # own event (the persist.push_failed precedent) and never raises: the prereg
    # markdown is on disk either way, and the cycle continues.
    if cfg.prereg_commit_fn is None:
        _log(
            cfg,
            "research.prereg_commit_failed",
            cid,
            prereg_path=str(prereg_path),
            reason="no prereg_commit_fn configured",
        )
    elif cfg.prereg_commit_fn(prereg_path, f"prereg: {hypothesis.hypothesis_id} ({cid})") is True:
        _log(cfg, "research.prereg_committed", cid, prereg_path=str(prereg_path))
    else:
        _log(
            cfg,
            "research.prereg_commit_failed",
            cid,
            prereg_path=str(prereg_path),
            reason="prereg_commit_fn did not report a landed commit",
        )

    # kill file re-checked mid-cycle, before the expensive campaign
    if cfg.controls.kill_requested():
        reason = "kill file present (mid-cycle)"
        _log(cfg, "research.loop_halt", cid, reason=reason)
        return CycleOutcome(
            stage="halted",
            correlation_id=cid,
            hypothesis=hypothesis,
            prereg_path=str(prereg_path),
            halt_reason=reason,
        )

    # 5. run the campaign (regime-agnostic until the verdict is GREEN); the
    # hypothesis carries the cycle cid in params (set above, pre-prereg).
    regime_on = cfg.regime_verdict == "GREEN"
    campaign = cfg.campaign_runner.run(hypothesis, regime_conditioning=regime_on)
    _log(
        cfg,
        "research.campaign_launched",
        cid,
        sleeve=hypothesis.sleeve_id,
        n_study=campaign.n_study,
        regime_conditioning=regime_on,
    )

    # 5b. blocked-on-data / -engine: the trigger data is not in the historical
    #     store (or no simulator is wired for the structure). The gate never runs
    #     on a non-"ok" result and nothing is ever cemeteried (no fabricated
    #     test); the edge report is always written.
    #
    #     P3.4 re-entry: when the runner attached a coverage report that
    #     POSITIVELY names a KNOWN gap (``covered is False``) for the absent
    #     trigger column's dataset, park the edge in the retest queue as
    #     BLOCKED-PROVISIONAL so it re-enters autonomously when the recorded
    #     coverage lands (the SAME fail-closed re-arm rule as FAIL-PROVISIONAL)
    #     and is folded into the skip set until then (no re-block churn). A block
    #     with UNKNOWN coverage (no known gap, an unwired queue, the frozen
    #     ``cores`` vocabulary, or blocked-on-engine) keeps the pre-P3.4 path:
    #     the discovery inbox, where a human decides re-entry — the honest choice
    #     for a dataset the registry cannot re-arm (P1.4 alias liveness limit).
    if campaign.status != "ok":
        parked = _park_provisional_retest(
            cfg,
            hypothesis,
            campaign,
            cid,
            verdict=campaign.status,
            stamped="BLOCKED-PROVISIONAL (data coverage)",
            human_condition=(
                "coverage_end >= oos_end for the recorded gap datasets -> the "
                "absent trigger column lands -> re-run the full campaign"
            ),
        )
        if parked is not None:
            gaps, blind = parked
            board = _every_cycle_board(cfg, hypothesis, campaign, None)
            _write_report(cfg, hypothesis, campaign, None, board, "blocked_provisional_data", cid)
            _log(
                cfg,
                "research.blocked_provisional_data",
                cid,
                signal=hypothesis.edge_id,
                status=campaign.status,
                gap_ids=[str(g.get("id", "")) for g in gaps],
                blind_discovery=blind.get("discovery", 0),
                blind_oos=blind.get("oos", 0),
            )
            return CycleOutcome(
                stage="blocked_provisional_data",
                correlation_id=cid,
                hypothesis=hypothesis,
                board=board,
                campaign=campaign,
                prereg_path=str(prereg_path),
            )
        _route_discovery_inbox(cfg, hypothesis, campaign, cid)
        board = _every_cycle_board(cfg, hypothesis, campaign, None)
        _write_report(cfg, hypothesis, campaign, None, board, "blocked", cid)
        _log(cfg, "research.blocked", cid, status=campaign.status, reason=campaign.blocked_reason)
        return CycleOutcome(
            stage="blocked",
            correlation_id=cid,
            hypothesis=hypothesis,
            board=board,
            campaign=campaign,
            prereg_path=str(prereg_path),
        )

    # 5c. PR-GATE-GLOBAL-MULTIPLICITY: a GENERATED edge's gate must deflate
    #     against the cumulative generated-family multiplicity, not just its own
    #     grid. Source the effective n_study floor here, BEFORE the gate, and
    #     INCLUDE the current campaign (the family count read counts itself); the
    #     manifest increment lands AFTER the gate (step 7b), mirroring the global
    #     trial manifest's ordering, so the current cycle is never double-counted.
    #     gates.py is untouched: only how n_study is SOURCED changes, via the
    #     existing stage_b_gate / delta1_oos_verdict n_study/n_trials signatures.
    #     Inert for every non-generated campaign (the default today) ->
    #     byte-identical: campaign.n_study is unchanged and the manifest untouched.
    local_n_study = campaign.n_study
    if campaign.generated and cfg.generated_family_count_fn is not None:
        # PR-GEN-MANIFEST-DURABILITY (LOCK-036): the read-before-gate seam runs the
        # fail-closed monotonic guard. A working-tree counter below the committed
        # high-water mark (a git reset --hard / fresh clone / drift) would collapse
        # the n_study floor and UNDER-deflate this generated edge — so we record a
        # CRITICAL anomaly and HALT rather than gate against a stale, too-low count.
        # A reset weakens nothing silently.
        try:
            family_count = cfg.generated_family_count_fn(local_n_study)
        except GeneratedManifestResetError as exc:
            cfg.controls.anomaly.record("generated_manifest_reset", str(exc), critical=True)
            reason = f"generated-family counter regressed (fail-closed, LOCK-036): {exc}"
            _log(cfg, "research.loop_halt", cid, reason=reason)
            return CycleOutcome(
                stage="halted",
                correlation_id=cid,
                hypothesis=hypothesis,
                campaign=campaign,
                prereg_path=str(prereg_path),
                halt_reason=reason,
            )
        effective_n_study = max(local_n_study, family_count)
        if effective_n_study != campaign.n_study:
            campaign = replace(campaign, n_study=effective_n_study)
        _log(
            cfg,
            "research.generated_family_deflation",
            cid,
            local_n_study=local_n_study,
            family_count=family_count,
            effective_n_study=effective_n_study,
        )

    # 5d. PRE-GATE memo (B-6): the memo artifact exists before the gate
    # adjudicates — prereg honesty for the quant-memo chain. Reporting-only.
    _write_memo(cfg, hypothesis, campaign, None, None, "pre_gate", cid)

    # 5e. R9(a) sigma_SR EMPIRICAL-PATH CONFIG SEAM (LOCK-035 amendment 002 D4;
    #     FUGU_TRANSITION_PROMPT_2026-07-19.md:128 condition (c) -- "the
    #     empirical path activating only behind the config seam"). The empirical
    #     cross-trial sigma_SR may activate ONLY by flipping
    #     ``config/sigma_sr_empirical.yaml`` binding:true against a ratified
    #     activating amendment, never by a silent code edit. The default (and the
    #     only supported value this cycle) is binding:false ->
    #     ``CampaignResult.trial_sharpes`` stays None and the gate is
    #     byte-identical to pre-R9(a). The populator is deliberately NOT built
    #     (DF-6 precondition: sigma_trial measured on ~100 CLUSTERED trials), so a
    #     premature flip HALTS loudly instead of silently doing nothing.
    if sigma_sr_empirical_binding():
        reason = (
            "config/sigma_sr_empirical.yaml sets binding: true, but the empirical "
            "cross-trial sigma_SR populator is not built and no activating LOCK "
            "amendment is ratified (LOCK-035 amendment 002 D4). Fail-closed."
        )
        _log(cfg, "research.loop_halt", cid, reason=reason)
        return CycleOutcome(
            stage="halted",
            correlation_id=cid,
            hypothesis=hypothesis,
            campaign=campaign,
            prereg_path=str(prereg_path),
            halt_reason=reason,
        )

    # 6. evaluate the deterministic gate (BINDING; lib/afml/gates.py only)
    gate = cfg.gate_fn(campaign)
    # R9(a) (LOCK-035 amendment 002 D2): tag the ledger row with the UNIT of the
    # Sharpe columns and the BASIS of the DSR. ``net_sharpe`` / ``oos_net_sharpe``
    # here are sqrt(events/yr)-ANNUALIZED (LOCK-027 §3,
    # ``gates._annualized_sharpe``) and 4dp-rounded below -- they are NOT the
    # per-event unit ``dsr.deflated_sharpe(trial_sharpes=...)`` consumes, and no
    # sigma_trial reader may feed them to it. The DSR itself is published on the
    # estimation-noise sigma_SR fallback (lower-bound hurdle) until D4 activates,
    # which the 5e seam guarantees is still the case at this line.
    _log(
        cfg,
        "research.gate_result",
        cid,
        verdict=gate.verdict,
        advanced=gate.advanced,
        sharpe_units="annualized_sqrt_events_per_year",
        dsr_sigma_sr_basis="estimation_noise_lower_bound",
        **{k: round(v, 4) for k, v in gate.metrics.items()},
    )

    # 7. trial manifest +1
    if cfg.trial_increment_fn is not None:
        n = cfg.trial_increment_fn()
        _log(cfg, "research.trial_logged", cid, n=n)

    # 7b. PR-GATE-GLOBAL-MULTIPLICITY: record this GENERATED campaign in the
    #     generated-family manifest (its configuration count) AFTER the gate has
    #     adjudicated it, so the NEXT generated campaign's family count includes
    #     it. No-op for non-generated campaigns. The increment is intentionally
    #     after the gate (the read at 5c added this cycle synthetically), so the
    #     family count the gate saw this cycle and the disk state stay consistent.
    if campaign.generated and cfg.generated_trial_increment_fn is not None:
        gen_n = cfg.generated_trial_increment_fn(
            grid_size=local_n_study,
            edge_id=hypothesis.edge_id,
            correlation_id=cid,
        )
        _log(cfg, "research.generated_trial_logged", cid, n=gen_n, grid_size=local_n_study)

    # 8. dispositions
    if gate.verdict == "FAIL":
        # P0-1(b) pre-commitment (operator-ruled 2026-08-12, SESSION-27
        # addendum 6): a SYSTEM-campaign FAIL falsifies the UNMANAGED VARIANT
        # only — the verdict STANDS as measured, but the cell parks on the
        # retest queue conditioned on the managed-exit pricing capability (R1)
        # landing. The cemetery is NEVER written for it; an unwired queue
        # raises rather than falling open into a burial. Checked BEFORE the
        # 048 coverage route so a gapped system FAIL parks exactly once,
        # carrying its gap datasets as an ADDITIONAL re-arm condition.
        # Defense-in-depth (review adoption): key system-ness on BOTH the
        # hypothesis's self-declared params AND the campaign's own coverage
        # report — the never-bury invariant binds to what actually RAN, so a
        # divergence between the two defers rather than buries.
        _coverage_for_predicate = campaign.coverage or {}
        if str(hypothesis.params.get("dataset", "")).startswith(SYSTEM_DATASET_PREFIX) or str(
            _coverage_for_predicate.get("dataset") or ""
        ).startswith(SYSTEM_DATASET_PREFIX):
            if cfg.retest_queue_path is None:
                raise SystemFailRoutingError(
                    f"{hypothesis.edge_id}: system-campaign FAIL requires a wired "
                    "retest queue (cfg.retest_queue_path is None); refusing to "
                    "bury under the P0-1(b) pre-commitment."
                )
            coverage = _coverage_for_predicate
            sys_gaps = (
                [g for g in coverage.get("gaps", []) if isinstance(g, dict)]
                if coverage.get("covered") is False
                else []
            )
            sys_condition_datasets = sorted({str(g.get("dataset", "")) for g in sys_gaps} - {""})
            append_retest_entry(
                cfg.retest_queue_path,
                edge_id=hypothesis.edge_id,
                sleeve_id=hypothesis.sleeve_id,
                correlation_id=cid,
                verdict=gate.verdict,
                gaps=sys_gaps,
                condition_datasets=sys_condition_datasets,
                universe=[str(t) for t in coverage.get("universe", [])],
                window=(
                    str((coverage.get("discovery_window") or ["", ""])[0]),
                    str((coverage.get("oos_window") or ["", ""])[1]),
                ),
                human_condition=(
                    "managed-exit pricing capability (R1) lands "
                    "(config/capabilities.yaml: managed-exit-pricing-r1 landed: true)"
                    + (
                        " AND coverage_end >= oos_end for the recorded gap datasets"
                        if sys_condition_datasets
                        else ""
                    )
                    + " -> re-run the full campaign"
                ),
                queued_by=_ACTOR,
                now=cfg.now_fn(),
                stamped="FAIL-DEFERRED (unmanaged variant; P0-1 pre-commitment)",
                condition_capability=_MANAGED_EXIT_CAPABILITY,
            )
            _log(
                cfg,
                "research.fail_deferred_system",
                cid,
                signal=hypothesis.edge_id,
                capability=_MANAGED_EXIT_CAPABILITY,
                gap_count=len(sys_gaps),
            )
            board = _every_cycle_board(cfg, hypothesis, campaign, gate)
            _write_report(cfg, hypothesis, campaign, gate, board, "fail_deferred_system", cid)
            return CycleOutcome(
                stage="fail_deferred_system",
                correlation_id=cid,
                hypothesis=hypothesis,
                gate=gate,
                board=board,
                campaign=campaign,
                prereg_path=str(prereg_path),
            )
        # PR-DATA-TRUST-048: a FAIL measured on windows overlapping KNOWN data
        # gaps is an artifact, not a falsification -> RETEST QUEUE, not the
        # cemetery. The predicate is deterministic (data_coverage); the gate
        # verdict itself STANDS as measured — only WHERE it routes changes.
        # Fail-safe: coverage absent (hermetic stubs / UNKNOWN status) or an
        # unwired queue path (cfg.retest_queue_path=None) keeps covered=True
        # semantics and buries exactly as pre-048.
        coverage = campaign.coverage or {}
        parked = _park_provisional_retest(
            cfg,
            hypothesis,
            campaign,
            cid,
            verdict=gate.verdict,
            stamped="FAIL-PROVISIONAL (data coverage)",
            human_condition=(
                "coverage_end >= oos_end for the recorded gap datasets "
                "-> re-run the full campaign on completed data"
            ),
        )
        if parked is not None:
            gaps, blind = parked
            _log(
                cfg,
                "research.fail_provisional_data",
                cid,
                signal=hypothesis.edge_id,
                gap_ids=[str(g.get("id", "")) for g in gaps],
                blind_discovery=blind.get("discovery", 0),
                blind_oos=blind.get("oos", 0),
            )
            board = _every_cycle_board(cfg, hypothesis, campaign, gate)
            _write_report(cfg, hypothesis, campaign, gate, board, "fail_provisional_data", cid)
            return CycleOutcome(
                stage="fail_provisional_data",
                correlation_id=cid,
                hypothesis=hypothesis,
                gate=gate,
                board=board,
                campaign=campaign,
                prereg_path=str(prereg_path),
            )
        if coverage.get("covered") is False:
            # A KNOWN-gapped FAIL with no queue wired (retest_queue_path=None)
            # buries per the pre-048 path — but never silently.
            _log(cfg, "research.coverage_route_unwired", cid, signal=hypothesis.edge_id)
        buried = write_failed_cells(cfg.cemetery_path, campaign.cells, now=cfg.now_fn())
        _log(cfg, "research.cemetery_write", cid, buried=buried)
        board = _every_cycle_board(cfg, hypothesis, campaign, gate)
        _write_report(cfg, hypothesis, campaign, gate, board, "gate_fail", cid)
        return CycleOutcome(
            stage="gate_fail",
            correlation_id=cid,
            hypothesis=hypothesis,
            gate=gate,
            board=board,
            campaign=campaign,
            prereg_path=str(prereg_path),
        )

    if gate.verdict == "UNDERPOWERED":
        _log(cfg, "research.gate_underpowered", cid)  # no FAIL, no cemetery (LOCK-027)
        board = _every_cycle_board(cfg, hypothesis, campaign, gate)
        _write_report(cfg, hypothesis, campaign, gate, board, "gate_underpowered", cid)
        return CycleOutcome(
            stage="gate_underpowered",
            correlation_id=cid,
            hypothesis=hypothesis,
            gate=gate,
            board=board,
            campaign=campaign,
            prereg_path=str(prereg_path),
        )

    # gate.verdict == "ADVANCE": a survivor. R1 falsification audit runs FIRST
    # (report-only by default). It is a CONTROL, not an alpha trial: it consumes
    # no trial ledger and never touches the gate constants (LOCK-027). Non-binding
    # (the default) -> the verdict is recorded and the survivor proceeds to the
    # Board exactly as today. Binding (RESEARCH_FALSIFICATION_BINDING) AND
    # FALSIFIED -> the survivor is routed to human review WITHOUT consulting the
    # Board (LOCK-035 draft).
    falsification = _run_falsification_audit(cfg, campaign, cid)
    if falsification is not None:
        write_falsification_record(
            cfg.auto_promo_dir,
            correlation_id=cid,
            verdict=falsification,
            now=cfg.now_fn(),
        )
    if (
        cfg.falsification_binding
        and falsification is not None
        and bool(falsification.get("falsified", False))
    ):
        offending = ", ".join(str(x) for x in (falsification.get("offending_environments") or []))
        cfg.controls.anomaly.record("falsification", offending, critical=False)
        _write_falsification_needs_review(cfg, hypothesis, cid, falsification)
        _write_report(cfg, hypothesis, campaign, gate, None, "falsified_blocked", cid)
        _log(cfg, "research.falsified_blocked", cid, offending=offending)
        return CycleOutcome(
            stage="falsified_blocked",
            correlation_id=cid,
            hypothesis=hypothesis,
            gate=gate,
            campaign=campaign,
            prereg_path=str(prereg_path),
            falsification=falsification,
        )

    # A2: independent replication is a hard pre-Board prerequisite once wired.
    # It runs AFTER deterministic gate + R1 falsification, BEFORE run_board; any
    # non-REPRODUCED result parks the survivor for human review and cannot reach
    # a promotion PR.
    replication = _run_replication(cfg, campaign, prereg_path, cid)
    if replication is not None and str(replication.get("verdict", "")) != "REPRODUCED":
        verdict = str(replication.get("verdict", "UNKNOWN"))
        cfg.controls.anomaly.record("replication", verdict, critical=False)
        _write_replication_needs_review(cfg, hypothesis, cid, replication)
        _write_report(cfg, hypothesis, campaign, gate, None, "replication_blocked", cid)
        _log(cfg, "research.replication_blocked", cid, verdict=verdict)
        return CycleOutcome(
            stage="replication_blocked",
            correlation_id=cid,
            hypothesis=hypothesis,
            gate=gate,
            campaign=campaign,
            prereg_path=str(prereg_path),
            falsification=falsification,
            replication=replication,
        )

    # ONLY now is the Board consulted, so a deterministic FAIL can never be
    # overridden by an LLM (LOCK-030 D3).
    context = _board_context(hypothesis, campaign, gate)
    board = run_board(cfg.reviewers, context=context)
    for v in board.verdicts:
        _log(
            cfg,
            "research.board_verdict",
            cid,
            role=v.role,
            verdict=v.verdict,
            report_uri=v.report_uri,
        )

    if not board.unanimous_pass:
        dissent = ", ".join(f"{v.role}:{v.verdict}" for v in board.dissent)
        # A Board-agent ERROR (a reviewer that raised / could not run) is a
        # CRITICAL anomaly -> immediate halt; a substantive CONCERNS/FAIL is an
        # ordinary dissent counting toward the repeated-dissent halt.
        errored = any(v.errored for v in board.dissent)
        cfg.controls.anomaly.record("board_dissent", dissent, critical=errored)
        _route_needs_human_review(cfg, hypothesis, gate, cid, dissent)
        _write_report(cfg, hypothesis, campaign, gate, board, "board_blocked", cid)
        _log(cfg, "research.board_blocked", cid, dissent=dissent, errored=errored)
        return CycleOutcome(
            stage="board_blocked",
            correlation_id=cid,
            hypothesis=hypothesis,
            gate=gate,
            board=board,
            campaign=campaign,
            prereg_path=str(prereg_path),
            falsification=falsification,
            replication=replication,
        )

    # 9. unanimous PASS + ADVANCE -> consume a cap slot, write the record, then
    #    call promote_fn — in production ALWAYS the held-record writer (R6',
    #    LOCK-030 am-001 A2), never a registry write; the operator's squash-merge
    #    of the promo PR promotes outside this process. Consume the per-period
    #    promotion-cap slot BEFORE calling promote_fn (fail-safe ordering: if
    #    promote_fn fails, the cap is over-counted, never under-counted, so a
    #    failed write can never let an extra promotion slip).
    cfg.controls.record_promotion()
    record_path = write_auto_promotion_record(
        cfg.auto_promo_dir,
        correlation_id=cid,
        hypothesis=hypothesis,
        gate=gate,
        board=board,
        now=cfg.now_fn(),
    )
    _log(cfg, "research.auto_promotion_record_written", cid, record_path=str(record_path))

    cfg.promote_fn(
        slot="current_paper",
        key=hypothesis.sleeve_id,
        artifact_uri=campaign.artifact_uri,
        metrics=gate.metrics,
        lock_ref="LOCK-030",
        initiated_by="research_loop",
        promoted_by=f"AUTO-PROMO-{cid}",
    )
    cfg.controls.anomaly.record("promotion", hypothesis.sleeve_id)
    _write_report(cfg, hypothesis, campaign, gate, board, "promoted", cid)
    _log(
        cfg,
        "research.promotion",
        cid,
        sleeve=hypothesis.sleeve_id,
        from_tier="RESEARCH-RESTART",
        to_tier="current_paper",
        promoted_by=f"AUTO-PROMO-{cid}",
    )
    return CycleOutcome(
        stage="promoted",
        correlation_id=cid,
        hypothesis=hypothesis,
        gate=gate,
        board=board,
        campaign=campaign,
        prereg_path=str(prereg_path),
        promoted=True,
        auto_promotion_record=str(record_path),
        falsification=falsification,
        replication=replication,
    )


def run_loop(cfg: LoopConfig, *, max_cycles: int | None = None) -> list[CycleOutcome]:
    """Self-launch cycles until a control halts the loop (kill / cap / anomaly).

    ``max_cycles`` bounds the loop for tests / a single scheduler tick.
    """
    outcomes: list[CycleOutcome] = []
    n = 0
    while max_cycles is None or n < max_cycles:
        halt = cfg.controls.preflight_halt_reason()
        if halt:
            outcomes.append(CycleOutcome(stage="halted", correlation_id="", halt_reason=halt))
            break
        outcome = run_cycle(cfg)
        outcomes.append(outcome)
        if outcome.stage == "halted":
            break
        n += 1
    return outcomes
