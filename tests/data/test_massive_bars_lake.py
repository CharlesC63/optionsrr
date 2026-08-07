"""Read-time adjustment + survivorship fidelity for the Massive bars reader.

All hermetic — synthetic RAW partitions + a synthetic corpactions table written
to a local ``file://`` lake; no network.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from optionsr.data.massive_bars_lake import (
    BAR_VALUE_COLUMNS,
    load_adjusted_bars,
    load_corporate_actions_table,
    load_raw_bars,
)
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.paths import BarPartition, corpactions_relkey
from optionsr.ingest.massive_bars.schemas import BARS_SCHEMA, CORPACTION_SCHEMAS


def _bar(d: date, o: float, h: float, lo: float, c: float, v: float, tx: int = 100) -> dict:
    return {
        "ticker": "",  # set by _write_raw
        "date": d,
        "open": o,
        "high": h,
        "low": lo,
        "close": c,
        "volume": v,
        "transactions": tx,
        "window_start_ns": 0,
    }


def _write_raw(root: Path, ticker: str, year: int, rows: list[dict]) -> None:
    import pandas as pd

    df = pd.DataFrame([{**r, "ticker": ticker} for r in rows])
    part = BarPartition(ticker, year)
    path = part.local_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(df, schema=BARS_SCHEMA, preserve_index=False), path)


def _write_corp(root: Path, kind: str, rows: list[dict]) -> None:
    import pandas as pd

    df = pd.DataFrame(rows)
    path = root / corpactions_relkey(kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(
        pa.Table.from_pandas(df, schema=CORPACTION_SCHEMAS[kind], preserve_index=False), path
    )


# --- splits: continuity across a 10:1 (NVDA-shaped) split --------------------


def test_split_adjustment_is_continuous(tmp_path: Path) -> None:
    # NVDA-shaped raw bars: ~1200 before, ~121 after a 10:1 split on 2024-06-10.
    _write_raw(
        tmp_path,
        "NVDA",
        2024,
        [
            _bar(date(2024, 6, 6), 1190, 1210, 1185, 1200.0, 200_000.0),
            _bar(date(2024, 6, 7), 1205, 1215, 1200, 1209.0, 210_000.0),
            _bar(date(2024, 6, 10), 120.5, 122, 120, 120.9, 2_100_000.0),
            _bar(date(2024, 6, 11), 121, 122, 120.5, 121.5, 2_000_000.0),
        ],
    )
    _write_corp(
        tmp_path,
        "splits",
        [
            {
                "ticker": "NVDA",
                "ex_date": date(2024, 6, 10),
                "split_from": 1.0,
                "split_to": 10.0,
                "ratio": 10.0,
                "id": "s1",
            }
        ],
    )
    lake = f"file://{tmp_path}"

    raw = load_raw_bars(
        ["NVDA"], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None
    )
    adj = load_adjusted_bars(
        ["NVDA"], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None
    )

    raw_n = raw.xs("NVDA", level="ticker").sort_index()
    adj_n = adj.xs("NVDA", level="ticker").sort_index()

    # RAW is untouched: the pre-split close stays ~1209 (the fake -90% jump is real in raw).
    assert raw_n["close"].iloc[1] == 1209.0
    raw_split_day_ret = raw_n["close"].iloc[2] / raw_n["close"].iloc[1] - 1
    assert raw_split_day_ret < -0.5

    # ADJUSTED is continuous: pre-split close back-adjusted onto the post-split scale.
    assert abs(adj_n["close"].iloc[1] - 120.9) < 1e-9  # 1209 / 10
    assert abs(adj_n["ret"].iloc[2]) < 1e-9  # no fake jump on the split day
    assert adj_n["ret"].abs().max() < 0.02  # whole window is continuous
    # Volume forward-adjusts by the ratio on pre-split rows.
    assert abs(adj_n["volume"].iloc[0] - 2_000_000.0) < 1e-6  # 200k * 10


# --- dividends: total-return back-adjustment ---------------------------------


def test_dividend_adjustment_scales_pre_ex_prices(tmp_path: Path) -> None:
    _write_raw(
        tmp_path,
        "AAPL",
        2024,
        [
            _bar(date(2024, 5, 8), 99, 100, 98, 99.5, 1_000_000.0),
            _bar(date(2024, 5, 9), 99.5, 100.5, 99, 100.0, 1_000_000.0),  # prev close = 100
            _bar(date(2024, 5, 10), 100.5, 101.5, 100, 101.0, 1_000_000.0),  # ex-date
            _bar(date(2024, 5, 13), 101, 102.5, 100.5, 102.0, 1_000_000.0),
        ],
    )
    _write_corp(
        tmp_path,
        "dividends",
        [
            {
                "ticker": "AAPL",
                "ex_date": date(2024, 5, 10),
                "cash_amount": 0.50,
                "currency": "USD",
                "dividend_type": "CD",
                "frequency": 4,
                "pay_date": date(2024, 5, 16),
                "record_date": date(2024, 5, 13),
                "id": "d1",
            }
        ],
    )
    lake = f"file://{tmp_path}"

    with_div = load_adjusted_bars(
        ["AAPL"], start=date(2024, 5, 1), end=date(2024, 5, 31), lake_uri=lake, cache_dir=None
    )
    no_div = load_adjusted_bars(
        ["AAPL"],
        start=date(2024, 5, 1),
        end=date(2024, 5, 31),
        adjust_dividends=False,
        lake_uri=lake,
        cache_dir=None,
    )
    a = with_div.xs("AAPL", level="ticker").sort_index()
    b = no_div.xs("AAPL", level="ticker").sort_index()

    # factor = 1 - 0.50/100 = 0.995 applied to the pre-ex close (2024-05-09).
    assert abs(a["close"].iloc[1] - 100.0 * 0.995) < 1e-9
    assert abs(b["close"].iloc[1] - 100.0) < 1e-9  # no-div leaves it raw
    # On/after the ex-date prices are unchanged either way.
    assert abs(a["close"].iloc[2] - 101.0) < 1e-9
    # Volume is never touched by dividends.
    assert abs(a["volume"].iloc[0] - 1_000_000.0) < 1e-6


# --- survivorship: point-in-time fidelity (delisted name) --------------------


def test_delisted_ticker_present_in_window_absent_after(tmp_path: Path) -> None:
    # TWTR (NYSE-listed 2013 .. delisted Oct-2022): rows for its listed life only.
    for yr in (2018, 2019, 2020, 2021, 2022):
        _write_raw(
            tmp_path,
            "TWTR",
            yr,
            [_bar(date(yr, 6, 15), 40, 41, 39, 40.5, 10_000_000.0)],
        )
    lake = f"file://{tmp_path}"

    listed = load_raw_bars(
        ["TWTR"], start=date(2018, 1, 1), end=date(2023, 12, 31), lake_uri=lake, cache_dir=None
    )
    years = {d.year for d in listed.index.get_level_values("trade_date")}
    assert years == {2018, 2019, 2020, 2021, 2022}  # present across listed life
    assert max(listed.index.get_level_values("trade_date")).year == 2022  # vanishes at delist

    after = load_raw_bars(
        ["TWTR"], start=date(2023, 1, 1), end=date(2023, 12, 31), lake_uri=lake, cache_dir=None
    )
    assert after.empty  # no fabricated post-delist rows


# --- empty corpactions: adjustment is an identity (+ ret) --------------------


def test_no_corpactions_means_no_adjustment(tmp_path: Path) -> None:
    _write_raw(
        tmp_path,
        "ZZZ",
        2024,
        [
            _bar(date(2024, 3, 1), 10, 11, 9, 10.0, 500.0),
            _bar(date(2024, 3, 4), 10, 11, 9, 11.0, 500.0),
        ],
    )
    lake = f"file://{tmp_path}"
    assert load_corporate_actions_table("splits", lake_uri=lake).empty

    raw = load_raw_bars(
        ["ZZZ"], start=date(2024, 3, 1), end=date(2024, 3, 31), lake_uri=lake, cache_dir=None
    )
    adj = load_adjusted_bars(
        ["ZZZ"], start=date(2024, 3, 1), end=date(2024, 3, 31), lake_uri=lake, cache_dir=None
    )
    # No corp actions -> adjusted prices identical to raw; only `ret` is added.
    assert (adj["close"].to_numpy() == raw["close"].to_numpy()).all()
    assert "ret" in adj.columns


# --- special/liquidating dividend: no fake ex-date drop ----------------------


def test_special_dividend_uses_realized_ratio_no_fake_drop(tmp_path: Path) -> None:
    # REGRESSION (review major #4 / minor #8): cash >= prev_close must NOT be
    # silently dropped (leaving a fake -50% ex-date return) nor collapse prices
    # to ~0; it is removed via the realized ex-day ratio.
    _write_raw(
        tmp_path,
        "PENNY",
        2024,
        [
            _bar(date(2024, 1, 2), 1, 1, 1, 1.00, 1000.0),
            _bar(date(2024, 1, 3), 1, 1, 1, 1.00, 1000.0),
            _bar(date(2024, 1, 4), 0.5, 0.5, 0.5, 0.50, 1000.0),  # ex-day: halved by payout
        ],
    )
    _write_corp(
        tmp_path,
        "dividends",
        [
            {
                "ticker": "PENNY",
                "ex_date": date(2024, 1, 4),
                "cash_amount": 1.50,
                "currency": "USD",
                "dividend_type": "SC",
                "frequency": 0,
                "pay_date": date(2024, 1, 10),
                "record_date": date(2024, 1, 5),
                "id": "x",
            }
        ],
    )
    lake = f"file://{tmp_path}"
    adj = (
        load_adjusted_bars(
            ["PENNY"], start=date(2024, 1, 1), end=date(2024, 1, 31), lake_uri=lake, cache_dir=None
        )
        .xs("PENNY", level="ticker")
        .sort_index()
    )
    assert abs(adj["ret"].iloc[2]) < 1e-9  # ex-date is continuous, not -0.5
    assert abs(adj["close"].iloc[1] - 0.5) < 1e-9  # pre-ex on post-ex scale, not ~0


# --- S3 error classification: only true 404 is absence -----------------------


class _FakeS3Error(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.response = {"Error": {"Code": code}}


class _RaisingClient:
    def __init__(self, code: str, msg: str) -> None:
        self._err = _FakeS3Error(code, msg)

    def get_object(self, **_kw: object):
        raise self._err


def test_nonbucket_503_with_notfound_text_propagates() -> None:
    # REGRESSION (review critical #3): a 503 whose MESSAGE contains "Not Found"
    # must propagate, not be swallowed into an empty (fake-survivorship) panel.
    with pytest.raises(_FakeS3Error):
        load_raw_bars(
            ["NVDA"],
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            lake_uri="s3://some-bucket",
            cache_dir=None,
            client_factory=lambda: _RaisingClient(
                "ServiceUnavailable", "upstream Not Found in pool"
            ),
        )


def test_nosuchbucket_propagates() -> None:
    # REGRESSION (review major #5): a missing/misconfigured bucket is a deploy
    # fault and must raise, not silently yield zero bars.
    with pytest.raises(_FakeS3Error):
        load_raw_bars(
            ["NVDA"],
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            lake_uri="s3://typo-bucket",
            cache_dir=None,
            client_factory=lambda: _RaisingClient(
                "NoSuchBucket", "The specified bucket does not exist"
            ),
        )


def test_nosuchkey_is_genuine_absence() -> None:
    # A true missing key stays absence -> empty (typed) panel, no raise.
    panel = load_raw_bars(
        ["NVDA"],
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri="s3://b",
        cache_dir=None,
        client_factory=lambda: _RaisingClient("NoSuchKey", "no key"),
    )
    assert panel.empty


# --- empty panel keeps the (trade_date, ticker) contract ---------------------


def test_empty_panel_keeps_multiindex_contract(tmp_path: Path) -> None:
    # REGRESSION (review major #6): empty windows must be shaped like populated
    # ones so consumers' get_level_values / xs do not crash.
    lake = f"file://{tmp_path}"  # nothing written
    for panel in (
        load_raw_bars(
            ["NOPE"], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None
        ),
        load_adjusted_bars(
            ["NOPE"], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None
        ),
    ):
        assert panel.empty
        assert list(panel.index.names) == ["trade_date", "ticker"]
        assert set(panel.columns) >= set(BAR_VALUE_COLUMNS)
        panel.index.get_level_values("trade_date")  # must not raise


# --- dividend factor uses split-adjusted prev close --------------------------


def test_dividend_prev_close_is_split_scaled(tmp_path: Path) -> None:
    # REGRESSION (review minor #7): when a split's ex-date sits between the
    # prev-close row and the dividend ex-date, the dividend cash (post-split
    # scale) must be divided by a split-scaled prev close, not the raw one.
    _write_raw(
        tmp_path,
        "SD",
        2024,
        [
            _bar(date(2024, 1, 2), 102, 102, 102, 102.0, 1000.0),  # pre-split prev close
            _bar(date(2024, 1, 3), 51, 51, 51, 51.0, 1000.0),  # split ex + div ex (post-split)
            _bar(date(2024, 1, 4), 51, 51, 51, 51.0, 1000.0),
        ],
    )
    _write_corp(
        tmp_path,
        "splits",
        [
            {
                "ticker": "SD",
                "ex_date": date(2024, 1, 3),
                "split_from": 1.0,
                "split_to": 2.0,
                "ratio": 2.0,
                "id": "s",
            }
        ],
    )
    _write_corp(
        tmp_path,
        "dividends",
        [
            {
                "ticker": "SD",
                "ex_date": date(2024, 1, 3),
                "cash_amount": 0.25,
                "currency": "USD",
                "dividend_type": "CD",
                "frequency": 4,
                "pay_date": date(2024, 1, 9),
                "record_date": date(2024, 1, 4),
                "id": "d",
            }
        ],
    )
    lake = f"file://{tmp_path}"
    adj = (
        load_adjusted_bars(
            ["SD"], start=date(2024, 1, 1), end=date(2024, 1, 31), lake_uri=lake, cache_dir=None
        )
        .xs("SD", level="ticker")
        .sort_index()
    )
    # 2024-01-02 adj = 102 * (1/2 split) * (1 - 0.25/51 div) = 51 * 0.9950980 = 50.75.
    # The pre-fix raw-prev-close bug would give 102 * 0.5 * (1 - 0.25/102) = 50.875.
    assert abs(adj["close"].iloc[0] - 50.75) < 1e-6


# --- S3 round-trip on the new by-ticker shape + Path A (moto) -----------------


def test_reader_resolves_new_by_ticker_key_shape_on_s3() -> None:
    # §3.6/§3.7: the reader must resolve the LOCK-045 flat key
    # massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet on S3, and an object
    # written with Path A storage class reads back unchanged.
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    import pandas as pd

    cfg = load_config()
    rows = [
        _bar(date(2024, 6, 6), 1190, 1210, 1185, 1200.0, 200_000.0),
        _bar(date(2024, 6, 7), 1205, 1215, 1200, 1209.0, 210_000.0),
    ]
    df = pd.DataFrame([{**r, "ticker": "NVDA"} for r in rows])
    body = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(df, schema=BARS_SCHEMA, preserve_index=False), body)
    key = BarPartition("NVDA", 2024).s3_key("")
    assert key == "massive-stocks/by-ticker/NVDA/2024.parquet"

    with moto.mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=cfg.bucket)
        s3.put_object(
            Bucket=cfg.bucket,
            Key=key,
            Body=body.getvalue(),
            StorageClass="INTELLIGENT_TIERING",
        )
        assert s3.head_object(Bucket=cfg.bucket, Key=key)["StorageClass"] == "INTELLIGENT_TIERING"

        panel = load_raw_bars(
            ["NVDA"],
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            lake_uri=cfg.lake_uri,
            cache_dir=None,
            client_factory=lambda: s3,
        )
    assert len(panel) == 2
    assert set(panel.index.get_level_values("ticker")) == {"NVDA"}
    assert float(panel["close"].iloc[-1]) == 1209.0


def test_reader_returns_empty_for_legacy_key_shape() -> None:
    # A defensive companion to the writer guard: an object written under the OLD
    # bars/{TICKER}/year=YYYY/... shape is NOT found by the new reader (the
    # writer never produces it; the reader only looks at the new key).
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    import pandas as pd

    cfg = load_config()
    df = pd.DataFrame([{**_bar(date(2024, 6, 6), 1, 2, 0.5, 1.5, 100.0), "ticker": "NVDA"}])
    body = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(df, schema=BARS_SCHEMA, preserve_index=False), body)
    legacy_key = "bars/NVDA/year=2024/NVDA_bars_2024.parquet"

    with moto.mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=cfg.bucket)
        s3.put_object(Bucket=cfg.bucket, Key=legacy_key, Body=body.getvalue())
        panel = load_raw_bars(
            ["NVDA"],
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            lake_uri=cfg.lake_uri,
            cache_dir=None,
            client_factory=lambda: s3,
        )
    assert panel.empty  # legacy object is invisible to the new reader path


# --- perf/corpactions-hotpath: parsed-map caching + vectorized builders ------
# --- (EDGE-13 5.8h-kill root cause, PROGRESS addendum 47) --------------------


def test_corpactions_tables_read_once_per_lake_across_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 2M-row corpactions tables must be read+parsed ONCE per lake per
    process, not once per load_adjusted_bars call: the system-score path
    calls the loader once PER TICKER (sleeves/_bars.py), so per-call parsing
    made a 1,110-ticker campaign re-scan ~2M dividend rows 1,110+ times —
    the addendum-47 kill's root cause."""
    from optionsr.data import massive_bars_lake as mbl

    _write_raw(
        tmp_path,
        "AAA",
        2024,
        [
            _bar(date(2024, 6, 6), 10, 11, 9, 10.0, 1000.0),
            _bar(date(2024, 6, 7), 10, 11, 9, 10.5, 1100.0),
        ],
    )
    _write_raw(
        tmp_path,
        "BBB",
        2024,
        [
            _bar(date(2024, 6, 6), 20, 21, 19, 20.0, 2000.0),
            _bar(date(2024, 6, 7), 20, 21, 19, 20.5, 2100.0),
        ],
    )
    _write_corp(
        tmp_path,
        "splits",
        [
            {
                "ticker": "AAA",
                "ex_date": date(2024, 6, 7),
                "split_from": 1.0,
                "split_to": 2.0,
                "ratio": 2.0,
                "id": "s1",
            }
        ],
    )
    _write_corp(
        tmp_path,
        "dividends",
        [
            {
                "ticker": "BBB",
                "ex_date": date(2024, 6, 7),
                "cash_amount": 0.5,
                "currency": "USD",
                "dividend_type": "CD",
                "frequency": 4,
                "pay_date": date(2024, 6, 21),
                "record_date": date(2024, 6, 8),
                "id": "d1",
            }
        ],
    )
    lake = f"file://{tmp_path}"

    mbl.clear_corpactions_cache()
    corp_keys: list[str] = []
    real_read = mbl._read_object

    def counting_read(lake_uri: str, key: str, client_factory=None):  # type: ignore[no-untyped-def]
        if "corpactions" in key:
            corp_keys.append(key)
        return real_read(lake_uri, key, client_factory)

    monkeypatch.setattr(mbl, "_read_object", counting_read)

    # The per-ticker call shape the system-score path produces.
    for tk in ("AAA", "BBB", "AAA"):
        load_adjusted_bars(
            [tk], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None
        )

    # One read per corpactions kind per lake — EVER — not per call.
    assert len(corp_keys) == 2, corp_keys
    mbl.clear_corpactions_cache()

    # And the cached maps still adjust correctly (AAA halves pre-split).
    adj = load_adjusted_bars(
        ["AAA"], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None
    )
    aaa = adj.xs("AAA", level="ticker").sort_index()
    assert abs(aaa["close"].iloc[0] - 5.0) < 1e-9  # 10.0 / 2
    mbl.clear_corpactions_cache()


def test_corpactions_map_builders_pin_reference_semantics() -> None:
    """Behavior pin for the vectorized _splits_for/_dividends_for: identical
    maps to the row-loop reference on production-shaped (parquet-typed)
    tables — mixed-case tickers uppercased, row order preserved, non-finite/
    non-positive ratios dropped, cash<=0 dropped, NaN cash kept (it is
    skipped downstream in _adjust_one_ticker with a warning — the
    pre-existing float-column behavior)."""
    import pandas as pd

    from optionsr.data.massive_bars_lake import _dividends_for, _splits_for

    splits = pd.DataFrame(
        {
            "ticker": ["aapl", "AAPL", "MSFT", "MSFT", "TSLA"],
            "ex_date": pd.to_datetime(
                ["2024-01-05", "2023-03-01", "2024-02-02", "2024-02-01", "2024-04-01"]
            ),
            "ratio": [2.0, 4.0, float("nan"), 0.0, 3.0],
        }
    )
    smap = _splits_for(splits)
    assert smap == {
        "AAPL": [
            (pd.Timestamp("2024-01-05"), 2.0),
            (pd.Timestamp("2023-03-01"), 4.0),  # row order preserved, not date order
        ],
        "TSLA": [(pd.Timestamp("2024-04-01"), 3.0)],
    }

    dividends = pd.DataFrame(
        {
            "ticker": ["spy", "SPY", "QQQ", "IWM"],
            "ex_date": pd.to_datetime(["2024-01-10", "2024-02-10", "2024-03-10", "2024-04-10"]),
            "cash_amount": [1.5, 0.0, -0.25, 2.25],
        }
    )
    dmap = _dividends_for(dividends)
    assert dmap == {
        "SPY": [(pd.Timestamp("2024-01-10"), 1.5)],
        "IWM": [(pd.Timestamp("2024-04-10"), 2.25)],
    }

    # NaN cash is DROPPED — the review-directed STRICTER-ONLY deviation from
    # the old row loop, which kept NaN and (reviewer-proven) would have
    # applied the realized ex-day ratio as a spurious factor in
    # _adjust_one_ticker's large-dividend branch. Unreachable on the
    # schema-typed production table; the guard is future-proofing.
    nan_div = pd.DataFrame(
        {
            "ticker": ["DIA"],
            "ex_date": pd.to_datetime(["2024-05-10"]),
            "cash_amount": [float("nan")],
        }
    )
    assert _dividends_for(nan_div) == {}

    # A null ex_date on a KEPT row fails LOUD (the old loop crashed there;
    # the fail-loud contract is preserved deliberately): a corrupted
    # reference table must stop the loader, never silently under-adjust.
    bad_div = pd.DataFrame(
        {
            "ticker": ["SPY"],
            "ex_date": [pd.NaT],
            "cash_amount": [1.0],
        }
    )
    with pytest.raises(ValueError, match="null ex_date"):
        _dividends_for(bad_div)
    bad_split = pd.DataFrame(
        {
            "ticker": ["SPY"],
            "ex_date": [pd.NaT],
            "ratio": [2.0],
        }
    )
    with pytest.raises(ValueError, match="null ex_date"):
        _splits_for(bad_split)

    # Empty tables -> empty maps.
    assert _splits_for(pd.DataFrame()) == {}
    assert _dividends_for(pd.DataFrame()) == {}
