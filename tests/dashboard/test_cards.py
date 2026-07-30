"""Card models: round-trip serialization (the backend <-> frontend contract)."""

from __future__ import annotations

import datetime as dt

from optionsr.dashboard.models.cards import (
    DiffMessage,
    IvCard,
    RadarRow,
    RadarSnapshot,
    SnapshotMessage,
    TechnicalCard,
    TickerDetail,
)


def test_radar_row_roundtrip() -> None:
    row = RadarRow(
        ticker="SPY",
        source="massive:adjusted",
        last_bar=dt.date(2026, 5, 29),
        close=742.72,
        squeeze_type=2,
        squeeze_label="mid",
        ideal_squeeze=True,
        tm_score=85.0,
        tm_label="Bull",
        raf_stage="aim_long",
        rs_pctile=63.6,
        range_52w_pct=91.2,
        channel_pct_21=77.3,
        pivot_prox_week=-0.0123,
        iv_rank_1y=42.0,
        iv_pctile_1y=53.0,
        regime="bull",
    )
    assert RadarRow.model_validate_json(row.model_dump_json()) == row


def test_no_data_row_defaults() -> None:
    row = RadarRow(ticker="ZZZ", no_data=True)
    assert row.close is None and row.regime is None and row.source is None
    assert row.raf_stage is None and row.channel_pct_21 is None and row.pivot_prox_week is None


def test_snapshot_and_messages_roundtrip() -> None:
    snap = RadarSnapshot(
        status="ok",
        cycle=3,
        generated_at=dt.datetime(2026, 6, 10, 12, 0, tzinfo=dt.UTC),
        cadence_seconds=60,
        universe=["SPY"],
        rows=[RadarRow(ticker="SPY")],
    )
    assert RadarSnapshot.model_validate_json(snap.model_dump_json()) == snap

    msg = SnapshotMessage(data=snap)
    parsed = SnapshotMessage.model_validate_json(msg.model_dump_json())
    assert parsed.type == "snapshot" and parsed.data.cycle == 3

    diff = DiffMessage(
        cycle=4,
        generated_at=dt.datetime(2026, 6, 10, 12, 1, tzinfo=dt.UTC),
        changed=[RadarRow(ticker="SPY", close=743.0)],
        removed=["ZZZ"],
    )
    parsed_diff = DiffMessage.model_validate_json(diff.model_dump_json())
    assert parsed_diff.type == "diff" and parsed_diff.changed[0].close == 743.0


def test_ticker_detail_composition() -> None:
    detail = TickerDetail(
        ticker="SPY",
        row=RadarRow(ticker="SPY"),
        technical=TechnicalCard(squeeze_type=1, squeeze_label="low"),
        iv=IvCard(iv30d=14.25, iv_pctile_1y=53.0),
    )
    assert TickerDetail.model_validate_json(detail.model_dump_json()) == detail


def test_rows_compare_by_value_for_diffing() -> None:
    a = RadarRow(ticker="SPY", close=1.0)
    b = RadarRow(ticker="SPY", close=1.0)
    c = RadarRow(ticker="SPY", close=2.0)
    assert a == b and a != c
