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
def _splits(records: list[tuple[str, str, float, float, float]]) -> pd.DataFrame:
    return pd.DataFrame(records, columns=["ticker", "ex_date", "split_from", "split_to", "ratio"])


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


def test_raw_adjusted_fail_flat_series() -> None:
    # Flat close across a real 2:1 split = split-ADJUSTED data leaked into RAW.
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
    ex = result.exceptions
    leaked = ex[(ex["check_id"] == CHECK_RAW_ADJ) & (ex["key"] == "flat_across_split")]
    assert list(leaked["ticker"]) == ["SMH"]
    assert list(leaked["date"]) == ["2023-05-05"]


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
    # Pins LOW #8 (exclusion mechanism): TIN's 1.05 ratio sits inside
    # RAW_ADJ_BAND, so a FLAT (adjusted-leaked) series is indistinguishable
    # from a real jump — it must be EXCLUDED and reported in measured, not
    # counted as confirming evidence. Old behavior evaluated it as in-band.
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
    assert "0 of 1 evaluated" in check.measured  # TIN not evaluated
    assert "1 excluded" in check.measured


def test_raw_adjusted_skip_when_all_splits_excluded() -> None:
    # Pins LOW #8 (skip rule): when EVERY in-window split sits inside the
    # undetectable band, nothing was verified — SKIPPED with that reason, not
    # PASS. Old behavior evaluated both flat series as in-band and PASSed.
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
    assert "all 2 in-window splits excluded" in check.detail


# ---------------------------------------------------------------------------
# check 4 — corpactions_spot_check
# ---------------------------------------------------------------------------
def test_corpactions_pass() -> None:
    splits = _splits([("SMH", "2023-05-05", 1.0, 2.0, 2.0), ("XOP", "2020-03-30", 4.0, 1.0, 0.25)])
    result = run(_ctx(corpactions={"splits": splits}))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == PASS
    assert check.n_exceptions == 0


def test_corpactions_fail_ratio_and_duplicate() -> None:
    splits = _splits(
        [
            ("BAD", "2022-06-01", 1.0, 2.0, 3.0),  # ratio 3.0 != 2/1
            ("DUP", "2024-01-05", 1.0, 2.0, 2.0),
            ("DUP", "2024-01-05", 1.0, 2.0, 2.0),  # duplicate (ticker, ex_date)
        ]
    )
    result = run(_ctx(corpactions={"splits": splits}))
    check = _find(result, CHECK_CORPACTIONS)
    assert check.status == FAIL
    ex = result.exceptions
    corp = ex[ex["check_id"] == CHECK_CORPACTIONS]
    assert set(corp["key"]) == {"ratio_mismatch", "duplicate"}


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
