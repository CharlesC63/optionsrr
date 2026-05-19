"""S_FLOW eligibility resolver (PR-M, PR-M.md §13.6 LOCK).

Implements the ``ALL_S_FLOW_ELIGIBLE`` resolver per phase8.md §10
line 593: reads ``config/universe.yaml``'s flat ``tickers`` list,
looks up each ticker's bucket, filters by
``signal_eligibility_defaults[bucket]["S_FLOW"]``, then applies
optional per-ticker overrides from
``feature_registry/per_ticker/<TICKER>.yaml``.

**The resolver MUST NOT cache** (phase8.md §10:593 verbatim) — it
is re-evaluated each call so universe changes (gated by LOCK-009)
propagate immediately.  No ``@lru_cache``, no module-level memo.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

__all__ = ["resolve_all_s_flow_eligible"]

_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_UNIVERSE_PATH = _REPO_ROOT / "config" / "universe.yaml"
_DEFAULT_FEATURE_REGISTRY_ROOT = _REPO_ROOT / "feature_registry" / "per_ticker"


def resolve_all_s_flow_eligible(
    *,
    universe_path: Path | None = None,
    feature_registry_root: Path | None = None,
) -> tuple[str, ...]:
    """Resolve the ``ALL_S_FLOW_ELIGIBLE`` ticker universe.

    Args:
        universe_path:          Override the default ``config/universe.yaml``
                                path (tests use a fixture).
        feature_registry_root:  Override the default
                                ``feature_registry/per_ticker/`` directory.

    Returns:
        Lexicographically-sorted tuple of S_FLOW-eligible tickers.

    Raises:
        ValueError: if the resolved set is empty (catches typos in
            ``signal_eligibility_defaults`` or an unintentionally
            filtered universe).
    """
    path = universe_path or _DEFAULT_UNIVERSE_PATH
    registry_root = (
        feature_registry_root
        if feature_registry_root is not None
        else _DEFAULT_FEATURE_REGISTRY_ROOT
    )

    with path.open() as fh:
        cfg = yaml.safe_load(fh) or {}

    tickers = cfg.get("tickers", [])
    if not isinstance(tickers, list) or not all(isinstance(t, str) for t in tickers):
        raise ValueError(f"universe.yaml at {path} has malformed `tickers` list")

    buckets = cfg.get("buckets", {}) or {}
    eligibility = cfg.get("signal_eligibility_defaults", {}) or {}

    # Build ticker → bucket reverse map.
    ticker_to_bucket: dict[str, str] = {}
    for bucket_name, bucket_def in buckets.items():
        members = (bucket_def or {}).get("members", []) or []
        for member in members:
            if isinstance(member, str):
                ticker_to_bucket[member.upper()] = bucket_name

    eligible: list[str] = []
    for ticker in tickers:
        ticker_u = ticker.upper()
        override = _read_per_ticker_override(registry_root, ticker_u)
        if override is not None:
            if override:
                eligible.append(ticker_u)
            continue
        bucket = ticker_to_bucket.get(ticker_u)
        if bucket is None:
            # Unbucketed tickers are excluded conservatively (a phase-9
            # universe-curation concern, not a Phase-8 PoC concern).
            continue
        bucket_eligibility = eligibility.get(bucket, {}) or {}
        if bool(bucket_eligibility.get("S_FLOW", False)):
            eligible.append(ticker_u)

    if not eligible:
        raise ValueError(
            "ALL_S_FLOW_ELIGIBLE resolved to 0 tickers — "
            "check signal_eligibility_defaults for S_FLOW: true"
        )
    return tuple(sorted(set(eligible)))


def _read_per_ticker_override(registry_root: Path, ticker: str) -> bool | None:
    """Return per-ticker S_FLOW eligibility override, or ``None`` if absent.

    Reads ``<registry_root>/<TICKER>.yaml`` looking for
    ``signal_eligibility.S_FLOW``.  Today's per-ticker files don't carry
    this key (PR-E stubs); the resolver supports it for forward
    compatibility per phase8.md §10:593.
    """
    if not registry_root.is_dir():
        return None
    path = registry_root / f"{ticker}.yaml"
    if not path.is_file():
        return None
    with path.open() as fh:
        data: dict[str, Any] = yaml.safe_load(fh) or {}
    eligibility = data.get("signal_eligibility")
    if not isinstance(eligibility, dict):
        return None
    if "S_FLOW" not in eligibility:
        return None
    return bool(eligibility["S_FLOW"])
