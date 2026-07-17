"""Hermetic tests for the underlying_features derivation (LOCK-048 am-002 A1b).

Synthetic bars fixtures with hand-computed / closed-form answers exercise the
B2-0 estimators (incl. min_periods boundaries, missing-SPY-day alignment, the
split-adjustment path and the delisted-ticker tail); an independent NAIVE
per-date OLS reference implementation cross-checks the vectorised
rolling-moment algebra; a dict-backed fake S3 client exercises the job rails
(R3' version guard, local-only ingress doctrine, sidecar resume, R4 budget
HALT, the LOCK-048 am-002 Condition-2 budget ceilings). No network, no real
bucket, no real lake.
"""

from __future__ import annotations

import io
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.ingest.massive_bars import underlying_features as uf
from optionsr.ingest.massive_bars.underlying_features import (
    MAX_BUDGET_REQUESTS,
    MAX_BUDGET_UPLOAD_BYTES,
    OUT_COLUMNS,
    UNDERLYING_FEATURES_MANIFEST_KEY,
    BudgetCeilingError,
    DerivationVersionError,
    FactorSelfConsistencyError,
    LocalInputMissingError,
    LocalOnlyClient,
    LocalOnlyDoctrineError,
    attach_dollar_vol_pctile,
    compute_ticker_features,
    run_derivation,
)
from optionsr.ingest.orats.paths import MonthPartition
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

_BUCKET = "test-bucket"


# --------------------------------------------------------------------------
# Fixture helpers
# --------------------------------------------------------------------------


def _dates(n: int, start: str = "2024-01-01") -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n, name="trade_date")


def _series(dates: pd.DatetimeIndex, close: np.ndarray, dollar_vol: np.ndarray) -> pd.DataFrame:
    """A ticker input frame shaped like ``_load_ticker_series`` output."""
    return pd.DataFrame(
        {"close_adj": np.asarray(close, dtype=float), "dollar_vol": np.asarray(dollar_vol, float)},
        index=pd.DatetimeIndex(dates, name="trade_date"),
    )


def _close_from_returns(returns: np.ndarray, first: float = 100.0) -> np.ndarray:
    """Price path with ``close[k] = close[k-1] * (1 + returns[k])`` (returns[0] unused)."""
    out = np.empty(len(returns))
    out[0] = first
    for k in range(1, len(returns)):
        out[k] = out[k - 1] * (1.0 + returns[k])
    return out


def _write_bars(bars_root: Path, ticker: str, dates: pd.DatetimeIndex, close, volume) -> None:
    """Write local by-ticker bar partitions in the LOCK-045 §4.1 flat shape."""
    close = np.asarray(close, dtype=float)
    volume = np.broadcast_to(np.asarray(volume, dtype=float), close.shape)
    df = pd.DataFrame(
        {
            "ticker": ticker,
            "date": dates.strftime("%Y-%m-%d"),
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": volume,
            "transactions": 1,
            "window_start_ns": 0,
        }
    )
    for year, sub in df.groupby(pd.DatetimeIndex(df["date"]).year):
        path = bars_root / "massive-stocks" / "by-ticker" / ticker / f"{int(year):04d}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        sub.to_parquet(path, index=False)


def _write_corpactions(
    bars_root: Path,
    splits: list[dict] | None = None,
    dividends: list[dict] | None = None,
) -> None:
    root = bars_root / "massive-stocks" / "corpactions"
    root.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(splits or [], columns=["ticker", "ex_date", "ratio"]).to_parquet(
        root / "splits.parquet", index=False
    )
    pd.DataFrame(dividends or [], columns=["ticker", "ex_date", "cash_amount"]).to_parquet(
        root / "dividends.parquet", index=False
    )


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
        import hashlib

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


def _standard_lake(bars_root: Path) -> pd.DatetimeIndex:
    """SPY + AAA over the Jan-2024 bdays (23 days: warm-up NaN idio/correl,
    finite ret_21d from row 21, finite dollar_vol_pctile from row 14)."""
    dates = _dates(23)
    _write_bars(bars_root, "SPY", dates, 400.0 + np.arange(23), 10_000.0)
    _write_bars(bars_root, "AAA", dates, 100.0 * 1.01 ** np.arange(23), 1_000.0)
    _write_corpactions(bars_root)
    return dates


def _run(fake: _FakeS3, bars_root: Path, staging: Path, **kw: object) -> dict[str, int]:
    return run_derivation(
        kw.pop("months", [(2024, 1)]),  # type: ignore[arg-type]
        tickers=kw.pop("tickers", None),  # type: ignore[arg-type]
        bars_root=bars_root,
        staging_root=staging,
        budget=kw.pop("budget", None) or _budget(),  # type: ignore[arg-type]
        client_factory=lambda: fake,
        bucket=_BUCKET,
        **kw,  # type: ignore[arg-type]
    )


# --------------------------------------------------------------------------
# Estimators — closed-form golden answers
# --------------------------------------------------------------------------


def test_ret_21d_golden_and_warmup_boundary() -> None:
    """Constant 1% growth: ret_21d == 1.01^21 - 1 exactly; NaN until 22 obs."""
    dates = _dates(30)
    out = compute_ticker_features(
        "AAA",
        _series(dates, 100.0 * 1.01 ** np.arange(30), np.full(30, 1e6)),
        pd.Series(0.001, index=dates),
    )
    assert list(out.columns) == [*OUT_COLUMNS, "dv_mean_21d"]
    assert out["ret_21d"].iloc[:21].isna().all()  # 21-obs lag needs 22 observations
    for i in range(21, 30):
        assert out["ret_21d"].iloc[i] == pytest.approx(1.01**21 - 1.0, rel=1e-12)


def test_correl_exact_plus_minus_one_and_min_periods_boundary() -> None:
    """r = 2m -> correl exactly 1 (and idio exactly 0); r = -m -> correl -1.

    Pairs start at index 1 (first return is NaN), so the 126-pair min_periods
    boundary lands exactly at date index 126.
    """
    n = 200
    dates = _dates(n)
    rs = np.random.RandomState(7)
    m = 0.01 * rs.randn(n)
    factor_ret = pd.Series(m, index=dates)

    up = compute_ticker_features(
        "UP", _series(dates, _close_from_returns(2.0 * m), np.full(n, 1e6)), factor_ret
    )
    assert up["correl_spy_252d"].iloc[:126].isna().all()  # 125 pairs at index 125
    assert up["correl_spy_252d"].iloc[126] == pytest.approx(1.0, abs=1e-12)
    assert up["correl_spy_252d"].iloc[-1] == pytest.approx(1.0, abs=1e-12)
    assert up["idio_vol_21d"].iloc[:126].isna().all()
    # fp cancellation in the vectorised moment expansion leaves ~1e-10 residue;
    # far below signal (~1e-3..1e-2) and the module's own 1e-6 tripwire.
    assert up["idio_vol_21d"].iloc[126:].abs().max() == pytest.approx(0.0, abs=1e-8)

    dn = compute_ticker_features(
        "DN", _series(dates, _close_from_returns(-m), np.full(n, 1e6)), factor_ret
    )
    assert dn["correl_spy_252d"].iloc[126] == pytest.approx(-1.0, abs=1e-12)


def test_idio_vol_golden_constructed_residuals() -> None:
    """Period-2 factor + orthogonal period-4 residuals: the full-window OLS
    recovers (alpha, beta) EXACTLY, so idio_vol_21d equals the ddof-1 std of
    the KNOWN true residuals over the trailing 21 pairs (hand construction).
    """
    n, a, c, alpha, beta = 300, 0.01, 0.002, 0.0003, 0.7
    dates = _dates(n)
    k = np.arange(n)
    m = a * (-1.0) ** k
    e = c * np.array([1.0, -1.0, -1.0, 1.0])[k % 4]  # orthogonal to m over any 252-window
    r = alpha + beta * m + e
    out = compute_ticker_features(
        "GLD", _series(dates, _close_from_returns(r), np.full(n, 1e6)), pd.Series(m, index=dates)
    )
    # Full 252-pair windows exist from date index 252 on (pairs start at 1).
    for t in range(252, n):
        expected = float(np.std(e[t - 20 : t + 1], ddof=1))
        assert out["idio_vol_21d"].iloc[t] == pytest.approx(expected, rel=1e-9), f"t={t}"


def test_idio_and_correl_match_naive_ols_reference() -> None:
    """Independent per-date NAIVE reference (np.polyfit-style OLS, explicit
    residual std) over pseudo-random data — covers the PARTIAL-window region
    (126..251 pairs) the closed-form constructions cannot."""
    n = 320
    dates = _dates(n)
    rs = np.random.RandomState(42)
    m = 0.01 * rs.randn(n)
    r = 0.0002 + 1.3 * m + 0.004 * rs.randn(n)
    out = compute_ticker_features(
        "RND", _series(dates, _close_from_returns(r), np.full(n, 1e6)), pd.Series(m, index=dates)
    )

    close = _close_from_returns(r)
    r_real = np.diff(close) / close[:-1]  # the returns the implementation sees (index 1..n-1)
    rv, mv = r_real, m[1:]
    for t in range(1, n):
        p = t - 1  # pair position of date index t
        lo = max(0, p - 251)
        rw, mw = rv[lo : p + 1], mv[lo : p + 1]
        got_c = out["correl_spy_252d"].iloc[t]
        got_i = out["idio_vol_21d"].iloc[t]
        if len(rw) < 126:
            assert math.isnan(got_c) and math.isnan(got_i)
            continue
        assert got_c == pytest.approx(float(np.corrcoef(rw, mw)[0, 1]), rel=1e-10)
        b = float(np.cov(rw, mw, ddof=1)[0, 1] / np.var(mw, ddof=1))
        al = float(rw.mean() - b * mw.mean())
        e21 = rv[max(0, p - 20) : p + 1] - al - b * mv[max(0, p - 20) : p + 1]
        assert got_i == pytest.approx(float(np.std(e21, ddof=1)), rel=1e-9, abs=1e-15)


def test_degenerate_factor_variance_gives_nan_never_inf() -> None:
    """A zero-variance factor window -> beta/idio/correl NaN (never inf)."""
    n = 160
    dates = _dates(n)
    rs = np.random.RandomState(3)
    out = compute_ticker_features(
        "AAA",
        _series(dates, _close_from_returns(0.01 * rs.randn(n)), np.full(n, 1e6)),
        pd.Series(0.0, index=dates),  # constant factor: var == 0
    )
    assert out["idio_vol_21d"].isna().all()
    assert out["correl_spy_252d"].isna().all()
    assert not np.isinf(out[["idio_vol_21d", "correl_spy_252d"]].to_numpy()).any()


def test_missing_spy_day_alignment() -> None:
    """A missing-SPY day contributes nothing: NaN idio/correl THAT day, the
    pair count (and so the 126-pair boundary) shifts by one, ret_21d and the
    dollar-volume intermediate are unaffected."""
    n = 200
    dates = _dates(n)
    rs = np.random.RandomState(11)
    m_full = 0.01 * rs.randn(n)
    # Ticker follows r = 2m on paired days; day 50 (SPY absent) gets 0.005.
    r = 2.0 * m_full
    r[50] = 0.005
    factor_ret = pd.Series(np.delete(m_full, 50), index=dates.delete(50))
    out = compute_ticker_features(
        "AAA", _series(dates, _close_from_returns(r), np.full(n, 1e6)), factor_ret
    )
    assert math.isnan(out["correl_spy_252d"].iloc[50])
    assert math.isnan(out["idio_vol_21d"].iloc[50])
    assert math.isfinite(out["ret_21d"].iloc[50])  # own-grid column unaffected
    assert math.isfinite(out["dv_mean_21d"].iloc[50])
    # Pairs exclude indices 0 and 50 -> the 126th pair lands at index 127.
    assert math.isnan(out["correl_spy_252d"].iloc[126])
    assert out["correl_spy_252d"].iloc[127] == pytest.approx(1.0, abs=1e-12)
    assert out["idio_vol_21d"].iloc[127:].abs().max() == pytest.approx(0.0, abs=1e-8)


def test_dollar_vol_pctile_cross_section_golden() -> None:
    """3 constant-dollar-volume tickers -> percentiles 100/3, 200/3, 100 from
    obs 15 on; NaN before (min_periods=15); ties average; NaN days stay NaN."""
    n = 30
    dates = _dates(n)
    close = np.full(n, 100.0)
    factor = pd.Series(0.001, index=dates)
    frames = {
        tk: compute_ticker_features(tk, _series(dates, close, np.full(n, dv)), factor)
        for tk, dv in (("LOW", 1e6), ("MID", 2e6), ("TOP", 3e6))
    }
    out = attach_dollar_vol_pctile(frames)
    for tk in out:
        assert list(out[tk].columns) == list(OUT_COLUMNS)  # intermediate dropped
        assert out[tk]["dollar_vol_pctile_21d"].iloc[:14].isna().all()
    assert out["LOW"]["dollar_vol_pctile_21d"].iloc[14] == pytest.approx(100.0 / 3)
    assert out["MID"]["dollar_vol_pctile_21d"].iloc[14] == pytest.approx(200.0 / 3)
    assert out["TOP"]["dollar_vol_pctile_21d"].iloc[-1] == pytest.approx(100.0)

    # Tie -> average rank: [1e6, 1e6, 3e6] -> 50, 50, 100.
    frames["MID"] = compute_ticker_features("MID", _series(dates, close, np.full(n, 1e6)), factor)
    tied = attach_dollar_vol_pctile(frames)
    assert tied["LOW"]["dollar_vol_pctile_21d"].iloc[-1] == pytest.approx(50.0)
    assert tied["MID"]["dollar_vol_pctile_21d"].iloc[-1] == pytest.approx(50.0)
    assert tied["TOP"]["dollar_vol_pctile_21d"].iloc[-1] == pytest.approx(100.0)


def test_factor_self_consistency_tripwire() -> None:
    good = pd.DataFrame({"correl_spy_252d": [1.0, float("nan")], "idio_vol_21d": [0.0, 0.0]})
    uf._check_factor_self_consistency(good)  # must not raise
    bad_c = pd.DataFrame({"correl_spy_252d": [0.9], "idio_vol_21d": [0.0]})
    with pytest.raises(FactorSelfConsistencyError, match="correl"):
        uf._check_factor_self_consistency(bad_c)
    bad_i = pd.DataFrame({"correl_spy_252d": [1.0], "idio_vol_21d": [0.01]})
    with pytest.raises(FactorSelfConsistencyError, match="idio"):
        uf._check_factor_self_consistency(bad_i)


# --------------------------------------------------------------------------
# Job rails: publish, manifest, doctrine, resume, version guard, budget
# --------------------------------------------------------------------------


def test_run_derivation_publishes_partitions_and_manifest(tmp_path: Path) -> None:
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    totals = _run(fake, bars, staging)
    assert totals["published"] == 2 and totals["tickers"] == 2

    part = MonthPartition(ticker="AAA", source="underlying_features", year=2024, month=1)
    data_key = part.s3_key("historical")
    assert data_key in fake.objects
    assert part.s3_key("historical", manifest=True) in fake.objects  # sibling manifest json
    df = pd.read_parquet(io.BytesIO(fake.objects[data_key]))
    assert list(df.columns) == list(OUT_COLUMNS)
    assert len(df) == 23
    # Hand-computed values survive the round trip:
    assert df["ret_21d"].iloc[21] == pytest.approx(1.01**21 - 1.0, rel=1e-12)
    assert df["ret_21d"].iloc[:21].isna().all()
    assert df["idio_vol_21d"].isna().all()  # warm-up (< 126 pairs) is honest NaN
    assert df["correl_spy_252d"].isna().all()
    assert df["dollar_vol_pctile_21d"].iloc[:14].isna().all()
    assert df["dollar_vol_pctile_21d"].iloc[14] == pytest.approx(50.0)  # AAA < SPY, 2 names

    spy = pd.read_parquet(
        io.BytesIO(
            fake.objects[MonthPartition("SPY", "underlying_features", 2024, 1).s3_key("historical")]
        )
    )
    assert spy["dollar_vol_pctile_21d"].iloc[14] == pytest.approx(100.0)

    uni = pd.read_parquet(io.BytesIO(fake.objects[UNDERLYING_FEATURES_MANIFEST_KEY]))
    assert list(uni.columns) == ["ticker", "yyyy", "mm", "n_days", "n_rows", "derivation_version"]
    assert set(
        zip(uni["ticker"], uni["yyyy"], uni["mm"], uni["derivation_version"], strict=True)
    ) == {("AAA", 2024, 1, 1), ("SPY", 2024, 1, 1)}
    assert uni.set_index("ticker")["n_days"].to_dict() == {"AAA": 23, "SPY": 23}


def test_split_adjustment_flows_through_ret_21d(tmp_path: Path) -> None:
    """A 2:1 split with raw closes 100 -> 50: the adjusted series is flat, so
    ret_21d across the split is exactly 0 (no fake -50% crash)."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    dates = _dates(23)
    raw = np.where(np.arange(23) < 11, 100.0, 50.0)
    _write_bars(bars, "AAA", dates, raw, 1_000.0)
    _write_bars(bars, "SPY", dates, 400.0 + np.arange(23), 10_000.0)
    _write_corpactions(bars, splits=[{"ticker": "AAA", "ex_date": "2024-01-16", "ratio": 2.0}])
    assert dates[11].strftime("%Y-%m-%d") == "2024-01-16"  # split lands mid-window
    fake = _FakeS3()
    _run(fake, bars, staging)
    key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    df = pd.read_parquet(io.BytesIO(fake.objects[key]))
    assert df["ret_21d"].iloc[21] == pytest.approx(0.0, abs=1e-12)  # lag spans the split
    assert df["ret_21d"].iloc[22] == pytest.approx(0.0, abs=1e-12)


def test_local_only_doctrine_no_data_gets(tmp_path: Path) -> None:
    """The job must never GET data objects — its only legal GET is its manifest."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, staging)
    assert set(fake.get_keys) <= {UNDERLYING_FEATURES_MANIFEST_KEY}
    guarded = LocalOnlyClient(fake)
    with pytest.raises(LocalOnlyDoctrineError, match="LOCAL bars mirror"):
        guarded.get_object(Bucket=_BUCKET, Key="massive-stocks/by-ticker/AAA/2024.parquet")
    with pytest.raises(LocalOnlyDoctrineError, match="never be constructed"):
        uf._refusing_bars_client_factory()


def test_missing_corpactions_is_hard_error(tmp_path: Path) -> None:
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _write_bars(bars, "SPY", _dates(23), 400.0 + np.arange(23), 10_000.0)  # no corpactions
    with pytest.raises(LocalInputMissingError, match="corp-actions"):
        _run(_FakeS3(), bars, staging)


def test_missing_spy_bars_is_hard_error(tmp_path: Path) -> None:
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _write_bars(bars, "AAA", _dates(23), 100.0 * 1.01 ** np.arange(23), 1_000.0)
    _write_corpactions(bars)
    with pytest.raises(LocalInputMissingError, match="SPY"):
        _run(_FakeS3(), bars, staging)


def test_empty_local_mirror_is_hard_error(tmp_path: Path) -> None:
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _write_corpactions(bars)
    with pytest.raises(LocalInputMissingError, match="no local by-ticker bars"):
        _run(_FakeS3(), bars, staging)


def test_delisted_ticker_tail_months_absent_no_fabricated_rows(tmp_path: Path) -> None:
    """Bars end in Jan (delisted): Feb publishes NOTHING for the name — the
    absence is counted in the done record, never fabricated as NaN rows."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    dates = _standard_lake(bars)  # Jan 2024 only, both names
    assert dates[-1] < pd.Timestamp("2024-02-01")
    fake = _FakeS3()
    totals = _run(fake, bars, staging, months=[(2024, 1), (2024, 2)])
    assert totals["published"] == 2 and totals["absent"] == 2  # Feb absent for both
    feb_key = MonthPartition("AAA", "underlying_features", 2024, 2).s3_key("historical")
    assert feb_key not in fake.objects
    done = json.loads((staging / "AAA.json").read_text())
    assert done["months_absent"] == ["2024-02"] and done["complete"]
    assert done["months"] == {"2024-01": {"n_days": 23, "n_rows": 23}}


def test_resume_done_record_skips_completed_tickers(tmp_path: Path) -> None:
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, staging)
    puts_after_first = len(fake.put_keys)
    totals = _run(fake, bars, staging)
    assert totals["skipped_done"] == 2 and totals["published"] == 0
    # Only the end-of-run manifest merge PUT happens on resume.
    assert fake.put_keys[puts_after_first:] == [UNDERLYING_FEATURES_MANIFEST_KEY]


def test_crash_resume_republish_is_byte_identical_and_skips_put(tmp_path: Path) -> None:
    """An incomplete ticker recomputes + republishes; identical bytes skip the PUT."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, staging)
    done_path = staging / "AAA.json"
    done = json.loads(done_path.read_text())
    done["complete"] = False  # simulate a crash after publish, before completion
    done_path.write_text(json.dumps(done))

    data_key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    puts_before = fake.put_keys.count(data_key)
    totals = _run(fake, bars, staging)
    assert totals["byte_identical"] == 1 and totals["published"] == 0
    assert totals["skipped_done"] == 1  # SPY untouched
    assert fake.put_keys.count(data_key) == puts_before  # no re-upload


def test_version_bump_guard_and_downgrade_refusal(tmp_path: Path) -> None:
    """Existing key + different bytes + same version -> hard error; a higher
    --derivation-version authorises; a lower one is refused outright."""
    bars = tmp_path / "bars"
    _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, tmp_path / "staging1")

    # The bars history changes (e.g. a mirror top-up rewrote a partition).
    _write_bars(bars, "AAA", _dates(23), 100.0 * 1.02 ** np.arange(23), 1_000.0)
    with pytest.raises(DerivationVersionError, match="derivation-version"):
        _run(fake, bars, tmp_path / "staging2")  # same version 1 -> refuse

    totals = _run(fake, bars, tmp_path / "staging3", derivation_version=2)
    assert totals["published"] >= 1
    key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    df = pd.read_parquet(io.BytesIO(fake.objects[key]))
    assert df["ret_21d"].iloc[21] == pytest.approx(1.02**21 - 1.0, rel=1e-12)  # v2 bytes
    uni = pd.read_parquet(io.BytesIO(fake.objects[UNDERLYING_FEATURES_MANIFEST_KEY]))
    assert uni.loc[uni["ticker"] == "AAA", "derivation_version"].tolist() == [2]

    with pytest.raises(DerivationVersionError, match="downgrade"):
        _run(fake, bars, tmp_path / "staging4", derivation_version=1)


def test_budget_ceiling_refused_above_lock_048_am_002_condition_2(tmp_path: Path) -> None:
    """A budget above the 100k-request / 10-GB ceilings can never even start."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    with pytest.raises(BudgetCeilingError, match="Condition-2"):
        _run(
            fake, bars, staging, budget=S3Budget(max_requests=MAX_BUDGET_REQUESTS + 1, max_bytes=1)
        )
    with pytest.raises(BudgetCeilingError, match="Condition-2"):
        _run(
            fake,
            bars,
            staging,
            budget=S3Budget(max_requests=1, max_bytes=MAX_BUDGET_UPLOAD_BYTES + 1),
        )
    assert fake.put_keys == [] and fake.get_keys == []  # refused before any S3 call


def test_budget_halt_never_degrade_mid_run(tmp_path: Path) -> None:
    """Hitting the R4 ceiling mid-run HALTS with S3BudgetExceededError."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    with pytest.raises(S3BudgetExceededError, match="HALTED"):
        _run(fake, bars, staging, budget=S3Budget(max_requests=2, max_bytes=10**9))


def test_months_validation() -> None:
    with pytest.raises(ValueError, match="chronological"):
        run_derivation(
            [(2024, 2), (2024, 1)],
            tickers=None,
            bars_root=Path("x"),
            staging_root=Path("y"),
            budget=_budget(),
        )
    with pytest.raises(ValueError, match="empty"):
        run_derivation(
            [], tickers=None, bars_root=Path("x"), staging_root=Path("y"), budget=_budget()
        )


def test_subset_roster_loads_factor_separately(tmp_path: Path) -> None:
    """An explicit test roster without SPY still regresses against SPY, and
    publishes only the roster names."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    totals = _run(fake, bars, staging, tickers=["AAA"])
    assert totals["published"] == 1 and totals["tickers"] == 1
    assert (
        MonthPartition("SPY", "underlying_features", 2024, 1).s3_key("historical")
        not in fake.objects
    )
    # Single-name roster: its dollar-volume percentile is 100 (pool of one).
    key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    df = pd.read_parquet(io.BytesIO(fake.objects[key]))
    assert df["dollar_vol_pctile_21d"].iloc[14] == pytest.approx(100.0)


def test_local_mirror_writes_reader_layout_and_load_iv_roundtrip(tmp_path: Path) -> None:
    from datetime import date

    from optionsr.data.orats_lake import load_iv

    bars, staging, mirror = tmp_path / "bars", tmp_path / "staging", tmp_path / "mirror"
    _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, staging, local_mirror=mirror)
    local = MonthPartition("AAA", "underlying_features", 2024, 1).local_path(mirror)
    assert local.exists()

    out = load_iv(
        "AAA",
        "underlying_features",
        start=date(2024, 1, 1),
        end=date(2024, 1, 31),
        out_uri=f"file://{mirror}",
        cache_dir=None,
        client_factory=lambda: fake,
    )
    assert len(out) == 23  # identity-column validation passed inside load_iv
    assert out["ret_21d"].iloc[21] == pytest.approx(1.01**21 - 1.0, rel=1e-12)
    assert math.isnan(out["idio_vol_21d"].iloc[0])  # warm-up NaN survives the round trip
