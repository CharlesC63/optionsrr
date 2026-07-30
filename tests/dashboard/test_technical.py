"""technical agent: indicator sub-part exposure on synthetic frames."""

from __future__ import annotations

import pandas as pd
import pytest

from optionsr.dashboard.backend.agents.technical import (
    MIN_BARS,
    _raf_stage,
    compute_all,
    compute_technical,
)
from optionsr.dashboard.models.cards import SQUEEZE_LABELS
from optionsr.indicators.price_channels import PriceChannels

TM_LABEL_DOMAIN = {"Max Bull", "Bull", "Neutral_Up", "Neutral", "Neutral_Dn", "Bear", "Max Bear"}


def test_uptrend_card_exposes_all_subparts(uptrend_300: pd.DataFrame) -> None:
    card = compute_technical(uptrend_300)
    # SqueezeUltra
    assert card.squeeze_type in {0, 1, 2, 3}
    assert card.squeeze_label == SQUEEZE_LABELS[card.squeeze_type]
    assert isinstance(card.ideal_squeeze, bool)
    assert card.squeeze_histogram is not None
    # TrueMomentumScore (300 bars > sma200 warmup)
    assert card.tm_score is not None
    assert card.tm_label in TM_LABEL_DOMAIN
    # ReadyAimFire
    assert card.raf_fire in {-3, 0, 3}
    assert card.raf_sc is not None
    assert card.raf_stage is not None
    assert isinstance(card.raf_major_buy, bool)
    assert isinstance(card.raf_major_sell, bool)
    # TenXBars
    assert card.tenx_state in {"green", "yellow", "red"}
    assert card.tenx_adx is not None and card.tenx_adx >= 0
    # HiLoElite (300 bars > p1=99 warmup)
    assert card.hilo_band is not None and 0 <= card.hilo_band <= 15
    assert card.hilo_thrust in {-1, 0, 1}
    # PriceChannels
    assert card.channel_pct_21 is not None and 0.0 <= card.channel_pct_21 <= 100.0
    # TSP extras
    assert card.maec_efficiency_ratio is not None
    assert card.ma_stack_state in {-1.0, 0.0, 1.0}


def test_uptrend_reads_bullish(uptrend_300: pd.DataFrame, downtrend_300: pd.DataFrame) -> None:
    up = compute_technical(uptrend_300)
    down = compute_technical(downtrend_300)
    assert up.tm_score is not None and down.tm_score is not None
    assert up.tm_score > down.tm_score
    assert up.tenx_state == "green"
    assert down.tenx_state == "red"


def test_channel_pct_pins_to_indicator(uptrend_300: pd.DataFrame) -> None:
    card = compute_technical(uptrend_300)
    expected = PriceChannels().compute(uptrend_300).metadata["pct_21"].iloc[-1]
    assert card.channel_pct_21 == pytest.approx(float(expected))
    # An uptrend closes in the upper half of its own trailing 21-bar channel.
    assert card.channel_pct_21 > 50.0


def test_short_frame_yields_empty_card(uptrend_300: pd.DataFrame) -> None:
    card = compute_technical(uptrend_300.iloc[: MIN_BARS - 1])
    assert card.squeeze_type is None
    assert card.tm_score is None
    assert card.channel_pct_21 is None


def test_compute_all_survives_a_bad_frame(uptrend_300: pd.DataFrame) -> None:
    bad = pd.DataFrame({"close": [1.0, 2.0]})  # missing ohlcv columns
    cards = compute_all({"GOOD": uptrend_300, "BAD": bad})
    assert set(cards) == {"GOOD", "BAD"}
    assert cards["GOOD"].squeeze_type is not None
    assert cards["BAD"].squeeze_type is None  # degraded, not raised


def test_raf_stage_derivation() -> None:
    assert _raf_stage(3, 2.0) == "fire_long"
    assert _raf_stage(-3, -2.0) == "fire_short"
    assert _raf_stage(0, 1.5) == "aim_long"
    assert _raf_stage(0, -1.5) == "aim_short"
    assert _raf_stage(0, 0.5) == "ready_long"
    assert _raf_stage(0, -0.5) == "ready_short"
    assert _raf_stage(0, 0.0) == "idle"
    assert _raf_stage(None, 1.0) is None
