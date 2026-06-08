"""Strategy 005 pilot + training universe constants.

The 23-ticker pilot universe is loaded from ``config/universe_v2.yaml``'s
``tier_1_broad_etfs`` + ``tier_2_spdr_sectors`` + ``tier_3_industry_etfs``
buckets, locked under LOCK-009-v2. See
``optionsr_logs/decisions/UNIVERSE_LOCK_001_strategy_005_pilot_23.md`` for
the audit trail. The list is materialised at import time (not duplicated
inline) so any mutation of the yaml automatically propagates here; an
import-time assertion raises :class:`UniverseLockMismatch` on a length
mismatch so silent drift is impossible.

The *training* universe is the 3-index cohort declared on the strategy
card (``feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml``);
the pilot universe is loaded for cross-sectional context only.

LOCK-024 (2026-05-26): the 3-index cohort is now the **locked** Strategy
005 universe (not just the training universe). PR #96 falsified the
expanded-universe hypothesis with a -1.89 pooled OOS Sharpe across the
23-ETF pilot. PR #95 had already validated the structural parameter set
on SPY/QQQ/IWM at +1.16 pooled OOS Sharpe. See
``optionsr_logs/decisions/LOCK-024_decision_record.md``. The
``STRATEGY_005_UNIVERSE`` alias below is the canonical
"Strategy 005's locked universe" symbol going forward;
``TRAINING_UNIVERSE_3`` is retained as the legacy name so downstream
scripts that already import it remain unaffected.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import yaml

__all__ = [
    "EXPECTED_PILOT_COUNT",
    "PILOT_UNIVERSE_23",
    "STRATEGY_005_UNIVERSE",
    "TRAINING_UNIVERSE_3",
    "UniverseLockMismatch",
]


class UniverseLockMismatch(RuntimeError):
    """Raised at import time when ``config/universe_v2.yaml`` drifts from
    the count or tier shape this module expects."""


EXPECTED_PILOT_COUNT: Final[int] = 23
# Frozen ticker identity for the 23-ticker pilot (LOCK-009-v2 / UNIVERSE_LOCK_001).
# The count guard alone cannot catch a same-count ticker SWAP in
# config/universe_v2.yaml (e.g. IYR -> some other ETF, still 8 tier-3 names),
# which would silently change what gets tested. This set makes identity drift
# an import-time error too.
_EXPECTED_PILOT_SET: Final[frozenset[str]] = frozenset(
    {
        "SPY",
        "QQQ",
        "IWM",
        "DIA",
        "XLK",
        "XLF",
        "XLE",
        "XLV",
        "XLI",
        "XLC",
        "XLU",
        "XLY",
        "XLP",
        "XLRE",
        "XLB",
        "SMH",
        "XBI",
        "KRE",
        "ITB",
        "IYR",
        "XOP",
        "GDX",
        "ARKK",
    }
)
_PILOT_TIERS: Final[tuple[str, str, str]] = (
    "tier_1_broad_etfs",
    "tier_2_spdr_sectors",
    "tier_3_industry_etfs",
)
_UNIVERSE_YAML: Final[Path] = Path(__file__).resolve().parents[4] / "config" / "universe_v2.yaml"


def _load_pilot_universe() -> tuple[str, ...]:
    if not _UNIVERSE_YAML.is_file():
        raise UniverseLockMismatch(
            f"config/universe_v2.yaml not found at {_UNIVERSE_YAML} — "
            "Strategy 005 pilot universe cannot be resolved"
        )
    with _UNIVERSE_YAML.open() as fh:
        raw = yaml.safe_load(fh) or {}
    tiers = raw.get("tiers") or {}
    out: list[str] = []
    for tier_key in _PILOT_TIERS:
        bucket = tiers.get(tier_key)
        if not isinstance(bucket, dict):
            raise UniverseLockMismatch(
                f"config/universe_v2.yaml missing tiers.{tier_key} (expected for "
                "Strategy 005 pilot universe per UNIVERSE_LOCK_001)"
            )
        tickers = bucket.get("tickers")
        if not isinstance(tickers, list) or not tickers:
            raise UniverseLockMismatch(
                f"config/universe_v2.yaml tiers.{tier_key}.tickers must be a "
                f"non-empty list (got {type(tickers).__name__})"
            )
        out.extend(str(t).upper() for t in tickers)
    if len(out) != EXPECTED_PILOT_COUNT:
        raise UniverseLockMismatch(
            f"Strategy 005 pilot universe count drift: expected "
            f"{EXPECTED_PILOT_COUNT}, got {len(out)} from "
            f"tiers={list(_PILOT_TIERS)} in {_UNIVERSE_YAML}. "
            "If tier 1/2/3 was mutated under LOCK-009-v2, update "
            "UNIVERSE_LOCK_001 + this module's EXPECTED_PILOT_COUNT "
            "in the same PR."
        )
    if len(set(out)) != len(out):
        dupes = sorted({t for t in out if out.count(t) > 1})
        raise UniverseLockMismatch(f"Strategy 005 pilot universe has duplicate tickers: {dupes}")
    if set(out) != _EXPECTED_PILOT_SET:
        added = sorted(set(out) - _EXPECTED_PILOT_SET)
        removed = sorted(_EXPECTED_PILOT_SET - set(out))
        raise UniverseLockMismatch(
            "Strategy 005 pilot universe identity drift vs the LOCK-009-v2 / "
            f"UNIVERSE_LOCK_001 frozen set: added={added}, removed={removed}. "
            "A same-count ticker swap in config/universe_v2.yaml keeps the count "
            "at 23 but changes what is tested — if intentional, update "
            "_EXPECTED_PILOT_SET here AND the lock records in the same PR."
        )
    return tuple(out)


PILOT_UNIVERSE_23: Final[tuple[str, ...]] = _load_pilot_universe()
TRAINING_UNIVERSE_3: Final[tuple[str, ...]] = ("SPY", "QQQ", "IWM")
# LOCK-024: canonical "Strategy 005's locked universe" — alias of TRAINING_UNIVERSE_3.
STRATEGY_005_UNIVERSE: Final[tuple[str, ...]] = TRAINING_UNIVERSE_3
