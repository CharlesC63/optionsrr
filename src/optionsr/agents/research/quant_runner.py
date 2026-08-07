"""The Quant Runner — spawns N ephemeral quants per cycle (QuantArmyCharter §5).

Replaces the legacy single-Hypothesis-Agent M3 call-site as the generative
path (LOCK-048 D1, staged): each cycle the deterministic runner spawns N=3
fresh ephemeral quants (§5.1), round-robins them over the ACTIVE books
(H1/H2/H3 — H0 is data-blocked), loads each with the SHARED + book charter,
cemetery/retest snapshots, and the six-tool harness, and runs the LLM
research arcs in parallel under a hard concurrency cap (§5.2, cap 3) with
zero cross-talk. Identity is the spawn stamp (§3.4): timestamp + charter
hashes + harness version + scratchpad URI + models — the quant itself
persists nothing across cycles (§5.4).

The DETERMINISTIC pipeline stays exactly the LOCK-030 loop: every accepted
memo becomes a prebuilt hypothesis fed through ``loop.run_cycle`` (prereg ->
campaign -> gate -> board -> memo/report -> promote), one at a time, so every
governance invariant (kill file, promotion cap, cemetery re-check, trial
manifest) applies unchanged per quant. Parallel LLM research, serialized
adjudication — quants never share in-flight state; the serialized stage only
touches shared files (cemetery, manifests) single-writer.

Rails: the LLM spend is capped by :class:`LlmBudget` (R4 — calls + tokens per
cycle, HALT on ceiling); every model call routes through
``auth.messages_create_with_fallback`` (LOCK-040 am-002 Fable-5-primary
discipline + cost logging); transcripts/tool logs are redacted (R7).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import threading
import uuid
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from optionsr.agents.research.auth import AnthropicCreditExhaustedError, try_estimate_cost_usd
from optionsr.agents.research.quant_tools import (
    HARNESS_VERSION,
    QuantToolHarness,
    ToolBudgetExceededError,
    memo_submit_contract_text,
)
from optionsr.agents.research.spend_ledger import LlmSpendLedger, resolve_spend_ledger_path
from optionsr.agents.research.types import Hypothesis
from optionsr.lib.redaction import redact

__all__ = [
    "ACTIVE_BOOKS",
    "LlmBudget",
    "LlmBudgetExceededError",
    "PrebuiltHypothesisAgent",
    "QuantRunner",
    "QuantSpawn",
    "SpawnStamp",
]

logger = logging.getLogger("optionsr.agents.research.quant_runner")

#: Books the army round-robins today (Charter §5.1; H0 is data-blocked).
ACTIVE_BOOKS: tuple[str, ...] = ("H1", "H2", "H3")

_BOOK_CHARTERS: dict[str, str] = {
    "H0": "EDGE_CHARTER_H0_0DTE.md",
    "H1": "EDGE_CHARTER_H1_2_4day.md",
    "H2": "EDGE_CHARTER_H2_weekly.md",
    "H3": "EDGE_CHARTER_H3_position.md",
}

_MAX_TURNS = 16  # conversation turns per quant (each turn may carry tool calls)


class LlmBudgetExceededError(RuntimeError):
    """The cycle's Anthropic call/token ceiling was hit — HALT (rail R4)."""


@dataclass
class LlmBudget:
    """Hard per-cycle ceiling on Anthropic calls + tokens, shared by all quants."""

    max_calls: int = 120
    max_tokens: int = 1_500_000  # input+output, all quants combined
    calls: int = 0
    tokens: int = 0
    cost_usd_estimate: float = 0.0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def charge(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        cost_usd_estimate: float = 0.0,
    ) -> None:
        # Cache reads bill at ~10% of fresh input; count them at that weight so
        # the ceiling tracks spend, not raw bytes.
        with self._lock:
            self.calls += 1
            self.tokens += int(input_tokens) + int(output_tokens) + int(cache_read_tokens) // 10
            self.cost_usd_estimate += float(cost_usd_estimate)
            if self.calls > self.max_calls or self.tokens > self.max_tokens:
                raise LlmBudgetExceededError(
                    f"LLM ceiling hit: calls {self.calls}/{self.max_calls}, tokens "
                    f"{self.tokens}/{self.max_tokens} — cycle HALTED (R4)"
                )

    def snapshot(self) -> dict[str, int | float]:
        with self._lock:
            return {
                "calls": self.calls,
                "max_calls": self.max_calls,
                "tokens": self.tokens,
                "max_tokens": self.max_tokens,
                "cost_usd_estimate": round(self.cost_usd_estimate, 6),
            }


@dataclass(frozen=True)
class SpawnStamp:
    """The identity contract (Charter §3.4): deterministic context provenance."""

    quant_id: str
    book: str
    spawned_at: str
    charter_sha256: dict[str, str]
    harness_version: str
    scratchpad_uri: str
    model_primary: str
    model_fallback: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "quant_id": self.quant_id,
            "book": self.book,
            "spawned_at": self.spawned_at,
            "charter_sha256": dict(self.charter_sha256),
            "harness_version": self.harness_version,
            "scratchpad_uri": self.scratchpad_uri,
            "model_primary": self.model_primary,
            "model_fallback": self.model_fallback,
        }


@dataclass
class QuantSpawn:
    """One quant's cycle output: the stamp + the memo-admitted hypothesis (or None)."""

    stamp: SpawnStamp
    hypothesis: Hypothesis | None
    halt_reason: str = ""
    tool_calls: int = 0


class PrebuiltHypothesisAgent:
    """HypothesisAgent-protocol adapter for a memo-admitted hypothesis.

    Feeding an army hypothesis through ``loop.run_cycle`` keeps EVERY
    governance invariant (incl. the loop's own cemetery/retest re-check —
    defense in depth on top of memo.submit's dedup gate).
    """

    def __init__(self, hypothesis: Hypothesis) -> None:
        self._hypothesis: Hypothesis | None = hypothesis

    def propose(
        self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        hyp, self._hypothesis = self._hypothesis, None
        return hyp


def _extract_text(resp: Any) -> str:
    return "".join(getattr(b, "text", "") for b in resp.content)


class QuantRunner:
    """Deterministic spawner (guild-built); the quants themselves are the LLM."""

    def __init__(
        self,
        *,
        charters_dir: Path,
        harness_factory: Callable[[str, Path], QuantToolHarness],
        client: Any | None = None,
        model: str | None = None,
        n: int = 3,
        books: Sequence[str] = ACTIVE_BOOKS,
        llm_budget: LlmBudget | None = None,
        scratchpad_root: Path,
        max_turns: int = _MAX_TURNS,
        now_fn: Callable[[], dt.datetime] | None = None,
        messages_create_fn: Callable[..., tuple[Any, str]] | None = None,
    ) -> None:
        self._charters_dir = charters_dir
        self._harness_factory = harness_factory
        self._client = client
        self._model_override = model
        self._n = n
        self._books = tuple(books)
        self._budget = llm_budget or LlmBudget()
        self._scratchpad_root = scratchpad_root
        self._max_turns = max_turns
        self._now_fn = now_fn or (lambda: dt.datetime.now(dt.UTC))
        self._messages_create_fn = messages_create_fn
        # First credit-death seen this cycle (any quant); spawn_cycle re-raises
        # it ONCE after the pool drains, instead of N parallel stack traces.
        self._credit_exhausted: AnthropicCreditExhaustedError | None = None

    # -- plumbing ------------------------------------------------------------

    def _resolve_models(self) -> tuple[str, str]:
        if self._model_override:
            return self._model_override, self._model_override
        from optionsr.agents.research.auth import ModelConfigError, active_model, resolve_model
        from optionsr.agents.research.hypothesis import HYPOTHESIS_MODEL, HYPOTHESIS_ROLE

        try:
            _, fallback = resolve_model(HYPOTHESIS_ROLE)
            return active_model(HYPOTHESIS_ROLE), fallback
        except ModelConfigError:
            return HYPOTHESIS_MODEL, HYPOTHESIS_MODEL

    def _ensure_client(self) -> Any:  # pragma: no cover - network
        if self._client is None:
            import anthropic

            from optionsr.agents.research.auth import resolve_anthropic_key

            self._client = anthropic.Anthropic(api_key=resolve_anthropic_key())
        return self._client

    def _charter_text(self, book: str) -> tuple[str, dict[str, str]]:
        shared = (self._charters_dir / "EDGE_CHARTER_SHARED.md").read_text(encoding="utf-8")
        book_file = self._charters_dir / _BOOK_CHARTERS[book]
        book_text = book_file.read_text(encoding="utf-8")
        hashes = {
            "EDGE_CHARTER_SHARED.md": hashlib.sha256(shared.encode()).hexdigest(),
            _BOOK_CHARTERS[book]: hashlib.sha256(book_text.encode()).hexdigest(),
        }
        return f"{shared}\n\n---\n\n{book_text}", hashes

    def _system_prompt(self, charter: str, book: str) -> str:
        return (
            "You are an ephemeral quantitative researcher (a 'quant') at an "
            "autonomous options research fund. You exist for exactly one research "
            f"cycle, assigned to book {book}. Your charter follows; it is binding.\n\n"
            f"{charter}\n\n"
            "--- OPERATING INSTRUCTIONS ---\n"
            "Research one NEW mechanism-first edge hypothesis using ONLY the six "
            "tools provided. Work efficiently: explore the lake (query_lake with "
            "symbols=[] lists queryable columns; then query real symbols and use "
            "compute on the returned handle), you MUST consult cemetery_search and "
            "retest_queue_check before submitting, and finish by calling memo_submit "
            "with your pre-registered proposal (a bounded trigger_threshold_grid, a "
            "structure that has a wired engine, and the 4-part mechanism). If "
            "memo_submit rejects, read the reasons and either fix the proposal or, "
            "if no honest mechanism exists, reply with the exact text NO MECHANISM. "
            "Never fabricate data you did not query. Budget discipline: every tool "
            "call and every turn spends a hard-capped budget — aim to submit within "
            "~8 tool calls; when memo_submit rejects, fix ONLY the cited reasons.\n\n"
            # F3a (FIFTY_DOLLAR_POSTMORTEM FIX 1): the submission contract
            # stated ONCE, up front, derived from the validator's own constants
            # (drift-pinned by test_quant_army) — on 2026-08-06, 41.4% of all
            # spend was quants re-learning these rules by paid rejection.
            "--- MEMO_SUBMIT CONTRACT (deterministic validator — exact, not advisory) ---\n"
            f"{memo_submit_contract_text()}"
        )

    # -- one quant's arc -------------------------------------------------------

    def _run_quant(self, index: int, book: str, cycle_ts: str) -> QuantSpawn:
        quant_id = f"quant-{cycle_ts}-{book.lower()}-{index}"
        scratchpad = self._scratchpad_root / quant_id
        scratchpad.mkdir(parents=True, exist_ok=True)
        charter, charter_hashes = self._charter_text(book)
        primary, fallback = self._resolve_models()
        stamp = SpawnStamp(
            quant_id=quant_id,
            book=book,
            spawned_at=self._now_fn().isoformat(),
            charter_sha256=charter_hashes,
            harness_version=HARNESS_VERSION,
            scratchpad_uri=str(scratchpad),
            model_primary=primary,
            model_fallback=fallback,
        )
        (scratchpad / "spawn_stamp.json").write_text(json.dumps(stamp.as_dict(), indent=2))

        harness = self._harness_factory(book, scratchpad)
        create = self._messages_create_fn
        create_appends_spend = False
        if create is None:  # pragma: no cover - network default
            from optionsr.agents.research.auth import messages_create_with_fallback

            client = self._ensure_client()
            create_appends_spend = True

            def create(**kwargs: Any) -> tuple[Any, str]:
                return messages_create_with_fallback(
                    client,
                    role="hypothesis_agent",
                    primary=primary,
                    fallback=fallback,
                    correlation_id=quant_id,
                    **kwargs,
                )

        messages: list[dict[str, Any]] = [
            {
                "role": "user",
                "content": "Begin your research cycle. Submit exactly one memo.",
            }
        ]
        halt = ""
        try:
            for _turn in range(self._max_turns):
                # Prompt caching (D-1 halt lesson, 2026-07-10): the charter-bearing
                # system prompt + tool defs are identical every turn — cache them
                # so each turn bills only the conversation delta.
                tools = harness.anthropic_tools()
                tools[-1]["cache_control"] = {"type": "ephemeral"}
                resp, used_model = create(
                    system=[
                        {
                            "type": "text",
                            "text": self._system_prompt(charter, book),
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    messages=messages,
                    tools=tools,
                    max_tokens=3000,
                )
                usage = getattr(resp, "usage", None)
                input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
                output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
                cache_read_tokens = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
                cost, pricing_known, pricing_error = try_estimate_cost_usd(
                    used_model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cached_input_tokens=cache_read_tokens,
                )
                if not create_appends_spend:
                    LlmSpendLedger(resolve_spend_ledger_path()).append_turn(
                        role="quant_army",
                        model=used_model,
                        correlation_id=quant_id,
                        usage_input=input_tokens,
                        usage_output=output_tokens,
                        usage_cached_input=cache_read_tokens,
                        cost_usd_estimate=cost,
                        pricing_known=pricing_known,
                        pricing_error=pricing_error,
                    )
                self._budget.charge(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_read_tokens=cache_read_tokens,
                    cost_usd_estimate=cost,
                )
                tool_uses = [b for b in resp.content if getattr(b, "type", "") == "tool_use"]
                if not tool_uses:
                    text = _extract_text(resp)
                    if "NO MECHANISM" in text:
                        halt = "no_mechanism"
                        break
                    # Nudge exactly once toward the submission contract.
                    messages.append({"role": "assistant", "content": resp.content})
                    messages.append(
                        {
                            "role": "user",
                            "content": ("You must either call memo_submit or reply NO MECHANISM."),
                        }
                    )
                    continue
                messages.append({"role": "assistant", "content": resp.content})
                results = []
                for block in tool_uses:
                    payload = harness.execute(block.name, dict(block.input))
                    results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": redact(payload),
                        }
                    )
                messages.append({"role": "user", "content": results})
                if harness.accepted_hypothesis is not None:
                    break
            else:
                halt = "max_turns"
        except (LlmBudgetExceededError, ToolBudgetExceededError) as exc:
            halt = f"budget: {exc}"
            logger.error("quant %s halted: %s", quant_id, redact(str(exc)))
        except AnthropicCreditExhaustedError as exc:
            # Vendor billing death is cycle-fatal but must not surface as one
            # stack trace per parallel quant: record the halt here and let
            # spawn_cycle re-raise ONE coherent signal after the pool drains.
            halt = f"credit_exhausted: {exc}"
            self._credit_exhausted = exc
            logger.error("quant %s halted: %s", quant_id, redact(str(exc)))

        hyp = harness.accepted_hypothesis
        if hyp is None and not halt:
            halt = "no_submission"
        logger.info(
            "quant %s done: hypothesis=%s halt=%r tool_calls=%d budget=%s",
            quant_id,
            getattr(hyp, "hypothesis_id", None),
            halt,
            harness._budget.calls,
            self._budget.snapshot(),
        )
        return QuantSpawn(
            stamp=stamp, hypothesis=hyp, halt_reason=halt, tool_calls=harness._budget.calls
        )

    # -- the cycle -------------------------------------------------------------

    def spawn_cycle(self) -> list[QuantSpawn]:
        """Spawn N quants (book round-robin), research in parallel (cap = N<=3)."""
        cycle_ts = self._now_fn().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
        assignments = [(i, self._books[i % len(self._books)]) for i in range(self._n)]
        cap = min(self._n, 3)  # Charter §5.2 hard concurrency cap
        self._credit_exhausted = None
        with ThreadPoolExecutor(max_workers=cap) as pool:
            spawns = list(pool.map(lambda ib: self._run_quant(ib[0], ib[1], cycle_ts), assignments))
        if self._credit_exhausted is not None:
            # One coherent signal to the cycle layer (its handler writes the
            # CREDIT_HALT marker), not one traceback per parallel quant.
            raise self._credit_exhausted
        return spawns


def summarize_spawns(spawns: Sequence[QuantSpawn]) -> Mapping[str, Any]:
    """Small JSON-able cycle summary for logs/reports."""
    return {
        "n": len(spawns),
        "admitted": [s.hypothesis.hypothesis_id for s in spawns if s.hypothesis],
        "halts": {s.stamp.quant_id: s.halt_reason for s in spawns if s.halt_reason},
        "books": [s.stamp.book for s in spawns],
    }
