"""B5 STAGE 1 (SESSION-29 addendum 9; decision packet §2.1): null-versioning +
population-labeled disclosure. ZERO GATE CHANGE — _DRIFT_NULL stays 0.5 on both
binomial legs; this stage makes the record honest about that fact:

* every artifact gains the additive ``binom_null`` core block (null_version
  "v0-half" + the p0 values the runner ACTUALLY used) — absent block ≡ v0, so
  every historical artifact replays unchanged;
* MANAGED campaigns additionally record ``reported_drift`` — the pooled tape
  P(fwd > 0) table at the FIXED printed hold set (ND-3: all printed, none
  chosen), with a recomputable population descriptor (universe sha256 + counts
  + pinned return convention) — and their verdict memos/reports render the
  disclosure (ONE shared renderer — the B1 lesson: two surfaces, one source);
* replication forwards the RECORDED p0 through the ctor drift_null seam and
  compares the recorded null fields exactly (a future null change becomes a
  NAMED finding, never a mystery 1e-6 binom_p mismatch); an unknown
  null_version fails CLOSED (no rerun + a named note), never silently to 0.5.

The disclosure prints NO strategy-vs-tape comparator p (attack condition: that
number spans [0, 1] as a function of operator-owned choices).
"""

from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research import binom_null as bn

_DISC = (dt.date(2023, 12, 1), dt.date(2024, 1, 31))
_OOS = (dt.date(2024, 2, 1), dt.date(2024, 6, 30))


# --- the shared module: config, computation, rendering ------------------------


def _rising_bars(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    """Deterministic strictly-rising closes -> every strict fwd comparison wins."""
    dates = [
        d
        for d in pd.bdate_range(dt.date(2023, 10, 2), dt.date(2024, 6, 28)).date
        if start <= d <= end
    ]
    return pd.DataFrame(
        {
            "trade_date": dates,
            "open": [100.0] * len(dates),
            "high": [101.0] * len(dates),
            "low": [99.0] * len(dates),
            "close": [100.0 + i for i in range(len(dates))],
            "volume": [1e6] * len(dates),
        }
    )


def _flat_bars(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    """Constant closes -> ties everywhere -> strict convention scores ZERO wins."""
    frame = _rising_bars(ticker, start, end)
    frame["close"] = 100.0
    return frame


def test_config_loads_the_pinned_disclosure_parameters() -> None:
    cfg = bn.load_drift_null_config()
    assert cfg["disclosure"]["holds_trading_days"] == [5, 10, 21]
    assert cfg["disclosure"]["return_convention"] == "close_to_close_strict"


def test_config_missing_fails_loud(tmp_path: Path) -> None:
    with pytest.raises(bn.DriftNullConfigError):
        bn.load_drift_null_config(config_path=tmp_path / "absent.yaml")


def test_config_rejects_an_unpinned_return_convention(tmp_path: Path) -> None:
    """The convention pin refuses ANY unpinned value — 'close_to_close' (no
    tie rule) is the exact unpinned convention behind the packet §5.2
    0.5125-vs-0.5170 population defect (fix-round: mutation survivor Mj)."""
    bad = tmp_path / "drift_null.yaml"
    bad.write_text(
        "disclosure:\n  holds_trading_days: [5, 10, 21]\n" "  return_convention: close_to_close\n",
        encoding="utf-8",
    )
    with pytest.raises(bn.DriftNullConfigError, match="close_to_close"):
        bn.load_drift_null_config(config_path=bad)


def test_tape_drift_table_strict_convention_and_descriptor() -> None:
    """Rising closes -> p0 == 1.0 at every hold; flat closes -> p0 == 0.0
    (ties are NON-wins under the pinned strict convention — the unpinned
    convention was a live population-honesty defect, packet §5.2)."""
    table = bn.tape_drift_table(
        universe=("SPY",),
        windows={"discovery": _DISC, "oos": _OOS},
        bars_loader=_rising_bars,
        holds=(5, 10, 21),
    )
    for leg in ("discovery", "oos"):
        for hold in ("5", "10", "21"):
            assert table["tape_p0"][leg][hold] == 1.0
            assert table["n_population"][leg][hold] > 0
    flat = bn.tape_drift_table(
        universe=("SPY",),
        windows={"discovery": _DISC, "oos": _OOS},
        bars_loader=_flat_bars,
        holds=(5, 10, 21),
    )
    assert flat["tape_p0"]["discovery"]["5"] == 0.0
    # The population descriptor is RECOMPUTABLE: universe sha256 over the
    # sorted ticker list, counts, windows, convention, holds — all present.
    expected_sha = hashlib.sha256(b"SPY").hexdigest()
    assert table["universe_sha256"] == expected_sha
    assert table["n_tickers_requested"] == 1
    assert table["n_tickers_loaded"] == {"discovery": 1, "oos": 1}
    assert table["return_convention"] == "close_to_close_strict"
    assert table["holds_trading_days"] == [5, 10, 21]
    assert table["windows"]["discovery"] == [_DISC[0].isoformat(), _DISC[1].isoformat()]
    assert table["source"] == "daily bars via the campaign runner's bars seam"


def test_tape_drift_table_population_counts_in_window_pairs_only() -> None:
    """The population is (ticker, day) pairs with BOTH endpoints inside the
    loaded window — no fwd return reaches beyond it (stated, not silent)."""
    table = bn.tape_drift_table(
        universe=("SPY",),
        windows={"discovery": _DISC},
        bars_loader=_rising_bars,
        holds=(5,),
    )
    dates = [
        d
        for d in pd.bdate_range(dt.date(2023, 10, 2), dt.date(2024, 6, 28)).date
        if _DISC[0] <= d <= _DISC[1]
    ]
    assert table["n_population"]["discovery"]["5"] == max(0, len(dates) - 5)


def test_per_hold_population_counts_are_self_describing() -> None:
    """The recorded block carries the pair count PER HOLD — no single-hold
    count a consumer could attribute to the wrong column (fix-round: pop
    finding 5 + mutation survivor Mb; the artifact is self-describing, no
    bars reload needed to recover any hold's n)."""
    table = bn.tape_drift_table(
        universe=("SPY",),
        windows={"discovery": _DISC},
        bars_loader=_rising_bars,
        holds=(5, 10, 21),
    )
    n_days = len(_rising_bars("SPY", *_DISC))
    assert table["n_population"]["discovery"] == {
        "5": max(0, n_days - 5),
        "10": max(0, n_days - 10),
        "21": max(0, n_days - 21),
    }


def test_tape_drift_table_skips_unloadable_tickers_honestly() -> None:
    def _partial(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker == "BAD":
            raise OSError("no bars for BAD")
        return _rising_bars(ticker, start, end)

    table = bn.tape_drift_table(
        universe=("SPY", "BAD"),
        windows={"discovery": _DISC},
        bars_loader=_partial,
        holds=(5,),
    )
    assert table["n_tickers_requested"] == 2
    assert table["n_tickers_loaded"] == {"discovery": 1}
    # The unload CAUSE is recorded per ticker — a programming error can
    # never masquerade as missing data (fix-round: engineering finding 7).
    assert table["tickers_unloaded"] == {"discovery": {"BAD": "OSError"}}


def test_unload_reason_names_the_exception_type_and_empty_frames() -> None:
    def _broken(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker == "BUGGY":
            raise TypeError("unexpected keyword argument 'foo'")
        return _rising_bars(ticker, start, end).iloc[:0]

    table = bn.tape_drift_table(
        universe=("BUGGY", "EMPTY"),
        windows={"discovery": _DISC},
        bars_loader=_broken,
        holds=(5,),
    )
    assert table["tickers_unloaded"]["discovery"] == {
        "BUGGY": "TypeError",
        "EMPTY": "empty_frame",
    }


def test_cross_leg_unloaded_is_tracked_per_leg() -> None:
    """A ticker that loads for one leg but not the other (a delisting
    between discovery-end and OOS-start) is counted in the leg where it
    loaded and named unloaded ONLY in the leg where it failed — the
    per-leg populations never contradict the printed counts (fix-round:
    population finding 1, the confirmed major)."""

    def _delisted(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker == "XYZ" and start >= _OOS[0]:
            raise OSError("delisted before the OOS window")
        return _rising_bars(ticker, start, end)

    table = bn.tape_drift_table(
        universe=("SPY", "XYZ"),
        windows={"discovery": _DISC, "oos": _OOS},
        bars_loader=_delisted,
        holds=(5,),
    )
    assert table["n_tickers_loaded"] == {"discovery": 2, "oos": 1}
    assert table["tickers_unloaded"] == {"discovery": {}, "oos": {"XYZ": "OSError"}}
    # The IPO mirror — fails in the FIRST leg, loads in the second — is the
    # direction a shared cross-leg dict cannot fake (an earlier-leg failure
    # would leak into the later leg's count; fix-round 2: survivor Mv9).
    ipo = bn.tape_drift_table(
        universe=("NEWCO", "SPY"),
        windows={"discovery": _DISC, "oos": _OOS},
        bars_loader=lambda t, s, e: (_ for _ in ()).throw(OSError("not yet listed"))
        if t == "NEWCO" and e <= _DISC[1]
        else _rising_bars(t, s, e),
        holds=(5,),
    )
    assert ipo["n_tickers_loaded"] == {"discovery": 1, "oos": 2}
    assert ipo["tickers_unloaded"] == {"discovery": {"NEWCO": "OSError"}, "oos": {}}
    n_disc_days = len(_rising_bars("SPY", *_DISC))
    n_oos_days = len(_rising_bars("SPY", *_OOS))
    assert table["n_population"]["discovery"]["5"] == 2 * max(0, n_disc_days - 5)
    assert table["n_population"]["oos"]["5"] == 1 * max(0, n_oos_days - 5)
    # And the rendered per-leg counts state each leg's own population.
    lines = bn.binom_null_disclosure_lines(
        {"null_version": "v0-half", "p0_discovery": 0.5, "p0_oos": 0.5, "reported_drift": table},
        discovery_win_rate=0.5,
        oos_win_rate=0.5,
    )
    text = "\n".join(lines)
    assert "2 of 2 tickers loaded" in text
    assert "1 of 2 tickers loaded" in text
    assert "XYZ (OSError)" in text


def test_empty_population_records_none_never_a_measured_zero() -> None:
    """Zero (ticker, day) pairs record tape_p0 = None and render as not
    measured — under the strict convention 0.0 is a legitimate MEASURED
    value (an all-ties tape), so a 0.0 sentinel would be indistinguishable
    from a measurement (fix-round: population finding 2, the confirmed
    major)."""

    def _all_fail(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
        raise OSError("lake outage")

    table = bn.tape_drift_table(
        universe=("SPY", "QQQ"),
        windows={"discovery": _DISC, "oos": _OOS},
        bars_loader=_all_fail,
        holds=(5, 10, 21),
    )
    for leg in ("discovery", "oos"):
        assert table["n_tickers_loaded"][leg] == 0
        for hold in ("5", "10", "21"):
            assert table["tape_p0"][leg][hold] is None
            assert table["n_population"][leg][hold] == 0
    text = "\n".join(
        bn.binom_null_disclosure_lines(
            {
                "null_version": "v0-half",
                "p0_discovery": 0.5,
                "p0_oos": 0.5,
                "reported_drift": table,
            },
            discovery_win_rate=0.5,
            oos_win_rate=0.5,
        )
    )
    assert "n/a" in text
    assert "NOT measured" in text
    assert "0 of 2 tickers loaded" in text
    # The measured all-ties tape stays a real 0.0 — distinguishable by value.
    flat = bn.tape_drift_table(
        universe=("SPY",),
        windows={"discovery": _DISC},
        bars_loader=_flat_bars,
        holds=(5,),
    )
    assert flat["tape_p0"]["discovery"]["5"] == 0.0


def test_short_frame_hold_is_none_while_longer_samples_measure() -> None:
    """A frame shorter than a hold yields n=0 at THAT hold only — the
    unmeasurable cell is None while the measurable holds stay measured."""

    def _short(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
        return _rising_bars(ticker, start, end).iloc[:12]

    table = bn.tape_drift_table(
        universe=("SPY",),
        windows={"discovery": _DISC},
        bars_loader=_short,
        holds=(5, 21),
    )
    assert table["tape_p0"]["discovery"]["5"] == 1.0
    assert table["n_population"]["discovery"]["5"] == 7
    assert table["tape_p0"]["discovery"]["21"] is None
    assert table["n_population"]["discovery"]["21"] == 0


def test_universe_descriptor_is_order_invariant() -> None:
    """ND-2's recomputability guarantee: the sha256 is over the SORTED
    ticker list, so the same population hashes identically whatever order
    the spec's universe tuple arrives in (fix-round: mutation survivor Mc)."""
    kwargs = {"windows": {"discovery": _DISC}, "bars_loader": _rising_bars, "holds": (5,)}
    fwd = bn.tape_drift_table(universe=("AAA", "BBB"), **kwargs)
    rev = bn.tape_drift_table(universe=("BBB", "AAA"), **kwargs)
    assert fwd["universe_sha256"] == hashlib.sha256(b"AAA,BBB").hexdigest()
    assert fwd == rev


def test_disclosure_lines_render_and_never_print_a_comparator_p() -> None:
    block = {
        "null_version": "v0-half",
        "p0_discovery": 0.5,
        "p0_oos": 0.5,
        "reported_drift": bn.tape_drift_table(
            universe=("SPY",),
            windows={"discovery": _DISC, "oos": _OOS},
            bars_loader=_rising_bars,
            holds=(5, 10, 21),
        ),
    }
    lines = bn.binom_null_disclosure_lines(block, discovery_win_rate=0.5414, oos_win_rate=0.5527)
    text = "\n".join(lines)
    assert "BINOMIAL-NULL DISCLOSURE (v0-half" in text
    assert "NOT yet satisfied" in text  # the B5-not-satisfied interim framing
    assert "fixed 0.5 null" in text
    assert "discovery 0.5414" in text and "OOS 0.5527" in text  # measured, not labeled
    assert "crit_binom pass is NOT evidence of edge" in text
    assert "FAIL is structural" in text
    assert "drift-blind" in text
    # the table: population-labeled tape p0 values at the fixed hold set
    assert "h=5" in text and "h=10" in text and "h=21" in text
    assert "close_to_close_strict" in text
    assert "1 of 1 tickers" in text
    # the attack condition: NO comparator p against the strategy's wins
    assert "comparator" in text  # the explicit no-comparator statement...
    assert "vs tape" not in text  # ...and no p-value labeled against the tape


def test_disclosure_prose_never_contradicts_a_nonhalf_null() -> None:
    """A v0-fixed campaign's disclosure states the null it ACTUALLY used —
    the prose may never claim 'a fixed 0.5 null' beside interpolated
    p0=0.61 values, and the 0.5-specific premium/debit class statements
    must not ride a non-0.5 null (fix-round 2: the confirmed major — an
    I4 mislabel on both report surfaces for the record class the v0-fixed
    tag legitimizes)."""
    block = {"null_version": "v0-fixed", "p0_discovery": 0.61, "p0_oos": 0.61}
    text = "\n".join(
        bn.binom_null_disclosure_lines(block, discovery_win_rate=0.55, oos_win_rate=0.52)
    )
    assert "BINOMIAL-NULL DISCLOSURE (v0-fixed" in text
    assert "a fixed 0.61 null" in text
    assert "fixed 0.5 null" not in text  # the false claim the fix removes
    # The 0.5-specific class statements are replaced by a version-honest one.
    assert "crit_binom pass is NOT evidence of edge" not in text
    assert "INJECTED" in text and "0.5 default" in text
    # The generic statements (true for ANY fixed null) still render.
    assert "drift-blind" in text
    assert "comparator" in text and "vs tape" not in text
    # And the v0-half rendering is unchanged (pinned elsewhere too).
    half = {"null_version": "v0-half", "p0_discovery": 0.5, "p0_oos": 0.5}
    half_text = "\n".join(
        bn.binom_null_disclosure_lines(half, discovery_win_rate=0.55, oos_win_rate=0.52)
    )
    assert "fixed 0.5 null" in half_text
    assert "crit_binom pass is NOT evidence of edge" in half_text


def test_disclosure_without_drift_table_states_absence() -> None:
    block = {"null_version": "v0-half", "p0_discovery": 0.5, "p0_oos": 0.5}
    text = "\n".join(
        bn.binom_null_disclosure_lines(block, discovery_win_rate=0.3, oos_win_rate=0.2)
    )
    assert "no tape drift table was computed" in text


# --- both report surfaces render the ONE shared disclosure --------------------


def _memo_campaign(**over):
    from dataclasses import replace

    from optionsr.agents.research.types import CampaignResult

    base = CampaignResult(
        hypothesis_id="H-b5s1",
        sleeve_id="SIM-b5s1",
        correlation_id="CAMP-B5S1",
        artifact_uri="file:///tmp/b5s1.json",
        n_study=1,
        net_pnls=[1.0, -1.0, 1.0, 1.0],
        edges=[1.0] * 4,
        event_times=[],
        oos_net_stopfill=[1.0, -1.0],
        oos_event_times=[],
        binom_p=0.5,
    )
    return replace(base, **over)


_MANAGED_MEMO_STUB = {
    "system": "weekly_wires",
    "policy_sha256": "ab" * 32,
    "reference_lots": 1,
    "units": "net_pnl is $ PER SPREAD",
    "eod_marks_disclosure": "PRICED-AT-EOD-MARKS: end-of-day.",
    "censored": {"discovery": 0, "oos": 0},
    "deferred_tranches": {"discovery": 0, "oos": 0},
    "sensitivity_policy_sha256": None,
}

_V0_BLOCK = {"null_version": "v0-half", "p0_discovery": 0.5, "p0_oos": 0.5}


def test_disclosure_for_campaign_gates_on_managed_and_block() -> None:
    assert bn.disclosure_for_campaign(_memo_campaign()) == []
    assert bn.disclosure_for_campaign(_memo_campaign(binom_null=_V0_BLOCK)) == []
    assert bn.disclosure_for_campaign(_memo_campaign(managed_memo=_MANAGED_MEMO_STUB)) == []
    lines = bn.disclosure_for_campaign(
        _memo_campaign(managed_memo=_MANAGED_MEMO_STUB, binom_null=_V0_BLOCK)
    )
    text = "\n".join(lines)
    assert "BINOMIAL-NULL DISCLOSURE (v0-half" in text
    # win rates computed from the campaign's own gate series: 3/4 and 1/2
    assert "discovery 0.7500" in text and "OOS 0.5000" in text


def test_memo_and_legacy_report_render_the_shared_disclosure() -> None:
    from datetime import UTC, datetime

    from optionsr.agents.research.memo.composer import compose_memo
    from optionsr.agents.research.types import GateOutcome, Hypothesis

    hyp = Hypothesis(
        hypothesis_id="H-b5s1",
        sleeve_id="SIM-b5s1",
        edge_id="EDGE-B5S1-test",
        mechanism="stage-1 disclosure fixture",
        as_of=datetime(2026, 8, 14, tzinfo=UTC),
        params={"stops": "deck prose"},
    )
    gate = GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAIL",
        metrics={},
        reason="fixture",
    )
    campaign = _memo_campaign(managed_memo=_MANAGED_MEMO_STUB, binom_null=_V0_BLOCK)
    memo = compose_memo(
        hypothesis=hyp,
        campaign=campaign,
        gate=gate,
        empirics=None,
        charts=None,
        literature=None,
        critique=None,
        outcome="gate_fail",
        correlation_id="CAMP-B5S1",
        now=datetime(2026, 8, 14, tzinfo=UTC),
    )
    assert "BINOMIAL-NULL DISCLOSURE (v0-half" in memo
    # inside §4, before §5 (rendered where the verdict is read)
    assert (
        memo.index("## 4. Deterministic gate")
        < memo.index("BINOMIAL-NULL DISCLOSURE")
        < memo.index("## 5. Empirical analysis")
    )

    import tempfile

    from optionsr.agents.research.reports import write_edge_report

    with tempfile.TemporaryDirectory() as td:
        path = write_edge_report(
            reports_dir=Path(td),
            hypothesis=hyp,
            campaign=campaign,
            gate=gate,
            board=None,
            outcome="gate_fail",
            correlation_id="CAMP-B5S1",
        )
        legacy = Path(path).read_text(encoding="utf-8")
    assert "BINOMIAL-NULL DISCLOSURE (v0-half" in legacy


def test_unmanaged_surfaces_stay_byte_free_of_the_disclosure() -> None:
    campaign = _memo_campaign(binom_null=_V0_BLOCK)  # core block, unmanaged
    assert bn.disclosure_for_campaign(campaign) == []
