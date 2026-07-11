"""Hermetic tests for the predicate-derived chain universe (LOCK-048 D2, ratified).

Covers ``optionsr.data.orats_lake.chain_bearing_tickers`` and the ``strikes``
membership gate: membership is EXACTLY the coverage-manifest tickers (the
legacy 22-ETF floor is retired — P0.4 of the RESEARCH_COMPLETE directive);
manifest-covered tickers are admitted; genuinely-absent chains raise
``NonChainTickerError``; a manifest read failure raises
``StrikesUniverseManifestError`` (fail-LOUD — no roster fallback) and poisons
no cache. No live S3 / network: the coverage manifest
(``orats/_manifests/strikes_universe.parquet``) is fake parquet bytes served by
an in-memory client.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.data import orats_lake
from optionsr.data.orats_lake import (
    NonChainTickerError,
    StrikesUniverseManifestError,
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
        "S3 client factory must NOT be invoked — non-strikes datasets never "
        "consult chain membership (no manifest read)"
    )


# --- chain_bearing_tickers ------------------------------------------------------


class TestChainBearingTickers:
    def test_membership_is_exactly_the_manifest(self) -> None:
        # P0.4 / LOCK-048 D2: no roster union — the manifest IS the universe.
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL", "TSLA"])})
        got = chain_bearing_tickers(client_factory=lambda: fake)
        assert got == frozenset({"AAPL", "TSLA"})

    def test_etfs_are_admitted_via_manifest_like_any_ticker(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["SPY", "AAPL"])})
        got = chain_bearing_tickers(client_factory=lambda: fake)
        assert got == frozenset({"SPY", "AAPL"})

    def test_cached_per_process_single_manifest_read(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL"])})
        first = chain_bearing_tickers(client_factory=lambda: fake)
        second = chain_bearing_tickers(client_factory=lambda: fake)
        assert first == second
        assert fake.calls == 1, "second call must hit the per-process cache"

    def test_refresh_escape_hatch_re_reads(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL"])})
        assert chain_bearing_tickers(client_factory=lambda: fake) == frozenset({"AAPL"})
        # a transcode run publishes new coverage; refresh picks it up
        fake.store[UNIVERSE_MANIFEST_KEY] = _manifest_bytes(["AAPL", "TSLA"])
        got = chain_bearing_tickers(client_factory=lambda: fake, refresh=True)
        assert "TSLA" in got
        assert fake.calls == 2

    def test_read_failure_raises_loud(self) -> None:
        # P0.4: an unreadable manifest is a hard error — membership NEVER
        # degrades to the retired 22-ETF roster.
        fake = _FakeS3({})  # every get_object 404s
        with pytest.raises(StrikesUniverseManifestError, match="manifest read failed"):
            chain_bearing_tickers(client_factory=lambda: fake)

    def test_read_failure_poisons_no_cache(self) -> None:
        # After a failed load the next call retries (and succeeds once the
        # manifest is reachable) — the failure caches nothing.
        fake = _FakeS3({})
        with pytest.raises(StrikesUniverseManifestError):
            chain_bearing_tickers(client_factory=lambda: fake)
        fake.store[UNIVERSE_MANIFEST_KEY] = _manifest_bytes(["AAPL"])
        assert chain_bearing_tickers(client_factory=lambda: fake) == frozenset({"AAPL"})

    def test_tickers_uppercased_from_manifest(self) -> None:
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["aapl"])})
        assert "AAPL" in chain_bearing_tickers(client_factory=lambda: fake)


# --- the strikes membership gate in load_iv / load_chain -------------------------


class TestMembershipGate:
    def test_etf_membership_goes_through_the_manifest(self, tmp_path: Path) -> None:
        # P0.4: the legacy ETF short-circuit is retired — SPY resolves
        # membership via the coverage manifest exactly like a single name.
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["SPY"])})
        out = load_iv(
            "SPY",
            "strikes",
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            out_uri=f"file://{tmp_path}",
            cache_dir=None,
            client_factory=lambda: fake,
        )
        assert out.empty  # no partitions written under file:// root — no raise
        assert fake.calls == 1  # membership consulted the manifest

    def test_etf_absent_from_manifest_raises_non_chain(self, tmp_path: Path) -> None:
        # No roster privilege: an ETF missing from the manifest is non-chain.
        fake = _FakeS3({UNIVERSE_MANIFEST_KEY: _manifest_bytes(["AAPL"])})
        with pytest.raises(NonChainTickerError, match="no strikes partitions exist"):
            load_iv(
                "SPY",
                "strikes",
                start=date(2024, 1, 1),
                end=date(2024, 1, 31),
                out_uri=f"file://{tmp_path}",
                cache_dir=None,
                client_factory=lambda: fake,
            )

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

    def test_manifest_failure_raises_loud_from_load_iv(self, tmp_path: Path) -> None:
        # P0.4: an unreadable manifest surfaces as StrikesUniverseManifestError
        # from the read path — never a silent degradation to a roster gate.
        fake = _FakeS3({})
        with pytest.raises(StrikesUniverseManifestError, match="manifest read failed"):
            load_iv(
                "AAPL",
                "strikes",
                start=date(2024, 1, 1),
                end=date(2024, 1, 31),
                out_uri=orats_lake.LAKE_OUT,
                cache_dir=tmp_path,
                client_factory=lambda: fake,
            )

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
