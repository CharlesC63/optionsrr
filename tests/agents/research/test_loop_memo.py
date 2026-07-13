"""B-6: the memo-chain seam fires pre-gate and at terminal outcomes.

The memo is reporting-only: a memo_fn crash must never alter the cycle's
course, and memo_fn=None must be a byte-identical no-op.
"""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.research.loop import run_cycle
from optionsr.agents.research.spend_ledger import LlmSpendLedgerError

# Reuse the hermetic fixtures the binding-safety suite already maintains.
from tests.agents.research.test_loop import ADVANCE, FAIL, _config


class RecordingMemo:
    def __init__(self, *, boom: bool = False) -> None:
        self.calls: list[dict[str, object]] = []
        self._boom = boom

    def __call__(self, **kwargs: object) -> Path:
        self.calls.append(kwargs)
        if self._boom:
            raise RuntimeError("memo chain exploded")
        return Path("/dev/null")


def test_memo_fires_pre_gate_and_at_terminal_outcome(tmp_path: Path) -> None:
    memo = RecordingMemo()
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS")
    cfg.memo_fn = memo
    out = run_cycle(cfg)
    assert out.stage == "promoted"

    stages = [c["stage"] for c in memo.calls]
    assert stages == ["pre_gate", "promoted"]

    pre = memo.calls[0]
    assert pre["gate"] is None and pre["board"] is None
    assert pre["correlation_id"] == "CAMP-fixed"
    assert pre["campaign"] is not None and pre["hypothesis"] is not None

    final = memo.calls[1]
    assert final["gate"] is not None
    assert final["board"] is not None  # unanimous board rode the promotion path


def test_memo_fires_on_gate_fail_terminal(tmp_path: Path) -> None:
    memo = RecordingMemo()
    cfg = _config(tmp_path, gate=FAIL)
    cfg.memo_fn = memo
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert [c["stage"] for c in memo.calls] == ["pre_gate", "gate_fail"]


def test_memo_crash_never_alters_the_cycle(tmp_path: Path) -> None:
    memo = RecordingMemo(boom=True)
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS")
    cfg.memo_fn = memo
    out = run_cycle(cfg)
    assert out.stage == "promoted"  # both memo calls raised; cycle unaffected
    assert len(memo.calls) == 2


def test_memo_spend_ledger_error_fails_closed(tmp_path: Path) -> None:
    def _memo(**_kwargs: object) -> Path:
        raise LlmSpendLedgerError("ledger unavailable")

    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS")
    cfg.memo_fn = _memo
    try:
        run_cycle(cfg)
    except LlmSpendLedgerError as exc:
        assert "ledger unavailable" in str(exc)
    else:  # pragma: no cover - assertion path
        raise AssertionError("LlmSpendLedgerError must fail closed")


def test_memo_none_is_a_noop(tmp_path: Path) -> None:
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS")
    assert cfg.memo_fn is None
    out = run_cycle(cfg)
    assert out.stage == "promoted"
