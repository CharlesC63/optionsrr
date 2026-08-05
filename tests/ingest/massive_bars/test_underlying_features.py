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
    HV_COLUMNS,
    HV_WINDOWS,
    MAX_BUDGET_REQUESTS,
    MAX_BUDGET_UPLOAD_BYTES,
    MIN_DERIVATION_VERSION,
    OUT_COLUMNS,
    TRADING_DAYS_PER_YEAR,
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


def _series(
    dates: pd.DatetimeIndex,
    close: np.ndarray,
    dollar_vol: np.ndarray,
    *,
    open_: np.ndarray | None = None,
    high: np.ndarray | None = None,
    low: np.ndarray | None = None,
    volume: np.ndarray | None = None,
) -> pd.DataFrame:
    """A ticker input frame shaped like ``_load_ticker_series`` output.

    OHLC default to ``close`` (flat bars) when not given — a flat bar makes the
    range estimators degenerate cleanly (hv_*_gk == 0, hv_*_yz == hv_*), so the
    close-only fixtures the older tests use keep exercising the cc path. ``volume``
    (the DF-3(b) published share-volume surface) defaults to ones.
    """
    close = np.asarray(close, dtype=float)

    def _ohlc(x: np.ndarray | None) -> np.ndarray:
        return close if x is None else np.asarray(x, dtype=float)

    return pd.DataFrame(
        {
            "open_adj": _ohlc(open_),
            "high_adj": _ohlc(high),
            "low_adj": _ohlc(low),
            "close_adj": close,
            "dollar_vol": np.asarray(dollar_vol, dtype=float),
            "volume": np.ones_like(close) if volume is None else np.asarray(volume, dtype=float),
        },
        index=pd.DatetimeIndex(dates, name="trade_date"),
    )


def _close_from_returns(returns: np.ndarray, first: float = 100.0) -> np.ndarray:
    """Price path with ``close[k] = close[k-1] * (1 + returns[k])`` (returns[0] unused)."""
    out = np.empty(len(returns))
    out[0] = first
    for k in range(1, len(returns)):
        out[k] = out[k - 1] * (1.0 + returns[k])
    return out


def _write_bars(
    bars_root: Path,
    ticker: str,
    dates: pd.DatetimeIndex,
    close,
    volume,
    *,
    open_=None,
    high=None,
    low=None,
) -> None:
    """Write local by-ticker bar partitions in the LOCK-045 §4.1 flat shape.

    OHLC default to ``close`` (flat bars) — the range estimators degenerate
    cleanly, so the older close-only fixtures are unaffected.
    """
    close = np.asarray(close, dtype=float)
    volume = np.broadcast_to(np.asarray(volume, dtype=float), close.shape)

    def _ohlc(x) -> np.ndarray:
        return close if x is None else np.broadcast_to(np.asarray(x, dtype=float), close.shape)

    df = pd.DataFrame(
        {
            "ticker": ticker,
            "date": dates.strftime("%Y-%m-%d"),
            "open": _ohlc(open_),
            "high": _ohlc(high),
            "low": _ohlc(low),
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


# --------------------------------------------------------------------------
# Realized-vol family (LOCK-048 am-004): cc + Yang-Zhang + Garman-Klass
# --------------------------------------------------------------------------


def _factor(dates: pd.DatetimeIndex) -> pd.Series:
    """An arbitrary factor return — the hv family does not depend on it."""
    return pd.Series(0.0, index=dates)


def test_hv_columns_present_and_windowed() -> None:
    """The family is exactly hv_{20,60,5,10}d + _yz + _gk, all in OUT_COLUMNS.

    Window provenance (LOCK-040 D6.1 — no LLM-invented numbers): 20/60 are the
    LOCK-048 am-004 B2-1 pins; 5 and 10 are the PREREGISTERED trigger columns of
    GEN-hv5-overshoot-vrp (hvs.hv_5d) and GEN-rv10spike-dipbuy-cdv-01
    (hvs.hv_10d) in optionsr_logs/research/generated_edges.json. The tuple
    APPENDS 5/10 after 20/60 so the derivation_version-2 physical column prefix
    is preserved (the am-004 append precedent).
    """
    assert HV_WINDOWS == (20, 60, 5, 10)
    assert TRADING_DAYS_PER_YEAR == 252  # annualization basis pinned by literal value
    assert HV_COLUMNS == (
        "hv_20d",
        "hv_20d_yz",
        "hv_20d_gk",
        "hv_60d",
        "hv_60d_yz",
        "hv_60d_gk",
        "hv_5d",
        "hv_5d_yz",
        "hv_5d_gk",
        "hv_10d",
        "hv_10d_yz",
        "hv_10d_gk",
    )
    assert all(c in OUT_COLUMNS for c in HV_COLUMNS)


def test_hv_close_to_close_golden_and_warmup() -> None:
    """cc hv_Nd == sqrt(252) * ddof=1 std of log returns over trailing N; NaN
    until the full window (N returns == N+1 closes) exists."""
    n_days = 80
    dates = _dates(n_days)
    rs = np.random.RandomState(19)
    logret = 0.012 * rs.randn(n_days)
    close = 100.0 * np.exp(np.cumsum(logret))  # logret[0] is the first step from 100
    out = compute_ticker_features(
        "AAA", _series(dates, close, np.full(n_days, 1e6)), _factor(dates)
    )

    u = np.diff(np.log(close))  # N-1 close-to-close log returns (index 1..N-1)
    for n in (20, 60):
        col = out[f"hv_{n}d"].to_numpy()
        assert np.isnan(col[:n]).all(), f"hv_{n}d finite before {n} returns"
        for t in range(n, n_days):
            window = u[t - n : t]  # the n returns ending at date index t
            expected = np.sqrt(TRADING_DAYS_PER_YEAR) * np.std(window, ddof=1)
            assert col[t] == pytest.approx(expected, rel=1e-12), f"hv_{n}d t={t}"


def test_hv_flat_bars_yz_equals_cc_and_gk_is_zero() -> None:
    """Flat intraday bars (O=H=L=C): Yang-Zhang collapses to close-to-close and
    Garman-Klass is identically 0 (no range) — a strong degenerate invariant."""
    n_days = 40
    dates = _dates(n_days)
    rs = np.random.RandomState(5)
    close = _close_from_returns(0.01 * rs.randn(n_days))  # open_/high/low default to close
    out = compute_ticker_features(
        "AAA", _series(dates, close, np.full(n_days, 1e6)), _factor(dates)
    )
    for n in (20,):
        cc = out[f"hv_{n}d"].to_numpy()
        yz = out[f"hv_{n}d_yz"].to_numpy()
        gk = out[f"hv_{n}d_gk"].to_numpy()
        finite = ~np.isnan(cc)
        assert finite.any()
        np.testing.assert_allclose(yz[finite], cc[finite], rtol=1e-12, atol=1e-15)
        # gk finite from N bars; every finite gk value is exactly 0 (zero range).
        assert np.nanmax(np.abs(gk)) == pytest.approx(0.0, abs=1e-15)


def test_hv_garman_klass_constant_range_golden() -> None:
    """C=O every day with a constant high/low ratio e^h: gk_day = 0.5 h^2, so
    hv_gk == sqrt(126) * h exactly; cc == 0 (flat closes); yz == sqrt(252*(1-k)*h^2/2)."""
    n_days = 40
    dates = _dates(n_days)
    hlog = 0.03
    close = np.full(n_days, 100.0)  # O == C == 100 every day (cc == 0)
    high = close * np.exp(hlog / 2.0)
    low = close * np.exp(-hlog / 2.0)  # ln(high/low) == hlog
    out = compute_ticker_features(
        "AAA",
        _series(dates, close, np.full(n_days, 1e6), open_=close, high=high, low=low),
        _factor(dates),
    )
    n = 20
    k = 0.34 / (1.34 + (n + 1) / (n - 1))
    gk = out[f"hv_{n}d_gk"].to_numpy()
    cc = out[f"hv_{n}d"].to_numpy()
    yz = out[f"hv_{n}d_yz"].to_numpy()
    finite = ~np.isnan(gk)
    assert finite.any()
    np.testing.assert_allclose(gk[finite], np.sqrt(TRADING_DAYS_PER_YEAR * 0.5) * hlog, rtol=1e-12)
    # cc: closes are constant -> zero realized vol.
    np.testing.assert_allclose(cc[~np.isnan(cc)], 0.0, atol=1e-15)
    # yz: overnight var 0, open-close var 0, RS_day = 2*(h/2)^2 = h^2/2.
    expected_yz = np.sqrt(TRADING_DAYS_PER_YEAR * (1.0 - k) * hlog**2 / 2.0)
    np.testing.assert_allclose(yz[~np.isnan(yz)], expected_yz, rtol=1e-12)


def test_hv_all_estimators_match_independent_naive_reference() -> None:
    """Independent explicit-window recomputation of cc / Yang-Zhang / Garman-Klass
    over pseudo-random VALID OHLC bars — cross-checks the vectorised rolling
    algebra, the k-factor, the clip, and the annualization on the general case."""
    n_days = 220
    dates = _dates(n_days)
    rs = np.random.RandomState(42)
    close = _close_from_returns(0.011 * rs.randn(n_days))
    open_ = close.copy()
    open_[1:] = close[:-1] * np.exp(0.006 * rs.randn(n_days - 1))  # overnight gap
    high = np.maximum(open_, close) * np.exp(np.abs(0.005 * rs.randn(n_days)))
    low = np.minimum(open_, close) * np.exp(-np.abs(0.005 * rs.randn(n_days)))
    out = compute_ticker_features(
        "RND",
        _series(dates, close, np.full(n_days, 1e6), open_=open_, high=high, low=low),
        _factor(dates),
    )

    lc = np.log(close)
    u = np.concatenate([[np.nan], np.diff(lc)])
    onr = np.log(open_) - np.concatenate([[np.nan], lc[:-1]])
    oc = np.log(close / open_)
    rsatchell = np.log(high / close) * np.log(high / open_) + np.log(low / close) * np.log(
        low / open_
    )
    gk_day = 0.5 * np.log(high / low) ** 2 - (2.0 * np.log(2.0) - 1.0) * oc**2
    ann = 252  # LITERAL oracle (not the symbol under test) — kills a 252->365 mutant

    for n in (20, 60):
        k = 0.34 / (1.34 + (n + 1) / (n - 1))
        cc = out[f"hv_{n}d"].to_numpy()
        yz = out[f"hv_{n}d_yz"].to_numpy()
        gk = out[f"hv_{n}d_gk"].to_numpy()
        for t in range(n_days):
            # cc / yz require N non-NaN returns (first valid at t == n).
            if t >= n:
                wu, wo, wc = u[t - n + 1 : t + 1], onr[t - n + 1 : t + 1], oc[t - n + 1 : t + 1]
                wrs = rsatchell[t - n + 1 : t + 1]
                assert cc[t] == pytest.approx(np.sqrt(ann) * np.std(wu, ddof=1), rel=1e-11)
                var_yz = np.var(wo, ddof=1) + k * np.var(wc, ddof=1) + (1.0 - k) * np.mean(wrs)
                assert yz[t] == pytest.approx(np.sqrt(ann * max(var_yz, 0.0)), rel=1e-11)
            else:
                assert np.isnan(cc[t]) and np.isnan(yz[t])
            # gk needs only N bars (first valid at t == n-1).
            if t >= n - 1:
                wgk = gk_day[t - n + 1 : t + 1]
                assert gk[t] == pytest.approx(np.sqrt(ann * max(np.mean(wgk), 0.0)), rel=1e-11)
            else:
                assert np.isnan(gk[t])


def test_hv_gk_finite_one_row_before_cc(tmp_path: Path) -> None:
    """Garman-Klass uses only within-day data, so hv_Nd_gk is finite at index
    N-1 while hv_Nd / hv_Nd_yz (needing a prior close) are finite at index N."""
    n_days = 30
    dates = _dates(n_days)
    rs = np.random.RandomState(7)
    close = _close_from_returns(0.01 * rs.randn(n_days))
    high = close * np.exp(np.abs(0.01 * rs.randn(n_days)))
    low = close * np.exp(-np.abs(0.01 * rs.randn(n_days)))
    out = compute_ticker_features(
        "AAA",
        _series(dates, close, np.full(n_days, 1e6), high=high, low=low),
        _factor(dates),
    )
    n = 20
    assert np.isnan(out[f"hv_{n}d_gk"].to_numpy()[n - 2])  # not yet
    assert np.isfinite(out[f"hv_{n}d_gk"].to_numpy()[n - 1])  # gk finite at N-1
    assert np.isnan(out[f"hv_{n}d"].to_numpy()[n - 1])  # cc still warming up
    assert np.isfinite(out[f"hv_{n}d"].to_numpy()[n])  # cc finite at N


def test_hv_clip_guards_negative_variance_to_zero() -> None:
    """Degenerate/invalid bars (H==L but O!=C, close above the high) drive per-day
    Garman-Klass AND the Yang-Zhang Rogers-Satchell term negative. The `.clip(0)`
    guards must publish a finite 0.0, never NaN from sqrt(negative)."""
    n_days = 40
    dates = _dates(n_days)
    open_ = np.full(n_days, 99.0)
    hl = np.full(n_days, 100.0)  # high == low (zero range) but != open/close
    close = np.full(n_days, 101.0)
    out = compute_ticker_features(
        "AAA",
        _series(dates, close, np.full(n_days, 1e6), open_=open_, high=hl, low=hl),
        _factor(dates),
    )
    n = 20
    for col in (f"hv_{n}d_gk", f"hv_{n}d_yz"):
        v = out[col].to_numpy()
        post = v[n:]  # fully past the warm-up boundary for both estimators
        assert np.isfinite(post).all(), f"{col}: sqrt(negative) leaked a NaN"
        np.testing.assert_allclose(post, 0.0, atol=1e-12)  # clipped to 0, not NaN


# --------------------------------------------------------------------------
# hv_5d / hv_10d extension (preregistered windows — LOCK-040 D6.1 provenance)
# --------------------------------------------------------------------------
# The window lengths 5 and 10 are NOT chosen in this repo change: they are the
# PREREGISTERED trigger columns of two admitted generated edges —
#   GEN-hv5-overshoot-vrp        dataset "hvs", trigger_column "hv_5d"
#                                (optionsr_logs/research/generated_edges.json:7-9)
#   GEN-rv10spike-dipbuy-cdv-01  dataset "hvs", trigger_column "hv_10d"
#                                (optionsr_logs/research/generated_edges.json:282-284)
# The estimator, sqrt(252) annualization, min_periods=N and honest-NaN policy
# replicate the pinned am-004 hv_20d/hv_60d family VERBATIM (the B2-1 pins in
# the underlying_features module docstring); nothing here is a new methodology
# choice.


def test_hv_5d_10d_close_to_close_golden_and_warmup() -> None:
    """cc hv_{5,10}d == sqrt(252) * ddof=1 std of log returns over the trailing
    N returns (N+1 closes); NaN until the full window exists — the identical
    formula the hv_20d/hv_60d golden test pins, at the preregistered N=5/N=10."""
    n_days = 40
    dates = _dates(n_days)
    rs = np.random.RandomState(23)
    logret = 0.015 * rs.randn(n_days)
    close = 100.0 * np.exp(np.cumsum(logret))
    out = compute_ticker_features(
        "AAA", _series(dates, close, np.full(n_days, 1e6)), _factor(dates)
    )

    u = np.diff(np.log(close))  # close-to-close log returns (index 1..n-1)
    for n in (5, 10):
        col = out[f"hv_{n}d"].to_numpy()
        assert np.isnan(col[:n]).all(), f"hv_{n}d finite before {n} returns"
        for t in range(n, n_days):
            window = u[t - n : t]  # the n returns ending at date index t
            expected = np.sqrt(252) * np.std(window, ddof=1)  # literal-252 oracle
            assert col[t] == pytest.approx(expected, rel=1e-12), f"hv_{n}d t={t}"


def test_hv_5d_10d_hand_computed_alternating_returns() -> None:
    """Fully hand-computed closed form. Log returns alternate +g/-g (g = 1%):

    * any trailing 5-return window holds three of one sign and two of the other,
      so mean = ±g/5, deviations {±4g/5 (x3), ∓6g/5 (x2)}, ddof=1 variance
      = (3*(4g/5)^2 + 2*(6g/5)^2)/4 = 6g^2/5  ->  hv_5d == sqrt(252 * 6/5) * g;
    * any trailing 10-return window holds five of each sign, so mean = 0 and
      ddof=1 variance = 10g^2/9  ->  hv_10d == sqrt(252 * 10/9) * g.

    Both columns must be exactly constant at those values past warm-up.
    """
    n_days = 30
    dates = _dates(n_days)
    g = 0.01
    alt = np.zeros(n_days)
    alt[1:] = g * (-1.0) ** np.arange(1, n_days)  # +g, -g, +g, ... from index 1
    close = 100.0 * np.exp(np.cumsum(alt))
    out = compute_ticker_features(
        "AAA", _series(dates, close, np.full(n_days, 1e6)), _factor(dates)
    )

    expected_5 = math.sqrt(252.0 * 6.0 / 5.0) * g
    expected_10 = math.sqrt(252.0 * 10.0 / 9.0) * g
    hv5 = out["hv_5d"].to_numpy()
    hv10 = out["hv_10d"].to_numpy()
    assert np.isnan(hv5[:5]).all() and np.isnan(hv10[:10]).all()
    np.testing.assert_allclose(hv5[5:], expected_5, rtol=1e-12)
    np.testing.assert_allclose(hv10[10:], expected_10, rtol=1e-12)


def test_hv_5d_10d_min_periods_short_listing_floor_edge() -> None:
    """A 12-bar listing (a new name just past the substrate floor): hv_5d turns
    finite exactly at index 5 (6 closes / 5 returns), hv_10d at index 10; the
    _gk twins (within-day only, no prior close) are finite one row earlier; the
    20d/60d family stays honest NaN end-to-end — min_periods=N publishes NaN,
    never a spuriously-small vol (the anti-ORATS-zero pin)."""
    n_days = 12
    dates = _dates(n_days)
    rs = np.random.RandomState(31)
    close = _close_from_returns(0.01 * rs.randn(n_days))
    high = close * np.exp(np.abs(0.008 * rs.randn(n_days)))
    low = close * np.exp(-np.abs(0.008 * rs.randn(n_days)))
    out = compute_ticker_features(
        "NEW",
        _series(dates, close, np.full(n_days, 1e6), high=high, low=low),
        _factor(dates),
    )

    for n in (5, 10):
        cc = out[f"hv_{n}d"].to_numpy()
        yz = out[f"hv_{n}d_yz"].to_numpy()
        gk = out[f"hv_{n}d_gk"].to_numpy()
        assert np.isnan(cc[:n]).all() and np.isnan(yz[:n]).all()
        assert np.isfinite(cc[n:]).all(), f"hv_{n}d not finite from index {n}"
        assert np.isfinite(yz[n:]).all()
        assert np.isnan(gk[: n - 1]).all()
        assert np.isfinite(gk[n - 1 :]).all(), f"hv_{n}d_gk not finite from {n - 1}"
    # The 12-bar listing never reaches the 20/60 windows: honest NaN, not 0.
    for col in ("hv_20d", "hv_60d", "hv_20d_yz", "hv_60d_gk"):
        assert out[col].isna().all(), f"{col} fabricated a value inside warm-up"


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
    v = MIN_DERIVATION_VERSION  # default version == MIN (am-004 floor + hv_{5,10}d bump)
    assert set(
        zip(uni["ticker"], uni["yyyy"], uni["mm"], uni["derivation_version"], strict=True)
    ) == {("AAA", 2024, 1, v), ("SPY", 2024, 1, v)}
    assert uni.set_index("ticker")["n_days"].to_dict() == {"AAA": 23, "SPY": 23}


def test_orphan_partition_refuses_silent_overwrite(tmp_path: Path) -> None:
    """A partition in S3 with NO coverage-manifest row is never blind-overwritten.

    Regression: the R3' existence probe was gated on ``if recorded is not None``,
    so the exact state an R4 budget HALT produces — partition PUT, coverage
    manifest not yet merged — let a later run overwrite different bytes at an
    UNCHANGED derivation_version, with no head_object and no log line.

    This job is the one that ACTUALLY took that HALT in production (LOCK-048
    am-003: 2026-07-17, 100,001/100,000 requests), and its
    ``dollar_vol_pctile_21d`` is cross-sectional over the run roster — so a
    resume with a different roster genuinely produces different bytes.
    """
    bars, staging = tmp_path / "bars", tmp_path / "staging1"
    dates = _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, staging)
    data_key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    before = fake.objects[data_key]

    # Simulate the HALT: partitions are live, the manifest row never landed.
    del fake.objects[UNDERLYING_FEATURES_MANIFEST_KEY]

    # Different source bytes, fresh staging, SAME derivation_version.
    _write_bars(bars, "AAA", dates, 100.0 * 1.02 ** np.arange(len(dates)), 1_000.0)

    fake.head_keys.clear()
    with pytest.raises(DerivationVersionError, match="NO coverage-"):
        _run(fake, bars, tmp_path / "staging2")
    assert data_key in fake.head_keys, "the existence probe must be unconditional"
    assert fake.objects[data_key] == before, "the orphan partition must be untouched"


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


def test_volume_column_is_split_adjusted_share_volume(tmp_path: Path) -> None:
    """DF-3(b): the published `volume` is split-ADJUSTED daily SHARE volume
    (ORATS dailies.volume parity) — a 2:1 split scales pre-ex volume by the ratio
    (continuous through the split), and it is share volume, not dollar volume."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    dates = _dates(23)
    raw_vol = 1_000.0
    _write_bars(bars, "AAA", dates, 100.0 * 1.001 ** np.arange(23), raw_vol)
    _write_bars(bars, "SPY", dates, 400.0 + np.arange(23), 10_000.0)
    _write_corpactions(bars, splits=[{"ticker": "AAA", "ex_date": "2024-01-16", "ratio": 2.0}])
    assert dates[11].strftime("%Y-%m-%d") == "2024-01-16"
    fake = _FakeS3()
    _run(fake, bars, staging)

    aaa = pd.read_parquet(
        io.BytesIO(
            fake.objects[MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")]
        )
    )
    vol = aaa["volume"].to_numpy()
    # Pre-split volume is scaled by the 2:1 ratio (continuous), post-split raw.
    np.testing.assert_allclose(vol[:11], raw_vol * 2.0, rtol=1e-12)
    np.testing.assert_allclose(vol[11:], raw_vol, rtol=1e-12)

    # SPY has no split: published volume == raw share volume (not close*volume).
    spy = pd.read_parquet(
        io.BytesIO(
            fake.objects[MonthPartition("SPY", "underlying_features", 2024, 1).s3_key("historical")]
        )
    )
    np.testing.assert_allclose(spy["volume"].to_numpy(), 10_000.0, rtol=1e-12)


def test_hv_split_adjustment_no_fake_range_or_gap(tmp_path: Path) -> None:
    """The realized-vol family is computed from the SAME single-factor-adjusted
    OHLC, so a pure split neither invents an overnight gap (cc / Yang-Zhang) nor
    rescales the intraday range (Garman-Klass). Deriving off split-raw bars gives
    byte-identical hv to deriving off the continuous economic bars."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    dates = _dates(23)
    rs = np.random.RandomState(3)
    econ_close = _close_from_returns(0.012 * rs.randn(23))
    econ_open = econ_close.copy()
    econ_open[1:] = econ_close[:-1] * np.exp(0.006 * rs.randn(22))
    econ_high = np.maximum(econ_open, econ_close) * np.exp(np.abs(0.007 * rs.randn(23)))
    econ_low = np.minimum(econ_open, econ_close) * np.exp(-np.abs(0.007 * rs.randn(23)))

    # AAA's RAW bars are 2x the economic price before a 2:1 split at index 11.
    scale = np.where(np.arange(23) < 11, 2.0, 1.0)
    _write_bars(
        bars,
        "AAA",
        dates,
        econ_close * scale,
        1_000.0,
        open_=econ_open * scale,
        high=econ_high * scale,
        low=econ_low * scale,
    )
    _write_bars(bars, "SPY", dates, 400.0 + np.arange(23), 10_000.0)
    assert dates[11].strftime("%Y-%m-%d") == "2024-01-16"
    _write_corpactions(bars, splits=[{"ticker": "AAA", "ex_date": "2024-01-16", "ratio": 2.0}])
    fake = _FakeS3()
    _run(fake, bars, staging)

    key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    got = pd.read_parquet(io.BytesIO(fake.objects[key]))
    # Expected: hv on the continuous economic OHLC directly (no split, no adjust).
    econ = compute_ticker_features(
        "AAA",
        _series(dates, econ_close, np.full(23, 1e6), open_=econ_open, high=econ_high, low=econ_low),
        _factor(dates),
    )
    # 23-day fixture -> only the 20d family is finite; adjustment invariance is
    # window-independent, so the 20d columns fully exercise the OHLC-adjust path.
    for col in (c for c in HV_COLUMNS if c.startswith("hv_20d")):
        g, e = got[col].to_numpy(), econ[col].to_numpy()
        finite = ~np.isnan(e)
        assert finite.any(), col
        np.testing.assert_allclose(g[finite], e[finite], rtol=1e-12, atol=1e-15, err_msg=col)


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
    --derivation-version authorises; a lower (but >= floor) one is refused."""
    bars = tmp_path / "bars"
    _standard_lake(bars)
    fake = _FakeS3()
    _run(fake, bars, tmp_path / "staging1")  # default version == MIN (the floor)

    # The bars history changes (e.g. a mirror top-up rewrote a partition).
    _write_bars(bars, "AAA", _dates(23), 100.0 * 1.02 ** np.arange(23), 1_000.0)
    with pytest.raises(DerivationVersionError, match="derivation-version"):
        _run(fake, bars, tmp_path / "staging2")  # same version -> refuse

    bumped = MIN_DERIVATION_VERSION + 1
    totals = _run(fake, bars, tmp_path / "staging3", derivation_version=bumped)
    assert totals["published"] >= 1
    key = MonthPartition("AAA", "underlying_features", 2024, 1).s3_key("historical")
    df = pd.read_parquet(io.BytesIO(fake.objects[key]))
    assert df["ret_21d"].iloc[21] == pytest.approx(1.02**21 - 1.0, rel=1e-12)  # bumped bytes
    uni = pd.read_parquet(io.BytesIO(fake.objects[UNDERLYING_FEATURES_MANIFEST_KEY]))
    assert uni.loc[uni["ticker"] == "AAA", "derivation_version"].tolist() == [bumped]

    with pytest.raises(DerivationVersionError, match="downgrade"):
        # MIN < recorded MIN+1 -> refused even though it clears the floor.
        _run(fake, bars, tmp_path / "staging4", derivation_version=MIN_DERIVATION_VERSION)


def test_derivation_version_below_floor_refused(tmp_path: Path) -> None:
    """v1 predates the realized-vol family and v2 predates the hv_{5,10}d
    windows; the writer refuses a lower version outright so a v1/v2-tagged
    partition can never silently carry columns its generation lacked."""
    bars, staging = tmp_path / "bars", tmp_path / "staging"
    _standard_lake(bars)
    fake = _FakeS3()
    assert MIN_DERIVATION_VERSION == 3  # am-004 floor (2) + the hv_{5,10}d bump
    with pytest.raises(DerivationVersionError, match="am-004"):
        _run(fake, bars, staging, derivation_version=MIN_DERIVATION_VERSION - 1)
    assert fake.put_keys == []  # refused before any publish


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
