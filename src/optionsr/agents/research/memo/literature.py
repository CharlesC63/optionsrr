"""Literature / prior agent for the quant memo (PR-REPORT-UPGRADE-036).

One Claude (Sonnet) call grounds the edge's mechanism in published work: a prior
strength, supporting / contradicting references, the nearest published analogs,
and a one-paragraph ex-ante read. The charter rule is absolute: **never fabricate
citations**. If the model cannot name solid work -- or the call fails, or the
response will not parse -- the agent returns a WEAK prior with empty reference
lists, never an invented one.

Lazy-imports ``anthropic`` (an operator dependency, kept out of hermetic CI);
authenticates via ``ANTHROPIC_API_KEY`` from ``~/.optionsrr/.env`` (never logged).
The network path is never exercised in CI -- a stub agent / injected client is
used. The pure ``parse_literature_note`` is unit-tested directly.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from optionsr.agents.research.auth import LITERATURE_ROLE, messages_create_with_fallback
from optionsr.agents.research.spend_ledger import LlmSpendLedgerError
from optionsr.agents.research.types import Hypothesis

if TYPE_CHECKING:  # pragma: no cover - typing only (anthropic is an operator dep)
    from anthropic import Anthropic

__all__ = [
    "LITERATURE_MODEL",
    "LiteratureAgent",
    "LiteratureNote",
    "parse_literature_note",
    "weak_empty_note",
]

LITERATURE_MODEL = "claude-sonnet-4-5"
_PRIORS = ("weak", "moderate", "strong")


@dataclass(frozen=True)
class LiteratureNote:
    """Grounded literature read. Empty refs + a weak prior is the honest default."""

    prior_strength: str  # "weak" | "moderate" | "strong"
    supporting_refs: list[str] = field(default_factory=list)
    contradicting_refs: list[str] = field(default_factory=list)
    analogs: list[str] = field(default_factory=list)
    ex_ante_summary: str = ""


def weak_empty_note() -> LiteratureNote:
    """The never-fabricate fallback: weak prior, no references."""
    return LiteratureNote(
        prior_strength="weak",
        supporting_refs=[],
        contradicting_refs=[],
        analogs=[],
        ex_ante_summary="No published references located; treating the prior as weak.",
    )


def _as_str_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(x) for x in value if str(x).strip()]
    return []


def parse_literature_note(text: str) -> LiteratureNote:
    """Parse the model's JSON block into a :class:`LiteratureNote` (never raises).

    Any malformed / missing field degrades to the weak-empty default for that
    field -- a partial or unparseable response can never fabricate a citation.
    """
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return weak_empty_note()
    try:
        obj = json.loads(text[start : end + 1])
    except (json.JSONDecodeError, ValueError):
        return weak_empty_note()
    if not isinstance(obj, dict):
        return weak_empty_note()
    prior = str(obj.get("prior_strength", "weak")).strip().lower()
    if prior not in _PRIORS:
        prior = "weak"
    return LiteratureNote(
        prior_strength=prior,
        supporting_refs=_as_str_list(obj.get("supporting_refs")),
        contradicting_refs=_as_str_list(obj.get("contradicting_refs")),
        analogs=_as_str_list(obj.get("analogs")),
        ex_ante_summary=str(obj.get("ex_ante_summary", "")).strip(),
    )


class LiteratureAgent:
    """Single-call Claude agent that grounds the mechanism in published work."""

    def __init__(
        self,
        client_factory: Callable[[], Anthropic] | None = None,
        model: str = LITERATURE_MODEL,
        activity_root: Path | None = None,
        spend_ledger_path: Path | None = None,
    ) -> None:
        self._client_factory = client_factory
        self._model = model
        self._activity_root = activity_root
        self._spend_ledger_path = spend_ledger_path

    def summarize(self, hypothesis: Hypothesis) -> LiteratureNote:
        """One Claude call -> a grounded note. Any failure returns the weak default."""
        try:
            client = self._make_client()
            text = self._call(client, hypothesis)
        except LlmSpendLedgerError:
            raise
        except Exception:
            return weak_empty_note()  # never fabricate: a failed call is a weak prior
        return parse_literature_note(text)

    def _make_client(self) -> Anthropic:
        if self._client_factory is not None:
            return self._client_factory()
        return self._default_client()

    def _default_client(self) -> Anthropic:  # pragma: no cover - network/operator dep
        import anthropic

        from optionsr.agents.research.auth import resolve_anthropic_key

        return anthropic.Anthropic(api_key=resolve_anthropic_key())

    def _prompt(self, hypothesis: Hypothesis) -> str:
        return (
            "You are grounding a quant trading edge in the published literature. "
            "Below is the edge's mechanism statement.\n\n"
            f"Edge: {hypothesis.edge_id}\nSleeve: {hypothesis.sleeve_id}\n\n"
            f"Mechanism:\n{hypothesis.mechanism}\n\n"
            "Return ONLY a JSON object with these keys:\n"
            '  "prior_strength": one of "weak" | "moderate" | "strong",\n'
            '  "supporting_refs": [ "Author Year — one-line claim", ... ],\n'
            '  "contradicting_refs": [ ... ],\n'
            '  "analogs": [ nearest published edges, ... ],\n'
            '  "ex_ante_summary": "one paragraph".\n\n'
            "Ground every reference in work you can actually name. If you cannot "
            'name solid published work, return "prior_strength": "weak" with EMPTY '
            "reference lists. Never invent a citation."
        )

    def _call(self, client: Anthropic, hypothesis: Hypothesis) -> str:
        resp, _used = messages_create_with_fallback(
            client,
            role=LITERATURE_ROLE,
            primary=self._model,
            fallback=self._model,
            correlation_id=f"LIT-{hypothesis.hypothesis_id}",
            activity_root=self._activity_root,
            spend_ledger_path=self._spend_ledger_path,
            max_tokens=1500,
            messages=[{"role": "user", "content": self._prompt(hypothesis)}],
        )
        return "".join(getattr(b, "text", "") for b in resp.content)
