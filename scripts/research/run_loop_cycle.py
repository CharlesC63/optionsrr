#!/usr/bin/env python
"""One autonomous research-loop cycle (PR-Autonomous-Team-Wiring). SHIPS DISABLED.

This is the scheduler entry point (driven by the launchd plist template alongside
it). It is **disabled by default**: the loop never self-arms. Arming is a
separate, explicit operator action:

  1. create the enable flag:   touch optionsr_logs/research/ENABLED
  2. (optionally) install the daily launchd job (P3.1, operator-only, literal
     GATE 4 ack required):
       scripts/research/arm_research_loop.sh arm --operator-ack "proceed GATE 4 daily"

The kill file halts immediately at any time:

      touch optionsr_logs/research/KILL

When armed, :func:`build_loop_config` wires the REAL autonomous team into
``LoopConfig`` and one cycle runs:

  quant proposes an edge (``ClaudeHypothesisAgent``) -> the engine backtests it
  over the lake (``EdgeCampaignRunner``) -> the deterministic four-metric gate
  decides (``evaluate_gate``, binding) -> on a survivor the three-reviewer Board
  (Fable 5 primary per LOCK-040 am-002) signs off (``ClaudeBoardReviewer`` x3) ->
  an edge report is written -> the would-be promotion is HELD durably for the
  operator's squash-merge (station 5, LOCK-030 am-001 staged).

Safety (R6' -- LOCK-030 am-001 A2, staged): there is NO code path from the
research loop to a registry write under any environment setting. ``promote_fn``
is unconditionally the held-record writer (:func:`_make_promote_fn`); entry to
``current_paper`` happens only via the operator's squash-merge of the
``promo/<key>`` PR followed by ``scripts/promote.py --from-merged-manifest``
-- outside this process. No live-order / broker path is reachable from
``agents/research``. Requires the ``anthropic`` SDK + ``ANTHROPIC_API_KEY`` in
``~/.optionsrr/.env`` when armed.

Not part of CI (it needs the key + the network). The hermetic tests exercise the
loop with stub agents; the operator smoke (``scripts/research/smoke_one_cycle.py``)
exercises this real path once, supervised.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple
from urllib.parse import urlparse

if TYPE_CHECKING:
    from optionsr.agents.research.loop import LoopConfig

_REPO_ROOT = Path(__file__).resolve().parents[2]
_RESEARCH_DIR = _REPO_ROOT / "optionsr_logs" / "research"
_ENABLE_FLAG = _RESEARCH_DIR / "ENABLED"
_KILL_FILE = _RESEARCH_DIR / "KILL"
_CYCLE_LOCK = _RESEARCH_DIR / "CYCLE.lock"
_CYCLE_LEDGER = _RESEARCH_DIR / "CYCLES_LEDGER.md"
_CAP_STATE = _RESEARCH_DIR / "promotion_cap_state.json"
_LLM_BUDGET_NOTICE = _RESEARCH_DIR / "LLM_BUDGET_NOTICE.md"
# Anthropic credit-halt marker (Phase-0 item 3): written when the VENDOR
# rejects calls with 400 "credit balance is too low" (billing death the
# internal spend rail cannot see — 2026-07: 415 CRASHED ticks with the rail
# unbreached). NEVER the KILL file, and NO code path clears it: the operator
# deletes it manually after restoring credits. While it stands, every tick
# short-circuits before any client/network work (fail closed).
_CREDIT_HALT = _RESEARCH_DIR / "CREDIT_HALT"
_CREDIT_HALT_NOTICE = _RESEARCH_DIR / "CREDIT_HALT_NOTICE.md"

_BACKLOG_PATH = _RESEARCH_DIR / "EDGE_BACKLOG.md"
_CHARTER_PATH = _REPO_ROOT / "docs" / "charters" / "EDGE_CHARTER_SHARED.md"
_AGENT_PROMPT_DIR = _REPO_ROOT / ".claude" / "agents"
_AUDITS_DIR = _REPO_ROOT / "optionsr_logs" / "audits"
_REPORTS_DIR = _REPO_ROOT / "optionsr_logs" / "reports"
_PREREG_DIR = _RESEARCH_DIR / "prereg"
_AUTO_PROMO_DIR = _RESEARCH_DIR / "auto_promo"
_NEEDS_REVIEW_DIR = _RESEARCH_DIR / "needs_human_review"
_DISCOVERY_INBOX = _REPO_ROOT / "optionsr_logs" / "discovery_inbox.md"
_CEMETERY_PATH = _REPO_ROOT / "data" / "cemetery.parquet"
_ARTIFACT_DIR = _RESEARCH_DIR / "artifacts"
# PR-DATA-TRUST-048 coverage-aware dispositions: the lifts file and the
# coverage registry are operator/harvest-PR-merged (the loop only READS them);
# the retest queue is the loop's append-only FAIL-PROVISIONAL parking.
_CEMETERY_LIFTS_PATH = _REPO_ROOT / "data" / "cemetery_lifts.yaml"
_COVERAGE_REGISTRY_PATH = _REPO_ROOT / "config" / "data_coverage.yaml"
_CAPABILITIES_REGISTRY_PATH = _REPO_ROOT / "config" / "capabilities.yaml"
_RETEST_QUEUE_PATH = _RESEARCH_DIR / "retest_queue.md"
# PR-GATE-GLOBAL-MULTIPLICITY (LOCK-035): the generated-family trial manifest is
# SEPARATE from the global optionsr_logs/trial_manifest.json so curated-human
# trials never inflate the generative family. The aggregation rule (the n_study
# floor schedule) is config DATA, ratified by the Board on this PR.
_GENERATED_TRIAL_MANIFEST = _REPO_ROOT / "optionsr_logs" / "generated_trial_manifest.json"
_GENERATED_MULTIPLICITY_CONFIG = _REPO_ROOT / "config" / "generated_multiplicity.yaml"
# PR-HYP-GEN-049 generative-mode seams. The registry (durable GEN--id ->
# dataset+column+op resolution + rolling rate-limit store) and the cadence
# counter live under optionsr_logs/research/; the column_stats reachability
# sidecar caches the lake materialisation; the policy lives in config/.
_GLOBAL_TRIAL_MANIFEST = _REPO_ROOT / "optionsr_logs" / "trial_manifest.json"
_GENERATED_EDGES_REGISTRY = _RESEARCH_DIR / "generated_edges.json"
# Durable, committed audit log of EVERY rejected generative proposal (full JSON +
# reasons/kinds + correlation_id). Distinct from the gitignored activity ledger so
# the audit trail rides the loop's evidence-branch push (PR-GEN-HANDSHAKE-FIXES).
_GENERATED_REJECTIONS = _RESEARCH_DIR / "generated_rejections.jsonl"
_COLUMN_STATS_CACHE = _RESEARCH_DIR / "column_stats.json"
_GENERATION_CADENCE = _RESEARCH_DIR / "generation_cadence.json"
_GENERATIVE_CONFIG = _REPO_ROOT / "config" / "generated_hypothesis.yaml"
# R4 (LLM look-ahead controls): generator slots + the three default-OFF policy
# flags (FinCAD contract, ensemble-dedup, pre-2007 citation). With every flag off
# the agent is byte-identical to the pre-R4 agent.
_GENDIV_CONFIG = _REPO_ROOT / "config" / "generator_diversification.yaml"
# F2 (FIFTY_DOLLAR_POSTMORTEM FIX 4 / RETEST_DISPATCH_PACKET §2): the dry
# guard's operator-set stalled-attempt / cool-down knobs. Ships with every key
# absent -> both mechanisms INACTIVE and the guard byte-identical to pre-F2
# (LOCK-040 §D6.1: only the operator sets a value).
_DRY_GUARD_CONFIG = _REPO_ROOT / "config" / "dry_guard.yaml"
_ACTIVITY_ROOT = Path(
    os.environ.get("OPTIONSRR_ACTIVITY_ROOT", "").strip()
    or str(_REPO_ROOT / "optionsr_logs" / "activity")
)


def _date_env(name: str, default: dt.date) -> dt.date:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return dt.date.fromisoformat(raw)


# Discovery + disjoint-OOS windows (P2.5, R9+R10): AUTO-DERIVED from the coverage
# registry (config/data_coverage.yaml datasets: block, which mirrors the
# strikes/iv_surface coverage manifests) with CODE-CHECKED embargo inequalities,
# NOT hardcoded env defaults. ``optionsr.agents.research.windows.resolve_windows``
# derives (or validates an all-four env override against) the SAME R10
# inequalities and fails LOUD if the registry is unreadable or a window would
# leak a label across the discovery/OOS boundary — never a stale-window
# fall-back. Resolution is deferred to first use (module import must stay
# side-effect-free for the hermetic script-loader tests) and cached per process.
_WINDOWS_HOLDER: list[Any] = []


def _loop_windows() -> Any:
    """The process's resolved :class:`windows.Windows` (derived or env-override).

    Cached after the first call. Raises ``windows.WindowDerivationError`` (a
    fail-LOUD subclass of RuntimeError) if the registry is unreadable or the
    windows violate the R10 inequalities; the caller (the armed cycle) surfaces
    it as a cycle error rather than mining a stale window.
    """
    if not _WINDOWS_HOLDER:
        from optionsr.agents.research.windows import resolve_windows

        _WINDOWS_HOLDER.append(resolve_windows(_COVERAGE_REGISTRY_PATH))
    return _WINDOWS_HOLDER[0]


def _discovery_window() -> tuple[dt.date, dt.date]:
    return _loop_windows().discovery


def _oos_window() -> tuple[dt.date, dt.date]:
    return _loop_windows().oos


_LOCAL_ORATS_MIRROR = _REPO_ROOT / "data" / "cache" / "orats_lake"
_LOCAL_MASSIVE_BARS_MIRROR = _REPO_ROOT / "data" / "cache" / "massive_bars"


class _RepresentativeSample(NamedTuple):
    """One ticker/window chosen for a dataset's inventory stats sampler."""

    ticker: str
    start: dt.date
    end: dt.date
    source: str


def _is_armed() -> bool:
    """The loop is armed only if the operator created the enable flag (or env)."""
    if os.environ.get("RESEARCH_LOOP_ENABLED", "").strip() in ("1", "true", "yes"):
        return True
    return _ENABLE_FLAG.exists()


def _load_script_module(path: Path, name: str) -> Any:
    """Import a ``scripts/*.py`` file (scripts/ is not a package) by file path.

    R6' (LOCK-030 am-001 A2): nothing in this scheduler calls this anymore —
    it is retained as the ONLY seam through which the loop could ever load a
    script module, and the R6' test pins it with a raise-if-loaded stub so
    ``scripts/promote.py`` is provably never loaded under any environment.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _artifact_sha256(artifact_uri: str) -> dict[str, str]:
    """{basename: sha256hex} for a ``file://`` artifact (LOCK-002 paper-slot req).

    R6' note: the in-process promote.py pass-through that consumed this is
    deleted (LOCK-030 am-001 A2); kept as a tested utility for replay tooling.
    """
    parsed = urlparse(artifact_uri)
    if parsed.scheme == "file":
        p = Path(parsed.path)
        if p.is_file():
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            return {p.name: digest}
    # Non-file artifact: hash the URI string so the required-sha invariant holds.
    return {
        artifact_uri.rsplit("/", 1)[-1] or "artifact": hashlib.sha256(
            artifact_uri.encode("utf-8")
        ).hexdigest()
    }


_HELD_PROMOTIONS_DIR = _REPO_ROOT / "optionsr_logs" / "research" / "held_promotions"
# Station-5 bridge state (LOCK-030 am-001, staged): one promotion_manifest.yaml
# per survivor under <state_dir>/<key>/ — mirrors
# promotion_manifest.MANIFEST_RELDIR ("optionsr_logs/research/promotions").
_PROMOTIONS_STATE_DIR = _RESEARCH_DIR / "promotions"


def _promotion_bridge_armed() -> bool:
    """Whether the operator armed the station-5 PR convenience (default OFF).

    ``RESEARCH_PROMOTION_BRIDGE=1`` gates ONLY the gh-backed conveniences —
    opening the ``promo/<key>`` PR for a held survivor and sweeping for
    operator-rejected promotion PRs. It gates NO registry write: ``promote_fn``
    is unconditionally the held-record writer (R6', LOCK-030 am-001 A2), so an
    unattended tick without gh credentials stays inert with the env unset.
    """
    return os.environ.get("RESEARCH_PROMOTION_BRIDGE", "").strip().lower() in ("1", "true", "yes")


# Marker value stamped on the held-record writer so construction can PROVE the
# wired promote_fn is the R6' terminal (see _assert_promote_fn_is_held_record_writer).
_HELD_RECORD_TERMINAL = "held_record_writer"


def _assert_promote_fn_is_held_record_writer(fn: Callable[..., None]) -> None:
    """Fail-loud construction guard (R6', LOCK-030 am-001 A2).

    The production ``LoopConfig`` may wire ONLY the held-record writer minted
    by :func:`_make_promote_fn` as its promotion terminal. Any other callable
    -- e.g. a resurrected direct ``scripts/promote.py`` pass-through -- raises
    here, at construction, before a cycle can run: no direct-promote callable
    can be silently wired in.
    """
    if getattr(fn, "__research_promote_terminal__", None) != _HELD_RECORD_TERMINAL:
        raise RuntimeError(
            "R6' violation: LoopConfig.promote_fn must be the held-record writer "
            "minted by _make_promote_fn (optionsr_logs/research/held_promotions/), "
            f"got {fn!r} -- there is NO loop->registry promote path "
            "(LOCK-030 am-001 A2)"
        )


def _make_promote_fn() -> Callable[..., None]:
    """The loop's promotion terminal: ALWAYS the held-record writer (R6').

    LOCK-030 am-001 A2 (staged) deleted the ``RESEARCH_PAPER_PROMOTION``
    re-enable env: there is NO code path from the research loop to a registry
    write under any environment setting. The returned callable never loads or
    calls ``scripts/promote.py`` (the R6' test pins ``_load_script_module``
    with a raise-if-loaded stub); it durably records the would-be promotion
    under ``optionsr_logs/research/held_promotions/`` for the operator's
    review. Entry to ``current_paper`` happens only OUTSIDE this process: the
    operator squash-merges the ``promo/<key>`` PR (station 5), then runs
    ``scripts/promote.py --from-merged-manifest <key>``. The auto-promo cap
    still counts a held promotion (the callable returns success), which is the
    conservative direction per the loop's fail-safe ordering.
    """

    def _held(
        *,
        slot: str,
        key: str,
        artifact_uri: str,
        metrics: dict[str, float] | None,
        lock_ref: str,
        initiated_by: str | None,
        promoted_by: str | None,
    ) -> None:
        import json

        _HELD_PROMOTIONS_DIR.mkdir(parents=True, exist_ok=True)
        record = {
            "held_at": dt.datetime.now(dt.UTC).isoformat(),
            "reason": (
                "held for operator squash-merge (station 5, LOCK-030 am-001 "
                "staged; R6-prime: no loop->registry code path)"
            ),
            "slot": slot,
            "key": key,
            "artifact_uri": artifact_uri,
            "metrics": metrics,
            "lock_ref": lock_ref,
            "initiated_by": initiated_by,
            "promoted_by": promoted_by,
        }
        path = _HELD_PROMOTIONS_DIR / f"{key}.json"
        path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        print(
            f"promotion HELD (operator squash-merge required): would have promoted "
            f"{key!r} to {slot!r}; recorded at {path}",
            flush=True,
        )

    # Stamp the R6' terminal marker: build_loop_config fail-louds on any
    # promote_fn that does not carry it.
    _held.__research_promote_terminal__ = _HELD_RECORD_TERMINAL  # type: ignore[attr-defined]
    return _held


def _make_replication_fn() -> Callable[..., dict[str, object]]:
    """A2 pre-Board replication seam backed by replication.py."""

    def _replicate(
        *,
        campaign: Any,
        prereg_path: Path,
        output_dir: Path,
        repo_root: Path,
    ) -> dict[str, object]:
        import json
        import shutil
        import tempfile

        from optionsr.agents.research.replication import (
            load_artifact,
            parse_prereg,
            replicate,
            report_to_markdown,
        )

        artifact_uri = str(getattr(campaign, "artifact_uri", ""))
        if not artifact_uri.startswith("file://"):
            return {
                "correlation_id": str(getattr(campaign, "correlation_id", "")),
                "edge_id": str(getattr(campaign, "sleeve_id", "")),
                "verdict": "CANNOT_VERIFY",
                "detail": f"replication requires a local file:// artifact, got {artifact_uri!r}",
            }
        output_dir.mkdir(parents=True, exist_ok=True)
        artifact = load_artifact(Path(artifact_uri.removeprefix("file://")))
        prereg = parse_prereg(prereg_path) if prereg_path.is_file() else None

        # A2 provenance fix (2026-07-20): the artifact was produced at the prereg's
        # pinned "campaign start" commit, but by the time this pre-Board replication
        # runs the loop's OWN prereg-first commit + trial-manifest commit have
        # advanced HEAD. Evaluating provenance against the LIVE HEAD would MISMATCH
        # on EVERY survivor -> CANNOT_VERIFY -> every survivor parked -> GATE 5
        # permanently unreachable. Replicate against a detached worktree checked out
        # at the PINNED commit (the true repo state that produced the artifact) so
        # provenance is evaluated honestly. Fail-closed: any worktree fault leaves
        # the live tree as repo_root, which falls back to CANNOT_VERIFY -> parked,
        # never a false PASS.
        pinned = getattr(prereg, "head_commit", None) if prereg is not None else None
        prov_root = repo_root
        wt_parent: Path | None = None
        worktree: Path | None = None
        if pinned:
            try:
                wt_parent = Path(tempfile.mkdtemp(prefix="a2-replication-provenance-"))
                worktree = wt_parent / "repo"
                subprocess.run(
                    ["git", "worktree", "add", "--detach", str(worktree), str(pinned)],
                    cwd=str(repo_root),
                    check=True,
                    capture_output=True,
                    timeout=120,
                )
                prov_root = worktree
            except (subprocess.SubprocessError, OSError):
                if wt_parent is not None:
                    shutil.rmtree(wt_parent, ignore_errors=True)
                wt_parent = None
                worktree = None
                prov_root = repo_root
        try:
            report = replicate(
                artifact=artifact,
                prereg=prereg,
                repo_root=prov_root,
                do_rerun=False,
                scratch_dir=output_dir,
            )
        finally:
            if worktree is not None:
                subprocess.run(
                    ["git", "worktree", "remove", "--force", str(worktree)],
                    cwd=str(repo_root),
                    check=False,
                    capture_output=True,
                )
            if wt_parent is not None:
                shutil.rmtree(wt_parent, ignore_errors=True)
        json_path = output_dir / f"REPLICATION-{report.correlation_id}.json"
        md_path = output_dir / f"REPLICATION-{report.correlation_id}.md"
        json_path.write_text(
            json.dumps(report.as_dict(), indent=2, sort_keys=True), encoding="utf-8"
        )
        md_path.write_text(report_to_markdown(report), encoding="utf-8")
        data = report.as_dict()
        data["json_path"] = str(json_path)
        data["markdown_path"] = str(md_path)
        return data

    return _replicate


def _log_bridge_error(context: str, correlation_id: str, exc: Exception) -> None:
    """Bridge failures are convenience failures: print + ledger, never raise."""
    print(
        f"promotion-bridge: {context} failed (non-fatal) -- {type(exc).__name__}: {exc}",
        file=sys.stderr,
    )
    try:
        from optionsr.lib.activity_log import log_activity

        log_activity(
            "research.promotion_bridge_error",
            domain="research",
            env="research",
            actor="research_loop",
            correlation_id=correlation_id,
            activity_root=_ACTIVITY_ROOT,
            context=context,
            error=str(exc)[:500],
        )
    except Exception:
        pass  # the ledger itself failing must not escalate a convenience error


def _open_promotion_pr_for_survivor(
    *,
    key: str,
    correlation_id: str,
    metrics: dict[str, float] | None,
    a1_path: Path | None,
    memo_path: Path | None,
    auto_promotion_record: str | None,
) -> None:
    """Station 5 (LOCK-030 am-001 A1c, staged): open the ``promo/<key>`` PR.

    Bundles the four decision-document artifacts — the A1 report, the quant
    memo, the held-promotion record, and the AUTO-PROMO board-votes record —
    plus the board-votes digest (sha256 of the AUTO-PROMO record bytes; the
    same digest its HASHLOG pins) into
    ``promotion_bridge.open_promotion_pr``, which writes the
    ``promotion_manifest.yaml`` and opens the PR the operator squash-merges.

    Gated by ``RESEARCH_PROMOTION_BRIDGE=1`` (default OFF — see
    :func:`_promotion_bridge_armed`). The env arms ONLY this PR-opening
    convenience, NOT any registry write — the held record was already written
    by ``promote_fn`` and stays the loop's terminal either way. Errors are
    logged, never fatal: a missing gh credential must never fail a tick.
    """
    if not _promotion_bridge_armed():
        return
    try:
        import importlib

        bridge = importlib.import_module("optionsr.agents.research.promotion_bridge")
        held_path = _HELD_PROMOTIONS_DIR / f"{key}.json"
        promo_record = Path(auto_promotion_record) if auto_promotion_record else None
        board_votes_digest = (
            hashlib.sha256(promo_record.read_bytes()).hexdigest()
            if promo_record is not None and promo_record.is_file()
            else ""
        )
        required_paths = {
            "held_record_path": held_path,
            "a1_path": a1_path,
            "memo_path": memo_path,
            "auto_promo_path": promo_record,
        }
        missing = [
            name
            for name, path in required_paths.items()
            if path is None or not Path(path).is_file()
        ]
        if missing:
            raise RuntimeError(
                "missing promotion packet artifact(s): " + ", ".join(sorted(missing))
            )
        result = bridge.open_promotion_pr(
            key=key,
            correlation_id=correlation_id,
            held_record_path=held_path,
            a1_path=a1_path,
            memo_path=memo_path,
            auto_promo_path=promo_record,
            repo_root=_REPO_ROOT,
            board_votes_digest=board_votes_digest,
            now=dt.datetime.now(dt.UTC),
        )
        state = getattr(result, "state", "opened")
        if state == "error":
            detail = getattr(result, "detail", "unknown bridge error")
            raise RuntimeError(str(detail))
        print(f"promotion-bridge: promo PR opened for {key!r} (cid={correlation_id})")
    except Exception as exc:
        _log_bridge_error("open_promotion_pr", correlation_id, exc)


def _route_rejected_promotions() -> None:
    """A3 reject path (LOCK-030 am-001, staged): sweep at cycle preflight.

    A ``promo/<key>`` PR the operator closed WITHOUT merging is detected here
    (``promotion_bridge.detect_rejected_promotions``) and the strategy is
    parked in the retest queue with ``verdict='OPERATOR-REJECTED'`` and the
    operator's closing comment as the human retest condition.
    ``condition_datasets=[]`` fails the coverage predicate forever, so an
    operator-rejected edge never re-arms by silence — a human resolves it.

    Same ``RESEARCH_PROMOTION_BRIDGE`` gate as the PR-opening convenience (the
    detection needs gh; it touches no registry). Errors are logged, never
    fatal.
    """
    if not _promotion_bridge_armed():
        return
    try:
        import importlib

        from optionsr.agents.research.retest_queue import append_retest_entry

        bridge = importlib.import_module("optionsr.agents.research.promotion_bridge")
        rejections = bridge.detect_rejected_promotions(
            state_dir=_PROMOTIONS_STATE_DIR,
            now=dt.datetime.now(dt.UTC),
        )
        for rej in rejections or ():

            def _field(name: str, default: str = "", *, _rej: Any = rej) -> Any:
                if isinstance(_rej, dict):
                    return _rej.get(name, default)
                return getattr(_rej, name, default)

            key = str(_field("key"))
            append_retest_entry(
                _RETEST_QUEUE_PATH,
                edge_id=str(_field("edge_id") or key),
                sleeve_id=str(_field("sleeve_id") or key),
                correlation_id=str(_field("correlation_id")),
                verdict="OPERATOR-REJECTED",
                gaps=[],
                condition_datasets=[],
                universe=[],
                window=("", ""),
                human_condition=str(_field("closing_comment")),
                queued_by="promotion_bridge",
                now=dt.datetime.now(dt.UTC),
            )
            print(f"promotion-bridge: OPERATOR-REJECTED {key!r} routed to retest queue")
    except Exception as exc:
        _log_bridge_error("detect_rejected_promotions", "promotion-bridge-sweep", exc)


def _make_trial_increment_fn(cid_holder: list[str] | None = None) -> Callable[[], int]:
    """Increment the global trial manifest via the only legal writer (log_trial.py).

    ``cid_holder`` is an optional one-element mutable list that is written by the
    injectable ``cid_factory`` (injected into ``LoopConfig`` via
    :func:`build_loop_config`) immediately before each cycle's step-7 hook.
    When present and non-empty, its first element is passed as ``--cid`` so the
    commit message and ledger events share the same CAMP- correlation id as every
    other research event for that cycle.

    The call uses ``check=True`` so a non-zero exit (e.g. from the HEAD-ancestry
    refusal guard in log_trial.py) raises ``subprocess.CalledProcessError`` and
    surfaces as a cycle error — that hard failure is required by the spec.
    """

    def _increment() -> int:
        cid = cid_holder[0] if cid_holder else "cycle"
        result = subprocess.run(
            [
                sys.executable,
                str(_REPO_ROOT / "scripts" / "log_trial.py"),
                "--increment",
                "--cid",
                cid,
            ],
            capture_output=True,
            text=True,
            check=True,
            cwd=str(_REPO_ROOT),
        )
        return int(result.stdout.strip().splitlines()[-1])

    return _increment


def _make_generated_family_seams() -> tuple[Callable[[int], int], Callable[..., int]]:
    """Bind the generated-family multiplicity seams (PR-GATE-GLOBAL-MULTIPLICITY /
    LOCK-035, hardened by PR-GEN-MANIFEST-DURABILITY / LOCK-036).

    The count fn (read-before-gate) and the increment fn (after-gate) both target
    the dedicated ``generated_trial_manifest.json`` (the SEPARATE counter — NOT the
    LOCK-011 global ``trial_manifest.json``) and the aggregation rule in
    ``config/generated_multiplicity.yaml``. Inert until 049 marks an edge
    generated: the loop guards on ``campaign.generated``, so a non-generated
    campaign never invokes either and the manifest is never created.

    LOCK-036 durability:

    * the **count fn** passes ``repo_root`` so the read is FAIL-CLOSED — a
      working-tree counter below the committed high-water mark raises
      ``GeneratedManifestResetError``, which the loop turns into a critical-anomaly
      halt (no silent under-deflation after a reset/clone);
    * the **increment fn** routes through the sole writer
      ``scripts/log_generated_trial.py`` (``check=True``) so every increment is
      committed with the ``X-Generated-Trial-Logged-By`` trailer and the evidence
      ref is advanced/pushed — and a write-time high-water refusal surfaces as a
      hard cycle error, exactly like the global ``log_trial.py`` path.
    """
    from optionsr.agents.research import generated_manifest

    def _count(local_grid_size: int) -> int:
        return generated_manifest.family_count_including(
            _GENERATED_TRIAL_MANIFEST,
            local_grid_size,
            config_path=_GENERATED_MULTIPLICITY_CONFIG,
            repo_root=_REPO_ROOT,
        )

    def _increment(*, grid_size: int, edge_id: str = "", correlation_id: str = "") -> int:
        result = subprocess.run(
            [
                sys.executable,
                str(_REPO_ROOT / "scripts" / "log_generated_trial.py"),
                "--increment",
                "--grid-size",
                str(grid_size),
                "--edge-id",
                edge_id,
                "--cid",
                correlation_id,
            ],
            capture_output=True,
            text=True,
            check=True,
            cwd=str(_REPO_ROOT),
        )
        return int(result.stdout.strip().splitlines()[-1])

    return _count, _increment


def _generative_armed() -> bool:
    """Whether generative mode is armed (PR-HYP-GEN-049).

    A SEPARATE switch from both the loop ENABLED flag and the FABLE5_HYPOTHESIS
    model flag — the operator arms self-proposing edges EXPLICITLY. Default OFF ->
    the Hypothesis agent is byte-identical to the curated-only agent.
    """
    return os.environ.get("HYPOTHESIS_GENERATIVE", "").strip().lower() in ("1", "true", "yes")


def _read_global_trial_count() -> int:
    """Best-effort read of the global trial-manifest count (advisory prompt context)."""
    import json

    try:
        data = json.loads(_GLOBAL_TRIAL_MANIFEST.read_text(encoding="utf-8"))
        return int(data.get("n", 0))
    except (OSError, ValueError, TypeError):
        return 0


def _parse_partition_date(path: Path) -> dt.date | None:
    """Best-effort date from a lake parquet partition filename/path."""
    stem = path.stem
    token = stem.rsplit("_", 1)[-1]
    try:
        if len(token) == 7:  # yyyy-mm ORATS MonthPartition
            return dt.date.fromisoformat(f"{token}-01")
        if len(token) == 4:  # yyyy Massive yearly partition
            return dt.date(int(token), 1, 1)
    except ValueError:
        return None
    return None


def _month_end(month_start: dt.date) -> dt.date:
    """Calendar-month end for an ORATS MonthPartition start date."""
    if month_start.month == 12:
        return dt.date(month_start.year, 12, 31)
    return dt.date(month_start.year, month_start.month + 1, 1) - dt.timedelta(days=1)


# Defensive fallback span for the inventory samplers ONLY: used when a dataset
# HAS local partitions but none carry a parseable date (a pathological mirror
# state). The returned sample window is always intersected with the resolved
# discovery window by the stat clamps below, so a deliberately wide span here
# reduces to exactly the discovery window — this keeps the pure samplers free of
# any window-resolution side effect (the P2.3 sampler unit tests call them
# directly and must not trigger coverage-registry reads).
_SAMPLER_FALLBACK_WINDOW: tuple[dt.date, dt.date] = (dt.date(2007, 1, 1), dt.date(2035, 1, 1))


def _representative_orats_sample(dataset: str, universe: tuple[str, ...]) -> _RepresentativeSample:
    """Choose a local-mirror ORATS ticker/window for inventory stats.

    P2.3 retires the SPY-only sampler: derived ``iv_surface`` is now wide, and
    future datasets may not carry SPY.  The selector prefers liquid universe
    tickers for the dataset, but falls back to any local mirror ticker if the
    liquid subset has no partitions.  It uses only ``data/cache/orats_lake``;
    the subsequent loader receives a ``file://`` URI and ``cache_dir=None`` so a
    stats rebuild never fetches from S3 unless the caller explicitly changes the
    mirror path.
    """
    dataset_root = _LOCAL_ORATS_MIRROR / "historical"
    ticker_order = list(dict.fromkeys((*universe, "SPY", "QQQ", "AAPL", "IWM", "DIA")))
    preferred: list[tuple[int, int, str, list[Path]]] = []
    for ticker in ticker_order:
        root = dataset_root / ticker / dataset
        if not root.is_dir():
            continue
        parts = sorted(root.glob("yyyy=*/mm=*/*.parquet"))
        if parts:
            preferred.append((len(parts), -ticker_order.index(ticker), ticker, parts))
    if preferred:
        _count, _rank, ticker, parts = max(preferred, key=lambda item: (item[0], item[1]))
        dates = [d for p in parts if (d := _parse_partition_date(p)) is not None]
        if not dates:
            return _RepresentativeSample(
                ticker, _SAMPLER_FALLBACK_WINDOW[0], _SAMPLER_FALLBACK_WINDOW[1], "local"
            )
        return _RepresentativeSample(ticker, min(dates), _month_end(max(dates)), "local")

    candidates: list[tuple[int, str, list[Path]]] = []
    for root in dataset_root.glob(f"*/{dataset}"):
        if not root.is_dir():
            continue
        parts = list(root.glob("yyyy=*/mm=*/*.parquet"))
        if parts:
            candidates.append((len(parts), root.parent.name.upper(), parts))
    if not candidates:
        raise FileNotFoundError(f"no local ORATS mirror partitions for dataset {dataset!r}")
    _count, ticker, parts = max(candidates, key=lambda item: (item[0], item[1]))
    dates = [d for p in parts if (d := _parse_partition_date(p)) is not None]
    if not dates:
        return _RepresentativeSample(
            ticker, _SAMPLER_FALLBACK_WINDOW[0], _SAMPLER_FALLBACK_WINDOW[1], "local"
        )
    return _RepresentativeSample(ticker, min(dates), _month_end(max(dates)), "local")


def _representative_bars_sample(universe: tuple[str, ...]) -> _RepresentativeSample:
    """Choose a local Massive-bars ticker/window for system-score stats."""
    bars_root = _LOCAL_MASSIVE_BARS_MIRROR / "massive-stocks" / "by-ticker"
    ticker_order = list(dict.fromkeys((*universe, "SPY", "QQQ", "AAPL", "IWM", "DIA")))
    preferred: list[tuple[int, int, str, list[Path]]] = []
    for ticker in ticker_order:
        root = bars_root / ticker
        if not root.is_dir():
            continue
        parts = sorted(root.glob("*.parquet"))
        if parts:
            preferred.append((len(parts), -ticker_order.index(ticker), ticker, parts))
    if preferred:
        _count, _rank, ticker, parts = max(preferred, key=lambda item: (item[0], item[1]))
        years = [d.year for p in parts if (d := _parse_partition_date(p)) is not None]
        if not years:
            return _RepresentativeSample(
                ticker, _SAMPLER_FALLBACK_WINDOW[0], _SAMPLER_FALLBACK_WINDOW[1], "local"
            )
        return _RepresentativeSample(
            ticker, dt.date(min(years), 1, 1), dt.date(max(years), 12, 31), "local"
        )

    candidates: list[tuple[int, str, list[Path]]] = []
    for root in bars_root.glob("*"):
        if not root.is_dir():
            continue
        parts = list(root.glob("*.parquet"))
        if parts:
            candidates.append((len(parts), root.name.upper(), parts))
    if not candidates:
        raise FileNotFoundError("no local Massive bars mirror partitions")
    _count, ticker, parts = max(candidates, key=lambda item: (item[0], item[1]))
    years = [d.year for p in parts if (d := _parse_partition_date(p)) is not None]
    if not years:
        return _RepresentativeSample(
            ticker, _SAMPLER_FALLBACK_WINDOW[0], _SAMPLER_FALLBACK_WINDOW[1], "local"
        )
    return _RepresentativeSample(
        ticker, dt.date(min(years), 1, 1), dt.date(max(years), 12, 31), "local"
    )


def _make_inventory_fn(*, rebuild_cache: bool = False) -> Callable[[], Any]:
    """Bind the production runnable-inventory builder (lake + system-score samplers).

    The lake materialisation is heavy and is cached to ``column_stats.json`` by
    :func:`build_runnable_inventory`; the per-cycle coverage annotation is cheap
    (reads the registry yaml). Samplers fail SOFT (a dataset that cannot load is
    simply absent from the inventory), never raising into the loop.

    F4 (FIFTY_DOLLAR_POSTMORTEM FIX 5): ``build_runnable_inventory`` now
    rebuilds a STALE cache on its own (registry dataset stamps / last_updated
    newer than the cache's recorded build stamp — a fact comparison), so the
    army/cycle startup path stops mining a frozen inventory. ``rebuild_cache``
    stays for the operator's manual ``--rebuild-inventory`` CLI, which forces
    a rebuild regardless of stamps; every tick path calls with the default.
    """

    def _column_stats(series: Any) -> Any:
        from optionsr.agents.research.generated_hypothesis import ColumnStats

        s = series.dropna()
        return ColumnStats(
            min=float(s.min()),
            p5=float(s.quantile(0.05)),
            p50=float(s.quantile(0.50)),
            p95=float(s.quantile(0.95)),
            max=float(s.max()),
            n=len(s),
        )

    def _lake_stats(
        chain_universe: tuple[str, ...], discovery: tuple[dt.date, dt.date]
    ) -> dict[str, dict[str, Any]]:
        import pandas as pd

        from optionsr.data.orats_lake import DATASETS, load_iv

        out: dict[str, dict[str, Any]] = {}
        for dataset in sorted(DATASETS):
            if dataset == "strikes":  # raw per-contract chain, not a trigger series
                continue
            try:
                sample = _representative_orats_sample(dataset, chain_universe)
                df = load_iv(
                    sample.ticker,
                    dataset,
                    start=max(discovery[0], sample.start),
                    end=min(discovery[1], sample.end),
                    out_uri=f"file://{_LOCAL_ORATS_MIRROR}",
                    cache_dir=None,
                )
            except Exception:
                continue
            if df is None or len(df) == 0:
                continue
            cols: dict[str, Any] = {}
            for col in df.columns:
                series = pd.to_numeric(df[col], errors="coerce").dropna()
                if len(series) < 30:  # too few points to summarise a distribution
                    continue
                cols[col] = _column_stats(series)
            if cols:
                out[dataset] = cols
        return out

    def _system_stats(
        chain_universe: tuple[str, ...], discovery: tuple[dt.date, dt.date]
    ) -> dict[str, dict[str, Any]]:
        import pandas as pd

        from optionsr.data.massive_bars_lake import load_adjusted_bars
        from optionsr.sleeves.registry import (
            SYSTEM_DATASET_PREFIX,
            SYSTEM_SCORES,
            load_system_scores,
        )

        out: dict[str, dict[str, Any]] = {}
        try:
            sample = _representative_bars_sample(chain_universe)
        except Exception:
            return out
        for system_id in sorted(SYSTEM_SCORES):
            dataset = f"{SYSTEM_DATASET_PREFIX}{system_id}"

            def _local_bars_loader(ticker: str, start: dt.date, end: dt.date) -> Any:
                panel = load_adjusted_bars(
                    [ticker],
                    start=start,
                    end=end,
                    lake_uri=f"file://{_LOCAL_MASSIVE_BARS_MIRROR}",
                    cache_dir=None,
                    with_returns=False,
                )
                if panel is None or len(panel) == 0:
                    return None
                frame = panel.xs(ticker.upper(), level="ticker").sort_index()
                if len(frame) == 0:
                    return None
                return pd.DataFrame(
                    {
                        "trade_date": [pd.Timestamp(d).date() for d in frame.index],
                        "open": pd.to_numeric(frame["open"], errors="coerce").to_numpy(dtype=float),
                        "high": pd.to_numeric(frame["high"], errors="coerce").to_numpy(dtype=float),
                        "low": pd.to_numeric(frame["low"], errors="coerce").to_numpy(dtype=float),
                        "close": pd.to_numeric(frame["close"], errors="coerce").to_numpy(
                            dtype=float
                        ),
                        "volume": pd.to_numeric(frame["volume"], errors="coerce").to_numpy(
                            dtype=float
                        ),
                    }
                )

            try:
                df = load_system_scores(
                    sample.ticker,
                    dataset,
                    start=max(discovery[0], sample.start),
                    end=min(discovery[1], sample.end),
                    bars_loader=_local_bars_loader,
                )
            except Exception:
                continue
            if df is None or len(df) == 0 or "system_score" not in df.columns:
                continue
            series = pd.to_numeric(df["system_score"], errors="coerce").dropna()
            if len(series) < 30:
                continue
            out[dataset] = {"system_score": _column_stats(series)}
        return out

    def _inventory() -> Any:
        from optionsr.agents.research.generated_hypothesis import build_runnable_inventory
        from optionsr.data.massive_bars_lake import load_raw_bars
        from optionsr.data.universe import resolve_liquid_chain_universe

        # P2.5: windows are auto-derived from the coverage registry (R10),
        # fail-LOUD; resolved once and shared by the universe as-of date, the
        # stat clamps, and the inventory builder.
        discovery, oos = _discovery_window(), _oos_window()

        def _local_raw_bars(tickers: list[str], *, start: dt.date, end: dt.date) -> Any:
            return load_raw_bars(
                tickers,
                start=start,
                end=end,
                lake_uri=f"file://{_LOCAL_MASSIVE_BARS_MIRROR}",
                cache_dir=None,
            )

        # LOCK-048 D2 (ratified 2026-07-10): the proposal-eligible universe is
        # chain-bearing AND liquid_priced (as-of the discovery end), resolved
        # once per cycle and cached. Fail-LOUD (P0.4): an unreadable/empty
        # coverage manifest raises StrikesUniverseManifestError and the tick
        # fails visibly — there is no roster fallback that could silently
        # shrink the universe. P2.3 binds the liquidity bars sweep to the
        # operator's local Massive mirror; the only S3 read left here is the
        # chain-universe manifest when the per-cycle cache is stale.
        chain_universe = resolve_liquid_chain_universe(
            on_date=discovery[1],
            cache_path=_RESEARCH_DIR / "liquid_universe.json",
            bars_loader=_local_raw_bars,
        )
        chain_tuple = tuple(sorted(chain_universe))
        return build_runnable_inventory(
            discovery_window=discovery,
            oos_window=oos,
            lake_stats_fn=lambda: _lake_stats(chain_tuple, discovery),
            system_stats_fn=lambda: _system_stats(chain_tuple, discovery),
            chain_universe=chain_tuple,
            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
            cache_path=_COLUMN_STATS_CACHE,
            rebuild_cache=rebuild_cache,
        )

    return _inventory


def _rebuild_inventory_main() -> int:
    """Operator CLI: force a full inventory-cache rebuild (F4 manual path).

    ``scripts/research/run_loop_cycle.py --rebuild-inventory`` — never reached
    by the launchd tick (``main()`` is untouched); reads the lake through the
    exact production samplers/facades bound above and rewrites
    ``column_stats.json`` with the current registry stamp recorded.
    """
    inventory = _make_inventory_fn(rebuild_cache=True)()
    columns = getattr(inventory, "columns", ()) or ()
    datasets = sorted({c.dataset for c in columns})
    print(
        f"inventory cache REBUILT -> {_COLUMN_STATS_CACHE}: "
        f"{len(columns)} runnable columns across {len(datasets)} datasets "
        f"({', '.join(datasets)})"
    )
    return 0


def _push_evidence_ref(*, correlation_id: str = "prereg-push") -> None:
    """Best-effort push of HEAD to the append-only evidence branch.

    Runs ``git push origin HEAD:refs/heads/research-evidence`` (never --force).
    On any failure (including ImportError during persist module import), emits
    ``persist.push_failed`` and returns normally — never propagates.
    """
    try:
        from optionsr.lib.persist import push_evidence_ref

        push_evidence_ref(
            repo_root=_REPO_ROOT,
            activity_root=_ACTIVITY_ROOT,
            correlation_id=correlation_id,
        )
    except Exception:
        # Swallow all failures — import errors, network errors, subprocess errors.
        # push_evidence_ref itself logs persist.push_failed for subprocess/OS
        # failures; if we reach here it means an unexpected exception (e.g.
        # ImportError) escaped, so we silence it to protect the cycle.
        pass


def _make_memo_fn() -> Callable[..., Path | None]:
    """Bind the quant-memo chain (B-6): literature -> empirics -> charts ->
    critique -> composer, per the loop's ``MemoFn`` contract.

    Layer failure policy mirrors the memo package's never-fabricate rule: a
    failed layer renders as an honest None ("not computed" in the memo), and
    the loop's ``_write_memo`` contains any residual exception — the memo can
    never alter a cycle's course. Literature (the one Sonnet call) runs at
    the PRE-GATE stage only and is cached per correlation id so the final
    memo reuses it instead of paying a second call.
    """
    from optionsr.agents.research.memo import compose_memo, compute_empirics, write_charts
    from optionsr.agents.research.memo.critique import CritiqueBundle, framing_for
    from optionsr.agents.research.memo.literature import LiteratureAgent, weak_empty_note

    memos_dir = _RESEARCH_DIR / "memos"
    charts_root = _ARTIFACT_DIR / "memo_charts"
    lit_agent = LiteratureAgent()
    lit_cache: dict[str, object] = {}

    def _memo(
        *,
        hypothesis: object,
        campaign: object,
        gate: object,
        board: object,
        stage: str,
        correlation_id: str,
        now: object,
    ) -> Path | None:
        empirics = None
        charts = None
        if campaign is not None and getattr(campaign, "status", "") == "ok":
            try:
                empirics = compute_empirics(campaign, _CEMETERY_PATH)
            except Exception:
                empirics = None  # honest "not computed" line in the memo
            if empirics is not None:
                try:
                    charts = write_charts(
                        charts_root / correlation_id,
                        campaign,
                        empirics,
                        correlation_id=correlation_id,
                    )
                except Exception:
                    charts = None
        if stage == "pre_gate":
            try:
                lit_cache[correlation_id] = lit_agent.summarize(hypothesis)
            except Exception:
                lit_cache[correlation_id] = weak_empty_note()
        literature = lit_cache.get(correlation_id)
        critique = (
            CritiqueBundle(board=board, framing=framing_for(campaign, gate))
            if (board is not None or gate is not None)
            else None
        )
        text = compose_memo(
            hypothesis=hypothesis,
            campaign=campaign,
            gate=gate,
            empirics=empirics,
            charts=charts,
            literature=literature,
            critique=critique,
            outcome=stage,
            correlation_id=correlation_id,
            now=now,
        )
        memos_dir.mkdir(parents=True, exist_ok=True)
        path = memos_dir / f"{correlation_id}_{stage}.md"
        path.write_text(text, encoding="utf-8")
        if stage != "pre_gate":
            lit_cache.pop(correlation_id, None)
        return path

    return _memo


def _make_prereg_commit_fn() -> Callable[[Path, str], bool]:
    """Best-effort prereg-first git commit + evidence-branch push.

    Returns True ONLY when the commit actually landed. A failure still never
    crashes a supervised cycle (the prereg markdown is written regardless — the
    loop wrote it before this hook), but it is now REPORTED rather than
    swallowed, so the caller can log the truth.

    This closes a live defect: ``optionsr_logs/research/`` was excluded via
    ``.git/info/exclude``, so ``git add`` exited non-zero on every prereg; the
    exception was discarded here and the loop attested
    ``research.prereg_committed`` anyway. Thirteen preregs are unreachable from
    any ref while the ledger claims each was committed — including one behind a
    moratorium binding research until 2027-07-06.
    """

    def _commit(path: Path, message: str) -> bool:
        try:
            subprocess.run(
                ["git", "add", str(path)], cwd=str(_REPO_ROOT), check=True, capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", message, "--", str(path)],
                cwd=str(_REPO_ROOT),
                check=True,
                capture_output=True,
            )
        except (subprocess.CalledProcessError, OSError) as exc:
            detail = ""
            if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                detail = exc.stderr.decode(errors="replace").strip()[:500]
            # Same shape as _push_evidence_ref's persist.push_failed: report
            # loudly, return the failure, never propagate. This module logs via
            # print (supervised-cycle stdout), not a logger.
            print(
                f"research-loop: prereg commit FAILED for {path} — the prereg is NOT in "
                f"git (a gitignore/exclude rule on optionsr_logs/research/ is the usual "
                f"cause): {detail or exc}"
            )
            return False
        # After a successful commit, push to the append-only evidence branch
        # so prereg proofs survive a local rebase/reset.  Failure is
        # best-effort: logged as persist.push_failed, never raises.
        _push_evidence_ref(correlation_id="prereg-push")
        return True

    return _commit


def build_loop_config(*, enabled: bool, hypothesis_agent: Any | None = None) -> LoopConfig:
    """Construct the production ``LoopConfig`` (the real autonomous team).

    ``enabled`` flows into ``SafetyControls``; with ``enabled=False`` the loop's
    preflight halts before any work, so importing/constructing this can never run
    a cycle. The operator smoke passes ``enabled=True`` explicitly.

    ``hypothesis_agent`` overrides the default ``ClaudeHypothesisAgent`` — the
    Quant-Army path (LOCK-048 D1, staged) feeds each memo-admitted hypothesis
    through the UNCHANGED loop via a ``PrebuiltHypothesisAgent`` so every
    governance invariant applies per quant.

    CID seam
    --------
    A shared one-element mutable list ``_cid_holder`` is wired between the
    injected ``cid_factory`` and ``_make_trial_increment_fn``.  The factory
    (called at step 0 of each ``run_cycle``) mints a ``CAMP-<hex>`` id and
    stores it in the holder; the trial increment fn (step 7) reads it and
    passes it as ``--cid`` to ``log_trial.py``.  This gives the manifest
    commit message and ledger events the same CAMP- id as every other research
    event for that cycle, without touching ``agents/research/loop.py``.
    """
    import functools
    import uuid

    from optionsr.agents.research.board import ClaudeBoardReviewer
    from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
    from optionsr.agents.research.controls import SafetyControls
    from optionsr.agents.research.edge_backlog import load_edge_ids
    from optionsr.agents.research.falsification_audit import run_falsification_audit
    from optionsr.agents.research.hypothesis import ClaudeHypothesisAgent
    from optionsr.agents.research.loop import LoopConfig
    from optionsr.agents.research.reports import write_edge_report
    from optionsr.agents.research.types import CampaignResult
    from optionsr.sleeves._common.sim_helpers import CostModel

    # Shared cell written by cid_factory (step 0), read by trial_increment_fn
    # (step 7) — both within the same run_cycle call.
    _cid_holder: list[str] = ["cycle"]

    def _cid_factory() -> str:
        cid = f"CAMP-{uuid.uuid4().hex[:16]}"
        _cid_holder[0] = cid
        return cid

    _gen_count, _gen_increment = _make_generated_family_seams()

    def _make_falsification_fn() -> Callable[[CampaignResult], dict[str, object] | None]:
        """R1 falsification-audit fn wired REPORT-ONLY: it computes + hash-logs the
        Bonferroni family-wise verdict every ADVANCE and attaches it to
        CycleOutcome, but blocks nothing unless RESEARCH_FALSIFICATION_BINDING is
        set. Bucket-only: runs on in-memory synthetic nulls + the pinned
        config/costs.yaml cost model (CostModel.from_yaml); no vendor endpoint."""
        cost_model = CostModel.from_yaml()

        def _fn(campaign: CampaignResult) -> dict[str, object] | None:
            return run_falsification_audit(campaign, cost_model=cost_model).as_dict()

        return _fn

    # P2.5 (R9+R10): auto-derive the discovery/OOS windows from the coverage
    # registry (fail-LOUD; env overrides validated by the same inequalities).
    # Resolved ONCE here and shared by the campaign runner, the hypothesis
    # agent, and (when generative) the inventory sampler, so every consumer sees
    # the identical embargo-checked windows.
    _windows = _loop_windows()
    discovery_window, oos_window = _windows.discovery, _windows.oos

    reviewers = {
        role: ClaudeBoardReviewer(agent_prompt_dir=_AGENT_PROMPT_DIR, audits_dir=_AUDITS_DIR)
        for role in ("auditor", "tester", "risk")
    }
    controls = SafetyControls(
        enabled=enabled,
        kill_file=_KILL_FILE,
        promotion_cap=int(os.environ.get("RESEARCH_LOOP_PROMOTION_CAP", "1")),
        cap_state_file=_CAP_STATE,
        llm_monthly_ceiling_usd=_llm_monthly_ceiling_usd(),
    )
    # PR-HYP-GEN-049: generative mode is armed by HYPOTHESIS_GENERATIVE only
    # (separate from the loop ENABLED flag and the FABLE5_HYPOTHESIS model flag).
    # OFF -> the agent is byte-identical to the curated-only Hypothesis agent;
    # the inventory sampler is bound only when armed (it touches the lake).
    _generative = _generative_armed()
    # R6' construction guard: the ONLY promotion terminal the production loop
    # may wire is the held-record writer. Fail-loud HERE, before any cycle can
    # run, so a direct-promote callable can never be silently wired in.
    promote_fn = _make_promote_fn()
    _assert_promote_fn_is_held_record_writer(promote_fn)
    return LoopConfig(
        hypothesis_agent=hypothesis_agent
        or ClaudeHypothesisAgent(
            backlog_path=_BACKLOG_PATH,
            charter_path=_CHARTER_PATH,
            generative=_generative,
            inventory_fn=_make_inventory_fn() if _generative else None,
            discovery_window=discovery_window,
            oos_window=oos_window,
            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
            generated_registry_path=_GENERATED_EDGES_REGISTRY,
            backlog_append_path=_BACKLOG_PATH,
            rejection_log_path=_GENERATED_REJECTIONS,
            cadence_path=_GENERATION_CADENCE,
            generative_config_path=_GENERATIVE_CONFIG,
            generator_diversification_config_path=_GENDIV_CONFIG,
            trial_count_fn=_read_global_trial_count,
            activity_root=_ACTIVITY_ROOT,
        ),
        campaign_runner=EdgeCampaignRunner(
            discovery_window=discovery_window,
            oos_window=oos_window,
            artifact_dir=_ARTIFACT_DIR,
            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
        ),
        reviewers=reviewers,
        promote_fn=promote_fn,
        controls=controls,
        backlog=load_edge_ids(_BACKLOG_PATH),
        prereg_dir=_PREREG_DIR,
        cemetery_path=_CEMETERY_PATH,
        cemetery_lifts_path=_CEMETERY_LIFTS_PATH,
        coverage_registry_path=_COVERAGE_REGISTRY_PATH,
        capabilities_registry_path=_CAPABILITIES_REGISTRY_PATH,
        retest_queue_path=_RETEST_QUEUE_PATH,
        # B2: the SAME resolved windows the runner prices — _write_prereg
        # commits them (dates + derived/env-override source) into the
        # anti-HARKing document.
        windows=_windows,
        auto_promo_dir=_AUTO_PROMO_DIR,
        needs_human_review_dir=_NEEDS_REVIEW_DIR,
        activity_root=_ACTIVITY_ROOT,
        replication_fn=_make_replication_fn(),
        report_fn=functools.partial(write_edge_report, _REPORTS_DIR),
        memo_fn=_make_memo_fn(),
        discovery_inbox_path=_DISCOVERY_INBOX,
        trial_increment_fn=_make_trial_increment_fn(_cid_holder),
        # PR-GATE-GLOBAL-MULTIPLICITY: the generated-family deflation seams. Inert
        # for every non-generated campaign (the loop guards on campaign.generated),
        # so wiring them here cannot change today's behaviour.
        generated_family_count_fn=_gen_count,
        generated_trial_increment_fn=_gen_increment,
        prereg_commit_fn=_make_prereg_commit_fn(),
        cid_factory=_cid_factory,
        # gate_fn defaults to evaluate_gate (lib/afml; no hand-rolled literals).
        board_on_every_cycle=os.environ.get("RESEARCH_BOARD_EVERY_CYCLE", "").strip().lower()
        in ("1", "true", "yes"),
        # R1 falsification audit: wired REPORT-ONLY (records the verdict every
        # ADVANCE, attaches it to CycleOutcome). Binding is a SEPARATE operator
        # flip behind RESEARCH_FALSIFICATION_BINDING (default unset -> False ->
        # non-blocking), an exact mirror of the RESEARCH_BOARD_EVERY_CYCLE gate.
        falsification_audit_fn=_make_falsification_fn(),
        falsification_binding=os.environ.get("RESEARCH_FALSIFICATION_BINDING", "").strip().lower()
        in ("1", "true", "yes"),
    )


def _mirror_after_cycle(correlation_id: str) -> None:
    """Best-effort S3 mirror of research artifacts after a cycle completes.

    Honors ``RESEARCH_MIRROR_DISABLED=1``. Any exception is caught, logged as
    ``persist.mirror_failed``, and swallowed so it can never change the cycle's
    return value.  Made module-level for monkeypatching in tests.
    """
    disabled = os.environ.get("RESEARCH_MIRROR_DISABLED", "").strip().lower()
    if disabled in ("1", "true", "yes"):
        return

    try:
        from optionsr.lib.persist import mirror_artifacts

        mirror_artifacts(
            activity_root=_ACTIVITY_ROOT,
            correlation_id=correlation_id,
        )
    except Exception as exc:
        # Belt-and-suspenders: mirror_artifacts itself never raises, but we
        # guard the import too.
        from optionsr.lib.activity_log import log_activity

        log_activity(
            "persist.mirror_failed",
            domain="persist",
            env="research",
            actor="research_loop",
            correlation_id=correlation_id,
            activity_root=_ACTIVITY_ROOT,
            error=str(exc)[:500],
        )


def _army_armed() -> bool:
    return os.environ.get("QUANT_ARMY", "").strip().lower() in ("1", "true", "yes")


def _llm_monthly_ceiling_usd() -> float:
    from optionsr.agents.research.spend_ledger import DEFAULT_LLM_MONTHLY_CEILING_USD

    raw = os.environ.get("RESEARCH_LLM_MONTHLY_CEILING_USD", "").strip()
    if not raw:
        return DEFAULT_LLM_MONTHLY_CEILING_USD
    return float(raw)


def _write_monthly_llm_notice_if_needed(controls: Any, reason: str) -> None:
    """Best-effort operator notice for P3.3 monthly preflight halts."""
    try:
        from optionsr.agents.research.spend_ledger import write_operator_notice

        write_operator_notice(_LLM_BUDGET_NOTICE, controls.llm_monthly_spend_status(), reason)
    except Exception:
        pass


def _credit_halt_reason(marker: Path | None = None) -> str | None:
    """Anthropic credit-halt preflight: refuse the tick while the marker stands.

    Returns a one-line refusal reason, or ``None`` to proceed. The marker is
    written by :func:`_handle_credit_exhausted`; it is cleared ONLY by the
    operator deleting ``optionsr_logs/research/CREDIT_HALT`` after restoring
    credits — no code path removes it. An unreadable marker still halts (fail
    closed): IO noise is never an all-clear.
    """
    p = _CREDIT_HALT if marker is None else marker
    if not p.is_file():
        return None
    try:
        lines = p.read_text(encoding="utf-8").strip().splitlines()
    except OSError:
        return f"credit-halt marker unreadable at {p} -- halting anyway (fail closed)"
    detail = f" -- {lines[0]}" if lines else ""
    return (
        f"Anthropic credit-halt marker present ({p}); the operator must delete "
        f"it manually after restoring credits{detail}"
    )


def _handle_credit_exhausted(exc: BaseException, cid: str, controls: Any) -> bool:
    """Vendor credit-death handling: marker + notice + notification + one
    HALTED-CREDIT ledger row (instead of CRASHED). Returns True when ``exc``
    was the credit class and was handled — the caller still re-raises so the
    tick exits nonzero. Never touches KILL/ENABLED; the marker is
    operator-cleared only, and every side effect here is best-effort so the
    re-raise is never masked.
    """
    from optionsr.agents.research.auth import AnthropicCreditExhaustedError

    if not isinstance(exc, AnthropicCreditExhaustedError):
        return False
    ts = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    try:
        _CREDIT_HALT.parent.mkdir(parents=True, exist_ok=True)
        _CREDIT_HALT.write_text(
            f"{ts} Anthropic credit balance exhausted: {str(exc)[:300]}\n"
            "Cleared ONLY by the operator deleting this file after restoring "
            "credits. No code path removes it.\n",
            encoding="utf-8",
        )
    except OSError:
        pass
    try:
        from optionsr.agents.research.spend_ledger import write_operator_notice

        write_operator_notice(
            _CREDIT_HALT_NOTICE,
            controls.llm_monthly_spend_status(),
            "Anthropic refused API calls: the ACCOUNT credit balance is "
            "exhausted (vendor-side billing death; the internal monthly rail "
            "was NOT breached -- the estimator ran under actual billing). The "
            "loop is credit-halted via optionsr_logs/research/CREDIT_HALT; "
            "delete that file after restoring credits to resume.",
        )
    except Exception:
        pass
    try:
        from optionsr.lib.notify import notify

        notify(
            "credit-halt",
            "Research loop credit-halted: Anthropic credit balance exhausted. "
            "Top up, then delete optionsr_logs/research/CREDIT_HALT to resume.",
        )
    except Exception:
        pass
    _append_tick_ledger(
        cid=cid,
        admits="unknown",
        halts=1,
        budget=_monthly_budget_summary(controls),
        disposition="HALTED-CREDIT",
        event="cycle_tick",
        detail=f"AnthropicCreditExhaustedError: {str(exc)[:300]}",
    )
    _mirror_after_cycle(cid)
    print(
        f"research-loop: CREDIT HALT -- cid={cid} Anthropic credit balance "
        f"exhausted; marker written to {_CREDIT_HALT}",
        file=sys.stderr,
    )
    return True


def _preflight_crash_recovery() -> Any:
    """Run the P3.5 preflight sweep (module-level seam for hermetic tests)."""
    from optionsr.agents.research.crash_recovery import preflight_crash_recovery

    return preflight_crash_recovery(
        repo_root=_REPO_ROOT,
        research_dir=_RESEARCH_DIR,
        cycle_lock_path=_CYCLE_LOCK,
        cycle_ledger_path=_CYCLE_LEDGER,
        activity_root=_ACTIVITY_ROOT,
    )


def _evaluate_dry_guard() -> Any:
    """Evaluate the P3.1 mine-until-dry guard (module-level seam for tests).

    SESSION-9 amendment 2 semantics (supersedes the plain no-new-data guard):
    the tick SKIPs (disposition SKIPPED_DRY) only when coverage has NOT
    advanced since the last RECORDED cycle's as-of (ledger/prereg record —
    never the mirror edge) AND the last 3 consecutive completed cycles
    admitted zero novel hypotheses. Raises WindowDerivationError on an
    unreadable coverage registry (fail-LOUD, P2.5).
    """
    from optionsr.agents.research.dry_guard import evaluate_dry_guard

    return evaluate_dry_guard(
        registry_path=_COVERAGE_REGISTRY_PATH,
        ledger_path=_CYCLE_LEDGER,
        prereg_dir=_PREREG_DIR,
        # F2 knobs (operator-set; absent keys -> both mechanisms inactive and
        # the decision byte-identical to a knobs-less evaluation).
        knobs_path=_DRY_GUARD_CONFIG,
    )


# The dry-guard coverage fingerprint for the CURRENT tick (set by main() after
# the guard says RUN; read by the ledger row writers). A one-element holder —
# the same seam style as _WINDOWS_HOLDER / the cid holder — so the monkeypatch
# surface of _run_army()/main() stays signature-stable for the hermetic tests.
_GUARD_TOKEN_HOLDER: list[str] = [""]


def _novel_admits_for_outcome(outcome: Any) -> int:
    """Amendment-2 novelty count for one cycle outcome.

    "Novel" = an admitted hypothesis that survived dedup/cemetery/alias: the
    outcome carries a hypothesis AND its stage is not one of the loop's
    ``skipped_*`` rejection stages (skipped_cemetery / skipped_retest_queue
    carry the proposed-but-rejected hypothesis; skipped_no_mechanism carries
    none). Everything past those checks (blocked, fail, promoted, ...) was a
    novel admission regardless of how it was later disposed.
    """
    if getattr(outcome, "hypothesis", None) is None:
        return 0
    return 0 if str(getattr(outcome, "stage", "")).startswith("skipped_") else 1


def _monthly_budget_summary(controls: Any) -> str:
    """Compact budget string for P3.2 ledger rows (best-effort)."""
    try:
        status = controls.llm_monthly_spend_status()
    except Exception as exc:
        return f"monthly_status_error={type(exc).__name__}"
    return (
        f"month={status.month}; known_usd={status.total_usd:.2f}; "
        f"ceiling_usd={status.ceiling_usd:.2f}; entries={status.entries}; "
        f"unknown_cost_entries={status.unknown_cost_entries}"
    )


def _append_tick_ledger(
    *,
    cid: str,
    disposition: str,
    event: str = "cycle_tick",
    admits: int | str = "",
    halts: int | str = "",
    budget: str = "",
    detail: str = "",
    coverage_asof: str = "",
    novel_admits: int | str = "",
    coverage_attempt: str = "",
) -> None:
    """Append one P3.2 tick row; never obscure the cycle's own result.

    ``coverage_asof``/``novel_admits`` (P3.1 amendment-2 tokens) are set ONLY
    for rows describing a cycle that genuinely ran to a disposition — they are
    what the dry guard reads back as the durable completed-cycle record.
    ``coverage_attempt`` (F2 mechanism A token) is set on EVERY army row —
    HALTED included — recording the fingerprint the tick attempted, so the
    guard's stalled-attempt counter can see a deterministic re-mining streak
    without touching the completed-record semantics.
    """
    try:
        from optionsr.agents.research.cycle_ledger import CycleLedgerRow, append_cycle_ledger_row

        append_cycle_ledger_row(
            _CYCLE_LEDGER,
            CycleLedgerRow(
                cid=cid,
                admits=admits,
                halts=halts,
                budget=budget,
                disposition=disposition,
                event=event,
                detail=detail,
                coverage_asof=coverage_asof,
                novel_admits=novel_admits,
                coverage_attempt=coverage_attempt,
            ),
        )
    except Exception as exc:
        from optionsr.lib.activity_log import log_activity

        log_activity(
            "research.cycle_ledger_error",
            domain="research",
            env="research",
            actor="research_loop",
            correlation_id=cid,
            activity_root=_ACTIVITY_ROOT,
            error_type=type(exc).__name__,
            error=str(exc)[:500],
        )


class _SurfacePrecheck(NamedTuple):
    """F3c reachability precheck result (open/occupied/inventory counts + fence)."""

    open_cells: int
    occupied_keys: int
    inventory_columns: int
    fence: str


def _army_surface_precheck(inventory: Any) -> _SurfacePrecheck:
    """The $0 deterministic reachability precheck (FIFTY_DOLLAR_POSTMORTEM FIX 1).

    Every ``moratorium_overlap`` rejection of 2026-08-06 was decidable
    pre-spawn from files on disk — three armies paid ~$15.7 each to rediscover
    a static fact. This assembles the occupied trigger-key set from the SAME
    sources the memo_submit validator unions at submit time — the curated
    backlog, the cemetery moratoria (lift-aware) and the pending retest queue
    exactly as ``loop.run_cycle`` builds its skip set (loop.py step 2), plus
    the full generated registry — through the same
    ``occupied_column_keys``/``open_trigger_cells`` primitives, so the
    precheck can never drift from the validator. Zero open cells means every
    expressible trigger is fenced or gap-flagged: the army is skipped before
    any LLM spend, with a ledger row NAMING the fence.
    """
    from optionsr.agents.research.cemetery import dead_signal_ids
    from optionsr.agents.research.edge_backlog import load_edge_ids
    from optionsr.agents.research.generated_hypothesis import (
        occupied_column_keys,
        open_trigger_cells,
        read_generated_registry,
    )
    from optionsr.agents.research.retest_queue import pending_retest_edge_ids

    backlog = set(load_edge_ids(_BACKLOG_PATH))
    dead = set(
        # dead_signal_ids takes NO capabilities path: cemetery lifts are
        # coverage-conditioned (LOCK-052 D2), capability conditions live on
        # retest-queue entries (pending_retest_edge_ids below, which does
        # take it). Passing it here TypeError'd the F3 army precheck when
        # reached — found by the B3/B4 review rounds, red in the two
        # dry-guard tests.
        dead_signal_ids(
            _CEMETERY_PATH,
            lifts_path=_CEMETERY_LIFTS_PATH,
            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
            retest_queue_path=_RETEST_QUEUE_PATH,
        )
    )
    pending = (
        set(
            pending_retest_edge_ids(
                _RETEST_QUEUE_PATH,
                registry_path=_COVERAGE_REGISTRY_PATH,
                capabilities_path=_CAPABILITIES_REGISTRY_PATH,
            )
        )
        if _RETEST_QUEUE_PATH.exists()
        else set()
    )
    registry = read_generated_registry(_GENERATED_EDGES_REGISTRY)
    occupied = occupied_column_keys(backlog | dead | pending, generated_registry=registry)
    cells = open_trigger_cells(inventory, occupied)
    fence = ", ".join(f"{d}.{c}({o})" for d, c, o in sorted(occupied)) or "(no occupied keys)"
    return _SurfacePrecheck(
        open_cells=len(cells),
        occupied_keys=len(occupied),
        inventory_columns=len(getattr(inventory, "columns", ()) or ()),
        fence=fence,
    )


def _disposition_for_stage(stage: str) -> str:
    """Map CycleOutcome.stage to the P3.2 disposition vocabulary."""
    if stage == "halted":
        return "HALTED"
    if stage.startswith("skipped_"):
        return "SKIPPED"
    if stage in {"blocked", "blocked_provisional_data"}:
        return "BLOCKED"
    if stage == "promoted":
        return "PROMOTED"
    if stage in {"gate_fail", "fail_provisional_data"}:
        return "FAIL"
    if stage == "gate_underpowered":
        return "UNDERPOWERED"
    if stage == "board_blocked":
        return "BOARD_BLOCKED"
    return stage.upper() if stage else "UNKNOWN"


def _run_army() -> int:
    """One Quant-Army cycle (LOCK-048 D1, staged): N ephemeral quants -> per-memo
    full loop cycles -> A1 on every adjudicated survivor path.

    The deterministic pipeline per admitted memo is the UNCHANGED loop
    (prereg -> campaign -> gate -> board -> memo/report -> promote), so every
    governance invariant applies per quant.

    ``_GUARD_TOKEN_HOLDER[0]`` (set by ``main()`` from the dry-guard decision)
    is the coverage fingerprint this tick ran against; the army summary row
    records it (plus the post-dedup/cemetery novelty count) as the durable
    completed-cycle record for future dry-guard ticks.
    """
    from optionsr.agents.research.edge_backlog import load_edge_ids
    from optionsr.agents.research.loop import run_cycle
    from optionsr.agents.research.quant_runner import (
        LlmBudget,
        PrebuiltHypothesisAgent,
        QuantRunner,
        summarize_spawns,
    )
    from optionsr.agents.research.quant_tools import QuantToolHarness, ToolBudget

    llm_budget = LlmBudget(
        max_calls=int(os.environ.get("QUANT_ARMY_MAX_LLM_CALLS", "120")),
        max_tokens=int(os.environ.get("QUANT_ARMY_MAX_LLM_TOKENS", "1500000")),
    )
    # P2.5 (R9+R10): the quant army sees the SAME auto-derived, embargo-checked
    # windows as the campaign runner it feeds (fail-LOUD on an unreadable
    # registry — an army cycle must not mine a stale window either).
    _windows = _loop_windows()
    discovery_window, oos_window = _windows.discovery, _windows.oos
    inventory_raw = _make_inventory_fn()
    _inventory_holder: list[Any] = []

    def _shared_inventory() -> Any:  # one lake sweep serves all N quants
        if not _inventory_holder:
            _inventory_holder.append(inventory_raw())
        return _inventory_holder[0]

    backlog = load_edge_ids(_BACKLOG_PATH)

    # F3c — the $0 deterministic reachability precheck runs BEFORE any quant
    # spawns (and shares its inventory build with them): zero open trigger
    # cells means the entire expressible surface is fenced or gap-flagged, so
    # spawning would deterministically re-buy the 2026-08-06 zero-admission
    # outcome (~$15.7/cycle, three times to credit death). Park loudly with
    # the fence NAMED in the ledger row instead.
    surface = _army_surface_precheck(_shared_inventory())
    if surface.open_cells == 0:
        nosurf_cid = f"NOSURF-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
        _append_tick_ledger(
            cid=nosurf_cid,
            admits=0,
            halts=0,
            disposition="SKIPPED_NO_SURFACE",
            event="cycle_tick",
            detail=(
                f"quant_army; reachability precheck: 0 open trigger cells "
                f"(inventory_columns={surface.inventory_columns}, "
                f"occupied_keys={surface.occupied_keys}); fence={surface.fence}"
            ),
            coverage_attempt=_GUARD_TOKEN_HOLDER[0],
        )
        _mirror_after_cycle(nosurf_cid)
        print(
            "quant-army: SKIPPED_NO_SURFACE -- 0 open trigger cells "
            f"(inventory_columns={surface.inventory_columns}, "
            f"occupied_keys={surface.occupied_keys}); operator decision required "
            f"(fence={surface.fence})"
        )
        return 0
    print(
        f"quant-army: reachability precheck -- {surface.open_cells} open trigger "
        f"cells across {surface.inventory_columns} inventory columns "
        f"(occupied_keys={surface.occupied_keys})"
    )

    def _harness_factory(book: str, scratchpad: Path) -> QuantToolHarness:
        return QuantToolHarness(
            scratchpad=scratchpad,
            book=book,
            cemetery_path=_CEMETERY_PATH,
            retest_queue_path=_RETEST_QUEUE_PATH,
            cemetery_lifts_path=_CEMETERY_LIFTS_PATH,
            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
            discovery_window=discovery_window,
            oos_window=oos_window,
            inventory_fn=_shared_inventory,
            backlog=backlog,
            generated_registry_path=_GENERATED_EDGES_REGISTRY,
            backlog_append_path=_BACKLOG_PATH,
            budget=ToolBudget(max_calls=int(os.environ.get("QUANT_ARMY_MAX_TOOL_CALLS", "48"))),
        )

    runner = QuantRunner(
        charters_dir=_REPO_ROOT / "docs" / "charters",
        harness_factory=_harness_factory,
        n=int(os.environ.get("QUANT_ARMY_N", "3")),
        llm_budget=llm_budget,
        scratchpad_root=_RESEARCH_DIR / "quant_scratchpads",
    )
    spawns = runner.spawn_cycle()
    print(f"quant-army: research done — {dict(summarize_spawns(spawns))}")
    print(f"quant-army: llm budget {llm_budget.snapshot()}")

    outcomes: list[Any] = []
    for spawn in spawns:
        if spawn.hypothesis is None:
            continue
        cfg = build_loop_config(
            enabled=True, hypothesis_agent=PrebuiltHypothesisAgent(spawn.hypothesis)
        )
        outcome = run_cycle(cfg)
        outcomes.append(outcome)
        print(
            f"quant-army: {spawn.stamp.quant_id} -> stage={outcome.stage} "
            f"cid={outcome.correlation_id} promoted={outcome.promoted}"
        )
        if outcome.gate is not None and outcome.board is not None:
            from optionsr.agents.reporting import a1_from_cycle

            memo_path = _RESEARCH_DIR / "memos" / f"{outcome.correlation_id}_{outcome.stage}.md"
            prereg_path = Path(outcome.prereg_path) if outcome.prereg_path else None
            artifact_uris = [outcome.campaign.artifact_uri] if outcome.campaign is not None else []
            a1 = a1_from_cycle(
                _REPORTS_DIR,
                hypothesis=spawn.hypothesis,
                gate=outcome.gate,
                board=outcome.board,
                correlation_id=outcome.correlation_id,
                memo_path=memo_path if memo_path.exists() else None,
                artifact_uris=artifact_uris,
                campaign=outcome.campaign,
                prereg_path=prereg_path,
                coverage_registry_path=_COVERAGE_REGISTRY_PATH,
            )
            print(f"quant-army: A1 written -> {a1}")
            if outcome.promoted:
                # Station 5 (LOCK-030 am-001, staged): the survivor's would-be
                # promotion was HELD by promote_fn (R6'); when the operator
                # armed RESEARCH_PROMOTION_BRIDGE, open the promo/<key> PR now.
                # The env gates ONLY this PR-opening convenience — NOT any
                # registry write (there is no loop->registry code path).
                _open_promotion_pr_for_survivor(
                    key=spawn.hypothesis.sleeve_id,
                    correlation_id=outcome.correlation_id,
                    metrics=dict(outcome.gate.metrics),
                    a1_path=a1,
                    memo_path=memo_path if memo_path.exists() else None,
                    auto_promotion_record=outcome.auto_promotion_record,
                )
        try:
            _mirror_after_cycle(outcome.correlation_id)
        except Exception:
            pass
    admits = sum(1 for spawn in spawns if spawn.hypothesis is not None)
    halts = sum(1 for spawn in spawns if spawn.halt_reason) + sum(
        1 for outcome in outcomes if getattr(outcome, "stage", "") == "halted"
    )
    promoted = sum(1 for outcome in outcomes if getattr(outcome, "promoted", False))
    stages: dict[str, int] = {}
    for outcome in outcomes:
        stage = str(getattr(outcome, "stage", "unknown"))
        stages[stage] = stages.get(stage, 0) + 1
    army_cid = f"ARMY-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
    disposition = "PROMOTED" if promoted else ("HALTED" if halts else "COMPLETED")
    # P3.1 amendment-2 tokens: a HALTED army did not complete its research, so
    # it gets no completed-cycle record (conservative -> the dry streak breaks
    # toward RUN). "Novel" = outcomes that survived dedup/cemetery/alias.
    novel = sum(_novel_admits_for_outcome(outcome) for outcome in outcomes)
    completed = disposition != "HALTED"
    _append_tick_ledger(
        cid=army_cid,
        admits=admits,
        halts=halts,
        budget=(
            f"cycle_calls={llm_budget.snapshot()['calls']}; "
            f"cycle_tokens={llm_budget.snapshot()['tokens']}; "
            f"cycle_cost_usd={llm_budget.snapshot()['cost_usd_estimate']}"
        ),
        disposition=disposition,
        event="cycle_tick",
        detail=f"quant_army; spawns={len(spawns)}; outcomes={stages}",
        coverage_asof=_GUARD_TOKEN_HOLDER[0] if completed else "",
        novel_admits=novel if completed else "",
        # F2 mechanism A: EVERY army row — HALTED included — records the
        # fingerprint it attempted under the DISTINCT coverage_attempt token,
        # so the dry guard can count a stalled re-mining streak while the
        # completed-record tokens above keep their conservative semantics.
        coverage_attempt=_GUARD_TOKEN_HOLDER[0],
    )
    _mirror_after_cycle(army_cid)
    return 0


def _checkout_preflight_reason() -> str | None:
    """R13 / LOCK-035 amendment 001 A6: refuse an ARMED tick on a stale checkout.

    Returns a single-line refusal reason, or ``None`` to proceed. Delegates to
    :func:`optionsr.agents.research.checkout_preflight.checkout_halt_reason`;
    kept as a module-level seam so the hermetic scheduler suites can pin it (CI
    checks out at ``fetch-depth: 1``, where ``origin/main`` does not exist and
    the fail-CLOSED gate would otherwise refuse every armed tick). The gate's own
    coverage is ``tests/agents/research/test_checkout_preflight.py``, which
    builds real throwaway git repositories.
    """
    from optionsr.agents.research.checkout_preflight import checkout_halt_reason

    return checkout_halt_reason(_REPO_ROOT)


def main() -> int:
    # Anthropic credit-halt preflight (Phase-0 item 3): while the operator-owned
    # CREDIT_HALT marker stands, refuse the tick before ANY client build or
    # vendor API call. The notification self-rate-limits to one per (topic,
    # calendar day) in lib/notify, so the scheduler firing every tick cannot
    # spam the operator; the ledger row per tick matches the other preflight
    # skip paths. Return 0 like those paths: while halted, a tick that declines
    # to run is the CORRECT outcome, not a scheduler failure.
    credit_reason = _credit_halt_reason()
    if credit_reason is not None:
        try:
            from optionsr.lib.notify import notify

            notify(
                "credit-halt",
                "Research loop still credit-halted: restore Anthropic credits, "
                "then delete optionsr_logs/research/CREDIT_HALT to resume.",
            )
        except Exception:
            pass
        halt_cid = f"CREDIT-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
        _append_tick_ledger(
            cid=halt_cid,
            admits=0,
            halts=1,
            disposition="HALTED-CREDIT",
            event="cycle_tick",
            detail=credit_reason,
        )
        _mirror_after_cycle(halt_cid)
        print(f"research-loop: not running this tick -- {credit_reason}")
        return 0

    from optionsr.agents.research.controls import SafetyControls

    armed = _is_armed()
    # Cheap preflight FIRST so a disabled/killed/capped tick never builds the
    # Claude clients or touches the network.
    preflight = SafetyControls(
        enabled=armed,
        kill_file=_KILL_FILE,
        promotion_cap=int(os.environ.get("RESEARCH_LOOP_PROMOTION_CAP", "1")),
        cap_state_file=_CAP_STATE,
        llm_monthly_ceiling_usd=_llm_monthly_ceiling_usd(),
    )
    reason = preflight.preflight_halt_reason()
    budget = _monthly_budget_summary(preflight)
    if reason is not None:
        skip_cid = f"SKIP-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
        if "monthly LLM spend rail" in reason:
            _write_monthly_llm_notice_if_needed(preflight, reason)
        _append_tick_ledger(
            cid=skip_cid,
            admits=0,
            halts=1,
            budget=budget,
            disposition="SKIPPED" if not armed else "HALTED",
            event="cycle_tick",
            detail=reason,
        )
        _mirror_after_cycle(skip_cid)
        print(f"research-loop: not running this tick -- {reason}")
        return 0

    # R13 (LOCK-035 amendment 001 A6): an ARMED tick additionally refuses to run
    # on a checkout it cannot show to be current -- missing DF-1 honest-data
    # gate, HEAD not containing the newest known origin/main, or a dirty TRACKED
    # governance path. Evaluated AFTER preflight_halt_reason() and only when
    # armed, so a disabled / killed / capped / over-budget tick is byte-identical
    # to its pre-R13 behaviour and still touches no network.
    if armed:
        checkout_reason = _checkout_preflight_reason()
        if checkout_reason is not None:
            stale_cid = f"SKIP-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
            _append_tick_ledger(
                cid=stale_cid,
                admits=0,
                halts=1,
                budget=budget,
                disposition="HALTED",
                event="cycle_tick",
                detail=checkout_reason,
            )
            _mirror_after_cycle(stale_cid)
            print(f"research-loop: not running this tick -- {checkout_reason}")
            return 0

    # P3.5 crash recovery / mutual exclusion (before any new research state is
    # written): remove stale dead-pid cycle locks, unstage interrupted prereg
    # adds, and delete promo/* branches that never acquired a PR.  Each cleanup
    # appends to CYCLES_LEDGER.md.  A live lock means another tick is already
    # running, so this scheduled fire logs SKIPPED_LOCKED and exits cleanly.
    recovery = _preflight_crash_recovery()
    if not recovery.run_allowed:
        locked_cid = str(
            getattr(recovery, "cid", f"LOCKED-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}")
        )
        _append_tick_ledger(
            cid=locked_cid,
            admits=0,
            halts=1,
            budget=budget,
            disposition="SKIPPED_LOCKED",
            event="cycle_tick",
            detail=recovery.reason,
        )
        _mirror_after_cycle(locked_cid)
        print(f"research-loop: not running this tick -- {recovery.reason}")
        return 0

    lease = recovery.lock
    try:
        # P3.1 mine-until-dry guard (SESSION-9 amendment 2 — supersedes the
        # plain no-new-data guard). Evaluated UNDER the cycle flock so the
        # ledger read/decide/append sequence is serialized. SKIP requires BOTH:
        # (a) coverage NOT advanced since the last recorded cycle's as-of
        # (ledger coverage_asof token, prereg-record fallback — never the
        # mirror edge) AND (b) the last 3 consecutive completed cycles admitted
        # zero novel hypotheses. An unreadable coverage registry fails LOUD
        # (P2.5) — ledger-visible as CRASHED, then re-raised.
        try:
            guard = _evaluate_dry_guard()
        except Exception as exc:
            guard_cid = f"GUARD-ERR-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
            _append_tick_ledger(
                cid=guard_cid,
                admits=0,
                halts=1,
                budget=budget,
                disposition="CRASHED",
                event="cycle_tick",
                detail=f"dry-guard {type(exc).__name__}: {str(exc)[:300]}",
            )
            _mirror_after_cycle(guard_cid)
            print(
                f"research-loop: dry-guard FAILED LOUD -- {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
            raise
        if not guard.run:
            # F2: the guard now names its own parked disposition (SKIPPED_DRY
            # unchanged; SKIPPED_STALLED / SKIPPED_COOLDOWN when the operator
            # armed a config/dry_guard.yaml knob). getattr keeps the seam
            # tolerant of pre-F2 stub decisions in the hermetic suites.
            parked = str(getattr(guard, "disposition", "SKIPPED_DRY") or "SKIPPED_DRY")
            prefix = {"SKIPPED_STALLED": "STALLED", "SKIPPED_COOLDOWN": "COOLDOWN"}.get(
                parked, "DRY"
            )
            dry_cid = f"{prefix}-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
            _append_tick_ledger(
                cid=dry_cid,
                admits=0,
                halts=0,
                budget=budget,
                disposition=parked,
                event="cycle_tick",
                detail=guard.reason,
                coverage_asof=guard.coverage_token,
            )
            _mirror_after_cycle(dry_cid)
            print(f"research-loop: not running this tick -- {guard.reason}")
            return 0
        _GUARD_TOKEN_HOLDER[0] = guard.coverage_token
        print(f"research-loop: dry-guard RUN -- {guard.reason}")

        # A3 reject path (LOCK-030 am-001, staged): before this tick's research
        # work, sweep for promotion PRs the operator closed without merging and
        # park them in the retest queue. Gated by RESEARCH_PROMOTION_BRIDGE
        # (gh-backed convenience only — never a registry write); errors inside
        # are logged and swallowed.
        _route_rejected_promotions()

        # Armed and clear. QUANT_ARMY=1 routes to the Quant-Army path (N ephemeral
        # quants per cycle, LOCK-048 D1 staged); otherwise the legacy single-agent
        # cycle runs unchanged.
        if _army_armed():
            try:
                return _run_army()
            except Exception as exc:
                cid = f"ARMY-ERR-{dt.datetime.now(dt.UTC).strftime('%Y%m%dT%H%M%SZ')}"
                if _handle_credit_exhausted(exc, cid, preflight):
                    raise
                _append_tick_ledger(
                    cid=cid,
                    admits="unknown",
                    halts=1,
                    budget=_monthly_budget_summary(preflight),
                    disposition="CRASHED",
                    event="cycle_tick",
                    detail=f"quant_army {type(exc).__name__}: {str(exc)[:300]}",
                    # F2: a crashed army is still a funded attempt at this
                    # fingerprint — record it (inert for the stall counter,
                    # which counts only HALTED attempt rows).
                    coverage_attempt=_GUARD_TOKEN_HOLDER[0],
                )
                _mirror_after_cycle(cid)
                raise

        # Wire the real team and run ONE cycle (the launchd pattern:
        # one cycle per scheduled fire).
        from optionsr.agents.research.loop import run_cycle

        cfg = build_loop_config(enabled=True)

        # Wrap the cid_factory so we can recover the cycle's correlation id in the
        # except handler even if the exception escapes before run_cycle returns a
        # CycleOutcome.  Falls back to "CYCLE-ERR-<uuid>" only if the factory itself
        # never fired (e.g. exception thrown before run_cycle entered).
        import uuid as _uuid

        last_cid: list[str] = [f"CYCLE-ERR-{_uuid.uuid4().hex[:12]}"]
        _inner_factory = cfg.cid_factory

        def _capturing_factory() -> str:
            cid = _inner_factory()
            last_cid[0] = cid
            return cid

        cfg.cid_factory = _capturing_factory

        try:
            outcome = run_cycle(cfg)
        except Exception as exc:
            from optionsr.lib.activity_log import log_activity

            if _handle_credit_exhausted(exc, last_cid[0], preflight):
                raise
            _append_tick_ledger(
                cid=last_cid[0],
                admits="unknown",
                halts=1,
                budget=_monthly_budget_summary(preflight),
                disposition="CRASHED",
                event="cycle_tick",
                detail=f"{type(exc).__name__}: {str(exc)[:300]}",
            )
            _mirror_after_cycle(last_cid[0])
            log_activity(
                "research.cycle_error",
                domain="research",
                env="research",
                actor="research_loop",
                correlation_id=last_cid[0],
                activity_root=_ACTIVITY_ROOT,
                error_type=type(exc).__name__,
                error=str(exc)[:500],
            )
            print(
                f"research-loop: CYCLE ERROR -- cid={last_cid[0]} {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
            raise

        print(
            f"research-loop: cycle complete -- stage={outcome.stage} "
            f"cid={outcome.correlation_id}"
        )
        if outcome.hypothesis is not None:
            print(f"  edge={outcome.hypothesis.edge_id} promoted={outcome.promoted}")

        # P3.1 amendment-2 tokens: a halted cycle did not complete its research,
        # so it gets no completed-cycle record (conservative -> dry streak
        # breaks toward RUN). A skipped_* stage IS a completed zero-novel cycle.
        _cycle_completed = outcome.stage != "halted"
        _append_tick_ledger(
            cid=outcome.correlation_id,
            admits=1 if outcome.hypothesis is not None else 0,
            halts=1 if outcome.stage == "halted" else 0,
            budget=_monthly_budget_summary(preflight),
            disposition=_disposition_for_stage(outcome.stage),
            event="cycle_tick",
            detail=(
                f"stage={outcome.stage}; "
                f"edge={outcome.hypothesis.edge_id if outcome.hypothesis is not None else ''}; "
                f"promoted={outcome.promoted}; "
                f"halt_reason={getattr(outcome, 'halt_reason', '')}"
            ),
            coverage_asof=guard.coverage_token if _cycle_completed else "",
            novel_admits=_novel_admits_for_outcome(outcome) if _cycle_completed else "",
        )

        # Mirror evidence artifacts to S3 (best-effort; failure never changes return value).
        try:
            _mirror_after_cycle(outcome.correlation_id)
        except Exception:
            # Belt-and-suspenders: _mirror_after_cycle must never raise, but if a
            # monkeypatched stub or future regression does, we still return 0.
            pass

        return 0
    finally:
        if lease is not None:
            lease.release()


if __name__ == "__main__":
    # F4 operator path: `--rebuild-inventory` forces a column_stats.json
    # rebuild and exits — it never enters the tick path, so the launchd
    # invocation (no argv) is byte-identical to before.
    if "--rebuild-inventory" in sys.argv[1:]:
        sys.exit(_rebuild_inventory_main())
    sys.exit(main())
