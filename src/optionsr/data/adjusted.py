"""Split-adjusted OHLCV — the canonical *adjusted* read path (PR-Data-Split-Adjustment).

Both data vendors carry genuine raw market prices straight through share
splits; nothing in the ingest pipeline adjusts for them. A 2:1 forward split
therefore shows up as a one-day ~-50% "return" that silently poisons every
return, every EMA/indicator (an EMA-89 carries the shock for months), every
triple-barrier label (a fake stop-loss touch on the split day), and every
benchmark spanning the date. This module fixes that at the read layer.

RAW vs ADJUSTED — the contract (read this before wiring a caller)
================================================================
There are two legitimate price series, and they are NOT interchangeable:

* **ADJUSTED** (this module, :func:`load_adjusted_ohlcv`). Back-adjusted so the
  series is continuous across each split. **Everything that compares prices
  across time uses ADJUSTED**: indicators, triple-barrier labels, realized
  returns, regime stacks, and long-only benchmarks. Using the raw series here
  injects a fake ±50% shock.

* **RAW** (:func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`).
  The contemporaneous market print. **Option simulations keep RAW spot**,
  because they price against **raw, contemporaneous option chains** (strike,
  bid/ask, delta are all quoted on the pre-split scale on a pre-split date).
  Back-adjusting the spot but not the strikes would corrupt every moneyness and
  break the sim. So an option sim's underlying loader must read the RAW panel,
  *not* this one — even inside a pipeline whose labels/features use ADJUSTED.

A back-adjustment is *anchored to the most recent scale*: prices on and after
the latest split are unchanged; only history before each split is rescaled.
This means today's prices/levels are unaffected, so live thresholds and the
option sim's raw spot stay correct.

This module deliberately covers **splits only**. Dividends are a separate,
explicitly-deferred decision (no total-return adjustment here); see
PR-Data-Split-Adjustment F3.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import logging
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

try:
    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
        MassiveLoadError,
        load_massive_panel,
    )
except ModuleNotFoundError:
    # strategy_005 was archaeologized out of src/ (optionsr_logs/archaeology/
    # strategy_005/); its legacy REST-lake loader targeted the DELETED
    # pre-LOCK-045 bucket and has no successor here. The split/corp-action
    # surface of this module (Split, SPLIT_RATIO_BANDS,
    # detect_unregistered_splits, load_corporate_actions) never needed it, so
    # keep the module importable and fail LOUD at CALL time only — never a
    # silent empty-frame fallback. Current bars come from
    # optionsr.data.massive_bars_lake.load_raw_bars.
    class MassiveLoadError(RuntimeError):  # type: ignore[no-redef]
        """Legacy massive_loader unavailable (strategy_005 archaeologized)."""

    def load_massive_panel(*args: object, **kwargs: object) -> pd.DataFrame:  # type: ignore[misc]
        raise MassiveLoadError(
            "optionsr.strategies.strategy_005_vrp_ic_index.massive_loader was "
            "archaeologized (optionsr_logs/archaeology/strategy_005/) and its "
            "legacy REST lake bucket is deleted; load RAW bars via "
            "optionsr.data.massive_bars_lake.load_raw_bars instead"
        )


__all__ = [
    "DEFAULT_ACTIONS_PATH",
    "SPLIT_RATIO_BANDS",
    "MassiveLoadError",
    "Split",
    "SplitBand",
    "UnregisteredSplit",
    "UnregisteredSplitError",
    "back_adjust_panel",
    "detect_unregistered_splits",
    "load_adjusted_ohlcv",
    "load_corporate_actions",
    "load_massive_panel",
]

LOGGER = logging.getLogger("optionsr.data.adjusted")

# Repo-root-relative default (src/optionsr/data/adjusted.py → parents[3] = root).
_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ACTIONS_PATH = _REPO_ROOT / "config" / "corporate_actions.yaml"

# Price-like columns rescale by the price factor; volume forward-adjusts by the
# share factor; n_trades is a count (not share-denominated) → untouched.
_PRICE_COLS: tuple[str, ...] = ("open", "high", "low", "close", "vwap")
_VOLUME_COLS: tuple[str, ...] = ("volume",)


# --- corporate-actions table -------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Split:
    """One share split. ``ratio`` = new_shares : old_shares (2:1 forward → 2.0)."""

    ticker: str
    ex_date: dt.date
    ratio: float

    def __post_init__(self) -> None:
        if self.ratio <= 0:
            raise ValueError(f"split ratio must be > 0, got {self.ratio} for {self.ticker}")


def _coerce_date(value: object) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        return dt.date.fromisoformat(value)
    raise TypeError(f"un-parseable ex_date: {value!r}")


def load_corporate_actions(
    path: Path | str = DEFAULT_ACTIONS_PATH,
) -> dict[str, list[Split]]:
    """Parse ``corporate_actions.yaml`` → ``{TICKER: [Split, ...]}`` (per-ticker, sorted).

    Returns an empty mapping if the file is absent or carries no ``splits``.
    """
    path = Path(path)
    if not path.is_file():
        LOGGER.warning("corporate-actions file not found at %s — no adjustments applied", path)
        return {}
    doc = yaml.safe_load(path.read_text()) or {}
    out: dict[str, list[Split]] = {}
    for raw in doc.get("splits", []) or []:
        sp = Split(
            ticker=str(raw["ticker"]).upper(),
            ex_date=_coerce_date(raw["ex_date"]),
            ratio=float(raw["ratio"]),
        )
        out.setdefault(sp.ticker, []).append(sp)
    for tk in out:
        out[tk].sort(key=lambda s: s.ex_date)
    return out


# --- back-adjustment ---------------------------------------------------------


def back_adjust_panel(
    panel: pd.DataFrame,
    actions: dict[str, list[Split]],
) -> pd.DataFrame:
    """Return a CRSP-style back-adjusted copy of a ``(trade_date, ticker)`` panel.

    For each split, every row with ``trade_date`` STRICTLY BEFORE the ex-date
    has its prices multiplied by ``1 / ratio`` and its volume by ``ratio``;
    rows on/after the ex-date are unchanged. Multiple splits on one ticker
    compound. Tickers with no registered split pass through untouched, as do
    NaN cells (NaN * factor = NaN).

    The input panel is treated as RAW; the returned panel is ADJUSTED. See the
    module docstring for which callers must use which.
    """
    if not actions:
        return panel.copy()

    out = panel.copy()
    idx_dates = out.index.get_level_values("trade_date")
    idx_tickers = out.index.get_level_values("ticker")

    for tk, splits in actions.items():
        tmask = np.asarray(idx_tickers == tk.upper())
        if not tmask.any():
            continue
        tk_dates = idx_dates[tmask]
        price_factor = np.ones(int(tmask.sum()), dtype=float)
        volume_factor = np.ones(int(tmask.sum()), dtype=float)
        for sp in splits:
            before = np.asarray(tk_dates < pd.Timestamp(sp.ex_date))
            price_factor[before] *= 1.0 / sp.ratio
            volume_factor[before] *= sp.ratio
        for col in _PRICE_COLS:
            if col in out.columns:
                out.loc[tmask, col] = out.loc[tmask, col].to_numpy(dtype=float) * price_factor
        for col in _VOLUME_COLS:
            if col in out.columns:
                out.loc[tmask, col] = out.loc[tmask, col].to_numpy(dtype=float) * volume_factor
    return out


# --- regression guard: flag unregistered splits ------------------------------


@dataclasses.dataclass(frozen=True)
class SplitBand:
    """A close-to-close ratio window that looks like a split. ``[lo, hi]`` inclusive."""

    label: str
    lo: float
    hi: float


# The raw close-to-close ratio on a split day = clean_ratio * (1 + that day's
# market move), so bands are deliberately WIDER than the clean ratio. SMH's
# real 2:1 split printed 0.5106 (a +2.1% up day) — a naive 0.49-0.51 band would
# have MISSED it. ±8% of market move around each clean ratio is the design
# margin; that still clears the largest real one-day ETF move in-window (~17%).
SPLIT_RATIO_BANDS: tuple[SplitBand, ...] = (
    SplitBand("forward 2:1", 0.46, 0.54),
    SplitBand("forward 3:1", 0.305, 0.36),
    SplitBand("forward 4:1", 0.225, 0.275),
    SplitBand("reverse 1:2", 1.86, 2.14),
    SplitBand("reverse 1:3", 2.80, 3.20),
    SplitBand("reverse 1:4", 3.75, 4.25),
)


@dataclasses.dataclass(frozen=True)
class UnregisteredSplit:
    """A split-band close ratio not explained by any entry in the actions table."""

    ticker: str
    date: pd.Timestamp
    prev_close: float
    close: float
    ratio: float
    band: str

    def __str__(self) -> str:
        return (
            f"{self.ticker} {self.date.date()} "
            f"{self.prev_close:.4f} -> {self.close:.4f} "
            f"(ratio {self.ratio:.4f}, looks like {self.band})"
        )


class UnregisteredSplitError(RuntimeError):
    """Raised when a split-band move is found for a ticker/date not in the table."""


def _band_for(ratio: float, bands: Sequence[SplitBand]) -> SplitBand | None:
    for b in bands:
        if b.lo <= ratio <= b.hi:
            return b
    return None


def detect_unregistered_splits(
    panel: pd.DataFrame,
    actions: dict[str, list[Split]],
    *,
    bands: Sequence[SplitBand] = SPLIT_RATIO_BANDS,
) -> list[UnregisteredSplit]:
    """Flag any 1-day close ratio in a split band that the table does not cover.

    Runs on the RAW panel (before back-adjustment). A hit on a (ticker, date)
    pair whose ex-date IS registered is expected and skipped — the table
    explains it. Anything left is a candidate corporate action the pipeline
    would otherwise silently ingest as a ±50% return; the caller should fail.
    """
    registered = {
        (tk.upper(), pd.Timestamp(sp.ex_date).normalize())
        for tk, sps in actions.items()
        for sp in sps
    }
    flagged: list[UnregisteredSplit] = []
    for tk in pd.unique(panel.index.get_level_values("ticker")):
        s = panel.xs(tk, level="ticker")["close"].dropna().sort_index()
        if len(s) < 2:
            continue
        prev = s.shift(1)
        ratio = s / prev
        for d, r in ratio.items():
            if not np.isfinite(r):
                continue
            band = _band_for(float(r), bands)
            if band is None:
                continue
            if (str(tk).upper(), pd.Timestamp(d).normalize()) in registered:
                continue
            flagged.append(
                UnregisteredSplit(
                    ticker=str(tk).upper(),
                    date=pd.Timestamp(d),
                    prev_close=float(prev.loc[d]),
                    close=float(s.loc[d]),
                    ratio=float(r),
                    band=band.label,
                )
            )
    return flagged


# --- public adjusted loader --------------------------------------------------


def load_adjusted_ohlcv(
    tickers: Sequence[str],
    *,
    start: dt.date,
    end: dt.date,
    asset_class: str = "equities",
    cache_dir: Path | None = Path("data/cache/massive"),
    actions_path: Path | str = DEFAULT_ACTIONS_PATH,
    guard: bool = True,
    **massive_kwargs: object,
) -> pd.DataFrame:
    """Load the Massive OHLCV panel and return it **split-adjusted**.

    Drop-in replacement for
    :func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`
    for every caller that compares prices across time (indicators, labels,
    returns, benchmarks). Same ``(trade_date, ticker)`` MultiIndex and columns;
    only the values are back-adjusted.

    Option sims that price against raw contemporaneous chains must NOT use this
    — they read the raw panel directly (see the module docstring).

    Args:
        tickers, start, end, asset_class, cache_dir: forwarded to
            ``load_massive_panel`` unchanged.
        actions_path: corporate-actions YAML (default: repo
            ``config/corporate_actions.yaml``).
        guard: if True (default), run :func:`detect_unregistered_splits` on the
            raw panel and raise :class:`UnregisteredSplitError` on any
            split-band move not in the table — the permanent regression guard
            against the next silent split. Set False only in unit tests.
        **massive_kwargs: extra keyword args forwarded to ``load_massive_panel``
            (e.g. ``client_factory``, ``s3_bucket``, ``s3_prefix``).

    Raises:
        UnregisteredSplitError: ``guard`` is True and an unregistered
            split-band move was found.
    """
    raw = load_massive_panel(
        tickers,
        start=start,
        end=end,
        asset_class=asset_class,
        cache_dir=cache_dir,
        **massive_kwargs,  # type: ignore[arg-type]
    )
    actions = load_corporate_actions(actions_path)

    if guard:
        flagged = detect_unregistered_splits(raw, actions)
        if flagged:
            lines = "\n  ".join(str(f) for f in flagged)
            raise UnregisteredSplitError(
                f"{len(flagged)} unregistered split-band move(s) in the OHLCV cache "
                f"— a corporate action is not in {Path(actions_path)}:\n  {lines}\n"
                "Verify against both vendors and add it to config/corporate_actions.yaml "
                "(or widen a band only if it is genuinely a non-split move)."
            )

    return back_adjust_panel(raw, actions)
