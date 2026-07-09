"""Hermetic tests for the L6 HARD-tier Monitor (LOCK-029 amendment-1 §A7/§A8; D19).

No network, no SDK, no real filesystem outside ``tmp_path``: the ledger is an
injected fake, observations are pushed values, quotes are pushed touches, and
the exit queue is a tmp dir. The load-bearing properties: (1) the monitor ships
disarmed and refuses to arm (or disarms) while a kill/halt flag is present --
and never clears those flags; (2) a detector trip against a live position
writes exactly one §A7-conformant exit file (atomic tmp-then-rename, filename
sort = drain order, single ``OrderSpec`` payload, touch-priced with the
LOCK-028 sign convention); (3) a reconciliation mismatch flattens the venue
book, all-or-nothing; (4) the detectors are pure deterministic state machines.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count
from pathlib import Path

import pytest

from optionsr.agents.broker.monitor import (
    CusumDetector,
    DriftDetector,
    HardMonitor,
    MonitorError,
    PageHinkleyDetector,
    SprtDetector,
)
from optionsr.contracts import OrderSpec

_FROZEN = datetime(2026, 7, 8, 14, 0, 0, tzinfo=UTC)
_OCC = "AAPL  260117C00150000"
_EQUITY = "AAPL"
_NAME_RE = re.compile(r"^\d{8}T\d{12}_[A-Za-z0-9._-]+_[0-9a-f]+\.json$")


class FakeLedger:
    def __init__(self, positions: dict[str, Decimal] | None = None) -> None:
        self._positions = positions or {}

    def positions(self, account_id: str) -> dict[str, Decimal]:
        return dict(self._positions)


class RaisingLedger:
    def positions(self, account_id: str) -> dict[str, Decimal]:
        raise OSError("state.db unreadable")


class TrippingDetector:
    """Trips on every ``trip_at``-th update; pure counter, no randomness."""

    def __init__(self, trip_at: int = 1) -> None:
        self._trip_at = trip_at
        self._seen = 0

    def update(self, value: float) -> bool:
        self._seen += 1
        return self._seen >= self._trip_at


def _monitor(
    tmp_path: Path,
    *,
    ledger: object | None = None,
    detector_factory: object | None = None,
    kill_file: Path | None = None,
    halt_file: Path | None = None,
    clock: object | None = None,
) -> HardMonitor:
    ids = count()
    return HardMonitor(
        exit_queue_dir=tmp_path / "exit_queue",
        ledger_reader=ledger if ledger is not None else FakeLedger({_OCC: Decimal(3)}),
        account_id="acct-test",
        detector_factory=detector_factory or (lambda: TrippingDetector(trip_at=1)),
        kill_file=kill_file,
        halt_file=halt_file,
        clock=clock or (lambda: _FROZEN),
        id_factory=lambda: f"{next(ids):08x}",
        activity_root=tmp_path / "activity",
    )


# -- detectors are deterministic state machines --------------------------------


def test_cusum_trips_on_a_positive_shift_and_not_on_quiet_data() -> None:
    quiet = CusumDetector(threshold=5.0, drift=0.5)
    assert not any(quiet.update(0.0) for _ in range(50))
    shifted = CusumDetector(threshold=5.0, drift=0.5)
    trips = [shifted.update(1.0) for _ in range(20)]
    assert any(trips)


def test_cusum_trips_on_a_negative_shift() -> None:
    detector = CusumDetector(threshold=5.0, drift=0.5)
    assert any(detector.update(-1.0) for _ in range(20))


def test_page_hinkley_trips_on_a_mean_shift_and_not_on_quiet_data() -> None:
    quiet = PageHinkleyDetector(threshold=10.0, delta=0.1)
    assert not any(quiet.update(0.0) for _ in range(100))
    shifted = PageHinkleyDetector(threshold=10.0, delta=0.1)
    stream = [0.0] * 20 + [2.0] * 40
    assert any(shifted.update(x) for x in stream)


def test_page_hinkley_trips_on_a_falling_shift() -> None:
    detector = PageHinkleyDetector(threshold=10.0, delta=0.1)
    stream = [0.0] * 20 + [-2.0] * 40
    assert any(detector.update(x) for x in stream)


def test_sprt_accepts_h1_on_shifted_data_and_resets_on_null_data() -> None:
    shifted = SprtDetector(mu0=0.0, mu1=1.0, sigma=1.0, alpha=0.05, beta=0.05)
    assert any(shifted.update(1.0) for _ in range(10))
    null = SprtDetector(mu0=0.0, mu1=1.0, sigma=1.0, alpha=0.05, beta=0.05)
    assert not any(null.update(0.0) for _ in range(100))


@pytest.mark.parametrize(
    "factory",
    [
        lambda: CusumDetector(threshold=0.0, drift=0.1),
        lambda: CusumDetector(threshold=1.0, drift=-0.1),
        lambda: PageHinkleyDetector(threshold=0.0, delta=0.1),
        lambda: PageHinkleyDetector(threshold=1.0, delta=-0.1),
        lambda: SprtDetector(mu0=0.0, mu1=1.0, sigma=0.0, alpha=0.05, beta=0.05),
        lambda: SprtDetector(mu0=0.0, mu1=1.0, sigma=1.0, alpha=0.0, beta=0.05),
        lambda: SprtDetector(mu0=0.0, mu1=0.0, sigma=1.0, alpha=0.05, beta=0.05),
        # alpha + beta >= 1 inverts the Wald boundaries (instant false trips).
        lambda: SprtDetector(mu0=0.0, mu1=1.0, sigma=1.0, alpha=0.6, beta=0.6),
    ],
)
def test_detector_parameter_validation(factory: object) -> None:
    with pytest.raises(ValueError):
        factory()  # type: ignore[operator]


def test_detectors_satisfy_the_protocol() -> None:
    assert isinstance(CusumDetector(threshold=1.0, drift=0.0), DriftDetector)
    assert isinstance(PageHinkleyDetector(threshold=1.0, delta=0.0), DriftDetector)
    assert isinstance(
        SprtDetector(mu0=0.0, mu1=1.0, sigma=1.0, alpha=0.05, beta=0.05), DriftDetector
    )


# -- arming discipline -----------------------------------------------------------


def test_ships_disarmed_and_observe_refuses_before_arm(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path)
    assert not monitor.armed
    with pytest.raises(MonitorError, match="not armed"):
        monitor.observe(strategy_id="s", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2"))


def test_arm_refuses_while_kill_file_present_and_never_clears_it(tmp_path: Path) -> None:
    kill = tmp_path / "KILL"
    kill.touch()
    monitor = _monitor(tmp_path, kill_file=kill)
    with pytest.raises(MonitorError, match="kill file present"):
        monitor.arm()
    assert not monitor.armed
    assert kill.exists()  # L6 never creates, writes, or clears the flag


def test_arm_refuses_while_halt_file_present(tmp_path: Path) -> None:
    halt = tmp_path / "HALT"
    halt.touch()
    monitor = _monitor(tmp_path, halt_file=halt)
    with pytest.raises(MonitorError, match="halt file present"):
        monitor.arm()


def test_arm_refuses_when_ledger_unreadable(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=RaisingLedger())
    with pytest.raises(MonitorError, match="ledger unreadable"):
        monitor.arm()
    assert not monitor.armed


def test_kill_file_appearing_mid_session_disarms_and_refuses(tmp_path: Path) -> None:
    kill = tmp_path / "KILL"
    monitor = _monitor(tmp_path, kill_file=kill)
    monitor.arm()
    kill.touch()
    with pytest.raises(MonitorError, match="disarming"):
        monitor.observe(strategy_id="s", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2"))
    assert not monitor.armed
    assert kill.exists()


# -- drift -> §A7 exit file --------------------------------------------------------


def test_drift_on_long_position_writes_a_conformant_sell_to_close(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({_OCC: Decimal(3)}))
    monitor.arm()
    path = monitor.observe(
        strategy_id="strat-x",
        symbol=_OCC,
        value=9.9,
        bid=Decimal("1.20"),
        ask=Decimal("1.40"),
    )
    assert path is not None
    assert _NAME_RE.match(path.name), path.name
    assert "_strat-x_" in path.name
    spec = OrderSpec.model_validate_json(path.read_bytes())
    assert len(spec.legs) == 1
    assert spec.legs[0].occ_symbol == _OCC
    assert spec.legs[0].action == "SELL_TO_CLOSE"
    assert spec.legs[0].quantity == 3
    assert spec.limit_price == Decimal("1.20")  # sell at the bid -> credit (positive)
    assert spec.order_type == "LIMIT"
    assert spec.time_in_force == "DAY"


def test_drift_on_short_position_writes_a_buy_to_close_debit(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({_EQUITY: Decimal(-5)}))
    monitor.arm()
    path = monitor.observe(
        strategy_id="s",
        symbol=_EQUITY,
        value=9.9,
        bid=Decimal("24.90"),
        ask=Decimal("25.10"),
    )
    assert path is not None
    spec = OrderSpec.model_validate_json(path.read_bytes())
    assert spec.legs[0].action == "BUY_TO_CLOSE"
    assert spec.legs[0].quantity == 5
    assert spec.limit_price == Decimal("-25.10")  # buy at the ask -> debit (negative)


def test_drift_on_flat_or_absent_position_writes_nothing(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({}))
    monitor.arm()
    path = monitor.observe(
        strategy_id="s", symbol=_OCC, value=9.9, bid=Decimal("1"), ask=Decimal("2")
    )
    assert path is None
    assert list((tmp_path / "exit_queue").glob("*.json")) == []


def test_no_trip_no_file(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, detector_factory=lambda: CusumDetector(threshold=100.0, drift=0.0))
    monitor.arm()
    for _ in range(5):
        assert (
            monitor.observe(
                strategy_id="s",
                symbol=_OCC,
                value=0.1,
                bid=Decimal("1"),
                ask=Decimal("2"),
            )
            is None
        )
    assert not (tmp_path / "exit_queue").exists() or not list(
        (tmp_path / "exit_queue").glob("*.json")
    )


def test_detector_resets_after_a_trip_one_drift_one_exit(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, detector_factory=lambda: TrippingDetector(trip_at=2))
    monitor.arm()
    kwargs = dict(strategy_id="s", symbol=_OCC, bid=Decimal("1"), ask=Decimal("2"))
    assert monitor.observe(value=1.0, **kwargs) is None  # 1st update: no trip
    assert monitor.observe(value=1.0, **kwargs) is not None  # 2nd: trip -> exit
    assert monitor.observe(value=1.0, **kwargs) is None  # fresh detector: no trip
    assert len(list((tmp_path / "exit_queue").glob("*.json"))) == 1


def test_streams_are_independent_per_strategy_and_symbol(tmp_path: Path) -> None:
    monitor = _monitor(
        tmp_path,
        ledger=FakeLedger({_OCC: Decimal(1), _EQUITY: Decimal(1)}),
        detector_factory=lambda: TrippingDetector(trip_at=2),
    )
    monitor.arm()
    assert (
        monitor.observe(strategy_id="a", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2"))
        is None
    )
    # A different stream does not inherit the first stream's detector state.
    assert (
        monitor.observe(
            strategy_id="a", symbol=_EQUITY, value=1.0, bid=Decimal("1"), ask=Decimal("2")
        )
        is None
    )


def test_atomic_write_leaves_no_tmp_and_filenames_sort_in_emission_order(
    tmp_path: Path,
) -> None:
    ticks = count()

    def clock() -> datetime:
        return _FROZEN + timedelta(seconds=next(ticks))

    # Two symbols: a second exit on the SAME symbol is suppressed by design
    # (over-close guard), so emission ordering is pinned across symbols.
    ledger = FakeLedger({_OCC: Decimal(3), _EQUITY: Decimal(2)})
    monitor = _monitor(tmp_path, ledger=ledger, clock=clock)
    monitor.arm()
    first = monitor.observe(
        strategy_id="s", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2")
    )
    second = monitor.observe(
        strategy_id="s", symbol=_EQUITY, value=1.0, bid=Decimal("1"), ask=Decimal("2")
    )
    assert first is not None and second is not None
    queue = tmp_path / "exit_queue"
    assert list(queue.glob("*.tmp")) == []
    names = sorted(p.name for p in queue.glob("*.json"))
    assert names == [first.name, second.name]  # filename sort == emission order


# -- over-close guard: one pending exit per symbol (review finding) --------------


def test_second_stream_on_the_same_symbol_is_suppressed(tmp_path: Path) -> None:
    # L5 positions are account-level: two strategies drifting on one symbol
    # must not EACH flatten the full book (2x over-close would flip it).
    ticks = count()

    def clock() -> datetime:
        return _FROZEN + timedelta(seconds=next(ticks))

    monitor = _monitor(tmp_path, clock=clock)
    monitor.arm()
    kwargs = dict(symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2"))
    assert monitor.observe(strategy_id="strat-a", **kwargs) is not None
    assert monitor.observe(strategy_id="strat-b", **kwargs) is None  # suppressed
    assert len(list((tmp_path / "exit_queue").glob("*.json"))) == 1


def test_pending_mark_clears_once_the_position_reads_flat(tmp_path: Path) -> None:
    ticks = count()

    def clock() -> datetime:
        return _FROZEN + timedelta(seconds=next(ticks))

    ledger = FakeLedger({_OCC: Decimal(3)})
    monitor = _monitor(tmp_path, ledger=ledger, clock=clock)
    monitor.arm()
    kwargs = dict(strategy_id="s", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2"))
    assert monitor.observe(**kwargs) is not None
    assert monitor.observe(**kwargs) is None  # pending -> suppressed
    ledger._positions[_OCC] = Decimal(0)  # the exit filled; book reads flat
    assert monitor.observe(**kwargs) is None  # flat: nothing to exit, mark cleared
    ledger._positions[_OCC] = Decimal(2)  # re-entered later
    assert monitor.observe(**kwargs) is not None  # a fresh drift exits again
    assert len(list((tmp_path / "exit_queue").glob("*.json"))) == 2


def test_recon_sweep_respects_and_sets_the_pending_mark(tmp_path: Path) -> None:
    ticks = count()

    def clock() -> datetime:
        return _FROZEN + timedelta(seconds=next(ticks))

    monitor = _monitor(tmp_path, ledger=FakeLedger({_OCC: Decimal(5)}), clock=clock)
    monitor.arm()
    quotes = {_OCC: (Decimal("1.10"), Decimal("1.30"))}
    assert len(monitor.check_reconciliation({_OCC: Decimal(3)}, quotes=quotes)) == 1
    # Same mismatch reported again before the exit fills: suppressed, no 2nd file.
    assert monitor.check_reconciliation({_OCC: Decimal(3)}, quotes=quotes) == []
    assert len(list((tmp_path / "exit_queue").glob("*.json"))) == 1


# -- signal retention: a failed write must not consume the detection --------------


def test_failed_exit_write_preserves_the_detector_state(tmp_path: Path) -> None:
    # trip_at=2: obs1 arms the counter, obs2 trips but the broken touch aborts
    # the write. The detector must NOT reset -- obs3 (good quote) still trips
    # and lands the exit. A reset-on-trip would silently drop the kill signal.
    monitor = _monitor(tmp_path, detector_factory=lambda: TrippingDetector(trip_at=2))
    monitor.arm()
    kwargs = dict(strategy_id="s", symbol=_OCC, value=1.0)
    assert monitor.observe(bid=Decimal("1"), ask=Decimal("2"), **kwargs) is None
    with pytest.raises(MonitorError, match="non-positive quote"):
        monitor.observe(bid=Decimal("0"), ask=Decimal("2"), **kwargs)
    assert monitor.observe(bid=Decimal("1"), ask=Decimal("2"), **kwargs) is not None


# -- §A7 filename discipline (review findings: collisions, label grammar) ---------


def test_duplicate_filename_refuses_to_clobber_the_pending_exit(tmp_path: Path) -> None:
    # Frozen clock + constant id_factory (the deterministic-test wiring) can
    # only ever mint one name per label; the second landing must refuse loudly
    # rather than silently replacing the queued exit.
    ledger = FakeLedger({_OCC: Decimal(3), _EQUITY: Decimal(2)})
    monitor = HardMonitor(
        exit_queue_dir=tmp_path / "exit_queue",
        ledger_reader=ledger,
        account_id="acct-test",
        detector_factory=lambda: TrippingDetector(trip_at=1),
        clock=lambda: _FROZEN,
        id_factory=lambda: "deadbeef",
        activity_root=tmp_path / "activity",
    )
    monitor.arm()
    kwargs = dict(strategy_id="s", value=1.0, bid=Decimal("1"), ask=Decimal("2"))
    assert monitor.observe(symbol=_OCC, **kwargs) is not None
    with pytest.raises(MonitorError, match="duplicate exit filename"):
        monitor.observe(symbol=_EQUITY, **kwargs)
    assert len(list((tmp_path / "exit_queue").glob("*.json"))) == 1


@pytest.mark.parametrize("label", ["my strat", "strat\nx", "a/b", "s\x00t", ""])
def test_grammar_breaking_strategy_labels_are_refused(tmp_path: Path, label: str) -> None:
    monitor = _monitor(tmp_path)
    monitor.arm()
    with pytest.raises(MonitorError, match="unsafe strategy label"):
        monitor.observe(
            strategy_id=label, symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2")
        )
    assert not list((tmp_path / "exit_queue").glob("*.json"))


def test_underscore_labels_are_allowed_like_repo_strategy_ids(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path)
    monitor.arm()
    path = monitor.observe(
        strategy_id="regime_v0_1_0", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2")
    )
    assert path is not None and "_regime_v0_1_0_" in path.name


def test_fractional_position_is_a_monitor_error(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({_EQUITY: Decimal("1.5")}))
    monitor.arm()
    with pytest.raises(MonitorError, match="fractional"):
        monitor.observe(
            strategy_id="s", symbol=_EQUITY, value=9.9, bid=Decimal("1"), ask=Decimal("2")
        )
    assert list((tmp_path / "exit_queue").glob("*.json")) == []


def test_non_positive_quote_is_a_monitor_error(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path)
    monitor.arm()
    with pytest.raises(MonitorError, match="non-positive quote"):
        monitor.observe(strategy_id="s", symbol=_OCC, value=9.9, bid=Decimal("0"), ask=Decimal("2"))


def test_deterministic_filenames_and_content_for_identical_inputs(tmp_path: Path) -> None:
    def run(base: Path) -> tuple[str, bytes]:
        monitor = _monitor(base)
        monitor.arm()
        path = monitor.observe(
            strategy_id="s", symbol=_OCC, value=1.0, bid=Decimal("1.20"), ask=Decimal("1.40")
        )
        assert path is not None
        return path.name, path.read_bytes()

    one = run(tmp_path / "a")
    two = run(tmp_path / "b")
    assert one == two


# -- reconciliation mismatch -------------------------------------------------------


def test_matching_books_write_nothing(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({_OCC: Decimal(3)}))
    monitor.arm()
    assert monitor.check_reconciliation({_OCC: Decimal(3)}, quotes={}) == []


def test_mismatch_flattens_the_venue_book(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({_OCC: Decimal(5)}))
    monitor.arm()
    paths = monitor.check_reconciliation(
        {_OCC: Decimal(3)}, quotes={_OCC: (Decimal("1.10"), Decimal("1.30"))}
    )
    assert len(paths) == 1
    assert "_recon-mismatch_" in paths[0].name
    spec = OrderSpec.model_validate_json(paths[0].read_bytes())
    assert spec.legs[0].action == "SELL_TO_CLOSE"
    assert spec.legs[0].quantity == 3  # the venue book, not the ledger's 5


def test_mismatch_with_flat_venue_book_logs_but_writes_nothing(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({_OCC: Decimal(5)}))
    monitor.arm()
    assert monitor.check_reconciliation({}, quotes={}) == []
    assert list((tmp_path / "exit_queue").glob("*.json")) == []


def test_short_venue_position_mismatch_buys_to_close(tmp_path: Path) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({}))
    monitor.arm()
    paths = monitor.check_reconciliation(
        {_EQUITY: Decimal(-2)}, quotes={_EQUITY: (Decimal("24.90"), Decimal("25.10"))}
    )
    spec = OrderSpec.model_validate_json(paths[0].read_bytes())
    assert spec.legs[0].action == "BUY_TO_CLOSE"
    assert spec.legs[0].quantity == 2
    assert spec.limit_price == Decimal("-25.10")


def test_missing_quote_aborts_the_whole_sweep_with_no_partial_writes(
    tmp_path: Path,
) -> None:
    monitor = _monitor(tmp_path, ledger=FakeLedger({}))
    monitor.arm()
    with pytest.raises(MonitorError, match="missing quotes"):
        monitor.check_reconciliation(
            {_OCC: Decimal(1), _EQUITY: Decimal(1)},
            quotes={_OCC: (Decimal("1"), Decimal("2"))},  # _EQUITY quote absent
        )
    assert not (tmp_path / "exit_queue").exists() or not list(
        (tmp_path / "exit_queue").glob("*.json")
    )


def test_any_unrepresentable_exit_aborts_the_sweep_before_any_write(
    tmp_path: Path,
) -> None:
    # ALL exits are prepared before ANY file lands: the fractional _EQUITY
    # position must abort the sweep with the (alphabetically earlier, fully
    # valid) _OCC exit unwritten -- all-or-nothing validation.
    monitor = _monitor(tmp_path, ledger=FakeLedger({}))
    monitor.arm()
    quotes = {
        _OCC: (Decimal("1.10"), Decimal("1.30")),
        _EQUITY: (Decimal("24.90"), Decimal("25.10")),
    }
    with pytest.raises(MonitorError, match="fractional"):
        monitor.check_reconciliation({_OCC: Decimal(1), _EQUITY: Decimal("1.5")}, quotes=quotes)
    assert not (tmp_path / "exit_queue").exists() or not list(
        (tmp_path / "exit_queue").glob("*.json")
    )


# -- SOFT tier is untouched ---------------------------------------------------------


def test_hard_monitor_does_not_import_the_soft_tier_module() -> None:
    import optionsr.agents.broker.monitor as hard

    assert "optionsr.agents.monitor" not in {
        getattr(value, "__module__", None) for value in vars(hard).values()
    }
    # And the SOFT module still imports cleanly, unmodified.
    import optionsr.agents.monitor as soft

    assert soft.REGIME_AGREEMENT_SOFT_LOW == 0.60
