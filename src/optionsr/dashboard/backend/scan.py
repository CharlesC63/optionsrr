"""Scan engine: one synchronous pass of the three agents over the universe.

Pure function of (config, local caches) -> (rows, details, errors). The
orchestrator loop in ``main.py`` runs this in a thread executor each cycle;
tests call it (or inject a fake) directly.
"""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass, field

from optionsr.dashboard.backend.agents import market_data, radar, technical
from optionsr.dashboard.backend.config import ScanConfig
from optionsr.dashboard.models.cards import RadarRow, TickerDetail

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScanResult:
    """Output of one scan cycle."""

    rows: list[RadarRow]
    details: dict[str, TickerDetail]
    errors: list[str] = field(default_factory=list)


def run_scan(config: ScanConfig, *, today: dt.date | None = None) -> ScanResult:
    """Load bars + IV, run the indicator batch, assemble radar rows."""
    end = today or dt.date.today()
    start = end - dt.timedelta(days=config.lookback_days)
    universe = list(config.universe)
    errors: list[str] = []

    try:
        histories = market_data.load_bar_histories(
            universe, start=start, end=end, cache_root=config.cache_root
        )
    except Exception as exc:
        logger.exception("bar load failed")
        histories = {}
        errors.append(f"bars: {exc}")

    try:
        ivs = market_data.load_iv_metrics(universe, cores_root=config.orats_cores_root)
    except Exception as exc:
        logger.exception("iv load failed")
        ivs = {}
        errors.append(f"iv: {exc}")

    frames = {ticker: history.frame for ticker, history in histories.items()}
    technicals = technical.compute_all(frames)
    rows = radar.build_rows(universe, histories, technicals, ivs, benchmark=config.benchmark)

    details = {
        row.ticker: TickerDetail(
            ticker=row.ticker,
            row=row,
            technical=technicals.get(row.ticker),
            iv=ivs.get(row.ticker),
        )
        for row in rows
    }
    return ScanResult(rows=rows, details=details, errors=errors)
