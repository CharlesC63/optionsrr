"""Hermetic tests for the A1 pre-paper report writer (LOCK-029 am-1 §A9).

Covers: §A9 path shape, the READY-FOR-PAPER marker both ways (gate-advanced +
unanimous PASS -> yes; dissent / non-advanced gate -> no), the content
self-hash + sibling ``A1.sha256``, artifact hash rendering (real sha256 vs the
honest ``hash unavailable``), and the ``a1_from_cycle`` hash-computing seam.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.reporting import (
    HASH_LINE_PREFIX,
    HASH_UNAVAILABLE,
    a1_from_cycle,
    a1_report_path,
    write_a1_report,
)
from optionsr.agents.research.types import (
    BoardOutcome,
    BoardVerdict,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 7, 10, 14, 30, tzinfo=UTC)

_METRICS = {"auc": 0.61, "path_ic": 0.052, "dsr": 0.97, "net_sharpe": 1.31}


def _hypothesis(sleeve_id: str = "SYS-H1-EXAMPLE") -> Hypothesis:
    return Hypothesis(
        hypothesis_id="HYP-0001",
        sleeve_id=sleeve_id,
        edge_id="EDGE-042",
        mechanism="Post-earnings VRP persists while dealers stay short gamma.",
        as_of=_NOW,
    )


def _gate(*, advanced: bool = True) -> GateOutcome:
    if advanced:
        return GateOutcome(
            verdict="ADVANCE",
            advanced=True,
            underpowered=False,
            stage_b_verdict="ADVANCE",
            delta1_verdict="SURVIVES",
            metrics=dict(_METRICS),
        )
    return GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAILS",
        metrics={"auc": 0.51, "path_ic": 0.01, "dsr": 0.20, "net_sharpe": 0.4},
        reason="stage-B four-metric gate FAIL",
    )


def _board(*, dissent_role: str | None = None) -> BoardOutcome:
    verdicts = []
    for role in ("auditor", "tester", "risk"):
        if role == dissent_role:
            verdicts.append(
                BoardVerdict(
                    role=role,
                    verdict="FAIL",
                    report_uri=f"optionsr_logs/board_reports/{role}.md",
                    rationale="reproduction diverged",
                )
            )
        else:
            verdicts.append(
                BoardVerdict(
                    role=role,
                    verdict="PASS",
                    report_uri=f"optionsr_logs/board_reports/{role}.md",
                )
            )
    return BoardOutcome(verdicts=tuple(verdicts))


def _write(tmp_path: Path, **overrides: object) -> Path:
    kwargs: dict[str, object] = dict(
        hypothesis=_hypothesis(),
        gate=_gate(),
        board=_board(),
        correlation_id="corr-abc123",
        memo_path=None,
        memo_sha256=None,
        artifact_uris=[],
        artifact_hashes={},
        metrics=dict(_METRICS),
        now=_NOW,
    )
    kwargs.update(overrides)
    return write_a1_report(tmp_path, **kwargs)  # type: ignore[arg-type]


def _split_self_hash(path: Path) -> tuple[str, str]:
    """Return (body-above-hash-line, embedded digest)."""
    text = path.read_text(encoding="utf-8")
    idx = text.rindex(HASH_LINE_PREFIX)
    body = text[:idx]
    embedded = text[idx + len(HASH_LINE_PREFIX) :].strip()
    return body, embedded


def test_path_shape_is_lock029_am1_a9(tmp_path: Path) -> None:
    path = _write(tmp_path)
    assert path == tmp_path / "promotion" / "SYS-H1-EXAMPLE" / "A1.md"
    assert path == a1_report_path(tmp_path, "SYS-H1-EXAMPLE")
    assert path.is_file()
    assert (path.parent / "A1.sha256").is_file()


def test_header_carries_strategy_correlation_timestamp(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    assert "# A1 pre-paper report — SYS-H1-EXAMPLE" in text
    assert "**Correlation id:** corr-abc123" in text
    assert _NOW.isoformat() in text
    assert "**Hypothesis:** HYP-0001" in text


def test_marker_yes_only_on_advance_plus_unanimous(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    assert "\nREADY-FOR-PAPER: yes\n" in text
    assert "READY-FOR-PAPER: no" not in text


def test_marker_no_on_board_dissent(tmp_path: Path) -> None:
    text = _write(tmp_path, board=_board(dissent_role="tester")).read_text(encoding="utf-8")
    assert "READY-FOR-PAPER: yes" not in text
    assert "READY-FOR-PAPER: no (" in text
    assert "tester=FAIL" in text
    assert "**Unanimous PASS:** False" in text


def test_marker_no_when_gate_did_not_advance(tmp_path: Path) -> None:
    text = _write(tmp_path, gate=_gate(advanced=False)).read_text(encoding="utf-8")
    assert "READY-FOR-PAPER: yes" not in text
    assert "READY-FOR-PAPER: no (gate did not advance: verdict=FAIL" in text
    assert "stage_b=FAIL" in text
    assert "delta1=FAILS" in text


def test_four_gate_metrics_and_verdicts_rendered(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    assert "**verdict:** ADVANCE (advanced=True)" in text
    assert "**stage-B verdict:** ADVANCE" in text
    assert "**delta-1 verdict:** SURVIVES" in text
    assert "**AUC:** 0.6100" in text
    assert "**path-IC:** 0.0520" in text
    assert "**DSR:** 0.9700" in text
    assert "**net Sharpe:** 1.3100" in text


def test_board_verdicts_rendered_per_role(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    for role in ("auditor", "tester", "risk"):
        assert f"**{role}:** PASS — report: optionsr_logs/board_reports/{role}.md" in text
        assert "(errored=False)" in text
    assert "**Unanimous PASS:** True" in text


def test_self_hash_verifies_and_matches_sibling(tmp_path: Path) -> None:
    path = _write(tmp_path)
    body, embedded = _split_self_hash(path)
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == embedded
    assert (path.parent / "A1.sha256").read_text(encoding="utf-8").strip() == embedded


def test_self_hash_detects_tamper(tmp_path: Path) -> None:
    path = _write(tmp_path)
    body, embedded = _split_self_hash(path)
    tampered = body.replace("READY-FOR-PAPER: yes", "READY-FOR-PAPER: no (tampered)")
    assert hashlib.sha256(tampered.encode("utf-8")).hexdigest() != embedded


def test_artifact_hashes_rendered_or_honestly_unavailable(tmp_path: Path) -> None:
    text = _write(
        tmp_path,
        artifact_uris=["s3://bucket/run/artifact.parquet", "local/verdict.json"],
        artifact_hashes={"local/verdict.json": "ab" * 32},
    ).read_text(encoding="utf-8")
    assert f"- `s3://bucket/run/artifact.parquet` — sha256: {HASH_UNAVAILABLE}" in text
    assert f"- `local/verdict.json` — sha256: {'ab' * 32}" in text


def test_memo_identity_rendered(tmp_path: Path) -> None:
    memo = tmp_path / "memo.md"
    text = _write(tmp_path, memo_path=memo, memo_sha256="cd" * 32).read_text(encoding="utf-8")
    assert f"- **memo path:** {memo}" in text
    assert f"- **memo sha256:** {'cd' * 32}" in text
    # and the honest default when no memo exists
    text2 = _write(tmp_path).read_text(encoding="utf-8")
    assert "- **memo path:** (no memo)" in text2
    assert f"- **memo sha256:** {HASH_UNAVAILABLE}" in text2


def test_a1_from_cycle_hashes_memo_and_local_artifacts(tmp_path: Path) -> None:
    memo = tmp_path / "memo" / "EDGE-042_2026-07-10.md"
    memo.parent.mkdir(parents=True)
    memo.write_bytes(b"prereg memo bytes\n")
    artifact = tmp_path / "artifacts" / "verdict.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b'{"verdict": "ADVANCE"}\n')

    path = a1_from_cycle(
        tmp_path / "reports",
        hypothesis=_hypothesis(),
        gate=_gate(),
        board=_board(),
        correlation_id="corr-cycle-1",
        memo_path=memo,
        artifact_uris=[str(artifact), "s3://bucket/run/series.parquet"],
        now=_NOW,
    )
    assert path == tmp_path / "reports" / "promotion" / "SYS-H1-EXAMPLE" / "A1.md"
    text = path.read_text(encoding="utf-8")
    memo_digest = hashlib.sha256(memo.read_bytes()).hexdigest()
    artifact_digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert f"- **memo sha256:** {memo_digest}" in text
    assert f"- `{artifact}` — sha256: {artifact_digest}" in text
    assert f"- `s3://bucket/run/series.parquet` — sha256: {HASH_UNAVAILABLE}" in text
    assert "\nREADY-FOR-PAPER: yes\n" in text
    # self-hash still verifies on the from-cycle path
    body, embedded = _split_self_hash(path)
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == embedded
