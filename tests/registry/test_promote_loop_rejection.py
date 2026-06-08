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


def test_loop_initiated_current_live_raises_named_exception() -> None:
    with pytest.raises(promote_mod.LoopLivePromotionRejected):
        promote_mod.promote(
            slot="current_live",
            key="A",
            artifact_uri="s3://optionsrr/art",
            metrics=None,
            lock_ref="LOCK-030",
            force=False,
            initiated_by="research_loop",
        )


def test_human_current_live_is_not_loop_rejected() -> None:
    # A human-initiated current_live passes step 1b (it is not loop-capped); it
    # then fails later validation (here: missing sha256 -> SystemExit), proving
    # the loop rejection did NOT fire for a human initiator.
    with pytest.raises(SystemExit):
        promote_mod.promote(
            slot="current_live",
            key="A",
            artifact_uri="s3://optionsrr/art",
            metrics=None,
            lock_ref="LOCK-006",
            force=False,
            initiated_by=None,
        )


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
