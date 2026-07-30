"""Strategy-spec loaders for the L1 Intent node (LOCK-029 amendment-1 §A3).

The Intent node (``optionsr.agents.broker.intent``) reads live-allowlisted
strategy intents through a :class:`StrategyLoader` seam — the same inject-a-fake
pattern the broker adapters use for their ``_BrokerGateway`` SDK seam. Tests
inject a fake loader; production uses :class:`FileStrategyLoader`, which reads
on-disk ``OrderSpec`` lines a strategy has staged for the current cycle.

Deterministic only (LOCK-040 D2 row 1): standard library plus ``pydantic`` via
``optionsr.contracts``. No LLM call, no network, no third-party dependency.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable

from optionsr.contracts import OrderSpec

__all__ = ["FileStrategyLoader", "StrategyLoader", "Tier"]

# A strategy lives in exactly one allowlist tier. The tier drives routing
# downstream (L4); it is never carried on the OrderSpec itself (attribution
# rides beside the spec on the broker-internal ``AttributedIntent``).
# ``canary`` (LOCK-029 am-002 D1) is intent-eligible for the PAPER venue only.
Tier = Literal["paper", "live", "canary"]


@runtime_checkable
class StrategyLoader(Protocol):
    """Seam for sourcing a strategy's ``OrderSpec`` intents for one cycle.

    Mirrors the ``_BrokerGateway`` Protocol used by the tastytrade / Alpaca
    adapters: a deterministic, file-based default in production, a fake injected
    in tests. Implementations must be pure functions of their inputs (no clock,
    no randomness) so the Intent node stays byte-deterministic.
    """

    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]: ...


class FileStrategyLoader:
    """Reads ``OrderSpec`` lines from ``<root>/<strategy_id>/intents/<day>.jsonl``.

    One JSON-encoded ``OrderSpec`` per line, where ``<day>`` is the ``as_of``
    date in ``YYYY-MM-DD`` form. A strategy with nothing to say this cycle is
    normal: a missing file (or a missing strategy directory) yields ``[]``.

    ``tier`` is part of the :class:`StrategyLoader` contract (the Intent node
    passes each strategy's allowlist tier) but does not affect the on-disk path:
    a strategy stages one intents file per day regardless of tier, and routing
    is L4's decision.
    """

    def __init__(self, *, strategies_root: Path) -> None:
        self._root = strategies_root

    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]:
        day = as_of.strftime("%Y-%m-%d")
        path = self._root / strategy_id / "intents" / f"{day}.jsonl"
        if not path.is_file():
            return []
        out: list[OrderSpec] = []
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line:
                continue
            out.append(OrderSpec.model_validate_json(line))
        return out
