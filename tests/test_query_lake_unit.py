"""Per-method unit tests for the QueryLake facade (LOCK-045 §6).

Uses tiny synthetic Parquet partitions (tests/fixtures/lake/) that mimic the
lake's by-ticker / by-symbol layout under a temp cache root, so the real
cache fall-through code path (LOCK-045 §6.6) is exercised without S3. The
golden-record fixture is intentionally NOT used here (charter §6).
"""

from __future__ import annotations

import importlib.util
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from optionsr.data import LakeFreshnessError, QueryLake

_BUILDER_PATH = Path(__file__).parent / "fixtures" / "lake" / "_build_synthetic_lake.py"
_spec = importlib.util.spec_from_file_location("_build_synthetic_lake", _BUILDER_PATH)
B = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(B)

TD = B.SYN_TRADE_DATE
TICKER = B.SYN_TICKER
INDEX = B.SYN_INDEX


@pytest.fixture()
def lake(tmp_path) -> QueryLake:
    B.build_all(tmp_path)
    return QueryLake(cache_root=tmp_path)


def test_stocks_returns_dataframe_with_expected_columns(lake):
    df = lake.stocks(TICKER, date(2024, 10, 15), date(2024, 10, 17))
    assert list(df.columns)[:7] == ["date", "open", "high", "low", "close", "volume", "vwap"]
    assert len(df) == 3


def test_indices_returns_dataframe_with_expected_columns(lake):
    df = lake.indices(INDEX, date(2024, 10, 15), date(2024, 10, 17))
    assert "date" in df.columns and "value" in df.columns
    assert len(df) == 3


def test_strikes_filter_by_dte(lake):
    df = lake.strikes(TICKER, TD, dte=(30, 40))
    assert len(df) > 0
    days = (df["expirDate"].map(lambda s: date.fromisoformat(s)) - TD).map(lambda x: x.days)
    assert days.between(30, 40).all()


def test_strikes_filter_by_delta(lake):
    df = lake.strikes(TICKER, TD, delta=(0.30, 0.70))
    assert len(df) > 0
    assert df["delta"].between(0.30, 0.70).all()


def test_strikes_raises_on_raw_prefix_access(lake):
    with pytest.raises(ValueError, match="raw/ access forbidden"):
        lake._read_parquet("orats-strikes/raw/ORATS_SMV_Strikes_20241017.zip.parquet")


def test_iv30d_smoke(lake):
    v = lake.iv30d(TICKER, TD)
    assert isinstance(v, float) and v == v and 0.0 <= v <= 5.0


def test_iv60d_smoke(lake):
    v = lake.iv60d(TICKER, TD)
    assert isinstance(v, float) and v == v and 0.0 <= v <= 5.0


def test_iv90d_smoke(lake):
    v = lake.iv90d(TICKER, TD)
    assert isinstance(v, float) and v == v and 0.0 <= v <= 5.0


def test_or_fcst_20d_smoke(lake):
    v = lake.or_fcst_20d(TICKER, TD)
    assert isinstance(v, float) and v == v and 0.0 <= v <= 5.0


def test_slope_smoke(lake):
    # Synthetic 35-DTE expiry was generated with slope=1.0; the fit must recover it.
    v = lake.slope(TICKER, TD, 30)
    assert isinstance(v, float) and v == v
    assert abs(v - 1.0) / 1.0 <= 0.05


def test_deriv_smoke(lake):
    # Synthetic 35-DTE expiry was generated with deriv=0.09; the fit must recover it.
    v = lake.deriv(TICKER, TD, 30)
    assert isinstance(v, float) and v == v
    assert abs(v - 0.09) / 0.09 <= 0.05


def test_contango_smoke(lake):
    v = lake.contango(TICKER, TD)
    assert isinstance(v, float) and v == v and v > 0.0


def test_iv_rank_1y_smoke(lake):
    v = lake.iv_rank_1y(TICKER, TD)
    assert isinstance(v, float) and v == v and 0.0 <= v <= 1.0


def test_vol_surface_freshness_returns_utc_datetime(lake):
    ts = lake.vol_surface_freshness(TICKER, TD)
    assert isinstance(ts, datetime)
    assert ts.tzinfo is not None and ts.utcoffset() == timedelta(0)


def test_chain_provenance_returns_required_keys(lake):
    prov = lake.chain_provenance(TICKER, TD)
    assert set(prov) == {"source", "source_sha256", "s3_key", "cache_path", "served_from"}
    assert prov["source"] == "orats-strikes"
    assert prov["served_from"] == "cache"
    assert len(prov["source_sha256"]) == 64
    assert prov["s3_key"] == f"orats-strikes/by-ticker/{TICKER}/{TD.year}.parquet"


def test_banned_method_raises_NotImplementedError(lake):
    with pytest.raises(NotImplementedError, match=r"LOCK-045 §6.3"):
        getattr(lake, "next_earnings_date")
    # also a plain unknown attribute must remain AttributeError
    with pytest.raises(AttributeError):
        getattr(lake, "totally_unknown_attribute_xyz")


def test_lake_freshness_error_on_stale_cache(tmp_path):
    B.build_all(tmp_path)
    stale = datetime.now(timezone.utc) - timedelta(days=5)
    (tmp_path / "_cache_metadata.json").write_text(
        json.dumps({"orats-strikes": {"last_sync_at": stale.isoformat()}})
    )
    q = QueryLake(cache_root=tmp_path)
    with pytest.raises(LakeFreshnessError):
        q.check_freshness("orats-strikes")


def test_lake_freshness_ok_on_fresh_cache(tmp_path):
    B.build_all(tmp_path)
    fresh = datetime.now(timezone.utc)
    (tmp_path / "_cache_metadata.json").write_text(
        json.dumps({"orats-strikes": {"last_sync_at": fresh.isoformat()}})
    )
    q = QueryLake(cache_root=tmp_path)
    ts = q.check_freshness("orats-strikes")
    assert ts.tzinfo is not None
