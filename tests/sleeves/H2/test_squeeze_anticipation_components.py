"""squeeze_anticipation component math vs hand vectors + the taught conjunction.

The trigger encodes the OPERATOR TESTIMONY (2026-08-07, verbatim — PROGRESS
SESSION-26 addendum 40): "I used to trade setups with the squeeze ultra with
raf pro arrow or hilo elite arrow as confirmation"; trigger: "there are
squeeze dots but if there is a bullish setup but the momentum is going down
the raf pro with ready and buy arrow would allow me to enter the position.
the squeeze ofcourse didnt fire and the opposite applies for bearish";
"Arrow already present at trigger."; "Both sides, daily charts." — as
AMENDED by addendum 40a (verbatim): "the bullish regime read (any of:
8>13>21 stack / higher-timeframe RAF /higher timer frame MomentumReversal
arrow /higher time frame HolbLohb buy arrow), and the RAF ready+buy or HiLo
Elite arrow already present. Bearish mirror. NaN". The composition is a
SIGNED INDICATOR FUNCTION over the clean-room twins (SqueezeUltra,
EmaFibStack zone_8_13_21, ReadyAimFire, HiLoElite) at their canonical DAILY
defaults; the three HTF regime legs are OPERATOR-PENDING (the twins have no
completed-period higher-timeframe branch — omitting a leg of an OR-gate
only makes the trigger STRICTER, never look-ahead). Pinned here against
hand-built oracle rows for every discrimination the testimony demands:

(a) ANTICIPATION vs FIRE — the squeeze RELEASING (dots off this bar) closes
    the window; only in-compression bars can fire.
(b) ADVERSE MOMENTUM — momentum aligned WITH the trade direction vetoes
    (the discount is load-bearing: "the momentum is going down").
(c) ARROW GATE — no RAF ready+buy and no HiLoElite arrow -> no entry
    ("Arrow already present at trigger").
(d) REGIME OR-GATE — the encoded daily EMA-stack leg alone suffices; all
    regime legs false vetoes (the pending HTF legs are excluded, never
    faked).
(e) BEARISH MIRROR — the exact sign-flipped rows score -1.
(f) NaN FAIL-CLOSED — NaN in any consumed column scores 0, never NaN
    (addendum 40a's own closing word: "NaN").

Plus the MANDATORY constructive-reachability fixture (both polarities
through the REAL twins end-to-end) and twin-fidelity checks for every
feature column. A score that cannot reach its own threshold is the #154
threshold-70 bug reborn; the reachability test makes it impossible.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.indicators.tos.ema_fib_stack import EmaFibStack, EmaFibStackParams
from optionsr.indicators.tos.hilo_elite import HiLoElite
from optionsr.indicators.tos.ready_aim_fire import ReadyAimFire
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra
from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.squeeze_anticipation.features import (
    FEATURE_COLUMNS,
    bars_since_last,
    carry_dir,
    compute_features,
)
from optionsr.sleeves.H2.squeeze_anticipation.primary_model import compose_score
from tests.sleeves.H2.test_squeeze_anticipation_truncation import _deterministic_ohlcv

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/squeeze_anticipation/spec.yaml"


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


def _trigger_frame(**overrides: list[float]) -> pd.DataFrame:
    """Hand-built feature frames for the oracle rows.

    Every trigger column defaults to the FULL BULL anticipation row (via the
    RAF permission path, HiLo arrow state absent = NaN); tests override the
    single leg under discrimination. Length is inferred from the overrides.
    """
    n = max((len(v) for v in overrides.values()), default=1)
    base: dict[str, list[float]] = {
        "squeeze_on": [1.0] * n,
        "hist_falling": [1.0] * n,
        "hist_rising": [0.0] * n,
        "regime_bull": [1.0] * n,
        "regime_bear": [0.0] * n,
        "raf_ready_buy": [1.0] * n,
        "raf_ready_sell": [0.0] * n,
        "raf_arrow_dir": [1.0] * n,
        "hilo_arrow_dir": [np.nan] * n,
    }
    base.update(overrides)
    return pd.DataFrame(base)


# --- composition: the taught conjunction, discrimination by discrimination ---
def test_compose_score_full_bull_row_fires_and_permission_or_holds() -> None:
    # The taught conjunction (addendum 40/40a): compression ON + histogram
    # falling (adverse to long) + bull regime (daily EMA-stack leg) + entry
    # permission ALREADY PRESENT — via RAF ready+buy (row 0), via HiLoElite
    # arrow alone (row 1: RAF not ready, no RAF arrow yet), and via BOTH
    # permission legs at once (row 2). No magnitude exists in the testimony
    # (LOCK-040 D6.1) — the score is the signed indicator function.
    feats = _trigger_frame(
        raf_ready_buy=[1.0, 0.0, 1.0],
        raf_arrow_dir=[1.0, np.nan, 1.0],
        hilo_arrow_dir=[np.nan, 1.0, 1.0],
    )
    assert compose_score(feats).tolist() == [1.0, 1.0, 1.0]


def test_compose_score_anticipation_vs_fire() -> None:
    # (a) "the squeeze ofcourse didnt fire": the anticipation window is
    # INSIDE compression. A bar where the dots are OFF because the squeeze
    # released THIS bar (squeeze_released rides the confirmation surface)
    # scores 0 with every other leg green; the in-compression row fires.
    feats = _trigger_frame(squeeze_on=[1.0, 0.0])
    assert compose_score(feats).tolist() == [1.0, 0.0]


def test_compose_score_adverse_momentum_is_load_bearing() -> None:
    # (b) "the momentum is going down" is the DISCOUNT: a bull row whose
    # histogram is RISING (aligned with the trade) must NOT fire — that is
    # a different (post-confirmation) trade the testimony does not teach.
    feats = _trigger_frame(
        hist_falling=[1.0, 0.0, 0.0],
        hist_rising=[0.0, 1.0, 0.0],
    )
    assert compose_score(feats).tolist() == [1.0, 0.0, 0.0]


def test_compose_score_arrow_gate() -> None:
    # (c) "Arrow already present at trigger": entry permission is RAF
    # ready+buy (ready state AT the bar and the carried arrow direction a
    # BUY) OR a HiLoElite buy arrow. Ready without a buy arrow (row 1), a
    # buy arrow without ready (row 2 — the raf_full mapping's ready state
    # is half the permission, sc >= 1), a carried SELL arrow (row 3), and
    # no permission at all (row 4) all veto.
    feats = _trigger_frame(
        raf_ready_buy=[1.0, 1.0, 0.0, 1.0, 0.0],
        raf_arrow_dir=[1.0, np.nan, 1.0, -1.0, np.nan],
        hilo_arrow_dir=[np.nan, np.nan, np.nan, np.nan, np.nan],
    )
    assert compose_score(feats).tolist() == [1.0, 0.0, 0.0, 0.0, 0.0]


def test_compose_score_regime_or_gate() -> None:
    # (d) addendum 40a's regime read is an OR-gate; the DAILY-computable
    # leg (the 8>13>21 stack) is the only encoded leg — it alone suffices
    # (row 0), and all-legs-false vetoes (row 1). The three HTF legs are
    # OPERATOR-PENDING and EXCLUDED (never faked): nothing in the feature
    # surface can stand in for them.
    feats = _trigger_frame(regime_bull=[1.0, 0.0])
    assert compose_score(feats).tolist() == [1.0, 0.0]
    for pending_leg in ("regime_htf_raf", "regime_htf_mr", "regime_htf_holb"):
        assert pending_leg not in feats.columns
        assert pending_leg not in FEATURE_COLUMNS


def test_compose_score_bearish_mirror() -> None:
    # (e) "the opposite applies for bearish" / 40a "Bearish mirror": dots ON
    # + histogram RISING (adverse to short) + bear stack + RAF ready+sell
    # (row 0) or HiLoElite sell arrow (row 1) -> -1; a bear row with
    # FALLING momentum (aligned) vetoes (row 2); a bear row without the
    # bear regime vetoes (row 3); release closes the window (row 4).
    feats = pd.DataFrame(
        {
            "squeeze_on": [1.0, 1.0, 1.0, 1.0, 0.0],
            "hist_falling": [0.0, 0.0, 1.0, 0.0, 0.0],
            "hist_rising": [1.0, 1.0, 0.0, 1.0, 1.0],
            "regime_bull": [0.0, 0.0, 0.0, 0.0, 0.0],
            "regime_bear": [1.0, 1.0, 1.0, 0.0, 1.0],
            "raf_ready_buy": [0.0, 0.0, 0.0, 0.0, 0.0],
            "raf_ready_sell": [1.0, 0.0, 1.0, 1.0, 1.0],
            "raf_arrow_dir": [-1.0, np.nan, -1.0, -1.0, -1.0],
            "hilo_arrow_dir": [np.nan, -1.0, np.nan, np.nan, np.nan],
        }
    )
    assert compose_score(feats).tolist() == [-1.0, -1.0, 0.0, 0.0, 0.0]


def test_compose_score_nan_fails_closed_every_consumed_column() -> None:
    # (f) addendum 40a's closing word is "NaN" — fail-closed ratified. One
    # row per consumed column: NaN in that column alone (with the row
    # otherwise a full trigger through the leg that consumes it) scores 0,
    # and the score itself is NEVER NaN.
    bull_cols = ("squeeze_on", "hist_falling", "regime_bull", "raf_ready_buy", "raf_arrow_dir")
    feats = _trigger_frame(hilo_arrow_dir=[np.nan] * len(bull_cols))
    for i, col in enumerate(bull_cols):
        feats.loc[i, col] = np.nan
    score = compose_score(feats)
    assert score.tolist() == [0.0] * len(bull_cols)
    assert score.notna().all()

    # The HiLo permission path: NaN hilo_arrow_dir with the RAF path also
    # absent fails closed (row 0); the bear legs mirror (rows 1-3).
    feats2 = pd.DataFrame(
        {
            "squeeze_on": [1.0, 1.0, 1.0, 1.0],
            "hist_falling": [1.0, 0.0, 0.0, 0.0],
            "hist_rising": [0.0, np.nan, 1.0, 1.0],
            "regime_bull": [1.0, 0.0, 0.0, 0.0],
            "regime_bear": [0.0, 1.0, np.nan, 1.0],
            "raf_ready_buy": [0.0, 0.0, 0.0, 0.0],
            "raf_ready_sell": [0.0, 1.0, 1.0, np.nan],
            "raf_arrow_dir": [np.nan, -1.0, -1.0, -1.0],
            "hilo_arrow_dir": [np.nan, np.nan, np.nan, np.nan],
        }
    )
    score2 = compose_score(feats2)
    assert score2.tolist() == [0.0, 0.0, 0.0, 0.0]
    assert score2.notna().all()


def test_confirmation_features_never_move_the_score() -> None:
    # LOCK-034 D2: confirmation features are meta-labeler/fade-study
    # surface, never triggers — the score is a function of the nine trigger
    # columns ALONE. Wildly varied confirmation columns (the squeeze
    # ladder/release, the raw histogram magnitude, the flagged-alternative
    # stack reading, raw arrows and their recency counters, the HiLo
    # thrust) leave a permission-less frame at 0.
    feats = pd.DataFrame(
        {
            "squeeze_on": [1.0, 1.0, 0.0, 1.0],
            "hist_falling": [1.0, 1.0, 1.0, 0.0],
            "hist_rising": [0.0, 0.0, 0.0, 1.0],
            "regime_bull": [1.0, 1.0, 1.0, 0.0],
            "regime_bear": [0.0, 0.0, 0.0, 1.0],
            "raf_ready_buy": [0.0, 1.0, 1.0, 0.0],
            "raf_ready_sell": [0.0, 0.0, 0.0, 0.0],
            "raf_arrow_dir": [np.nan, -1.0, 1.0, 1.0],
            "hilo_arrow_dir": [np.nan, np.nan, 1.0, 1.0],
            # confirmation surface, varied wildly:
            "squeeze_type": [3.0, 2.0, 0.0, 1.0],
            "squeeze_released": [0.0, 0.0, 1.0, 0.0],
            "histogram": [500.0, -500.0, 0.0, 42.0],
            "squeeze_is_bullish": [1.0, 1.0, 1.0, 0.0],
            "ema_stack_state": [1.0, 1.0, 1.0, -1.0],
            "raf_sc": [5.0, 5.0, -5.0, 0.0],
            "raf_arrow": [1.0, -1.0, 1.0, 1.0],
            "bars_since_raf_arrow": [0.0, 0.0, 0.0, 0.0],
            "hilo_arrow": [1.0, 1.0, -1.0, 1.0],
            "bars_since_hilo_arrow": [0.0, 0.0, 0.0, 0.0],
            "hilo_thrust": [1.0, 1.0, -1.0, 1.0],
        }
    )
    # Row 2 has squeeze_on 0 (released) and row 3 has aligned momentum /
    # no bull regime — every row lacks at least one trigger leg, so the
    # confirmation columns must not conjure a fire.
    assert compose_score(feats).tolist() == [0.0, 0.0, 0.0, 0.0]


# --- helper hand vectors -----------------------------------------------------
def test_carry_dir_hand_vector() -> None:
    # "Arrow already present at trigger": the carried direction of the MOST
    # RECENT signed arrow at or before the bar — parameterless (the tenx
    # holb_dir precedent; a recency window would be an un-sourced number,
    # spec header item — the raw bars_since_* counters are exposed for the
    # operator's downstream cutoff). NaN before the first arrow.
    out = carry_dir(_series([0.0, 0.0, 1.0, 0.0, -1.0, 0.0, 1.0]))
    assert out.iloc[:2].isna().all()
    assert out.iloc[2:].tolist() == [1.0, 1.0, -1.0, -1.0, 1.0]


def test_bars_since_last_hand_vector() -> None:
    out = bars_since_last(_series([0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0]))
    # NaN before the first flag; 0.0 ON a flag bar; +1 per bar after; a new
    # flag restarts the count. No window constant is applied here — the
    # arrow-recency cutoff is OPERATOR-PENDING (spec header).
    assert out.iloc[:2].isna().all()
    assert out.iloc[2:].tolist() == [0.0, 1.0, 2.0, 0.0, 1.0]


# --- the constructive fixture (the MANDATORY reachability test) --------------
def test_constructive_coil_reaches_the_threshold() -> None:
    """REACHABILITY (mandatory): the taught anatomy crosses the scalar threshold.

    The deterministic fixture's bull coil (uptrend -> tight consolidation:
    dots ON, histogram decaying, stack still bull, RAF buy-side ready with
    the buy arrow carried) produces +1 anticipation bars through the REAL
    twins end-to-end; the bear coil mirrors to -1; the breakout stretch
    (squeeze released) produces none.
    """
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.trigger_threshold == 1.0 and spec.trigger_op == ">="

    bars = _deterministic_ohlcv()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)
    score = feats["system_score"]

    long_days = feats.index[score == 1.0].tolist()
    short_days = feats.index[score == -1.0].tolist()
    assert long_days, "the bull coil must reach +1 through the real twins"
    assert short_days, "the bear coil must reach -1 through the real twins"

    # Empirically pinned anatomy (frozen, the tenx convention): the LONG
    # anticipation bars live inside the bull coil (150..229), the SHORT
    # bars inside the bear coil (480..559) — LEVEL semantics (state-based:
    # the score holds while every taught condition holds, the monster_momo
    # scan convention; one-shot-per-episode is the flagged alternative,
    # spec header item), so qualifying bars arrive in short runs.
    assert all(150 <= d <= 229 for d in long_days), long_days
    assert all(480 <= d <= 559 for d in short_days), short_days

    # The long bar is the taught anatomy via the RAF permission leg: dots
    # ON, histogram still decaying, stack bull, ready alive with the buy
    # arrow firing ON the bar — while the HiLoElite arrow state is still
    # NaN (no HiLo arrow has EVER fired), proving the RAF leg alone grants.
    probe_long = long_days[0]
    assert feats.loc[probe_long, "squeeze_on"] == 1.0
    assert feats.loc[probe_long, "hist_falling"] == 1.0
    assert feats.loc[probe_long, "regime_bull"] == 1.0
    assert feats.loc[probe_long, "raf_ready_buy"] == 1.0
    assert feats.loc[probe_long, "raf_arrow_dir"] == 1.0
    assert pd.isna(feats.loc[probe_long, "hilo_arrow_dir"])
    # The first short bar mirrors via the OTHER permission leg: the carried
    # RAF arrow still points +1 there, so the HiLoElite sell arrow ALONE
    # grants the short entry — both legs of the permission OR-gate are
    # load-bearing through the real twins.
    probe_short = short_days[0]
    assert feats.loc[probe_short, "squeeze_on"] == 1.0
    assert feats.loc[probe_short, "hist_rising"] == 1.0
    assert feats.loc[probe_short, "regime_bear"] == 1.0
    assert feats.loc[probe_short, "raf_arrow_dir"] == 1.0
    assert feats.loc[probe_short, "hilo_arrow_dir"] == -1.0

    # ANTICIPATION vs FIRE in the constructive frame: the breakout stretch
    # right after the bull coil has the squeeze RELEASED (dots off) — no
    # anticipation bar can live there.
    breakout = feats.loc[232:320]
    assert (breakout["squeeze_on"] == 0.0).all()
    assert (breakout["system_score"] == 0.0).all()
    assert feats.loc[230:236, "squeeze_released"].max() == 1.0


def test_reachability_bars_are_frozen() -> None:
    """Regression freeze of the constructive anatomy (exact fired-day sets)."""
    bars = _deterministic_ohlcv()
    feats = compute_features(bars)
    score = compose_score(feats)
    # Frozen empirically at encoding time; any drift in the twins or the
    # composition moves these sets and must be explained, not absorbed.
    assert feats.index[score == 1.0].tolist() == _FROZEN_LONG_DAYS
    assert feats.index[score == -1.0].tolist() == _FROZEN_SHORT_DAYS
    assert set(np.unique(score)) == {-1.0, 0.0, 1.0}


# Frozen fired-day sets over _deterministic_ohlcv() (pinned empirically at
# encoding time — the tenx freeze-the-anatomy convention). The single long
# day (173) fires via the RAF permission leg (ready alive since 165, buy
# arrow ON the bar, stack re-aligned at 172, dots on since 163, histogram
# still decaying) with the HiLo arrow state still NaN — and flips OFF the
# next bar when the histogram turns (LEVEL semantics). The short pair
# (502, 503) fires via the HiLoElite leg at 502 (the carried RAF arrow
# still points +1 there — the OR-gate is load-bearing) and via BOTH legs
# at 503.
_FROZEN_LONG_DAYS = [173]
_FROZEN_SHORT_DAYS = [502, 503]


# --- twin fidelity for every column ------------------------------------------
def test_feature_columns_match_the_twin_outputs() -> None:
    bars = _deterministic_ohlcv().iloc[:600].reset_index(drop=True)
    feats = compute_features(bars)

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    squeeze = SqueezeUltra().compute(df).metadata  # DAILY canonical (Length=21)
    stack = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df).metadata
    raf = ReadyAimFire().compute(df).metadata  # DAILY (ProLength=28, OB=1.2)
    hilo = HiLoElite().compute(df).metadata  # DAILY (P1=99/P2=3/P3=3, DAY table)

    def close_to(col: str, twin: pd.Series) -> None:
        np.testing.assert_allclose(
            feats[col].to_numpy(),
            twin.astype(float).to_numpy(),
            equal_nan=True,
            err_msg=col,
        )

    squeeze_type = squeeze["squeeze_type"].astype(float)
    close_to("squeeze_type", squeeze_type)
    close_to("squeeze_on", (squeeze_type >= 1.0).astype(float))
    close_to(
        "squeeze_released",
        ((squeeze_type == 0.0) & (squeeze_type.shift(1).fillna(0.0) >= 1.0)).astype(float),
    )
    close_to("histogram", squeeze["histogram"])
    hist = squeeze["histogram"].astype(float)
    close_to("hist_falling", (hist < hist.shift(1)).astype(float))
    close_to("hist_rising", (hist > hist.shift(1)).astype(float))
    close_to("squeeze_is_bullish", squeeze["is_bullish"])

    close_to("regime_bull", stack["bull_aligned"])
    close_to("regime_bear", stack["bear_aligned"])
    close_to("ema_stack_state", stack["state"])

    sc = raf["sc"].astype(float)
    close_to("raf_sc", sc)
    close_to("raf_ready_buy", (sc >= 1.0).astype(float))
    close_to("raf_ready_sell", (sc <= -1.0).astype(float))
    raf_buy = (raf["major_buy"].astype(float) == 1.0) | (raf["fire"].astype(float) == 3.0)
    raf_sell = (raf["major_sell"].astype(float) == 1.0) | (raf["fire"].astype(float) == -3.0)
    raf_arrow = raf_buy.astype(float) - raf_sell.astype(float)
    close_to("raf_arrow", raf_arrow)
    close_to("raf_arrow_dir", raf_arrow.replace(0.0, np.nan).ffill())
    close_to("bars_since_raf_arrow", bars_since_last((raf_arrow != 0.0).astype(float)))

    any_buy = hilo["any_buy"].astype(float)
    any_sell = hilo["any_sell"].astype(float)
    hilo_arrow = pd.Series(
        np.where(any_buy == 1.0, 1.0, np.where(any_sell == 1.0, -1.0, 0.0)),
        index=any_buy.index,
    )
    close_to("hilo_arrow", hilo_arrow)
    close_to("hilo_arrow_dir", hilo_arrow.replace(0.0, np.nan).ffill())
    close_to("bars_since_hilo_arrow", bars_since_last((hilo_arrow != 0.0).astype(float)))
    close_to("hilo_thrust", hilo["thrust"])


def test_constants_are_the_operative_twin_defaults() -> None:
    # LOCK-040 D6.1: the sleeve introduces NO numeric constants of its own —
    # every parameter is a component twin's canonical DAILY default (the
    # test-pinned values below), the zone_8_13_21 ribbon is the operator's
    # recorded 2026-06-09 preset decision, and the RAF ready mapping
    # (sc >= 1) is the raf_full-established sub-part reading
    # (H2/raf_full/features.py). The ONLY sleeve-level values are the
    # indicator function's own +/-1.
    from optionsr.indicators.tos.hilo_elite import HiLoEliteParams
    from optionsr.indicators.tos.ready_aim_fire import ReadyAimFireParams
    from optionsr.indicators.tos.squeeze_ultra import SqueezeUltraParams

    sq = SqueezeUltraParams()
    assert sq.length == 21
    assert (sq.ema_fast, sq.ema_mid, sq.ema_slow) == (8, 13, 21)
    assert EmaFibStackParams.zone_8_13_21().lookbacks == (8, 13, 21)
    raf = ReadyAimFireParams()
    assert raf.pro_length == 28
    assert raf.overbought_oversold == 1.2
    hilo = HiLoEliteParams()
    assert (hilo.p1, hilo.p2, hilo.p3) == (99, 3, 3)

    import optionsr.sleeves.H2.squeeze_anticipation.features as feat_mod

    module_constants = [
        name
        for name, value in vars(feat_mod).items()
        if name.isupper() and isinstance(value, int | float)
    ]
    assert module_constants == [], f"un-sourced sleeve constants: {module_constants}"


def test_empty_bars_yield_empty_features() -> None:
    empty = pd.DataFrame({c: [] for c in ("trade_date", "open", "high", "low", "close", "volume")})
    feats = compute_features(empty)
    assert len(feats) == 0
    assert list(feats.columns) == ["trade_date", *FEATURE_COLUMNS]
