"""Hermetic tests for the d4_validity audit dimension.

Small in-memory strikes/bars fixtures injected through ``AuditContext`` seams —
no S3, no network. Every check exercises PASS, FAIL (with exception rows) and
SKIPPED paths. Style-matched to tests/data (plain functions, no classes).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.audit import d4_validity
from optionsr.data.audit.types import FAIL, PASS, SKIPPED, AuditContext

_OUT = Path("/tmp/d4_validity_test")


def _strike_row(
    *,
    ticker: str = "SPY",
    trade_date: str = "2024-01-02",
    expir: str = "2024-02-16",
    strike: float = 100.0,
    otype: str = "C",
    bid: float = 1.0,
    ask: float = 1.1,
    mid_iv: float = 0.20,
    delta: float = 0.5,
    gamma: float = 0.01,
    theta: float = -0.02,
    vega: float = 0.10,
    oi: float = 100.0,
    volume: float = 50.0,
) -> dict[str, object]:
    return {
        "trade_date": trade_date,
        "ticker": ticker,
        "expir_date": expir,
        "strike": strike,
        "option_type": otype,
        "bid": bid,
        "ask": ask,
        "mid_iv": mid_iv,
        "delta": delta,
        "gamma": gamma,
        "theta": theta,
        "vega": vega,
        "open_interest": oi,
        "volume": volume,
    }


def _strikes(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def _bars_panel(rows: list[tuple[str, str, float, float, float, float, float]]) -> pd.DataFrame:
    """rows: (trade_date, ticker, open, high, low, close, volume) -> MultiIndex panel."""
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk, *_ in rows], names=["trade_date", "ticker"]
    )
    return pd.DataFrame(
        {
            "open": [r[2] for r in rows],
            "high": [r[3] for r in rows],
            "low": [r[4] for r in rows],
            "close": [r[5] for r in rows],
            "volume": [r[6] for r in rows],
        },
        index=idx,
    )


def _manifest(tickers: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"ticker": tickers, "yyyy": 2024, "mm": 1, "n_days": 2, "n_rows": 4})


def _mk_load_iv(frames: dict[str, pd.DataFrame]):
    def load_iv(ticker: str, dataset: str, *, start: date, end: date) -> pd.DataFrame:
        assert dataset == "strikes"
        return frames.get(ticker, pd.DataFrame())

    return load_iv


def _mk_load_bars(panel: pd.DataFrame):
    def load_bars(tickers, *, start: date, end: date) -> pd.DataFrame:  # type: ignore[no-untyped-def]
        return panel

    return load_bars


def _ctx(
    *,
    load_iv=None,
    load_bars=None,
    strikes_manifest=None,
) -> AuditContext:
    return AuditContext(
        as_of="2026-07-12",
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        out_dir=_OUT,
        trading_sessions=lambda s, e: [],
        load_iv=load_iv,
        load_bars=load_bars,
        strikes_manifest=strikes_manifest,
    )


def _clean_strikes() -> pd.DataFrame:
    # two days, both C and P, all values valid; equal per-day counts -> no dod trip.
    rows: list[dict[str, object]] = []
    for d in ("2024-01-02", "2024-01-03"):
        rows.append(_strike_row(trade_date=d, otype="C", delta=0.55, strike=100.0))
        rows.append(_strike_row(trade_date=d, otype="P", delta=-0.45, strike=100.0))
    return _strikes(rows)


def _clean_bars() -> pd.DataFrame:
    return _bars_panel(
        [
            ("2024-01-02", "SPY", 100.0, 101.0, 99.0, 100.5, 1_000.0),
            ("2024-01-03", "SPY", 100.5, 102.0, 100.0, 101.0, 1_200.0),
        ]
    )


def _by_id(result, cid: str):  # type: ignore[no-untyped-def]
    return next(c for c in result.checks if c.check_id == cid)


# --- constants / contract ---------------------------------------------------
def test_module_contract() -> None:
    assert d4_validity.DIMENSION == "d4_validity"
    assert d4_validity.TITLE == "Value validity"
    ids = {t.check_id for t in d4_validity.THRESHOLDS}
    assert ids == {
        "quote_sanity",
        "nonneg_prices_oi",
        "iv_bounds",
        "greek_ranges",
        "bars_ohlc_coherence",
        "dod_distribution_shift",
    }
    for t in d4_validity.THRESHOLDS:
        assert t.rationale  # every threshold carries a rationale


# --- all clean --------------------------------------------------------------
def test_all_checks_pass_clean() -> None:
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _clean_strikes()}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    assert res.status == PASS
    assert all(c.status == PASS for c in res.checks)
    assert len(res.exceptions) == 0


# --- quote_sanity -----------------------------------------------------------
def test_quote_sanity_fail_on_crossed_quote() -> None:
    rows = [
        _strike_row(strike=100.0, bid=1.0, ask=1.1),
        _strike_row(strike=105.0, bid=2.0, ask=1.5),  # crossed
    ]
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "quote_sanity")
    assert chk.status == FAIL
    assert chk.n_exceptions == 1
    exc = res.exceptions[res.exceptions["check_id"] == "quote_sanity"]
    assert len(exc) == 1
    assert exc.iloc[0]["key"] == "2024-01-02|2024-02-16|105|C"
    assert exc.iloc[0]["dataset"] == "strikes"


def test_quote_sanity_fail_on_negative_bid() -> None:
    rows = [_strike_row(bid=-0.5, ask=0.5)]
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    chk = _by_id(d4_validity.run(ctx), "quote_sanity")
    assert chk.status == FAIL
    assert chk.n_exceptions == 1


# --- nonneg_prices_oi -------------------------------------------------------
def test_nonneg_fail_across_both_datasets() -> None:
    rows = [_strike_row(oi=-5.0)]  # negative open_interest
    bars = _bars_panel(
        [
            # negative open, but ordering still coherent (isolates nonneg from coherence)
            ("2024-01-02", "SPY", -1.0, 5.0, -2.0, 0.0, 100.0),
        ]
    )
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(bars),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "nonneg_prices_oi")
    assert chk.status == FAIL
    assert chk.n_exceptions == 2
    exc = res.exceptions[res.exceptions["check_id"] == "nonneg_prices_oi"]
    assert set(exc["dataset"]) == {"strikes", "bars"}
    # the coherent-but-negative bar does NOT trip the coherence check
    assert _by_id(res, "bars_ohlc_coherence").status == PASS


# --- iv_bounds --------------------------------------------------------------
def test_iv_bounds_zero_bid_characterized_not_failed() -> None:
    rows = [
        _strike_row(bid=1.0, ask=1.1, mid_iv=0.2),  # normal
        _strike_row(strike=400.0, bid=0.0, ask=0.05, mid_iv=0.0),  # O-0 zero-bid anomaly
    ]
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "iv_bounds")
    assert chk.status == PASS
    assert chk.n_exceptions == 0
    assert "zero-bid O-0 anomalies=1" in chk.measured


def test_iv_bounds_nonzero_bid_out_of_range_fails() -> None:
    rows = [_strike_row(strike=110.0, bid=1.0, ask=1.1, mid_iv=6.0)]  # > 5.0, non-zero bid
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "iv_bounds")
    assert chk.status == FAIL
    assert chk.n_exceptions == 1
    exc = res.exceptions[res.exceptions["check_id"] == "iv_bounds"]
    assert exc.iloc[0]["key"] == "2024-01-02|2024-02-16|110|C"


# --- greek_ranges -----------------------------------------------------------
def test_greek_ranges_fail_small_partition() -> None:
    rows = [
        _strike_row(otype="C", delta=0.5),
        _strike_row(strike=105.0, otype="C", delta=1.9),  # call delta > 1
        _strike_row(strike=110.0, otype="P", delta=0.4),  # put delta > 0
        _strike_row(strike=115.0, otype="C", gamma=-0.01),  # negative gamma
    ]
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "greek_ranges")
    assert chk.status == FAIL
    assert chk.n_exceptions == 3  # 3 violating rows in the over-threshold SPY partition


def test_greek_ranges_within_tolerance_passes() -> None:
    # 1000 valid + 1 invalid in one partition -> 1/1001 ~= 0.0999% <= 0.1% -> PASS.
    rows = [_strike_row(strike=float(100 + i % 50), delta=0.5) for i in range(1000)]
    rows.append(_strike_row(strike=999.0, delta=1.5))  # single wing violation
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _strikes(rows)}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "greek_ranges")
    assert chk.status == PASS
    assert chk.n_exceptions == 0  # tolerated, no exceptions emitted


# --- bars_ohlc_coherence ----------------------------------------------------
def test_bars_coherence_fail() -> None:
    bars = _bars_panel(
        [
            ("2024-01-02", "SPY", 1.0, 0.5, 0.0, 1.0, 100.0),  # max(o,c)=1 > high 0.5
            ("2024-01-03", "SPY", 1.0, 2.0, 0.0, 1.0, -5.0),  # negative volume
        ]
    )
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _clean_strikes()}),
        load_bars=_mk_load_bars(bars),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "bars_ohlc_coherence")
    assert chk.status == FAIL
    assert chk.n_exceptions == 2
    exc = res.exceptions[res.exceptions["check_id"] == "bars_ohlc_coherence"]
    assert set(exc["dataset"]) == {"bars"}
    assert exc.iloc[0]["key"] == "2024-01-02"


# --- dod_distribution_shift -------------------------------------------------
def _dod_frame(counts_by_day: list[tuple[str, int]]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for d, n in counts_by_day:
        for k in range(n):
            rows.append(_strike_row(trade_date=d, strike=float(100 + k)))
    return _strikes(rows)


def test_dod_fail_when_trip_rate_exceeds_5pct() -> None:
    # 10 -> 10 -> 3 -> 3 : one -70% trip out of 3 transitions = 33% > 5% -> FAIL.
    frame = _dod_frame(
        [("2024-01-02", 10), ("2024-01-03", 10), ("2024-01-04", 3), ("2024-01-05", 3)]
    )
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": frame}),
        load_bars=None,  # dod is strikes-only; bars checks skip, unaffected
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "dod_distribution_shift")
    assert chk.status == FAIL
    assert chk.n_exceptions == 1
    exc = res.exceptions[res.exceptions["check_id"] == "dod_distribution_shift"]
    assert exc.iloc[0]["date"] == "2024-01-04"


def test_dod_pass_with_isolated_trip_flagged() -> None:
    # 25 stable days (count 4) then one day at count 1: 25 transitions, 1 trip = 4% <= 5%.
    days = [(f"2024-01-{d:02d}", 4) for d in range(1, 26)]
    days.append(("2024-02-01", 1))  # 4 -> 1 = -75% trip
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _dod_frame(days)}),
        load_bars=None,
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    chk = _by_id(res, "dod_distribution_shift")
    assert chk.status == PASS
    assert chk.n_exceptions == 1  # flagged as exception even though the check passes


# --- SKIPPED paths ----------------------------------------------------------
def test_skip_when_load_iv_none() -> None:
    ctx = _ctx(
        load_iv=None,
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    for cid in (
        "quote_sanity",
        "iv_bounds",
        "greek_ranges",
        "dod_distribution_shift",
        "nonneg_prices_oi",
    ):
        chk = _by_id(res, cid)
        assert chk.status == SKIPPED
        assert "load_iv" in chk.detail
    assert _by_id(res, "bars_ohlc_coherence").status == PASS
    assert res.status == "PASS-WITH-SKIPS"


def test_skip_when_load_bars_none() -> None:
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _clean_strikes()}),
        load_bars=None,
        strikes_manifest=_manifest(["SPY"]),
    )
    res = d4_validity.run(ctx)
    for cid in ("bars_ohlc_coherence", "nonneg_prices_oi"):
        chk = _by_id(res, cid)
        assert chk.status == SKIPPED
        assert "load_bars" in chk.detail
    assert _by_id(res, "quote_sanity").status == PASS


def test_skip_when_manifest_missing() -> None:
    ctx = _ctx(
        load_iv=_mk_load_iv({"SPY": _clean_strikes()}),
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=None,
    )
    res = d4_validity.run(ctx)
    assert all(c.status == SKIPPED for c in res.checks)
    assert all("strikes_manifest" in c.detail for c in res.checks)
    assert res.status == "PASS-WITH-SKIPS"


# --- zero-row samples (broken read path must not audit clean) -----------------
_NO_STRIKES_ROWS = "sampled strikes partitions returned no rows"
_NO_BARS_ROWS = "sampled bars panel returned no rows"


def _empty_bars_panel() -> pd.DataFrame:
    idx = pd.MultiIndex.from_arrays([[], []], names=["trade_date", "ticker"])
    return pd.DataFrame({"open": [], "high": [], "low": [], "close": [], "volume": []}, index=idx)


def _empty_strikes_ctx() -> AuditContext:
    # seams + manifest all available, but the strikes read path yields zero rows.
    return _ctx(
        load_iv=_mk_load_iv({}),  # every sampled ticker resolves to an empty frame
        load_bars=_mk_load_bars(_clean_bars()),
        strikes_manifest=_manifest(["SPY"]),
    )


def _empty_bars_ctx() -> AuditContext:
    # seams + manifest all available, but the bars read path yields zero rows.
    return _ctx(
        load_iv=_mk_load_iv({"SPY": _clean_strikes()}),
        load_bars=_mk_load_bars(_empty_bars_panel()),
        strikes_manifest=_manifest(["SPY"]),
    )


def _assert_skipped_no_rows(res, cid: str, wording: str) -> None:  # type: ignore[no-untyped-def]
    chk = _by_id(res, cid)
    assert chk.status == SKIPPED, f"{cid}: expected SKIPPED on zero-row sample, got {chk.status}"
    assert wording in chk.detail


def test_quote_sanity_skips_on_zero_row_strikes_sample() -> None:
    res = d4_validity.run(_empty_strikes_ctx())
    _assert_skipped_no_rows(res, "quote_sanity", _NO_STRIKES_ROWS)


def test_nonneg_skips_on_zero_row_strikes_sample() -> None:
    res = d4_validity.run(_empty_strikes_ctx())
    _assert_skipped_no_rows(res, "nonneg_prices_oi", _NO_STRIKES_ROWS)


def test_iv_bounds_skips_on_zero_row_strikes_sample() -> None:
    res = d4_validity.run(_empty_strikes_ctx())
    _assert_skipped_no_rows(res, "iv_bounds", _NO_STRIKES_ROWS)


def test_greek_ranges_skips_on_zero_row_strikes_sample() -> None:
    res = d4_validity.run(_empty_strikes_ctx())
    _assert_skipped_no_rows(res, "greek_ranges", _NO_STRIKES_ROWS)


def test_dod_skips_on_zero_row_strikes_sample() -> None:
    res = d4_validity.run(_empty_strikes_ctx())
    _assert_skipped_no_rows(res, "dod_distribution_shift", _NO_STRIKES_ROWS)


def test_bars_coherence_skips_on_zero_row_bars_panel() -> None:
    res = d4_validity.run(_empty_bars_ctx())
    _assert_skipped_no_rows(res, "bars_ohlc_coherence", _NO_BARS_ROWS)
    # nonneg consumes bars too — a zero-row panel skips it (mirrors seam-None behavior)
    _assert_skipped_no_rows(res, "nonneg_prices_oi", _NO_BARS_ROWS)
    # the readable strikes sample still runs its checks
    assert _by_id(res, "quote_sanity").status == PASS


def test_zero_row_strikes_sample_reports_pass_with_skips_not_pass() -> None:
    res = d4_validity.run(_empty_strikes_ctx())
    assert res.status == "PASS-WITH-SKIPS"
    # the readable bars panel still runs its check; true seam-None SKIPs untouched
    assert _by_id(res, "bars_ohlc_coherence").status == PASS
