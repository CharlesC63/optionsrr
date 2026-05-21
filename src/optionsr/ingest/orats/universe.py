"""``config/universe_v2.yaml`` reader.

The yaml file is the source of truth for the LOCK-009 v2 universe
(~143 single-name/ETF tickers across 7 tiers plus ~25 Massive indices).
Only the single-name/ETF block is consumed by ORATS backfill — indices
flow through Massive (separate driver in PR-Q.2).
"""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULT_UNIVERSE_PATH = Path("config/universe_v2.yaml")


def load_universe(path: Path | None = None) -> list[str]:
    """Load the single-name + ETF ticker list from ``config/universe_v2.yaml``.

    Tickers are returned in the order they appear in the file with
    duplicates removed (first-seen wins). Tier metadata is intentionally
    discarded — the backfill driver iterates tickers uniformly.

    Args:
        path: yaml path; defaults to the canonical ``config/universe_v2.yaml``.

    Raises:
        FileNotFoundError: yaml not present.
        ValueError: yaml structure is malformed (no ``tiers`` block, or
            a tier with no ``tickers`` list).
    """
    yaml_path = path or DEFAULT_UNIVERSE_PATH
    if not yaml_path.exists():
        raise FileNotFoundError(f"universe yaml not found: {yaml_path}")

    raw = yaml.safe_load(yaml_path.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"{yaml_path}: top-level must be a mapping")

    tiers = raw.get("tiers")
    if not isinstance(tiers, dict):
        raise ValueError(f"{yaml_path}: missing 'tiers' mapping")

    seen: set[str] = set()
    out: list[str] = []
    for tier_name, tier in tiers.items():
        if not isinstance(tier, dict):
            raise ValueError(f"{yaml_path}: tier {tier_name!r} must be a mapping")
        tickers = tier.get("tickers")
        if not isinstance(tickers, list) or not tickers:
            raise ValueError(
                f"{yaml_path}: tier {tier_name!r} has no 'tickers' list"
            )
        for t in tickers:
            tk = str(t).strip().upper()
            if not tk or tk in seen:
                continue
            seen.add(tk)
            out.append(tk)

    if not out:
        raise ValueError(f"{yaml_path}: zero tickers after tier flattening")
    return out


def load_indices(path: Path | None = None) -> list[str]:
    """Load the Massive index tickers (^SPX, ^VIX, …) for PR-Q.2 use.

    Indices live under a top-level ``indices`` block — flat tier→tickers
    structure mirroring the single-name block. ORATS backfill does NOT
    consume this list; provided here so PR-Q.2 can share the reader.
    """
    yaml_path = path or DEFAULT_UNIVERSE_PATH
    raw = yaml.safe_load(yaml_path.read_text())
    indices_block = (raw or {}).get("indices", {})
    if not isinstance(indices_block, dict):
        return []

    seen: set[str] = set()
    out: list[str] = []
    for tier in indices_block.values():
        if not isinstance(tier, dict):
            continue
        for t in tier.get("tickers", []) or []:
            tk = str(t).strip()
            if not tk or tk in seen:
                continue
            seen.add(tk)
            out.append(tk)
    return out
