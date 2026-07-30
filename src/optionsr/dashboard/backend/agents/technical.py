"""Technical agent: batch pass of the clean-room indicator layer per ticker.

Runs exactly the system-relevant indicators (5 TOS + 2 cheap TSP + the
layupSAT ``PriceChannels``) over each ticker's daily frame and exposes the
chartered sub-parts at the last bar: ``squeeze_type`` / ``is_ideal``
(SqueezeUltra), TM ``total_score`` + ``total_score_label``
(TrueMomentumScore), RAF ``fire``/``sc``/major flags (ReadyAimFire —
ready/aim are DERIVED from the ``sc`` setup counter; the indicator has no
literal ready/aim keys), TenX ``color`` state (TenXBars), the HiLo
``ob_os_band``/``thrust`` (HiLoElite), and the 21-bar channel-%
(``pct_21``, PriceChannels).

Imports come from ``optionsr.indicators.tos`` / ``.tsp`` — never the frozen
legacy package root (same-named superseded classes live there) — with one
recorded exception: ``optionsr.indicators.price_channels`` (the LOCK-034 D9
gap-closure roster addition) is plainly-named with no superseded twin and is
re-exported by neither sub-package, so its submodule is imported directly.
Frames must carry a real DatetimeIndex: TrueMomentumScore silently degrades
to per-bar pseudo-weeks on any other index type.
"""

from __future__ import annotations

import logging

import pandas as pd

from optionsr.dashboard.models.cards import SQUEEZE_LABELS, TechnicalCard
from optionsr.indicators.price_channels import PriceChannels
from optionsr.indicators.tos import (
    HiLoElite,
    ReadyAimFire,
    SqueezeUltra,
    TenXBars,
    TrueMomentumScore,
)
from optionsr.indicators.tsp import Maec, MaLines

logger = logging.getLogger(__name__)

#: Below this many bars the loop-heavy indicators are all warmup; skip.
MIN_BARS = 30

_TENX_STATE = {1.0: "green", -1.0: "red", 0.0: "yellow"}


def _last_float(series: pd.Series | None) -> float | None:
    if series is None or len(series) == 0:
        return None
    value = series.iloc[-1]
    if pd.isna(value):
        return None
    return float(value)


def _last_int(series: pd.Series | None) -> int | None:
    value = _last_float(series)
    return None if value is None else int(value)


def _last_bool(series: pd.Series | None) -> bool | None:
    value = _last_float(series)
    return None if value is None else bool(value)


def _raf_stage(fire: int | None, sc: float | None) -> str | None:
    """Derive the Ready/Aim/Fire stage from the fire pulse + setup counter.

    Convention (documented, not an indicator key): ``sc`` accumulates stacked
    setups — positive long-side, negative short-side; ``|sc| > 1`` is the aim
    gate the fire condition itself uses.
    """
    if fire is None or sc is None:
        return None
    if fire >= 3:
        return "fire_long"
    if fire <= -3:
        return "fire_short"
    if sc > 1:
        return "aim_long"
    if sc < -1:
        return "aim_short"
    if sc > 0:
        return "ready_long"
    if sc < 0:
        return "ready_short"
    return "idle"


def compute_technical(frame: pd.DataFrame) -> TechnicalCard:
    """One ticker's last-bar sub-part readout (NaN warmup values -> None)."""
    if len(frame) < MIN_BARS:
        return TechnicalCard()

    squeeze = SqueezeUltra().compute(frame)
    tms = TrueMomentumScore().compute(frame)
    raf = ReadyAimFire().compute(frame)
    tenx = TenXBars().compute(frame)
    hilo = HiLoElite().compute(frame)
    maec = Maec().compute(frame)
    ma_lines = MaLines().compute(frame)
    channels = PriceChannels().compute(frame)

    squeeze_type = _last_int(squeeze.metadata["squeeze_type"])
    raf_fire = _last_int(raf.metadata["fire"])
    raf_sc = _last_float(raf.metadata["sc"])

    # Gate the label on the score: TrueMomentumScore maps a NaN warmup score
    # to "Neutral", which must not render as a real reading.
    tm_score = _last_float(tms.metadata["total_score"])
    tm_label_series = tms.metadata["total_score_label"]
    tm_label = None
    if tm_score is not None and len(tm_label_series) and isinstance(tm_label_series.iloc[-1], str):
        tm_label = tm_label_series.iloc[-1]

    tenx_color = _last_float(tenx.metadata["color"])

    return TechnicalCard(
        squeeze_type=squeeze_type,
        squeeze_label=SQUEEZE_LABELS.get(squeeze_type) if squeeze_type is not None else None,
        ideal_squeeze=_last_bool(squeeze.metadata["is_ideal"]),
        squeeze_histogram=_last_float(squeeze.metadata["histogram"]),
        tm_score=tm_score,
        tm_label=tm_label,
        raf_fire=raf_fire,
        raf_sc=raf_sc,
        raf_stage=_raf_stage(raf_fire, raf_sc),
        raf_major_buy=_last_bool(raf.metadata["major_buy"]),
        raf_major_sell=_last_bool(raf.metadata["major_sell"]),
        tenx_state=_TENX_STATE.get(tenx_color) if tenx_color is not None else None,
        tenx_adx=_last_float(tenx.metadata["adx"]),
        hilo_band=_last_float(hilo.metadata["ob_os_band"]),
        hilo_thrust=_last_int(hilo.metadata["thrust"]),
        channel_pct_21=_last_float(channels.metadata["pct_21"]),
        maec_efficiency_ratio=_last_float(maec.values),
        ma_stack_state=_last_float(ma_lines.values),
    )


def compute_all(frames: dict[str, pd.DataFrame]) -> dict[str, TechnicalCard]:
    """Batch the scan universe; one ticker's failure never kills the cycle."""
    out: dict[str, TechnicalCard] = {}
    for ticker, frame in frames.items():
        try:
            out[ticker] = compute_technical(frame)
        except Exception:
            logger.exception("technical compute failed for %s", ticker)
            out[ticker] = TechnicalCard()
    return out
