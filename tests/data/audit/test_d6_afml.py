"""Hermetic tests for d6_afml (AFML fitness).

Every seam is an in-memory fixture (no S3, no network). Each of the six checks
exercises its PASS, FAIL (with exception rows), and SKIPPED paths.
"""

from __future__ import annotations

import types
from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.audit import d6_afml as d6
from optionsr.data.audit.types import FAIL, PASS, SKIPPED, AuditContext


# --- fixtures ----------------------------------------------------------------
def _ctx(**overrides: object) -> AuditContext:
    base: dict[str, object] = dict(
        as_of="2026-07-12",
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        out_dir=Path("."),
        trading_sessions=lambda s, e: [],
        sample_tickers=25,
    )
    base.update(overrides)
    return AuditContext(**base)  # type: ignore[arg-type]


def _manifest(tickers: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        {"ticker": tickers, "yyyy": [2024] * len(tickers), "mm": [1] * len(tickers)}
    )


def _bars_panel(
    records: list[tuple[str, str, float, float]], *, tz: str | None = None
) -> pd.DataFrame:
    """(trade_date, ticker) MultiIndex panel from (date, ticker, close, volume) rows."""
    tuples = []
    for d, tk, _c, _v in records:
        ts = pd.Timestamp(d)
        if tz is not None:
            ts = ts.tz_localize(tz)
        tuples.append((ts, tk))
    idx = pd.MultiIndex.from_tuples(tuples, names=["trade_date", "ticker"])
    return pd.DataFrame(
        {"close": [c for *_, c, _ in records], "volume": [v for *_, v in records]}, index=idx
    )


def _make_load_bars(data: dict[str, list[tuple[str, float, float]]], *, tz: str | None = None):
    def load_bars(tickers: list[str], *, start: date, end: date) -> pd.DataFrame:
        records: list[tuple[str, str, float, float]] = []
        for tk in tickers:
            for d, c, v in data.get(tk, []):
                if start <= date.fromisoformat(d) <= end:
                    records.append((d, tk, c, v))
        if not records:
            return _bars_panel([])
        return _bars_panel(records, tz=tz)

    return load_bars


def _iv_frame(dates: list[str], ticker: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trade_date": pd.to_datetime(dates),
            "ticker": [ticker] * len(dates),
            "mid_iv": [0.2] * len(dates),
        }
    )


def _make_load_iv(frames: dict[tuple[str, str], pd.DataFrame]):
    def load_iv(ticker: str, dataset: str, *, start: date, end: date) -> pd.DataFrame:
        return frames.get((ticker, dataset), pd.DataFrame({"trade_date": pd.to_datetime([])}))

    return load_iv


def _cemetery(rows: dict[str, list[object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


_CEMETERY_CLEAN = {
    "trace_id": ["t1", "t2"],
    "schema_version": ["1", "1"],
    "emitted_at": ["2026-06-04T00:00:00Z", "2026-06-05T00:00:00Z"],
    "signal_id": ["S1", "S2"],
    "sleeve_id": ["sl", "sl"],
    "retirement_date": ["2026-06-04", "2026-06-05"],
    "retirement_reason": ["r", "r"],
    "moratorium_until_date": ["2027-06-04", ""],
    "triggering_detector": ["manual", "manual"],
    "s3_certificate_path": ["s3://x", "s3://y"],
}


# --- check 1: event_time_hygiene --------------------------------------------
def test_hygiene_pass_clean_frames() -> None:
    dates = ["2024-01-02", "2024-01-03"]
    ctx = _ctx(
        load_bars=_make_load_bars(
            {"SPY": [(d, 100.0, 1e6) for d in dates], "QQQ": [(d, 90.0, 1e6) for d in dates]}
        ),
        load_iv=_make_load_iv(
            {
                ("SPY", "strikes"): _iv_frame(dates, "SPY"),
                ("QQQ", "strikes"): _iv_frame(dates, "QQQ"),
                ("SPY", "iv_surface"): _iv_frame(dates, "SPY"),
                ("QQQ", "iv_surface"): _iv_frame(dates, "QQQ"),
            }
        ),
        strikes_manifest=_manifest(["SPY", "QQQ"]),
        iv_surface_manifest=_manifest(["SPY", "QQQ"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == PASS
    assert len(exc) == 0


def test_hygiene_fail_unsorted_and_duplicate_strikes() -> None:
    bad = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(["2024-01-03", "2024-01-02", "2024-01-02"]),
            "ticker": ["SPY"] * 3,
            "mid_iv": [0.2, 0.2, 0.2],
        }
    )
    ctx = _ctx(
        load_iv=_make_load_iv({("SPY", "strikes"): bad}),
        strikes_manifest=_manifest(["SPY"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == FAIL
    keys = set(exc["key"])
    assert "not_sorted" in keys
    assert "duplicate_dates" in keys


def test_hygiene_fail_tz_aware_bars() -> None:
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-01-02", 100.0, 1e6)]}, tz="America/New_York"),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == FAIL
    assert "tz_aware" in set(exc["key"])


def test_hygiene_skipped_when_no_loaders() -> None:
    result, exc = d6._check_event_time_hygiene(_ctx(load_iv=None, load_bars=None))
    assert result.status == SKIPPED
    assert len(exc) == 0
    assert "load_iv and load_bars" in result.detail


# --- check 2: barrier_gap_inventory -----------------------------------------
def _session_world(missing: range) -> tuple[list[date], dict[str, list[tuple[str, float, float]]]]:
    sessions = [ts.date() for ts in pd.bdate_range("2024-01-02", periods=20)]
    present = [d for i, d in enumerate(sessions) if i not in missing]
    data = {"AAA": [(d.isoformat(), 100.0, 1e6) for d in present]}
    return sessions, data


def test_gap_pass_report_only_short_run() -> None:
    sessions, data = _session_world(range(5, 8))  # 3 missing interior sessions
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_barrier_gap_inventory(ctx)
    assert result.status == PASS  # report-only: a run < 10 does not FAIL
    assert len(exc) == 1  # the 3-session run is inventoried
    assert exc.iloc[0]["key"] == "gap_run"


def test_gap_fail_long_run() -> None:
    sessions, data = _session_world(range(5, 15))  # 10 missing interior sessions
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_barrier_gap_inventory(ctx)
    assert result.status == FAIL
    assert len(exc) == 1
    assert "10 consecutive" in exc.iloc[0]["detail"]


def test_gap_skipped_without_load_bars() -> None:
    result, _ = d6._check_barrier_gap_inventory(_ctx(load_bars=None))
    assert result.status == SKIPPED


# --- check 3: liquid_priced_computable --------------------------------------
def test_computable_pass() -> None:
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == PASS
    assert len(exc) == 0


def test_computable_fail_all_nan_close() -> None:
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", float("nan"), 1e6)]}),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == FAIL
    assert len(exc) == 1
    assert "close" in exc.iloc[0]["detail"]


def test_computable_skipped_without_load_bars() -> None:
    result, _ = d6._check_liquid_priced_computable(_ctx(load_bars=None))
    assert result.status == SKIPPED


# --- check 4: trial_manifest_integrity --------------------------------------
def test_trial_manifest_pass() -> None:
    manifest = {"n": 3, "history": [{"n": 1}, {"n": 2}, {"n": 3}]}
    result, exc = d6._check_trial_manifest_integrity(_ctx(trial_manifest=manifest))
    assert result.status == PASS
    assert len(exc) == 0


def test_trial_manifest_fail_count_mismatch() -> None:
    manifest = {"n": 1, "history": [{"n": 1}, {"n": 2}]}
    result, exc = d6._check_trial_manifest_integrity(_ctx(trial_manifest=manifest))
    assert result.status == FAIL
    assert "count_mismatch" in set(exc["key"])


def test_trial_manifest_skipped_when_none() -> None:
    result, _ = d6._check_trial_manifest_integrity(_ctx(trial_manifest=None))
    assert result.status == SKIPPED


# --- check 5: cemetery_integrity --------------------------------------------
def test_cemetery_pass() -> None:
    result, exc = d6._check_cemetery_integrity(_ctx(cemetery=_cemetery(dict(_CEMETERY_CLEAN))))
    assert result.status == PASS
    assert len(exc) == 0


def test_cemetery_fail_dup_null_and_bad_moratorium() -> None:
    rows = {
        "trace_id": ["t1", "t2", "t3"],
        "schema_version": ["1", "1", "1"],
        "emitted_at": ["2026-01-01T00:00:00Z"] * 3,
        "signal_id": ["S1", "S1", None],
        "sleeve_id": ["sl", "sl", "sl"],
        "retirement_date": ["2026-01-01", "2026-01-01", "2026-01-02"],
        "retirement_reason": ["r", "r", "r"],
        "moratorium_until_date": ["2027-01-01", "", "notadate"],
        "triggering_detector": ["manual", "manual", "manual"],
        "s3_certificate_path": ["s3://a", "s3://b", "s3://c"],
    }
    result, exc = d6._check_cemetery_integrity(_ctx(cemetery=_cemetery(rows)))
    assert result.status == FAIL
    keys = set(exc["key"])
    assert {"duplicate", "null_signal_id", "unparseable_moratorium"} <= keys


def test_cemetery_fail_missing_required_column() -> None:
    frame = _cemetery(dict(_CEMETERY_CLEAN)).drop(columns=["moratorium_until_date"])
    result, exc = d6._check_cemetery_integrity(_ctx(cemetery=frame))
    assert result.status == FAIL
    assert "missing_column" in set(exc["key"])


def test_cemetery_skipped_when_none() -> None:
    result, _ = d6._check_cemetery_integrity(_ctx(cemetery=None))
    assert result.status == SKIPPED


# --- check 6: alias_registry_honored ----------------------------------------
def test_alias_pass_real_fold() -> None:
    # Exercises the REAL P1.4 producer: the synthetic cores row must fold to the
    # canonical iv_surface key and nothing else.
    result, exc = d6._check_alias_registry_honored(_ctx())
    assert result.status == PASS
    assert len(exc) == 0
    assert "('iv_surface', 'atm_iv_30d', 'gt')" in result.measured


def test_alias_fail_when_raw_key_survives(monkeypatch) -> None:
    fake = types.SimpleNamespace(
        occupied_column_keys=lambda ids, *, generated_registry: {("cores", "atm_iv_30d", "gt")}
    )
    monkeypatch.setattr(d6.importlib, "import_module", lambda name: fake)
    result, exc = d6._check_alias_registry_honored(_ctx())
    assert result.status == FAIL
    keys = set(exc["key"])
    assert "raw_key_present" in keys
    assert "missing_canonical" in keys


def test_alias_skipped_on_import_error(monkeypatch) -> None:
    def _boom(name: str):
        raise ImportError("no module")

    monkeypatch.setattr(d6.importlib, "import_module", _boom)
    result, _ = d6._check_alias_registry_honored(_ctx())
    assert result.status == SKIPPED


# --- driver: run() wires all six --------------------------------------------
def test_run_all_pass_clean_world() -> None:
    dates = [ts.date() for ts in pd.bdate_range("2024-06-03", periods=4)]
    iso = [d.isoformat() for d in dates]
    ctx = _ctx(
        start=dates[0],
        end=dates[-1],
        trading_sessions=lambda s, e: [d for d in dates if s <= d <= e],
        load_bars=_make_load_bars({"AAA": [(d, 100.0, 1e6) for d in iso]}),
        load_iv=_make_load_iv(
            {
                ("AAA", "strikes"): _iv_frame(iso, "AAA"),
                ("AAA", "iv_surface"): _iv_frame(iso, "AAA"),
            }
        ),
        strikes_manifest=_manifest(["AAA"]),
        iv_surface_manifest=_manifest(["AAA"]),
        trial_manifest={"n": 2, "history": [{"n": 1}, {"n": 2}]},
        cemetery=_cemetery(dict(_CEMETERY_CLEAN)),
    )
    dim = d6.run(ctx)
    assert dim.dimension == "d6_afml"
    assert len(dim.checks) == 6
    assert dim.status == PASS
    assert len(dim.exceptions) == 0
