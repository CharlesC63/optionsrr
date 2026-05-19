"""Tests for src/optionsr/data/historical/orats_darkpool_proxy.py.

No live API calls.  Uses synthetic strike-level volume data.

Covers:
  - _compute_block_flow: warm-up NaN rows for dates before requested_start.
  - _compute_block_flow: 5x-avg volume gate.
  - _compute_block_flow: OI-change gate (oi_change_threshold).
  - _compute_block_flow: call/put score split.
  - fetch_orats_darkpool_proxy: end-to-end with mocked httpx transport and
    local file:// cache.
  - Parquet schema/dtypes round-trip.

Synthetic fixture scenario (fixture file orats_darkpool_proxy.json):
  10 trade dates for SPY strike 380 C (calls only):
    volumes = [100, 110, 105, 95, 100, 800, 90, 95, 100, 105]
    dates   = 2023-01-02 .. 2023-01-06, then 2023-01-09 .. 2023-01-13
    oi      = [5000,5010,5020,5015,5010, 5200,5190,5185,5180,5175]

  When requested_start = 2023-01-09, the first 5 dates (01-02..01-06) are
  warm-up.  The first non-warm-up date is 2023-01-09 (date_idx=5):
    avg_vol = mean([100, 110, 105, 95, 100]) = 102.0
    5x gate: 800 > 5 * 102 = 510  →  True
    oi_change = |5200 - 5010| = 190 > 100  →  True (default threshold)
    volume_excess = 800 - 102 = 698.0
    block_call_score = 698.0, block_flow_score = 698.0, n_unusual_strikes = 1

  On 2023-01-10 (date_idx=6):
    prev 5 dates = [01-03..01-06, 01-09], volumes = [110, 105, 95, 100, 800]
    avg_vol = 242.0
    5x gate: 90 > 5 * 242 = 1210  →  False  →  not unusual
    block_flow_score = 0.0, n_unusual_strikes = 0
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
import pandas as pd
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _make_httpx_response(payload: dict, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        content=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
        request=httpx.Request("GET", "https://api.orats.io/datav2/hist/strikes"),
    )


def _make_synthetic_rows(
    dates: list[str],
    volumes: list[int],
    ois: list[int],
    *,
    ticker: str = "SPY",
    strike: float = 380.0,
    call_put: str = "C",
) -> list[dict]:
    """Build a minimal /hist/strikes row list from parallel lists."""
    assert len(dates) == len(volumes) == len(ois)
    return [
        {
            "ticker": ticker,
            "tradeDate": d,
            "strike": strike,
            "callPut": call_put,
            "volume": v,
            "oi": oi,
        }
        for d, v, oi in zip(dates, volumes, ois, strict=False)
    ]


# ---------------------------------------------------------------------------
# Unit: warm-up window and 5x gate
# ---------------------------------------------------------------------------


class TestComputeBlockFlow:
    def test_warmup_rows_are_nan(self):
        """Dates before requested_start have NaN scores."""
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        dates = ["2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06", "2023-01-09"]
        volumes = [100, 110, 105, 95, 100, 800]
        ois = [5000, 5010, 5020, 5015, 5010, 5200]
        rows = _make_synthetic_rows(dates, volumes, ois)

        requested_start = date(2023, 1, 9)
        df = _compute_block_flow(rows, "SPY", requested_start=requested_start)

        warmup_rows = df[df["trade_date"] < "2023-01-09"]
        for _, row in warmup_rows.iterrows():
            assert pd.isna(
                row["block_flow_score"]
            ), f"Expected NaN for warm-up date {row['trade_date']}"
            assert pd.isna(
                row["block_call_score"]
            ), f"Expected NaN for warm-up date {row['trade_date']}"
            assert pd.isna(
                row["block_put_score"]
            ), f"Expected NaN for warm-up date {row['trade_date']}"
            assert pd.isna(
                row["n_unusual_strikes"]
            ), f"Expected NaN for warm-up date {row['trade_date']}"

    def test_unusual_strike_detected_on_day6(self):
        """2023-01-09 (day after 5 warm-up bars) passes both gates."""
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        dates = ["2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06", "2023-01-09"]
        volumes = [100, 110, 105, 95, 100, 800]
        ois = [5000, 5010, 5020, 5015, 5010, 5200]
        rows = _make_synthetic_rows(dates, volumes, ois)

        requested_start = date(2023, 1, 9)
        df = _compute_block_flow(
            rows, "SPY", requested_start=requested_start, oi_change_threshold=100
        )

        row_09 = df[df["trade_date"] == "2023-01-09"].iloc[0]

        # avg_vol = mean([100,110,105,95,100]) = 102.0
        # 800 > 5*102 = 510 → True
        # oi_change = |5200 - 5010| = 190 > 100 → True
        # volume_excess = 800 - 102 = 698.0
        avg_vol = (100 + 110 + 105 + 95 + 100) / 5  # = 102.0
        expected_excess = 800.0 - avg_vol

        assert row_09["block_call_score"] == pytest.approx(expected_excess, rel=1e-6)
        assert row_09["block_flow_score"] == pytest.approx(expected_excess, rel=1e-6)
        assert row_09["block_put_score"] == pytest.approx(0.0)
        assert row_09["n_unusual_strikes"] == 1

    def test_volume_gate_blocks_normal_day(self):
        """On 2023-01-10 the prior avg is inflated by the spike — 5x gate fails."""
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        dates = [
            "2023-01-02",
            "2023-01-03",
            "2023-01-04",
            "2023-01-05",
            "2023-01-06",
            "2023-01-09",
            "2023-01-10",
        ]
        volumes = [100, 110, 105, 95, 100, 800, 90]
        ois = [5000, 5010, 5020, 5015, 5010, 5200, 5190]
        rows = _make_synthetic_rows(dates, volumes, ois)

        requested_start = date(2023, 1, 9)
        df = _compute_block_flow(
            rows, "SPY", requested_start=requested_start, oi_change_threshold=100
        )

        row_10 = df[df["trade_date"] == "2023-01-10"].iloc[0]

        # avg_vol = mean([110,105,95,100,800]) = 242.0
        # 90 > 5*242 = 1210 → False  →  not unusual
        assert row_10["block_flow_score"] == pytest.approx(0.0)
        assert row_10["n_unusual_strikes"] == 0

    def test_oi_change_gate(self):
        """Strike passes 5x volume gate but fails OI-change gate."""
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        # Spike in volume but OI barely changes (only 5 contracts)
        dates = ["2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06", "2023-01-09"]
        volumes = [100, 110, 105, 95, 100, 800]
        ois = [5000, 5010, 5020, 5015, 5010, 5015]  # OI change = |5015 - 5010| = 5
        rows = _make_synthetic_rows(dates, volumes, ois)

        requested_start = date(2023, 1, 9)
        df = _compute_block_flow(
            rows, "SPY", requested_start=requested_start, oi_change_threshold=100
        )

        row_09 = df[df["trade_date"] == "2023-01-09"].iloc[0]
        # OI change = 5 < threshold 100 → strike NOT unusual
        assert row_09["block_flow_score"] == pytest.approx(0.0)
        assert row_09["n_unusual_strikes"] == 0

    def test_oi_change_threshold_zero_disables_gate(self):
        """Setting threshold=0 disables the OI-change gate — only 5x volume gate."""
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        dates = ["2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06", "2023-01-09"]
        volumes = [100, 110, 105, 95, 100, 800]
        ois = [5000, 5010, 5020, 5015, 5010, 5015]  # OI change = 5
        rows = _make_synthetic_rows(dates, volumes, ois)

        requested_start = date(2023, 1, 9)
        df = _compute_block_flow(
            rows, "SPY", requested_start=requested_start, oi_change_threshold=0
        )

        row_09 = df[df["trade_date"] == "2023-01-09"].iloc[0]
        # threshold=0 → any OI change > 0 qualifies; 5 > 0 → unusual
        assert row_09["n_unusual_strikes"] == 1
        assert row_09["block_flow_score"] > 0

    def test_call_put_score_split(self):
        """Call and put excess are tracked separately."""
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        # One unusual call + one unusual put on the same date
        dates_warmup = ["2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06"]
        call_rows = _make_synthetic_rows(
            [*dates_warmup, "2023-01-09"],
            [100, 100, 100, 100, 100, 800],
            [5000, 5010, 5020, 5015, 5010, 5200],
            call_put="C",
        )
        put_rows = _make_synthetic_rows(
            [*dates_warmup, "2023-01-09"],
            [200, 200, 200, 200, 200, 2000],
            [3000, 3010, 3020, 3015, 3010, 3400],
            call_put="P",
        )
        rows = call_rows + put_rows

        requested_start = date(2023, 1, 9)
        df = _compute_block_flow(
            rows, "SPY", requested_start=requested_start, oi_change_threshold=100
        )

        row_09 = df[df["trade_date"] == "2023-01-09"].iloc[0]

        # Both calls and puts should contribute
        assert row_09["block_call_score"] > 0
        assert row_09["block_put_score"] > 0
        assert row_09["block_flow_score"] == pytest.approx(
            row_09["block_call_score"] + row_09["block_put_score"]
        )
        assert row_09["n_unusual_strikes"] == 2

    def test_empty_rows_returns_empty_df(self):
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        df = _compute_block_flow([], "SPY", requested_start=date(2023, 1, 9))
        assert len(df) == 0
        assert set(df.columns) == {
            "trade_date",
            "ticker",
            "block_flow_score",
            "block_call_score",
            "block_put_score",
            "n_unusual_strikes",
        }

    def test_schema_dtypes(self):
        from optionsr.data.historical.orats_darkpool_proxy import _compute_block_flow

        fixture = _load_fixture("orats_darkpool_proxy.json")
        # Strip _meta key
        rows = fixture["data"]

        df = _compute_block_flow(rows, "SPY", requested_start=date(2023, 1, 9))

        assert df["block_flow_score"].dtype == "float64"
        assert df["block_call_score"].dtype == "float64"
        assert df["block_put_score"].dtype == "float64"
        assert str(df["n_unusual_strikes"].dtype) in (
            "Int64",
            "object",
            "int64",
        ), f"Unexpected dtype for n_unusual_strikes: {df['n_unusual_strikes'].dtype}"


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP + local cache
# ---------------------------------------------------------------------------


class TestFetchOratsDarkpoolLocal:
    def _make_payload(self) -> dict:
        fixture = _load_fixture("orats_darkpool_proxy.json")
        return {"data": fixture["data"]}

    def test_full_fetch_and_cache(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_darkpool_proxy import fetch_orats_darkpool_proxy

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        payload = self._make_payload()
        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(payload)

        out_uri = f"file://{tmp_path}"
        with patch("httpx.Client.get", mock_get):
            df1 = fetch_orats_darkpool_proxy(
                "SPY",
                date(2023, 1, 9),
                date(2023, 1, 13),
                out_uri=out_uri,
                token="test-token",
            )

        assert len(df1) > 0
        assert "block_flow_score" in df1.columns
        assert call_count >= 1

        call_count_before = call_count
        df2 = fetch_orats_darkpool_proxy(
            "SPY",
            date(2023, 1, 9),
            date(2023, 1, 13),
            out_uri=out_uri,
            token="test-token",
        )
        assert call_count == call_count_before  # cache hit
        assert len(df2) == len(df1)

    def test_parquet_schema_round_trip(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_darkpool_proxy import fetch_orats_darkpool_proxy

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        payload = self._make_payload()

        def mock_get(self, url, **kwargs):
            return _make_httpx_response(payload)

        out_uri = f"file://{tmp_path}"
        with patch("httpx.Client.get", mock_get):
            fetch_orats_darkpool_proxy(
                "SPY",
                date(2023, 1, 9),
                date(2023, 1, 13),
                out_uri=out_uri,
                token="test-token",
            )

        parquet_path = (
            tmp_path / "historical" / "SPY" / "orats_darkpool_proxy_2023-01-09_2023-01-13.parquet"
        )
        assert parquet_path.exists()
        df2 = pd.read_parquet(parquet_path)

        for col in ("block_flow_score", "block_call_score", "block_put_score"):
            assert df2[col].dtype == "float64", f"{col} dtype wrong after round-trip"

    def test_force_refresh(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_darkpool_proxy import fetch_orats_darkpool_proxy

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        payload = self._make_payload()
        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(payload)

        out_uri = f"file://{tmp_path}"
        with patch("httpx.Client.get", mock_get):
            fetch_orats_darkpool_proxy(
                "SPY",
                date(2023, 1, 9),
                date(2023, 1, 13),
                out_uri=out_uri,
                token="test-token",
            )
            count_after_first = call_count

            fetch_orats_darkpool_proxy(
                "SPY",
                date(2023, 1, 9),
                date(2023, 1, 13),
                out_uri=out_uri,
                token="test-token",
                force_refresh=True,
            )
            assert call_count > count_after_first
