"""Hermetic tests for the d2_integrity audit dimension.

Seams are injected as plain lambdas returning small in-memory fixtures — no S3,
no network. Every check is exercised on its PASS, FAIL (with exception rows),
and SKIPPED paths.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.audit.d2_integrity import DIMENSION, THRESHOLDS, run
from optionsr.data.audit.types import AuditContext


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
def _manifest(tickers: tuple[str, ...] = ("SPY",)) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": list(tickers),
            "yyyy": [2024] * len(tickers),
            "mm": [1] * len(tickers),
            "n_days": [21] * len(tickers),
            "n_rows": [1000] * len(tickers),
        }
    )


def _strikes(
    ticker: str = "SPY",
    *,
    dup_pk: bool = False,
    bad_dtype: bool = False,
    drop_col: str | None = None,
    null_ticker: bool = False,
) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "trade_date": ["2024-01-02", "2024-01-02", "2024-01-03"],
            "ticker": [ticker] * 3,
            "expir_date": ["2024-02-16"] * 3,
            "strike": [100.0, 105.0, 100.0],
            "option_type": ["C", "P", "C"],
            "bid": [1.0, 2.0, 1.1],
            "ask": [1.1, 2.1, 1.2],
            "mid_iv": [0.20, 0.21, 0.20],
            "delta": [0.50, -0.40, 0.51],
            "gamma": [0.01, 0.01, 0.01],
            "theta": [-0.02, -0.02, -0.02],
            "vega": [0.10, 0.10, 0.10],
            "open_interest": [10, 20, 15],
            "volume": [100, 200, 150],
        }
    )
    if dup_pk:  # exact PK duplicate of row 0
        df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    if bad_dtype:  # strike must be float; make it a string
        df["strike"] = df["strike"].astype(str)
    if drop_col:
        df = df.drop(columns=[drop_col])
    if null_ticker:
        df.loc[0, "ticker"] = None
    return df


def _iv_surface(ticker: str = "SPY", *, drop_col: str | None = None) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "trade_date": ["2024-01-02", "2024-01-03"],
            "ticker": [ticker] * 2,
            "atm_iv_30d": [0.20, 0.21],
            "atm_iv_60d": [0.22, 0.23],
            "atm_iv_90d": [0.24, 0.25],
            "skew_30d": [0.01, 0.02],
            "term_slope_30_90": [0.03, 0.04],
            "iv_pctile_1y": [50.0, 55.0],
            "n_expiries_used_30d": [3, 3],
            "atm_support_30d": [5, 5],
        }
    )
    if drop_col:
        df = df.drop(columns=[drop_col])
    return df


def _bars_panel(rows: list[tuple[str, str]]) -> pd.DataFrame:
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk in rows], names=["trade_date", "ticker"]
    )
    return pd.DataFrame({"close": [100.0] * len(rows), "volume": [1000] * len(rows)}, index=idx)


def _make_load_iv(strikes: pd.DataFrame | None, iv_surface: pd.DataFrame | None):
    def load_iv(ticker: str, dataset: str, *, start: date, end: date) -> pd.DataFrame:
        if dataset == "strikes":
            return strikes if strikes is not None else pd.DataFrame()
        if dataset == "iv_surface":
            return iv_surface if iv_surface is not None else pd.DataFrame()
        return pd.DataFrame()

    return load_iv


def _make_load_bars(panel: pd.DataFrame):
    def load_bars(tickers, *, start: date, end: date) -> pd.DataFrame:
        return panel

    return load_bars


def _ctx(**overrides) -> AuditContext:
    base = dict(
        as_of="2026-07-12",
        start=date(2024, 1, 1),
        end=date(2024, 1, 31),
        out_dir=Path("."),
        trading_sessions=lambda s, e: [],
        strikes_manifest=_manifest(),
        load_iv=_make_load_iv(_strikes(), _iv_surface()),
        load_bars=_make_load_bars(_bars_panel([("2024-01-02", "SPY"), ("2024-01-03", "SPY")])),
    )
    base.update(overrides)
    return AuditContext(**base)  # type: ignore[arg-type]


def _by_id(result) -> dict[str, object]:
    return {c.check_id: c for c in result.checks}


# ---------------------------------------------------------------------------
# threshold contract
# ---------------------------------------------------------------------------
def test_thresholds_are_predeclared_and_cover_every_check() -> None:
    ids = {t.check_id for t in THRESHOLDS}
    assert ids == {
        "strikes_pk_uniqueness",
        "bars_pk_uniqueness",
        "schema_conformance_strikes",
        "schema_conformance_iv_surface",
        "identity_nonnull",
    }
    # each threshold carries a rationale (declared before the run)
    assert all(t.rationale for t in THRESHOLDS)


# ---------------------------------------------------------------------------
# all-PASS path
# ---------------------------------------------------------------------------
def test_all_checks_pass_on_clean_lake() -> None:
    result = run(_ctx())
    assert result.dimension == DIMENSION
    assert result.status == "PASS"
    checks = _by_id(result)
    assert all(c.status == "PASS" for c in checks.values())
    assert len(result.exceptions) == 0
    # measured is what was computed, not the threshold
    assert "0 duplicate PK rows" in checks["strikes_pk_uniqueness"].measured


# ---------------------------------------------------------------------------
# check 1 — strikes PK uniqueness
# ---------------------------------------------------------------------------
def test_strikes_pk_duplicate_fails_with_exception_row() -> None:
    ctx = _ctx(load_iv=_make_load_iv(_strikes(dup_pk=True), _iv_surface()))
    result = run(ctx)
    check = _by_id(result)["strikes_pk_uniqueness"]
    assert check.status == "FAIL"
    assert check.n_exceptions == 1
    exc = result.exceptions
    strikes_pk = exc[exc["check_id"] == "strikes_pk_uniqueness"]
    assert len(strikes_pk) == 1
    assert strikes_pk.iloc[0]["dataset"] == "strikes"
    assert "primary key" in strikes_pk.iloc[0]["detail"]


def test_strikes_pk_skipped_when_load_iv_none() -> None:
    result = run(_ctx(load_iv=None))
    check = _by_id(result)["strikes_pk_uniqueness"]
    assert check.status == "SKIPPED"
    assert "load_iv" in check.detail


def test_strikes_pk_skipped_when_no_manifest() -> None:
    result = run(_ctx(strikes_manifest=None))
    check = _by_id(result)["strikes_pk_uniqueness"]
    assert check.status == "SKIPPED"
    assert "manifest" in check.detail


def test_strikes_pk_skipped_when_partition_empty() -> None:
    ctx = _ctx(load_iv=_make_load_iv(None, _iv_surface()))
    check = _by_id(run(ctx))["strikes_pk_uniqueness"]
    assert check.status == "SKIPPED"
    assert "no rows" in check.detail


# ---------------------------------------------------------------------------
# check 2 — bars PK uniqueness
# ---------------------------------------------------------------------------
def test_bars_pk_duplicate_fails_with_exception_row() -> None:
    panel = _bars_panel([("2024-01-02", "SPY"), ("2024-01-02", "SPY")])
    result = run(_ctx(load_bars=_make_load_bars(panel)))
    check = _by_id(result)["bars_pk_uniqueness"]
    assert check.status == "FAIL"
    assert check.n_exceptions == 1
    exc = result.exceptions
    bars = exc[exc["check_id"] == "bars_pk_uniqueness"]
    assert bars.iloc[0]["dataset"] == "bars"
    assert bars.iloc[0]["ticker"] == "SPY"


def test_bars_pk_skipped_when_load_bars_none() -> None:
    check = _by_id(run(_ctx(load_bars=None)))["bars_pk_uniqueness"]
    assert check.status == "SKIPPED"
    assert "load_bars" in check.detail


def test_bars_pk_skipped_when_no_tickers() -> None:
    # No manifest -> no sampled tickers -> the bars panel cannot be sampled.
    check = _by_id(run(_ctx(strikes_manifest=None)))["bars_pk_uniqueness"]
    assert check.status == "SKIPPED"
    assert "ticker" in check.detail


def test_bars_pk_skipped_when_panel_empty() -> None:
    empty = _bars_panel([]).iloc[0:0]
    check = _by_id(run(_ctx(load_bars=_make_load_bars(empty))))["bars_pk_uniqueness"]
    assert check.status == "SKIPPED"
    assert "no rows" in check.detail


# ---------------------------------------------------------------------------
# check 3 — strikes schema conformance
# ---------------------------------------------------------------------------
def test_schema_strikes_bad_dtype_fails() -> None:
    ctx = _ctx(load_iv=_make_load_iv(_strikes(bad_dtype=True), _iv_surface()))
    result = run(ctx)
    check = _by_id(result)["schema_conformance_strikes"]
    assert check.status == "FAIL"
    assert check.n_exceptions == 1
    exc = result.exceptions
    schema = exc[exc["check_id"] == "schema_conformance_strikes"]
    assert schema.iloc[0]["key"] == "strike"
    assert "float family" in schema.iloc[0]["detail"]


def test_schema_strikes_missing_column_fails() -> None:
    ctx = _ctx(load_iv=_make_load_iv(_strikes(drop_col="vega"), _iv_surface()))
    result = run(ctx)
    check = _by_id(result)["schema_conformance_strikes"]
    assert check.status == "FAIL"
    schema = result.exceptions
    schema = schema[schema["check_id"] == "schema_conformance_strikes"]
    assert set(schema["key"]) == {"vega"}
    assert "absent" in schema.iloc[0]["detail"]


def test_schema_strikes_skipped_when_load_iv_none() -> None:
    check = _by_id(run(_ctx(load_iv=None)))["schema_conformance_strikes"]
    assert check.status == "SKIPPED"


# ---------------------------------------------------------------------------
# check 4 — iv_surface schema conformance (presence-only)
# ---------------------------------------------------------------------------
def test_iv_surface_missing_column_fails() -> None:
    ctx = _ctx(load_iv=_make_load_iv(_strikes(), _iv_surface(drop_col="skew_30d")))
    result = run(ctx)
    check = _by_id(result)["schema_conformance_iv_surface"]
    assert check.status == "FAIL"
    exc = result.exceptions
    iv = exc[exc["check_id"] == "schema_conformance_iv_surface"]
    assert set(iv["key"]) == {"skew_30d"}


def test_iv_surface_skipped_when_load_returns_nothing() -> None:
    # iv_surface derivation in flight -> loader returns an empty frame.
    ctx = _ctx(load_iv=_make_load_iv(_strikes(), None))
    check = _by_id(run(ctx))["schema_conformance_iv_surface"]
    assert check.status == "SKIPPED"
    assert "derivation in flight" in check.detail


def test_iv_surface_skipped_when_load_iv_none() -> None:
    check = _by_id(run(_ctx(load_iv=None)))["schema_conformance_iv_surface"]
    assert check.status == "SKIPPED"


def test_iv_surface_skips_do_not_fail_overall_but_mark_with_skips() -> None:
    ctx = _ctx(load_iv=_make_load_iv(_strikes(), None))
    result = run(ctx)
    # strikes + bars + identity pass; only iv_surface skipped -> PASS-WITH-SKIPS
    assert result.status == "PASS-WITH-SKIPS"


# ---------------------------------------------------------------------------
# check 5 — identity non-null
# ---------------------------------------------------------------------------
def test_identity_nonnull_fails_on_null_ticker() -> None:
    ctx = _ctx(load_iv=_make_load_iv(_strikes(null_ticker=True), _iv_surface()))
    result = run(ctx)
    check = _by_id(result)["identity_nonnull"]
    assert check.status == "FAIL"
    exc = result.exceptions
    ident = exc[exc["check_id"] == "identity_nonnull"]
    assert (ident["dataset"] == "strikes").any()
    assert "ticker" in ident.iloc[0]["detail"]


def test_identity_nonnull_passes_when_clean() -> None:
    check = _by_id(run(_ctx()))["identity_nonnull"]
    assert check.status == "PASS"
    assert check.measured.startswith("max identity null rate 0.0000")


def test_identity_nonnull_skipped_when_no_frames() -> None:
    # Both loaders None and no manifest -> nothing gets sampled anywhere.
    result = run(_ctx(load_iv=None, load_bars=None, strikes_manifest=None))
    check = _by_id(result)["identity_nonnull"]
    assert check.status == "SKIPPED"
    assert "no sampled frames" in check.detail
