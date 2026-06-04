"""Tests for the Flow Panel (clean-room TrendSpider Flowbot rebuild).

Two gates:

1. **Constructive goldens** — a small normalised flow frame with hand-computed
   answers pins the exact formula: size/DTE/moneyness filters, per-side totals,
   PUT/CALL ratios (incl. the 999.00 and 1.00 edge cases), sentiment, top-strike
   ordering, dominant-expiry pick, nearest strike, and the 0DTE preset.
2. **As-of invariance** — the data-display causality gate: the panel at
   ``as_of=T`` is identical whether or not rows timestamped ``> T`` are appended.

The lake has no flow table for SPX/NVDA/etc., so there are no live golden vectors
here; the goldens are fully synthetic frames whose answers we control. The UW
normaliser is tested with a fixture dict (no network, no token).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tsp.flow_panel import (
    NORMALIZED_FLOW_COLUMNS,
    FlowPanel,
    FlowPanelParams,
    normalize_uw_flow,
)

TS = pd.Timestamp("2026-06-03 15:00:00", tz="UTC")


def _row(
    *,
    typ: str,
    size: int,
    strike: float,
    dte: int,
    premium: float,
    ts: pd.Timestamp = TS,
) -> dict[str, object]:
    return {
        "type": typ,
        "size": size,
        "strike": strike,
        "dte": dte,
        "premium": premium,
        "timestamp": ts,
    }


def _frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(NORMALIZED_FLOW_COLUMNS))


# ---------------------------------------------------------------------------
# Constructive goldens — 7-14 DTE default preset
# ---------------------------------------------------------------------------


class TestDefaultPreset:
    def _panel(self) -> tuple[FlowPanel, pd.DataFrame, float]:
        # spot = 100. Build a controlled tape inside 7-14 DTE.
        spot = 100.0
        rows = [
            # Strike 105 OTM calls, 7-14d bucket (dte 10): vol 50, prem 5000.
            _row(typ="CALL", size=30, strike=105.0, dte=10, premium=3000.0),
            _row(typ="CALL", size=20, strike=105.0, dte=10, premium=2000.0),
            # Strike 105 some puts (ITM put): vol 10, prem 800.
            _row(typ="PUT", size=10, strike=105.0, dte=12, premium=800.0),
            # Strike 95 OTM puts, 1w bucket (dte 7): vol 40, prem 6000.
            _row(typ="PUT", size=40, strike=95.0, dte=7, premium=6000.0),
            # Strike 110 OTM calls, dte 14: vol 15, prem 1500.
            _row(typ="CALL", size=15, strike=110.0, dte=14, premium=1500.0),
            # --- filtered-out rows ---
            _row(typ="CALL", size=5, strike=105.0, dte=10, premium=999.0),  # size<10
            _row(typ="PUT", size=50, strike=95.0, dte=3, premium=9999.0),  # dte<7
            _row(typ="CALL", size=50, strike=105.0, dte=30, premium=9999.0),  # dte>14
            _row(typ="CALL", size=50, strike=105.0, dte=0, premium=9999.0),  # 0DTE off
        ]
        return FlowPanel(), _frame(rows), spot

    def test_fetched_and_kept_counts(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        assert res.metadata["fetched"] == 9  # all rows are <= as_of
        assert res.metadata["kept"] == 5  # 4 rows dropped by filters

    def test_totals(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        # Calls kept: 30+20 (105) + 15 (110) = 65 vol; prem 3000+2000+1500 = 6500.
        assert res.metadata["total_calls_vol"] == 65.0
        assert res.metadata["total_calls_prem"] == 6500.0
        # Puts kept: 10 (105) + 40 (95) = 50 vol; prem 800+6000 = 6800.
        assert res.metadata["total_puts_vol"] == 50.0
        assert res.metadata["total_puts_prem"] == 6800.0

    def test_pc_ratios(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        # pc_vol = puts/calls = 50/65; pc_prem = 6800/6500.
        assert res.metadata["pc_vol"] == pytest.approx(50.0 / 65.0)
        assert res.metadata["pc_premium"] == pytest.approx(6800.0 / 6500.0)

    def test_sentiment_neutral(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        # pc_vol ~0.77 (<0.8) but pc_prem ~1.046 (not <0.8) => Neutral.
        assert res.metadata["sentiment"] == "Neutral"
        assert res.metadata["sentiment_code"] == 0

    def test_top_strikes_ordering_by_premium(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        ts_df = res.metadata["top_strikes"]
        # Per-strike premium: 105 -> 3000+2000+800 = 5800; 95 -> 6000; 110 -> 1500.
        # Rank by premium desc => 95 (6000), 105 (5800), 110 (1500).
        assert ts_df["strike"].tolist() == [95.0, 105.0, 110.0]
        assert ts_df["prem"].tolist() == [6000.0, 5800.0, 1500.0]
        # values series mirrors the top-strikes premium, indexed by strike.
        assert res.values.index.tolist() == [95.0, 105.0, 110.0]
        assert res.values.tolist() == [6000.0, 5800.0, 1500.0]

    def test_strike_dominant_expiry_and_status(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        ts_df = res.metadata["top_strikes"].set_index("strike")
        # 105: 7-14d premium = 5000(calls)+800(put)=5800 dominant over none else.
        assert ts_df.loc[105.0, "dom"] == "7-14d"
        # 95: bucket 1w (dte 7) => '1w'.
        assert ts_df.loc[95.0, "dom"] == "1w"
        # Status at strike 105, spot 100: call OTM (105>100), put ITM (105>=100).
        assert ts_df.loc[105.0, "status"] == "OTM Call / ITM Put"
        # Status at strike 95, spot 100: call ITM (95<=100), put OTM (95<100).
        assert ts_df.loc[95.0, "status"] == "ITM Call / OTM Put"

    def test_nearest_strike(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        # spot 100; top strikes {95,105,110}; |95-100|=5, |105-100|=5, |110-100|=10.
        # Tie 95 vs 105 -> first in ranked order (95, ranked higher) wins.
        assert res.metadata["nearest_strike"] == 95.0

    def test_top_expiries_buckets(self) -> None:
        panel, df, spot = self._panel()
        res = panel.compute(df, spot=spot, as_of=TS)
        exp = res.metadata["top_expiries"].set_index("bucket")
        # 7-14d bucket: dte 10 + 12 + 14 rows.
        # vol = 30+20+10(105) + 15(110) = 75; prem = 3000+2000+800+1500 = 7300.
        assert exp.loc["7-14d", "vol"] == 75.0
        assert exp.loc["7-14d", "prem"] == 7300.0
        # 1w bucket: dte 7 put, vol 40, prem 6000.
        assert exp.loc["1w", "vol"] == 40.0
        assert exp.loc["1w", "prem"] == 6000.0


# ---------------------------------------------------------------------------
# pcRatio edge cases + sentiment branches
# ---------------------------------------------------------------------------


class TestPcRatioEdges:
    def test_all_puts_no_calls_gives_999(self) -> None:
        spot = 100.0
        rows = [
            _row(typ="PUT", size=40, strike=95.0, dte=10, premium=6000.0),
            _row(typ="PUT", size=20, strike=90.0, dte=10, premium=3000.0),
        ]
        res = FlowPanel().compute(_frame(rows), spot=spot, as_of=TS)
        # calls==0, puts>0 => 999.00 for both vol and prem; Bearish (999>1.2).
        assert res.metadata["pc_vol"] == 999.00
        assert res.metadata["pc_premium"] == 999.00
        assert res.metadata["sentiment"] == "Bearish"
        assert res.metadata["sentiment_code"] == 1

    def test_bullish_branch(self) -> None:
        spot = 100.0
        # Heavy calls, light puts => pc_vol and pc_prem both < 0.8 => Bullish.
        rows = [
            _row(typ="CALL", size=100, strike=105.0, dte=10, premium=10000.0),
            _row(typ="PUT", size=10, strike=95.0, dte=10, premium=500.0),
        ]
        res = FlowPanel().compute(_frame(rows), spot=spot, as_of=TS)
        assert res.metadata["pc_vol"] == pytest.approx(10.0 / 100.0)
        assert res.metadata["pc_premium"] == pytest.approx(500.0 / 10000.0)
        assert res.metadata["sentiment"] == "Bullish"
        assert res.metadata["sentiment_code"] == -1

    def test_empty_after_filters_gives_1_00(self) -> None:
        spot = 100.0
        # All rows size<min_size => nothing kept.
        rows = [_row(typ="CALL", size=1, strike=105.0, dte=10, premium=100.0)]
        res = FlowPanel().compute(_frame(rows), spot=spot, as_of=TS)
        assert res.metadata["kept"] == 0
        assert res.metadata["pc_vol"] == 1.00
        assert res.metadata["pc_premium"] == 1.00
        assert res.metadata["sentiment"] == "Neutral"
        assert res.metadata["nearest_strike"] is None
        assert res.values.empty
        assert res.metadata["top_strikes"].empty


# ---------------------------------------------------------------------------
# Moneyness toggles + 0DTE preset
# ---------------------------------------------------------------------------


class TestFiltersAndPresets:
    def test_otm_only(self) -> None:
        spot = 100.0
        rows = [
            _row(typ="CALL", size=30, strike=105.0, dte=10, premium=3000.0),  # OTM
            _row(typ="CALL", size=30, strike=95.0, dte=10, premium=3000.0),  # ITM
        ]
        params = FlowPanelParams(include_itm=False)
        res = FlowPanel(params).compute(_frame(rows), spot=spot, as_of=TS)
        assert res.metadata["kept"] == 1
        assert res.metadata["top_strikes"]["strike"].tolist() == [105.0]

    def test_itm_only(self) -> None:
        spot = 100.0
        rows = [
            _row(typ="PUT", size=30, strike=105.0, dte=10, premium=3000.0),  # ITM put
            _row(typ="PUT", size=30, strike=95.0, dte=10, premium=3000.0),  # OTM put
        ]
        params = FlowPanelParams(include_otm=False)
        res = FlowPanel(params).compute(_frame(rows), spot=spot, as_of=TS)
        assert res.metadata["kept"] == 1
        assert res.metadata["top_strikes"]["strike"].tolist() == [105.0]

    def test_zero_dte_preset_filters_to_0dte_only(self) -> None:
        spot = 100.0
        rows = [
            _row(typ="CALL", size=30, strike=105.0, dte=0, premium=3000.0),  # 0DTE
            _row(typ="PUT", size=20, strike=95.0, dte=0, premium=2000.0),  # 0DTE
            _row(typ="CALL", size=50, strike=105.0, dte=10, premium=9999.0),  # 7-14
            _row(typ="CALL", size=50, strike=105.0, dte=1, premium=9999.0),  # 1d
        ]
        res = FlowPanel.zero_dte().compute(_frame(rows), spot=spot, as_of=TS)
        # Only the two dte==0 rows survive.
        assert res.metadata["kept"] == 2
        assert res.metadata["total_calls_vol"] == 30.0
        assert res.metadata["total_puts_vol"] == 20.0
        exp = res.metadata["top_expiries"]
        assert set(exp["bucket"]) == {"0d"}

    def test_default_preset_drops_0dte(self) -> None:
        spot = 100.0
        rows = [_row(typ="CALL", size=30, strike=105.0, dte=0, premium=3000.0)]
        res = FlowPanel().compute(_frame(rows), spot=spot, as_of=TS)
        assert res.metadata["kept"] == 0

    def test_rank_by_volume(self) -> None:
        spot = 100.0
        rows = [
            # high premium, low vol
            _row(typ="CALL", size=10, strike=105.0, dte=10, premium=10000.0),
            # low premium, high vol
            _row(typ="CALL", size=100, strike=110.0, dte=10, premium=1000.0),
        ]
        params = FlowPanelParams(rank_by="Volume")
        res = FlowPanel(params).compute(_frame(rows), spot=spot, as_of=TS)
        # Ranked by volume desc => 110 (100 vol) before 105 (10 vol).
        assert res.metadata["top_strikes"]["strike"].tolist() == [110.0, 105.0]


# ---------------------------------------------------------------------------
# AS-OF INVARIANCE — the data-display causality gate
# ---------------------------------------------------------------------------


class TestAsOfInvariance:
    def _base_rows(self) -> list[dict[str, object]]:
        return [
            _row(
                typ="CALL",
                size=30,
                strike=105.0,
                dte=10,
                premium=3000.0,
                ts=pd.Timestamp("2026-06-03 14:00:00", tz="UTC"),
            ),
            _row(
                typ="PUT",
                size=40,
                strike=95.0,
                dte=10,
                premium=6000.0,
                ts=pd.Timestamp("2026-06-03 14:30:00", tz="UTC"),
            ),
            _row(
                typ="CALL",
                size=15,
                strike=110.0,
                dte=12,
                premium=1500.0,
                ts=pd.Timestamp("2026-06-03 15:00:00", tz="UTC"),
            ),
        ]

    def test_future_rows_do_not_change_output(self) -> None:
        spot = 100.0
        cutoff = pd.Timestamp("2026-06-03 15:00:00", tz="UTC")
        base = _frame(self._base_rows())

        # Append rows strictly AFTER the cutoff (later snapshot of the same tape).
        future = [
            *self._base_rows(),
            _row(
                typ="PUT",
                size=999,
                strike=80.0,
                dte=10,
                premium=99999.0,
                ts=pd.Timestamp("2026-06-03 15:30:00", tz="UTC"),
            ),
            _row(
                typ="CALL",
                size=999,
                strike=130.0,
                dte=11,
                premium=88888.0,
                ts=pd.Timestamp("2026-06-03 16:00:00", tz="UTC"),
            ),
        ]
        extended = _frame(future)

        res_base = FlowPanel().compute(base, spot=spot, as_of=cutoff)
        res_ext = FlowPanel().compute(extended, spot=spot, as_of=cutoff)

        # Scalars identical.
        for key in (
            "sentiment",
            "sentiment_code",
            "pc_vol",
            "pc_premium",
            "total_calls_vol",
            "total_puts_vol",
            "total_calls_prem",
            "total_puts_prem",
            "nearest_strike",
            "kept",
            "fetched",
        ):
            assert res_base.metadata[key] == res_ext.metadata[key], key

        # Tables and values series identical.
        pd.testing.assert_frame_equal(
            res_base.metadata["top_strikes"], res_ext.metadata["top_strikes"]
        )
        pd.testing.assert_frame_equal(
            res_base.metadata["top_expiries"], res_ext.metadata["top_expiries"]
        )
        pd.testing.assert_series_equal(res_base.values, res_ext.values)

    def test_multiple_cut_points_match_prefilter(self) -> None:
        # For several cutoffs, computing on the full frame at as_of=T must equal
        # computing on the manually pre-cut frame (the truncation analogue).
        spot = 100.0
        rows = [
            *self._base_rows(),
            _row(
                typ="CALL",
                size=25,
                strike=105.0,
                dte=10,
                premium=2500.0,
                ts=pd.Timestamp("2026-06-03 15:45:00", tz="UTC"),
            ),
            _row(
                typ="PUT",
                size=60,
                strike=90.0,
                dte=9,
                premium=7000.0,
                ts=pd.Timestamp("2026-06-03 16:15:00", tz="UTC"),
            ),
        ]
        full = _frame(rows)
        cutoffs = [
            pd.Timestamp("2026-06-03 14:15:00", tz="UTC"),
            pd.Timestamp("2026-06-03 15:00:00", tz="UTC"),
            pd.Timestamp("2026-06-03 15:50:00", tz="UTC"),
            pd.Timestamp("2026-06-03 17:00:00", tz="UTC"),
        ]
        for cut in cutoffs:
            manual = full.loc[pd.to_datetime(full["timestamp"]) <= cut].reset_index(drop=True)
            res_full = FlowPanel().compute(full, spot=spot, as_of=cut)
            res_manual = FlowPanel().compute(manual, spot=spot, as_of=cut)
            assert res_full.metadata["kept"] == res_manual.metadata["kept"], cut
            assert res_full.metadata["pc_vol"] == res_manual.metadata["pc_vol"], cut
            pd.testing.assert_series_equal(res_full.values, res_manual.values)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


class TestValidation:
    def test_missing_column_raises(self) -> None:
        df = pd.DataFrame({"type": ["CALL"], "size": [10], "strike": [100.0]})
        with pytest.raises(ValueError, match="missing required columns"):
            FlowPanel().compute(df, spot=100.0, as_of=TS)


# ---------------------------------------------------------------------------
# UW normaliser (fixture dict, no network, no token)
# ---------------------------------------------------------------------------


class TestUwNormalizer:
    def _payload(self) -> dict[str, object]:
        return {
            "data": [
                {
                    "option_type": "call",
                    "volume": 30,
                    "strike": "105.0",
                    "total_premium": "3000.0",
                    "created_at": "2026-06-03T14:00:00Z",
                    "days_to_expiry": 10,
                },
                {
                    "option_type": "put",
                    "volume": 40,
                    "strike": "95.0",
                    "total_premium": "6000.0",
                    "created_at": "2026-06-03T14:30:00Z",
                    "expiry": "2026-06-13",  # dte derived from expiry
                },
                # dropped: missing strike.
                {
                    "option_type": "call",
                    "volume": 10,
                    "total_premium": "1000.0",
                    "created_at": "2026-06-03T14:45:00Z",
                    "days_to_expiry": 10,
                },
                # dropped: unparseable timestamp.
                {
                    "option_type": "put",
                    "volume": 5,
                    "strike": "90.0",
                    "total_premium": "500.0",
                    "created_at": "not-a-date",
                    "days_to_expiry": 10,
                },
            ]
        }

    def test_normalize_maps_fields_and_drops_bad_rows(self) -> None:
        as_of = pd.Timestamp("2026-06-03T15:00:00Z")
        df = normalize_uw_flow(self._payload(), as_of=as_of)
        assert list(df.columns) == list(NORMALIZED_FLOW_COLUMNS)
        assert len(df) == 2  # two malformed rows dropped
        assert df["type"].tolist() == ["CALL", "PUT"]
        assert df["size"].tolist() == [30, 40]
        assert df["strike"].tolist() == [105.0, 95.0]
        assert df["premium"].tolist() == [3000.0, 6000.0]
        # Row 0 carries an explicit days_to_expiry=10. Row 1's dte is derived
        # from expiry 2026-06-13T00:00 vs as_of 2026-06-03T15:00 => 9.375 days,
        # rounding to 9 (a calendar-fraction-aware derive, matching the script's
        # ``round((expDate - nowTs)/86400000)``).
        assert df["dte"].tolist() == [10, 9]

    def test_normalize_then_compute_roundtrip(self) -> None:
        as_of = pd.Timestamp("2026-06-03T15:00:00Z")
        df = normalize_uw_flow(self._payload(), as_of=as_of)
        res = FlowPanel.zero_dte()  # nothing is 0DTE here
        out = res.compute(df, spot=100.0, as_of=as_of)
        assert out.metadata["kept"] == 0  # rows are 9-10 DTE, dropped by 0DTE preset
        out2 = FlowPanel().compute(df, spot=100.0, as_of=as_of)
        assert out2.metadata["kept"] == 2  # both in the 7-14 DTE default window

    def test_normalize_accepts_bare_list(self) -> None:
        as_of = pd.Timestamp("2026-06-03T15:00:00Z")
        rows = self._payload()["data"]
        df = normalize_uw_flow(rows, as_of=as_of)  # type: ignore[arg-type]
        assert len(df) == 2

    def test_normalize_bad_payload_raises(self) -> None:
        with pytest.raises(ValueError, match="must be a list"):
            normalize_uw_flow({"data": "not-a-list"}, as_of=TS)  # type: ignore[dict-item]


def test_no_lookahead_smoke_random_tape() -> None:
    """A larger random tape: as_of-invariant across many cut points."""
    rng = np.random.default_rng(20260604)
    n = 400
    base = pd.Timestamp("2026-06-03 09:30:00", tz="UTC")
    rows = []
    for i in range(n):
        rows.append(
            _row(
                typ="CALL" if rng.random() < 0.5 else "PUT",
                size=int(rng.integers(5, 200)),
                strike=float(rng.choice([90, 95, 100, 105, 110, 115])),
                dte=int(rng.integers(0, 20)),
                premium=float(rng.integers(100, 50000)),
                ts=base + pd.Timedelta(seconds=int(i * 30)),
            )
        )
    full = _frame(rows)
    for frac in (0.25, 0.5, 0.75, 1.0):
        cut = base + pd.Timedelta(seconds=int(n * 30 * frac))
        manual = full.loc[pd.to_datetime(full["timestamp"]) <= cut].reset_index(drop=True)
        res_full = FlowPanel().compute(full, spot=102.0, as_of=cut)
        res_manual = FlowPanel().compute(manual, spot=102.0, as_of=cut)
        pd.testing.assert_series_equal(res_full.values, res_manual.values)
        assert res_full.metadata["sentiment"] == res_manual.metadata["sentiment"]
