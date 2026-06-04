"""Generate today's $SPX KDE S/R + GEX levels as a thinkorswim study (Task 1).

ThinkScript cannot run the KDE computation (the earlier roster decision: KDE / gamma
flip / walls are *levels-as-alerts*, not live ThinkScript). So this script computes the
levels in Python — the EXACT ``optionsr.indicators.tsp.KdeSupportResistance`` on I:SPX
5-min bars, plus gamma flip / call & put walls / max pain from the latest capture-store
GEX + chain partitions — and emits a **generated ThinkScript study** with the levels
hardcoded as horizontal plots + ``Alert()`` touch conditions. The operator pastes it into
TOS once each morning (the 60-second routine is in ``docs/zero_dte/DISCRETIONARY_PLAYBOOK.md``).

HONEST LABEL (carried in every generated study header): the KDE *underlying* directional
edge is validated (signal study 2026-06-04: path-IC 0.045, hit-rate 0.73 on the OPEN-window
support-touch long), but the 0DTE *option-structure* expression of it FAILED the four-metric
advancement gate net of spread-crossing costs. The levels here are estimates and a decision
aid — not a signal service.

Outputs (under ``data/tos/``, gitignored):
  * ``SPX_levels_YYYY-MM-DD.csv``                — (level, kind, strength)
  * ``OptionsRR_SPX_Levels_YYYY-MM-DD.ts``       — generated ThinkScript study
  * a console summary table.

Fail-loud: if the capture store has no fresh GEX/chain partition (the daemon did not run),
the script raises rather than fabricate dealer-positioning levels. Options data is ORATS/UW
capture only; the KDE underlying is the I:SPX index series.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py \
        [--as-of YYYY-MM-DD] [--touch-tol 1.50] [--max-staleness-days 4]
"""

from __future__ import annotations

import argparse
import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.indicators.tsp.kde_support_resistance import KdeSupportResistance

CAPTURE_ROOT = Path("data/capture/zero_dte")
TOS_OUT = Path("data/tos")

# The honest label that MUST appear in every generated study header (see module docstring).
HONEST_LABEL = (
    "KDE underlying edge validated (study 2026-06-04); option-structure backtest "
    "FAILED net of costs; levels are estimates."
)

DEFAULT_TOUCH_TOL = 1.50  # SPX-point band for a "touch" alert
DEFAULT_MAX_STALENESS_DAYS = 4  # a fresh capture must be within this many days of as-of

# Presentation maps (kind -> TOS constant). Kept module-level so the renderer is pure.
_COLOR = {
    "kde_resistance": "RED",
    "kde_support": "GREEN",
    "gamma_flip": "YELLOW",
    "call_wall": "CYAN",
    "put_wall": "MAGENTA",
    "max_pain": "GRAY",
}
_SOUND = {
    "kde_resistance": "Ring",
    "kde_support": "Ring",
    "gamma_flip": "Chimes",
    "call_wall": "Bell",
    "put_wall": "Bell",
    "max_pain": "NoSound",
}


@dataclass(frozen=True)
class Level:
    """One chart level. ``strength`` is in (0, 1] for KDE + walls, ``None`` otherwise."""

    name: str  # unique ThinkScript identifier: R1..R4, S1..S4, GFLIP, CWALL, PWALL, MAXPAIN
    kind: str  # one of _COLOR keys
    price: float
    strength: float | None


class CaptureUnavailableError(RuntimeError):
    """Raised (fail-loud) when the capture store has no fresh data — never fabricate."""


def _f(v: object) -> float | None:
    """NaN-safe float coercion."""
    try:
        out = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if np.isnan(out) else out


# --- KDE support/resistance (the validated underlying edge) -------------------


def _load_spx_5m() -> pd.DataFrame:
    """I:SPX 5-min RTH bars via the EXACT prereg loader call. Hermetic (local parquet)."""
    return load_intraday("I:SPX", "5m", source="auto", rth_only=True)


def compute_kde_levels(df: pd.DataFrame) -> list[Level]:
    """Latched KDE S/R levels at the latest bar, via the EXACT canonical indicator.

    Returns resistances (R1..) strongest-first, then supports (S1..), skipping NaN slots.
    """
    ind = KdeSupportResistance()  # canonical KdeSrParams() defaults — no parameter search
    res = ind.compute(df)
    t = len(df) - 1
    levels: list[Level] = []
    for j in range(1, ind.params.levels_per_side + 1):
        price = _f(res.metadata[f"r{j}_price"].iloc[t])
        if price is not None:
            levels.append(
                Level(f"R{j}", "kde_resistance", price, _f(res.metadata[f"r{j}_strength"].iloc[t]))
            )
    for j in range(1, ind.params.levels_per_side + 1):
        price = _f(res.metadata[f"s{j}_price"].iloc[t])
        if price is not None:
            levels.append(
                Level(f"S{j}", "kde_support", price, _f(res.metadata[f"s{j}_strength"].iloc[t]))
            )
    return levels


# --- dealer-positioning levels (capture store; Tier-F context, labelled estimates) ---


def _gamma_flip(g: pd.DataFrame, spot: float | None = None) -> float | None:
    """Per-strike net-GEX sign-flip estimate of the gamma-flip ("zero gamma") strike.

    The flip is the strike band where per-strike ``total_gex`` (call_gex + put_gex) transitions
    from put-dominated (negative) to call-dominated (positive). Strikes with exactly zero GEX
    (the far OTM tail) are dropped; the zero-crossing is linearly interpolated and, when several
    exist, the one NEAREST ``spot`` is returned. An ESTIMATE — not SpotGamma's proprietary
    aggregate Zero Gamma (a single snapshot can be net short gamma at every strike, in which
    case no flip exists and ``None`` is returned).
    """
    g = g.dropna(subset=["strike", "total_gex"])
    g = g[g["total_gex"] != 0.0].sort_values("strike")
    if len(g) < 2:
        return None
    strikes = g["strike"].to_numpy(dtype=float)
    tg = g["total_gex"].to_numpy(dtype=float)
    crossings: list[float] = []
    for i in range(1, len(tg)):
        if np.sign(tg[i - 1]) != np.sign(tg[i]):
            x0, x1, y0, y1 = strikes[i - 1], strikes[i], tg[i - 1], tg[i]
            frac = -y0 / (y1 - y0) if y1 != y0 else 0.0
            crossings.append(float(x0 + frac * (x1 - x0)))
    if not crossings:
        return None
    if spot is None:
        return crossings[0]
    return min(crossings, key=lambda x: abs(x - spot))


def _max_pain(chain_front: pd.DataFrame) -> float | None:
    """Max-pain strike from open interest: the settle that minimises total option intrinsic."""
    c = chain_front.dropna(subset=["strike"]).copy()
    c["oi"] = c["oi"].fillna(0.0)
    if c.empty or float(c["oi"].sum()) <= 0.0:
        return None
    calls = c[c["right"] == "C"].groupby("strike")["oi"].sum()
    puts = c[c["right"] == "P"].groupby("strike")["oi"].sum()
    strikes = sorted(set(calls.index) | set(puts.index))
    best_k: float | None = None
    best_pain: float | None = None
    for k in strikes:
        pain = float(
            sum(oi * max(0.0, k - s) for s, oi in calls.items())
            + sum(oi * max(0.0, s - k) for s, oi in puts.items())
        )
        if best_pain is None or pain < best_pain:
            best_pain, best_k = pain, float(k)
    return best_k


def compute_gex_levels(
    gex_df: pd.DataFrame, chain_df: pd.DataFrame, spot: float | None = None
) -> list[Level]:
    """Gamma flip / call wall / put wall / max pain from the latest capture snapshot.

    Walls' ``strength`` = |GEX| normalised within the wall pair (dominant wall = 1.0); flip
    and max pain carry no strength. The front expiry is the latest GEX snapshot's expiry.
    ``spot`` (the I:SPX reference close) disambiguates the gamma-flip crossing nearest price.
    """
    g = gex_df[gex_df["snapshot_ts"] == gex_df["snapshot_ts"].max()].copy()
    if g.empty:
        return []
    expiries = g["expiry"].dropna()
    front_expiry = expiries.mode().iloc[0] if not expiries.empty else None
    if front_expiry is not None:
        g = g[g["expiry"] == front_expiry]

    levels: list[Level] = []
    gf = _gamma_flip(g, spot)
    if gf is not None:
        levels.append(Level("GFLIP", "gamma_flip", gf, None))

    call_mag = _f(g["call_gex"].max()) or 0.0
    put_mag = _f(g["put_gex"].abs().max()) or 0.0
    max_mag = max(call_mag, put_mag)
    if call_mag > 0.0:
        cw = _f(g.loc[g["call_gex"].idxmax(), "strike"])
        if cw is not None:
            levels.append(Level("CWALL", "call_wall", cw, round(call_mag / max_mag, 6)))
    if put_mag > 0.0:
        pw = _f(g.loc[g["put_gex"].abs().idxmax(), "strike"])
        if pw is not None:
            levels.append(Level("PWALL", "put_wall", pw, round(put_mag / max_mag, 6)))

    c = chain_df[chain_df["expiry"] == front_expiry] if front_expiry is not None else chain_df
    if not c.empty:
        c = c[c["snapshot_ts"] == c["snapshot_ts"].max()]
    mp = _max_pain(c) if not c.empty else None
    if mp is not None:
        levels.append(Level("MAXPAIN", "max_pain", mp, None))
    return levels


# --- capture-store reading (fail-loud on missing / stale partitions) ----------


def _read_capture(
    table: str, capture_root: Path, as_of: dt.date, max_staleness_days: int
) -> pd.DataFrame:
    """Read the latest ``date=`` partition for ``table``; raise if missing, empty, or stale."""
    pdir = capture_root / table
    files = sorted(pdir.glob("date=*.parquet"))
    if not files:
        raise CaptureUnavailableError(
            f"no {table} capture partition under {pdir} — run "
            f"`capture_spx.py --eod` first (levels are never fabricated)"
        )
    latest = files[-1]
    part_date = dt.date.fromisoformat(latest.stem.split("=", 1)[1])
    if (as_of - part_date).days > max_staleness_days:
        raise CaptureUnavailableError(
            f"latest {table} capture partition is {part_date}, > {max_staleness_days}d "
            f"before as-of {as_of}; refusing to fabricate levels — run the capture daemon"
        )
    df = pd.read_parquet(latest)
    if df.empty:
        raise CaptureUnavailableError(f"{table} capture partition {latest} is empty")
    return df


# --- rendering ----------------------------------------------------------------


def _weight(lv: Level) -> int:
    if lv.kind in ("kde_resistance", "kde_support"):
        return 3 if lv.name in ("R1", "S1") else 1
    if lv.kind in ("gamma_flip", "call_wall", "put_wall"):
        return 2
    return 1  # max_pain


def _desc(lv: Level) -> str:
    if lv.kind == "kde_resistance":
        return f"{lv.name} KDE resistance @{lv.price:.2f} (str {lv.strength:.2f})"
    if lv.kind == "kde_support":
        return f"{lv.name} KDE support @{lv.price:.2f} (str {lv.strength:.2f})"
    pretty = {
        "gamma_flip": "Gamma flip",
        "call_wall": "Call wall",
        "put_wall": "Put wall",
        "max_pain": "Max pain",
    }
    return f"{pretty[lv.kind]} @{lv.price:.2f}"


def render_csv(levels: list[Level]) -> str:
    """Deterministic (level, kind, strength) CSV. Blank strength for flip/max-pain."""
    out = ["level,kind,strength"]
    for lv in levels:
        strength = "" if lv.strength is None else f"{lv.strength:.3f}"
        out.append(f"{lv.price:.2f},{lv.kind},{strength}")
    return "\n".join(out) + "\n"


def render_thinkscript(
    levels: list[Level],
    *,
    as_of: dt.date,
    spx_ref: float,
    spx_bar_ts: str,
    gex_snapshot_ts: str,
    touch_tol: float,
) -> str:
    """Render the generated ThinkScript study (deterministic; golden-tested)."""
    out = [
        "# OptionsRR_SPX_Levels — GENERATED, do not edit by hand.",
        f"# Generated for {as_of} | $SPX (I:SPX) ref {spx_ref:.2f} | GEX snapshot {gex_snapshot_ts}.",
        f"# KDE S/R computed on I:SPX 5m bars through {spx_bar_ts} (the latest session on file).",
        "#",
        f"# {HONEST_LABEL}",
        "# Paste into thinkorswim once each morning on a $SPX chart:",
        "#   Studies > Edit studies... > Create > paste > OK. Re-paste daily (levels are dated).",
        "",
        "declare upper;",
        "",
        f"def tol = {touch_tol:.2f};   # SPX-point touch tolerance",
        "",
    ]
    for lv in levels:
        out += [
            f"plot {lv.name} = {lv.price:.2f};",
            f"{lv.name}.SetPaintingStrategy(PaintingStrategy.HORIZONTAL);",
            f"{lv.name}.SetDefaultColor(Color.{_COLOR[lv.kind]});",
            f"{lv.name}.SetLineWeight({_weight(lv)});",
            f"Alert(high >= {lv.name} - tol and low <= {lv.name} + tol, "
            f'"{_desc(lv)} touch", Alert.BAR, Sound.{_SOUND[lv.kind]});',
            "",
        ]
    out.append(
        f'AddLabel(yes, "SPX KDE/GEX levels {as_of} (estimates — not a signal)", Color.WHITE);'
    )
    return "\n".join(out) + "\n"


def _summary_table(levels: list[Level]) -> str:
    rows = ["  kind            name      level   strength", "  " + "-" * 42]
    for lv in levels:
        strength = "  —  " if lv.strength is None else f"{lv.strength:5.3f}"
        rows.append(f"  {lv.kind:<15} {lv.name:<6} {lv.price:9.2f}   {strength}")
    return "\n".join(rows)


# --- orchestration ------------------------------------------------------------


def generate(
    *,
    as_of: dt.date,
    touch_tol: float = DEFAULT_TOUCH_TOL,
    max_staleness_days: int = DEFAULT_MAX_STALENESS_DAYS,
    capture_root: Path = CAPTURE_ROOT,
    tos_out: Path = TOS_OUT,
    spx_df: pd.DataFrame | None = None,
    gex_df: pd.DataFrame | None = None,
    chain_df: pd.DataFrame | None = None,
    write: bool = True,
) -> dict:
    """Compute levels and (optionally) write the CSV + ThinkScript. Frames may be injected."""
    if spx_df is None:
        spx_df = _load_spx_5m()
    spx_ref = float(spx_df["close"].iloc[-1])
    spx_bar_ts = (
        str(spx_df["timestamp"].iloc[-1])
        if "timestamp" in spx_df.columns
        else f"{as_of} (no ts col)"
    )
    kde_levels = compute_kde_levels(spx_df)

    if gex_df is None:
        gex_df = _read_capture("gex", capture_root, as_of, max_staleness_days)
    if chain_df is None:
        chain_df = _read_capture("chain", capture_root, as_of, max_staleness_days)
    gex_snapshot_ts = str(gex_df["snapshot_ts"].max())
    gex_levels = compute_gex_levels(gex_df, chain_df, spx_ref)

    levels = kde_levels + gex_levels
    csv_text = render_csv(levels)
    ts_text = render_thinkscript(
        levels,
        as_of=as_of,
        spx_ref=spx_ref,
        spx_bar_ts=spx_bar_ts,
        gex_snapshot_ts=gex_snapshot_ts,
        touch_tol=touch_tol,
    )

    csv_path = tos_out / f"SPX_levels_{as_of}.csv"
    ts_path = tos_out / f"OptionsRR_SPX_Levels_{as_of}.ts"
    if write:
        tos_out.mkdir(parents=True, exist_ok=True)
        csv_path.write_text(csv_text)
        ts_path.write_text(ts_text)
    return {
        "as_of": as_of,
        "spx_ref": spx_ref,
        "gex_snapshot_ts": gex_snapshot_ts,
        "levels": levels,
        "csv_text": csv_text,
        "thinkscript": ts_text,
        "csv_path": csv_path,
        "ts_path": ts_path,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--as-of",
        type=dt.date.fromisoformat,
        default=None,
        help="capture/levels date (default: today)",
    )
    ap.add_argument(
        "--touch-tol", type=float, default=DEFAULT_TOUCH_TOL, help="SPX-point touch tolerance"
    )
    ap.add_argument(
        "--max-staleness-days",
        type=int,
        default=DEFAULT_MAX_STALENESS_DAYS,
        help="fail if capture older",
    )
    ap.add_argument("--capture-root", type=Path, default=CAPTURE_ROOT)
    ap.add_argument("--tos-out", type=Path, default=TOS_OUT)
    args = ap.parse_args()
    as_of = args.as_of or dt.date.today()

    try:
        res = generate(
            as_of=as_of,
            touch_tol=args.touch_tol,
            max_staleness_days=args.max_staleness_days,
            capture_root=args.capture_root,
            tos_out=args.tos_out,
        )
    except CaptureUnavailableError as exc:
        raise SystemExit(f"capture unavailable — {exc}") from exc

    print(
        f"$SPX levels for {as_of}  (I:SPX ref {res['spx_ref']:.2f}, GEX snapshot {res['gex_snapshot_ts']})"
    )
    print(_summary_table(res["levels"]))
    print(f"\n  HONEST LABEL: {HONEST_LABEL}")
    print(f"  wrote {res['csv_path']}")
    print(f"  wrote {res['ts_path']}  (paste into thinkorswim once each morning)")


if __name__ == "__main__":
    main()
