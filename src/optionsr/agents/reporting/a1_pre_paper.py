"""A1 pre-paper promotion report writer (LOCK-029 amendment 001 §A9).

The Reporting Agent's first artifact template. Per the §A9 table
(``optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md``):

- **Trigger:** Gate ADVANCE + Board unanimous PASS
- **Reads:** gate verdict, prereg/memo, audit (Board) reports
- **Writes:** ``optionsr_logs/reports/promotion/<strategy>/A1.md``

All Reporting Agent templates are "deterministic Python writing markdown. No
LLM in the report generation path" (§A9). The operator reads A1 before the
squash-merge that gates paper promotion (§A9), so the report is evidentiary:

- every artifact URI is listed with its sha256, or an honest
  ``hash unavailable`` when no local bytes exist to hash (e.g. ``s3://`` URIs);
- the report carries a self-hash: the final ``CONTENT-SHA256:`` line is the
  sha256 of every byte above it, and a sibling ``A1.sha256`` file repeats that
  digest so tampering with either file is detectable;
- the literal ``READY-FOR-PAPER: yes`` marker appears ONLY when the
  deterministic gate advanced (LOCK-030 D3) AND the Board was a unanimous
  PASS — otherwise ``READY-FOR-PAPER: no (<reason>)`` states why.

This writer computes NO advancement verdict; it formats the gate/Board facts
it is handed. The strategy key is ``hypothesis.sleeve_id``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.types import BoardOutcome, GateOutcome, Hypothesis

__all__ = [
    "HASH_LINE_PREFIX",
    "HASH_UNAVAILABLE",
    "a1_from_cycle",
    "a1_report_path",
    "write_a1_report",
]

#: Prefix of the final self-hash line. Everything ABOVE this line is hashed.
HASH_LINE_PREFIX = "CONTENT-SHA256: "

#: Honest placeholder when no local bytes exist to hash (e.g. s3:// URIs).
HASH_UNAVAILABLE = "hash unavailable"

# The four ship-rule metrics (LOCK-027 constants live in lib/afml/gates.py;
# key names match the gate's metrics dict as rendered by research/reports.py).
_FOUR_METRICS: tuple[tuple[str, str], ...] = (
    ("auc", "AUC"),
    ("path_ic", "path-IC"),
    ("dsr", "DSR"),
    ("net_sharpe", "net Sharpe"),
)


def a1_report_path(reports_root: Path, strategy_key: str) -> Path:
    """§A9 path: ``<reports_root>/promotion/<strategy>/A1.md``."""
    return reports_root / "promotion" / strategy_key / "A1.md"


def _fmt_metric(value: object) -> str:
    return f"{value:.4f}" if isinstance(value, int | float) else "n/a"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _local_candidate(uri: str) -> Path | None:
    """Map a URI to a local path when one can exist; None for remote schemes."""
    if uri.startswith("file://"):
        return Path(uri[len("file://") :])
    if "://" in uri:  # s3://, https://, ... -- no local bytes to hash
        return None
    return Path(uri)


def _ready_marker(gate: GateOutcome, board: BoardOutcome) -> str:
    """The literal promotion marker. ``yes`` ONLY on gate-advanced + unanimous PASS."""
    if gate.advanced and board.unanimous_pass:
        return "READY-FOR-PAPER: yes"
    reasons: list[str] = []
    if not gate.advanced:
        reasons.append(
            f"gate did not advance: verdict={gate.verdict}, "
            f"stage_b={gate.stage_b_verdict}, delta1={gate.delta1_verdict}"
        )
    if not board.unanimous_pass:
        dissent = board.dissent
        if dissent:
            detail = ", ".join(
                f"{v.role}={v.verdict}{' [errored]' if v.errored else ''}" for v in dissent
            )
            reasons.append(f"Board not unanimous: {detail}")
        else:
            roles = sorted(v.role for v in board.verdicts)
            reasons.append(f"Board not unanimous: required role(s) missing (have: {roles})")
    return f"READY-FOR-PAPER: no ({'; '.join(reasons)})"


def write_a1_report(
    reports_root: Path,
    *,
    hypothesis: Hypothesis,
    gate: GateOutcome,
    board: BoardOutcome,
    correlation_id: str,
    memo_path: Path | None,
    memo_sha256: str | None,
    artifact_uris: list[str],
    artifact_hashes: dict[str, str],
    metrics: dict[str, float],
    now: datetime,
) -> Path:
    """Write the A1 pre-paper report; return its path.

    Deterministic markdown from the facts handed in -- no verdict is computed
    here. ``artifact_hashes`` maps artifact URI -> sha256; URIs with no entry
    render an honest ``hash unavailable``. A sibling ``A1.sha256`` is written
    next to ``A1.md`` carrying the same content digest as the report's final
    ``CONTENT-SHA256:`` line (the sha256 of every byte above that line).
    """
    strategy_key = hypothesis.sleeve_id
    path = a1_report_path(reports_root, strategy_key)
    path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        f"# A1 pre-paper report — {strategy_key}",
        "",
        f"**Strategy key:** {strategy_key}",
        f"**Hypothesis:** {hypothesis.hypothesis_id}  ·  **Edge:** {hypothesis.edge_id}",
        f"**Correlation id:** {correlation_id}",
        f"**Written:** {now.isoformat()}",
        "**Doctrine:** LOCK-029 amendment 001 §A9 — deterministic Python writing "
        "markdown; no LLM in the report generation path.",
        "",
        "## Memo",
        "",
        f"- **memo path:** {memo_path if memo_path is not None else '(no memo)'}",
        f"- **memo sha256:** {memo_sha256 if memo_sha256 else HASH_UNAVAILABLE}",
        "",
        "## Artifacts",
        "",
    ]
    if artifact_uris:
        for uri in artifact_uris:
            lines.append(f"- `{uri}` — sha256: {artifact_hashes.get(uri) or HASH_UNAVAILABLE}")
    else:
        lines.append("- (no artifacts recorded)")
    lines += [
        "",
        "## Deterministic gate (LOCK-030 D3 — binding)",
        "",
        f"- **verdict:** {gate.verdict} (advanced={gate.advanced})",
        f"- **stage-B verdict:** {gate.stage_b_verdict}  ·  "
        f"**delta-1 verdict:** {gate.delta1_verdict}",
        "- "
        + "  ·  ".join(
            f"**{label}:** {_fmt_metric(gate.metrics.get(key, metrics.get(key)))}"
            for key, label in _FOUR_METRICS
        ),
    ]
    if gate.reason:
        lines.append(f"- **reason:** {gate.reason}")
    extra = {k: v for k, v in sorted(metrics.items()) if k not in dict(_FOUR_METRICS)}
    if extra:
        lines += ["", "### Supplementary metrics", ""]
        lines += [f"- {k}: {_fmt_metric(v)}" for k, v in extra.items()]
    lines += [
        "",
        "## Board (unanimous PASS required)",
        "",
    ]
    for v in board.verdicts:
        lines.append(
            f"- **{v.role}:** {v.verdict} — report: {v.report_uri or '(no uri)'} "
            f"(errored={v.errored})"
        )
    lines += [
        "",
        f"**Unanimous PASS:** {board.unanimous_pass}",
        "",
        _ready_marker(gate, board),
        "",
    ]

    body = "\n".join(lines)
    digest = _sha256_bytes(body.encode("utf-8"))
    path.write_text(f"{body}{HASH_LINE_PREFIX}{digest}\n", encoding="utf-8")
    path.with_name("A1.sha256").write_text(f"{digest}\n", encoding="utf-8")
    return path


def a1_from_cycle(
    reports_root: Path,
    *,
    hypothesis: Hypothesis,
    gate: GateOutcome,
    board: BoardOutcome,
    correlation_id: str,
    memo_path: Path | None = None,
    artifact_uris: Sequence[str] = (),
    now: datetime | None = None,
) -> Path:
    """One-call seam for the research loop: compute hashes, then write A1.

    Convenience wrapper so the loop (B-6 wires the actual call) hands over only
    what a cycle already has. Hash policy: the memo file's bytes are hashed
    when ``memo_path`` names an existing file; each artifact URI is hashed only
    when it resolves to a local file (plain paths or ``file://``) -- remote
    URIs such as ``s3://`` render ``hash unavailable`` unless local bytes exist.
    """
    memo_sha256 = _sha256_file(memo_path) if memo_path is not None and memo_path.is_file() else None
    artifact_hashes: dict[str, str] = {}
    for uri in artifact_uris:
        local = _local_candidate(uri)
        if local is not None and local.is_file():
            artifact_hashes[uri] = _sha256_file(local)
    return write_a1_report(
        reports_root,
        hypothesis=hypothesis,
        gate=gate,
        board=board,
        correlation_id=correlation_id,
        memo_path=memo_path,
        memo_sha256=memo_sha256,
        artifact_uris=list(artifact_uris),
        artifact_hashes=artifact_hashes,
        metrics=dict(gate.metrics),
        now=now or datetime.now(UTC),
    )
