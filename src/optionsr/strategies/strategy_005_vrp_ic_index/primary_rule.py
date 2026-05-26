"""Strategy 005 primary-model rule.

Card-driven binary trigger. All thresholds are loaded from
``feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`` at import
time; the card is hash-pinned in ``optionsr_logs/decisions/lock_manifest.txt``.

The integer encoding of ``oscillator_state == NEUTRAL`` depends on the L1
indicator that persists the state, so it is supplied by the caller via the
``neutral_value`` kwarg (handoff §3). The card token ("NEUTRAL") is the
contract; the integer encoding is an implementation detail of the source.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pandas as pd
import yaml

_REPO_ROOT = Path(__file__).resolve().parents[4]
_CARD_PATH = _REPO_ROOT / "feature_registry" / "feature_cards" / "strategy_005_vrp_ic_index.yaml"


def _load_card() -> dict:
    with _CARD_PATH.open() as f:
        return yaml.safe_load(f)


_CARD = _load_card()
_FILTERS = _CARD["signal_formula"]["entry_filters"]

# Card-pinned thresholds. Asserted-equal in
# tests/strategies/test_strategy_005_card_runtime_consistency.py — no drift.
IV30D_RATIO_MIN: Final[float] = float(_FILTERS["iv30d_ratio_min"])
IV_RANK_MIN: Final[float] = float(_FILTERS["ivRank1y_band"][0])
IV_RANK_MAX: Final[float] = float(_FILTERS["ivRank1y_band"][1])
TS_VRP_RATIO_MIN: Final[float] = float(_FILTERS["ts_vrp_ratio_band"][0])
TS_VRP_RATIO_MAX: Final[float] = float(_FILTERS["ts_vrp_ratio_band"][1])
GEX_NET_SIGN_REQUIRED: Final[int] = int(_FILTERS["gex_net_sign"])
OSCILLATOR_STATE_TOKEN: Final[str] = str(_FILTERS["oscillator_state"])

# Patch-3 / Board D5 sanity assertion — recalibrated twice:
#   1.10 → 1.05 under LOCK-023 amendment 003 (PR #84 single-knob H2_calibration)
#   1.05 → 1.00 under LOCK-023 amendment 004 (PR #86 conjunction-aware B1_vrp_dominant)
# See optionsr_logs/decisions/LOCK-023_amendment_004_strategy_005_band_loosening.md.
assert IV30D_RATIO_MIN == 1.00, "strategy 005 card drift: iv30d_ratio_min != 1.00"


def apply_primary_rule(panel: pd.DataFrame, *, neutral_value: int = 0) -> pd.Series:
    """Apply the card's ``signal_formula.entry_filters`` as a boolean AND.

    Args:
        panel: Feature DataFrame with the five primary-model columns
            ``vrp_adj``, ``ts_vrp_ratio``, ``ivRank1y``, ``gex_net_sign``,
            ``oscillator_state``.
        neutral_value: Integer encoding of the L1 NEUTRAL oscillator state.
            The card pins the token ("NEUTRAL"); the integer encoding is
            supplied by the caller because the source indicator's encoding
            is not part of the card.

    Returns:
        Boolean ``pd.Series`` indexed identically to ``panel``.
    """
    required = {"vrp_adj", "ts_vrp_ratio", "ivRank1y", "gex_net_sign", "oscillator_state"}
    missing = required - set(panel.columns)
    if missing:
        raise KeyError(f"apply_primary_rule missing required columns: {sorted(missing)}")

    vrp = panel["vrp_adj"] >= IV30D_RATIO_MIN
    iv_band = panel["ivRank1y"].between(IV_RANK_MIN, IV_RANK_MAX, inclusive="both")
    ts_band = panel["ts_vrp_ratio"].between(TS_VRP_RATIO_MIN, TS_VRP_RATIO_MAX, inclusive="both")
    gex = panel["gex_net_sign"] == GEX_NET_SIGN_REQUIRED
    osc = panel["oscillator_state"] == neutral_value

    out = vrp & iv_band & ts_band & gex & osc
    return out.astype(bool).rename("strategy_005_primary_trigger")
