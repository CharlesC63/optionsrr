"""Production Hypothesis agent (LOCK-030 Task 1).

Picks the next hypothesis from the EDGE_RESEARCH_CHARTER backlog via Claude. A
proposal with no mechanism statement is dropped (returns ``None`` -> skip), per
the charter rule "No mechanism statement -> no campaign. Indicator nostalgia is
not a mechanism." The agent has zero trading authority (manual Invariant 3): it
proposes, the deterministic gate disposes.

Lazy-imports ``anthropic``; authenticates via ``ANTHROPIC_API_KEY`` from
``~/.optionsrr/.env`` (never logged). Never exercised in hermetic CI -- a
deterministic stub implements ``HypothesisAgent`` there.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.types import Hypothesis

__all__ = ["HYPOTHESIS_MODEL", "ClaudeHypothesisAgent"]

HYPOTHESIS_MODEL = "claude-opus-4-8"


class ClaudeHypothesisAgent:
    """Drafts a hypothesis (with a required mechanism) from the charter backlog."""

    def __init__(
        self,
        *,
        charter_path: Path,
        client: object | None = None,
        model: str = HYPOTHESIS_MODEL,
    ) -> None:
        self._charter_path = charter_path
        self._model = model
        self._client = client

    def _ensure_client(self) -> object:  # pragma: no cover - network path
        if self._client is None:
            import anthropic

            from optionsr.agents.research.auth import resolve_anthropic_key

            self._client = anthropic.Anthropic(api_key=resolve_anthropic_key())
        return self._client

    def propose(
        self,
        *,
        backlog: Sequence[str],
        cemetery_signal_ids: Sequence[str],
    ) -> Hypothesis | None:  # pragma: no cover - network path
        client = self._ensure_client()
        charter = self._charter_path.read_text(encoding="utf-8")
        dead = ", ".join(cemetery_signal_ids) or "(none)"
        prompt = (
            f"From this charter backlog, pick the next testable edge NOT in the cemetery "
            f"({dead}). Open with a MECHANISM statement (economic mechanism, who is on the "
            f"losing side and why, why it persists, the falsifiable prediction). If you "
            f"cannot state a real mechanism, reply exactly 'NO MECHANISM'.\n\nBacklog: "
            f"{list(backlog)}\n\nCharter:\n{charter[:8000]}"
        )
        resp = client.messages.create(  # type: ignore[attr-defined]
            model=self._model,
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(getattr(b, "text", "") for b in resp.content)  # type: ignore[attr-defined]
        if "NO MECHANISM" in text.upper() or not text.strip():
            return None
        # The agent must return a parseable edge id; absent a real mechanism the
        # Hypothesis constructor itself raises, so we guard here.
        edge_id = next((e for e in backlog if e in text), backlog[0] if backlog else "unknown")
        try:
            return Hypothesis(
                hypothesis_id=f"H-{uuid.uuid4().hex[:8]}",
                sleeve_id=edge_id,
                edge_id=edge_id,
                mechanism=text.strip(),
                as_of=datetime.now(UTC),
            )
        except ValueError:
            return None
