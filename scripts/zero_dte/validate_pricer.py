"""Validate the 0DTE pricer against captured real chain mids (Task 3 hook).

As the forward capture (``capture_spx.py``) accrues real SPXW 0DTE marks, this
reprices each captured leg with the frozen prior-EOD ORATS smile and reports the
error distribution (pricer mark − captured mid). The error MODEL — when the
frozen-smile approximation breaks, and by how much on vol days — is the
deliverable of the NEXT PR; this script just measures, and is a no-op-with-a-
clear-message until enough captures exist.

Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/validate_pricer.py
"""

from __future__ import annotations

import datetime as dt
import glob

import pandas as pd

from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure

CAPTURE = "data/capture/zero_dte"
RATE = 0.04  # placeholder; the real pricer reads this from ORATS cores


def _load(table: str) -> pd.DataFrame:
    files = sorted(glob.glob(f"{CAPTURE}/{table}/*.parquet"))
    if not files:
        return pd.DataFrame()
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def main() -> None:
    chain = _load("chain")
    if chain.empty:
        print("no captured chains yet — run scripts/zero_dte/capture_spx.py first.")
        return

    # Frozen smile per (snapshot, expiry): prefer the ORATS leg (authoritative IV).
    rows = []
    for (snap, expiry), grp in chain.groupby(["snapshot_ts", "expiry"]):
        orats = grp[grp["source"].str.startswith("orats")]
        smile_src = orats if len(orats) >= 3 else grp
        ivs = smile_src.dropna(subset=["iv", "strike"])
        if len(ivs) < 3:
            continue
        smile = Smile.from_chain(ivs["strike"].to_numpy(), ivs["iv"].to_numpy())
        # spot at this snapshot
        spot_df = _load("spot")
        spot_row = spot_df[spot_df["snapshot_ts"] == snap]
        if spot_row.empty:
            continue
        spot = float(spot_row["spot"].iloc[0])
        now = pd.Timestamp(snap).tz_convert(None).to_pydatetime()
        try:
            exp_date = dt.date.fromisoformat(str(expiry)[:10])
        except ValueError:
            continue
        marks = grp.dropna(subset=["mid", "iv", "strike"])
        for _, r in marks.iterrows():
            leg = [Leg(float(r["strike"]), r["right"] == "C", 1.0)]
            model = price_structure(leg, spot, now, exp_date, smile, RATE)
            rows.append(
                {
                    "snapshot_ts": snap,
                    "expiry": expiry,
                    "strike": r["strike"],
                    "right": r["right"],
                    "source": r["source"],
                    "captured_mid": float(r["mid"]),
                    "model": model,
                    "abs_err": abs(model - float(r["mid"])),
                    "moneyness": float(r["strike"]) / spot - 1.0,
                }
            )

    if not rows:
        print(
            "not enough captured (mid, iv) data to validate yet — the error model "
            "accrues as captures continue. (This is expected on day 1.)"
        )
        return
    df = pd.DataFrame(rows)
    print(
        f"=== pricer-vs-captured error ({len(df)} legs across "
        f"{df['snapshot_ts'].nunique()} snapshot(s)) ==="
    )
    print(
        f"  abs error: mean {df['abs_err'].mean():.3f}  median {df['abs_err'].median():.3f}  "
        f"p95 {df['abs_err'].quantile(0.95):.3f}"
    )
    atm = df[df["moneyness"].abs() <= 0.01]
    if len(atm):
        print(f"  ATM (±1%): mean abs error {atm['abs_err'].mean():.3f} over {len(atm)} legs")
    print(
        "  (frozen-smile approximation; intraday IV dynamics unmodelled — the "
        "error MODEL is the next PR's deliverable, not asserted here.)"
    )


if __name__ == "__main__":
    main()
