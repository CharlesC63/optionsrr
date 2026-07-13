"""The six-tool harness — a quant's ONLY I/O surface (QuantArmyCharter §3.1).

Tools: ``query_lake`` · ``compute`` · ``cite`` · ``cemetery.search`` ·
``retest_queue.check`` · ``memo.submit`` — and no others. The allowlist is
TECHNICALLY enforced (rail from the 2026-07-10 red-team): :meth:`execute`
refuses any unlisted tool name, the harness performs no network I/O beyond
the injected lake seams, and every call is appended to a redacted JSONL log
(args + result sha256) in the quant's scratchpad, satisfying the charter's
"every call logged with arguments + result hash".

``memo.submit`` is the only path from a quant to the gate. It is a GATE, not
a suggestion: a submission is HARD-REJECTED unless the quant consulted
``cemetery.search`` AND ``retest_queue.check`` first, and any collision with
a buried/parked id must be explicitly acknowledged in ``cemetery_ack`` with a
material difference. Accepted payloads run the SAME admission pipeline as the
PR-HYP-GEN-049 generative path (``parse_generated_proposal`` ->
``validate_generated_proposal`` -> registry/backlog append -> ``Hypothesis``),
so a tool-armed quant cannot admit anything the legacy path would reject.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import threading
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from optionsr.lib.redaction import redact

__all__ = [
    "QuantToolHarness",
    "ToolBudget",
    "ToolBudgetExceededError",
    "ToolRefusedError",
    "TOOL_NAMES",
    "HARNESS_VERSION",
]

logger = logging.getLogger("optionsr.agents.research.quant_tools")

HARNESS_VERSION = "1.0.0"  # part of the spawn stamp (Charter §3.4)

TOOL_NAMES: tuple[str, ...] = (
    "query_lake",
    "compute",
    "cite",
    "cemetery_search",  # dotted names are not valid Anthropic tool names;
    "retest_queue_check",  # the charter's cemetery.search / retest_queue.check
    "memo_submit",  # and memo.submit map 1:1 onto these underscore forms.
)

# Result-size discipline: tool results feed an LLM context, so frames are
# summarised (schema + stats + bounded sample) and full data stays server-side
# behind `compute` handles.
_MAX_SYMBOLS_PER_QUERY = 25
_MAX_SAMPLE_ROWS = 24


class ToolRefusedError(RuntimeError):
    """A tool outside the six-tool contract was invoked (allowlist breach)."""


class ToolBudgetExceededError(RuntimeError):
    """The per-quant tool-call ceiling was hit (rail R4)."""


@dataclass
class ToolBudget:
    """Hard per-quant ceiling on tool calls (LLM token budget lives in the runner)."""

    max_calls: int = 48
    calls: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def charge(self) -> None:
        with self._lock:
            self.calls += 1
            if self.calls > self.max_calls:
                raise ToolBudgetExceededError(
                    f"tool-call ceiling hit ({self.calls}/{self.max_calls}) — quant halted (R4)"
                )


def _sha256(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def _jsonable(obj: object) -> Any:
    """Return a JSON-compatible copy of ``obj`` using the harness' default coercion."""
    return json.loads(json.dumps(obj, default=str))


def _inventory_result(inv: object) -> dict[str, Any]:
    """Serialize the runnable inventory for ``query_lake(symbols=[])``.

    The production inventory is a :class:`generated_hypothesis.Inventory`, but
    tests and older harness seams may pass a plain mapping or row list.  The old
    implementation sent ``repr(Inventory)[:150]`` through ``json.dumps``' default
    hook, so quants saw a truncated dataclass repr instead of the dataset/column
    table they were instructed to inspect.  Prefer the first-class ``as_dict``
    contract, keep the full column table, and add counts/dataset summaries so a
    model can orient itself without parsing a repr.
    """
    as_dict = getattr(inv, "as_dict", None)
    if callable(as_dict):
        payload = _jsonable(as_dict())
    elif isinstance(inv, Mapping):
        payload = _jsonable(inv)
    else:
        payload = _jsonable(getattr(inv, "rows", inv))

    if isinstance(payload, dict) and isinstance(payload.get("columns"), list):
        columns = payload["columns"]
        datasets: dict[str, int] = {}
        for row in columns:
            if isinstance(row, dict):
                dataset = str(row.get("dataset", ""))
                if dataset:
                    datasets[dataset] = datasets.get(dataset, 0) + 1
        chain = payload.get("chain_universe", [])
        chain_count = len(chain) if isinstance(chain, list) else 0
        return {
            "inventory": payload,
            "column_count": len(columns),
            "datasets": dict(sorted(datasets.items())),
            "chain_universe_count": chain_count,
        }
    return {"inventory": payload}


class QuantToolHarness:
    """One quant's tool surface. Construct fresh per spawn (ephemeral)."""

    def __init__(
        self,
        *,
        scratchpad: Path,
        book: str,
        cemetery_path: Path,
        retest_queue_path: Path | None,
        cemetery_lifts_path: Path | None = None,
        coverage_registry_path: Path | None = None,
        discovery_window: tuple[dt.date, dt.date],
        oos_window: tuple[dt.date, dt.date],
        inventory_fn: Callable[[], Any],
        backlog: Sequence[str] = (),
        generated_registry_path: Path | None = None,
        backlog_append_path: Path | None = None,
        bars_loader: Callable[..., Any] | None = None,
        budget: ToolBudget | None = None,
        now_fn: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self._scratchpad = scratchpad
        self._book = book
        self._cemetery_path = cemetery_path
        self._retest_queue_path = retest_queue_path
        self._cemetery_lifts_path = cemetery_lifts_path
        self._coverage_registry_path = coverage_registry_path
        self._discovery_window = discovery_window
        self._oos_window = oos_window
        self._inventory_fn = inventory_fn
        self._inventory_cache: Any | None = None
        self._backlog = list(backlog)
        self._generated_registry_path = generated_registry_path
        self._backlog_append_path = backlog_append_path
        self._bars_loader = bars_loader
        self._budget = budget or ToolBudget()
        self._now_fn = now_fn or (lambda: dt.datetime.now(dt.UTC))

        self._frames: dict[str, Any] = {}  # compute handles (server-side data)
        self._consulted_cemetery = False
        self._consulted_retest = False
        self._seen_collision_ids: set[str] = set()
        self.accepted_hypothesis: Any | None = None
        self.submit_rejections: list[dict[str, Any]] = []

        scratchpad.mkdir(parents=True, exist_ok=True)
        self._log_path = scratchpad / "tool_log.jsonl"

    # -- Anthropic tool schemas ------------------------------------------------

    def anthropic_tools(self) -> list[dict[str, Any]]:
        """Tool definitions for the messages API — exactly the six, no others."""
        return [
            {
                "name": "query_lake",
                "description": (
                    "Read the research lake (Massive adjusted daily bars). Returns a "
                    "handle plus schema, per-symbol stats and a bounded sample; use "
                    "`compute` with the handle for real analysis. Pass symbols=[] to "
                    "list the queryable inventory columns instead. Max "
                    f"{_MAX_SYMBOLS_PER_QUERY} symbols per call."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "symbols": {"type": "array", "items": {"type": "string"}},
                        "start": {"type": "string", "description": "YYYY-MM-DD"},
                        "end": {"type": "string", "description": "YYYY-MM-DD"},
                        "fields": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["symbols"],
                },
            },
            {
                "name": "compute",
                "description": (
                    "Safe numeric ops on a query_lake handle. "
                    "ops: describe | corr | mean | std | quantile | head | value_counts."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "op": {"type": "string"},
                        "handle": {"type": "string"},
                        "columns": {"type": "array", "items": {"type": "string"}},
                        "q": {"type": "number"},
                        "n": {"type": "integer"},
                    },
                    "required": ["op", "handle"],
                },
            },
            {
                "name": "cite",
                "description": "Search the vetted literature corpus for prior work.",
                "input_schema": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
            {
                "name": "cemetery_search",
                "description": (
                    "MANDATORY before memo_submit: search dead hypotheses "
                    "(data/cemetery.parquet). Returns moratorium-active ids and "
                    "burial rows matching your sketch."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {"hypothesis_sketch": {"type": "string"}},
                    "required": ["hypothesis_sketch"],
                },
            },
            {
                "name": "retest_queue_check",
                "description": (
                    "MANDATORY before memo_submit: check the FAIL-PROVISIONAL retest "
                    "queue for parked edges matching your sketch."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {"hypothesis_sketch": {"type": "string"}},
                    "required": ["hypothesis_sketch"],
                },
            },
            {
                "name": "memo_submit",
                "description": (
                    "The ONLY path from you to the gate. Submit the pre-registered "
                    "hypothesis memo as a generated-edge proposal. Rejected unless "
                    "cemetery_search AND retest_queue_check were consulted; any "
                    "collision they surfaced must be named in cemetery_ack with a "
                    "material difference stated in the mechanism."
                ),
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "edge_id": {"type": "string"},
                        "title": {"type": "string"},
                        "family": {"type": "string"},
                        "mechanism": {
                            "type": "string",
                            "description": (
                                "4-part: economic mechanism; WHO loses and why they "
                                "transact anyway; why it persists; falsifiable prediction."
                            ),
                        },
                        "dataset": {"type": "string"},
                        "trigger_column": {"type": "string"},
                        "trigger_op": {"type": "string"},
                        "trigger_threshold_grid": {
                            "type": "array",
                            "items": {"type": "number"},
                        },
                        "structure": {"type": "string"},
                        "universe": {"type": "array", "items": {"type": "string"}},
                        "sample_target": {"type": "integer"},
                        "expected_events_per_year": {
                            "type": "array",
                            "items": {"type": "number"},
                        },
                        "confirmation": {"type": "string"},
                        "stops": {"type": "string"},
                        "long_delta": {"type": "number"},
                        "short_delta": {"type": "number"},
                        "target_dte": {"type": "integer"},
                        "target_dte_low": {"type": "integer"},
                        "target_dte_high": {"type": "integer"},
                        "cemetery_ack": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": [
                        "edge_id",
                        "title",
                        "family",
                        "mechanism",
                        "dataset",
                        "trigger_column",
                        "trigger_op",
                        "trigger_threshold_grid",
                        "structure",
                        "universe",
                        "sample_target",
                        "expected_events_per_year",
                    ],
                },
            },
        ]

    # -- dispatch ---------------------------------------------------------------

    def execute(self, name: str, args: dict[str, Any]) -> str:
        """Run one tool call. Refuses anything outside the six-tool contract."""
        if name not in TOOL_NAMES:
            self._log_call(name, args, result={"error": "tool_refused"}, ok=False)
            raise ToolRefusedError(
                f"tool {name!r} is outside the six-tool contract (Charter §3.1) — refused"
            )
        self._budget.charge()
        handler = {
            "query_lake": self._query_lake,
            "compute": self._compute,
            "cite": self._cite,
            "cemetery_search": self._cemetery_search,
            "retest_queue_check": self._retest_queue_check,
            "memo_submit": self._memo_submit,
        }[name]
        try:
            result = handler(args)
            ok = True
        except (ToolBudgetExceededError, ToolRefusedError):
            raise
        except Exception as exc:
            result = {"error": redact(f"{type(exc).__name__}: {exc}")[:500]}
            ok = False
        self._log_call(name, args, result=result, ok=ok)
        return json.dumps(result, default=str)

    def _log_call(self, name: str, args: dict[str, Any], *, result: object, ok: bool) -> None:
        entry = {
            "ts": self._now_fn().isoformat(),
            "tool": name,
            "args_sha256": _sha256(args),
            "args_preview": redact(json.dumps(args, default=str))[:400],
            "result_sha256": _sha256(result),
            "result_preview": redact(json.dumps(result, default=str))[:300],
            "ok": ok,
        }
        with self._log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")

    # -- the six tools ------------------------------------------------------

    def _inventory(self) -> Any:
        if self._inventory_cache is None:
            self._inventory_cache = self._inventory_fn()
        return self._inventory_cache

    def _query_lake(self, args: dict[str, Any]) -> dict[str, Any]:
        symbols = [str(s).upper() for s in args.get("symbols", [])]
        if not symbols:
            inv = self._inventory()
            return _inventory_result(inv)
        if len(symbols) > _MAX_SYMBOLS_PER_QUERY:
            return {"error": f"max {_MAX_SYMBOLS_PER_QUERY} symbols per call"}
        start = dt.date.fromisoformat(args["start"])
        end = dt.date.fromisoformat(args["end"])
        loader = self._bars_loader
        if loader is None:  # pragma: no cover - production lazy default
            from optionsr.data.massive_bars_lake import load_adjusted_bars

            loader = load_adjusted_bars
        panel = loader(symbols, start=start, end=end)
        if panel is None or len(panel) == 0:
            return {"rows": 0, "note": "no bars for that window (survivorship-honest lake)"}
        frame = panel.reset_index()
        fields = args.get("fields") or [c for c in frame.columns if c not in ("trade_date",)]
        keep = [c for c in ["trade_date", "ticker", *fields] if c in frame.columns]
        frame = frame[list(dict.fromkeys(keep))]
        handle = f"q{len(self._frames) + 1}"
        self._frames[handle] = frame
        stats = (
            frame.groupby("ticker")["close"].agg(["count", "min", "max"]).to_dict("index")
            if "close" in frame.columns
            else {}
        )
        return {
            "handle": handle,
            "rows": int(len(frame)),
            "columns": list(frame.columns),
            "per_symbol": json.loads(json.dumps(stats, default=str)),
            "sample": json.loads(frame.tail(_MAX_SAMPLE_ROWS).to_json(orient="records")),
        }

    def _compute(self, args: dict[str, Any]) -> dict[str, Any]:
        handle = args.get("handle", "")
        if handle not in self._frames:
            return {"error": f"unknown handle {handle!r}"}
        frame = self._frames[handle]
        cols = args.get("columns")
        sub = frame[cols] if cols else frame.select_dtypes("number")
        op = args.get("op", "")
        if op == "describe":
            out = sub.describe().to_dict()
        elif op == "corr":
            out = sub.corr(numeric_only=True).to_dict()
        elif op == "mean":
            out = sub.mean(numeric_only=True).to_dict()
        elif op == "std":
            out = sub.std(numeric_only=True).to_dict()
        elif op == "quantile":
            out = sub.quantile(float(args.get("q", 0.5)), numeric_only=True).to_dict()
        elif op == "head":
            out = json.loads(frame.head(int(args.get("n", 10))).to_json(orient="records"))
        elif op == "value_counts":
            col = (cols or [frame.columns[0]])[0]
            out = frame[col].value_counts().head(25).to_dict()
        else:
            return {
                "error": f"unknown op {op!r} (describe|corr|mean|std|quantile|head|value_counts)"
            }
        return {"op": op, "result": json.loads(json.dumps(out, default=str))}

    def _cite(self, args: dict[str, Any]) -> dict[str, Any]:
        # Honest stub: the vetted corpus is not yet materialised (K-gap logged
        # 2026-07-10 build). The tool shape is contractual; the corpus lands later.
        return {
            "papers": [],
            "note": "vetted literature corpus not yet materialised — proceed on mechanism "
            "reasoning; the memo chain's literature layer runs independently",
        }

    def _cemetery_search(self, args: dict[str, Any]) -> dict[str, Any]:
        from optionsr.agents.research.cemetery import dead_signal_ids

        self._consulted_cemetery = True
        sketch = str(args.get("hypothesis_sketch", "")).lower()
        dead = dead_signal_ids(
            self._cemetery_path,
            lifts_path=self._cemetery_lifts_path,
            coverage_registry_path=self._coverage_registry_path,
            retest_queue_path=self._retest_queue_path,
        )
        matches: list[dict[str, Any]] = []
        try:
            import pandas as pd

            rows = pd.read_parquet(self._cemetery_path)
            tokens = [t for t in sketch.replace("/", " ").replace("_", " ").split() if len(t) > 3]
            for _, row in rows.iterrows():
                hay = f"{row.get('signal_id', '')} {row.get('retirement_reason', '')}".lower()
                if any(t in hay for t in tokens):
                    matches.append(
                        {
                            "signal_id": row.get("signal_id"),
                            "retirement_reason": str(row.get("retirement_reason", ""))[:200],
                            "moratorium_until": str(row.get("moratorium_until_date", "")),
                        }
                    )
        except Exception:
            pass
        self._seen_collision_ids.update(m["signal_id"] for m in matches if m.get("signal_id"))
        self._seen_collision_ids.update(dead)
        return {"moratorium_active_ids": dead, "matches": matches[:20]}

    def _retest_queue_check(self, args: dict[str, Any]) -> dict[str, Any]:
        from optionsr.agents.research.retest_queue import (
            load_retest_entries,
            pending_retest_edge_ids,
        )

        self._consulted_retest = True
        if self._retest_queue_path is None or not Path(self._retest_queue_path).exists():
            return {"pending_ids": [], "entries": []}
        pending = pending_retest_edge_ids(
            self._retest_queue_path, registry_path=self._coverage_registry_path
        )
        entries = [
            {k: e.get(k) for k in ("edge_id", "verdict", "stamped", "queued_at")}
            for e in load_retest_entries(self._retest_queue_path)
        ]
        self._seen_collision_ids.update(pending)
        return {"pending_ids": pending, "entries": entries[:20]}

    def _memo_submit(self, args: dict[str, Any]) -> dict[str, Any]:
        from optionsr.agents.research import generated_hypothesis as gh
        from optionsr.agents.research.campaign_runner import _STRUCTURES_WITH_ENGINE
        from optionsr.agents.research.column_aliases import canonical_dataset_column
        from optionsr.agents.research.hypothesis import spec_to_params
        from optionsr.agents.research.types import Hypothesis

        def _reject(reasons: list[str], detail: str = "") -> dict[str, Any]:
            rec = {"accepted": False, "reasons": reasons, "detail": detail[:400]}
            self.submit_rejections.append(rec)
            return rec

        # Dedup is a GATE (red-team rail): the quant must have consulted both.
        if not (self._consulted_cemetery and self._consulted_retest):
            return _reject(
                ["dedup_gate_not_consulted"],
                "call cemetery_search AND retest_queue_check before memo_submit",
            )

        ack = {str(a) for a in args.pop("cemetery_ack", [])}
        payload = json.dumps({k: v for k, v in args.items()}, default=str)
        try:
            proposal = gh.parse_generated_proposal(payload)
        except gh.GeneratedProposalError as exc:
            return _reject(["malformed_proposal"], str(exc))

        # Unacknowledged collision with anything the dedup tools surfaced.
        # The column-substring probe tests BOTH vocabularies of the trigger
        # (P1.4 alias fold) so an iv_surface twin of a cores burial (or vice
        # versa) still owes an acknowledgment. Heuristic remains fuzzy — ids
        # that never spell the column (e.g. GEN-h3-elevated-iv-downdrift-pdv)
        # are caught by the hard alias-canonical occupied gate below, not here.
        _, aliased_column = canonical_dataset_column(proposal.dataset, proposal.trigger_column)
        column_probes = {proposal.trigger_column.lower(), aliased_column.lower()}
        collisions = {
            cid
            for cid in self._seen_collision_ids
            if cid
            and (
                cid == proposal.edge_id
                or any(probe in cid.lower() for probe in column_probes)
                or cid.lower() in proposal.title.lower()
            )
        }
        unacked = collisions - ack
        if unacked:
            return _reject(
                ["unacknowledged_cemetery_collision"],
                f"collides with {sorted(unacked)}; acknowledge in cemetery_ack and state "
                "the material difference in the mechanism, or change the hypothesis",
            )

        registry = gh.read_generated_registry(self._generated_registry_path)
        occupied = gh.occupied_column_keys(
            set(self._backlog) | self._seen_collision_ids, generated_registry=registry
        )
        existing_ids = {e.get("edge_id") for e in registry if isinstance(e.get("edge_id"), str)}
        existing_ids |= set(self._backlog)
        cfg = gh.GeneratedHypothesisConfig.from_yaml(None)

        outcome = gh.validate_generated_proposal(
            proposal,
            inventory=self._inventory(),
            discovery_window=self._discovery_window,
            oos_window=self._oos_window,
            occupied=occupied,
            structures_with_engine=_STRUCTURES_WITH_ENGINE,
            config=cfg,
            coverage_registry_path=self._coverage_registry_path,
            existing_ids=existing_ids,
        )
        if not outcome.ok:
            return _reject(
                [r.code for r in outcome.rejections],
                "; ".join(r.message for r in outcome.rejections)[:400],
            )

        spec = outcome.edge_spec
        assert spec is not None
        now = self._now_fn()
        cid = f"QNT-{uuid.uuid4().hex[:12]}"
        if self._generated_registry_path is not None:
            try:
                gh.append_generated_registry(
                    self._generated_registry_path,
                    edge_id=spec.edge_id,
                    dataset=spec.dataset,
                    trigger_column=spec.trigger_column,
                    trigger_op=spec.trigger_op,
                    trigger_threshold_grid=spec.trigger_threshold_grid or (),
                    structure=spec.structure,
                    universe=spec.universe,
                    correlation_id=cid,
                    now=now,
                )
            except gh.GeneratedRegistryCollisionError as exc:
                # Serialization-point re-check: a sibling army quant admitted
                # the same alias-canonical trigger after this thread's occupied
                # snapshot was taken. Reject, never double-admit.
                return _reject(["registry_collision"], str(exc))
        if self._backlog_append_path is not None:
            gh.append_edge_backlog(
                self._backlog_append_path,
                gh.canonicalize_trigger_column(proposal),
                correlation_id=cid,
                now=now,
            )
        params = spec_to_params(spec)
        params["book"] = self._book
        params["cemetery_ack"] = sorted(ack)
        self.accepted_hypothesis = Hypothesis(
            hypothesis_id=f"H-{uuid.uuid4().hex[:8]}",
            sleeve_id=spec.edge_id,
            edge_id=spec.edge_id,
            mechanism=spec.mechanism,
            as_of=now,
            params=params,
        )
        return {"accepted": True, "hypothesis_id": self.accepted_hypothesis.hypothesis_id}
