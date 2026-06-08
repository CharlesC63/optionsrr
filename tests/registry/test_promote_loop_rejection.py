"""promote.py loop-initiated current_live rejection (LOCK-030 Task 3b).

The autonomous loop self-promotes to current_paper ONLY; a loop-initiated
current_live is rejected with a named exception, before any registry/git side
effect.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "promote.py"


def _load_promote():
    spec = importlib.util.spec_from_file_location("promote_loop", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["promote_loop"] = mod
    spec.loader.exec_module(mod)
    return mod


promote_mod = _load_promote()


def _live(initiated_by, *, lock_ref="LOCK-030"):
    return dict(
        slot="current_live",
        key="A",
        artifact_uri="s3://optionsrr/art",
        metrics=None,
        lock_ref=lock_ref,
        force=False,
        initiated_by=initiated_by,
    )


def test_loop_initiated_current_live_raises_named_exception() -> None:
    with pytest.raises(promote_mod.LoopLivePromotionRejected):
        promote_mod.promote(**_live("research_loop"))


def test_unspecified_current_live_fails_closed() -> None:
    # No initiator (None) must be REJECTED for current_live (fail closed), not
    # allowed through to later validation.
    with pytest.raises(promote_mod.LoopLivePromotionRejected):
        promote_mod.promote(**_live(None))


def test_future_autonomous_initiator_current_live_rejected() -> None:
    # Any future autonomous initiator (not the human grant) is rejected too.
    with pytest.raises(promote_mod.LoopLivePromotionRejected):
        promote_mod.promote(**_live("research_loop_v2"))


def test_human_grant_current_live_passes_grant_check() -> None:
    # Only an explicit human grant passes the live gate; it then fails later
    # validation here (missing sha256 -> SystemExit), proving the grant cleared
    # step 1b (no LoopLivePromotionRejected).
    with pytest.raises(SystemExit):
        promote_mod.promote(**_live("human", lock_ref="LOCK-006"))


def test_loop_current_paper_passes_step_1b(tmp_path: Path) -> None:
    # A loop-initiated current_paper is NOT rejected by step 1b; it proceeds and
    # fails later (missing sha256 -> SystemExit), i.e. no LoopLivePromotionRejected.
    with pytest.raises(SystemExit):
        promote_mod.promote(
            slot="current_paper",
            key="A",
            artifact_uri="s3://optionsrr/art",
            metrics=None,
            lock_ref="LOCK-030",
            force=False,
            initiated_by="research_loop",
        )


def test_cli_rejects_loop_current_live() -> None:
    rc = promote_mod.main(
        [
            "--slot",
            "current_live",
            "--key",
            "A",
            "--artifact-uri",
            "s3://optionsrr/art",
            "--lock-ref",
            "LOCK-030",
            "--initiated-by",
            "research_loop",
        ]
    )
    assert rc == 1
