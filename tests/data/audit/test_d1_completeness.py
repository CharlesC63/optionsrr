"""Hermetic tests for the d1 completeness dimension (P1.5.1).

Every seam is injected in-memory (no S3, no network): each of the five checks is
exercised on its PASS, FAIL (with exception rows), and SKIPPED paths. Fixtures
are deliberately small; the only bulky one is the partition-floor PASS case,
which the floor constant (8000) forces to be large.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.audit import d1_completeness as d1
from optionsr.data.audit.types import FAIL, PASS, SKIPPED, AuditContext

_ZERO_SHA = "0" * 64


def _ctx(**kw: object) -> AuditContext:
    base: dict[str, object] = dict(
        as_of="2026-07-12",
        start=date(2016, 1, 4),
        end=date(2016, 1, 8),
        out_dir=Path("."),
        trading_sessions=lambda s, e: [],
    )
    base.update(kw)
    return AuditContext(**base)  # type: ignore[arg-type]


def _bars_lines(per_year: dict[int, int]) -> list[str]:
    lines: list[str] = []
    for year, n in per_year.items():
        for i in range(n):
            lines.append(f"{_ZERO_SHA}  massive-stocks/by-ticker/T{i:05d}/{year}.parquet")
    return lines


def _bars_lines_for(tickers: list[str], year: int = 2016) -> list[str]:
    return [f"{_ZERO_SHA}  massive-stocks/by-ticker/{tk}/{year}.parquet" for tk in tickers]


def _panel(rows: list[tuple[str, str]]) -> pd.DataFrame:
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk in rows], names=["trade_date", "ticker"]
    )
    return pd.DataFrame({"close": [1.0] * len(rows)}, index=idx)


def _strikes(rows: list[tuple[str, int, int, int, int]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["ticker", "yyyy", "mm", "n_days", "n_rows"])


def _ivm(rows: list[tuple[str, int, int, int, int, int]]) -> pd.DataFrame:
    return pd.DataFrame(
        rows, columns=["ticker", "yyyy", "mm", "n_days", "n_rows", "derivation_version"]
    )


def _find(result: d1.DimensionResult, check_id: str) -> object:
    return next(c for c in result.checks if c.check_id == check_id)


# --- module contract --------------------------------------------------------
def test_module_contract_shape() -> None:
    assert d1.DIMENSION == "d1_completeness"
    assert d1.TITLE
    ids = {t.check_id for t in d1.THRESHOLDS}
    produced = {c.check_id for c in d1.run(_ctx()).checks}
    assert ids == produced
    # thresholds are pre-declared constants, each with a rationale.
    assert all(t.rationale for t in d1.THRESHOLDS)


def test_run_all_none_skips_every_check() -> None:
    result = d1.run(_ctx())
    assert len(result.checks) == 5
    assert all(c.status == SKIPPED for c in result.checks)
    assert result.status == "PASS-WITH-SKIPS"
    assert len(result.exceptions) == 0


# --- check 1: bars_manifest_reconciliation ---------------------------------
def test_bars_manifest_pass() -> None:
    lines = _bars_lines({y: d1._PARTITION_FLOOR for y in range(2016, 2026)})
    check, exc = d1._check_bars_manifest(_ctx(bars_sha256_lines=lines))
    assert check.status == PASS
    assert len(exc) == 0
    assert check.threshold == d1._criterion("bars_manifest_reconciliation")


def test_bars_manifest_fail_below_floor_and_missing_year() -> None:
    # All present years are far below the floor and 2020 is missing entirely.
    per_year = {y: 10 for y in range(2016, 2026) if y != 2020}
    check, exc = d1._check_bars_manifest(_ctx(bars_sha256_lines=_bars_lines(per_year)))
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 10  # every year 2016..2025
    assert (exc["date"] == "2020").any()
    missing_2020 = exc[exc["date"] == "2020"]["detail"].iloc[0]
    assert "0 by-ticker partitions" in missing_2020


def test_bars_manifest_skipped_when_seam_none() -> None:
    check, exc = d1._check_bars_manifest(_ctx(bars_sha256_lines=None))
    assert check.status == SKIPPED
    assert "None" in check.detail
    assert len(exc) == 0


# --- check 2: bars_session_gaps --------------------------------------------
_SESSIONS = [
    date(2016, 1, 4),
    date(2016, 1, 5),
    date(2016, 1, 6),
    date(2016, 1, 7),
    date(2016, 1, 8),
]


def test_session_gaps_pass_and_boundary_sparsity_ignored() -> None:
    # AAA trades every session; BBB is listed late (first bar 01-06) so its
    # pre-listing days 04/05 are BEFORE its [first,last] and never count.
    panel = _panel(
        [(d.isoformat(), "AAA") for d in _SESSIONS]
        + [("2016-01-06", "BBB"), ("2016-01-07", "BBB"), ("2016-01-08", "BBB")]
    )
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA", "BBB"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == PASS
    assert len(exc) == 0


def test_session_gaps_fail_on_interior_hole() -> None:
    # AAA is missing 01-06, which is INTERIOR to its [01-04, 01-08] span.
    panel = _panel(
        [("2016-01-04", "AAA"), ("2016-01-05", "AAA"), ("2016-01-07", "AAA"), ("2016-01-08", "AAA")]
    )
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 1
    row = exc.iloc[0]
    assert row["ticker"] == "AAA"
    assert row["date"] == "2016-01-06"


def test_session_gaps_skipped_paths() -> None:
    no_loader = d1._check_session_gaps(_ctx(bars_sha256_lines=_bars_lines_for(["AAA"])))[0]
    assert no_loader.status == SKIPPED
    no_manifest = d1._check_session_gaps(_ctx(load_bars=lambda tickers, *, start, end: _panel([])))[
        0
    ]
    assert no_manifest.status == SKIPPED


# --- check 3: strikes_manifest_vs_sidecars ---------------------------------
def test_strikes_vs_sidecars_pass() -> None:
    man = _strikes([("AAA", 2016, 1, 20, 100), ("BBB", 2016, 1, 20, 50)])
    sidecars = {
        "2016-01": {
            "complete": True,
            "published": {"AAA": 100, "BBB": 50},
            "days_failed": {},
            "days_staged": {},
        }
    }
    check, exc = d1._check_strikes_vs_sidecars(_ctx(strikes_manifest=man, month_sidecars=sidecars))
    assert check.status == PASS
    assert len(exc) == 0


def test_strikes_vs_sidecars_fail_symmetric_difference() -> None:
    # Manifest has AAA + CCC (n_rows>0) and a ZZZ with n_rows=0 (excluded);
    # sidecar publishes AAA + DDD and an EEE with 0 rows (excluded).
    man = _strikes([("AAA", 2016, 1, 20, 100), ("CCC", 2016, 1, 20, 30), ("ZZZ", 2016, 1, 20, 0)])
    sidecars = {
        "2016-01": {
            "complete": True,
            "published": {"AAA": 100, "DDD": 5, "EEE": 0},
            "days_failed": {},
            "days_staged": {},
        }
    }
    check, exc = d1._check_strikes_vs_sidecars(_ctx(strikes_manifest=man, month_sidecars=sidecars))
    assert check.status == FAIL
    tickers = set(exc["ticker"])
    assert tickers == {"CCC", "DDD"}
    assert "ZZZ" not in tickers and "EEE" not in tickers


def test_strikes_vs_sidecars_skipped_paths() -> None:
    assert d1._check_strikes_vs_sidecars(_ctx(month_sidecars={}))[0].status == SKIPPED
    assert d1._check_strikes_vs_sidecars(_ctx(strikes_manifest=_strikes([])))[0].status == SKIPPED


# --- check 4: truncated_days_inventory -------------------------------------
def test_truncated_days_pass_exact_match() -> None:
    sidecars = {
        "2022-03": {"days_failed": {"2022-03-01": "truncated zip", "2022-03-02": "truncated zip"}}
    }
    ctx = _ctx(month_sidecars=sidecars, known_truncated_days=("2022-03-01", "2022-03-02"))
    check, exc = d1._check_truncated_days(ctx)
    assert check.status == PASS
    assert len(exc) == 0


def test_truncated_days_fail_on_new_and_removed() -> None:
    sidecars = {
        "2022-03": {"days_failed": {"2022-03-01": "truncated zip", "2022-03-03": "short read"}}
    }
    # disclosed set contains 01 (matches) + 09 (absent live) but NOT 03 (new live).
    ctx = _ctx(month_sidecars=sidecars, known_truncated_days=("2022-03-01", "2022-03-09"))
    check, exc = d1._check_truncated_days(ctx)
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 2
    new_row = exc[exc["date"] == "2022-03-03"].iloc[0]
    assert new_row["key"] == "2022-03"  # blast radius: month
    assert "short read" in new_row["detail"]  # blast radius: reason
    removed_row = exc[exc["date"] == "2022-03-09"].iloc[0]
    assert "no longer present" in removed_row["detail"]


def test_truncated_days_skipped_when_no_sidecars() -> None:
    assert d1._check_truncated_days(_ctx())[0].status == SKIPPED


# --- check 5: iv_surface_denominator ---------------------------------------
def test_iv_surface_pass_within_window() -> None:
    # CCC/2020-05 is AFTER the derivation window end (2016-01) -> excluded, so a
    # full-coverage 2016-01 with an out-of-window row still PASSes.
    man = _strikes([("AAA", 2016, 1, 20, 100), ("BBB", 2016, 1, 20, 50), ("CCC", 2020, 5, 20, 70)])
    ivm = _ivm([("AAA", 2016, 1, 20, 100, 1), ("BBB", 2016, 1, 20, 50, 1)])
    check, exc = d1._check_iv_surface_denominator(
        _ctx(strikes_manifest=man, iv_surface_manifest=ivm)
    )
    assert check.status == PASS
    assert len(exc) == 0
    assert "1.0000" in check.measured


def test_iv_surface_fail_missing_in_window_row() -> None:
    man = _strikes([("AAA", 2016, 1, 20, 100), ("BBB", 2016, 1, 20, 50)])
    ivm = _ivm([("AAA", 2016, 1, 20, 100, 1)])  # BBB missing
    check, exc = d1._check_iv_surface_denominator(
        _ctx(strikes_manifest=man, iv_surface_manifest=ivm)
    )
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 1
    row = exc.iloc[0]
    assert row["ticker"] == "BBB"
    assert row["date"] == "2016-01"


def test_iv_surface_skipped_when_manifest_none() -> None:
    man = _strikes([("AAA", 2016, 1, 20, 100)])
    check, _ = d1._check_iv_surface_denominator(
        _ctx(strikes_manifest=man, iv_surface_manifest=None)
    )
    assert check.status == SKIPPED
    assert "in flight" in check.detail
    # also skips when the strikes denominator is absent
    only_iv = d1._check_iv_surface_denominator(
        _ctx(iv_surface_manifest=_ivm([("AAA", 2016, 1, 20, 100, 1)]))
    )[0]
    assert only_iv.status == SKIPPED


# --- run() aggregation ------------------------------------------------------
def test_run_aggregates_exceptions_and_fails() -> None:
    man = _strikes([("AAA", 2016, 1, 20, 100), ("BBB", 2016, 1, 20, 50)])
    ivm = _ivm([("AAA", 2016, 1, 20, 100, 1)])  # BBB missing -> d5 FAIL
    sidecars = {"2022-03": {"days_failed": {"2022-03-03": "short read"}, "complete": False}}
    ctx = _ctx(
        strikes_manifest=man,
        iv_surface_manifest=ivm,
        month_sidecars=sidecars,
        known_truncated_days=(),
    )
    result = d1.run(ctx)
    assert result.status == FAIL
    # iv_surface (1) + truncated_days (1 new day) -> both land in the frame.
    assert len(result.exceptions) == 2
    assert set(result.exceptions.columns) == set(
        ("dimension", "check_id", "dataset", "ticker", "date", "key", "detail")
    )
