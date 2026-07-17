"""Unanimous three-reviewer Board sign-off + auto-promotion record (LOCK-030 D2/D3).

On a four-metric-clearing survivor the loop spawns the three Group C Board
reviewers (Auditor + Tester + Risk) independently (no shared scratchpad, per
§6.3). Reviewer model per LOCK-040 am-002: claude-fable-5 primary with
claude-opus-4-8 fallback, resolved from the ``claude_models`` block of
``models/registry.yaml``. ALL THREE must return PASS (unanimity). The Board is
veto-only: it can BLOCK but can never turn a deterministic gate FAIL into a
pass -- only ADVANCE survivors ever reach it.

The §16-satisfying artifact for the paper tier is the append-only, hash-logged
auto-promotion record carrying the three verdicts + report URIs + the gate
result + the campaign correlation_id.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.protocols import BoardReviewer
from optionsr.agents.research.spend_ledger import LlmSpendLedgerError
from optionsr.agents.research.types import (
    BoardOutcome,
    BoardVerdict,
    GateOutcome,
    Hypothesis,
)

__all__ = [
    "BOARD_MODEL",
    "BOARD_ROLE",
    "BOARD_ROLES",
    "ClaudeBoardReviewer",
    "parse_board_verdict",
    "run_board",
    "write_auto_promotion_record",
]

BOARD_ROLES: tuple[str, ...] = ("auditor", "tester", "risk")
# Hermetic/no-registry fallback ONLY (used by ``_resolve_models`` when the
# registry ``claude_models`` block is absent). It matches the LOCK-040 am-002
# fallback role (claude-fable-5 primary, claude-opus-4-8 fallback); the live
# path resolves via ``auth.resolve_model("board_reviewer")``.
BOARD_MODEL = "claude-opus-4-8"
BOARD_ROLE = "board_reviewer"

# Repo root, derived like auth.py / autoroute.py:
#   parents[0]=research parents[1]=agents parents[2]=optionsr parents[3]=src parents[4]=root
_REPO_ROOT = Path(__file__).resolve().parents[4]
# Board reports MUST land in the repo-rooted audits dir the autoroute watcher
# polls, regardless of launch cwd. A cwd-relative default silently detaches the
# reports from the watcher on any non-repo launch dir -- the same failure mode
# broker/risk.py's absolute-flag-path rule closes.
_DEFAULT_AUDITS_DIR = _REPO_ROOT / "optionsr_logs" / "audits"


def parse_board_verdict(text: str) -> str:
    """Map a reviewer's free text to PASS | CONCERNS | FAIL.

    An explicit ``VERDICT: FAIL`` outranks ``VERDICT: PASS`` (a reviewer that
    states both is treated as the stricter); absent an explicit PASS the default
    is CONCERNS (veto-only: silence never promotes). The Board can BLOCK but can
    never turn a deterministic gate FAIL into a pass (LOCK-030 D3).
    """
    upper = text.upper()
    if "VERDICT: FAIL" in upper:
        return "FAIL"
    if "VERDICT: PASS" in upper:
        return "PASS"
    return "CONCERNS"


def run_board(reviewers: Mapping[str, BoardReviewer], *, context: str) -> BoardOutcome:
    """Run the three reviewers independently and aggregate. Unanimity required.

    A reviewer that raises is treated as a FAIL verdict (a Board-agent error must
    never silently pass) so the caller can halt-on-anomaly.
    """
    verdicts: list[BoardVerdict] = []
    for role in BOARD_ROLES:
        reviewer = reviewers.get(role)
        if reviewer is None:
            # A missing reviewer is a Board-agent error, not a substantive FAIL.
            verdicts.append(
                BoardVerdict(
                    role=role, verdict="FAIL", report_uri="", rationale="no reviewer", errored=True
                )
            )
            continue
        try:
            v = reviewer.review(role=role, context=context)
            # Record with the AUTHORITATIVE loop role (never trust a reviewer's
            # self-reported role) so a buggy reviewer cannot distort unanimity.
            verdicts.append(
                BoardVerdict(
                    role=role,
                    verdict=v.verdict,
                    report_uri=v.report_uri,
                    rationale=v.rationale,
                    errored=v.errored,
                )
            )
        except LlmSpendLedgerError:
            raise
        except Exception as exc:
            verdicts.append(
                BoardVerdict(
                    role=role,
                    verdict="FAIL",
                    report_uri="",
                    rationale=f"reviewer error: {exc}",
                    errored=True,
                )
            )
    return BoardOutcome(verdicts=tuple(verdicts))


def write_auto_promotion_record(
    records_dir: Path,
    *,
    correlation_id: str,
    hypothesis: Hypothesis,
    gate: GateOutcome,
    board: BoardOutcome,
    now: datetime | None = None,
) -> Path:
    """Write the append-only, hash-logged auto-promotion record.

    The record carries the three Board verdicts + report URIs + the four-metric
    gate result + the campaign correlation_id. Its sha256 is appended to
    ``HASHLOG.txt`` (append-only, sha256sum-style) so the signed record is
    tamper-evident, mirroring the LOCK manifest discipline.
    """
    stamp = now or datetime.now(UTC)
    records_dir.mkdir(parents=True, exist_ok=True)
    path = records_dir / f"AUTO-PROMO-{correlation_id}.md"

    lines = [
        f"# AUTO-PROMO-{correlation_id}",
        "",
        f"**Written:** {stamp.isoformat()}",
        f"**Correlation id:** {correlation_id}",
        f"**Sleeve:** {hypothesis.sleeve_id}",
        f"**Hypothesis:** {hypothesis.hypothesis_id} (edge {hypothesis.edge_id})",
        "**Tier:** RESEARCH-RESTART -> current_paper (PAPER ONLY; §16 as amended by LOCK-030)",
        # PR-HYP-GEN-049: provenance so the Board record shows an edge's origin.
        # Reads hypothesis.params (campaign is not passed here); conditional so
        # every curated auto-promo record (and its HASHLOG digest) is unchanged.
        *(
            ["**Provenance:** generated (autonomous discovery — PR-HYP-GEN-049)"]
            if bool(hypothesis.params.get("generated", False))
            else []
        ),
        "",
        "## Deterministic advancement gate (binding)",
        f"- verdict: **{gate.verdict}** (advanced={gate.advanced})",
        f"- stage_b: {gate.stage_b_verdict}; disjoint-OOS delta1: {gate.delta1_verdict}",
        "- metrics: " + ", ".join(f"{k}={v:.4f}" for k, v in sorted(gate.metrics.items())),
        "",
        "## Three-reviewer Board sign-off (unanimous PASS required)",
    ]
    for v in board.verdicts:
        lines.append(f"- **{v.role}**: {v.verdict} — {v.report_uri or '(no uri)'}")
        if v.rationale:
            lines.append(f"  - {v.rationale}")
    lines += [
        "",
        f"**Unanimous PASS:** {board.unanimous_pass}",
        "",
        "Live capital is human-gated: this record authorizes `current_paper` only; "
        "`current_live` requires a future live-risk LOCK + human Opus signatures + operator merge.",
        "",
    ]
    content = "\n".join(lines)
    path.write_text(content, encoding="utf-8")

    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    hashlog = records_dir / "HASHLOG.txt"
    with hashlog.open("a", encoding="utf-8") as fh:
        fh.write(f"{digest}  AUTO-PROMO-{correlation_id}.md\n")
    return path


class ClaudeBoardReviewer:
    """Production reviewer: one Board reviewer call to Claude headless.

    Lazy-imports ``anthropic``; authenticates via ``ANTHROPIC_API_KEY`` from
    ``~/.optionsrr/.env`` (never logged). Reads the role's ``.claude/agents/*.md``
    as the system prompt. Never exercised in hermetic CI (a stub is injected).
    """

    def __init__(
        self,
        *,
        agent_prompt_dir: Path,
        audits_dir: Path | None = None,
        client: object | None = None,
        model: str | None = None,
    ) -> None:
        self._agent_prompt_dir = agent_prompt_dir
        audits = _DEFAULT_AUDITS_DIR if audits_dir is None else audits_dir
        # A relative override is anchored to the repo root (never the cwd) so
        # behaviour is launch-dir-independent; an absolute override is kept as-is.
        self._audits_dir = audits if audits.is_absolute() else _REPO_ROOT / audits
        self._model = model
        self._client = client

    def _resolve_models(self) -> tuple[str, str]:  # pragma: no cover - config path
        """(active, fallback) per the registry claude_models block + feature flag.

        An explicit ``model=`` ctor arg pins both (operator override). If the
        registry block is absent (hermetic fixtures), fall back to the legacy
        constant -- behaviour identical to pre-FABLE5 wiring.
        """
        if self._model is not None:
            return self._model, self._model
        from optionsr.agents.research.auth import ModelConfigError, active_model, resolve_model

        try:
            _, fallback = resolve_model(BOARD_ROLE)
            return active_model(BOARD_ROLE), fallback
        except ModelConfigError:
            return BOARD_MODEL, BOARD_MODEL

    def _ensure_client(self) -> object:  # pragma: no cover - network path
        if self._client is None:
            import anthropic

            from optionsr.agents.research.auth import resolve_anthropic_key

            self._client = anthropic.Anthropic(api_key=resolve_anthropic_key())
        return self._client

    def _system_prompt(self, role: str) -> str:  # pragma: no cover - io path
        prompt_file = {
            "auditor": "auditor.md",
            "tester": "tester.md",
            "risk": "risk-reviewer.md",
        }[role]
        return (self._agent_prompt_dir / prompt_file).read_text(encoding="utf-8")

    def _write_report(self, role: str, verdict: str, text: str) -> str:  # pragma: no cover - io
        """Write the reviewer's read-only report under ``optionsr_logs/audits/``."""
        self._audits_dir.mkdir(parents=True, exist_ok=True)
        path = self._audits_dir / f"BOARD-{role}-{uuid.uuid4().hex[:12]}.md"
        path.write_text(
            f"# Board review — {role}\n\n**Verdict:** {verdict}\n\n## Rationale\n\n{text}\n",
            encoding="utf-8",
        )
        return f"file://{path.resolve()}"

    def review(self, *, role: str, context: str) -> BoardVerdict:  # pragma: no cover - network
        from optionsr.agents.research.auth import messages_create_with_fallback

        client = self._ensure_client()
        active, fallback = self._resolve_models()
        resp, _used = messages_create_with_fallback(
            client,
            role=BOARD_ROLE,
            primary=active,
            fallback=fallback,
            correlation_id=f"BOARD-{role}-{uuid.uuid4().hex[:12]}",
            max_tokens=4000,
            system=self._system_prompt(role),
            messages=[{"role": "user", "content": context}],
        )
        text = "".join(getattr(b, "text", "") for b in resp.content)  # type: ignore[attr-defined]
        verdict = parse_board_verdict(text)
        report_uri = self._write_report(role, verdict, text)
        return BoardVerdict(role=role, verdict=verdict, report_uri=report_uri, rationale=text[:500])
