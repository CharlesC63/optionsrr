#!/usr/bin/env python
"""Operator-run supervised smoke: ONE GENERATIVE cycle (PR-HYP-GEN-049 §5). NOT CI.

The OPERATOR runs this ONCE, by hand, with the live model REPLACING the hermetic
stub, to watch the discovery arm originate one edge end-to-end on the REAL
substrate:

    ORIGINATE edge spec (Claude, generative) -> validate (deterministic) ->
    (if admitted) backtest over the lake -> deterministic gate -> disposition.

It prints, for the PR body verbatim: (1) the raw generated PROPOSAL JSON the model
returned, (2) the VALIDATION outcome (admitted, or the rejection reasons), and
(3) if admitted, the full CAMPAIGN + GATE result, whatever it is.

This needs the Anthropic key + the network + the lake, so the Lead does NOT run
it (CI is hermetic). It arms generation IN-PROCESS for this one cycle only (it
sets ``HYPOTHESIS_GENERATIVE`` for this process; it does NOT touch the persistent
``optionsr_logs/research/ENABLED`` flag or the launchd plist) and forces the
curated backlog empty so generation fires deterministically.

Prerequisites (operator):
  1. ``ANTHROPIC_API_KEY`` in ``~/.optionsrr/.env`` (rotate first; never commit).
  2. ``MASSIVE_API_KEY`` / ``UW_API_KEY`` in ``~/.optionsrr/.env`` for the lake path.
  3. ``uv pip install anthropic`` (the SDK is an operator dependency, not a CI one).

Run (from the repo root):
    PYTHONPATH=src python scripts/research/smoke_generative_cycle.py

Safety: identical to smoke_one_cycle — the cycle NEVER writes the registry
(LOCK-030 am-001 A2); a survivor is parked as a held-promotion record only, and
entry to ``current_paper`` requires the operator's squash-merge of the
``promo/<key>`` PR (``current_live`` is unreachable from research under any
setting); no broker path is reachable; ``touch optionsr_logs/research/KILL``
halts immediately. The generated text is a STRUCTURED SPEC, parsed and
validated, never executed.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    os.environ["HYPOTHESIS_GENERATIVE"] = "1"  # arm generation for THIS process only
    sys.path.insert(0, str(_REPO_ROOT / "scripts" / "research"))
    from run_loop_cycle import (  # type: ignore[import-not-found]
        _ACTIVITY_ROOT,
        _GENERATED_EDGES_REGISTRY,
        build_loop_config,
    )

    from optionsr.agents.research.auth import AnthropicAuthError, resolve_anthropic_key
    from optionsr.agents.research.loop import run_cycle

    try:
        resolve_anthropic_key()
    except AnthropicAuthError as exc:
        print(f"smoke: ABORT -- {exc}", file=sys.stderr)
        return 2

    print("smoke: arming ONE supervised GENERATIVE cycle (paper-only; live unreachable)...")
    cfg = build_loop_config(enabled=True)
    # Force the curated backlog empty so the generative branch fires this cycle.
    cfg.backlog = []

    # Tee the raw model output so the PR body can show the literal proposal JSON.
    agent = cfg.hypothesis_agent
    raw_outputs: list[str] = []
    _inner_call = agent._call_model  # type: ignore[attr-defined]

    def _teeing_call(prompt: str, *, correlation_id: str) -> str:
        text = _inner_call(prompt, correlation_id=correlation_id)
        raw_outputs.append(text)
        return text

    agent._call_model = _teeing_call  # type: ignore[attr-defined]

    last_cid = [f"CYCLE-ERR-{uuid.uuid4().hex[:12]}"]
    _inner_factory = cfg.cid_factory

    def _capturing_factory() -> str:
        cid = _inner_factory()
        last_cid[0] = cid
        return cid

    cfg.cid_factory = _capturing_factory

    outcome = run_cycle(cfg)

    print("\n=== (1) RAW GENERATED PROPOSAL JSON (model output) ===")
    for i, raw in enumerate(raw_outputs):
        label = "initial" if i == 0 else f"repair-pass-{i}"
        print(f"--- {label} ---\n{raw}")
    if not raw_outputs:
        print("(no model call — rate-limited or generation not triggered)")

    print("\n=== (2) VALIDATION OUTCOME (deterministic, from the ledger) ===")
    for event in _read_generation_events(_ACTIVITY_ROOT):
        print(json.dumps(event, sort_keys=True))

    print("\n=== (3) CYCLE / CAMPAIGN + GATE OUTCOME ===")
    print(f"stage:           {outcome.stage}")
    print(f"correlation_id:  {outcome.correlation_id}")
    if outcome.hypothesis is not None:
        print(f"edge:            {outcome.hypothesis.edge_id}")
        print(f"generated:       {outcome.hypothesis.params.get('generated')}")
        print(f"mechanism:       {outcome.hypothesis.mechanism[:200]}")
    if outcome.gate is not None:
        print(f"gate verdict:    {outcome.gate.verdict} (advanced={outcome.gate.advanced})")
        print(f"gate metrics:    {outcome.gate.metrics}")
    if outcome.board is not None:
        for v in outcome.board.verdicts:
            print(f"  board {v.role}: {v.verdict} -> {v.report_uri}")
    print(f"promoted:        {outcome.promoted}")

    if _GENERATED_EDGES_REGISTRY.is_file():
        print("\n=== generated-edge registry (admitted edges) ===")
        print(_GENERATED_EDGES_REGISTRY.read_text(encoding="utf-8"))

    return 0


def _read_generation_events(activity_root: Path) -> list[dict]:
    """Best-effort: pull this run's generation events from the research ledger."""
    events: list[dict] = []
    research_dir = Path(activity_root) / "research"
    if not research_dir.is_dir():
        return events
    wanted = {
        "research.edge_generated",
        "research.edge_generation_rejected",
        "research.llm_call",
    }
    for jsonl in sorted(research_dir.glob("*.jsonl")):
        try:
            for line in jsonl.read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                if rec.get("event") in wanted:
                    events.append(rec)
        except (OSError, json.JSONDecodeError):
            continue
    return events[-12:]  # the tail is this run


if __name__ == "__main__":
    sys.exit(main())
