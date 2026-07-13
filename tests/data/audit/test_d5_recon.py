"""Hermetic tests for the d5_recon dimension (cross-source reconciliation).

All seams are injected as in-memory fixtures — no S3, no network. Every check
(stkpx_vs_massive_close, settlement_basis_contract, stkpx_spotpx_consistency,
split_registration, iv_surface_validation_appendix) is exercised on its PASS,
FAIL-with-exceptions, and SKIPPED paths.

d5_recon reuses ``optionsr.data.adjusted.detect_unregistered_splits`` +
``SPLIT_RATIO_BANDS``. On this branch ``optionsr.data.adjusted`` transitively
imports a strategy loader that P1's archaeology move relocated out of ``src``
(the separate "strategy_005 import fix" work item). We register a minimal
in-memory stub for that archived module BEFORE importing ``adjusted`` so the
REAL detector runs here — no reimplementation, still hermetic (no S3/network).
"""

from __future__ import annotations

import sys
import types
from datetime import date
from pathlib import Path

import pandas as pd

_LOADER_PATH = "optionsr.strategies.strategy_005_vrp_ic_index.massive_loader"
_PKG_PATH = "optionsr.strategies.strategy_005_vrp_ic_index"


class _MassiveLoadError(RuntimeError):
    """Stand-in for the archived MassiveLoadError (adjusted only re-exports it)."""


def _load_massive_panel(*_args: object, **_kwargs: object) -> object:  # pragma: no cover
    raise _MassiveLoadError("stub loader is never called in hermetic tests")


_loader = types.ModuleType(_LOADER_PATH)
_loader.MassiveLoadError = _MassiveLoadError  # type: ignore[attr-defined]
_loader.load_massive_panel = _load_massive_panel  # type: ignore[attr-defined]
_pkg = types.ModuleType(_PKG_PATH)
_pkg.massive_loader = _loader  # type: ignore[attr-defined]
sys.modules.setdefault(_PKG_PATH, _pkg)
sys.modules.setdefault(_LOADER_PATH, _loader)

from optionsr.data.adjusted import Split  # noqa: E402
from optionsr.data.audit import d5_recon  # noqa: E402
from optionsr.data.audit.types import FAIL, PASS, SKIPPED, AuditContext  # noqa: E402


# ---------------------------------------------------------------------------
# fixture builders
# ---------------------------------------------------------------------------
def _bars(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """(trade_date, ticker) MultiIndex panel with a 'close' column."""
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk, _ in rows], names=["trade_date", "ticker"]
    )
    return pd.DataFrame({"close": [c for *_, c in rows]}, index=idx)


def _sample(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """Sampler frame: (ticker, trade_date, stk_px)."""
    return pd.DataFrame(rows, columns=["ticker", "trade_date", "stk_px"])


def _sample_spot(rows: list[tuple[str, str, float, float]]) -> pd.DataFrame:
    """Sampler frame carrying the optional spot_px column."""
    return pd.DataFrame(rows, columns=["ticker", "trade_date", "stk_px", "spot_px"])


def _splits(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """corpactions['splits'] frame: (ticker, ex_date, ratio)."""
    return pd.DataFrame(rows, columns=["ticker", "ex_date", "ratio"])


def _aligned(
    n_days: int, tickers: list[str], stk_delta: float
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aligned bars + sampler with a constant close and a fixed stkPx offset."""
    days = pd.bdate_range("2024-01-01", periods=n_days)
    bar_rows: list[tuple[str, str, float]] = []
    samp_rows: list[tuple[str, str, float]] = []
    for tk in tickers:
        for day in days:
            ds = day.strftime("%Y-%m-%d")
            bar_rows.append((ds, tk, 100.0))
            samp_rows.append((tk, ds, 100.0 + stk_delta))
    return _bars(bar_rows), _sample(samp_rows)


def _ctx(**overrides: object) -> AuditContext:
    base: dict[str, object] = {
        "as_of": "2026-07-12",
        "start": date(2024, 1, 1),
        "end": date(2024, 12, 31),
        "out_dir": Path("/tmp"),
        "trading_sessions": lambda s, e: [],
    }
    base.update(overrides)
    return AuditContext(**base)  # type: ignore[arg-type]


def _load_bars(bars: pd.DataFrame):
    def loader(tickers, *, start, end):  # type: ignore[no-untyped-def]
        return bars

    return loader


def _check(result, check_id: str):
    return next(c for c in result.checks if c.check_id == check_id)


# ---------------------------------------------------------------------------
# module contract
# ---------------------------------------------------------------------------
def test_module_contract_shape() -> None:
    assert d5_recon.DIMENSION == "d5_recon"
    assert d5_recon.TITLE
    ids = {t.check_id for t in d5_recon.THRESHOLDS}
    assert ids == {
        "stkpx_vs_massive_close",
        "settlement_basis_contract",
        "stkpx_spotpx_consistency",
        "split_registration",
        "iv_surface_validation_appendix",
    }
    # thresholds are pre-declared constants, each carrying a rationale
    assert all(t.rationale for t in d5_recon.THRESHOLDS)
    # the d4-directive spot-consistency thresholds are pre-declared verbatim
    spot = next(t for t in d5_recon.THRESHOLDS if t.check_id == "stkpx_spotpx_consistency")
    assert spot.value == "median rel diff <= 0.1% AND p99 rel diff <= 1%"
    result = d5_recon.run(_ctx())
    assert result.dimension == "d5_recon"
    assert len(result.checks) == 5


# ---------------------------------------------------------------------------
# check 1 + check 2 — PASS
# ---------------------------------------------------------------------------
def test_stkpx_pass_and_settlement_closed() -> None:
    # 260 bdays x 2 tickers = 520 pairs >= 500; tiny 1e-5 rel diff.
    bars, sample = _aligned(260, ["SPY", "QQQ"], stk_delta=0.001)
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: sample,
            load_bars=_load_bars(bars),
            corpactions={"splits": _splits([])},
        )
    )
    stkpx = _check(result, "stkpx_vs_massive_close")
    settle = _check(result, "settlement_basis_contract")
    assert stkpx.status == PASS
    assert stkpx.n_exceptions == 0
    assert "n=520" in stkpx.measured
    assert settle.status == PASS
    assert "n=520" in settle.measured
    # no recon exception rows on the clean path
    exc = result.exceptions
    assert (exc["check_id"] == "stkpx_vs_massive_close").sum() == 0


# ---------------------------------------------------------------------------
# check 1 — FAIL with exception rows
# ---------------------------------------------------------------------------
def test_stkpx_fail_emits_exception_rows() -> None:
    # Three clean pairs + one 5% divergence -> p99 > 2% and one exception row.
    bars = _bars(
        [
            ("2024-01-02", "SPY", 100.0),
            ("2024-01-03", "SPY", 100.0),
            ("2024-01-04", "SPY", 100.0),
            ("2024-01-05", "SPY", 100.0),
        ]
    )
    sample = _sample(
        [
            ("SPY", "2024-01-02", 100.0),
            ("SPY", "2024-01-03", 100.0),
            ("SPY", "2024-01-04", 100.0),
            ("SPY", "2024-01-05", 105.0),  # 5% off -> exception
        ]
    )
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: sample,
            load_bars=_load_bars(bars),
            corpactions={"splits": _splits([])},
        )
    )
    stkpx = _check(result, "stkpx_vs_massive_close")
    assert stkpx.status == FAIL
    assert stkpx.n_exceptions == 1
    recon_rows = result.exceptions[result.exceptions["check_id"] == "stkpx_vs_massive_close"]
    assert len(recon_rows) == 1
    assert recon_rows.iloc[0]["ticker"] == "SPY"
    assert recon_rows.iloc[0]["date"] == "2024-01-05"
    # check 2 FAILs too: only 4 pairs, far below the 500 minimum.
    settle = _check(result, "settlement_basis_contract")
    assert settle.status == FAIL
    assert "NOT closed" in settle.detail


# ---------------------------------------------------------------------------
# check 1 — NaN pairs are dropped and counted, never poisoning the distribution
# (LOW #18)
# ---------------------------------------------------------------------------
def test_stkpx_nan_pairs_dropped_and_counted_not_poisoning() -> None:
    # 520 clean pairs + one NaN stkPx pair + one NaN-close pair: the NaN pairs
    # must be excluded (and counted) instead of turning every statistic NaN
    # and forcing a spurious FAIL.
    bars, sample = _aligned(260, ["SPY", "QQQ"], stk_delta=0.001)
    bars = pd.concat([bars, _bars([("2025-06-02", "SPY", float("nan"))])])
    sample = pd.concat(
        [
            sample,
            _sample(
                [
                    ("SPY", "2024-01-02", float("nan")),  # NaN stkPx, real close
                    ("SPY", "2025-06-02", 100.0),  # real stkPx, NaN close
                ]
            ),
        ],
        ignore_index=True,
    )
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: sample,
            load_bars=_load_bars(bars),
            corpactions={"splits": _splits([])},
        )
    )
    stkpx = _check(result, "stkpx_vs_massive_close")
    assert stkpx.status == PASS  # old behavior: NaN median/p99 -> spurious FAIL
    assert "n=520" in stkpx.measured
    assert "n_excluded_nan=2" in stkpx.measured
    assert stkpx.n_exceptions == 0


def test_stkpx_nan_pairs_do_not_count_toward_minimum() -> None:
    # 499 valid pairs + 2 NaN-stkPx pairs: the NaN pairs must NOT count toward
    # the >= 500 minimum, so the settlement debt stays OPEN (FAIL at n=499).
    days = pd.bdate_range("2024-01-01", periods=501)
    bar_rows = [(d.strftime("%Y-%m-%d"), "SPY", 100.0) for d in days]
    samp_rows = [
        ("SPY", d.strftime("%Y-%m-%d"), float("nan") if i < 2 else 100.0)
        for i, d in enumerate(days)
    ]
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: _sample(samp_rows),
            load_bars=_load_bars(_bars(bar_rows)),
            corpactions={"splits": _splits([])},
        )
    )
    stkpx = _check(result, "stkpx_vs_massive_close")
    assert stkpx.status == PASS
    assert "n=499" in stkpx.measured
    assert "n_excluded_nan=2" in stkpx.measured
    settle = _check(result, "settlement_basis_contract")
    assert settle.status == FAIL  # old behavior: n=501 silently closed the debt
    assert "n=499" in settle.measured


# ---------------------------------------------------------------------------
# check 1/2/3/4 — SKIPPED when the sampler seam is None
# ---------------------------------------------------------------------------
def test_recon_checks_skip_when_sampler_none() -> None:
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=None,
            load_bars=_load_bars(_bars([("2024-01-02", "SPY", 100.0)])),
            corpactions={"splits": _splits([])},
        )
    )
    assert _check(result, "stkpx_vs_massive_close").status == SKIPPED
    settle = _check(result, "settlement_basis_contract")
    assert settle.status == SKIPPED
    assert "OPEN" in settle.detail
    assert _check(result, "stkpx_spotpx_consistency").status == SKIPPED
    assert _check(result, "split_registration").status == SKIPPED
    # a SKIPPED check never satisfies a PASS gate silently
    assert result.status == "PASS-WITH-SKIPS"


def test_stkpx_skips_but_settlement_fails_when_load_bars_none() -> None:
    # Sampler present (mechanism wired) but bars unavailable -> check 1 SKIPPED,
    # yet the debt is NOT closed, so check 2 FAILs rather than skipping.
    sample = _sample([("SPY", "2024-01-02", 100.0)])
    result = d5_recon.run(_ctx(smv_spot_sampler=lambda: sample, load_bars=None))
    assert _check(result, "stkpx_vs_massive_close").status == SKIPPED
    settle = _check(result, "settlement_basis_contract")
    assert settle.status == FAIL
    assert "n=0" in settle.measured
    # split_registration also skips (load_bars is None)
    assert _check(result, "split_registration").status == SKIPPED


# ---------------------------------------------------------------------------
# check 3 — split_registration PASS / FAIL / SKIP
# ---------------------------------------------------------------------------
def test_split_registration_fail_on_unregistered_jump() -> None:
    # A ~0.5 close jump with no registered action -> unregistered split.
    bars = _bars([("2024-03-01", "SPY", 240.0), ("2024-03-04", "SPY", 120.0)])
    sample = _sample([("SPY", "2024-03-01", 240.0), ("SPY", "2024-03-04", 120.0)])
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: sample,
            load_bars=_load_bars(bars),
            corpactions={"splits": _splits([])},
        )
    )
    split = _check(result, "split_registration")
    assert split.status == FAIL
    assert split.n_exceptions == 1
    split_rows = result.exceptions[result.exceptions["check_id"] == "split_registration"]
    assert len(split_rows) == 1
    assert split_rows.iloc[0]["ticker"] == "SPY"
    assert "ratio=" in split_rows.iloc[0]["key"]


def test_split_registration_pass_when_registered() -> None:
    bars = _bars([("2024-03-01", "SPY", 240.0), ("2024-03-04", "SPY", 120.0)])
    sample = _sample([("SPY", "2024-03-01", 240.0), ("SPY", "2024-03-04", 120.0)])
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: sample,
            load_bars=_load_bars(bars),
            corpactions={"splits": _splits([("SPY", "2024-03-04", 2.0)])},
        )
    )
    split = _check(result, "split_registration")
    assert split.status == PASS
    assert split.n_exceptions == 0


def test_split_registration_skips_when_corpactions_none() -> None:
    bars = _bars([("2024-03-01", "SPY", 240.0), ("2024-03-04", "SPY", 120.0)])
    sample = _sample([("SPY", "2024-03-01", 240.0), ("SPY", "2024-03-04", 120.0)])
    result = d5_recon.run(
        _ctx(smv_spot_sampler=lambda: sample, load_bars=_load_bars(bars), corpactions=None)
    )
    split = _check(result, "split_registration")
    assert split.status == SKIPPED
    assert "corpactions" in split.detail


def test_split_registration_skipped_when_no_bars_scanned() -> None:
    # LOW #9: zero bars scanned proves nothing — SKIPPED, never a vacuous PASS.
    # An empty sampler frame means run() never loads bars.
    result = d5_recon.run(
        _ctx(
            smv_spot_sampler=lambda: _sample([]),
            load_bars=_load_bars(_bars([("2024-01-02", "SPY", 100.0)])),
            corpactions={"splits": _splits([])},
        )
    )
    split = _check(result, "split_registration")
    assert split.status == SKIPPED
    assert "no bars scanned" in split.detail


def test_splits_to_actions_builds_registry() -> None:
    actions = d5_recon._splits_to_actions(_splits([("spy", "2024-03-04", 2.0)]), Split)
    assert actions == {"SPY": [Split("SPY", date(2024, 3, 4), 2.0)]}
    # a non-positive ratio row is dropped, not raised on
    assert d5_recon._splits_to_actions(_splits([("SPY", "2024-03-04", 0.0)]), Split) == {}


# ---------------------------------------------------------------------------
# check — stkpx_spotpx_consistency PASS / FAIL / SKIP (d4 directive)
# ---------------------------------------------------------------------------
def test_spotpx_consistency_pass() -> None:
    rows = [("SPY", f"2024-01-{d:02d}", 100.0, 100.0) for d in range(2, 12)]
    result = d5_recon.run(_ctx(smv_spot_sampler=lambda: _sample_spot(rows)))
    check = _check(result, "stkpx_spotpx_consistency")
    assert check.status == PASS
    assert check.n_exceptions == 0
    assert "n=10" in check.measured


def test_spotpx_consistency_fail_emits_exception_rows() -> None:
    # Nine identical rows + one 5% divergence -> p99 > 1% and one exception.
    rows = [("SPY", f"2024-01-{d:02d}", 100.0, 100.0) for d in range(2, 11)]
    rows.append(("SPY", "2024-01-11", 105.0, 100.0))
    result = d5_recon.run(_ctx(smv_spot_sampler=lambda: _sample_spot(rows)))
    check = _check(result, "stkpx_spotpx_consistency")
    assert check.status == FAIL
    assert check.n_exceptions == 1
    assert "defect" in check.detail
    spot_rows = result.exceptions[result.exceptions["check_id"] == "stkpx_spotpx_consistency"]
    assert len(spot_rows) == 1
    assert spot_rows.iloc[0]["ticker"] == "SPY"
    assert spot_rows.iloc[0]["date"] == "2024-01-11"
    assert "rel_diff=" in spot_rows.iloc[0]["key"]


def test_spotpx_consistency_nan_rows_dropped_and_counted() -> None:
    rows = [("SPY", f"2024-01-{d:02d}", 100.0, 100.0) for d in range(2, 11)]
    rows.append(("SPY", "2024-01-11", float("nan"), 100.0))
    result = d5_recon.run(_ctx(smv_spot_sampler=lambda: _sample_spot(rows)))
    check = _check(result, "stkpx_spotpx_consistency")
    assert check.status == PASS
    assert "n=9" in check.measured
    assert "n_excluded_nan=1" in check.measured


def test_spotpx_consistency_skipped_when_column_absent() -> None:
    # Sampler present but the raw source carries no spot_px column.
    sample = _sample([("SPY", "2024-01-02", 100.0)])
    result = d5_recon.run(_ctx(smv_spot_sampler=lambda: sample))
    check = _check(result, "stkpx_spotpx_consistency")
    assert check.status == SKIPPED
    assert "spot_px" in check.detail


# ---------------------------------------------------------------------------
# check — iv_surface_validation_appendix PASS / FAIL / SKIP
# ---------------------------------------------------------------------------
def _iv_report(passed: bool) -> dict:
    return {
        "passed": passed,
        "golden": {
            "SPY": {
                "columns": {
                    "atm_iv_30d": {"median_abs_diff": 0.0016, "pearson_r": 0.98, "passed": True},
                }
            }
        },
        "consistency": {"rates": {"atm_iv_30d_range_violation_rate": {"rate": 0.0}}},
    }


def test_iv_surface_appendix_pass_echoes_stats() -> None:
    result = d5_recon.run(_ctx(iv_surface_validation=_iv_report(True)))
    check = _check(result, "iv_surface_validation_appendix")
    assert check.status == PASS
    assert "verdict=PASS" in check.measured
    assert "atm_iv_30d" in check.measured


def test_iv_surface_appendix_fail_when_report_not_passed() -> None:
    result = d5_recon.run(_ctx(iv_surface_validation=_iv_report(False)))
    check = _check(result, "iv_surface_validation_appendix")
    assert check.status == FAIL
    assert "expected PASS" in check.detail


def test_iv_surface_appendix_pass_on_explicit_verdict_field() -> None:
    # The seam may carry an explicit 'verdict' string instead of 'passed'.
    result = d5_recon.run(_ctx(iv_surface_validation={"verdict": "PASS", "golden": {}}))
    assert _check(result, "iv_surface_validation_appendix").status == PASS


def test_iv_surface_appendix_skips_when_none() -> None:
    result = d5_recon.run(_ctx(iv_surface_validation=None))
    check = _check(result, "iv_surface_validation_appendix")
    assert check.status == SKIPPED
    assert "iv_surface_validation seam is None" in check.detail
