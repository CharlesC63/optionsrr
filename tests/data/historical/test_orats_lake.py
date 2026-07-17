"""Hermetic tests for the ORATS lake reader (``optionsr.data.orats_lake``).

No live S3 / network: partitions are either tiny local parquet fixtures (``file://``
mode) or served by an in-memory fake S3 client that counts ``get_object`` calls so the
cache skip-existing behaviour is observable.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.data import orats_lake
from optionsr.data.orats_lake import (
    CHAIN_UNIVERSE,
    DATASETS,
    NonChainTickerError,
    load_chain,
    load_iv,
)
from optionsr.ingest.orats.paths import MonthPartition

# --- fixtures -----------------------------------------------------------------


def _cores_frame(trade_dates: list[str], *, ticker: str = "SPY") -> pd.DataFrame:
    n = len(trade_dates)
    return pd.DataFrame(
        {
            "trade_date": trade_dates,
            "ticker": [ticker] * n,
            "atm_iv_30d": [10.7] * n,  # vendor PERCENT
            "atm_iv_60d": [11.5] * n,
            "atm_iv_90d": [12.0] * n,
            "iv_pctile_1y": [42.0] * n,  # 0-100 percentile, NOT normalised
            "skew_30d": [-0.03] * n,
        }
    )


def _strikes_frame(trade_dates: list[str], *, ticker: str = "SPY") -> pd.DataFrame:
    n = len(trade_dates)
    return pd.DataFrame(
        {
            "trade_date": trade_dates,
            "ticker": [ticker] * n,
            "expir_date": ["2024-07-19"] * n,
            "strike": [500.0] * n,
            "option_type": ["C"] * n,
            "bid": [1.2] * n,
            "ask": [1.3] * n,
            "mid_iv": [0.21] * n,  # decimal — must NOT be normalised
            "delta": [0.5] * n,
        }
    )


def _parquet_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_parquet(buf)
    return buf.getvalue()


def _write_local_partition(
    root: Path, df: pd.DataFrame, *, ticker: str, dataset: str, year: int, month: int
) -> None:
    part = MonthPartition(ticker=ticker, source=dataset, year=year, month=month)
    path = part.local_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)


class _ClientError(Exception):
    """Mimic botocore ClientError for a missing key."""

    def __init__(self, code: str = "NoSuchKey") -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class _FakeS3:
    """In-memory S3 stand-in: maps key -> parquet bytes, counts get_object calls."""

    def __init__(self, store: dict[str, bytes]) -> None:
        self.store = store
        self.calls = 0

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:  # noqa: N803
        self.calls += 1
        if Key not in self.store:
            raise _ClientError()
        return {"Body": io.BytesIO(self.store[Key])}


def _s3_store(entries: list[tuple[pd.DataFrame, str, str, int, int]]) -> dict[str, bytes]:
    """Build an {s3_key: parquet_bytes} store from (df, ticker, dataset, y, m) tuples."""
    store: dict[str, bytes] = {}
    for df, ticker, dataset, year, month in entries:
        part = MonthPartition(ticker=ticker, source=dataset, year=year, month=month)
        store[part.s3_key("historical")] = _parquet_bytes(df)
    return store


# --- dataset / universe guards ------------------------------------------------


class TestGuards:
    def test_unknown_dataset_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="unknown dataset"):
            load_iv(
                "SPY",
                "not_a_dataset",
                start=date(2024, 1, 1),
                end=date(2024, 1, 31),
                out_uri=f"file://{tmp_path}",
                cache_dir=None,
            )

    def test_strikes_for_non_chain_ticker_raises(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Hermetic: reset the per-process universe cache and serve a coverage
        # manifest that does NOT contain AAPL — membership is manifest-only
        # (LOCK-048 D2; the fail-soft roster floor is retired, P0.4).
        monkeypatch.setattr(orats_lake, "_UNIVERSE_CACHE", None)
        monkeypatch.setattr(
            orats_lake,
            "_load_strikes_universe_manifest",
            lambda client_factory=None: {"SPY"},
        )
        with pytest.raises(NonChainTickerError, match="no strikes partitions"):
            load_iv(
                "AAPL",
                "strikes",
                start=date(2024, 6, 1),
                end=date(2024, 6, 30),
                out_uri=f"file://{tmp_path}",
                cache_dir=None,
                client_factory=lambda: _FakeS3({}),
            )

    def test_load_chain_non_chain_ticker_raises(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(orats_lake, "_UNIVERSE_CACHE", None)
        monkeypatch.setattr(
            orats_lake,
            "_load_strikes_universe_manifest",
            lambda client_factory=None: {"SPY"},
        )
        with pytest.raises(NonChainTickerError):
            load_chain(
                "TSLA",
                start=date(2024, 6, 1),
                end=date(2024, 6, 30),
                out_uri=f"file://{tmp_path}",
                cache_dir=None,
                client_factory=lambda: _FakeS3({}),
            )

    def test_chain_universe_covers_audit_set(self) -> None:
        # CHAIN_UNIVERSE is the legacy REST-built partition WRITE-PROTECTION
        # list (retired as a membership gate — LOCK-048 D2 / P0.4). Pinned at
        # exactly the 22 legacy ETFs so a drift is a conscious decision.
        assert {"SPY", "QQQ", "IWM", "DIA", "XOP", "SMH", "XLC"} <= CHAIN_UNIVERSE
        assert len(CHAIN_UNIVERSE) == 22
        assert DATASETS == {
            "cores",
            "dailies",
            "hvs",
            "ivrank",
            "iv_surface",  # chain-derived (LOCK-048 am-001 A3, P1.3)
            "monies_forecast",
            "monies_implied",
            "strikes",
            "summaries",
            "underlying_features",  # bars-derived (LOCK-048 am-002 A1b)
        }


# --- file:// reads ------------------------------------------------------------


class TestLocalReads:
    def test_concat_across_months_and_trim_window(self, tmp_path: Path) -> None:
        _write_local_partition(
            tmp_path,
            _cores_frame(["2024-01-30", "2024-01-31"]),
            ticker="SPY",
            dataset="cores",
            year=2024,
            month=1,
        )
        _write_local_partition(
            tmp_path,
            _cores_frame(["2024-02-01", "2024-02-02"]),
            ticker="SPY",
            dataset="cores",
            year=2024,
            month=2,
        )
        out = load_iv(
            "SPY",
            "cores",
            start=date(2024, 1, 31),
            end=date(2024, 2, 1),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
        )
        # window trims out 01-30 and 02-02; partitions are month-granular but the
        # loader trims to the exact [start, end].
        assert list(pd.to_datetime(out["trade_date"]).dt.strftime("%Y-%m-%d")) == [
            "2024-01-31",
            "2024-02-01",
        ]

    def test_cores_iv_normalised_to_decimal_by_default(self, tmp_path: Path) -> None:
        _write_local_partition(
            tmp_path,
            _cores_frame(["2024-01-15"]),
            ticker="SPY",
            dataset="cores",
            year=2024,
            month=1,
        )
        out = load_iv(
            "SPY",
            "cores",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
        )
        assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.107)
        assert out["atm_iv_90d"].iloc[0] == pytest.approx(0.12)
        # percentile + skew are NOT IV percents → untouched.
        assert out["iv_pctile_1y"].iloc[0] == pytest.approx(42.0)
        assert out["skew_30d"].iloc[0] == pytest.approx(-0.03)

    def test_normalize_iv_false_keeps_percent(self, tmp_path: Path) -> None:
        _write_local_partition(
            tmp_path,
            _cores_frame(["2024-01-15"]),
            ticker="SPY",
            dataset="cores",
            year=2024,
            month=1,
        )
        out = load_iv(
            "SPY",
            "cores",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
            normalize_iv=False,
        )
        assert out["atm_iv_30d"].iloc[0] == pytest.approx(10.7)

    def test_strikes_iv_never_normalised(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Hermetic membership: strikes reads consult the coverage manifest
        # (LOCK-048 D2 — the ETF short-circuit is retired), so stub the
        # loader rather than depend on live S3 credentials in CI.
        monkeypatch.setattr(orats_lake, "_UNIVERSE_CACHE", None)
        monkeypatch.setattr(
            orats_lake,
            "_load_strikes_universe_manifest",
            lambda client_factory=None: {"SPY"},
        )
        _write_local_partition(
            tmp_path,
            _strikes_frame(["2024-06-03"]),
            ticker="SPY",
            dataset="strikes",
            year=2024,
            month=6,
        )
        out = load_chain(
            "SPY",
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
        )
        assert out["mid_iv"].iloc[0] == pytest.approx(0.21)

    def test_missing_partition_returns_empty(self, tmp_path: Path) -> None:
        out = load_iv(
            "SPY",
            "cores",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
        )
        assert out.empty

    def test_corrupt_partition_missing_identity_col_raises(self, tmp_path: Path) -> None:
        bad = pd.DataFrame({"ticker": ["SPY"], "atm_iv_30d": [10.0]})  # no trade_date
        _write_local_partition(tmp_path, bad, ticker="SPY", dataset="cores", year=2024, month=1)
        with pytest.raises(ValueError, match="missing required column"):
            load_iv(
                "SPY",
                "cores",
                start=date(2024, 1, 1),
                end=date(2024, 1, 31),
                out_uri=f"file://{tmp_path}",
                cache_dir=None,
            )


# --- S3 reads + cache skip-existing -------------------------------------------


class TestS3AndCache:
    def test_reads_from_s3_then_caches_and_skips(self, tmp_path: Path) -> None:
        store = _s3_store([(_cores_frame(["2024-01-15"]), "SPY", "cores", 2024, 1)])
        fake = _FakeS3(store)
        kw = dict(
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=orats_lake.LAKE_OUT,
            cache_dir=tmp_path,
            client_factory=lambda: fake,
        )

        first = load_iv("SPY", "cores", **kw)  # type: ignore[arg-type]
        assert len(first) == 1
        assert fake.calls == 1
        # the partition is now mirrored under the cache
        cached = MonthPartition("SPY", "cores", 2024, 1).local_path(tmp_path)
        assert cached.is_file()

        second = load_iv("SPY", "cores", **kw)  # type: ignore[arg-type]
        assert len(second) == 1
        assert fake.calls == 1, "second read must hit cache, not S3"

    def test_missing_s3_key_is_non_fatal(self, tmp_path: Path) -> None:
        fake = _FakeS3({})  # empty store -> every get_object 404s
        out = load_iv(
            "SPY",
            "cores",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=orats_lake.LAKE_OUT,
            cache_dir=tmp_path,
            client_factory=lambda: fake,
        )
        assert out.empty
        assert fake.calls == 1  # one month enumerated, one (failed) lookup
