"""True Momentum TOS golden-vector regression (UW feed fixtures).

Pins the weekly-cadence True-Momentum fix against thinkorswim screen readouts
(daily, 2026-06-02 close). The fixtures
``tests/indicators/tos/fixtures/{nvda,intc}_daily_close_uw.csv`` are Unusual
Whales daily closes (split-adjusted, the recent ~2-year window of the 5Y feed —
long past the weekly EMA's ~21-week memory, so the value at 2026-06-02 is
converged to <0.05 TM units regardless of the seed).

TOLERANCE (documented): TOS computed these on Schwab's feed; our fixtures are the
UW feed, and ``tm`` is a *live-edge* value that also depends on the exact
developing-bar state of the in-progress week. So we use the handoff's stated
live-edge feed/timing tolerance — ``tm_signal`` (the smoother EMA) ±0.6, ``tm``
±4. This is a cadence-regression guard, not a bit-exact reproduction.

If this test fails, the True-Momentum EMA cadence has regressed back to stepping
per daily bar instead of per completed ISO week (the bug this fix removed).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from optionsr.indicators.tos.true_momentum import TrueMomentum
from optionsr.indicators.tos.true_momentum_score import TrueMomentumScore

_FIX = Path(__file__).parent / "fixtures"
_AS_OF = pd.Timestamp("2026-06-02")

# ticker -> (golden_tm, golden_tm_signal) from the TOS daily screen, 2026-06-02.
_GOLDEN = {
    "nvda": (61.5808, 58.5372),
    "intc": (72.7191, 72.4748),
}
_TM_TOL = 4.0
_SIG_TOL = 0.6


def _load_ohlcv(ticker: str) -> pd.DataFrame:
    df = pd.read_csv(_FIX / f"{ticker}_daily_close_uw.csv", parse_dates=["date"])
    c = df.set_index("date")["close"].astype(float).sort_index()
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0}, index=c.index)


@pytest.mark.parametrize("ticker", sorted(_GOLDEN))
def test_true_momentum_matches_tos_golden(ticker: str) -> None:
    g_tm, g_sig = _GOLDEN[ticker]
    res = TrueMomentum().compute(_load_ohlcv(ticker))
    tm = float(res.metadata["tm"].loc[_AS_OF])
    sig = float(res.metadata["tm_signal"].loc[_AS_OF])
    assert tm == pytest.approx(g_tm, abs=_TM_TOL), f"{ticker} tm {tm} vs golden {g_tm}"
    assert sig == pytest.approx(g_sig, abs=_SIG_TOL), f"{ticker} tm_signal {sig} vs golden {g_sig}"


@pytest.mark.parametrize("ticker", sorted(_GOLDEN))
def test_score_tm_component_uses_same_cadence(ticker: str) -> None:
    # TrueMomentumScore's TM component must share the weekly cadence — its
    # tm_true_momentum at the as-of date equals the standalone TrueMomentum tm.
    df = _load_ohlcv(ticker)
    standalone = float(TrueMomentum().compute(df).metadata["tm"].loc[_AS_OF])
    scored = float(TrueMomentumScore().compute(df).metadata["tm_true_momentum"].loc[_AS_OF])
    assert scored == pytest.approx(standalone, abs=1e-9)
