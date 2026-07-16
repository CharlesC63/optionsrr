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


def _bars_panel(
    rows: list[tuple[str, str]],
    *,
    int_volume: bool = False,
    drop_col: str | None = None,
) -> pd.DataFrame:
    """Reader-surface bars panel: BAR_VALUE_COLUMNS, (trade_date,ticker) index.

    ``volume`` is float64 BY DESIGN (fractional shares); ``int_volume=True``
    simulates a partition produced by a different (int-truncating) writer.
    """
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk in rows], names=["trade_date", "ticker"]
    )
    n = len(rows)
    df = pd.DataFrame(
        {
            "open": [99.5] * n,
            "high": [101.0] * n,
            "low": [98.0] * n,
            "close": [100.0] * n,
            "volume": [3021599.511468] * n,  # fractional — float64 on disk
            "transactions": [5000] * n,
            "window_start_ns": [1_704_205_800_000_000_000] * n,
        },
        index=idx,
    )
    if int_volume:  # a different writer truncated fractional shares to int
        df["volume"] = df["volume"].astype("int64")
    if drop_col:
        df = df.drop(columns=[drop_col])
    return df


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
        "schema_conformance_bars",
        "schema_conformance_strikes",
        "schema_conformance_iv_surface",
        "identity_nonnull",
        "bars_namespace_collisions",
    }
    # each threshold carries a rationale (declared before the run)
    assert all(t.rationale for t in THRESHOLDS)


# ---------------------------------------------------------------------------
# all-PASS path
# ---------------------------------------------------------------------------
def test_all_checks_pass_on_clean_lake() -> None:
    result = run(
        _ctx(
            trading_sessions=lambda s, e: [date(2024, 1, 2), date(2024, 1, 3)],
            raw_day_verbatim_tickers=lambda day: {"SPY", "AAPL"},
        )
    )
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
# check 3 — bars schema conformance (BARS_SCHEMA reader surface)
# ---------------------------------------------------------------------------
def test_bars_schema_passes_on_conformant_panel() -> None:
    check = _by_id(run(_ctx()))["schema_conformance_bars"]
    assert check.status == "PASS"
    assert check.n_exceptions == 0
    assert "0 column/dtype violation(s)" in check.measured


def test_bars_schema_int_volume_fails() -> None:
    # volume is float64 BY DESIGN (fractional shares); an int64 volume means a
    # different writer produced the partition — hard FAIL, not a family pass.
    panel = _bars_panel([("2024-01-02", "SPY"), ("2024-01-03", "SPY")], int_volume=True)
    result = run(_ctx(load_bars=_make_load_bars(panel)))
    check = _by_id(result)["schema_conformance_bars"]
    assert check.status == "FAIL"
    assert check.n_exceptions == 1
    exc = result.exceptions
    bars = exc[exc["check_id"] == "schema_conformance_bars"]
    assert len(bars) == 1
    assert bars.iloc[0]["dataset"] == "bars"
    assert bars.iloc[0]["key"] == "volume"
    assert "int64" in bars.iloc[0]["detail"]
    assert "float family" in bars.iloc[0]["detail"]


def test_bars_schema_missing_value_column_fails() -> None:
    panel = _bars_panel([("2024-01-02", "SPY")], drop_col="window_start_ns")
    result = run(_ctx(load_bars=_make_load_bars(panel)))
    check = _by_id(result)["schema_conformance_bars"]
    assert check.status == "FAIL"
    bars = result.exceptions
    bars = bars[bars["check_id"] == "schema_conformance_bars"]
    assert set(bars["key"]) == {"window_start_ns"}
    assert "absent" in bars.iloc[0]["detail"]


def test_bars_schema_identity_present_after_index_promotion() -> None:
    # trade_date/ticker arrive as the panel index; promotion must satisfy the
    # identity-presence half of the check (the default panel is index-keyed).
    result = run(_ctx())
    bars = result.exceptions
    bars = bars[bars["check_id"] == "schema_conformance_bars"]
    assert len(bars) == 0
    assert _by_id(result)["schema_conformance_bars"].status == "PASS"


def test_bars_schema_skipped_when_load_bars_none() -> None:
    check = _by_id(run(_ctx(load_bars=None)))["schema_conformance_bars"]
    assert check.status == "SKIPPED"
    assert "load_bars" in check.detail


def test_bars_schema_skipped_when_no_tickers() -> None:
    check = _by_id(run(_ctx(strikes_manifest=None)))["schema_conformance_bars"]
    assert check.status == "SKIPPED"
    assert "ticker" in check.detail


def test_bars_schema_skipped_when_panel_empty() -> None:
    empty = _bars_panel([]).iloc[0:0]
    check = _by_id(run(_ctx(load_bars=_make_load_bars(empty))))["schema_conformance_bars"]
    assert check.status == "SKIPPED"
    assert "no rows" in check.detail


# ---------------------------------------------------------------------------
# check 4 — strikes schema conformance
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
# check 5 — iv_surface schema conformance (presence-only)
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
    # strikes + bars (pk & schema) + identity pass; only iv_surface skipped
    # -> PASS-WITH-SKIPS
    assert result.status == "PASS-WITH-SKIPS"


# ---------------------------------------------------------------------------
# check 6 — identity non-null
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


# --- check 7: bars_namespace_collisions --------------------------------------
def test_namespace_collisions_skipped_without_seam() -> None:
    result = run(_ctx())  # default ctx has no raw_day_verbatim_tickers
    check = _by_id(result)["bars_namespace_collisions"]
    assert check.status == "SKIPPED"
    assert "raw_day_verbatim_tickers" in check.detail


def test_namespace_collisions_pass_on_disjoint_folds() -> None:
    result = run(
        _ctx(
            trading_sessions=lambda s, e: [date(2024, 1, 2), date(2024, 1, 3)],
            raw_day_verbatim_tickers=lambda day: {"AAPL", "BRK.B", "CpK"},
        )
    )
    check = _by_id(result)["bars_namespace_collisions"]
    # CpK is a marker name: excluded by the D-1 ingest contract (and no
    # verbatim CPK coexists anyway) -> no collision; exclusion is measured.
    assert check.status == "PASS"
    assert check.n_exceptions == 0
    assert "2 marker name(s) excluded by the D-1 ingest contract" in check.measured


def test_namespace_collisions_marker_fold_passes_with_excluded_count() -> None:
    # D-1 re-scope (operator decision 2026-07-15, P15_RUN2_TRIAGE.md): the
    # run-1/run-2 marker class — CpK (Citigroup pref K) folding onto CPK
    # (Chesapeake Utilities) — is now EXCLUDED at the ingest seam, so the
    # check verifies the INGESTED namespace and PASSes, counting the marker
    # name in measured instead of failing.
    result = run(
        _ctx(
            trading_sessions=lambda s, e: [date(2024, 1, 2)],
            raw_day_verbatim_tickers=lambda day: {"CpK", "CPK", "AAPL"},
        )
    )
    check = _by_id(result)["bars_namespace_collisions"]
    assert check.status == "PASS"
    assert check.n_exceptions == 0
    assert "0 ingestible-namespace collision(s)" in check.measured
    assert "1 marker name(s) excluded by the D-1 ingest contract" in check.measured


def test_namespace_collisions_fail_on_two_ingestible_names() -> None:
    # Two INGESTIBLE (all-uppercase) verbatim names folding to one by-ticker
    # key — the future slash-mapping collision class — must still FAIL: the
    # D-1 marker exclusion cannot repair it.
    result = run(
        _ctx(
            trading_sessions=lambda s, e: [date(2024, 1, 2)],
            raw_day_verbatim_tickers=lambda day: {"ABR/PD", "ABR-PD", "AAPL"},
        )
    )
    check = _by_id(result)["bars_namespace_collisions"]
    assert check.status == "FAIL"
    exc = result.exceptions
    row = exc[exc["check_id"] == "bars_namespace_collisions"].iloc[0]
    assert row["key"] == "namespace_collision"
    assert row["ticker"] == "ABR-PD"
    assert "ABR/PD" in row["detail"] and "ABR-PD" in row["detail"]


def test_namespace_collisions_absent_day_file_fails() -> None:
    result = run(
        _ctx(
            trading_sessions=lambda s, e: [date(2024, 1, 2)],
            raw_day_verbatim_tickers=lambda day: None,
        )
    )
    check = _by_id(result)["bars_namespace_collisions"]
    assert check.status == "FAIL"
    exc = result.exceptions
    row = exc[exc["check_id"] == "bars_namespace_collisions"].iloc[0]
    assert row["key"] == "raw_day_file_absent"
