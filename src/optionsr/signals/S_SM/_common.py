"""Shared helpers for the S-SM feature compute function (f13).

UW returns ``/api/congress/recent-trades`` as a list of disclosure
records.  Each record carries:

  * ``transaction_date`` - actual trade date (ISO date).
  * ``reported_date`` (a.k.a. ``filed_at``) - STOCK Act filing date.
  * ``ticker`` - underlying ticker (or null for non-equity trades,
    which are dropped).
  * ``transaction_type`` - "Purchase", "Sale", "Exchange", "Sale
    (Partial)", ... mapped to a sign in :func:`sign_from_txn_type`.
  * ``amounts`` or ``amount`` - a dollar range string ("$1,001 -
    $15,000") or a midpoint string; :func:`parse_amount_dollars`
    normalises both to a float midpoint.
  * ``member_name`` (a.k.a. ``politician``) - the disclosing member.

§13 pitfall mapping for the compute layer:

  * #3 (politician trades as entry triggers): APPLIES.  We enforce
    the STOCK Act 45-calendar-day lag here by REQUIRING the caller to
    pass an ``as_of`` date and filtering out any trade whose
    ``reported_date`` is within 45 calendar days of ``as_of``.  This
    is the hard guard - downstream consumers can still misuse the
    feature, but they cannot accidentally consume un-lagged data.
  * #7 (never mix horizons): APPLIES.  Each call is a single ``as_of``
    snapshot; the function does not stitch across days.

Manual citations:
  * §12 (the 18 OptionsRR Signal Features)
  * Appendix E (UW congress field-name -> feature mapping)
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

__all__ = [
    "STOCK_ACT_LAG_DAYS",
    "extract_rows",
    "rows_to_frame",
    "sign_from_txn_type",
    "parse_amount_dollars",
    "apply_stock_act_lag",
    "select_top_leaders",
    "F_TXN_DATE",
    "F_REPORTED_DATE",
    "F_TICKER",
    "F_TXN_TYPE",
    "F_AMOUNT",
    "F_MEMBER",
    "F_SIGN",
    "F_DOLLARS",
]

# STOCK Act requires disclosure within 45 days; this is the floor of
# the lag we enforce.  Pitfall #3 says we must always wait at least
# this long before consuming a trade.
STOCK_ACT_LAG_DAYS: int = 45

# Field names we use internally.  rows_to_frame maps the various UW
# field aliases onto these canonical names.
F_TXN_DATE = "transaction_date"
F_REPORTED_DATE = "reported_date"
F_TICKER = "ticker"
F_TXN_TYPE = "transaction_type"
F_AMOUNT = "amount"           # raw string from UW
F_MEMBER = "member_name"
F_SIGN = "txn_sign"           # derived: +1 for purchase, -1 for sale, 0 for exchange/unknown
F_DOLLARS = "amount_dollars"  # derived: midpoint dollar value of the range

# Aliases UW has used for the same logical field across schema versions.
_TXN_DATE_ALIASES = ("transaction_date", "txn_date", "trade_date")
_REPORTED_DATE_ALIASES = ("reported_date", "filed_at", "disclosure_date", "report_date")
_TICKER_ALIASES = ("ticker", "symbol")
_TXN_TYPE_ALIASES = ("transaction_type", "txn_type", "type")
_AMOUNT_ALIASES = ("amount", "amounts", "value_range")
_MEMBER_ALIASES = ("member_name", "politician", "member", "name")


def extract_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the list under ``payload['data']`` or raise ValueError."""
    if "data" not in payload:
        raise ValueError(
            f"UW payload missing 'data' key; got keys={sorted(payload)}"
        )
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError(
            f"UW payload['data'] must be a list, got {type(rows).__name__}"
        )
    return rows


def sign_from_txn_type(txn_type: str | None) -> int:
    """Return +1 for purchases, -1 for sales, 0 for unknown / exchange.

    UW transaction-type strings observed: ``Purchase``, ``Sale``,
    ``Sale (Full)``, ``Sale (Partial)``, ``Exchange``, ``Receive``.
    Anything starting with "Purchase" is +1, anything starting with
    "Sale" is -1; everything else is 0 so it contributes neither
    direction.
    """
    if not txn_type:
        return 0
    norm = txn_type.strip().lower()
    if norm.startswith("purchase"):
        return 1
    if norm.startswith("sale"):
        return -1
    return 0


_AMOUNT_RE = re.compile(r"\$?\s*([\d,]+(?:\.\d+)?)")


def parse_amount_dollars(amount: Any) -> float:
    """Return the midpoint dollar value of a UW amount field.

    Handles four cases:
      * ``None`` / empty           -> NaN
      * ``int`` / ``float``        -> that value
      * ``"$X - $Y"`` range string -> (X + Y) / 2
      * ``"$X"`` single value      -> X

    All commas are stripped.  Anything unparseable returns NaN.
    """
    if amount is None:
        return math.nan
    if isinstance(amount, int | float) and not (
        isinstance(amount, float) and math.isnan(amount)
    ):
        return float(amount)
    if not isinstance(amount, str) or not amount.strip():
        return math.nan
    matches = _AMOUNT_RE.findall(amount)
    if not matches:
        return math.nan
    nums = [float(m.replace(",", "")) for m in matches]
    return float(sum(nums) / len(nums))


def rows_to_frame(payload: dict[str, Any]) -> pd.DataFrame:
    """Return a typed DataFrame of congressional trade disclosures.

    Columns (canonical names):
        * ``transaction_date`` (date)
        * ``reported_date``    (date)
        * ``ticker``           (str, uppercased; rows with null ticker dropped)
        * ``transaction_type`` (str)
        * ``amount``           (raw str / None)
        * ``member_name``      (str)
        * ``txn_sign``         (int -1/0/+1, derived)
        * ``amount_dollars``   (float, derived midpoint)

    Missing ``data`` raises ValueError.  Empty list returns an empty
    DataFrame with the canonical columns (an empty filing day is a
    valid normal-state result, not a schema bug).
    """
    rows = extract_rows(payload)

    canonical_cols = [
        F_TXN_DATE,
        F_REPORTED_DATE,
        F_TICKER,
        F_TXN_TYPE,
        F_AMOUNT,
        F_MEMBER,
        F_SIGN,
        F_DOLLARS,
    ]
    if not rows:
        return pd.DataFrame({c: [] for c in canonical_cols})

    def _pick(row: dict, aliases: tuple[str, ...]) -> Any:
        for a in aliases:
            if a in row and row[a] is not None:
                return row[a]
        return None

    records = []
    for row in rows:
        ticker = _pick(row, _TICKER_ALIASES)
        if ticker is None:
            continue  # non-equity (e.g. treasury, crypto) - skip
        records.append(
            {
                F_TXN_DATE: _pick(row, _TXN_DATE_ALIASES),
                F_REPORTED_DATE: _pick(row, _REPORTED_DATE_ALIASES),
                F_TICKER: str(ticker).upper(),
                F_TXN_TYPE: _pick(row, _TXN_TYPE_ALIASES),
                F_AMOUNT: _pick(row, _AMOUNT_ALIASES),
                F_MEMBER: _pick(row, _MEMBER_ALIASES),
            }
        )

    if not records:
        return pd.DataFrame({c: [] for c in canonical_cols})

    frame = pd.DataFrame(records)

    # Coerce to ``datetime.date`` objects.  We force ``object`` dtype so a
    # column of all-``NaT`` does not remain ``datetime64[ns]`` (which would
    # then refuse comparison against a plain ``datetime.date`` cutoff in
    # ``apply_stock_act_lag``).
    frame[F_TXN_DATE] = (
        pd.to_datetime(frame[F_TXN_DATE], errors="coerce").dt.date.astype(object)
    )
    frame[F_REPORTED_DATE] = (
        pd.to_datetime(frame[F_REPORTED_DATE], errors="coerce")
        .dt.date.astype(object)
    )

    frame[F_SIGN] = frame[F_TXN_TYPE].map(sign_from_txn_type).astype(int)
    frame[F_DOLLARS] = frame[F_AMOUNT].map(parse_amount_dollars).astype(float)

    return frame[canonical_cols].reset_index(drop=True)


def apply_stock_act_lag(
    frame: pd.DataFrame, *, as_of: date, lag_days: int = STOCK_ACT_LAG_DAYS
) -> pd.DataFrame:
    """Drop rows whose ``reported_date`` is within ``lag_days`` of ``as_of``.

    The pitfall #3 enforcement point.  Rows with a missing
    ``reported_date`` are dropped (we cannot prove the lag was
    respected).  Returns a new frame; does not mutate ``frame``.
    """
    if frame.empty:
        return frame.copy()

    cutoff = as_of - timedelta(days=lag_days)
    reported = frame[F_REPORTED_DATE]
    # Drop missing reported dates (cannot verify the lag).
    mask = reported.notna() & (reported <= cutoff)
    return frame.loc[mask].reset_index(drop=True)


def select_top_leaders(
    frame: pd.DataFrame, *, top_n: int = 10
) -> pd.DataFrame:
    """Filter ``frame`` to trades by the top-``top_n`` most-active members.

    "Most active" is measured by raw trade count over the window in
    ``frame``.  Returns a new frame.  If fewer than ``top_n`` unique
    members are present, returns all of them (no padding).
    """
    if frame.empty:
        return frame.copy()
    counts = frame[F_MEMBER].value_counts()
    leaders = list(counts.head(top_n).index)
    return frame.loc[frame[F_MEMBER].isin(leaders)].reset_index(drop=True)


def normalise_as_of(as_of: date | datetime | str) -> date:
    """Return ``as_of`` as a ``datetime.date``.

    Accepts ``date``, ``datetime``, or ISO date string.
    """
    if isinstance(as_of, datetime):
        return as_of.date()
    if isinstance(as_of, date):
        return as_of
    return date.fromisoformat(str(as_of))
