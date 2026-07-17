"""R-8 delisting-mid-hold convention — sim-level regression pins.

The delisting shape: the chain exists at entry, but the underlying print
series ends BEFORE the sim's exit date (the name delisted / merged / was
acquired mid-hold). Pinned convention: the event is EXCLUDED from the PnL
sample as a structured fail-loud skip — never terminal-return modeled, never
carried at a stale mark. These tests pin the per-sim skip reasons the campaign
runner's ``sim_skips`` ledger keys on:

- iron condor            -> ``missing_underlying_close``
- debit vertical         -> ``missing_expiry_underlying``
- PR-SIM-01 shared sims  -> ``missing_settlement_underlying``
"""

from __future__ import annotations

import datetime as dt

import pandas as pd

from optionsr.sleeves._common.sim_helpers import CostModel
from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl
from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl

# Last date with an underlying print — the delisting boundary. The 2023-02-01
# entry picks a ~30 DTE expiry (2023-03-03), landing PAST the end of data; the
# 2023-01-05 entry expires 2023-02-04, safely before it (the control event).
_DELIST_DATE = dt.date(2023, 2, 19)

_TRIGGERS = pd.DataFrame(
    {
        "ticker": ["SPY", "SPY"],
        "trade_date": [dt.date(2023, 1, 5), dt.date(2023, 2, 1)],
    }
)


def _chain_loader(_ticker: str, on_date: dt.date) -> pd.DataFrame | None:
    """Chain exists through the delist date; expiry = on_date + 30d, dte = 30."""
    if on_date > _DELIST_DATE:
        return None
    expiry = on_date + dt.timedelta(days=30)
    rows = [
        # strike, call delta, cBid, cAsk, pBid, pAsk
        (80.0, 0.84, 20.0, 21.0, 0.50, 0.60),
        (90.0, 0.70, 12.0, 12.5, 1.50, 1.60),
        (100.0, 0.50, 5.0, 5.4, 4.00, 4.40),
        (110.0, 0.30, 1.40, 1.50, 10.0, 10.5),
        (120.0, 0.16, 0.40, 0.50, 19.0, 19.5),
    ]
    return pd.DataFrame(
        {
            "strike": [r[0] for r in rows],
            "delta": [r[1] for r in rows],
            "callBidPrice": [r[2] for r in rows],
            "callAskPrice": [r[3] for r in rows],
            "putBidPrice": [r[4] for r in rows],
            "putAskPrice": [r[5] for r in rows],
            "expirDate": [expiry] * len(rows),
            "dte": [30] * len(rows),
            "callOpenInterest": [100.0] * len(rows),
            "callVolume": [100.0] * len(rows),
            "putOpenInterest": [100.0] * len(rows),
            "putVolume": [100.0] * len(rows),
        }
    )


def _underlying_loader(_ticker: str, on_date: dt.date) -> float | None:
    """Bars end at the delist date — the delisting-mid-hold shape."""
    return 100.0 if on_date <= _DELIST_DATE else None


def test_iron_condor_delisted_mid_hold_is_structured_skip_not_a_mark() -> None:
    pnl, skips = simulate_iron_condor_pnl(
        _TRIGGERS,
        orats_chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
    )
    # The surviving event is priced; the delisted-mid-hold one is EXCLUDED —
    # not settled at a stale/last-available mark, not silently dropped.
    assert len(pnl) == 1
    assert pnl["trade_date"].iloc[0] == pd.Timestamp(dt.date(2023, 1, 5))
    assert len(skips) == 1
    assert skips["reason"].iloc[0] == "missing_underlying_close"
    assert skips["trade_date"].iloc[0] == pd.Timestamp(dt.date(2023, 2, 1))


def test_debit_vertical_delisted_mid_hold_is_structured_skip() -> None:
    pnl, skips = simulate_debit_vertical_pnl(
        _TRIGGERS,
        chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        cost_model=CostModel.from_yaml(),
        target_dte_low=25,
        target_dte_high=45,
        target_dte=30,
    )
    assert len(pnl) == 1
    assert len(skips) == 1
    assert skips["reason"].iloc[0] == "missing_expiry_underlying"


def test_shared_helper_sims_delisted_mid_hold_is_structured_skip() -> None:
    # long_call exercises settle_underlying_close — the single settlement seam
    # every PR-SIM-01 sim (long put / verticals) routes through.
    pnl, skips = simulate_long_call_pnl(
        _TRIGGERS,
        chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        cost_model=CostModel.from_yaml(),
    )
    assert len(pnl) == 1
    assert len(skips) == 1
    assert skips["reason"].iloc[0] == "missing_settlement_underlying"
