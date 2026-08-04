"""The shared R5 per-leg liquidity gate across ALL SEVEN structure sims.

BACKTEST_WFV_AUDIT_2026-08-04 G3: ``_r5_leg_liquidity_gate`` was hoisted from
``iron_condor_sim.py`` into ``sleeves/_common/sim_helpers.r5_leg_liquidity_gate``
as a shared fail-closed primitive, called by every sim's leg-selection path with
the condor's code-default values carried VERBATIM (min_leg_oi=1,
min_leg_volume=1, max_leg_rel_spread=0.60 — code defaults, NOT operator config).

Pinned here, per sim:
- a liquid chain still prices (no new skips on liquid fixtures);
- a zero-volume traded leg now emits the ``leg_liquidity`` structured skip
  (fixture built to trip the gate — the newly-gated behaviour);
- a chain without per-leg liquidity columns skips ``liquidity_columns_missing``
  (fail-closed — a name is never filled at fantasy prices);
- an explicit relaxation (``min_leg_volume=0``) prices again (the parameters
  remain caller-tunable exactly as on the condor);
- the condor's wrapper delegates to the shared primitive with its own
  ``IronCondorSimSkip`` class (byte-identical taxonomy; the condor's full
  behaviour pins live in test_iron_condor_r5.py / test_iron_condor_costs.py).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

import pandas as pd
import pytest

from optionsr.sleeves._common.sim_helpers import CostModel, OptionSimSkip, r5_leg_liquidity_gate
from optionsr.sleeves.A.call_credit_vertical_sim import simulate_call_credit_vertical_pnl
from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
from optionsr.sleeves.A.iron_condor_sim import IronCondorSimSkip, simulate_iron_condor_pnl
from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl
from optionsr.sleeves.A.long_put_sim import simulate_long_put_pnl
from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl
from optionsr.sleeves.A.put_debit_vertical_sim import simulate_put_debit_vertical_pnl

TRADE_DATE = dt.date(2024, 1, 2)
EXPIRY_STR = "2024-02-12"  # 41 calendar days -> inside every sim's default band?


def _chain(dte: int) -> pd.DataFrame:
    """Five-strike call+put chain at one expiry with liquid R5 columns.

    Call deltas 0.85/0.70/0.50/0.30/0.15 at K 90/95/100/105/110 — the same
    ladder the smoke tests use, so every sim's default delta targets resolve to
    known strikes (see the leg map in _TRIP_STRIKE below).
    """
    return pd.DataFrame(
        {
            "strike": [90, 95, 100, 105, 110],
            "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
            "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
            "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
            "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
            "putAskPrice": [0.12, 0.34, 1.00, 2.20, 4.40],
            "expirDate": [EXPIRY_STR] * 5,
            "dte": [dte] * 5,
            "callOpenInterest": [500.0] * 5,
            "callVolume": [40.0] * 5,
            "putOpenInterest": [600.0] * 5,
            "putVolume": [50.0] * 5,
        }
    )


def _triggers() -> pd.DataFrame:
    return pd.DataFrame({"ticker": ["SPY"], "trade_date": [TRADE_DATE]})


def _run(fn: Callable[..., object], chain: pd.DataFrame, *, is_condor: bool, **kw: object):
    loader = lambda _t, _d: chain  # noqa: E731 - tiny fixture loader
    if is_condor:
        return fn(
            _triggers(),
            orats_chain_loader=loader,
            underlying_loader=lambda _t, _d: 100.0,
            cost_model=CostModel.from_yaml(),
            **kw,
        )
    return fn(
        _triggers(),
        chain_loader=loader,
        underlying_loader=lambda _t, _d: 100.0,
        cost_model=CostModel.from_yaml(),
        **kw,
    )


# (name, simulate_fn, default dte to land in the sim's expiry band, is_condor,
#  (trip_col, trip_strike) — the volume column + strike of an ACTUAL traded leg)
_SIMS = [
    ("long_call", simulate_long_call_pnl, 41, False, ("callVolume", 105)),
    ("long_put", simulate_long_put_pnl, 41, False, ("putVolume", 95)),
    # debit vertical (frozen band 18-28): long call Δ0.50 -> K100, short Δ0.30 -> K105
    ("debit_vertical", simulate_debit_vertical_pnl, 21, False, ("callVolume", 100)),
    # bear put: long |pΔ|0.30 -> K95, short |pΔ|0.15 -> K90
    ("put_debit_vertical", simulate_put_debit_vertical_pnl, 41, False, ("putVolume", 90)),
    # bear call: short Δ0.30 -> K105, long Δ0.15 -> K110
    ("call_credit_vertical", simulate_call_credit_vertical_pnl, 41, False, ("callVolume", 110)),
    # bull put: short |pΔ|0.30 -> K95, long |pΔ|0.15 -> K90
    ("put_credit_vertical", simulate_put_credit_vertical_pnl, 41, False, ("putVolume", 95)),
    # condor: short put K95 / long put K90 / short call K105 / long call K110
    ("iron_condor", simulate_iron_condor_pnl, 31, True, ("putVolume", 90)),
]


@pytest.mark.parametrize(("name", "fn", "dte", "is_condor", "_trip"), _SIMS)
def test_liquid_chain_prices_with_no_skips(name, fn, dte, is_condor, _trip) -> None:
    pnl, skips = _run(fn, _chain(dte), is_condor=is_condor)
    assert len(pnl) == 1 and len(skips) == 0


@pytest.mark.parametrize(("name", "fn", "dte", "is_condor", "trip"), _SIMS)
def test_zero_volume_traded_leg_emits_leg_liquidity_skip(name, fn, dte, is_condor, trip) -> None:
    col, strike = trip
    chain = _chain(dte)
    chain.loc[chain["strike"] == strike, col] = 0.0
    pnl, skips = _run(fn, chain, is_condor=is_condor)
    assert len(pnl) == 0, f"{name}: fantasy fill on an illiquid leg"
    assert list(skips["reason"]) == ["leg_liquidity"]
    assert "vol=0.0" in skips.iloc[0]["detail"]


@pytest.mark.parametrize(("name", "fn", "dte", "is_condor", "_trip"), _SIMS)
def test_missing_liquidity_columns_fail_closed(name, fn, dte, is_condor, _trip) -> None:
    chain = _chain(dte).drop(
        columns=["callOpenInterest", "callVolume", "putOpenInterest", "putVolume"]
    )
    pnl, skips = _run(fn, chain, is_condor=is_condor)
    assert len(pnl) == 0
    assert list(skips["reason"]) == ["liquidity_columns_missing"]
    assert "fail-closed" in skips.iloc[0]["detail"]


@pytest.mark.parametrize(("name", "fn", "dte", "is_condor", "trip"), _SIMS)
def test_explicit_relaxation_prices_again(name, fn, dte, is_condor, trip) -> None:
    col, strike = trip
    chain = _chain(dte)
    chain.loc[chain["strike"] == strike, col] = 0.0
    pnl, skips = _run(fn, chain, is_condor=is_condor, min_leg_volume=0)
    assert len(pnl) == 1 and len(skips) == 0


@pytest.mark.parametrize(("name", "fn", "dte", "is_condor", "trip"), _SIMS)
def test_wide_relative_spread_leg_is_excluded(name, fn, dte, is_condor, trip) -> None:
    _col, strike = trip
    side = "put" if _col.startswith("put") else "call"
    chain = _chain(dte)
    # quote the traded leg 0.05/0.55: rel spread = 0.5/0.3 >> the 0.60 cap.
    chain.loc[chain["strike"] == strike, [f"{side}BidPrice", f"{side}AskPrice"]] = [0.05, 0.55]
    pnl, skips = _run(fn, chain, is_condor=is_condor)
    assert len(pnl) == 0
    assert list(skips["reason"]) == ["leg_liquidity"]
    assert "rel_spread" in skips.iloc[0]["detail"]


def test_condor_wrapper_delegates_to_shared_primitive_with_own_skip_class() -> None:
    # The condor's local name survives (byte-identical call sites) and raises
    # ITS OWN skip class through the shared implementation.
    from optionsr.sleeves.A.iron_condor_sim import _r5_leg_liquidity_gate

    leg = pd.Series(
        {
            "putOpenInterest": 0.0,
            "putVolume": 10.0,
            "putBidPrice": 1.0,
            "putAskPrice": 1.1,
        }
    )
    with pytest.raises(IronCondorSimSkip) as exc:
        _r5_leg_liquidity_gate(
            [(leg, "short_put", "put")],
            min_leg_oi=1,
            min_leg_volume=1,
            max_leg_rel_spread=0.60,
        )
    assert exc.value.reason == "leg_liquidity"
    assert exc.value.detail == "short_put: oi=0.0 vol=10.0 (need oi>=1, vol>=1)"


def test_shared_primitive_default_values_carried_verbatim() -> None:
    # The audit's §2 correction: the R5 values are CODE DEFAULTS carried
    # verbatim from iron_condor_sim.py (1 / 1 / 0.60), not operator config.
    import inspect

    params = inspect.signature(r5_leg_liquidity_gate).parameters
    assert params["min_leg_oi"].default == 1
    assert params["min_leg_volume"].default == 1
    assert params["max_leg_rel_spread"].default == 0.60
    for fn, _is_condor in [
        (simulate_iron_condor_pnl, True),
        (simulate_debit_vertical_pnl, False),
        (simulate_long_call_pnl, False),
        (simulate_long_put_pnl, False),
        (simulate_put_debit_vertical_pnl, False),
        (simulate_call_credit_vertical_pnl, False),
        (simulate_put_credit_vertical_pnl, False),
    ]:
        sim_params = inspect.signature(fn).parameters
        assert sim_params["min_leg_oi"].default == 1, fn
        assert sim_params["min_leg_volume"].default == 1, fn
        assert sim_params["max_leg_rel_spread"].default == 0.60, fn


def test_shared_primitive_raises_optionsimskip_by_default() -> None:
    leg = pd.Series({"callOpenInterest": 5.0, "callVolume": 5.0})
    with pytest.raises(OptionSimSkip) as exc:
        r5_leg_liquidity_gate([(leg, "long_call", "call")])  # bid missing -> nan
    assert exc.value.reason == "leg_liquidity"
    assert "bid=nan" in exc.value.detail
