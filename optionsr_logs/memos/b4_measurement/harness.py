"""B4 before/after measurement harness (SESSION-28, R1 stage B4).

Runs the seven Sleeve-A structure sims over IDENTICAL hand-built fixture
frames and dumps every priced row and every skip as JSON. Executed twice —
once with PYTHONPATH pointing at the pre-B4 tree (main @ e92ffdb; sims
byte-identical to the branch fork point 6b7f095) and once at the post-B4
tree (r1/b4-mid-fill-convention @ bb8a790) — so the per-event delta of the
mid-fill convention change is measured, not inferred.

POPULATION NOTE (the project's cardinal rule): every number this harness
produces describes HAND-BUILT FIXTURE FRAMES, chosen to exercise the
convention arithmetic and its edge cases. Nothing here estimates how often
each case occurs in the lake; lake-frequency effects surface only when the
ruled managed re-runs execute post-R1.

Imports only symbols that exist in BOTH trees (no B4-only imports).
"""

from __future__ import annotations

import datetime as dt
import json
import math
import sys

import pandas as pd

import optionsr
from optionsr.sleeves._common.sim_helpers import CostModel
from optionsr.sleeves.A.call_credit_vertical_sim import simulate_call_credit_vertical_pnl
from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl
from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl
from optionsr.sleeves.A.long_put_sim import simulate_long_put_pnl
from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl
from optionsr.sleeves.A.put_debit_vertical_sim import simulate_put_debit_vertical_pnl

TRADE_DATE = dt.date(2024, 1, 2)
EXPIRY_STR = "2024-02-12"  # dte 41, inside the frozen [25, 45] band
DV_EXIT_DATE = dt.date(2024, 1, 20)


def _chain(dte: int = 41) -> pd.DataFrame:
    """The smoke-test five-strike chain (tests/sleeves/A/test_new_sims_smoke.py),
    liquid everywhere so the R5 gate passes and pricing is what differs."""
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


def _dv_exit_chain(short_bid: float | None = 3.90) -> pd.DataFrame:
    """Exit-date chain for the debit vertical's mtm_chain path. K100 (long)
    7.00/7.30, K105 (short) short_bid/4.20; short_bid=None -> NaN (one-sided)."""
    return pd.DataFrame(
        {
            "strike": [100, 105],
            "delta": [0.75, 0.45],
            "callBidPrice": [7.00, float("nan") if short_bid is None else short_bid],
            "callAskPrice": [7.30, 4.20],
            "expirDate": [EXPIRY_STR] * 2,
            "dte": [23] * 2,
            "callOpenInterest": [500.0] * 2,
            "callVolume": [40.0] * 2,
            "putOpenInterest": [600.0] * 2,
            "putVolume": [50.0] * 2,
        }
    )


def _mut(frame: pd.DataFrame, edits: list[tuple[str, int, float]]) -> pd.DataFrame:
    df = frame.copy()
    for col, strike, val in edits:
        df.loc[df["strike"] == strike, col] = val
    return df


def _triggers(**extra: object) -> pd.DataFrame:
    base: dict[str, object] = {"ticker": ["SPY"], "trade_date": [TRADE_DATE]}
    for k, v in extra.items():
        base[k] = [v]
    return pd.DataFrame(base)


def _const_loader(frame: pd.DataFrame):
    return lambda _t, _d: frame


def _dated_loader(by_date: dict[dt.date, pd.DataFrame]):
    def _load(_t: str, d: dt.date) -> pd.DataFrame | None:
        return by_date.get(d)

    return _load


def _underlying(spot: float):
    return lambda _t, _d: spot


def _dated_underlying(by_date: dict[dt.date, float], default: float):
    return lambda _t, d: by_date.get(d, default)


COSTS = CostModel.from_yaml()

# (scenario_id, description, callable) -> (pnl_df, skips_df)
SCENARIOS: list[tuple[str, str, object]] = []


def scenario(sid: str, desc: str):
    def _wrap(fn):
        SCENARIOS.append((sid, desc, fn))
        return fn

    return _wrap


# --- standard economics: both conventions price ------------------------------

for _sid, _fn, _spot in [
    ("long_call_itm_S120", simulate_long_call_pnl, 120.0),
    ("long_call_otm_S100", simulate_long_call_pnl, 100.0),
    ("long_put_itm_S80", simulate_long_put_pnl, 80.0),
    ("long_put_otm_S100", simulate_long_put_pnl, 100.0),
    ("put_debit_vertical_maxgain_S80", simulate_put_debit_vertical_pnl, 80.0),
    ("put_debit_vertical_maxloss_S100", simulate_put_debit_vertical_pnl, 100.0),
    ("call_credit_vertical_otm_S100", simulate_call_credit_vertical_pnl, 100.0),
    ("call_credit_vertical_maxloss_S120", simulate_call_credit_vertical_pnl, 120.0),
    ("put_credit_vertical_maxgain_S100", simulate_put_credit_vertical_pnl, 100.0),
    ("put_credit_vertical_maxloss_S85", simulate_put_credit_vertical_pnl, 85.0),
]:

    def _run(fn=_fn, spot=_spot):
        return fn(
            _triggers(),
            chain_loader=_const_loader(_chain()),
            underlying_loader=_underlying(spot),
            cost_model=COSTS,
        )

    scenario(_sid, f"standard chain, settlement spot {_spot}")(_run)


for _spot, _tag in [(100.0, "inside_S100"), (85.0, "put_breach_S85"), (120.0, "call_breach_S120")]:

    def _run_ic(spot=_spot):
        return simulate_iron_condor_pnl(
            _triggers(),
            orats_chain_loader=_const_loader(_chain()),
            underlying_loader=_underlying(spot),
            cost_model=COSTS,
        )

    scenario(f"iron_condor_{_tag}", f"standard chain, settlement spot {_spot}")(_run_ic)


@scenario("debit_vertical_hold_itm_S110", "no exit_date -> intrinsic at expiry, S=110")
def _dv_hold_itm():
    return simulate_debit_vertical_pnl(
        _triggers(),
        chain_loader=_dated_loader({TRADE_DATE: _chain()}),
        underlying_loader=_underlying(110.0),
        cost_model=COSTS,
        target_dte_low=25,
        target_dte_high=45,
        target_dte=41,
    )


@scenario("debit_vertical_hold_otm_S95", "no exit_date -> intrinsic at expiry, S=95")
def _dv_hold_otm():
    return simulate_debit_vertical_pnl(
        _triggers(),
        chain_loader=_dated_loader({TRADE_DATE: _chain()}),
        underlying_loader=_underlying(95.0),
        cost_model=COSTS,
        target_dte_low=25,
        target_dte_high=45,
        target_dte=41,
    )


@scenario(
    "debit_vertical_exit_mtm",
    "exit_date 2024-01-20 with a two-sided exit chain -> the mtm_chain exit crossing",
)
def _dv_exit_mtm():
    return simulate_debit_vertical_pnl(
        _triggers(exit_date=DV_EXIT_DATE),
        chain_loader=_dated_loader({TRADE_DATE: _chain(), DV_EXIT_DATE: _dv_exit_chain()}),
        underlying_loader=_dated_underlying({DV_EXIT_DATE: 104.0}, 104.0),
        cost_model=COSTS,
        target_dte_low=25,
        target_dte_high=45,
        target_dte=41,
    )


# --- edge battery: the population/convention shifts --------------------------


@scenario(
    "EDGE_pcv_zero_ask_long_wing",
    "putAsk(90)=0.0 (zero-ask long leg; R5 passes: bid>0, rel_spread<0). "
    "Pre-B4 _require_quote allows 0 -> the long leg priced as FREE and the "
    "credit inflated; B4 skips missing_quote_side.",
)
def _pcv_zero_ask():
    return simulate_put_credit_vertical_pnl(
        _triggers(),
        chain_loader=_const_loader(_mut(_chain(), [("putAskPrice", 90, 0.0)])),
        underlying_loader=_underlying(100.0),
        cost_model=COSTS,
    )


@scenario(
    "EDGE_pcv_crossed_short_leg",
    "putBid(95)=0.40 > putAsk(95)=0.30 (crossed; R5 passes: rel_spread "
    "negative). Pre-B4 fills the sell at the crossed 0.40 bid; B4 skips "
    "crossed_quote.",
)
def _pcv_crossed():
    return simulate_put_credit_vertical_pnl(
        _triggers(),
        chain_loader=_const_loader(
            _mut(_chain(), [("putBidPrice", 95, 0.40), ("putAskPrice", 95, 0.30)])
        ),
        underlying_loader=_underlying(100.0),
        cost_model=COSTS,
    )


@scenario(
    "EDGE_ic_zero_ask_put_wing",
    "condor with putAsk(90)=0.0: pre-B4 validation allows v=0 -> the long put "
    "wing priced as FREE (credit inflated); B4 skips missing_quote_side.",
)
def _ic_zero_ask():
    return simulate_iron_condor_pnl(
        _triggers(),
        orats_chain_loader=_const_loader(_mut(_chain(), [("putAskPrice", 90, 0.0)])),
        underlying_loader=_underlying(100.0),
        cost_model=COSTS,
    )


@scenario(
    "EDGE_dv_exit_one_sided",
    "exit chain short leg callBid=NaN: pre-B4 the exit crossing read only "
    "long_bid/short_ask -> mtm_chain anyway; B4 requires both sides on both "
    "legs -> tolerant intrinsic fallback (settle_mode shifts).",
)
def _dv_exit_one_sided():
    return simulate_debit_vertical_pnl(
        _triggers(exit_date=DV_EXIT_DATE),
        chain_loader=_dated_loader(
            {TRADE_DATE: _chain(), DV_EXIT_DATE: _dv_exit_chain(short_bid=None)}
        ),
        underlying_loader=_dated_underlying({DV_EXIT_DATE: 104.0}, 104.0),
        cost_model=COSTS,
        target_dte_low=25,
        target_dte_high=45,
        target_dte=41,
    )


@scenario(
    "EDGE_lc_negative_ask",
    "callAsk(105)=-1.0 (negative print; slips past R5 spread arithmetic): "
    "skip in BOTH conventions — the reason label shifts "
    "missing_quote -> missing_quote_side.",
)
def _lc_negative_ask():
    return simulate_long_call_pnl(
        _triggers(),
        chain_loader=_const_loader(_mut(_chain(), [("callAskPrice", 105, -1.0)])),
        underlying_loader=_underlying(100.0),
        cost_model=COSTS,
    )


# --- run + dump ---------------------------------------------------------------


def _jsonable(v: object) -> object:
    if isinstance(v, pd.Timestamp | dt.date | dt.datetime):
        return str(v)
    if isinstance(v, float) and math.isnan(v):
        return None
    if hasattr(v, "item"):  # numpy scalars
        return _jsonable(v.item())
    return v


def _records(df: pd.DataFrame) -> list[dict[str, object]]:
    return [{k: _jsonable(v) for k, v in row.items()} for _, row in df.iterrows()]


def main() -> None:
    out: dict[str, object] = {
        "optionsr_file": optionsr.__file__,
        "scenarios": {},
    }
    for sid, desc, fn in SCENARIOS:
        try:
            pnl, skips = fn()
            out["scenarios"][sid] = {
                "description": desc,
                "pnl": _records(pnl),
                "skips": _records(skips),
            }
        except Exception as exc:  # a scenario must never die silently
            out["scenarios"][sid] = {"description": desc, "error": repr(exc)}
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
