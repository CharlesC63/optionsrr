"""The ETF split surface: corporate_actions.yaml coverage + back-adjust continuity.

Validates the real ``config/corporate_actions.yaml`` (six vendor-verified forward 2:1
splits) and proves the back-adjustment removes both a forward and a (synthetic) reverse
split jump while the raw series still shows it and the guard registers the real ones.

XOP is intentionally NOT registered: the handoff's "XOP 1:4 reverse 2020-03-30" claim was
refuted by the 2026-06-08 live-lake audit (zero split-band jumps in XOP 2016-2026), so
registering it would inject a phantom 4x discontinuity. See ``test_xop_is_not_registered``.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from optionsr.data.adjusted import (
    SPLIT_RATIO_BANDS,
    Split,
    back_adjust_panel,
    detect_unregistered_splits,
    load_corporate_actions,
)
from optionsr.data.orats_lake import CHAIN_UNIVERSE

ACTIONS = load_corporate_actions()


def _in_any_band(ratio: float) -> bool:
    return any(b.lo <= ratio <= b.hi for b in SPLIT_RATIO_BANDS)


def _panel(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk, _ in rows], names=["trade_date", "ticker"]
    )
    return pd.DataFrame({"close": [c for *_, c in rows]}, index=idx)


class TestCorporateActionsTable:
    def test_six_forward_splits_total(self) -> None:
        flat = [s for sps in ACTIONS.values() for s in sps]
        assert len(flat) == 6
        assert all(s.ratio == 2.0 for s in flat)
        assert set(ACTIONS) == {"SMH", "XLB", "XLE", "XLK", "XLU", "XLY"}

    def test_smh_forward_split_registered(self) -> None:
        smh = ACTIONS["SMH"][0]
        assert smh.ex_date == date(2023, 5, 5)
        assert smh.ratio == 2.0

    def test_xop_is_not_registered(self) -> None:
        # Audit 2026-06-08 refuted the handoff's XOP 1:4 reverse claim (0 jumps in
        # XOP 2016-2026). Registering it would corrupt a clean series.
        assert "XOP" not in ACTIONS

    def test_every_split_ticker_is_in_the_chain_universe(self) -> None:
        assert set(ACTIONS) <= CHAIN_UNIVERSE


class TestSplitContinuityGolden:
    def test_forward_split_back_adjusts_to_continuity(self) -> None:
        # SMH 2:1 with no market move: raw halves; adjusted is flat.
        raw = _panel([("2023-05-04", "SMH", 240.0), ("2023-05-05", "SMH", 120.0)])
        assert _in_any_band(120.0 / 240.0)  # raw DOES show a split-band jump
        adj = back_adjust_panel(raw, ACTIONS)
        adj_closes = adj.xs("SMH", level="ticker")["close"].to_numpy()
        assert adj_closes[0] == adj_closes[1]  # continuous (240*0.5 == 120)

    def test_reverse_split_back_adjusts_to_continuity(self) -> None:
        # Reverse-split math exercised with a SYNTHETIC action (no real reverse split
        # exists in the universe): raw quadruples; adjusted is flat.
        raw = _panel([("2020-03-27", "ZZZ", 10.0), ("2020-03-30", "ZZZ", 40.0)])
        assert _in_any_band(40.0 / 10.0)  # reverse 1:4 band (~4.0)
        actions = {"ZZZ": [Split("ZZZ", date(2020, 3, 30), 0.25)]}
        adj = back_adjust_panel(raw, actions)
        adj_closes = adj.xs("ZZZ", level="ticker")["close"].to_numpy()
        assert adj_closes[0] == adj_closes[1]  # 10 * (1/0.25) == 40

    def test_registered_split_not_flagged_by_guard(self) -> None:
        raw = _panel([("2023-05-04", "SMH", 240.0), ("2023-05-05", "SMH", 120.0)])
        assert detect_unregistered_splits(raw, ACTIONS) == []

    def test_unregistered_jump_is_flagged(self) -> None:
        raw = _panel([("2024-02-01", "FOO", 100.0), ("2024-02-02", "FOO", 50.0)])
        flagged = detect_unregistered_splits(raw, ACTIONS)
        assert len(flagged) == 1
        assert flagged[0].ticker == "FOO"
