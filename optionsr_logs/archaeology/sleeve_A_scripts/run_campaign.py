"""Run the Sleeve-A (Strategy 006) v2 meta-label campaign: H0, H1 (and H2 if GEX).

Pipeline: events panel -> directional debit-vertical sim (cached dte[1,30]
chains) -> per-event option PnL + win label -> indicator+S-IV feature matrix
-> H0 baseline + H1/H2 CPCV gate runs. Writes artifacts to
optionsr_logs/sleeve_A_trend_metalabel/.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/sleeve_A/run_campaign.py [--with-h2]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import pandas as pd

from optionsr.data.adjusted import load_adjusted_ohlcv
from optionsr.sleeves.A.campaign import run_baseline, run_meta_hypothesis
from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
from optionsr.sleeves.A.features import build_feature_matrix
from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import make_cached_chain_loader
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import load_massive_panel
from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23

ART = Path("optionsr_logs/sleeve_A_trend_metalabel")
START = dt.date(2021, 1, 1)
END = dt.date(2026, 5, 20)


def _fail_s3():
    raise RuntimeError("S3 access attempted — campaign is cache-only for OHLCV")


def _make_underlying_loader(panel: pd.DataFrame):
    closes: dict[str, pd.Series] = {}
    for tk in panel.index.get_level_values("ticker").unique():
        s = panel.xs(tk, level="ticker")["close"].dropna().sort_index()
        s.index = pd.DatetimeIndex(s.index).normalize()
        closes[str(tk).upper()] = s

    def _loader(ticker: str, date: dt.date) -> float | None:
        s = closes.get(ticker.upper())
        if s is None or s.empty:
            return None
        val = s.asof(pd.Timestamp(date))  # close on/before date (handles holidays)
        return float(val) if pd.notna(val) else None

    return _loader


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-h2", action="store_true", help="also run H2 (needs GEX features)")
    args = ap.parse_args()

    ART.mkdir(parents=True, exist_ok=True)
    tickers = list(PILOT_UNIVERSE_23)
    events = pd.read_parquet(ART / "events_panel.parquet")
    events["trade_date"] = pd.to_datetime(events["trade_date"])
    events["exit_date"] = pd.to_datetime(events["exit_date"])

    # Two panels, by the PR-Data-Split-Adjustment contract:
    #   * adj_panel  — split-ADJUSTED; feeds indicator features (continuous
    #     price-path reads). Events (events_panel.parquet) are also built on
    #     adjusted data by build_events.py.
    #   * raw_panel  — RAW spot; feeds the option sim's underlying loader, which
    #     prices against RAW contemporaneous chains. Adjusting spot but not the
    #     (contemporaneous) strikes would corrupt every moneyness. No onset hold
    #     spans a split ex-date, so raw spot/chains are always on one scale.
    adj_panel = load_adjusted_ohlcv(
        tickers,
        start=START,
        end=END,
        cache_dir=Path("data/cache/massive"),
        client_factory=_fail_s3,
    )
    raw_panel = load_massive_panel(
        tickers,
        start=START,
        end=END,
        cache_dir=Path("data/cache/massive"),
        client_factory=_fail_s3,
    )

    # --- 1. Directional option-PnL sim over every event ---------------------
    chain_loader = make_cached_chain_loader(dte_low=1, dte_high=30)
    underlying_loader = _make_underlying_loader(raw_panel)  # RAW spot vs RAW chains
    pnl, skips = simulate_debit_vertical_pnl(
        events[["ticker", "trade_date", "exit_date"]],
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
    )
    pnl.to_parquet(ART / "sim_pnl.parquet", index=False)
    skips.to_parquet(ART / "sim_skips.parquet", index=False)
    print(f"sim: {len(pnl)} priced, {len(skips)} skipped")
    if len(skips):
        print("skip reasons:\n", skips["reason"].value_counts().to_string())
    print("settle modes:\n", pnl["settle_mode"].value_counts().to_string())

    # --- 2. Priced-event matrix (chronological, pooled) ---------------------
    priced = pnl.dropna(subset=["net_pnl", "ret_on_debit"]).copy()
    priced = priced.sort_values("trade_date").reset_index(drop=True)
    priced["win"] = (priced["net_pnl"] > 0).astype(int)

    feats = build_feature_matrix(priced[["ticker", "trade_date"]], adj_panel, with_siv=True)
    feats = feats.reset_index(drop=True)

    # --- 3. Optional GEX features (H2) --------------------------------------
    gex_cols: list[str] = []
    if args.with_h2:
        gex_path = ART / "gex_features.parquet"
        if not gex_path.is_file():
            raise SystemExit(f"--with-h2 requires {gex_path} (run backfill_gex.py first)")
        gex = pd.read_parquet(gex_path)
        gex["trade_date"] = pd.to_datetime(gex["trade_date"]).dt.normalize()
        key = priced[["ticker", "trade_date"]].copy()
        key["trade_date"] = key["trade_date"].dt.normalize()
        merged = key.merge(gex, on=["ticker", "trade_date"], how="left")
        gex_cols = [c for c in gex.columns if c not in ("ticker", "trade_date")]
        for c in gex_cols:
            feats[c] = merged[c].to_numpy()

    win = priced["win"]
    ret = priced["ret_on_debit"]

    # --- 4. Hypotheses ------------------------------------------------------
    results = []
    h0 = run_baseline(ret, win, priced, confluence_grade="double-stack")
    results.append(h0.to_dict())
    print(
        f"\nH0: n={h0.n_events} win%={h0.win_rate_all:.3f} sharpe={h0.post_cost_sharpe:.3f} dsr={h0.dsr:.4f}"
    )

    siv_and_ind = [c for c in feats.columns if c not in gex_cols]
    h1 = run_meta_hypothesis(
        "H1_indicators_siv",
        feats[siv_and_ind],
        win,
        ret,
        priced,
        trial_count=2,
        confluence_grade="double-stack",
    )
    results.append(h1.to_dict())
    print(
        f"H1: n={h1.n_events} taken={h1.n_taken} auc={h1.auc} sharpe={h1.post_cost_sharpe:.3f} "
        f"dsr={h1.dsr:.4f} lock025_pass={h1.lock025_pass}"
    )

    if args.with_h2:
        h2 = run_meta_hypothesis(
            "H2_indicators_siv_gex",
            feats,
            win,
            ret,
            priced,
            trial_count=2,
            confluence_grade="triple-stack",
        )
        results.append(h2.to_dict())
        print(
            f"H2: n={h2.n_events} taken={h2.n_taken} auc={h2.auc} sharpe={h2.post_cost_sharpe:.3f} "
            f"dsr={h2.dsr:.4f} lock025_pass={h2.lock025_pass}"
        )

    out = {
        "as_of": str(dt.datetime.now(tz=dt.UTC)),
        "n_priced_events": len(priced),
        "n_features_indicators_siv": len(siv_and_ind),
        "n_features_gex": len(gex_cols),
        "results": results,
    }
    (ART / "campaign_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(f"\nwrote {ART/'campaign_results.json'}")


if __name__ == "__main__":
    main()
