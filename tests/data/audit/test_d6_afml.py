"""Hermetic tests for d6_afml (AFML fitness).

Every seam is an in-memory fixture (no S3, no network). Each of the six checks
exercises its PASS, FAIL (with exception rows), and SKIPPED paths.
"""

from __future__ import annotations

import inspect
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


def _chain_frame(dates: list[str], ticker: str, *, tz: str | None = None) -> pd.DataFrame:
    """Realistic chain frame: per date, 3 strikes x 2 types x 2 expiries (12 rows).

    trade_date repeats by construction — the PK is (trade_date, expir_date,
    strike, option_type) — exactly like the ORATS strikes / iv_surface lakes.
    Rows are emitted date-block by date-block in the order ``dates`` is given,
    so passing dates out of order yields out-of-order sessions after aggregation.
    """
    records: list[tuple[str, str, float, str]] = []
    for d in dates:
        for expir in ("2024-06-21", "2024-09-20"):
            for strike in (95.0, 100.0, 105.0):
                for opt_type in ("C", "P"):
                    records.append((d, expir, strike, opt_type))
    frame = pd.DataFrame(records, columns=["trade_date", "expir_date", "strike", "option_type"])
    stamped = pd.to_datetime(frame["trade_date"])
    if tz is not None:
        stamped = stamped.dt.tz_localize(tz)
    frame["trade_date"] = stamped
    frame["ticker"] = ticker
    frame["mid_iv"] = 0.2
    return frame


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


def test_hygiene_pass_healthy_multi_strike_chain() -> None:
    # BLOCKER #1 pin: chain frames repeat trade_date by construction (PK
    # includes expir/strike/type). A healthy live chain — 3 strikes x 2 types
    # x 2 expiries on each of several sorted dates — MUST pass; the old
    # per-raw-row uniqueness assertion failed every healthy run.
    dates = ["2024-01-02", "2024-01-03", "2024-01-04"]
    ctx = _ctx(
        load_iv=_make_load_iv(
            {
                ("SPY", "strikes"): _chain_frame(dates, "SPY"),
                ("SPY", "iv_surface"): _chain_frame(dates, "SPY"),
            }
        ),
        strikes_manifest=_manifest(["SPY"]),
        iv_surface_manifest=_manifest(["SPY"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == PASS
    assert len(exc) == 0


def test_hygiene_chain_fail_out_of_order_sessions_without_duplicate_noise() -> None:
    # Sessions out of order AFTER aggregation still fail — and the repeated
    # per-row trade_date must NOT be reported as duplicate_dates for chains.
    bad = _chain_frame(["2024-01-04", "2024-01-02", "2024-01-03"], "SPY")
    ctx = _ctx(
        load_iv=_make_load_iv({("SPY", "strikes"): bad}),
        strikes_manifest=_manifest(["SPY"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == FAIL
    keys = set(exc["key"])
    assert "not_sorted" in keys
    assert "duplicate_dates" not in keys


def test_hygiene_chain_fail_tz_aware_column() -> None:
    bad = _chain_frame(["2024-01-02", "2024-01-03"], "SPY", tz="America/New_York")
    ctx = _ctx(
        load_iv=_make_load_iv({("SPY", "iv_surface"): bad}),
        iv_surface_manifest=_manifest(["SPY"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == FAIL
    assert "tz_aware" in set(exc["key"])


def test_hygiene_fail_duplicate_bars() -> None:
    # Per-bar uniqueness is KEPT for bars: two bars on one session is a fault.
    ctx = _ctx(
        load_bars=_make_load_bars(
            {"AAA": [("2024-01-02", 100.0, 1e6), ("2024-01-02", 101.0, 1e6)]}
        ),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == FAIL
    assert "duplicate_dates" in set(exc["key"])


def test_hygiene_fail_unsorted_bars() -> None:
    bad = pd.DataFrame(
        {
            "trade_date": pd.to_datetime(["2024-01-03", "2024-01-02"]),
            "ticker": ["AAA"] * 2,
            "close": [100.0, 99.0],
            "volume": [1e6, 1e6],
        }
    )
    ctx = _ctx(
        load_bars=lambda tickers, *, start, end: bad,
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_event_time_hygiene(ctx)
    assert result.status == FAIL
    assert "not_sorted" in set(exc["key"])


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


def test_gap_fail_long_run_with_raw_proven_loss() -> None:
    # A 10-session missing run whose probe days ARE in the raw vendor day
    # files: provable lake loss -> FAIL (inventory row + loss rows).
    sessions, data = _session_world(range(5, 15))  # 10 missing interior sessions
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
        raw_day_tickers=lambda day: {"AAA"},
    )
    result, exc = d6._check_barrier_gap_inventory(ctx)
    assert result.status == FAIL
    keys = set(exc["key"])
    assert "gap_run" in keys
    assert "raw_present_derived_missing" in keys
    assert any("10 consecutive" in d for d in exc["detail"])


def test_gap_long_run_vendor_absent_passes() -> None:
    # The same 10-session run, but the raw day files never carry the ticker:
    # a vendor no-trade run (the run-1 AACIU/AAAP class) — inventoried, PASS.
    sessions, data = _session_world(range(5, 15))
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
        raw_day_tickers=lambda day: set(),
    )
    result, exc = d6._check_barrier_gap_inventory(ctx)
    assert result.status == PASS
    assert set(exc["key"]) == {"gap_run"}
    assert "0 proven loss(es)" in result.measured


def test_gap_long_run_without_raw_seam_skips() -> None:
    # Qualifying runs exist but cannot be attributed without the raw seam:
    # SKIPPED with the count — never a silent pass, never a sparsity FAIL.
    sessions, data = _session_world(range(5, 15))
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, _ = d6._check_barrier_gap_inventory(ctx)
    assert result.status == SKIPPED
    assert "1 run(s) >= 10" in result.detail


def test_gap_absent_raw_day_files_fail() -> None:
    # An absent raw day file on a probed in-window session is a mirror-level
    # defect -> FAIL (one addressable row per absent file), never an
    # "unverifiable" excuse.
    sessions, data = _session_world(range(5, 15))
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
        raw_day_tickers=lambda day: None,
    )
    result, exc = d6._check_barrier_gap_inventory(ctx)
    assert result.status == FAIL
    absent = exc[exc["key"] == "raw_day_file_absent"]
    assert len(absent) == 10  # the whole 10-day run is probed, every file absent
    assert "10 absent day file(s)" in result.measured


def test_gap_probes_whole_run_not_fixed_points() -> None:
    # A loss cluster interior to a merged loss+sparsity run must not evade
    # first/middle/last probing: day index 6 of the 10-day run is raw-present
    # while the endpoints and middle are vendor-absent.
    sessions, data = _session_world(range(5, 15))
    missing_days = [d for i, d in enumerate(sessions) if i in range(5, 15)]
    loss_day = missing_days[1]  # NOT first, middle, or last of the run
    ctx = _ctx(
        start=sessions[0],
        end=sessions[-1],
        trading_sessions=lambda s, e: [d for d in sessions if s <= d <= e],
        load_bars=_make_load_bars(data),
        strikes_manifest=_manifest(["AAA"]),
        raw_day_tickers=lambda day: {"AAA"} if day == loss_day else set(),
    )
    result, exc = d6._check_barrier_gap_inventory(ctx)
    assert result.status == FAIL
    losses = exc[exc["key"] == "raw_present_derived_missing"]
    assert list(losses["date"]) == [loss_day.isoformat()]


def test_union_sample_is_stratified_not_head() -> None:
    # 30-ticker manifest vs the default 25 sample: endpoints pinned, not the
    # alphabetical head (the run-1 SPAC-cluster defect).
    tickers = [f"T{i:02d}" for i in range(30)]
    ctx = _ctx(strikes_manifest=_manifest(tickers))
    sample = d6._union_sample(ctx)
    assert len(sample) == 25
    assert "T00" in sample and "T29" in sample
    assert sample != tickers[:25]


def test_gap_skipped_without_load_bars() -> None:
    result, _ = d6._check_barrier_gap_inventory(_ctx(load_bars=None))
    assert result.status == SKIPPED


# --- check 3: liquid_priced_computable --------------------------------------
def _manifest_cov(records: list[tuple[str, int, int, int]]) -> pd.DataFrame:
    """Coverage-bearing manifest rows: (ticker, yyyy, mm, n_rows)."""
    return pd.DataFrame(records, columns=["ticker", "yyyy", "mm", "n_rows"])


def test_computable_pass() -> None:
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == PASS
    assert len(exc) == 0
    # the fixture manifest carries no coverage columns -> restriction disclosed
    assert "window restriction unavailable" in result.measured


def test_computable_fail_all_nan_close() -> None:
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", float("nan"), 1e6)]}),
        strikes_manifest=_manifest(["AAA"]),
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == FAIL
    assert len(exc) == 1
    assert "close" in exc.iloc[0]["detail"]


def test_computable_excludes_pre_window_delisted_names() -> None:
    # H-8: BPZ-class names — every manifest month with n_rows > 0 predates the
    # window — leave the denominator (excluded + counted), so the in-domain
    # rate is 1.0 and the check PASSes. Run 2 failed 23/25 = 0.92 on exactly
    # this class (BPZ Ch.11 2015, KEYN taken private 2013).
    manifest = _manifest_cov(
        [
            ("AAA", 2024, 6, 100),  # chain-alive in the 2024 window
            ("BPZ", 2015, 3, 100),  # entire chain life pre-window
            ("KEYN", 2013, 5, 80),  # entire chain life pre-window
        ]
    )
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),
        strikes_manifest=manifest,
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == PASS
    assert len(exc) == 0
    assert "1/1 computable" in result.measured
    assert "2 out-of-window name(s) excluded" in result.measured


def test_computable_excludes_index_class_names() -> None:
    # H-8: index-class underlyings live in the separate indices lake — the
    # pre-declared tuple excludes them from THIS check, counted in measured.
    manifest = _manifest_cov(
        [
            ("AAA", 2024, 6, 100),
            ("SPX", 2024, 6, 5000),  # chain-alive but index-class
            ("VIX", 2024, 6, 4000),
        ]
    )
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),
        strikes_manifest=manifest,
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == PASS
    assert len(exc) == 0
    assert "2 index-class name(s) excluded" in result.measured


def test_computable_chain_alive_in_window_with_no_bars_still_fails() -> None:
    # H-8 keeps the teeth: an in-window chain-alive equity with zero bars is
    # still an uncomputable-predicate FAIL — here the raw_day_tickers seam is
    # None, so the run-3 tape probe cannot launder it (FAIL stands).
    manifest = _manifest_cov([("AAA", 2024, 6, 100), ("BBB", 2024, 6, 100)])
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),  # BBB: no bars
        strikes_manifest=manifest,
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == FAIL
    assert list(exc["ticker"]) == ["BBB"]
    assert "no bars in window" in exc.iloc[0]["detail"]
    assert "raw_day_tickers seam is None" in exc.iloc[0]["detail"]


def _june_sessions(s: date, e: date) -> list[date]:
    return [d.date() for d in pd.bdate_range("2024-06-03", "2024-06-28") if s <= d.date() <= e]


def test_computable_no_bars_tape_absent_reclassified_vendor_tape_absent() -> None:
    # Run-3 fix: SICP-class — chain-alive in the ORATS manifest but NEVER on
    # the Massive SIP raw tape. The probe reads stratified chain-alive
    # sessions; the ticker absent from every readable day file =>
    # 'vendor_tape_absent' (disclosed exception row, excluded from the rate,
    # NOT failed — the name has no SIP prices, so liquid_priced could never
    # admit it anyway).
    manifest = _manifest_cov([("AAA", 2024, 6, 100), ("SICP", 2024, 6, 100)])
    probed: list[date] = []

    def raw_day_tickers(day: date) -> set[str]:
        probed.append(day)
        return {"AAA"}  # the tape never carries SICP

    ctx = _ctx(
        trading_sessions=_june_sessions,
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),  # SICP: no bars
        strikes_manifest=manifest,
        raw_day_tickers=raw_day_tickers,
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == PASS
    assert "1/1 computable = 1.0000" in result.measured
    assert "1 vendor-tape-absent name(s) reclassified" in result.measured
    absent = exc[exc["key"] == "vendor_tape_absent"]
    assert list(absent["ticker"]) == ["SICP"]
    assert "never on the SIP tape" in absent.iloc[0]["detail"]
    # up to 3 stratified sessions, all inside the chain-alive month (2024-06)
    assert 1 <= len(probed) <= 3
    assert all((d.year, d.month) == (2024, 6) for d in probed)


def test_computable_no_bars_tape_present_is_provable_ingestion_hole() -> None:
    # The probe finding the ticker ON the raw tape proves an ingestion hole
    # (raw-present, derived-missing): the FAIL stands, never reclassified.
    manifest = _manifest_cov([("AAA", 2024, 6, 100), ("BBB", 2024, 6, 100)])
    ctx = _ctx(
        trading_sessions=_june_sessions,
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),  # BBB: no bars
        strikes_manifest=manifest,
        raw_day_tickers=lambda day: {"AAA", "BBB"},
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == FAIL
    hole = exc[exc["key"] == "not_computable"]
    assert list(hole["ticker"]) == ["BBB"]
    assert "provable ingestion hole" in hole.iloc[0]["detail"]
    assert "0 vendor-tape-absent" in result.measured


def test_computable_no_bars_unreadable_probe_files_keep_fail() -> None:
    # Every probed day file absent/unreadable proves nothing — the FAIL
    # stands (absence of evidence must not launder a missing-bars name).
    manifest = _manifest_cov([("AAA", 2024, 6, 100), ("BBB", 2024, 6, 100)])
    ctx = _ctx(
        trading_sessions=_june_sessions,
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),
        strikes_manifest=manifest,
        raw_day_tickers=lambda day: None,
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == FAIL
    hole = exc[exc["key"] == "not_computable"]
    assert list(hole["ticker"]) == ["BBB"]
    assert "absent/unreadable" in hole.iloc[0]["detail"]


def test_computable_no_bars_no_probeable_session_keeps_fail() -> None:
    # A wired seam but no XNYS session inside the chain-alive months (the
    # hermetic default calendar is empty): nothing probeable — FAIL stands.
    manifest = _manifest_cov([("AAA", 2024, 6, 100), ("BBB", 2024, 6, 100)])
    ctx = _ctx(
        load_bars=_make_load_bars({"AAA": [("2024-06-03", 100.0, 1e6)]}),
        strikes_manifest=manifest,
        raw_day_tickers=lambda day: set(),
    )
    result, exc = d6._check_liquid_priced_computable(ctx)
    assert result.status == FAIL
    hole = exc[exc["key"] == "not_computable"]
    assert list(hole["ticker"]) == ["BBB"]
    assert "no XNYS session inside the chain-alive months" in hole.iloc[0]["detail"]


def test_computable_threshold_declares_tape_probe_reclassification() -> None:
    # Pin the run-3 re-declaration in the pre-declared constant itself.
    t = next(t for t in d6.THRESHOLDS if t.check_id == d6.CHECK_COMPUTABLE)
    assert "vendor_tape_absent" in t.value
    assert "provable ingestion hole" in t.value
    assert "SICP" in t.rationale
    assert "vendor-universe boundary" in t.rationale


def test_computable_skips_when_no_chain_alive_names() -> None:
    # Nothing chain-alive in the window -> SKIPPED with the exclusion counts,
    # never a vacuous PASS over an empty sample.
    manifest = _manifest_cov([("BPZ", 2015, 3, 100)])
    ctx = _ctx(
        load_bars=_make_load_bars({}),
        strikes_manifest=manifest,
    )
    result, _ = d6._check_liquid_priced_computable(ctx)
    assert result.status == SKIPPED
    assert "no chain-alive-in-window names" in result.detail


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
def test_alias_pass_probe_fold() -> None:
    # The driver-injected probe reports the occupied keys for the synthetic
    # cores row; the exact canonical fold passes.
    ctx = _ctx(alias_fold_probe=lambda: [("iv_surface", "atm_iv_30d", "gt")])
    result, exc = d6._check_alias_registry_honored(ctx)
    assert result.status == PASS
    assert len(exc) == 0
    assert "('iv_surface', 'atm_iv_30d', 'gt')" in result.measured


def test_alias_fail_wrong_fold_probe() -> None:
    # HIGH #19 pin (FAIL path): a probe reporting the raw cores key means the
    # alias was not applied — the check must fault the fold it is handed, not
    # re-derive it by importing the agents layer.
    ctx = _ctx(alias_fold_probe=lambda: [("cores", "atm_iv_30d", "gt")])
    result, exc = d6._check_alias_registry_honored(ctx)
    assert result.status == FAIL
    keys = set(exc["key"])
    assert "raw_key_present" in keys
    assert "missing_canonical" in keys


def test_alias_fail_extra_key_not_exact_fold() -> None:
    ctx = _ctx(
        alias_fold_probe=lambda: [
            ("iv_surface", "atm_iv_30d", "gt"),
            ("iv_surface", "rv_20d", "lt"),
        ]
    )
    result, exc = d6._check_alias_registry_honored(ctx)
    assert result.status == FAIL
    assert "fold_not_exact" in set(exc["key"])


def test_alias_skipped_when_probe_none() -> None:
    # HIGH #19 pin (seam contract): no probe -> SKIPPED with the reason, never
    # a fallback import of the agents layer.
    result, exc = d6._check_alias_registry_honored(_ctx())
    assert result.status == SKIPPED
    assert len(exc) == 0
    assert "alias_fold_probe" in result.detail


def test_alias_check_never_imports_agents_layer() -> None:
    # HIGH #19 pin (mechanism): the LOCK-007 one-way chain forbids data ->
    # agents. The module source must carry neither the importlib machinery nor
    # any agents-layer module path.
    source = inspect.getsource(d6)
    assert "importlib" not in source
    assert "optionsr.agents" not in source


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
                ("AAA", "strikes"): _chain_frame(iso, "AAA"),
                ("AAA", "iv_surface"): _chain_frame(iso, "AAA"),
            }
        ),
        strikes_manifest=_manifest(["AAA"]),
        iv_surface_manifest=_manifest(["AAA"]),
        trial_manifest={"n": 2, "history": [{"n": 1}, {"n": 2}]},
        cemetery=_cemetery(dict(_CEMETERY_CLEAN)),
        alias_fold_probe=lambda: [("iv_surface", "atm_iv_30d", "gt")],
    )
    dim = d6.run(ctx)
    assert dim.dimension == "d6_afml"
    assert len(dim.checks) == 6
    assert dim.status == PASS
    assert len(dim.exceptions) == 0
