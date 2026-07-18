"""Hermetic tests for the standard option quote-filter battery (institutional #53).

No I/O: every case is a synthetic quote or a hand-built wide chain with a KNOWN
drop decision. Covers (1) each pure predicate, (2) the ``screen_quote``
single-quote unit, (3) the ``apply_quote_filters`` DataFrame battery in report
and drop modes, and (4) the ``load_entry_chain`` wiring — proving the default
report mode leaves strike selection byte-identical (the golden-safety contract)
while a drop-mode config genuinely removes an offending strike.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from optionsr.sleeves._common.quote_filters import (
    REASON_DEGENERATE_IV,
    REASON_MONEYNESS,
    REASON_NEAR_EXPIRY,
    REASON_NO_ARB,
    REASON_ZERO_BID,
    QuoteFilterConfig,
    apply_quote_filters,
    call_no_arb_violation,
    is_crossed,
    is_degenerate_iv,
    is_near_expiry,
    is_zero_bid,
    moneyness_out_of_band,
    parity_violation,
    put_no_arb_violation,
    screen_quote,
)
from optionsr.sleeves._common.sim_helpers import load_entry_chain

# --------------------------------------------------------------------------- #
# 1. Pure predicates — the four task-named cases + the bound/parity/IV screens #
# --------------------------------------------------------------------------- #


def test_crossed_quote_is_no_arb() -> None:
    assert is_crossed(8.0, 5.0) is True  # bid > ask -> lock-in
    assert is_crossed(5.0, 8.0) is False  # normal
    assert is_crossed(5.0, 5.0) is False  # locked, not crossed
    assert is_crossed(float("nan"), 5.0) is False  # missing side is not "crossed"


def test_zero_bid_flags_present_nonpositive_only() -> None:
    assert is_zero_bid(0.0) is True
    assert is_zero_bid(-0.01) is True
    assert is_zero_bid(0.10) is False
    assert is_zero_bid(float("nan")) is False  # absent quote is not this screen
    assert is_zero_bid(None) is False


def test_deep_otm_is_out_of_moneyness_band() -> None:
    assert moneyness_out_of_band(300.0, 100.0) is True  # |ln 3| = 1.10 > 0.70
    assert moneyness_out_of_band(105.0, 100.0) is False  # near ATM
    assert moneyness_out_of_band(100.0, None) is False  # no spot -> not evaluable
    assert moneyness_out_of_band(50.0, 100.0, max_abs_log_moneyness=0.60) is True  # |ln .5|=.69


def test_zero_dte_is_near_expiry() -> None:
    assert is_near_expiry(0, min_dte=1) is True
    assert is_near_expiry(0.0, min_dte=1) is True
    assert is_near_expiry(1, min_dte=1) is False
    assert is_near_expiry(41, min_dte=1) is False
    assert is_near_expiry(float("nan"), min_dte=1) is False


def test_call_no_arb_bounds() -> None:
    assert call_no_arb_violation(105.0, 106.0, 100.0, 100.0) is True  # bid > spot
    assert call_no_arb_violation(15.0, 15.0, 100.0, 120.0) is True  # ask < intrinsic (20)
    assert call_no_arb_violation(18.0, 19.0, 100.0, 115.0) is False  # inside envelope (intr=15)
    assert call_no_arb_violation(1.0, 1.2, 100.0, None) is False  # no spot -> bounds skipped


def test_put_no_arb_bounds() -> None:
    assert put_no_arb_violation(105.0, 106.0, 100.0, 90.0) is True  # bid > strike
    assert put_no_arb_violation(5.0, 5.0, 100.0, 80.0) is True  # ask < intrinsic (20)
    assert put_no_arb_violation(19.0, 21.0, 100.0, 80.0) is False  # inside envelope


def test_parity_sanity() -> None:
    # C - P = 20, S - K = 0 -> residual 20 > 5 (=0.05*100) -> violation
    assert parity_violation(20.0, 0.5, 100.0, 100.0) is True
    # Consistent quotes: C - P = -5.0, S - K = -5.0 -> residual 0 -> clean
    assert parity_violation(3.0, 8.0, 105.0, 100.0) is False


def test_degenerate_iv() -> None:
    assert is_degenerate_iv(None) is True
    assert is_degenerate_iv(float("nan")) is True
    assert is_degenerate_iv(0.0) is True
    assert is_degenerate_iv(-0.2) is True
    assert is_degenerate_iv(9.0, max_iv=5.0) is True  # absurd solver artifact
    assert is_degenerate_iv(0.25) is False


# --------------------------------------------------------------------------- #
# 2. screen_quote — first-reason-wins, deterministic order                    #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        (dict(right="C", bid=8.0, ask=5.0, strike=100.0, dte=30, spot=100.0), REASON_NO_ARB),
        (dict(right="C", bid=0.0, ask=1.2, strike=100.0, dte=30, spot=100.0), REASON_ZERO_BID),
        (
            dict(right="C", bid=0.1, ask=0.2, strike=100.0, dte=30, spot=100.0, iv=9.0),
            REASON_DEGENERATE_IV,
        ),
        (dict(right="C", bid=0.1, ask=0.2, strike=300.0, dte=30, spot=100.0), REASON_MONEYNESS),
        (dict(right="C", bid=4.0, ask=4.2, strike=100.0, dte=0, spot=100.0), REASON_NEAR_EXPIRY),
        (dict(right="C", bid=4.0, ask=4.2, strike=105.0, dte=30, spot=100.0), None),  # clean
    ],
)
def test_screen_quote_reasons(kwargs: dict, expected: str | None) -> None:
    assert screen_quote(**kwargs) == expected


# --------------------------------------------------------------------------- #
# 3. DataFrame battery — report counts, drop removal, golden-safety           #
# --------------------------------------------------------------------------- #


def _mixed_chain() -> pd.DataFrame:
    """Five strikes at spot=100 (via ``stkPx``): one clean, plus one hit by each
    of no-arb (crossed call), zero-bid (put), moneyness (deep OTM), near-expiry."""
    return pd.DataFrame(
        {
            "strike": [100.0, 101.0, 102.0, 300.0, 103.0],
            "delta": [0.50, 0.48, 0.46, 0.02, 0.44],
            "callBidPrice": [4.80, 8.00, 3.50, 0.10, 3.20],  # row idx1 crossed (bid>ask)
            "callAskPrice": [5.00, 5.00, 3.70, 0.20, 3.40],
            "putBidPrice": [4.70, 4.60, 0.00, 199.5, 4.40],  # row idx2 zero-bid put
            "putAskPrice": [4.90, 4.80, 2.10, 200.5, 4.60],  # idx2 ask >= intrinsic (no-arb clean)
            "expirDate": ["2024-02-12"] * 5,
            "dte": [30, 30, 30, 30, 0],  # row idx4 near-expiry (0-DTE)
            "stkPx": [100.0] * 5,
        }
    )


def test_report_mode_counts_and_leaves_chain_unchanged() -> None:
    chain = _mixed_chain()
    before = chain.copy()
    res = apply_quote_filters(chain, config=QuoteFilterConfig(mode="report"))
    assert res.spot == 100.0 and res.spot_source == "stkPx"
    assert res.counts[REASON_NO_ARB] == 1
    assert res.counts[REASON_ZERO_BID] == 1
    assert res.counts[REASON_MONEYNESS] == 1
    assert res.counts[REASON_NEAR_EXPIRY] == 1
    assert res.counts[REASON_DEGENERATE_IV] == 0  # no IV column present
    # Report mode is a pure telemetry pass: kept is the input, unchanged.
    assert res.n_rows_out == res.n_rows_in == 5
    pd.testing.assert_frame_equal(res.kept, before)


def test_drop_mode_removes_exactly_the_flagged_rows() -> None:
    chain = _mixed_chain()
    res = apply_quote_filters(chain, config=QuoteFilterConfig(mode="drop"))
    # Only the clean strike (100.0) survives; the four defective rows are gone.
    assert res.n_rows_out == 1
    assert list(res.kept["strike"]) == [100.0]


def test_degenerate_iv_column_when_present() -> None:
    chain = _mixed_chain()
    chain["mid_iv"] = [0.25, 0.25, 0.25, 0.25, -1.0]  # last row degenerate IV
    res = apply_quote_filters(chain, config=QuoteFilterConfig(mode="report"))
    assert res.counts[REASON_DEGENERATE_IV] == 1
    assert REASON_DEGENERATE_IV not in res.not_run


def test_no_spot_skips_spot_dependent_screens() -> None:
    chain = _mixed_chain().drop(columns=["stkPx"])
    res = apply_quote_filters(chain, config=QuoteFilterConfig(mode="report"))
    # Crossed (spot-free) part of no-arb still fires; moneyness cannot be evaluated.
    assert res.counts[REASON_NO_ARB] == 1
    assert res.spot is None and res.spot_source == "none"
    assert REASON_MONEYNESS in res.not_run
    assert res.counts[REASON_MONEYNESS] == 0


def test_off_mode_short_circuits() -> None:
    chain = _mixed_chain()
    res = apply_quote_filters(chain, config=QuoteFilterConfig(mode="off"))
    assert res.n_rows_out == 5 and all(v == 0 for v in res.counts.values())
    assert set(res.not_run) == {
        REASON_NO_ARB,
        REASON_ZERO_BID,
        REASON_DEGENERATE_IV,
        REASON_MONEYNESS,
        REASON_NEAR_EXPIRY,
    }


def test_explicit_underlying_price_overrides_column() -> None:
    chain = _mixed_chain().drop(columns=["stkPx"])
    res = apply_quote_filters(
        chain, underlying_price=100.0, config=QuoteFilterConfig(mode="report")
    )
    assert res.spot == 100.0 and res.spot_source == "arg"
    assert res.counts[REASON_MONEYNESS] == 1  # deep-OTM K=300 now evaluable


def test_empty_and_none_chain_are_safe() -> None:
    empty = pd.DataFrame(columns=["strike", "dte", "callBidPrice"])
    res = apply_quote_filters(empty, config=QuoteFilterConfig(mode="drop"))
    assert res.n_rows_out == 0
    res_none = apply_quote_filters(None)
    assert res_none.kept is None


# --------------------------------------------------------------------------- #
# 4. Wiring — load_entry_chain default is golden-safe; drop mode enforces      #
# --------------------------------------------------------------------------- #


def _single_expiry_chain() -> pd.DataFrame:
    """One in-band expiry (dte=30) at spot=100, including a deep-OTM K=300 strike."""
    return pd.DataFrame(
        {
            "strike": [95.0, 100.0, 105.0, 300.0],
            "delta": [0.70, 0.50, 0.30, 0.02],
            "callBidPrice": [7.5, 4.8, 2.8, 0.10],
            "callAskPrice": [7.8, 5.0, 3.0, 0.20],
            "putBidPrice": [2.0, 4.7, 7.0, 199.5],
            "putAskPrice": [2.2, 4.9, 7.3, 200.5],
            "expirDate": ["2024-02-01"] * 4,
            "dte": [30, 30, 30, 30],
            "stkPx": [100.0] * 4,
        }
    )


def _loader(chain: pd.DataFrame):
    return lambda _tk, _d: chain


def test_load_entry_chain_report_default_preserves_all_strikes() -> None:
    chain = _single_expiry_chain()
    exp_chain, expiry, dte = load_entry_chain(
        _loader(chain), ticker="SPY", trade_date=dt.date(2024, 1, 2), low=25, high=45, target=35
    )
    # Default (report) battery leaves the deep-OTM K=300 strike in place — the
    # golden-safety contract: selection is identical to the pre-battery behaviour.
    assert list(exp_chain["strike"]) == [95.0, 100.0, 105.0, 300.0]
    assert dte == 30
    # Counts are surfaced on attrs for the attrition ledger without altering data.
    assert exp_chain.attrs["quote_filter_mode"] == "report"
    assert exp_chain.attrs["quote_filter_counts"][REASON_MONEYNESS] == 1


def test_load_entry_chain_drop_mode_removes_deep_otm() -> None:
    chain = _single_expiry_chain()
    exp_chain, _expiry, _dte = load_entry_chain(
        _loader(chain),
        ticker="SPY",
        trade_date=dt.date(2024, 1, 2),
        low=25,
        high=45,
        target=35,
        quote_filter=QuoteFilterConfig(mode="drop"),
    )
    # Drop mode enforces the moneyness screen: the deep-OTM K=300 strike is gone.
    assert 300.0 not in list(exp_chain["strike"])
    assert list(exp_chain["strike"]) == [95.0, 100.0, 105.0]
