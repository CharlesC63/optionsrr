"""Pydantic card models — the backend <-> frontend contract (PR-DASH-01).

Every value shown by the dashboard comes from the clean-room indicator layer
or the local lake caches; the scanner never shows a number the research stack
cannot reproduce (`docs/architecture/discretionary_support.md`). These models
are dashboard-internal (not cross-group): they do NOT live in
``optionsr/contracts.py`` and carry no ``@stable_contract``.
"""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

#: ``squeeze_type`` int8 domain -> human label (SqueezeUltra tiers; 2 = the
#: "Mid" tier that the ideal-squeeze arrow requires).
SQUEEZE_LABELS: dict[int, str] = {0: "none", 1: "low", 2: "mid", 3: "high"}

#: Ready/Aim/Fire staging derived from RAF metadata (there is no literal
#: "ready"/"aim" key — the stage lives in the ``sc`` setup counter; ``fire``
#: is the +-3 pulse).
RafStage = Literal[
    "idle", "ready_long", "aim_long", "fire_long", "ready_short", "aim_short", "fire_short"
]

TenXState = Literal["green", "yellow", "red"]

RegimeTag = Literal["bull", "bear", "mixed", "unknown"]


class IvCard(BaseModel):
    """ORATS-derived IV snapshot for one ticker (cache-only, EOD)."""

    model_config = ConfigDict(frozen=True)

    asof: dt.date | None = None
    iv30d: float | None = Field(default=None, description="ATM 30d IV, vendor percent units")
    iv_pctile_1y: float | None = Field(
        default=None, description="Vendor 1y IV percentile, 0-100 (cores ivPctile1y)"
    )
    iv_rank_1y: float | None = Field(
        default=None,
        description="Min-max rank of iv30d over the trailing ~252 cached sessions, 0-100",
    )
    source: str = "orats:hist-eod-cores"


class TechnicalCard(BaseModel):
    """Last-bar readout of the system-relevant indicator sub-parts."""

    model_config = ConfigDict(frozen=True)

    # SqueezeUltra
    squeeze_type: int | None = Field(default=None, description="0 none / 1 low / 2 mid / 3 high")
    squeeze_label: str | None = None
    ideal_squeeze: bool | None = Field(
        default=None, description="SqueezeUltra is_ideal (bullish + sloping up + mid tier)"
    )
    squeeze_histogram: float | None = None
    # TrueMomentumScore
    tm_score: float | None = Field(default=None, description="TM TotalScore, ~[-100, +100]")
    tm_label: str | None = Field(default=None, description="Max Bull .. Max Bear ladder")
    # ReadyAimFire
    raf_fire: int | None = Field(default=None, description="-3 sell-fire / 0 / +3 buy-fire")
    raf_sc: float | None = Field(default=None, description="RAF setup counter (ready/aim source)")
    raf_stage: RafStage | None = None
    raf_major_buy: bool | None = None
    raf_major_sell: bool | None = None
    # TenXBars
    tenx_state: TenXState | None = None
    tenx_adx: float | None = None
    # HiLoElite
    hilo_band: float | None = Field(default=None, description="ob_os_band ladder count, 0-15")
    hilo_thrust: int | None = Field(default=None, description="sticky thrust direction, -1/0/+1")
    # PriceChannels (layupSAT plainly-named roster addition, LOCK-034 D9)
    channel_pct_21: float | None = Field(
        default=None, description="Channel-%: close inside the trailing 21-bar channel, 0-100"
    )
    # Cheap TSP extras (detail pane only)
    maec_efficiency_ratio: float | None = None
    ma_stack_state: float | None = Field(default=None, description="MaLines stack, -1/0/+1")


class RadarRow(BaseModel):
    """One row of the radar table (SqueezeUltra-radar style)."""

    model_config = ConfigDict(frozen=True)

    ticker: str
    no_data: bool = False
    source: str | None = Field(default=None, description="bars source, e.g. massive:adjusted")
    last_bar: dt.date | None = None
    close: float | None = None
    squeeze_type: int | None = None
    squeeze_label: str | None = None
    ideal_squeeze: bool | None = None
    tm_score: float | None = None
    tm_label: str | None = None
    raf_stage: RafStage | None = Field(
        default=None, description="Ready/Aim/Fire stage derived from the fire pulse + sc counter"
    )
    rs_pctile: float | None = Field(
        default=None,
        description="Cross-sectional percentile (0-100) of trailing-63d return vs SPY",
    )
    range_52w_pct: float | None = Field(
        default=None, description="Position in the trailing-252d low/high channel, 0-100"
    )
    channel_pct_21: float | None = Field(
        default=None, description="layupSAT channel-%: close inside the trailing 21-bar channel"
    )
    pivot_prox_week: float | None = Field(
        default=None,
        description=(
            "Signed (close - nearest WEEK Quant-Pivot level of {h1,h2,l1,l2}) / close; "
            "raw continuous ratio, no banding (any cutoff is operator-set, LOCK-040 D6.1)"
        ),
    )
    iv_rank_1y: float | None = None
    iv_pctile_1y: float | None = None
    regime: RegimeTag | None = None


class TickerDetail(BaseModel):
    """Per-ticker detail pane payload."""

    model_config = ConfigDict(frozen=True)

    ticker: str
    row: RadarRow
    technical: TechnicalCard | None = None
    iv: IvCard | None = None


class RadarSnapshot(BaseModel):
    """Full radar state pushed on WS connect and served by REST."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "dash-01"
    status: Literal["warming", "ok", "error"] = "warming"
    cycle: int = 0
    generated_at: dt.datetime | None = None
    cadence_seconds: int = 60
    universe: list[str] = Field(default_factory=list)
    rows: list[RadarRow] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class SnapshotMessage(BaseModel):
    """WS envelope: full snapshot (sent on connect and after each reconnect)."""

    model_config = ConfigDict(frozen=True)

    type: Literal["snapshot"] = "snapshot"
    data: RadarSnapshot


class DiffMessage(BaseModel):
    """WS envelope: rows that changed since the previous scan cycle."""

    model_config = ConfigDict(frozen=True)

    type: Literal["diff"] = "diff"
    cycle: int
    generated_at: dt.datetime
    status: Literal["ok", "error"] = "ok"
    changed: list[RadarRow] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
