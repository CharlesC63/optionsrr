#!/usr/bin/env python
"""One autonomous research-loop cycle (LOCK-030 Task 4). SHIPS DISABLED.

This is the scheduler entry point (driven by the launchd plist template alongside
it). It is **disabled by default**: the loop never self-arms. Arming is a
separate, explicit operator action:

  1. create the enable flag:   touch optionsr_logs/research/ENABLED
  2. (optionally) load launchd: launchctl load scripts/research/com.optionsrr.research-loop.plist

The kill file halts immediately at any time:

      touch optionsr_logs/research/KILL

Safety: the loop self-promotes to ``current_paper`` ONLY (it passes
``initiated_by="research_loop"`` so ``promote.py`` rejects any ``current_live``).
Live paper *execution* (forward quote capture / paper orders) is a deferred
post-broker follow-up; this entry runs the research -> gate -> Board ->
self-promote-to-paper machinery only. Requires the ``anthropic`` SDK and
``ANTHROPIC_API_KEY`` in ``~/.optionsrr/.env`` when armed.

Not part of CI.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_RESEARCH_DIR = _REPO_ROOT / "optionsr_logs" / "research"
_ENABLE_FLAG = _RESEARCH_DIR / "ENABLED"
_KILL_FILE = _RESEARCH_DIR / "KILL"
_CAP_STATE = _RESEARCH_DIR / "promotion_cap_state.json"


def _is_armed() -> bool:
    """The loop is armed only if the operator created the enable flag (or env)."""
    if os.environ.get("RESEARCH_LOOP_ENABLED", "").strip() in ("1", "true", "yes"):
        return True
    return _ENABLE_FLAG.exists()


def main() -> int:
    from optionsr.agents.research.controls import SafetyControls

    armed = _is_armed()
    controls = SafetyControls(
        enabled=armed,
        kill_file=_KILL_FILE,
        promotion_cap=int(os.environ.get("RESEARCH_LOOP_PROMOTION_CAP", "1")),
        cap_state_file=_CAP_STATE,
    )

    reason = controls.preflight_halt_reason()
    if reason is not None:
        print(f"research-loop: not running this tick -- {reason}")
        return 0

    # Armed and clear to run. The production LoopConfig wiring (Claude agents +
    # the real campaign runner over the existing sims/strategy engines) is the
    # operator-armed, post-broker step; it is intentionally NOT wired into this
    # shipped-disabled entry so that landing this PR can never run a live cycle.
    print(
        "research-loop: ARMED but no production campaign runner is wired in this build. "
        "Wire LoopConfig (ClaudeHypothesisAgent + ClaudeBoardReviewer + a CampaignRunner "
        "over the existing engines) before running live cycles. Refusing to proceed."
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
