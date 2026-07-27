"""Hermetic tests for the iv_surface derivation (P1.3, LOCK-048 am-001 A3).

Constructive fixtures with closed-form answers exercise the C-0 estimators;
a dict-backed fake S3 client exercises the job rails (R3' version guard,
local-only ingress doctrine, sidecar resume, coverage manifest). No network,
no real bucket, no real lake.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
from pathlib import Path

import pandas as pd
import pytest

from optionsr.ingest.orats.iv_surface import (
    IV_SURFACE_MANIFEST_KEY,
    OUT_COLUMNS,
    DerivationVersionError,
    LocalOnlyClient,
    LocalOnlyDoctrineError,
    PercentileState,
    attach_iv_pctile,
    derive_month_frame,
    run_derivation,
    run_ticker,
)
from optionsr.ingest.orats.iv_surface_validation import (
    ACCEPTANCE_THRESHOLDS,
    _column_stats,
    _vendor_skew25,
    run_validation,
)
from optionsr.ingest.orats.paths import MonthPartition
from optionsr.lib.s3_budget import S3Budget

_BUCKET = "test-bucket"


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def _chain(
    trade_date: str,
    ticker: str,
    expir_date: str,
    legs: list[tuple[str, float, float]],
) -> pd.DataFrame:
    """One (trade_date, expiry) slice of a strikes partition: (type, delta, mid_iv)."""
    return pd.DataFrame(
        {
            "trade_date": trade_date,
            "ticker": ticker,
            "expir_date": expir_date,
            "option_type": [o for o, _, _ in legs],
            "delta": [d for _, d, _ in legs],
            "mid_iv": [iv for _, _, iv in legs],
        }
    )


#: ATM at delta 0.50 == 0.20 by construction (calls 0.6->0.22, 0.4->0.18);
#: 25-delta call == 0.16 and 25-delta put == 0.19 land as exact hits.
_STANDARD_LEGS: list[tuple[str, float, float]] = [
    ("C", 0.60, 0.22),
    ("C", 0.40, 0.18),
    ("C", 0.25, 0.16),
    ("P", -0.25, 0.19),
    ("P", -0.50, 0.21),
]


def _standard_month(ticker: str = "AAA") -> pd.DataFrame:
    """Two trading days, one expiry 35/34 days out (flat-fallback 30d node)."""
    return pd.concat(
        [
            _chain("2024-01-02", ticker, "2024-02-06", _STANDARD_LEGS),
            _chain("2024-01-03", ticker, "2024-02-06", _STANDARD_LEGS),
        ],
        ignore_index=True,
    )


def _write_strikes_partition(
    lake_cache: Path, ticker: str, year: int, month: int, frame: pd.DataFrame
) -> Path:
    path = MonthPartition(ticker=ticker, source="strikes", year=year, month=month).local_path(
        lake_cache
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)
    return path


class _FakeS3:
    """Dict-backed S3 (get/head/put) that records every call per method."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.get_keys: list[str] = []
        self.head_keys: list[str] = []
        self.put_keys: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.get_keys.append(Key)
        if Key not in self.objects:
            raise _no_such_key()
        return {"Body": io.BytesIO(self.objects[Key])}

    def head_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.head_keys.append(Key)
        if Key not in self.objects:
            raise _no_such_key()
        blob = self.objects[Key]
        return {"ContentLength": len(blob), "ETag": f'"{hashlib.md5(blob).hexdigest()}"'}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        self.put_keys.append(Key)
        self.objects[Key] = bytes(Body)
        return {}


def _no_such_key() -> Exception:
    exc = Exception("NoSuchKey")
    exc.response = {"Error": {"Code": "NoSuchKey"}}  # type: ignore[attr-defined]
    return exc


def _budget() -> S3Budget:
    return S3Budget(max_requests=10_000, max_bytes=10**9)


def _run(fake: _FakeS3, lake: Path, staging: Path, **kw: object) -> dict[str, int]:
    return run_derivation(
        [(2024, 1)],
        tickers=None,
        lake_cache=lake,
        staging_root=staging,
        budget=kw.pop("budget", None) or _budget(),  # type: ignore[arg-type]
        client_factory=lambda: fake,
        bucket=_BUCKET,
        **kw,  # type: ignore[arg-type]
    )


# --------------------------------------------------------------------------
# Estimators (C-0 golden answers computed in-test)
# --------------------------------------------------------------------------


def test_atm_interpolation_recovers_constructed_value() -> None:
    out = derive_month_frame(_standard_month())
    assert list(out["trade_date"]) == ["2024-01-02", "2024-01-03"]
    # delta 0.5 sits midway between 0.6->0.22 and 0.4->0.18: exactly 0.20,
    # served flat from the single 35d expiry (inside the [T-10, T+15] window).
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.20)
    assert out["n_expiries_used_30d"].iloc[0] == 1
    # n_support: calls with 0.25 <= delta <= 0.75 -> 0.6, 0.4, 0.25
    assert out["atm_support_30d"].iloc[0] == 3
    # 60d/90d: no bracket, no expiry within the flat window -> NaN
    assert math.isnan(out["atm_iv_60d"].iloc[0])
    assert math.isnan(out["atm_iv_90d"].iloc[0])
    assert math.isnan(out["term_slope_30_90"].iloc[0])
    assert list(out.columns) == list(OUT_COLUMNS)


def test_total_variance_interpolation_golden() -> None:
    # Two expiries: 20d @ ATM 0.20 and 40d @ ATM 0.30 (both exact by construction).
    legs_20 = [("C", 0.60, 0.20), ("C", 0.40, 0.20)]
    legs_40 = [("C", 0.60, 0.30), ("C", 0.40, 0.30)]
    frame = pd.concat(
        [
            _chain("2024-01-02", "AAA", "2024-01-22", legs_20),  # dte 20
            _chain("2024-01-02", "AAA", "2024-02-11", legs_40),  # dte 40
        ],
        ignore_index=True,
    )
    out = derive_month_frame(frame)
    # Linear in TOTAL VARIANCE: tv = iv^2 * dte; w = (30-20)/(40-20) = 0.5.
    tv_20 = 0.20**2 * 20
    tv_40 = 0.30**2 * 40
    expected = math.sqrt((tv_20 + 0.5 * (tv_40 - tv_20)) / 30)
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(expected)
    assert out["n_expiries_used_30d"].iloc[0] == 2
    # 60d/90d: both expiries below target, none within [T-10, T+15] -> NaN.
    assert math.isnan(out["atm_iv_60d"].iloc[0])


def test_skew_golden_sqrt_time_weights() -> None:
    legs_20 = [("C", 0.60, 0.20), ("C", 0.40, 0.20), ("C", 0.25, 0.18), ("P", -0.25, 0.22)]
    legs_40 = [("C", 0.60, 0.30), ("C", 0.40, 0.30), ("C", 0.25, 0.27), ("P", -0.25, 0.33)]
    frame = pd.concat(
        [
            _chain("2024-01-02", "AAA", "2024-01-22", legs_20),
            _chain("2024-01-02", "AAA", "2024-02-11", legs_40),
        ],
        ignore_index=True,
    )
    out = derive_month_frame(frame)
    skew_20 = 0.22 - 0.18
    skew_40 = 0.33 - 0.27
    w_hi = (math.sqrt(30) - math.sqrt(20)) / (math.sqrt(40) - math.sqrt(20))
    assert out["skew_30d"].iloc[0] == pytest.approx((1 - w_hi) * skew_20 + w_hi * skew_40)


def test_skew_nan_when_one_side_lacks_support() -> None:
    # No put anywhere near -0.25 (tolerance 0.15) -> skew NaN, ATM still fine.
    legs = [("C", 0.60, 0.22), ("C", 0.40, 0.18), ("C", 0.25, 0.16), ("P", -0.80, 0.30)]
    out = derive_month_frame(_chain("2024-01-02", "AAA", "2024-02-06", legs))
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.20)
    assert math.isnan(out["skew_30d"].iloc[0])


def test_expiry_without_near_atm_support_contributes_nothing() -> None:
    # Best call is 0.70 -> |0.70-0.50| = 0.20 > 0.15 tolerance, no bracket.
    legs = [("C", 0.70, 0.25), ("C", 0.95, 0.40)]
    out = derive_month_frame(_chain("2024-01-02", "AAA", "2024-02-06", legs))
    assert math.isnan(out["atm_iv_30d"].iloc[0])
    assert out["n_expiries_used_30d"].iloc[0] == 0
    assert out["atm_support_30d"].iloc[0] == 0


def test_nearest_fallback_within_tolerance() -> None:
    # Only one usable call at 0.42: no bracket, |0.42-0.50| = 0.08 <= 0.15.
    legs = [("C", 0.42, 0.19)]
    out = derive_month_frame(_chain("2024-01-02", "AAA", "2024-02-06", legs))
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.19)


# --------------------------------------------------------------------------
# iv_pctile_1y — warm-up rule + percentile correctness
# --------------------------------------------------------------------------


def test_warmup_251_nan_252nd_finite_and_percentile_exact() -> None:
    state = PercentileState()
    results = [state.update(float(i)) for i in range(1, 253)]  # ascending 1..252
    assert all(math.isnan(r) for r in results[:251])  # warm-up rule (BLOCKER fix)
    # 252nd observation: today (252) is the max of the full window -> 100.0.
    assert results[251] == pytest.approx(100.0)
    # Next value 0.5 is the min of its window (2..252, 0.5): average rank 1.
    assert state.update(0.5) == pytest.approx(1 / 252 * 100.0)


def test_percentile_average_rank_ties() -> None:
    state = PercentileState()
    for _ in range(252):
        result = state.update(1.0)
    # All 252 values identical: average rank = (0 + (252+1)/2) / 252.
    assert result == pytest.approx((253 / 2) / 252 * 100.0)


def test_percentile_state_carries_across_month_frames() -> None:
    state = PercentileState()
    state.values = [float(i) for i in range(251)]  # 251 prior observations
    month = attach_iv_pctile(derive_month_frame(_standard_month()), state)
    # First row completes the 252-observation window -> finite; today's 0.20
    # exceeds only the prior 0.0: average rank = 1 + (1+1)/2 = 2 of 252.
    assert math.isfinite(month["iv_pctile_1y"].iloc[0])
    assert math.isfinite(month["iv_pctile_1y"].iloc[1])
    assert month["iv_pctile_1y"].iloc[0] == pytest.approx((1 + (1 + 1) / 2) / 252 * 100.0)


def test_run_ticker_rejects_non_chronological_months(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="chronological"):
        run_ticker(
            "AAA",
            [(2024, 2), (2024, 1)],
            lake_cache=tmp_path,
            staging_root=tmp_path / "staging",
            budget=_budget(),
            client=_FakeS3(),
            bucket=_BUCKET,
            recorded_versions={},
        )


# --------------------------------------------------------------------------
# Job rails: publish, manifest, doctrine, resume, version guard
# --------------------------------------------------------------------------


def test_run_derivation_publishes_partitions_and_manifest(tmp_path: Path) -> None:
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    _write_strikes_partition(lake, "BBB", 2024, 1, _standard_month("BBB"))
    fake = _FakeS3()
    totals = _run(fake, lake, staging)
    assert totals["published"] == 2 and totals["tickers"] == 2

    part = MonthPartition(ticker="AAA", source="iv_surface", year=2024, month=1)
    data_key = part.s3_key("historical")
    assert data_key in fake.objects
    df = pd.read_parquet(io.BytesIO(fake.objects[data_key]))
    assert list(df.columns) == list(OUT_COLUMNS)
    assert list(df["trade_date"]) == ["2024-01-02", "2024-01-03"]
    assert df["atm_iv_30d"].iloc[0] == pytest.approx(0.20)
    assert df["n_expiries_used_30d"].dtype == "int64"
    assert part.s3_key("historical", manifest=True) in fake.objects  # sibling manifest json

    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert list(uni.columns) == ["ticker", "yyyy", "mm", "n_days", "n_rows", "derivation_version"]
    assert set(
        zip(uni["ticker"], uni["yyyy"], uni["mm"], uni["derivation_version"], strict=True)
    ) == {
        ("AAA", 2024, 1, 1),
        ("BBB", 2024, 1, 1),
    }
    assert uni.set_index("ticker")["n_days"].to_dict() == {"AAA": 2, "BBB": 2}


def test_local_only_doctrine_no_data_gets(tmp_path: Path) -> None:
    """The job must never GET data objects — its only legal GET is its manifest."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, staging)
    assert set(fake.get_keys) <= {IV_SURFACE_MANIFEST_KEY}
    # ...and the wrapper enforces it in code, not just by convention:
    guarded = LocalOnlyClient(fake)
    with pytest.raises(LocalOnlyDoctrineError, match="LOCAL strikes mirror"):
        guarded.get_object(Bucket=_BUCKET, Key="historical/AAA/strikes/yyyy=2024/mm=01/x.parquet")


def test_absent_local_month_is_skipped_and_counted(tmp_path: Path) -> None:
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    fake = _FakeS3()
    totals = run_derivation(
        [(2024, 1), (2024, 2)],
        tickers=["ZZZ"],  # nothing on disk for it
        lake_cache=lake,
        staging_root=staging,
        budget=_budget(),
        client_factory=lambda: fake,
        bucket=_BUCKET,
    )
    assert totals["absent"] == 2 and totals["published"] == 0
    assert set(fake.get_keys) <= {IV_SURFACE_MANIFEST_KEY}  # zero data GETs
    done = json.loads((staging / "ZZZ.json").read_text())
    assert done["months_absent"] == ["2024-01", "2024-02"] and done["complete"]


def test_resume_done_record_skips_completed_tickers(tmp_path: Path) -> None:
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, staging)
    puts_after_first = len(fake.put_keys)

    totals = _run(fake, lake, staging)
    assert totals["skipped_done"] == 1 and totals["published"] == 0
    # Only the end-of-run manifest merge PUT happens on resume.
    assert [k for k in fake.put_keys[puts_after_first:]] == [IV_SURFACE_MANIFEST_KEY]


def test_crash_resume_republish_is_byte_identical_and_skips_put(tmp_path: Path) -> None:
    """An incomplete ticker re-derives from scratch; identical bytes skip the PUT."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, staging)
    # Simulate a crash AFTER the month published but BEFORE ticker completion.
    done_path = staging / "AAA.json"
    done = json.loads(done_path.read_text())
    done["complete"] = False
    done_path.write_text(json.dumps(done))

    data_key = MonthPartition("AAA", "iv_surface", 2024, 1).s3_key("historical")
    puts_before = fake.put_keys.count(data_key)
    totals = _run(fake, lake, staging)
    assert totals["byte_identical"] == 1 and totals["published"] == 0
    assert fake.put_keys.count(data_key) == puts_before  # no re-upload


def test_version_bump_guard(tmp_path: Path) -> None:
    """Existing key + different bytes + same version -> hard error; +version -> allowed."""
    lake, staging1 = tmp_path / "lake", tmp_path / "staging1"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, staging1)

    # The source month changes (e.g. deep-window re-derivation): new bytes.
    changed = _standard_month("AAA")
    changed["mid_iv"] = changed["mid_iv"] + 0.01
    _write_strikes_partition(lake, "AAA", 2024, 1, changed)

    with pytest.raises(DerivationVersionError, match="derivation-version"):
        _run(fake, lake, tmp_path / "staging2")  # same version 1 -> refuse

    totals = _run(fake, lake, tmp_path / "staging3", derivation_version=2)
    assert totals["published"] == 1
    data_key = MonthPartition("AAA", "iv_surface", 2024, 1).s3_key("historical")
    df = pd.read_parquet(io.BytesIO(fake.objects[data_key]))
    assert df["atm_iv_30d"].iloc[0] == pytest.approx(0.21)  # the v2 bytes landed
    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert uni.loc[uni["ticker"] == "AAA", "derivation_version"].tolist() == [2]


def test_version_downgrade_is_refused(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, tmp_path / "staging1", derivation_version=2)
    with pytest.raises(DerivationVersionError, match="downgrade"):
        _run(fake, lake, tmp_path / "staging2", derivation_version=1)


def test_orphan_partition_refuses_silent_overwrite(tmp_path: Path) -> None:
    """A partition in S3 with NO coverage-manifest row is never blind-overwritten.

    Regression: the R3' existence probe was gated on ``if recorded is not None``,
    so the exact state an R4 budget HALT produces — partition PUT, coverage
    manifest not yet merged (``merge_universe_manifest`` runs only every
    ``merge_every`` tickers and once at the end) — let a later run overwrite
    different bytes at an UNCHANGED derivation_version, with no head_object and
    no log line. ``iv_surface_v2`` imports this same ``_publish_partition``, so
    this guards both.
    """
    lake = tmp_path / "lake"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, tmp_path / "staging1")
    data_key = MonthPartition("AAA", "iv_surface", 2024, 1).s3_key("historical")
    before = fake.objects[data_key]

    # Simulate the HALT: the partition is live, the manifest row never landed.
    del fake.objects[IV_SURFACE_MANIFEST_KEY]

    # Different source bytes, fresh staging, SAME derivation_version.
    changed = _standard_month("AAA")
    changed["mid_iv"] = changed["mid_iv"] + 0.01
    _write_strikes_partition(lake, "AAA", 2024, 1, changed)

    fake.head_keys.clear()
    with pytest.raises(DerivationVersionError, match="NO coverage-"):
        _run(fake, lake, tmp_path / "staging2")
    assert data_key in fake.head_keys, "the existence probe must be unconditional"
    assert fake.objects[data_key] == before, "the orphan partition must be untouched"


def test_local_mirror_writes_reader_layout_and_load_iv_roundtrip(tmp_path: Path) -> None:
    from datetime import date

    from optionsr.data.orats_lake import load_iv

    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run(fake, lake, staging, local_mirror=lake)
    local = MonthPartition("AAA", "iv_surface", 2024, 1).local_path(lake)
    assert local.exists()

    out = load_iv(
        "AAA",
        "iv_surface",
        start=date(2024, 1, 1),
        end=date(2024, 1, 31),
        out_uri=f"file://{lake}",
        cache_dir=None,
        client_factory=lambda: fake,
    )
    assert len(out) == 2  # identity-column validation passed inside load_iv
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.20)
    assert math.isnan(out["iv_pctile_1y"].iloc[0])  # warm-up NaN survives the round trip


# --------------------------------------------------------------------------
# Validation harness (hermetic components)
# --------------------------------------------------------------------------


def test_acceptance_thresholds_are_pinned_verbatim() -> None:
    """C-0 pre-declared criteria tripwire — changing them is a conscious LOCK event."""
    assert ACCEPTANCE_THRESHOLDS == {
        "atm_iv_30d": {"median_abs_diff": 0.015, "pearson_r": 0.97},
        "atm_iv_60d": {"median_abs_diff": 0.015, "pearson_r": 0.97},
        "atm_iv_90d": {"median_abs_diff": 0.018, "pearson_r": 0.96},
        "term_slope_30_90": {"median_abs_diff": 0.012, "pearson_r": 0.90},
        "skew_30d": {"median_abs_diff": 0.015, "pearson_r": 0.85},
        "iv_pctile_1y": {"median_abs_diff": 8.0, "pearson_r": 0.90},
    }


def test_vendor_skew_transform() -> None:
    # ORATS smile: put25 - call25 = atmIv * slope * 0.05 (deriv cancels).
    vendor = pd.DataFrame({"atm_iv_30d": [0.115], "skew_30d": [4.55]})
    assert _vendor_skew25(vendor).iloc[0] == pytest.approx(0.115 * 4.55 * 0.05)


def test_column_stats_on_known_series() -> None:
    derived = pd.Series([0.20, 0.21, 0.22, 0.23])
    vendor = pd.Series([0.21, 0.22, 0.23, 0.24])
    stats = _column_stats(derived, vendor)
    assert stats["n"] == 4
    assert stats["median_abs_diff"] == pytest.approx(0.01)
    assert stats["pearson_r"] == pytest.approx(1.0)


def test_run_validation_fails_closed_and_writes_report(tmp_path: Path) -> None:
    """No ground truth / no local strikes -> FAIL (never a silent pass) + JSON report."""
    from datetime import date

    out_json = tmp_path / "report" / "iv_surface_validation.json"
    result = run_validation(
        lake_cache=tmp_path / "empty_lake",
        rest_root=tmp_path / "empty_rest",
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        out_json=out_json,
    )
    assert not result.passed
    report = json.loads(out_json.read_text())
    assert report["passed"] is False
    assert report["acceptance_thresholds"] == ACCEPTANCE_THRESHOLDS
    assert any("SPY" in f for f in report["failures"])
    assert report["consistency"]["n_tickers"] == 0
