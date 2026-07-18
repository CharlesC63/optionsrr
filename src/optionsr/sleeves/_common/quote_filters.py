"""Standard option quote-filter battery — Sleeve-A sim intake (institutional #53).

Applies the standard Goyal-Saretto / no-arbitrage quote-hygiene battery to the
ORATS ``hist-eod-strikes`` wide chains the Sleeve-A pricing sims consume, BEFORE
strike selection. Each screen records a structured REASON and a per-screen drop
count so an attrition ledger can attribute sample loss to a specific filter.

The five screens
----------------
1. **No-arbitrage bounds** (:data:`REASON_NO_ARB`) — an option premium must sit
   inside its static-arbitrage envelope and the *quote itself* must not be
   crossed:

   * crossed quote — ``bid > ask`` (a lock-in): flagged **without** the spot.
   * call bounds — the price must lie in ``[max(S - K, 0), S]``: a call bid
     above the underlying ``S`` or a call ask below intrinsic is an arbitrage.
   * put bounds — the price must lie in ``[max(K - S, 0), K]``.
   * put-call parity sanity — ``|(C_mid - P_mid) - (S - K)|`` must stay inside a
     documented band (``parity_rel_tol * S``); a gross residual marks
     inconsistent (stale / mismarked) call-vs-put quotes. Rates, dividends and
     penny-rounding keep the real residual small, so the band is deliberately
     generous and only catches data errors, never live micro-noise.

2. **Zero-bid** (:data:`REASON_ZERO_BID`) — a *present* bid ``<= 0`` is
   untradeable on the sell side (a maker offering nothing to buy). Classic
   microstructure hygiene (Goyal-Saretto): zero-bid contracts leave the
   tradeable universe. A fully-absent (NaN) quote is NOT this screen's concern
   (the sim's own ``_require_quote`` rejects a selected missing leg).

3. **Degenerate / missing IV** (:data:`REASON_DEGENERATE_IV`) — a missing,
   non-finite, non-positive, or absurd (``> max_iv``) implied vol marks a stale
   or un-solved quote. Runs only when the chain carries an IV column.

4. **Moneyness band** (:data:`REASON_MONEYNESS`) — ``|ln(K / S)|`` must fall
   inside a documented band (``max_abs_log_moneyness``, default 0.70). Deep wings
   carry no usable information and dominate the drop tail of a raw pull. Needs
   the spot.

5. **Near-expiry** (:data:`REASON_NEAR_EXPIRY`) — ``dte`` must be ``>= min_dte``
   (default 1); 0-DTE rows settle intraday and sit outside the EOD sims'
   hold-to-expiry convention.

Mode + golden-safety (report vs drop)
-------------------------------------
The default mode is ``"report"``: the battery runs, tallies per-reason ROW
counts, and returns the chain **unchanged** — a pure telemetry pass that cannot
alter strike selection, PnL, or any downstream gate verdict (institutional #53
is a report-only item; the constants in ``lib/afml/gates.py`` are never touched).
``"drop"`` mode is the opt-in enforcing variant that removes every flagged row;
because dropping a strike changes delta-based selection it is **off in every
golden campaign**. ``"off"`` short-circuits the battery entirely.

This is the "flag + count that leaves clean quotes untouched" doctrine: a
genuine no-arb violation surfaces as a COUNT, never a silent re-pin. If a golden
ever changes under an explicit ``drop`` run, that is a real data-quality finding
to surface — not a reason to re-pin the golden.

Underlying-spot resolution
--------------------------
The no-arb-bounds, parity and moneyness screens need the underlying. The battery
resolves the spot from (in order): an explicit ``underlying_price`` argument,
else a spot column auto-detected on the chain (``stkPx`` on real ORATS
``hist-eod-strikes`` pulls; also ``spotPrice`` / ``underlyingPrice`` /
``stockPrice`` / ``stkClose``). When no spot is available (e.g. the lake
long->wide pivot drops it) those screens report ``not_run`` in
:attr:`QuoteFilterResult.not_run` and the spot-free screens (crossed-quote part
of no-arb, zero-bid, degenerate-IV, near-expiry) still apply.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Final

import numpy as np
import pandas as pd

__all__ = [
    "DEFAULT_QUOTE_FILTER",
    "REASON_DEGENERATE_IV",
    "REASON_MONEYNESS",
    "REASON_NEAR_EXPIRY",
    "REASON_NO_ARB",
    "REASON_ZERO_BID",
    "QuoteFilterConfig",
    "QuoteFilterResult",
    "apply_quote_filters",
    "call_no_arb_violation",
    "filter_entry_chain",
    "is_crossed",
    "is_degenerate_iv",
    "is_near_expiry",
    "is_zero_bid",
    "moneyness_out_of_band",
    "parity_violation",
    "put_no_arb_violation",
    "screen_quote",
]

LOGGER = logging.getLogger("sleeve_A.quote_filters")

# --- Structured drop reasons (one per screen) --------------------------------
REASON_NO_ARB: Final[str] = "no_arb_bound"
REASON_ZERO_BID: Final[str] = "zero_bid"
REASON_DEGENERATE_IV: Final[str] = "degenerate_iv"
REASON_MONEYNESS: Final[str] = "moneyness_band"
REASON_NEAR_EXPIRY: Final[str] = "near_expiry"

ALL_REASONS: Final[tuple[str, ...]] = (
    REASON_NO_ARB,
    REASON_ZERO_BID,
    REASON_DEGENERATE_IV,
    REASON_MONEYNESS,
    REASON_NEAR_EXPIRY,
)

# Penny-level tolerance so integer-cent rounding never trips the bound checks
# (e.g. intrinsic 15.00 vs a 14.99 ask is rounding, not an arbitrage).
_BOUND_ABS_TOL: Final[float] = 0.01
# Crossed only when strictly inverted beyond float noise; a locked market
# (bid == ask) is legal, not crossed.
_CROSS_EPS: Final[float] = 1e-9

# Chain columns that may carry the underlying spot, in preference order.
_SPOT_COLS: Final[tuple[str, ...]] = (
    "stkPx",
    "spotPrice",
    "underlyingPrice",
    "stockPrice",
    "stkClose",
)
# Optional per-side IV columns (``mid_iv`` is shared by both sides in the lake
# long format; ``callMidIv`` / ``putMidIv`` are the ORATS wide names).
_CALL_IV_COLS: Final[tuple[str, ...]] = ("callMidIv", "callIv", "call_iv", "mid_iv", "iv")
_PUT_IV_COLS: Final[tuple[str, ...]] = ("putMidIv", "putIv", "put_iv", "mid_iv", "iv")


@dataclass(frozen=True, slots=True)
class QuoteFilterConfig:
    """Documented, parameterized battery configuration.

    ``mode`` — ``"report"`` (default; count only, chain returned unchanged),
    ``"drop"`` (remove every flagged row), or ``"off"`` (short-circuit). The
    ``enable_*`` flags toggle individual screens; a screen that needs the spot
    is additionally skipped when no spot is resolvable (recorded in
    :attr:`QuoteFilterResult.not_run`).
    """

    mode: str = "report"
    min_dte: int = 1
    max_abs_log_moneyness: float = 0.70
    max_iv: float = 5.0  # 500% vol ceiling — above this is a solver artifact
    parity_rel_tol: float = 0.05  # parity residual band as a fraction of spot
    enable_no_arb: bool = True
    enable_zero_bid: bool = True
    enable_iv: bool = True
    enable_moneyness: bool = True
    enable_near_expiry: bool = True

    def __post_init__(self) -> None:
        if self.mode not in ("report", "drop", "off"):
            raise ValueError(f"mode must be report|drop|off (got {self.mode!r})")


DEFAULT_QUOTE_FILTER: Final[QuoteFilterConfig] = QuoteFilterConfig()


@dataclass(frozen=True, slots=True)
class QuoteFilterResult:
    """Outcome of one battery pass over a chain.

    ``counts`` maps each screen's reason to the number of wide ROWS it flagged
    (a row is flagged when *either* side violates). ``kept`` is the surviving
    chain: identical to the input in ``report`` / ``off`` mode, row-filtered in
    ``drop`` mode. ``not_run`` lists screens skipped this pass (disabled, or
    spot/IV unavailable).
    """

    kept: pd.DataFrame
    counts: dict[str, int]
    not_run: tuple[str, ...]
    n_rows_in: int
    n_rows_out: int
    spot: float | None
    spot_source: str
    mode: str
    reasons: tuple[str, ...] = field(default_factory=tuple)

    def total_flagged(self) -> int:
        """Total flagged-row events summed across screens (double-counts a row
        flagged by two screens; use it as an activity signal, not a row total)."""
        return int(sum(self.counts.values()))


# --- Pure scalar predicates (hermetic units) ---------------------------------


def _finite(x: float | None) -> bool:
    return x is not None and isinstance(x, (int | float)) and math.isfinite(float(x))


def is_crossed(bid: float | None, ask: float | None) -> bool:
    """True when a two-sided quote is inverted (``bid > ask``) — a lock-in."""
    if not _finite(bid) or not _finite(ask):
        return False
    return float(bid) > float(ask) + _CROSS_EPS  # type: ignore[arg-type]


def call_no_arb_violation(
    bid: float | None, ask: float | None, strike: float, spot: float | None
) -> bool:
    """No-arb violation for a call: crossed, or bid > S, or ask < intrinsic."""
    if is_crossed(bid, ask):
        return True
    if not _finite(spot):
        return False
    s = float(spot)  # type: ignore[arg-type]
    if _finite(bid) and float(bid) > s + _BOUND_ABS_TOL:  # type: ignore[arg-type]
        return True
    intrinsic = max(s - float(strike), 0.0)
    return bool(_finite(ask) and float(ask) < intrinsic - _BOUND_ABS_TOL)  # type: ignore[arg-type]


def put_no_arb_violation(
    bid: float | None, ask: float | None, strike: float, spot: float | None
) -> bool:
    """No-arb violation for a put: crossed, or bid > K, or ask < intrinsic."""
    if is_crossed(bid, ask):
        return True
    k = float(strike)
    if _finite(bid) and float(bid) > k + _BOUND_ABS_TOL:  # type: ignore[arg-type]
        return True
    if not _finite(spot):
        return False
    intrinsic = max(k - float(spot), 0.0)  # type: ignore[arg-type]
    return bool(_finite(ask) and float(ask) < intrinsic - _BOUND_ABS_TOL)  # type: ignore[arg-type]


def parity_violation(
    call_mid: float | None,
    put_mid: float | None,
    strike: float,
    spot: float | None,
    *,
    rel_tol: float = 0.05,
) -> bool:
    """Put-call parity sanity: ``|(C - P) - (S - K)| > rel_tol * S``.

    Zero rates / dividends assumed (EOD equity granularity); the band absorbs
    the residual so only grossly inconsistent quotes flag.
    """
    if not (_finite(call_mid) and _finite(put_mid) and _finite(spot)):
        return False
    s = float(spot)  # type: ignore[arg-type]
    residual = (float(call_mid) - float(put_mid)) - (s - float(strike))  # type: ignore[arg-type]
    return abs(residual) > abs(rel_tol) * s


def is_zero_bid(bid: float | None) -> bool:
    """True when a *present* bid is ``<= 0`` (a missing/NaN bid is not flagged)."""
    return _finite(bid) and float(bid) <= 0.0  # type: ignore[arg-type]


def is_degenerate_iv(iv: float | None, *, max_iv: float = 5.0) -> bool:
    """True when IV is missing, non-finite, non-positive, or above ``max_iv``."""
    if not _finite(iv):
        return True
    v = float(iv)  # type: ignore[arg-type]
    return v <= 0.0 or v > max_iv


def moneyness_out_of_band(
    strike: float, spot: float | None, *, max_abs_log_moneyness: float = 0.70
) -> bool:
    """True when ``|ln(K / S)|`` exceeds the documented band."""
    if not _finite(spot):
        return False
    s = float(spot)  # type: ignore[arg-type]
    k = float(strike)
    if s <= 0.0 or k <= 0.0:
        return True
    return abs(math.log(k / s)) > abs(max_abs_log_moneyness)


def is_near_expiry(dte: float | None, *, min_dte: int = 1) -> bool:
    """True when ``dte < min_dte`` (0-DTE rows fail at the default)."""
    if not _finite(dte):
        return False
    return float(dte) < float(min_dte)  # type: ignore[arg-type]


def screen_quote(
    *,
    right: str,
    bid: float | None,
    ask: float | None,
    strike: float,
    dte: float | None,
    spot: float | None = None,
    iv: float | None = None,
    config: QuoteFilterConfig | None = None,
) -> str | None:
    """Screen ONE option quote; return the first violated reason, else ``None``.

    Evaluation order is fixed (no-arb, zero-bid, degenerate-IV, moneyness,
    near-expiry) so a quote with multiple defects reports deterministically.
    ``right`` is ``"C"``/``"call"`` or ``"P"``/``"put"``. This is the hermetic
    single-quote unit behind the DataFrame battery.
    """
    cfg = config or DEFAULT_QUOTE_FILTER
    is_call = str(right).upper().startswith("C")
    if cfg.enable_no_arb:
        violation = (
            call_no_arb_violation(bid, ask, strike, spot)
            if is_call
            else put_no_arb_violation(bid, ask, strike, spot)
        )
        if violation:
            return REASON_NO_ARB
    if cfg.enable_zero_bid and is_zero_bid(bid):
        return REASON_ZERO_BID
    if cfg.enable_iv and iv is not None and is_degenerate_iv(iv, max_iv=cfg.max_iv):
        return REASON_DEGENERATE_IV
    if cfg.enable_moneyness and moneyness_out_of_band(
        strike, spot, max_abs_log_moneyness=cfg.max_abs_log_moneyness
    ):
        return REASON_MONEYNESS
    if cfg.enable_near_expiry and is_near_expiry(dte, min_dte=cfg.min_dte):
        return REASON_NEAR_EXPIRY
    return None


# --- Spot / column resolution ------------------------------------------------


def _resolve_spot(chain: pd.DataFrame, underlying_price: float | None) -> tuple[float | None, str]:
    if underlying_price is not None and _finite(underlying_price) and float(underlying_price) > 0:
        return float(underlying_price), "arg"
    for col in _SPOT_COLS:
        if col in chain.columns:
            vals = pd.to_numeric(chain[col], errors="coerce").dropna()
            if len(vals):
                s = float(vals.iloc[0])
                if math.isfinite(s) and s > 0:
                    return s, col
    return None, "none"


def _num_col(chain: pd.DataFrame, name: str) -> np.ndarray | None:
    if name not in chain.columns:
        return None
    return pd.to_numeric(chain[name], errors="coerce").to_numpy(dtype=float)


def _iv_col(chain: pd.DataFrame, names: tuple[str, ...]) -> np.ndarray | None:
    for name in names:
        arr = _num_col(chain, name)
        if arr is not None:
            return arr
    return None


# --- DataFrame battery -------------------------------------------------------


def apply_quote_filters(
    chain: pd.DataFrame | None,
    *,
    underlying_price: float | None = None,
    config: QuoteFilterConfig | None = None,
) -> QuoteFilterResult:
    """Run the battery over a wide ORATS chain and return a :class:`QuoteFilterResult`.

    A row is flagged by a screen when *either* the call or put side violates it.
    ``report``/``off`` mode return the chain unchanged; ``drop`` mode returns the
    chain with every flagged row removed. Counts are per-screen ROW counts.
    """
    cfg = config or DEFAULT_QUOTE_FILTER
    empty_counts = {r: 0 for r in ALL_REASONS}

    if chain is None or len(chain) == 0 or cfg.mode == "off":
        spot, spot_source = (None, "off") if cfg.mode == "off" else (None, "none")
        return QuoteFilterResult(
            kept=chain,
            counts=empty_counts,
            not_run=ALL_REASONS if cfg.mode == "off" else (),
            n_rows_in=0 if chain is None else len(chain),
            n_rows_out=0 if chain is None else len(chain),
            spot=spot,
            spot_source=spot_source,
            mode=cfg.mode,
        )

    n_in = len(chain)
    spot, spot_source = _resolve_spot(chain, underlying_price)
    strike = _num_col(chain, "strike")
    dte = _num_col(chain, "dte")
    cbid, cask = _num_col(chain, "callBidPrice"), _num_col(chain, "callAskPrice")
    pbid, pask = _num_col(chain, "putBidPrice"), _num_col(chain, "putAskPrice")
    civ = _iv_col(chain, _CALL_IV_COLS)
    piv = _iv_col(chain, _PUT_IV_COLS)

    counts: dict[str, int] = {r: 0 for r in ALL_REASONS}
    not_run: list[str] = []
    row_reason = np.array([""] * n_in, dtype=object)

    def _apply(reason: str, mask: np.ndarray) -> None:
        counts[reason] = int(np.count_nonzero(mask))
        # First-reason-wins per row (fixed screen order) for the audit label.
        newly = mask & (row_reason == "")
        row_reason[newly] = reason

    has_spot = spot is not None
    has_strike = strike is not None

    # 1. No-arbitrage bounds (crossed part is spot-free; bounds/parity need spot).
    if cfg.enable_no_arb and has_strike:
        na = np.zeros(n_in, dtype=bool)
        for i in range(n_in):
            k = strike[i]
            cv = call_no_arb_violation(
                None if cbid is None else cbid[i],
                None if cask is None else cask[i],
                k,
                spot,
            )
            pv = put_no_arb_violation(
                None if pbid is None else pbid[i],
                None if pask is None else pask[i],
                k,
                spot,
            )
            par = False
            if (
                has_spot
                and cbid is not None
                and cask is not None
                and pbid is not None
                and pask is not None
            ):
                cmid = (cbid[i] + cask[i]) / 2.0
                pmid = (pbid[i] + pask[i]) / 2.0
                par = parity_violation(cmid, pmid, k, spot, rel_tol=cfg.parity_rel_tol)
            na[i] = bool(cv or pv or par)
        _apply(REASON_NO_ARB, na)
    elif cfg.enable_no_arb:
        not_run.append(REASON_NO_ARB)

    # 2. Zero-bid (either present side bid <= 0).
    if cfg.enable_zero_bid and (cbid is not None or pbid is not None):
        zb = np.zeros(n_in, dtype=bool)
        for arr in (cbid, pbid):
            if arr is not None:
                zb |= (np.isfinite(arr)) & (arr <= 0.0)
        _apply(REASON_ZERO_BID, zb)
    elif cfg.enable_zero_bid:
        not_run.append(REASON_ZERO_BID)

    # 3. Degenerate / missing IV (only when an IV column is present).
    if cfg.enable_iv and (civ is not None or piv is not None):
        dv = np.zeros(n_in, dtype=bool)
        for arr in (civ, piv):
            if arr is not None:
                dv |= (~np.isfinite(arr)) | (arr <= 0.0) | (arr > cfg.max_iv)
        _apply(REASON_DEGENERATE_IV, dv)
    elif cfg.enable_iv:
        not_run.append(REASON_DEGENERATE_IV)

    # 4. Moneyness band (needs spot).
    if cfg.enable_moneyness and has_spot and has_strike:
        with np.errstate(divide="ignore", invalid="ignore"):
            lm = np.log(strike / float(spot))
        mm = (~np.isfinite(lm)) | (np.abs(lm) > abs(cfg.max_abs_log_moneyness))
        mm |= strike <= 0.0
        _apply(REASON_MONEYNESS, mm)
    elif cfg.enable_moneyness:
        not_run.append(REASON_MONEYNESS)

    # 5. Near-expiry (dte < min_dte).
    if cfg.enable_near_expiry and dte is not None:
        ne = np.isfinite(dte) & (dte < float(cfg.min_dte))
        _apply(REASON_NEAR_EXPIRY, ne)
    elif cfg.enable_near_expiry:
        not_run.append(REASON_NEAR_EXPIRY)

    dropped = row_reason != ""
    if cfg.mode == "drop":
        kept = chain.loc[~dropped].reset_index(drop=True)
    else:
        kept = chain
    n_out = len(kept)

    return QuoteFilterResult(
        kept=kept,
        counts=counts,
        not_run=tuple(not_run),
        n_rows_in=n_in,
        n_rows_out=n_out,
        spot=spot,
        spot_source=spot_source,
        mode=cfg.mode,
        reasons=tuple(str(r) for r in row_reason.tolist()),
    )


def filter_entry_chain(
    chain: pd.DataFrame,
    *,
    config: QuoteFilterConfig | None = None,
    underlying_price: float | None = None,
    logger: logging.Logger | None = None,
) -> pd.DataFrame:
    """Battery wired into a sim's entry-chain intake; returns the kept chain.

    A thin, uniform intake seam for the Sleeve-A sims: runs the battery, logs a
    structured line, stashes the per-screen counts on ``chain.attrs`` (free-form
    metadata that does NOT affect column/value equality, so goldens are
    untouched), and returns the kept chain — identical to the input in the
    default ``report`` mode. The returned chain is safe to feed straight into
    expiry / strike selection.
    """
    cfg = config or DEFAULT_QUOTE_FILTER
    result = apply_quote_filters(chain, underlying_price=underlying_price, config=cfg)
    log = logger or LOGGER
    if result.total_flagged():
        log.debug(
            "quote-filter battery [%s]: counts=%s spot=%s kept=%d/%d not_run=%s",
            cfg.mode,
            {k: v for k, v in result.counts.items() if v},
            result.spot_source,
            result.n_rows_out,
            result.n_rows_in,
            result.not_run,
        )
    kept = result.kept
    if kept is not None:
        try:  # attrs is best-effort metadata; never let it break the intake
            kept.attrs["quote_filter_counts"] = dict(result.counts)
            kept.attrs["quote_filter_spot_source"] = result.spot_source
            kept.attrs["quote_filter_mode"] = cfg.mode
            kept.attrs["quote_filter_not_run"] = list(result.not_run)
        except Exception:  # pragma: no cover - defensive
            pass
    return kept
