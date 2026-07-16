"""Hermetic tests for the d3_pit (point-in-time honesty) audit dimension.

All seams are injected as plain functions / in-memory frames — no S3, no network.
Every check is exercised on its PASS, FAIL (with exception rows), and SKIPPED paths.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.audit.d3_pit import (
    CHECK_CORPACTIONS,
    CHECK_MANIFEST_ASOF,
    CHECK_RAW_ADJ,
    CHECK_STRIKES_PIT,
    run,
)
from optionsr.data.audit.types import (
    FAIL,
    PASS,
    SKIPPED,
    AuditContext,
    CheckResult,
    DimensionResult,
)


def _ctx(**overrides: object) -> AuditContext:
    defaults: dict[str, object] = {
        "as_of": "2026-07-12",
        "start": date(2024, 1, 1),
        "end": date(2024, 1, 31),
        "out_dir": Path("/tmp/d3"),
        "trading_sessions": lambda s, e: [],
    }
    defaults.update(overrides)
    return AuditContext(**defaults)  # type: ignore[arg-type]


def _find(result: DimensionResult, check_id: str) -> CheckResult:
    return next(c for c in result.checks if c.check_id == check_id)


def _make_load_iv(presence: dict[str, list[str]]) -> Callable[..., pd.DataFrame]:
    def load_iv(ticker: str, dataset: str, *, start: date, end: date) -> pd.DataFrame:
        days = [d for d in presence.get(ticker, []) if start <= date.fromisoformat(d) <= end]
        return pd.DataFrame({"trade_date": days, "ticker": [ticker] * len(days)})

    return load_iv


def _make_load_bars(rows: list[tuple[str, str, float]]) -> Callable[..., pd.DataFrame]:
    def load_bars(tickers: Sequence[str], *, start: date, end: date) -> pd.DataFrame:
        want = {t.upper() for t in tickers}
        sel = [
            (d, t, c)
            for d, t, c in rows
            if t.upper() in want and start <= date.fromisoformat(d) <= end
        ]
        idx = pd.MultiIndex.from_tuples(
            [(pd.Timestamp(d), t) for d, t, _ in sel], names=["trade_date", "ticker"]
        )
        return pd.DataFrame({"close": [c for *_, c in sel]}, index=idx)

    return load_bars


# ---------------------------------------------------------------------------
# check 1 — strikes_day_ticker_pit
# ---------------------------------------------------------------------------
def test_strikes_pit_pass() -> None:
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10, "BBB": 10},
            "days_staged": {
                "2024-01-02": {"n_tickers": 2},
                "2024-01-03": {"n_tickers": 2},
            },
            "days_failed": {},
        }
    }
    presence = {
        "AAA": ["2024-01-02", "2024-01-03"],
        "BBB": ["2024-01-02", "2024-01-03"],
    }
    result = run(_ctx(load_iv=_make_load_iv(presence), month_sidecars=sidecars))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == PASS
    assert check.n_exceptions == 0


def test_strikes_pit_sample_is_stratified_not_head() -> None:
    # 30-ticker sidecar universe vs the default 25 sample: endpoints pinned,
    # not universe[:25] (the run-1 alphabetical-head defect).
    tickers = [f"T{i:02d}" for i in range(30)]
    sidecars = {
        "2024-01": {
            "published": {tk: 1 for tk in tickers},
            "days_staged": {"2024-01-02": {"n_tickers": len(tickers)}},
            "days_failed": {},
        }
    }
    requested: list[str] = []

    def load_iv(ticker: str, dataset: str, *, start: date, end: date) -> pd.DataFrame:
        requested.append(ticker)
        return pd.DataFrame({"trade_date": ["2024-01-02"], "ticker": [ticker]})

    run(_ctx(load_iv=load_iv, month_sidecars=sidecars))
    assert len(requested) == 25
    assert "T00" in requested and "T29" in requested  # endpoints pinned
    assert set(requested) != set(tickers[:25])  # not the alphabetical head


def test_strikes_pit_fail_backfill_on_failed_day() -> None:
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10, "BBB": 10},
            "days_staged": {"2024-01-02": {"n_tickers": 2}},
            "days_failed": {"2024-01-03": "BadZipFile: truncated mirror object"},
        }
    }
    # AAA carries a row on the FAILED day 01-03 → backfilled, not point-in-time.
    presence = {"AAA": ["2024-01-02", "2024-01-03"], "BBB": ["2024-01-02"]}
    result = run(_ctx(load_iv=_make_load_iv(presence), month_sidecars=sidecars))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == FAIL
    ex = result.exceptions
    backfill = ex[(ex["check_id"] == CHECK_STRIKES_PIT) & (ex["key"] == "backfill")]
    assert list(backfill["ticker"]) == ["AAA"]
    assert list(backfill["date"]) == ["2024-01-03"]


def test_strikes_pit_fail_count_mismatch() -> None:
    # Full universe loaded but the vendor day recorded a different ticker count.
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10, "BBB": 10},
            "days_staged": {"2024-01-02": {"n_tickers": 3}},
            "days_failed": {},
        }
    }
    presence = {"AAA": ["2024-01-02"], "BBB": ["2024-01-02"]}
    result = run(_ctx(load_iv=_make_load_iv(presence), month_sidecars=sidecars))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == FAIL
    ex = result.exceptions
    mismatch = ex[(ex["check_id"] == CHECK_STRIKES_PIT) & (ex["key"] == "count_mismatch")]
    assert len(mismatch) == 1
    assert "n_tickers 3" in mismatch.iloc[0]["detail"]


def test_strikes_pit_skip_when_sidecars_none() -> None:
    result = run(_ctx(load_iv=_make_load_iv({}), month_sidecars=None))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == SKIPPED
    assert "month_sidecars" in check.detail


def test_strikes_pit_skip_when_no_published_roster() -> None:
    sidecars = {"2024-01": {"days_staged": {}, "days_failed": {}, "published": {}}}
    result = run(_ctx(load_iv=_make_load_iv({}), month_sidecars=sidecars))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == SKIPPED
    assert "published ticker roster" in check.detail


def test_strikes_pit_fail_manifest_claims_rows_but_read_empty() -> None:
    # Pins HIGH #3 (per-ticker mechanism): BBB's strikes manifest claims 80
    # in-window rows but its load returns ZERO — deleting a ticker's partitions
    # must be visible. Old behavior silently `continue`d past the empty read
    # and PASSed on AAA alone.
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10, "BBB": 10},
            "days_staged": {"2024-01-02": {"n_tickers": 1}},
            "days_failed": {},
        }
    }
    presence = {"AAA": ["2024-01-02"]}  # BBB reads empty
    manifest = _manifest([("AAA", 2024, 1, 100), ("BBB", 2024, 1, 80)])
    result = run(
        _ctx(
            load_iv=_make_load_iv(presence),
            month_sidecars=sidecars,
            strikes_manifest=manifest,
        )
    )
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == FAIL
    ex = result.exceptions
    empty = ex[
        (ex["check_id"] == CHECK_STRIKES_PIT) & (ex["key"] == "manifest_claims_rows_but_read_empty")
    ]
    assert list(empty["ticker"]) == ["BBB"]
    assert "80 in-window rows" in empty.iloc[0]["detail"]
    assert "1 manifest-claims-but-read-empty" in check.measured


def test_strikes_pit_fail_when_wired_seam_reads_nothing() -> None:
    # Pins HIGH #3 (vacuous-pass mechanism): observed == {} with a WIRED
    # load_iv seam is a broken read path — FAIL, never "PASS over 0 observed
    # days". Only a None seam stays SKIPPED.
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10},
            "days_staged": {"2024-01-02": {"n_tickers": 1}},
            "days_failed": {},
        }
    }
    result = run(_ctx(load_iv=_make_load_iv({}), month_sidecars=sidecars))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == FAIL
    assert "0 observed days" in check.detail
    ex = result.exceptions
    zero = ex[(ex["check_id"] == CHECK_STRIKES_PIT) & (ex["key"] == "zero_observed_days")]
    assert len(zero) == 1


def test_strikes_pit_none_seam_stays_skipped_not_fail() -> None:
    # Companion to the zero-observed FAIL: an UNWIRED seam is SKIPPED (with
    # reason), never promoted to FAIL.
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10},
            "days_staged": {"2024-01-02": {"n_tickers": 1}},
            "days_failed": {},
        }
    }
    result = run(_ctx(load_iv=None, month_sidecars=sidecars))
    check = _find(result, CHECK_STRIKES_PIT)
    assert check.status == SKIPPED
    assert "load_iv" in check.detail


# ---------------------------------------------------------------------------
# check 2 — universe_manifest_asof
# ---------------------------------------------------------------------------
def _manifest(records: list[tuple[str, int, int, int]]) -> pd.DataFrame:
    return pd.DataFrame(records, columns=["ticker", "yyyy", "mm", "n_rows"]).assign(
        n_days=lambda d: 20
    )


def test_manifest_asof_pass() -> None:
    manifest = _manifest([("AAA", 2024, 1, 100), ("BBB", 2023, 12, 90)])
    result = run(_ctx(strikes_manifest=manifest, end=date(2024, 1, 31)))
    check = _find(result, CHECK_MANIFEST_ASOF)
    assert check.status == PASS
    assert check.n_exceptions == 0


def test_manifest_asof_fail_future_dated() -> None:
    # (2024,3) is after the end month (2024,1) with n_rows>0 → violation; the
    # empty future month (2024,4, n_rows=0) is NOT a violation.
    manifest = _manifest([("AAA", 2024, 1, 100), ("CCC", 2024, 3, 50), ("DDD", 2024, 4, 0)])
    result = run(_ctx(strikes_manifest=manifest, end=date(2024, 1, 31)))
    check = _find(result, CHECK_MANIFEST_ASOF)
    assert check.status == FAIL
    ex = result.exceptions
    future = ex[ex["check_id"] == CHECK_MANIFEST_ASOF]
    assert list(future["ticker"]) == ["CCC"]
    assert list(future["date"]) == ["2024-03"]


def test_manifest_asof_skip_when_none() -> None:
    result = run(_ctx(strikes_manifest=None))
    check = _find(result, CHECK_MANIFEST_ASOF)
    assert check.status == SKIPPED
    assert "strikes_manifest" in check.detail


# ---------------------------------------------------------------------------
# check 3 — raw_adjusted_separation
# ---------------------------------------------------------------------------
def _splits(
    records: list[tuple[str, str, float, float, float]], ids: list[str] | None = None
) -> pd.DataFrame:
    frame = pd.DataFrame(records, columns=["ticker", "ex_date", "split_from", "split_to", "ratio"])
    frame["id"] = ids if ids is not None else [f"E{i:04d}" for i in range(len(records))]
    return frame


def _make_load_bars_ohlc(rows: list[tuple[str, str, float, float]]) -> Callable[..., pd.DataFrame]:
    """rows: (trade_date, ticker, open, close) -> MultiIndex panel with open+close."""

    def load_bars(tickers: Sequence[str], *, start: date, end: date) -> pd.DataFrame:
        want = {t.upper() for t in tickers}
        sel = [
            (d, t, o, c)
            for d, t, o, c in rows
            if t.upper() in want and start <= date.fromisoformat(d) <= end
        ]
        idx = pd.MultiIndex.from_tuples(
            [(pd.Timestamp(d), t) for d, t, *_ in sel], names=["trade_date", "ticker"]
        )
        return pd.DataFrame(
            {"open": [o for _, _, o, _ in sel], "close": [c for *_, c in sel]}, index=idx
        )

    return load_bars


def test_raw_adjusted_pass_jump_shows_split() -> None:
    # SMH 2:1 (2023-05-05): RAW close halves across the ex_date → ratio ~2.0.
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)])
    bars = [("2023-05-04", "SMH", 240.0), ("2023-05-05", "SMH", 120.0)]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert check.n_exceptions == 0


def test_raw_adjusted_fail_flat_series_raw_seam_none_keeps_fail() -> None:
    # Flat close across a real 2:1 split = split-ADJUSTED data leaked into RAW.
    # With raw_day_closes None the vendor mirror is unverifiable — the FAIL is
    # KEPT (absence of the seam must not launder a leak fingerprint).
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)])
    bars = [("2023-05-04", "SMH", 120.54), ("2023-05-05", "SMH", 123.09)]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == FAIL
    assert "1 leak-fingerprint FAIL(s)" in check.measured
    ex = result.exceptions
    leaked = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "flat_across_split")]
    assert list(leaked["ticker"]) == ["SMH"]
    assert list(leaked["date"]) == ["2023-05-05"]
    assert "raw_day_closes seam is None" in leaked.iloc[0]["detail"]


def test_raw_adjusted_skip_when_load_bars_none() -> None:
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)])
    result = run(_ctx(load_bars=None, corpactions={"splits": splits}))
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == SKIPPED
    assert "load_bars" in check.detail


def test_raw_adjusted_skip_when_unbracketed() -> None:
    # A split whose ex_date has no RAW bars around it cannot be evaluated.
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)])
    result = run(_ctx(load_bars=_make_load_bars([]), corpactions={"splits": splits}))
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == SKIPPED
    assert "bracketed" in check.detail


def test_raw_adjusted_excludes_undetectable_near_one_split() -> None:
    # Pins LOW #8 (exclusion mechanism): TIN's 1.05 net ratio sits inside the
    # log-band around 1.0, so a FLAT (adjusted-leaked) series is
    # indistinguishable from a real jump — it must be EXCLUDED and reported in
    # measured, not counted as confirming evidence.
    splits = _splits(
        [
            ("SMH", "2023-05-05", 1.0, 2.0, 2.0),  # detectable, real RAW jump
            ("TIN", "2023-05-05", 20.0, 21.0, 1.05),  # inside the band
        ]
    )
    bars = [
        ("2023-05-04", "SMH", 240.0),
        ("2023-05-05", "SMH", 120.0),
        ("2023-05-04", "TIN", 100.0),
        ("2023-05-05", "TIN", 100.0),  # flat — would vacuously "confirm" 1.05
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert "1 in-band of 1 evaluated" in check.measured  # TIN not evaluated
    assert "1 excluded" in check.measured


def test_raw_adjusted_skip_when_all_splits_excluded() -> None:
    # Pins LOW #8 (skip rule): when EVERY in-window split group sits inside
    # the undetectable band, nothing was verified — SKIPPED with that reason,
    # not PASS.
    splits = _splits(
        [
            ("TIN", "2023-05-05", 20.0, 21.0, 1.05),
            ("FOI", "2023-05-10", 10.0, 9.0, 0.9),
        ]
    )
    bars = [
        ("2023-05-04", "TIN", 100.0),
        ("2023-05-05", "TIN", 100.0),
        ("2023-05-09", "FOI", 50.0),
        ("2023-05-10", "FOI", 50.0),
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == SKIPPED
    assert "all 2 in-window split groups excluded" in check.detail


def test_raw_adjusted_compounds_same_day_actions_to_net_ratio() -> None:
    # H-2(a): a same-day reverse+forward cash-out pair (the run-2 PMD
    # 5000:1 + 1:5000 class) nets to 1.0 — excluded as undetectable instead
    # of flagging CORRECT raw data as out of band.
    splits = _splits(
        [
            ("SMH", "2023-05-05", 1.0, 2.0, 2.0),  # real detectable split
            ("PMD", "2023-05-05", 5000.0, 1.0, 0.0002),  # reverse leg
            ("PMD", "2023-05-05", 1.0, 5000.0, 5000.0),  # forward cash-out leg
        ]
    )
    bars = [
        ("2023-05-04", "SMH", 240.0),
        ("2023-05-05", "SMH", 120.0),
        ("2023-05-04", "PMD", 10.0),
        ("2023-05-05", "PMD", 10.0),  # flat — CORRECT for a net-1:1 compound
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert check.n_exceptions == 0
    assert "1 compounded same-day group(s)" in check.measured
    assert "1 excluded" in check.measured  # the net-1.0 PMD group


def test_raw_adjusted_measures_close_to_open_when_open_available() -> None:
    # H-2(b): with an 'open' column the jump is pre_close -> ex-day OPEN.
    # Close->close would read 100/45 = 2.22 vs net 4.0 (out of the log band);
    # close->open reads 100/25 = 4.0 — in-band, so the split PASSes.
    # 1:4 reverse split (net_ratio 0.25, detectable); observed = pre_close/ex_price.
    splits = _splits([("MCP", "2023-05-05", 4.0, 1.0, 0.25)])
    bars = [
        ("2023-05-04", "MCP", 100.0, 100.0),
        ("2023-05-05", "MCP", 400.0, 222.0),  # opened at 4x, drifted -44% intraday
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars_ohlc(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert "1 in-band of 1 evaluated" in check.measured


def test_raw_adjusted_misdated_ex_date_is_warn_not_fail() -> None:
    # H-2(d): flat at the registered ex_date but an in-band close->open jump
    # sits +4d away (the run-2 BMI/CGNX misdated-vendor class) — a WARN
    # exception row (key='ex_date_offset'), never a FAIL.
    splits = _splits([("BMI", "2023-05-05", 1.0, 2.0, 2.0)])
    bars = [
        ("2023-05-02", "BMI", 240.0),
        ("2023-05-04", "BMI", 240.0),
        ("2023-05-05", "BMI", 240.0),  # flat at the registered ex_date
        ("2023-05-08", "BMI", 240.0),
        ("2023-05-09", "BMI", 120.0),  # the REAL jump, +4 calendar days
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert check.n_exceptions == 1
    assert "1 ex_date_offset WARN(s)" in check.measured
    ex = result.exceptions
    warn = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "ex_date_offset")]
    assert list(warn["ticker"]) == ["BMI"]
    assert "2023-05-09" in warn.iloc[0]["detail"]
    assert "+4d" in warn.iloc[0]["detail"]


def test_raw_adjusted_out_of_band_without_fingerprint_is_disclosed_not_failed() -> None:
    # H-2(e): out of band but NOT flat (observed 2.0 vs net 4.0) and no
    # nearby in-band jump — counted + disclosed in measured, never a FAIL
    # (the run-2 microcap-drift class the open leg usually removes).
    splits = _splits([("MIC", "2023-05-05", 1.0, 4.0, 4.0)])
    bars = [
        ("2023-05-04", "MIC", 100.0),
        ("2023-05-05", "MIC", 50.0),  # halved, not quartered
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert check.n_exceptions == 0
    assert "1 out-of-band without leak fingerprint" in check.measured


def test_raw_adjusted_offset_scan_widened_to_21d() -> None:
    # Run-3 fix (i): the vendor-misdated class sits at +14/+16/+18 calendar
    # days (BMI +18d: real jump 2016-09-16 vs table ex 2016-08-29; CGNX +18d;
    # HEI +16d; BRBS +14d) — beyond the old ±10d scan, which printed these
    # REAL splits as false leak fingerprints. With the ±21d scan the +18d
    # jump is found: WARN 'ex_date_offset', never a FAIL.
    splits = _splits([("BMI", "2023-05-05", 1.0, 2.0, 2.0)])
    bars = [
        ("2023-05-04", "BMI", 240.0),
        ("2023-05-05", "BMI", 240.0),  # flat at the registered ex_date
        ("2023-05-22", "BMI", 240.0),
        ("2023-05-23", "BMI", 120.0),  # the REAL jump, +18 calendar days
    ]
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 6, 30),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert "0 leak-fingerprint FAIL(s)" in check.measured
    assert "1 ex_date_offset WARN(s)" in check.measured
    ex = result.exceptions
    warn = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "ex_date_offset")]
    assert list(warn["ticker"]) == ["BMI"]
    assert "2023-05-23" in warn.iloc[0]["detail"]
    assert "+18d" in warn.iloc[0]["detail"]


def _flat_smh_world() -> tuple[pd.DataFrame, list[tuple[str, str, float]]]:
    """A flat SMH series across a registered 2:1 — the leak-fingerprint shape."""
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)])
    bars = [("2023-05-04", "SMH", 120.54), ("2023-05-05", "SMH", 123.09)]
    return splits, bars


def test_raw_adjusted_fingerprint_lake_mirrors_vendor_is_vendor_row_anomaly() -> None:
    # Run-3 fix (ii): the fingerprint survives the ±21d scan, but the lake
    # close equals the raw vendor day file's close (rel tol 1e-9) on BOTH
    # bracket days — the lake byte-mirrors the vendor, so an adjustment leak
    # is IMPOSSIBLE by construction (the GSK/LQ/SPB/SWSS/ASPS class):
    # reclassified 'vendor_row_anomaly', disclosed + counted, never failed.
    splits, bars = _flat_smh_world()
    raw = {
        date(2023, 5, 4): {"SMH": 120.54},
        date(2023, 5, 5): {"SMH": 123.09},
    }
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
            raw_day_closes=lambda day: raw.get(day),
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == PASS
    assert "0 leak-fingerprint FAIL(s)" in check.measured
    assert "1 vendor_row_anomaly group(s)" in check.measured
    ex = result.exceptions
    anomaly = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "vendor_row_anomaly")]
    assert list(anomaly["ticker"]) == ["SMH"]
    assert list(anomaly["date"]) == ["2023-05-05"]
    assert "byte-mirrors" in anomaly.iloc[0]["detail"]
    assert "does not fail" in anomaly.iloc[0]["detail"]


def test_raw_adjusted_fingerprint_raw_close_mismatch_keeps_fail() -> None:
    # ANY bracket-day close mismatch = true lake-vs-vendor divergence: the
    # raw tape shows the pre-split price the lake does not — FAIL kept.
    splits, bars = _flat_smh_world()
    raw = {
        date(2023, 5, 4): {"SMH": 241.08},  # vendor still on the pre-split level
        date(2023, 5, 5): {"SMH": 123.09},
    }
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
            raw_day_closes=lambda day: raw.get(day),
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == FAIL
    assert "1 leak-fingerprint FAIL(s)" in check.measured
    ex = result.exceptions
    leaked = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "flat_across_split")]
    assert len(leaked) == 1
    assert "lake-vs-vendor divergence" in leaked.iloc[0]["detail"]


def test_raw_adjusted_fingerprint_raw_day_file_absent_keeps_fail() -> None:
    # A wired seam whose day file is absent (None) proves nothing: the
    # fingerprint group keeps its FAIL — absence must not launder.
    splits, bars = _flat_smh_world()
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
            raw_day_closes=lambda day: None,
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == FAIL
    ex = result.exceptions
    leaked = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "flat_across_split")]
    assert len(leaked) == 1
    assert "absent/unreadable" in leaked.iloc[0]["detail"]


def test_raw_adjusted_fingerprint_ticker_absent_from_day_file_keeps_fail() -> None:
    # A readable day file that does NOT carry the ticker is itself a
    # divergence (the lake holds a bar the vendor tape lacks) — FAIL kept.
    splits, bars = _flat_smh_world()
    result = run(
        _ctx(
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
            raw_day_closes=lambda day: {"OTHER": 1.0},
        )
    )
    check = _find(result, CHECK_RAW_ADJ)
    assert check.status == FAIL
    ex = result.exceptions
    leaked = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "flat_across_split")]
    assert len(leaked) == 1
    assert "does not carry SMH" in leaked.iloc[0]["detail"]


def test_raw_adjusted_threshold_redeclared_scan_and_mirror() -> None:
    # Pin the run-3 re-declaration: the ±21d scan constant and the
    # vendor-mirror reclassification are stated in the pre-declared threshold
    # text and justified in the rationale (misdated +14/+16/+18d class).
    from optionsr.data.audit import d3_pit

    assert d3_pit._OFFSET_SCAN_DAYS == 21
    assert d3_pit._RAW_CLOSE_RTOL == 1e-9
    t = next(t for t in d3_pit.THRESHOLDS if t.check_id == CHECK_RAW_ADJ)
    assert "±21d" in t.value
    assert "vendor_row_anomaly" in t.value
    assert "rel tol 1e-9" in t.value
    assert "+18d" in t.rationale
    assert "BRBS" in t.rationale
    assert "AAPL/TSLA 2026 control" in t.rationale


# ---------------------------------------------------------------------------
# check 4 — corpactions_spot_check
# ---------------------------------------------------------------------------
def test_corpactions_pass() -> None:
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0), ("XOP", "2020-03-30", 4.0, 1.0, 0.25)])
    result = run(_ctx(corpactions={"splits": splits}))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == PASS
    assert check.n_exceptions == 0


def test_corpactions_same_day_multi_action_group_is_legal() -> None:
    # H-1: the run-2 AINC class — a same-day exact-inverse reverse+forward
    # cash-out pair with DISTINCT vendor ids is legal data, never a duplicate.
    splits = _splits(
        [
            ("AINC", "2022-08-05", 10000.0, 1.0, 0.0001),
            ("AINC", "2022-08-05", 1.0, 10000.0, 10000.0),
        ],
        ids=["E0001", "E0002"],
    )
    result = run(_ctx(corpactions={"splits": splits}))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == PASS
    assert check.n_exceptions == 0
    assert "1 same-day multi-action (ticker, ex_date) group(s)" in check.measured


def test_corpactions_fail_ratio_duplicate_id_and_exact_duplicate() -> None:
    # H-1: violations are keyed on the vendor id + exact-duplicate rows, no
    # longer on (ticker, ex_date).
    splits = _splits(
        [
            ("BAD", "2022-06-01", 1.0, 2.0, 3.0),  # ratio 3.0 != 2/1
            ("DUP", "2024-01-05", 1.0, 2.0, 2.0),
            ("DUP", "2024-01-05", 1.0, 2.0, 2.0),  # exact-duplicate action row
            ("DID", "2024-02-05", 1.0, 3.0, 3.0),
            ("DID", "2024-02-06", 1.0, 4.0, 4.0),  # distinct action, REUSED vendor id
        ],
        ids=["E0001", "E0002", "E0003", "E0004", "E0004"],
    )
    result = run(_ctx(corpactions={"splits": splits}))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == FAIL
    ex = result.exceptions
    corp = ex[ex["check_id"] == CHECK_CORPACTIONS]
    assert set(corp["key"]) == {"ratio_mismatch", "duplicate_exact_row", "duplicate_id"}


def test_corpactions_missing_id_column_is_disclosed_not_failed() -> None:
    # The hermetic seam may lack the vendor id column: the exact-duplicate and
    # ratio classes still run; id-uniqueness is disclosed as not evaluable.
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)]).drop(columns=["id"])
    result = run(_ctx(corpactions={"splits": splits}))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == PASS
    assert "id-uniqueness not evaluable" in check.measured


def test_corpactions_skip_when_none() -> None:
    result = run(_ctx(corpactions=None))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == SKIPPED
    assert "corpactions" in check.detail


# ---------------------------------------------------------------------------
# run() wiring
# ---------------------------------------------------------------------------
def test_run_all_pass_is_pass_dimension() -> None:
    sidecars = {
        "2023-05": {
            "published": {"SMH": 5},
            "days_staged": {
                "2023-05-04": {"n_tickers": 1},
                "2023-05-05": {"n_tickers": 1},
            },
            "days_failed": {},
        }
    }
    presence = {"SMH": ["2023-05-04", "2023-05-05"]}
    manifest = _manifest([("SMH", 2023, 5, 100)])
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0)])
    bars = [("2023-05-04", "SMH", 240.0), ("2023-05-05", "SMH", 120.0)]
    result = run(
        _ctx(
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            load_iv=_make_load_iv(presence),
            month_sidecars=sidecars,
            strikes_manifest=manifest,
            load_bars=_make_load_bars(bars),
            corpactions={"splits": splits},
        )
    )
    assert result.dimension == "d3_pit"
    assert result.status == PASS
    assert len(result.exceptions) == 0
    assert {c.check_id for c in result.checks} == {
        CHECK_STRIKES_PIT,
        CHECK_MANIFEST_ASOF,
        CHECK_RAW_ADJ,
        CHECK_CORPACTIONS,
    }


def test_run_aggregates_exceptions_across_checks() -> None:
    sidecars = {
        "2024-01": {
            "published": {"AAA": 10},
            "days_staged": {"2024-01-02": {"n_tickers": 1}},
            "days_failed": {"2024-01-03": "BadZipFile"},
        }
    }
    presence = {"AAA": ["2024-01-02", "2024-01-03"]}
    manifest = _manifest([("AAA", 2024, 6, 50)])  # future-dated vs end 2024-01
    splits = _splits([("BAD", "2022-06-01", 1.0, 2.0, 3.0)])  # ratio mismatch
    result = run(
        _ctx(
            end=date(2024, 1, 31),
            load_iv=_make_load_iv(presence),
            month_sidecars=sidecars,
            strikes_manifest=manifest,
            corpactions={"splits": splits},
        )
    )
    assert result.status == FAIL
    ex = result.exceptions
    assert set(ex["check_id"]) == {
        CHECK_STRIKES_PIT,
        CHECK_MANIFEST_ASOF,
        CHECK_CORPACTIONS,
    }
    assert list(ex.columns) == [
        "dimension",
        "check_id",
        "dataset",
        "ticker",
        "date",
        "key",
        "detail",
    ]
