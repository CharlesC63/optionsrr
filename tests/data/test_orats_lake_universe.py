"""Hermetic tests for the predicate-derived chain universe (LOCK-048 D2 staged draft).

Covers ``optionsr.data.orats_lake.chain_bearing_tickers`` and the replaced
``strikes`` membership gate: the legacy 22-ETF ``CHAIN_UNIVERSE`` floor
short-circuits with NO S3 client; manifest-covered tickers are admitted;
genuinely-absent chains still raise ``NonChainTickerError``; a manifest read
failure fails SOFT (warning + fallback to ``CHAIN_UNIVERSE`` only — the
pre-expansion behaviour). No live S3 / network: the coverage manifest
(``orats/_manifests/strikes_universe.parquet``) is fake parquet bytes served by
an in-memory client.
"""

from __future__ import annotations

import io
import logging
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.data import orats_lake
from optionsr.data.orats_lake import (
    CHAIN_UNIVERSE,
    NonChainTickerError,
    chain_bearing_tickers,
    load_chain,
    load_iv,
)
from optionsr.ingest.orats.paths import MonthPartition
from optionsr.ingest.orats.strikes_transcode import UNIVERSE_MANIFEST_KEY

# --- fixtures -----------------------------------------------------------------


@pytest.fixture(autouse=True)
def _fresh_universe_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate the per-process membership cache from test-order effects."""
    monkeypatch.setattr(orats_lake, "_UNIVERSE_CACHE", None)


def _manifest_bytes(tickers: list[str]) -> bytes:
    """Fake transcoder coverage manifest — the exact column contract."""
    df = pd.DataFrame(
        {
            "ticker": tickers,
            "yyyy": [2024] * len(tickers),
            "mm": [1] * len(tickers),
            "n_days": [21] * len(tickers),
            "n_rows": [100_000] * len(tickers),
        }
    )
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    return buf.getvalue()


def _strikes_frame(trade_dates: list[str], *, ticker: str) -> pd.DataFrame:
    n = len(trade_dates)
    return pd.DataFrame(
        {
            "trade_date": trade_dates,
            "ticker": [ticker] * n,
            "expir_date": ["2024-02-16"] * n,
            "strike": [190.0] * n,
            "option_type": ["C"] * n,
            "bid": [1.2] * n,
            "ask": [1.3] * n,
            "mid_iv": [0.21] * n,
        }
    )


def _parquet_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_parquet(buf)
    return buf.getvalue()


class _ClientError(Exception):
    """Mimic botocore ClientError for a missing key."""

    def __init__(self, code: str = "NoSuchKey") -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class _FakeS3:
    """In-memory S3 stand-in: maps key -> bytes, counts get_object calls."""

    def __init__(self, store: dict[str, bytes]) -> None:
        self.store = store
        self.calls = 0

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:  # noqa: N803
        self.calls += 1
        if Key not in self.store:
            raise _ClientError()
        return {"Body": io.BytesIO(self.store[Key])}


def _boom_factory() -> object:
    raise AssertionError(
        "S3 client factory must NOT be invoked — CHAIN_UNIVERSE tickers "
        "short-circuit membership without a manifest read"
    )


# --- chain_bearing_tickers ------------------------------------------------------


class TestChainBearingTickers:
    def test_union_of_legacy_floor_and_manifest(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL", "TSLA"])})
        got = chain_bearing_tickers(client_factory=lambda: fake)
        assert CHAIN_UNIVERSE <= got
        assert {"AAPL", "TSLA"} <= got
        assert len(got) == len(CHAIN_UNIVERSE) + 2

    def test_cached_per_process_single_manifest_read(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL"])})
        first = chain_bearing_tickers(client_factory=lambda: fake)
        second = chain_bearing_tickers(client_factory=lambda: fake)
        assert first == second
        assert fake.calls == 1, "second call must hit the per-process cache"

    def test_refresh_escape_hatch_re_reads(self) -> None:
        fake = _FakeS3({})  # first read 404s -> fail-soft, cached fallback
        assert chain_bearing_tickers(client_factory=lambda: fake) == CHAIN_UNIVERSE
        # a transcode run publishes the manifest; refresh picks it up
        fake.store[UNIVERSE_MANIFEST_KEY] = _manifest_bytes(["AAPL"])
        got = chain_bearing_tickers(client_factory=lambda: fake, refresh=True)
        assert "AAPL" in got
        assert fake.calls == 2

    def test_read_failure_falls_back_to_chain_universe_with_warning(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        fake = _FakeS3({})  # every get_object 404s
        with caplog.at_level(logging.WARNING, logger="optionsr.data.orats_lake"):
            got = chain_bearing_tickers(client_factory=lambda: fake)
        assert got == CHAIN_UNIVERSE
        assert any("strikes-universe manifest read failed" in rec.message for rec in caplog.records)

    def test_tickers_uppercased_from_manifest(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["aapl"])})
        assert "AAPL" in chain_bearing_tickers(client_factory=lambda: fake)


# --- the strikes membership gate in load_iv / load_chain -------------------------


class TestMembershipGate:
    def test_legacy_etf_short_circuits_without_any_client(self, tmp_path: Path) -> None:
        # SPY is in CHAIN_UNIVERSE: membership must not construct an S3 client
        # (file:// partition read; _boom_factory raises if ever called).
        out = load_iv(
            "SPY",
            "strikes",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
            client_factory=_boom_factory,
        )
        assert out.empty  # no partitions written — but no raise, no S3 touch

    def test_manifest_ticker_admitted_and_read(self, tmp_path: Path) -> None:
        part = MonthPartition(ticker="AAPL", source="strikes", year=2024, month=1)
        fake = _FakeS3(
            {
                UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL"]),
                part.s3_key("historical"): _parquet_bytes(
                    _strikes_frame(["2024-01-05"], ticker="AAPL")
                ),
            }
        )
        out = load_chain(
            "AAPL",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=orats_lake.LAKE_OUT,
            cache_dir=tmp_path,
            client_factory=lambda: fake,
        )
        assert len(out) == 1
        assert out["ticker"].iloc[0] == "AAPL"
        assert out["mid_iv"].iloc[0] == pytest.approx(0.21)  # never normalised

    def test_unknown_ticker_still_raises_non_chain(self, tmp_path: Path) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL"])})
        with pytest.raises(
            NonChainTickerError, match="no strikes partitions exist in the lake for ZZZQ"
        ):
            load_iv(
                "ZZZQ",
                "strikes",
                start=date(2024, 1, 1),
                end=date(2024, 1, 31),
                out_uri=orats_lake.LAKE_OUT,
                cache_dir=tmp_path,
                client_factory=lambda: fake,
            )

    def test_manifest_failure_restores_pre_expansion_gate(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        # Unreadable manifest -> membership degrades to CHAIN_UNIVERSE only,
        # so a single name raises exactly as before the expansion (fail-soft,
        # never a crash from the manifest path itself).
        fake = _FakeS3({})
        with caplog.at_level(logging.WARNING, logger="optionsr.data.orats_lake"):
            with pytest.raises(NonChainTickerError, match="no strikes partitions"):
                load_iv(
                    "AAPL",
                    "strikes",
                    start=date(2024, 1, 1),
                    end=date(2024, 1, 31),
                    out_uri=orats_lake.LAKE_OUT,
                    cache_dir=tmp_path,
                    client_factory=lambda: fake,
                )
        assert any("strikes-universe manifest read failed" in rec.message for rec in caplog.records)

    def test_non_strikes_datasets_never_consult_membership(self, tmp_path: Path) -> None:
        # dailies for a single name: no gate, no manifest read.
        out = load_iv(
            "AAPL",
            "dailies",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
            client_factory=_boom_factory,
        )
        assert out.empty
