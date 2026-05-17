"""Stable cross-group contract decorator.

`@stable_contract(version=..., lock=...)` is the **only** legal cross-group
communication primitive in OptionsRR besides ``models/registry.yaml`` and
``optionsr_logs/decisions/LOCK-NN.md``. See
``docs/architecture/three_groups.md`` and LOCK-003.

Behaviour:
    * Pure metadata. Attaches ``__contract_version__`` and ``__contract_lock__``
      to the decorated class and returns it unchanged.
    * No method wrapping. No runtime validation. Safe to apply to any class,
      including ``pydantic.BaseModel`` subclasses: never interferes with
      ``model_json_schema()`` or model construction.

Any signature change to a decorated class requires a new LOCK file in the same
PR and a bump of ``version=`` (CI-enforced by ``.github/workflows/contract-compat.yml``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

__all__ = ["stable_contract"]

T = TypeVar("T", bound=type)


def stable_contract(*, version: str, lock: str) -> Callable[[T], T]:
    """Mark a class as a frozen cross-group contract.

    Args:
        version: Semantic version of the contract (e.g., ``"1.0.0"``).
        lock: LOCK identifier authorising the contract
            (e.g., ``"LOCK-003"``).

    Returns:
        A decorator that attaches ``__contract_version__`` and
        ``__contract_lock__`` class attributes and returns the class unchanged.
    """

    def decorator(cls: T) -> T:
        cls.__contract_version__ = version  # type: ignore[attr-defined]
        cls.__contract_lock__ = lock  # type: ignore[attr-defined]
        return cls

    return decorator
