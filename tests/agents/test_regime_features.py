"""Tests for ``optionsr.agents.regime_features`` (LOCK-046).

End-to-end on a small synthetic Massive-indices panel (injected via ``loader``,
so no S3/network). Asserts the snapshot is well-formed, the calendar matches the
deterministic helper, the optional classifier read-through behaves, and the
atomic writer produces a file that round-trips through
``RegimeSnapshot.model_validate_json``.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.agents.regime_features import (
    DEFAULT_SYMBOLS,
    build_snapshot,
    write_snapshot,
)
from optionsr.contracts import RegimeSnapshot, RegimeState
from optionsr.data.regime_calendar import build_calendar

_AS_OF = dt.date(2024, 8, 15)
_BASE_LEVEL = {
    "^SPX": 5000.0,
    "^NDX": 17000.0,
    "^RUT": 2000.0,
    "^VIX9D": 14.0,
    "^VIX": 15.0,
    "^VIX3M": 16.0,
    "^VIX6M": 17.0,
    "^VVIX": 90.0,
    "^SKEW": 140.0,
}


def _panel(symbols: Iterable[str] = DEFAULT_SYMBOLS, *, n: int = 320) -> pd.DataFrame:
    """A ``(trade_date, ticker)`` panel with a ``close`` column, ending on _AS_OF."""
    dates = pd.bdate_range(end=pd.Timestamp(_AS_OF), periods=n)
    frames: list[pd.DataFrame] = []
    for sym in symbols:
        level = _BASE_LEVEL[sym]
        walk = level * (1.0 + 0.001 * np.sin(np.arange(n) / 5.0) + 0.0004 * np.arange(n) / n)
        frames.append(
            pd.DataFrame({"trade_date": dates, "ticker": sym, "close": walk, "volume": 0})
        )
    if not frames:
        # Mirror the lake's empty-panel shape for the degraded-lake case.
        empty_index = pd.MultiIndex.from_arrays(
            [
                pd.DatetimeIndex([], name="trade_date"),
                pd.Index([], dtype=object, name="ticker"),
            ],
            names=["trade_date", "ticker"],
        )
        return pd.DataFrame(index=empty_index, columns=["close", "volume"])
    return pd.concat(frames, ignore_index=True).set_index(["trade_date", "ticker"]).sort_index()


def _loader_for(panel: pd.DataFrame):
    def _loader(symbols, start, end, **_kwargs) -> pd.DataFrame:
        level = panel.index.get_level_values("trade_date")
        mask = (level >= pd.Timestamp(start)) & (level <= pd.Timestamp(end))
        return panel.loc[mask]

    return _loader


def _classifier() -> RegimeState:
    return RegimeState(
        as_of=dt.datetime(2024, 8, 15, tzinfo=dt.UTC),
        regime_label="high_vol",
        probabilities={
            "trend_up": 0.05,
            "trend_down": 0.10,
            "chop": 0.15,
            "high_vol": 0.60,
            "crisis": 0.10,
        },
        hmm_likelihood=-1.0,
        lgbm_auc=0.72,
        agreement=0.81,
    )


def test_build_snapshot_is_well_formed() -> None:
    snap = build_snapshot(_AS_OF, loader=_loader_for(_panel()))
    assert isinstance(snap, RegimeSnapshot)
    assert snap.schema_version == "1.0.0"
    assert snap.features.trend.available is True
    assert snap.features.vol.available is True
    assert snap.features.skew.available is True
    # gamma is always the unavailable stub in v1.
    assert snap.features.gamma.available is False
    assert snap.features.gamma.value is None
    # Calendar is the deterministic helper for as_of.
    assert snap.calendar == build_calendar(_AS_OF)


def test_build_snapshot_without_classifier_leaves_label_none() -> None:
    snap = build_snapshot(_AS_OF, loader=_loader_for(_panel()))
    assert snap.classifier_label is None
    assert snap.classifier_distribution is None


def test_build_snapshot_reads_through_classifier() -> None:
    snap = build_snapshot(_AS_OF, loader=_loader_for(_panel()), classifier=_classifier)
    assert snap.classifier_label == "high_vol"
    assert snap.classifier_distribution is not None
    assert snap.classifier_distribution["high_vol"] == 0.60


def test_build_snapshot_degrades_when_lake_empty() -> None:
    empty = _panel(symbols=[])  # no rows
    snap = build_snapshot(_AS_OF, loader=_loader_for(empty))
    assert snap.features.trend.available is False
    assert snap.features.vol.available is False
    assert snap.features.skew.available is False


def test_write_snapshot_round_trips(tmp_path: Path) -> None:
    snap = build_snapshot(_AS_OF, loader=_loader_for(_panel()), classifier=_classifier)
    runtime_dir = tmp_path / "logs" / "runtime"  # exercises parents=True creation
    out = write_snapshot(snap, runtime_dir=runtime_dir)

    assert out == runtime_dir / "regime-state.json"
    assert out.is_file()
    # Valid, indented JSON.
    text = out.read_text(encoding="utf-8")
    assert json.loads(text)
    assert "\n  " in text  # indent=2
    # Round-trips back to an equal model.
    assert RegimeSnapshot.model_validate_json(text) == snap
    # Atomic write left no temp files behind.
    assert [p.name for p in runtime_dir.iterdir()] == ["regime-state.json"]


def test_write_snapshot_overwrites_atomically(tmp_path: Path) -> None:
    runtime_dir = tmp_path / "runtime"
    first = build_snapshot(_AS_OF, loader=_loader_for(_panel()))
    write_snapshot(first, runtime_dir=runtime_dir)
    second = build_snapshot(_AS_OF, loader=_loader_for(_panel()), classifier=_classifier)
    out = write_snapshot(second, runtime_dir=runtime_dir)
    reloaded = RegimeSnapshot.model_validate_json(out.read_text(encoding="utf-8"))
    assert reloaded.classifier_label == "high_vol"
    assert list(runtime_dir.iterdir()) == [out]


def test_write_snapshot_atomic_overwrite_leaves_no_tmp_residue(tmp_path: Path) -> None:
    """os.replace overwrite semantics: two writes with the same as_of leave no
    temp residue, and the final file content equals the second write exactly."""
    runtime_dir = tmp_path / "runtime"
    first = build_snapshot(_AS_OF, loader=_loader_for(_panel()))
    write_snapshot(first, runtime_dir=runtime_dir)
    second = build_snapshot(_AS_OF, loader=_loader_for(_panel()), classifier=_classifier)
    out = write_snapshot(second, runtime_dir=runtime_dir)
    assert list(runtime_dir.glob("*.tmp")) == []  # no temp file left behind
    assert list(runtime_dir.iterdir()) == [out]  # only the final artifact remains
    assert RegimeSnapshot.model_validate_json(out.read_text(encoding="utf-8")) == second
