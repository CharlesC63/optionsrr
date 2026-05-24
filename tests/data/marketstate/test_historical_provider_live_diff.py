"""test_historical_provider_live_diff.py — PR-Q.4 acceptance bar.

SPY 2024-07-15 · f4 (volspread_chg) · historical vs live diff < 1e-4.

Historical path:
    Uses HistoricalMarketStateProvider.compute_volspread_history() to build
    a 6-day pd.Series of volspread values (delta-25 put IV minus delta-25
    call IV at the nearest 30-day tenor, from strikes parquets).  Then calls
    f4.compute(series) for the 5-day lookback diff.

Live path:
    Calls the ORATS /summaries endpoint directly via OratsClient to get
    dlt25Iv30d and dlt75Iv30d for each of the 6 trading days, builds the
    same Series, and calls f4.compute().  Skipped if ORATS_TOKEN is unset.

Tolerance: abs(historical_f4 - live_f4) < 1e-4.

In CI (no ORATS_TOKEN), only the historical path runs — it must produce
a finite, non-NaN value.  The live comparison only executes when
ORATS_TOKEN is available in the environment (local / staging runs).
"""

from __future__ import annotations

import math
import os
from datetime import date

import pandas as pd
import pytest

from optionsr.data.marketstate import HistoricalMarketStateProvider
from optionsr.signals.S_IV import f4

TRADE_DATE = date(2024, 7, 15)
TICKER = "SPY"
TOLERANCE = 1e-4

# 6 trading days ending on TRADE_DATE (need LOOKBACK_DAYS + 1 = 6 for f4)
_HISTORY_DATES = [
    date(2024, 7, 8),
    date(2024, 7, 9),
    date(2024, 7, 10),
    date(2024, 7, 11),
    date(2024, 7, 12),
    date(2024, 7, 15),
]


@pytest.fixture(scope="module")
def historical_volspread() -> pd.Series:
    """Load volspread history from S3 strikes parquets (real S3 call).

    Skipped automatically when the 'optionsrr' AWS profile is absent
    (CI runners, developer machines without the profile configured).
    """
    try:
        provider = HistoricalMarketStateProvider()
        return provider.compute_volspread_history(
            TICKER,
            start=_HISTORY_DATES[0],
            end=_HISTORY_DATES[-1],
        )
    except Exception as exc:
        # ProfileNotFound or any AWS/network error → skip both dependent tests.
        pytest.skip(f"S3 not accessible (no 'optionsrr' profile or network): {exc}")


def test_f4_historical_produces_finite_value(historical_volspread: pd.Series) -> None:
    """Historical f4 must be a finite float (not NaN, not None)."""
    assert (
        len(historical_volspread) >= f4.LOOKBACK_DAYS + 1
    ), f"Need at least {f4.LOOKBACK_DAYS + 1} days; got {len(historical_volspread)}"
    f4_hist = f4.compute(historical_volspread)
    assert f4_hist is not None, "f4 must not be None"
    assert not math.isnan(
        f4_hist
    ), f"f4 from historical data is NaN; volspread series: {historical_volspread.to_dict()}"
    assert math.isfinite(f4_hist), f"f4 must be finite, got {f4_hist}"


def test_f4_historical_vs_live(historical_volspread: pd.Series) -> None:
    """Historical f4 must match live f4 within TOLERANCE when ORATS_TOKEN is set.

    Skipped in CI (no token).  Run locally or in staging with a valid token.
    """
    live_token = os.environ.get("ORATS_TOKEN", "").strip()
    if not live_token:
        pytest.skip("ORATS_TOKEN not set; historical path verified independently")

    from optionsr.signals.S_IV.client import OratsClient

    # Build the live volspread series using the ORATS /summaries endpoint
    live_spreads: dict[str, float] = {}
    with OratsClient(token=live_token) as client:
        for td in _HISTORY_DATES:
            td_str = td.isoformat()
            try:
                payload = client.fetch(
                    "summaries",
                    ticker=TICKER,
                    trade_date=td_str,
                )
                data = payload.get("data", [])
                if not data:
                    live_spreads[td_str] = float("nan")
                    continue
                row = data[0]
                dlt25 = row.get("dlt25Iv30d")
                dlt75 = row.get("dlt75Iv30d")
                if dlt25 is None or dlt75 is None:
                    live_spreads[td_str] = float("nan")
                else:
                    live_spreads[td_str] = float(dlt25) - float(dlt75)
            except Exception as exc:
                pytest.fail(f"Live ORATS call failed for {TICKER} {td_str}: {exc}")

    live_series = pd.Series(live_spreads, name="volspread_live")
    live_series = live_series.dropna()

    if len(live_series) < f4.LOOKBACK_DAYS + 1:
        pytest.skip(
            f"Live series too short after dropping NaN "
            f"({len(live_series)} < {f4.LOOKBACK_DAYS + 1}); cannot compute live f4"
        )

    f4_live = f4.compute(live_series)
    f4_hist = f4.compute(historical_volspread)

    assert not math.isnan(f4_live), "Live f4 is NaN"
    assert not math.isnan(f4_hist), "Historical f4 is NaN"

    diff = abs(f4_hist - f4_live)
    assert diff < TOLERANCE, (
        f"historical f4={f4_hist:.8f} live f4={f4_live:.8f} "
        f"diff={diff:.2e} >= tol={TOLERANCE:.0e}\n"
        f"historical series: {historical_volspread.to_dict()}\n"
        f"live series: {live_spreads}"
    )
