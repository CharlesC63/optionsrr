"""Production Hypothesis agent (PR-Autonomous-Team-Wiring, Task 1).

The quant agent draws the next edge from the EDGE_BACKLOG (the options
EDGE-DESIGN framework), **skips any cemeteried edge**, fills the full
operationalised edge spec (mechanism + trigger + confirmation + structure +
stops + sample_target, plus the machine-readable fields the engine consumes),
and returns a :class:`Hypothesis`. A proposal with no mechanism statement is
dropped (returns ``None`` -> skip), per the EDGE_RESEARCH_CHARTER rule:
"No mechanism statement -> no campaign. Indicator nostalgia is not a mechanism."

The agent has **zero trading authority** (manual Invariant 3): it proposes, the
deterministic four-metric advancement gate disposes. It is Claude-backed only for
*sharpening the mechanism statement*; the structured trigger/structure fields
come from the backlog so the engine is deterministic.

Lazy-imports ``anthropic``; authenticates via ``ANTHROPIC_API_KEY`` from
``~/.optionsrr/.env`` (never logged). The Claude call is never exercised in
hermetic CI -- a deterministic stub implements ``HypothesisAgent`` there; the
candidate-selection + param-build helpers below ARE unit-tested.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.edge_backlog import RUNNABLE, EdgeSpec, spec_for
from optionsr.agents.research.types import Hypothesis

__all__ = [
    "HYPOTHESIS_MODEL",
    "HYPOTHESIS_ROLE",
    "ClaudeHypothesisAgent",
    "next_candidate_edge",
    "spec_to_params",
]

HYPOTHESIS_MODEL = "claude-opus-4-8"
HYPOTHESIS_ROLE = "hypothesis_agent"


def next_candidate_edge(backlog: Sequence[str], cemetery_signal_ids: Sequence[str]) -> str | None:
    """First RUNNABLE, non-cemeteried backlog edge id (deterministic order).

    Skips, in backlog order: any edge under a cemetery moratorium, any unknown
    id (``spec_for`` -> ``None``), and any edge whose ``readiness`` is not
    ``RUNNABLE`` (blocked-on-data / blocked-on-engine). Returns ``None`` when
    none qualify, so the loop takes its no-hypothesis skip instead of proposing
    an edge that can only block at runtime -- a wasted Claude call.
    """
    dead = set(cemetery_signal_ids)
    for edge_id in backlog:
        if edge_id in dead:
            continue
        spec = spec_for(edge_id)
        if spec is None or spec.readiness != RUNNABLE:
            continue
        return edge_id
    return None


def spec_to_params(spec: EdgeSpec) -> dict[str, object]:
    """Flatten an :class:`EdgeSpec` into the ``Hypothesis.params`` the engine reads."""
    params: dict[str, object] = {
        "edge_id": spec.edge_id,
        "family": spec.family,
        "readiness": spec.readiness,
        "dataset": spec.dataset,
        "trigger_column": spec.trigger_column,
        "trigger_op": spec.trigger_op,
        "trigger_threshold": spec.trigger_threshold,
        "trigger": f"{spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
        f"{spec.trigger_display}",
        "structure": spec.structure,
        "confirmation": spec.confirmation,
        "stops": spec.stops,
        "sample_target": spec.sample_target,
        "universe": list(spec.universe),
    }
    # PR-GATE-GRID-045: the prereg document is written from these params
    # verbatim (loop._write_prereg), so a grid spec MUST carry its grid here --
    # else the committed pre-registration omits the family it registered.
    # Conditional, so bare-threshold params stay byte-identical.
    if spec.trigger_threshold_grid is not None:
        params["trigger_threshold_grid"] = [float(t) for t in spec.trigger_threshold_grid]
    return params


class ClaudeHypothesisAgent:
    """Drafts a hypothesis (with a required, sharpened mechanism) from the backlog."""

    def __init__(
        self,
        *,
        backlog_path: Path | None = None,
        charter_path: Path | None = None,
        client: object | None = None,
        model: str | None = None,
    ) -> None:
        self._backlog_path = backlog_path
        self._charter_path = charter_path
        self._model = model
        self._client = client

    def _resolve_models(self) -> tuple[str, str]:  # pragma: no cover - config path
        """(active, fallback) per the registry claude_models block + feature flag.

        An explicit ``model=`` ctor arg pins both (operator override). If the
        registry block is absent (e.g. hermetic fixtures), fall back to the
        legacy constant -- behaviour identical to pre-FABLE5 wiring.
        """
        if self._model is not None:
            return self._model, self._model
        from optionsr.agents.research.auth import ModelConfigError, active_model, resolve_model

        try:
            _, fallback = resolve_model(HYPOTHESIS_ROLE)
            return active_model(HYPOTHESIS_ROLE), fallback
        except ModelConfigError:
            return HYPOTHESIS_MODEL, HYPOTHESIS_MODEL

    def _ensure_client(self) -> object:  # pragma: no cover - network path
        if self._client is None:
            import anthropic

            from optionsr.agents.research.auth import resolve_anthropic_key

            self._client = anthropic.Anthropic(api_key=resolve_anthropic_key())
        return self._client

    def _sharpen_mechanism(self, spec: EdgeSpec, context: str) -> str | None:  # pragma: no cover
        """Ask Claude to sharpen the mechanism; ``None`` if it cannot state one."""
        from optionsr.agents.research.auth import messages_create_with_fallback

        client = self._ensure_client()
        prompt = (
            f"Edge: {spec.title} ({spec.edge_id}).\n"
            f"Seed mechanism: {spec.mechanism}\n"
            f"Trigger: {spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
            f"{spec.trigger_display}; structure: {spec.structure}.\n\n"
            "Per the charter, OPEN with a MECHANISM statement: (1) the economic "
            "mechanism, (2) WHO is on the losing side and why they transact anyway, "
            "(3) why it persists rather than being arbitraged away, (4) the "
            "falsifiable prediction. If you cannot state a real mechanism, reply "
            f"exactly 'NO MECHANISM'.\n\nContext:\n{context[:8000]}"
        )
        active, fallback = self._resolve_models()
        resp, _used = messages_create_with_fallback(
            client,
            role=HYPOTHESIS_ROLE,
            primary=active,
            fallback=fallback,
            correlation_id=f"HYP-{uuid.uuid4().hex[:12]}",
            max_tokens=1200,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(getattr(b, "text", "") for b in resp.content)  # type: ignore[attr-defined]
        if "NO MECHANISM" in text.upper() or not text.strip():
            return None
        return text.strip()

    def _context(self) -> str:  # pragma: no cover - io path
        parts: list[str] = []
        for p in (self._backlog_path, self._charter_path):
            if p is not None and Path(p).is_file():
                parts.append(Path(p).read_text(encoding="utf-8"))
        return "\n\n---\n\n".join(parts)

    def propose(
        self,
        *,
        backlog: Sequence[str],
        cemetery_signal_ids: Sequence[str],
    ) -> Hypothesis | None:  # pragma: no cover - network path
        edge_id = next_candidate_edge(backlog, cemetery_signal_ids)
        if edge_id is None:
            return None  # every backlog edge is under a moratorium
        spec = spec_for(edge_id)
        if spec is None:
            return None  # unknown edge id -> skip rather than guess a structure
        mechanism = self._sharpen_mechanism(spec, self._context())
        if not mechanism:
            return None  # no mechanism -> no campaign (charter rule)
        try:
            return Hypothesis(
                hypothesis_id=f"H-{uuid.uuid4().hex[:8]}",
                sleeve_id=edge_id,
                edge_id=edge_id,
                mechanism=mechanism,
                as_of=datetime.now(UTC),
                params=spec_to_params(spec),
            )
        except ValueError:
            return None
