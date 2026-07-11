"""The ETF split surface: corporate_actions.yaml coverage + back-adjust continuity.

Validates the real ``config/corporate_actions.yaml`` — six vendor-verified forward 2:1
splits plus the XOP 1:4 reverse (2020-03-30, verified against the RAW Massive bars:
8.03 -> 32.01 = 4x). Proves the back-adjustment removes both a forward and the reverse
jump while the raw series still shows it and the guard registers them.

NB: XOP was briefly de-registered when an earlier pass checked ORATS ``dailies`` (which are
split-ADJUSTED and structurally blind to splits); the raw Massive bars are the source of
truth. See ``tests/data/test_lake_conventions.py`` and the data dictionary.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from optionsr.data.adjusted import (
    SPLIT_RATIO_BANDS,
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
    def test_seven_events_total(self) -> None:
        flat = [s for sps in ACTIONS.values() for s in sps]
        assert len(flat) == 7
        assert {s.ticker for s in flat} == {"SMH", "XLB", "XLE", "XLK", "XLU", "XLY", "XOP"}

    def test_six_forward_2to1_splits(self) -> None:
        forward = {tk for tk, sps in ACTIONS.items() if sps[0].ratio == 2.0}
        assert forward == {"SMH", "XLB", "XLE", "XLK", "XLU", "XLY"}

    def test_xop_reverse_split_registered(self) -> None:
        # Verified against RAW Massive bars (8.03 -> 32.01 ~ 4x), not adjusted dailies.
        xop = ACTIONS["XOP"][0]
        assert xop.ex_date == date(2020, 3, 30)
        assert xop.ratio == 0.25  # 1:4 reverse

    def test_smh_forward_split_registered(self) -> None:
        smh = ACTIONS["SMH"][0]
        assert smh.ex_date == date(2023, 5, 5)
        assert smh.ratio == 2.0

    def test_every_split_ticker_is_in_the_legacy_etf_set(self) -> None:
        # The curated split file covers exactly the legacy REST-built ETF
        # partitions (CHAIN_UNIVERSE = the write-protection list, not a
        # universe — LOCK-048 D2 / P0.4).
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
        # XOP 1:4 reverse (real, registered): raw quadruples; adjusted is flat.
        raw = _panel([("2020-03-27", "XOP", 8.0), ("2020-03-30", "XOP", 32.0)])
        assert _in_any_band(32.0 / 8.0)  # reverse 1:4 band (~4.0)
        adj = back_adjust_panel(raw, ACTIONS)
        adj_closes = adj.xs("XOP", level="ticker")["close"].to_numpy()
        assert adj_closes[0] == adj_closes[1]  # 8 * (1/0.25) == 32

    def test_registered_splits_not_flagged_by_guard(self) -> None:
        raw = _panel(
            [
                ("2023-05-04", "SMH", 240.0),
                ("2023-05-05", "SMH", 120.0),
                ("2020-03-27", "XOP", 8.0),
                ("2020-03-30", "XOP", 32.0),
            ]
        )
        assert detect_unregistered_splits(raw, ACTIONS) == []

    def test_unregistered_jump_is_flagged(self) -> None:
        raw = _panel([("2024-02-01", "FOO", 100.0), ("2024-02-02", "FOO", 50.0)])
        flagged = detect_unregistered_splits(raw, ACTIONS)
        assert len(flagged) == 1
        assert flagged[0].ticker == "FOO"
