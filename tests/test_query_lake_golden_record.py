"""Per LOCK-045 §6.5 and K39: assert facade derivations match ORATS-native within tolerance.

While the fixture holds only synthetic placeholders (source_endpoint ==
'PLACEHOLDER'), the parametrized test is SKIPPED. The operator populates real
ORATS-native rows via a replacement for tests/golden/_generate_placeholder.py
(charter §4.2), at which point this test activates automatically.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.data import QueryLake

FIXTURE = Path(__file__).parent / "golden" / "query_lake_reference.parquet"

TOLERANCES = {
    "iv30d": ("absolute", 0.5),  # vol points
    "iv60d": ("absolute", 0.5),
    "iv90d": ("absolute", 0.5),
    "or_fcst_20d": ("absolute", 0.75),
    "slope_30d": ("relative", 0.05),
    "deriv_30d": ("relative", 0.05),
    "contango": ("absolute", 0.02),
    "iv_rank_1y": ("absolute", 0.02),
}


def _real_fixture_present() -> bool:
    if not FIXTURE.exists():
        return False
    df = pd.read_parquet(FIXTURE)
    return bool((df["source_endpoint"] != "PLACEHOLDER").any())


def _load_real_rows() -> list[dict]:
    """Return only the non-placeholder rows (empty until operator populates real data).

    Defined explicitly because the charter §4.3 template referenced it without
    a body. Called at collection time by @pytest.mark.parametrize; must be
    import-safe (return [] rather than raise) so collection never errors.
    """
    if not FIXTURE.exists():
        return []
    df = pd.read_parquet(FIXTURE)
    df = df[df["source_endpoint"] != "PLACEHOLDER"]
    return df.to_dict("records")


def _coerce_trade_date(value) -> date:
    if isinstance(value, date):
        return value
    return pd.Timestamp(value).date()


def _compute(lake: QueryLake, helper_name: str, ticker: str, trade_date: date) -> float:
    """Dispatch a tolerance key to the corresponding QueryLake call.

    slope/deriv are per-expiry (require a dte); the golden fixture pins the 30d
    column, so call them with dte=30.
    """
    if helper_name in ("slope_30d", "deriv_30d"):
        method = helper_name.split("_30d")[0]
        return getattr(lake, method)(ticker, trade_date, 30)
    return getattr(lake, helper_name)(ticker, trade_date)


@pytest.mark.skipif(
    not _real_fixture_present(),
    reason="Golden-record fixture contains only placeholders; operator must populate "
    "real ORATS values via tests/golden/_generate_placeholder.py replacement.",
)
@pytest.mark.parametrize(
    "row", _load_real_rows(), ids=lambda r: f"{r['ticker']}@{r['trade_date']}"
)
def test_helper_matches_native(row):
    lake = QueryLake()
    trade_date = _coerce_trade_date(row["trade_date"])
    for helper_name, (mode, tol) in TOLERANCES.items():
        computed = _compute(lake, helper_name, row["ticker"], trade_date)
        native = row[f"{helper_name}_native"]
        if mode == "absolute":
            assert abs(computed - native) <= tol, (
                f"{helper_name} for {row['ticker']} @ {row['trade_date']}: "
                f"computed {computed}, native {native}, tolerance ±{tol} abs"
            )
        else:  # relative
            assert abs(computed - native) / abs(native) <= tol, (
                f"{helper_name} for {row['ticker']} @ {row['trade_date']}: "
                f"computed {computed}, native {native}, tolerance ±{tol * 100}% rel"
            )


def test_fixture_schema_matches_lock_045():
    """Fixture must carry the charter §4.1 columns even while placeholder-only."""
    df = pd.read_parquet(FIXTURE)
    expected = {
        "ticker",
        "trade_date",
        "iv30d_native",
        "iv60d_native",
        "iv90d_native",
        "or_fcst_20d_native",
        "slope_30d_native",
        "deriv_30d_native",
        "contango_native",
        "iv_rank_1y_native",
        "source_endpoint",
        "source_captured_at",
    }
    assert set(df.columns) == expected
