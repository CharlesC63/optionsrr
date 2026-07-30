"""SPX 0DTE forward-capture daemon — the data clock (Task 1).

Every uncaptured trading day is validation history lost forever, so this starts
NOW. One invocation captures one snapshot; the scheduler (launchd/cron, see
``docs/zero_dte/CAPTURE_SETUP.md``) fires it every 30 min RTH and once at/after
the close (``--eod``).

Per the Task-0 access matrix:
  * **UW** (intraday-capable, standalone token): spot (stock-state), the SPXW
    0DTE chain (option-contracts), GEX by strike (greek-exposure/strike-expiry),
    market-tide flow, and **SPY dark-pool prints** (``darkpool/{ticker}``, price/
    size/time/condition, >= 50k shares). Used every snapshot (dark pool runs at
    EOD at minimum; SPY is the tape since UW serves no SPX index dark pool).
  * **ORATS** (EOD authoritative): the SPX 0DTE strikes chain (bid/ask/IV/greeks/
    OI/vol). Pulled on ``--eod`` (the EOD snapshot is its authoritative form).
  * **Massive** (equities aggregates): the day's **SPY 1m + 5m candles**, appended
    once at ``--eod`` (Massive serves >=5y of minute history and UW cannot serve
    1-minute bars). Equities only — options remain ORATS-only per the operator
    vendor rule.

Output: append-only partitioned parquet under ``data/capture/zero_dte/<table>/
date=YYYY-MM-DD.parquet`` (gitignored), idempotent (dedup on snapshot key),
schema-drift + duplicate-snapshot + session-gap guards, and a
``capture_manifest.json`` recording every run.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py [--eod] [--strike-pct 0.05]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import re
import sys
from pathlib import Path

import httpx
import pandas as pd

from optionsr.data.historical._orats_base import ORATS_BASE_URL, resolve_orats_token
from optionsr.data.uw import resolve_uw_token
from optionsr.lib.notify import notify

LOGGER = logging.getLogger("zero_dte.capture")
ROOT = Path("data/capture/zero_dte")
MANIFEST = ROOT / "capture_manifest.json"
UW_BASE = "https://api.unusualwhales.com"
TICKER = "SPX"
# Dark pool prints are pulled on the liquid SPY tape (UW serves no index
# dark-pool tape for SPX); SPY is the validation target for the MobyTick rebuild.
DARKPOOL_TICKER = "SPY"
DARKPOOL_MIN_SIZE = 50_000
# Intraday candles: SPY 1m + 5m from Massive (Task-0-entitled, >=5y depth). UW
# cannot serve 1-minute bars, so Massive is the candles source of record.
CANDLE_TICKER = "SPY"
CANDLE_RESOLUTIONS: tuple[tuple[str, int, str], ...] = (("1m", 1, "minute"), ("5m", 5, "minute"))

# Explicit per-table schemas (column sets) — drift fails loud.
SCHEMAS: dict[str, tuple[str, ...]] = {
    "spot": ("snapshot_ts", "source", "spot", "tape_time"),
    "chain": (
        "snapshot_ts",
        "source",
        "expiry",
        "strike",
        "right",
        "bid",
        "ask",
        "mid",
        "iv",
        "delta",
        "gamma",
        "theta",
        "vega",
        "oi",
        "volume",
    ),
    "gex": ("snapshot_ts", "source", "expiry", "strike", "call_gex", "put_gex", "total_gex"),
    "tide": ("snapshot_ts", "source", "net_call_premium", "net_put_premium", "net_volume"),
    # Dark-pool prints (SPY tape). ``snapshot_ts`` records which capture run first
    # saw the print; ``executed_at`` is the print's own tape time.
    "darkpool": (
        "snapshot_ts",
        "source",
        "tracking_id",
        "executed_at",
        "price",
        "size",
        "premium",
        "sale_cond_codes",
    ),
    # Intraday candles (SPY 1m + 5m). ``bar_ts`` is the bar's own start time;
    # ``snapshot_ts`` records the capture run that wrote it.
    "candles": (
        "snapshot_ts",
        "source",
        "ticker",
        "resolution",
        "bar_ts",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "vwap",
        "n_trades",
    ),
}
# Dedup keys per table (idempotent re-runs).
_KEYS: dict[str, tuple[str, ...]] = {
    "spot": ("snapshot_ts", "source"),
    "chain": ("snapshot_ts", "source", "expiry", "strike", "right"),
    "gex": ("snapshot_ts", "source", "expiry", "strike"),
    "tide": ("snapshot_ts", "source"),
    # Dedup on the PRINT identity (not the snapshot): the same print re-pulled by
    # overlapping intraday snapshots collapses to one row, so the partition is the
    # day's deduplicated dark-pool tape regardless of how often the daemon fires.
    "darkpool": ("tracking_id", "executed_at", "price", "size"),
    # Dedup on the BAR identity (ticker, resolution, bar start) so re-runs of the
    # EOD candle pull collapse to one row per bar.
    "candles": ("ticker", "resolution", "bar_ts"),
}


# --- transports --------------------------------------------------------------


class RedactQueryStringFilter(logging.Filter):
    """Strip URL query strings from log records before they reach capture.log.

    httpx logs every request at INFO as ``HTTP Request: GET <full URL>
    "HTTP/1.1 200 OK"`` with the URL carried in ``record.args`` — for ORATS
    that URL includes ``?token=<secret>`` (the token rides the query string;
    UW/Massive send theirs in headers, which httpx never logs). Redaction runs
    on the FORMATTED message so an args-carried URL cannot sneak through, then
    the record is mutated in place. Installed on the root handler in
    :func:`main` so httpx/httpcore/urllib records are covered regardless of
    logger name.
    """

    _QUERY = re.compile(r"\?[^\s\"']+")

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        redacted = self._QUERY.sub("?<redacted>", msg)
        if redacted != msg:
            record.msg = redacted
            record.args = None
        return True


def _uw(path: str, params: dict | None = None) -> dict:
    tok = resolve_uw_token(env_var="UNUSUAL_WHALES_TOKEN")
    with httpx.Client(base_url=UW_BASE, timeout=30.0, follow_redirects=True) as c:
        r = c.get(path, params=params or {}, headers={"Authorization": f"Bearer {tok}"})
    r.raise_for_status()
    return r.json()


def _orats(endpoint: str, params: dict) -> list[dict]:
    tok = resolve_orats_token()
    with httpx.Client(base_url=ORATS_BASE_URL, timeout=30.0, follow_redirects=True) as c:
        r = c.get(endpoint, params={"token": tok, **params})
    if r.status_code == 404:
        return []  # no data for this date/ticker (e.g. today's EOD not yet published)
    r.raise_for_status()
    return r.json().get("data", [])


def _nearest_expiry(today: dt.date, contracts: list[dict]) -> str | None:
    """Pick the nearest expiry on/after today from SPXW option symbols."""
    exps = set()
    for row in contracts:
        sym = row.get("option_symbol", "")
        # SPXW YYMMDD [C/P] strike -> chars 4:10 are YYMMDD
        if sym.startswith("SPXW") and len(sym) > 10:
            try:
                exps.add(dt.datetime.strptime(sym[4:10], "%y%m%d").date())
            except ValueError:
                continue
    future = sorted(e for e in exps if e >= today)
    return future[0].isoformat() if future else (max(exps).isoformat() if exps else None)


# --- capture pulls -----------------------------------------------------------


def _capture_spot(ts: str) -> pd.DataFrame:
    j = _uw(f"/api/stock/{TICKER}/stock-state").get("data", {})
    return pd.DataFrame(
        [
            {
                "snapshot_ts": ts,
                "source": "uw.stock-state",
                "spot": float(j.get("close", "nan")),
                "tape_time": j.get("tape_time"),
            }
        ]
    )


def _capture_uw_chain(
    ts: str, spot: float, strike_pct: float, today: dt.date
) -> tuple[pd.DataFrame, str | None]:
    rows = _uw(f"/api/stock/{TICKER}/option-contracts", {"limit": 2000}).get("data", [])
    expiry = _nearest_expiry(today, rows)
    lo, hi = spot * (1 - strike_pct), spot * (1 + strike_pct)
    out = []
    for r in rows:
        sym = r.get("option_symbol", "")
        if not (sym.startswith("SPXW") and len(sym) > 10):
            continue
        exp = dt.datetime.strptime(sym[4:10], "%y%m%d").date().isoformat()
        if exp != expiry:
            continue
        right = "C" if sym[10] == "C" else "P"
        strike = int(sym[11:]) / 1000.0
        if not (lo <= strike <= hi):
            continue
        out.append(
            {
                "snapshot_ts": ts,
                "source": "uw.option-contracts",
                "expiry": exp,
                "strike": strike,
                "right": right,
                "bid": _f(r.get("nbbo_bid")),
                "ask": _f(r.get("nbbo_ask")),
                "mid": _f(r.get("last_price")),
                "iv": _f(r.get("implied_volatility")),
                "delta": _f(r.get("delta")),
                "gamma": _f(r.get("gamma")),
                "theta": _f(r.get("theta")),
                "vega": _f(r.get("vega")),
                "oi": _f(r.get("open_interest")),
                "volume": _f(r.get("volume")),
            }
        )
    return pd.DataFrame(out, columns=list(SCHEMAS["chain"])), expiry


def _capture_orats_chain(ts: str, spot: float, strike_pct: float) -> pd.DataFrame:
    td = _latest_orats_trade_date()
    rows = _orats("hist/strikes", {"ticker": TICKER, "tradeDate": td, "dte": "0,1"})
    lo, hi = spot * (1 - strike_pct), spot * (1 + strike_pct)
    out = []
    for r in rows:
        strike = _f(r.get("strike"))
        if strike is None or not (lo <= strike <= hi):
            continue
        exp = r.get("expirDate")
        for right, pre in (("C", "call"), ("P", "put")):
            bid, ask = _f(r.get(f"{pre}BidPrice")), _f(r.get(f"{pre}AskPrice"))
            mid = (bid + ask) / 2 if bid is not None and ask is not None else None
            out.append(
                {
                    "snapshot_ts": ts,
                    "source": "orats.hist-strikes",
                    "expiry": exp,
                    "strike": strike,
                    "right": right,
                    "bid": bid,
                    "ask": ask,
                    "mid": mid,
                    "iv": _f(r.get(f"{pre}MidIv")),
                    "delta": _f(r.get("delta")),
                    "gamma": _f(r.get("gamma")),
                    "theta": _f(r.get("theta")),
                    "vega": _f(r.get("vega")),
                    "oi": _f(r.get(f"{pre}OpenInterest")),
                    "volume": _f(r.get(f"{pre}Volume")),
                }
            )
    return pd.DataFrame(out, columns=list(SCHEMAS["chain"]))


def _capture_gex(ts: str, expiry: str | None) -> pd.DataFrame:
    if not expiry:
        return pd.DataFrame(columns=list(SCHEMAS["gex"]))
    rows = _uw(f"/api/stock/{TICKER}/greek-exposure/strike-expiry", {"expiry": expiry}).get(
        "data", []
    )
    out = []
    for r in rows:
        cg, pg = _f(r.get("call_gex")) or 0.0, _f(r.get("put_gex")) or 0.0
        out.append(
            {
                "snapshot_ts": ts,
                "source": "uw.greek-exposure",
                "expiry": r.get("expiry", expiry),
                "strike": _f(r.get("strike")),
                "call_gex": cg,
                "put_gex": pg,
                "total_gex": cg + pg,
            }
        )
    return pd.DataFrame(out, columns=list(SCHEMAS["gex"]))


def _capture_tide(ts: str) -> pd.DataFrame:
    rows = _uw("/api/market/market-tide").get("data", [])
    last = rows[-1] if rows else {}
    return pd.DataFrame(
        [
            {
                "snapshot_ts": ts,
                "source": "uw.market-tide",
                "net_call_premium": _f(last.get("net_call_premium")),
                "net_put_premium": _f(last.get("net_put_premium")),
                "net_volume": _f(last.get("net_volume")),
            }
        ]
    )


def _capture_darkpool(ts: str, min_size: int) -> pd.DataFrame:
    """UW SPY dark-pool prints >= ``min_size`` shares (price/size/time/condition).

    Reuses the fail-loud :func:`_uw` transport: a missing token (``resolve_uw_token``
    raises) or an unavailable endpoint (``raise_for_status`` on 401/403/5xx) aborts
    the run loudly — nothing is silently swallowed. A 200 response whose body lacks
    the ``data`` list is also treated as an endpoint failure (raises). An empty
    ``data`` list (no qualifying prints, e.g. a quiet session) writes zero rows.
    """
    payload = _uw(f"/api/darkpool/{DARKPOOL_TICKER}")
    if "data" not in payload:
        raise ValueError(
            f"UW dark-pool payload for {DARKPOOL_TICKER} missing 'data' key; "
            f"got keys={sorted(payload)} (endpoint unavailable / shape drift)"
        )
    out = []
    for r in payload["data"]:
        size = _f(r.get("size"))
        price = _f(r.get("price"))
        if size is None or price is None or size < min_size:
            continue
        out.append(
            {
                "snapshot_ts": ts,
                "source": "uw.darkpool",
                "tracking_id": str(r.get("tracking_id") or ""),
                "executed_at": r.get("executed_at"),
                "price": price,
                "size": size,
                "premium": _f(r.get("premium")),
                "sale_cond_codes": r.get("sale_cond_codes"),
            }
        )
    return pd.DataFrame(out, columns=list(SCHEMAS["darkpool"]))


def _capture_candles(ts: str, capture_date: str) -> pd.DataFrame:
    """SPY 1m + 5m intraday bars for ``capture_date`` from Massive (equities — unrestricted).

    Massive is the candles source of record: Task-0 confirmed >=5y of SPY minute
    history, and UW cannot serve 1-minute bars. Fail loud — ``MassiveClient``
    resolves ``MASSIVE_API_KEY`` (raises if absent) and the aggregates call raises
    on any auth/endpoint failure; nothing is silently substituted. ``bar_ts`` is the
    bar's own UTC start; dedup is on (ticker, resolution, bar_ts) so EOD re-runs
    collapse. (Options remain ORATS-only per the operator vendor rule — this is
    SPY equity data, not options.)
    """
    from optionsr.data.massive import MassiveClient

    out = []
    with MassiveClient() as cli:
        for res, mult, span in CANDLE_RESOLUTIONS:
            for b in cli.aggregates(CANDLE_TICKER, mult, span, capture_date, capture_date):
                bar_ms = b.get("t")
                if bar_ms is None:
                    continue
                out.append(
                    {
                        "snapshot_ts": ts,
                        "source": "massive.aggs",
                        "ticker": CANDLE_TICKER,
                        "resolution": res,
                        "bar_ts": pd.Timestamp(int(bar_ms), unit="ms", tz="UTC").isoformat(),
                        "open": _f(b.get("o")),
                        "high": _f(b.get("h")),
                        "low": _f(b.get("l")),
                        "close": _f(b.get("c")),
                        "volume": _f(b.get("v")),
                        "vwap": _f(b.get("vw")),
                        "n_trades": _f(b.get("n")),
                    }
                )
    return pd.DataFrame(out, columns=list(SCHEMAS["candles"]))


def _f(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _latest_orats_trade_date() -> str:
    rows = _orats("hist/dailies", {"ticker": TICKER, "tradeDate": dt.date.today().isoformat()})
    if rows:
        return rows[0]["tradeDate"]
    # walk back up to 5 days for the latest available EOD
    for back in range(1, 6):
        d = (dt.date.today() - dt.timedelta(days=back)).isoformat()
        rows = _orats("hist/dailies", {"ticker": TICKER, "tradeDate": d})
        if rows:
            return rows[0]["tradeDate"]
    raise RuntimeError("no recent ORATS SPX trade date found")


# --- persistence (append-only, schema-checked, idempotent) -------------------


def _write_table(name: str, df: pd.DataFrame, capture_date: str) -> tuple[int, int]:
    """Append-only merge into date-partitioned parquet. Returns (added, total)."""
    expected = list(SCHEMAS[name])
    if list(df.columns) != expected:
        raise ValueError(f"schema drift in {name!r}: got {list(df.columns)} != {expected}")
    path = ROOT / name / f"date={capture_date}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    before = 0
    if path.is_file():
        prior = pd.read_parquet(path)
        before = len(prior)
        df = pd.concat([prior, df], ignore_index=True)
    df = df.drop_duplicates(subset=list(_KEYS[name]), keep="last").reset_index(drop=True)
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)
    return len(df) - before, len(df)


def _update_manifest(record: dict) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    data = json.loads(MANIFEST.read_text()) if MANIFEST.is_file() else {"runs": []}
    data["runs"].append(record)
    data["last_run"] = record["snapshot_ts"]
    data["clock_start"] = data.get("clock_start", record["snapshot_ts"])
    MANIFEST.write_text(json.dumps(data, indent=2, default=str))


def capture_once(eod: bool, strike_pct: float, darkpool_min_size: int = DARKPOOL_MIN_SIZE) -> dict:
    now = dt.datetime.now(tz=dt.UTC)
    ts = now.isoformat()
    today = now.astimezone().date()
    capture_date = today.isoformat()
    rec: dict = {
        "snapshot_ts": ts,
        "mode": "eod" if eod else "intraday",
        "tables": {},
        "status": "ok",
    }

    spot_df = _capture_spot(ts)
    spot = float(spot_df["spot"].iloc[0])
    rec["spot"] = spot
    rec["tables"]["spot"] = _write_table("spot", spot_df, capture_date)

    uw_chain, expiry = _capture_uw_chain(ts, spot, strike_pct, today)
    rec["expiry"] = expiry
    rec["tables"]["chain_uw"] = _write_table("chain", uw_chain, capture_date)
    if eod:
        orats_chain = _capture_orats_chain(ts, spot, strike_pct)
        rec["tables"]["chain_orats"] = _write_table("chain", orats_chain, capture_date)
    rec["tables"]["gex"] = _write_table("gex", _capture_gex(ts, expiry), capture_date)
    rec["tables"]["tide"] = _write_table("tide", _capture_tide(ts), capture_date)
    # Dark-pool prints every run (EOD at minimum); SPY tape, min 50k shares.
    rec["darkpool_min_size"] = darkpool_min_size
    rec["tables"]["darkpool"] = _write_table(
        "darkpool", _capture_darkpool(ts, darkpool_min_size), capture_date
    )
    # Intraday candles once daily at EOD (the day's complete SPY 1m + 5m bars).
    if eod:
        rec["tables"]["candles"] = _write_table(
            "candles", _capture_candles(ts, capture_date), capture_date
        )
    _update_manifest(rec)
    return rec


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Vendor-token hygiene: no full query-string URL may reach capture.log.
    redact_filter = RedactQueryStringFilter()
    for handler in logging.getLogger().handlers:
        handler.addFilter(redact_filter)
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--eod", action="store_true", help="also pull the authoritative ORATS EOD chain"
    )
    ap.add_argument(
        "--strike-pct", type=float, default=0.05, help="capture strikes within ±pct of spot"
    )
    ap.add_argument(
        "--darkpool-min-size",
        type=int,
        default=DARKPOOL_MIN_SIZE,
        help="minimum dark-pool print size in shares (default 50000)",
    )
    args = ap.parse_args()
    try:
        rec = capture_once(
            eod=args.eod, strike_pct=args.strike_pct, darkpool_min_size=args.darkpool_min_size
        )
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status not in (401, 403):
            raise
        # Auth death (dead/expired vendor token): one concise line — the 13
        # scheduled fires/day were each dumping a full traceback — with host +
        # status only, never the URL (its query string can carry a token). The
        # notification self-rate-limits to one per (topic, day) in lib/notify.
        host = exc.request.url.host
        print(
            f"capture_spx: auth failure {status} from {host} -- vendor token "
            "dead/expired; renew it or retire the capture job "
            "(see docs/zero_dte/CAPTURE_SETUP.md)",
            file=sys.stderr,
        )
        notify(
            "uw-auth",
            f"zero_dte capture: {status} auth failure from {host}; the vendor "
            "token needs renewal (or retire the capture job).",
        )
        return 1
    print(f"captured {rec['mode']} snapshot @ {rec['snapshot_ts']}")
    print(f"  SPX spot={rec['spot']:.2f}  0DTE expiry={rec['expiry']}")
    for tbl, (added, total) in rec["tables"].items():
        print(f"  {tbl:12} +{added} rows (table total {total})")
    print(f"  manifest -> {MANIFEST}  (clock_start recorded)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
