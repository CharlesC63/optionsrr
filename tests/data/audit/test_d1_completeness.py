"""Hermetic tests for the d1 completeness dimension (P1.5.1).

Every seam is injected in-memory (no S3, no network): each of the six checks is
exercised on its PASS, FAIL (with exception rows), and SKIPPED paths. Fixtures
are deliberately small; the bulky ones are the partition-floor PASS case (the
8000 floor forces it large) and the truncated-day PASS case (the pre-declared
DISCLOSED_TRUNCATED_COUNT pins the disclosure at exactly 62 days
(83 -> 62 by the 2026-08-07 strikes heal: 21 days re-downloaded + re-transcoded).
"""

from __future__ import annotations

from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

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
    assert len(result.checks) == 6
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


def _raw_seam(present: dict[str, set[str]]):
    """raw_day_tickers fake: ISO date -> tickers in the raw vendor day file.

    Any day not in ``present`` is a verifiable vendor no-trade day (empty set),
    NOT an unverifiable one (None) — tests inject None explicitly.
    """
    return lambda day: present.get(day.isoformat(), set())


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
        raw_day_tickers=_raw_seam({}),
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == PASS
    assert len(exc) == 0


def test_session_gaps_fail_on_raw_proven_interior_hole() -> None:
    # AAA is missing 01-06 (interior to [01-04, 01-08]) AND the raw vendor day
    # file carries AAA that day: a provable transcode loss -> FAIL.
    panel = _panel(
        [("2016-01-04", "AAA"), ("2016-01-05", "AAA"), ("2016-01-07", "AAA"), ("2016-01-08", "AAA")]
    )
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=_raw_seam({"2016-01-06": {"AAA"}}),
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 1
    row = exc.iloc[0]
    assert row["ticker"] == "AAA"
    assert row["date"] == "2016-01-06"
    assert row["key"] == "raw_present_derived_missing"


def test_session_gaps_vendor_no_trade_day_is_not_a_fail() -> None:
    # Same interior hole, but the raw day file does NOT carry AAA: vendor
    # no-trade sparsity (the run-1 AACIU class) — inventoried, never failed.
    panel = _panel(
        [("2016-01-04", "AAA"), ("2016-01-05", "AAA"), ("2016-01-07", "AAA"), ("2016-01-08", "AAA")]
    )
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=_raw_seam({"2016-01-06": {"OTHER"}}),
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == PASS
    assert len(exc) == 0
    assert "1 interior calendar-missing" in check.measured
    assert "0 provable loss(es)" in check.measured


def test_session_gaps_absent_raw_day_file_fails() -> None:
    # An absent raw day file on a reconciled in-window session is itself a
    # mirror-level completeness defect -> FAIL (an addressable exception row),
    # never an "unverifiable" excuse: upstream mirror loss must not launder
    # the derived gap it caused.
    panel = _panel(
        [("2016-01-04", "AAA"), ("2016-01-05", "AAA"), ("2016-01-07", "AAA"), ("2016-01-08", "AAA")]
    )
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=lambda day: None,
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == FAIL
    assert len(exc) == 1
    assert exc.iloc[0]["key"] == "raw_day_file_absent"
    assert exc.iloc[0]["date"] == "2016-01-06"


def test_session_gaps_ticker_sample_is_stratified_not_head() -> None:
    # 30-ticker pool vs the default 25-ticker sample: the sample must be the
    # deterministic stratified pick (endpoints pinned), NOT pool[:25] — the
    # run-1 defect drew the alphabetical AAAD..AACPU SPAC cluster.
    tickers = [f"T{i:02d}" for i in range(30)]
    requested: list[str] = []

    def load_bars(want, *, start, end):
        requested.extend(want)
        return _panel([(d.isoformat(), want[0]) for d in _SESSIONS])

    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(tickers),
        load_bars=load_bars,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=_raw_seam({}),
    )
    check, _ = d1._check_session_gaps(ctx)
    assert check.status == PASS
    assert len(requested) == 25
    assert "T00" in requested and "T29" in requested  # endpoints pinned
    assert set(requested) != set(tickers[:25])  # not the alphabetical head


def test_session_gaps_multiplicity_first_recon_catches_common_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # With more missing days than the recon cap, the day missing from the MOST
    # tickers is reconciled FIRST (a lake-wide one-day transcode drop is a
    # multiplicity anomaly that a plain stratified pick could miss).
    monkeypatch.setattr(d1, "_RAW_RECON_DAY_CAP", 2)
    monkeypatch.setattr(d1, "_RAW_RECON_TOP_DAYS", 1)
    # AAA and BBB both miss 01-06 (multiplicity 2); AAA also misses 01-05 and
    # BBB also misses 01-07 (multiplicity 1 each). Cap 2 -> recon = {01-06 (top),
    # one stratified of the rest}. The planted loss on 01-06 must be caught.
    panel = _panel(
        [
            ("2016-01-04", "AAA"),
            ("2016-01-07", "AAA"),
            ("2016-01-08", "AAA"),
            ("2016-01-04", "BBB"),
            ("2016-01-05", "BBB"),
            ("2016-01-08", "BBB"),
        ]
    )
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA", "BBB"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=_raw_seam({"2016-01-06": {"AAA", "BBB"}}),
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == FAIL
    losses = exc[exc["key"] == "raw_present_derived_missing"]
    assert set(losses["date"]) == {"2016-01-06"}
    assert set(losses["ticker"]) == {"AAA", "BBB"}


def test_session_gaps_fail_when_manifest_claims_inwindow_bars_but_none_readable() -> None:
    # GONE has a 2016 manifest partition overlapping the window, but its bars
    # load returns zero rows. The sha256 manifest is a positive claim, so this
    # is a FAIL exception — the old behavior silently 'continue'd past it.
    panel = _panel([(d.isoformat(), "AAA") for d in _SESSIONS])
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA", "GONE"]),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=_raw_seam({}),
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 1
    row = exc[exc["ticker"] == "GONE"].iloc[0]
    assert "manifest_claims_bars_but_none_readable" in row["detail"]
    assert "massive-stocks/by-ticker/GONE/2016.parquet" in row["key"]


def test_session_gaps_zero_bars_outside_window_is_not_a_fail() -> None:
    # OLD's only manifest partition (2010) does NOT overlap the 2016 window, so
    # its empty load is a legitimate skip, not an unreadable-claim FAIL.
    panel = _panel([(d.isoformat(), "AAA") for d in _SESSIONS])
    ctx = _ctx(
        bars_sha256_lines=_bars_lines_for(["AAA"]) + _bars_lines_for(["OLD"], year=2010),
        load_bars=lambda tickers, *, start, end: panel,
        trading_sessions=lambda s, e: _SESSIONS,
        raw_day_tickers=_raw_seam({}),
    )
    check, exc = d1._check_session_gaps(ctx)
    assert check.status == PASS
    assert len(exc) == 0


def test_session_gaps_skipped_paths() -> None:
    no_loader = d1._check_session_gaps(_ctx(bars_sha256_lines=_bars_lines_for(["AAA"])))[0]
    assert no_loader.status == SKIPPED
    no_manifest = d1._check_session_gaps(_ctx(load_bars=lambda tickers, *, start, end: _panel([])))[
        0
    ]
    assert no_manifest.status == SKIPPED
    no_raw_seam = d1._check_session_gaps(
        _ctx(
            bars_sha256_lines=_bars_lines_for(["AAA"]),
            load_bars=lambda tickers, *, start, end: _panel([]),
        )
    )[0]
    assert no_raw_seam.status == SKIPPED
    assert "raw_day_tickers" in no_raw_seam.detail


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


def test_strikes_sample_restricted_to_window_and_stratified() -> None:
    # The 12 lexicographically-earliest complete months (2007-*) are OUTSIDE the
    # audit window and deliberately inconsistent (manifest rows, nothing
    # published). The old lexicographic head sampled exactly those and FAILed;
    # the window-restricted stratified sample never touches them.
    window_months = [f"2016-{m:02d}" for m in range(1, 13)] + [
        f"2017-{m:02d}" for m in range(1, 13)
    ]
    man_rows = [("AAA", 2007, m, 20, 100) for m in range(1, 13)]
    man_rows += [("AAA", int(mo[:4]), int(mo[5:]), 20, 100) for mo in window_months]
    sidecars: dict[str, dict[str, Any]] = {
        f"2007-{m:02d}": {"complete": True, "published": {}} for m in range(1, 13)
    }
    sidecars.update({mo: {"complete": True, "published": {"AAA": 100}} for mo in window_months})
    ctx = _ctx(
        start=date(2016, 1, 1),
        end=date(2017, 12, 31),
        strikes_manifest=_strikes(man_rows),
        month_sidecars=sidecars,
    )
    check, exc = d1._check_strikes_vs_sidecars(ctx)
    assert check.status == PASS
    assert len(exc) == 0
    assert "12 of 24 in-window" in check.measured


def test_stratified_sample_pins_endpoints_and_spreads_evenly() -> None:
    months = [f"2016-{m:02d}" for m in range(1, 13)] + [f"2017-{m:02d}" for m in range(1, 13)]
    picked = d1._stratified_sample(months, 12)
    assert len(picked) == 12
    assert picked[0] == "2016-01"  # earliest in-window complete month always included
    assert picked[-1] == "2017-12"  # latest in-window complete month always included
    idx = [months.index(p) for p in picked]
    assert idx == sorted(idx)
    # even spread: over a 24-month pool no two consecutive picks are >3 apart.
    assert max(b - a for a, b in pairwise(idx)) <= 3
    # fewer candidates than the sample size -> take them all, order preserved.
    assert d1._stratified_sample(months[:5], 12) == months[:5]


# --- check 4: strikes_month_metadata_recon ----------------------------------
def _staged(month: str, n: int) -> dict[str, int]:
    return {f"{month}-{d:02d}": 1 for d in range(1, n + 1)}


def test_metadata_recon_pass() -> None:
    man = _strikes([("AAA", 2016, 1, 20, 100), ("BBB", 2016, 1, 18, 50)])
    sidecars = {
        "2016-01": {
            "complete": True,
            "published": {"AAA": 100, "BBB": 50},
            "days_staged": _staged("2016-01", 20),
        }
    }
    check, exc = d1._check_strikes_month_metadata_recon(
        _ctx(strikes_manifest=man, month_sidecars=sidecars)
    )
    assert check.status == PASS
    assert len(exc) == 0
    assert "1 complete in-window month(s) reconciled; 0 inconsistent" in check.measured


def test_metadata_recon_fail_n_days_and_count_level() -> None:
    # AAA claims 25 manifest days against only 20 staged, and the sidecar
    # publishes 1 ticker where the manifest carries 2 with rows: one month,
    # two addressable exception rows.
    man = _strikes([("AAA", 2016, 1, 25, 100), ("BBB", 2016, 1, 10, 50)])
    sidecars = {
        "2016-01": {
            "complete": True,
            "published": {"AAA": 100},
            "days_staged": _staged("2016-01", 20),
        }
    }
    check, exc = d1._check_strikes_month_metadata_recon(
        _ctx(strikes_manifest=man, month_sidecars=sidecars)
    )
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 2
    n_days_row = exc[exc["ticker"] == "AAA"].iloc[0]
    assert "n_days 25 > sidecar staged-day count 20" in n_days_row["detail"]
    count_row = exc[exc["ticker"] == ""].iloc[0]
    assert "published-ticker count 1" in count_row["detail"]
    assert "manifest ticker count 2" in count_row["detail"]


def test_metadata_recon_covers_all_inwindow_months_beyond_the_deep_sample() -> None:
    # 24 complete in-window months — twice the 12-month deep sample — with the
    # single inconsistency planted in 2016-02 (a month the stratified deep
    # sample does not pick). The metadata recon reads EVERY month and must
    # still catch it, while the deep-sample check stays green.
    months = [f"2016-{m:02d}" for m in range(1, 13)] + [f"2017-{m:02d}" for m in range(1, 13)]
    man_rows = [("AAA", int(mo[:4]), int(mo[5:]), 20, 100) for mo in months]
    sidecars: dict[str, dict[str, Any]] = {
        mo: {"complete": True, "published": {"AAA": 100}, "days_staged": _staged(mo, 20)}
        for mo in months
    }
    sidecars["2016-02"]["days_staged"] = _staged("2016-02", 15)  # 20 claimed > 15 staged
    ctx = _ctx(
        start=date(2016, 1, 1),
        end=date(2017, 12, 31),
        strikes_manifest=_strikes(man_rows),
        month_sidecars=sidecars,
    )
    check, exc = d1._check_strikes_month_metadata_recon(ctx)
    assert check.status == FAIL
    assert list(exc["date"]) == ["2016-02"]
    assert "24 complete in-window month(s) reconciled; 1 inconsistent" in check.measured
    assert d1._check_strikes_vs_sidecars(ctx)[0].status == PASS


def test_metadata_recon_skipped_paths() -> None:
    assert d1._check_strikes_month_metadata_recon(_ctx(month_sidecars={}))[0].status == SKIPPED
    assert (
        d1._check_strikes_month_metadata_recon(_ctx(strikes_manifest=_strikes([])))[0].status
        == SKIPPED
    )


# --- check 5: truncated_days_inventory --------------------------------------
def _disclosed_62() -> tuple[tuple[str, ...], dict[str, dict[str, Any]]]:
    """Exactly DISCLOSED_TRUNCATED_COUNT days spread over 2022-01..2022-03 sidecars."""
    days = [(date(2022, 1, 1) + timedelta(days=i)).isoformat() for i in range(62)]
    sidecars: dict[str, dict[str, Any]] = {}
    for day in days:
        month = day[:7]
        sidecars.setdefault(month, {"days_failed": {}})["days_failed"][day] = "truncated zip"
    return tuple(days), sidecars


def test_truncated_days_pass_exact_match() -> None:
    days, sidecars = _disclosed_62()
    ctx = _ctx(month_sidecars=sidecars, known_truncated_days=days)
    check, exc = d1._check_truncated_days(ctx)
    assert check.status == PASS
    assert len(exc) == 0


def test_truncated_days_pass_detail_carries_blast_radius() -> None:
    # A PASS must still disclose the blast radius: the per-year histogram of
    # the disclosed days and the affected sidecar month list.
    days, sidecars = _disclosed_62()
    check, _ = d1._check_truncated_days(_ctx(month_sidecars=sidecars, known_truncated_days=days))
    assert check.status == PASS
    assert "2022=62" in check.detail  # per-year histogram
    for month in ("2022-01", "2022-02", "2022-03"):  # affected month list
        assert month in check.detail


def test_truncated_days_fail_when_disclosed_count_drifts_from_constant() -> None:
    # live == disclosed EXACTLY, but the disclosure carries 2 days, not the
    # pre-declared 62: editing the disclosure file without updating the
    # constant in the same PR must FAIL (the old display-only count passed).
    sidecars = {
        "2022-03": {"days_failed": {"2022-03-01": "truncated zip", "2022-03-02": "truncated zip"}}
    }
    ctx = _ctx(month_sidecars=sidecars, known_truncated_days=("2022-03-01", "2022-03-02"))
    check, exc = d1._check_truncated_days(ctx)
    assert d1.DISCLOSED_TRUNCATED_COUNT == 62  # the pre-declared constant itself
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 1
    assert "DISCLOSED_TRUNCATED_COUNT 83" in exc.iloc[0]["detail"]


def test_truncated_days_fail_on_new_and_removed() -> None:
    sidecars = {
        "2022-03": {"days_failed": {"2022-03-01": "truncated zip", "2022-03-03": "short read"}}
    }
    # disclosed set contains 01 (matches) + 09 (absent live) but NOT 03 (new
    # live); the 2-day disclosure also trips the count pin (2 != 83).
    ctx = _ctx(month_sidecars=sidecars, known_truncated_days=("2022-03-01", "2022-03-09"))
    check, exc = d1._check_truncated_days(ctx)
    assert check.status == FAIL
    assert check.n_exceptions == len(exc) == 3
    new_row = exc[exc["date"] == "2022-03-03"].iloc[0]
    assert new_row["key"] == "2022-03"  # blast radius: month
    assert "short read" in new_row["detail"]  # blast radius: reason
    removed_row = exc[exc["date"] == "2022-03-09"].iloc[0]
    assert "no longer present" in removed_row["detail"]


def test_truncated_days_skipped_when_no_sidecars() -> None:
    assert d1._check_truncated_days(_ctx())[0].status == SKIPPED


# --- check 6: iv_surface_denominator ---------------------------------------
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
    # iv_surface (1) + truncated_days (1 new day + 1 count-pin drift, 0 != 83)
    # -> all three land in the frame.
    assert len(result.exceptions) == 3
    assert set(result.exceptions.columns) == set(
        ("dimension", "check_id", "dataset", "ticker", "date", "key", "detail")
    )
