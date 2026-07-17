#!/usr/bin/env python
"""Operator-run supervised smoke: ONE real autonomous cycle (Task 7). NOT CI.

The OPERATOR runs this ONCE, by hand, to watch a single full cycle end-to-end on
the REAL substrate:

    propose edge (Claude) -> backtest over the lake -> deterministic gate ->
    (on a survivor) three-Opus Board -> edge report -> held-promotion record OR
    cemetery OR blocked-on-data.

This needs the Anthropic key + the network + the lake, so the Lead does NOT run
it (CI is hermetic). It arms the loop *in-process for this one cycle only* (it
does NOT touch the persistent ``optionsr_logs/research/ENABLED`` flag or the
launchd plist), runs exactly one cycle, and prints the outcome.

Prerequisites (operator):
  1. ``ANTHROPIC_API_KEY`` in ``~/.optionsrr/.env`` (rotate first; never commit).
  2. ``MASSIVE_API_KEY`` / ``UW_API_KEY`` in ``~/.optionsrr/.env`` for the lake/UW path.
  3. ``uv pip install anthropic`` (the SDK is an operator dependency, not a CI one).

Run (from the repo root):
    PYTHONPATH=src python scripts/research/smoke_one_cycle.py

Safety: the cycle NEVER writes the registry (LOCK-030 am-001 A2). A gate- and
Board-clearing survivor is parked as a held-promotion record only
(``optionsr_logs/research/held_promotions/<key>.json``); entry to
``current_paper`` happens OUTSIDE this process, via the operator's squash-merge
of the ``promo/<key>`` PR followed by ``scripts/promote.py --from-merged-manifest``
(``current_live`` is unreachable from research under any setting). No live-order
/ broker path is reachable. The kill file
(``touch optionsr_logs/research/KILL``) halts immediately.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    # Reuse the exact production wiring, armed in-process for one cycle only.
    sys.path.insert(0, str(_REPO_ROOT / "scripts" / "research"))
    from run_loop_cycle import _ACTIVITY_ROOT, build_loop_config  # type: ignore[import-not-found]

    from optionsr.agents.research.auth import AnthropicAuthError, resolve_anthropic_key
    from optionsr.agents.research.loop import run_cycle
    from optionsr.lib.activity_log import log_activity

    try:
        resolve_anthropic_key()
    except AnthropicAuthError as exc:
        print(f"smoke: ABORT -- {exc}", file=sys.stderr)
        return 2

    print("smoke: arming ONE supervised cycle (paper-only; live is unreachable)...")
    cfg = build_loop_config(enabled=True)

    # Capture the cycle's correlation id so the error tombstone can reference it.
    last_cid: list[str] = [f"CYCLE-ERR-{uuid.uuid4().hex[:12]}"]
    _inner_factory = cfg.cid_factory

    def _capturing_factory() -> str:
        cid = _inner_factory()
        last_cid[0] = cid
        return cid

    cfg.cid_factory = _capturing_factory

    try:
        outcome = run_cycle(cfg)
    except Exception as exc:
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
            f"smoke: CYCLE ERROR -- cid={last_cid[0]} " f"{type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        raise

    print("\n=== cycle outcome ===")
    print(f"stage:           {outcome.stage}")
    print(f"correlation_id:  {outcome.correlation_id}")
    if outcome.hypothesis is not None:
        print(f"edge:            {outcome.hypothesis.edge_id}")
        print(f"mechanism:       {outcome.hypothesis.mechanism[:160]}")
    if outcome.gate is not None:
        print(f"gate verdict:    {outcome.gate.verdict} (advanced={outcome.gate.advanced})")
        print(f"gate metrics:    {outcome.gate.metrics}")
    if outcome.board is not None:
        for v in outcome.board.verdicts:
            print(f"  board {v.role}: {v.verdict} -> {v.report_uri}")
    print(f"promoted:        {outcome.promoted}")
    if outcome.halt_reason:
        print(f"halt_reason:     {outcome.halt_reason}")
    print(
        "\nReports: optionsr_logs/reports/  ·  blocked: optionsr_logs/discovery_inbox.md  ·  "
        "promotions: optionsr_logs/research/auto_promo/  ·  cemetery: data/cemetery.parquet"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
