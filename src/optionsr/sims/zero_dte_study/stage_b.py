"""Stage-B option-PnL evaluation for the 0DTE study (Tier-H, passers only).

For each Stage-A passer, price BOTH pre-registered structures (§6) on every event:
a directional **debit vertical** and a premium-selling **credit vertical**, using
the **frozen prior-EOD ORATS smile** (`zero_dte_pricer`) + the spread-crossing
**cost model** (§8). Exits (§7): time-stop at the hold tier, or level-invalidation
(entry-bar opposite extreme breach), whichever first. All PnL NET; the four-metric
advancement gate (§10) is applied with **DSR deflated at the full N_study** (§11).

ORATS pulls are bounded (only the distinct prior-EOD dates of the passer events)
and cached to ``data/cache/orats_0dte_smiles/`` (gitignored). `ORATS_BASE_URL` is
untouched. Options = ORATS only (operator final ruling).
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from optionsr.data.historical._orats_base import ORATS_BASE_URL, resolve_orats_token
from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.sims.zero_dte_costs import CostModel
from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure, year_fraction_to_close

_SMILE_CACHE = Path("data/cache/orats_0dte_smiles")
_RATE = 0.04  # flat short-rate for BSM (0DTE — immaterial)
_STRIKE_GRID = 5.0  # SPX 5-pt strike grid
_CREDIT_WING = 10.0  # fixed credit-spread width (pre-reg §6)


# --- ORATS prior-EOD smile loader (bounded, cached) --------------------------


def _orats_strikes(trade_date: dt.date, *, token: str, client: httpx.Client) -> list[dict]:
    r = client.get(
        "hist/strikes",
        params={"token": token, "ticker": "SPX", "tradeDate": trade_date.isoformat()},
    )
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return r.json().get("data", [])


def load_prior_eod_smile(
    expiry: dt.date, *, token: str | None = None, client: httpx.Client | None = None
) -> Smile | None:
    """Frozen prior-EOD ORATS smile for the 0DTE expiry ``expiry``.

    Walks back from ``expiry - 1`` up to 5 days to the latest EOD that carries the
    ``expir_date == expiry`` contract (a 1DTE quote at that prior close), builds the
    OTM-wing IV smile (puts below spot, calls above), and caches it. Returns None if
    no prior-EOD data is available (fail-soft for that single date; reported).
    """
    cache = _SMILE_CACHE / f"SPX_{expiry.isoformat()}.parquet"
    if cache.is_file():
        d = pd.read_parquet(cache)
        if d.empty:
            return None
        return Smile.from_chain(strikes=d["strike"].to_numpy(), ivs=d["iv"].to_numpy())

    owns = client is None
    tok = token or resolve_orats_token()
    cli = client or httpx.Client(base_url=ORATS_BASE_URL, timeout=30.0, follow_redirects=True)
    try:
        rows: list[dict] = []
        for back in range(1, 6):
            td = expiry - dt.timedelta(days=back)
            day = _orats_strikes(td, token=tok, client=cli)
            rows = [r for r in day if str(r.get("expirDate", ""))[:10] == expiry.isoformat()]
            if rows:
                break
    finally:
        if owns:
            cli.close()

    recs = []
    for r in rows:
        strike = _f(r.get("strike"))
        if strike is None:
            continue
        # OTM-wing IV: puts below the day's spot, calls above (stkPx ~ underlying).
        spot = _f(r.get("stkPx")) or strike
        iv = _f(r.get("putMidIv")) if strike < spot else _f(r.get("callMidIv"))
        if iv is None or iv <= 0:
            continue
        recs.append({"strike": strike, "iv": iv})
    cache.parent.mkdir(parents=True, exist_ok=True)
    out = pd.DataFrame(recs)
    out.to_parquet(cache, index=False)
    if out.empty:
        return None
    return Smile.from_chain(strikes=out["strike"].to_numpy(), ivs=out["iv"].to_numpy())


def _f(v: object) -> float | None:
    try:
        return float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


# --- BSM delta (for the 25-delta short-strike rule) --------------------------


def bs_delta(spot: float, strike: float, t_years: float, sigma: float, is_call: bool) -> float:
    if t_years <= 0 or sigma <= 0:
        intrinsic_side = (spot > strike) if is_call else (spot < strike)
        return (1.0 if is_call else -1.0) if intrinsic_side else 0.0
    d1 = (math.log(spot / strike) + (_RATE + 0.5 * sigma**2) * t_years) / (
        sigma * math.sqrt(t_years)
    )
    nd1 = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
    return nd1 if is_call else nd1 - 1.0


def _snap(strike: float) -> float:
    return round(strike / _STRIKE_GRID) * _STRIKE_GRID


# --- structure builders (pre-reg §6, FIXED rules) ----------------------------


def build_debit_vertical(spot: float, is_long: bool) -> list[Leg]:
    """First-OTM / second-OTM debit vertical (call spread up, put spread down)."""
    if is_long:
        k1 = _snap(spot + _STRIKE_GRID)  # first OTM call
        return [Leg(k1, True, 1.0), Leg(k1 + _STRIKE_GRID, True, -1.0)]
    k1 = _snap(spot - _STRIKE_GRID)  # first OTM put
    return [Leg(k1, False, 1.0), Leg(k1 - _STRIKE_GRID, False, -1.0)]


def build_credit_vertical(spot: float, is_long: bool, smile: Smile, tte: float) -> list[Leg]:
    """Sell the nearest-25Δ OTM strike, buy 10 pts further OTM (credit spread)."""
    is_call = not is_long  # bullish lean -> sell puts (call=False); bearish -> sell calls
    best_k, best_err = None, 1e9
    lo, hi = spot * 0.90, spot * 1.10
    k = _snap(lo)
    while k <= hi:
        is_otm = (k > spot) if is_call else (k < spot)
        if is_otm:
            d = abs(bs_delta(spot, k, tte, smile.iv_at(k), is_call))
            if abs(d - 0.25) < best_err:
                best_err, best_k = abs(d - 0.25), k
        k += _STRIKE_GRID
    short_k = (
        best_k if best_k is not None else _snap(spot + (_STRIKE_GRID if is_call else -_STRIKE_GRID))
    )
    wing = short_k + _CREDIT_WING if is_call else short_k - _CREDIT_WING
    return [Leg(short_k, is_call, -1.0), Leg(wing, is_call, 1.0)]


# --- per-event PnL -----------------------------------------------------------


@dataclass(frozen=True)
class StageBCell:
    indicator: str
    direction: str
    window: str
    hold_min: int
    structure: str
    n_events: int
    mean_pnl: float
    net_sharpe: float
    auc: float
    path_ic: float
    dsr: float
    n_study: int
    advanced: bool
    pnl_ci_halfwidth: float


def _event_pnl(
    *,
    entry_spot: float,
    exit_spot: float,
    entry_et: dt.datetime,
    exit_et: dt.datetime,
    expiry: dt.date,
    smile: Smile,
    legs: list[Leg],
    cost: CostModel,
) -> float:
    v_entry = price_structure(legs, entry_spot, entry_et, expiry, smile, _RATE)
    v_exit = price_structure(legs, exit_spot, exit_et, expiry, smile, _RATE)
    rt_cost = cost.round_trip_cost([leg.strike for leg in legs], entry_spot)
    return (v_exit - v_entry) - rt_cost


def run_stage_b(
    df: pd.DataFrame,
    events: pd.DataFrame,
    *,
    n_study: int,
    cost: CostModel,
    smile_loader=load_prior_eod_smile,
) -> pd.DataFrame:
    """Price both structures over the passer events; apply the four-metric gate.

    ``events`` columns: ``indicator, direction, window, hold_min, entry_pos,
    exit_pos, entry_spot, exit_spot, entry_et, exit_et, expiry, edge, is_long``.
    Each (indicator, direction, window, hold_min) group is one passer; both
    structures are evaluated. Returns one row per (passer x structure).
    """
    rows: list[StageBCell] = []
    smile_cache: dict[dt.date, Smile | None] = {}
    keys = ["indicator", "direction", "window", "hold_min"]
    for (ind, dirn, win, hold), grp in events.groupby(keys, sort=False):
        is_long = bool(grp["is_long"].iloc[0])
        for structure in ("debit_vertical", "credit_vertical"):
            pnls, edges = [], []
            for _, e in grp.iterrows():
                expiry = e["expiry"]
                if expiry not in smile_cache:
                    smile_cache[expiry] = smile_loader(expiry)
                smile = smile_cache[expiry]
                if smile is None:
                    continue
                tte = year_fraction_to_close(e["entry_et"], expiry)
                if structure == "debit_vertical":
                    legs = build_debit_vertical(e["entry_spot"], is_long)
                else:
                    legs = build_credit_vertical(e["entry_spot"], is_long, smile, max(tte, 1e-6))
                pnl = _event_pnl(
                    entry_spot=e["entry_spot"],
                    exit_spot=e["exit_spot"],
                    entry_et=e["entry_et"],
                    exit_et=e["exit_et"],
                    expiry=expiry,
                    smile=smile,
                    legs=legs,
                    cost=cost,
                )
                pnls.append(pnl)
                edges.append(float(e["edge"]))
            rows.append(_score_cell(ind, dirn, win, int(hold), structure, pnls, edges, n_study))
    return pd.DataFrame([vars(c) for c in rows])


def _score_cell(
    ind: str,
    dirn: str,
    win: str,
    hold: int,
    structure: str,
    pnls: list[float],
    edges: list[float],
    n_study: int,
) -> StageBCell:
    arr = np.asarray(pnls, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = arr.size
    if n < 30:
        return StageBCell(
            ind,
            dirn,
            win,
            hold,
            structure,
            n,
            float("nan"),
            float("nan"),
            float("nan"),
            float("nan"),
            float("nan"),
            n_study,
            False,
            float("nan"),
        )
    mean_pnl = float(arr.mean())
    std = float(arr.std(ddof=1))
    # events/year for annualisation (assume ~252 trading days; events are per-event).
    sharpe = (mean_pnl / std * math.sqrt(252.0)) if std > 0 else float("nan")
    e = np.asarray(edges, dtype=float)[: len(pnls)]
    e = e[np.isfinite(np.asarray(pnls, dtype=float))]
    rho, _ = spearmanr(e, arr) if np.unique(e).size > 1 else (float("nan"), 0)
    path_ic = float(rho) if np.isfinite(rho) else float("nan")
    wins = (arr > 0).astype(int)
    auc = _auc(wins, e) if wins.min() != wins.max() and np.unique(e).size > 1 else float("nan")
    dsr = deflated_sharpe(pd.Series(arr), trial_count=n_study, kurtosis_method="pearson")
    ci = 1.96 * std / math.sqrt(n)
    advanced = bool(
        np.isfinite(auc)
        and auc >= 0.55
        and np.isfinite(path_ic)
        and path_ic >= 0.04
        and dsr > 0.95
        and np.isfinite(sharpe)
        and sharpe > 1.0
    )
    return StageBCell(
        ind,
        dirn,
        win,
        hold,
        structure,
        n,
        mean_pnl,
        sharpe,
        auc,
        path_ic,
        float(dsr),
        n_study,
        advanced,
        ci,
    )


def _auc(y: np.ndarray, score: np.ndarray) -> float:
    from sklearn.metrics import roc_auc_score

    try:
        return float(roc_auc_score(y, score))
    except ValueError:
        return float("nan")
