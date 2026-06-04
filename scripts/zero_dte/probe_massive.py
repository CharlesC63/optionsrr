"""Massive entitlement probe (PR-0DTE-Data-Expansion Task 0) — measure, don't assume.

Makes real Massive REST calls to map what the subscription actually serves for the
0DTE program: SPY minute-bar lookback depth, I:SPX index aggregates, options
(contracts / chain snapshot / per-contract minute bars), and short volume. Each
probe is isolated (a 403/404 on one endpoint is recorded, never aborts the run).
Prints a matrix and writes a JSON artifact under ``data/cache/`` (gitignored).

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/probe_massive.py
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from optionsr.data.massive import MassiveApiError, MassiveAuthError, MassiveClient

OUT = Path("data/cache/massive_probe.json")


def _try(fn) -> dict[str, Any]:
    try:
        return {"ok": True, **fn()}
    except (MassiveAuthError, MassiveApiError) as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": str(exc)[:200]}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": str(exc)[:200]}


def _depth_probe(cli: MassiveClient, ticker: str, timespan: str) -> dict[str, Any]:
    """For each lookback window, probe a 2-day slice that far back; record bar count."""
    today = dt.date.today()
    windows = {"30d": 30, "1y": 365, "2y": 730, "5y": 1825}
    served: dict[str, Any] = {}
    for label, days in windows.items():
        start = today - dt.timedelta(days=days)
        end = start + dt.timedelta(days=3)
        res = _try(
            lambda s=start, e=end: {
                "bars": len(
                    cli.aggregates(ticker, 1, timespan, s.isoformat(), e.isoformat(), max_pages=1)
                )
            }
        )
        served[label] = res
    return {"depth": served}


def main() -> None:
    cli = MassiveClient()  # fails loud if MASSIVE_API_KEY absent
    today = dt.date.today()
    recent_start = (today - dt.timedelta(days=6)).isoformat()
    recent_end = today.isoformat()
    matrix: dict[str, Any] = {"probed_at": dt.datetime.now(tz=dt.UTC).isoformat()}

    # 1) SPY minute bars — recent volume + lookback depth.
    def _spy_recent() -> dict[str, Any]:
        rows = cli.aggregates("SPY", 1, "minute", recent_start, recent_end)
        return {"recent_1m_bars": len(rows), "first_t": rows[0]["t"] if rows else None}

    matrix["spy_1m_recent"] = _try(_spy_recent)
    matrix["spy_1m_lookback"] = _try(lambda: _depth_probe(cli, "SPY", "minute"))

    # 2) I:SPX index aggregates — entitled? minute + daily, depth.
    matrix["ispx_1m_recent"] = _try(
        lambda: {"bars": len(cli.aggregates("I:SPX", 1, "minute", recent_start, recent_end))}
    )
    matrix["ispx_day_recent"] = _try(
        lambda: {
            "bars": len(
                cli.aggregates(
                    "I:SPX", 1, "day", (today - dt.timedelta(days=30)).isoformat(), recent_end
                )
            )
        }
    )
    matrix["ispx_day_lookback"] = _try(lambda: _depth_probe(cli, "I:SPX", "day"))

    # 3) Options — contracts listing, chain snapshot, per-contract minute bars.
    def _contracts() -> dict[str, Any]:
        for under in ("SPX", "I:SPX"):
            j = cli.get(
                "/v3/reference/options/contracts",
                params={"underlying_ticker": under, "limit": 50},
            )
            rows = j.get("results") or []
            if rows:
                return {
                    "underlying_used": under,
                    "count": len(rows),
                    "sample_ticker": rows[0].get("ticker"),
                    "sample_expiry": rows[0].get("expiration_date"),
                }
        return {"underlying_used": None, "count": 0}

    matrix["options_contracts"] = _try(_contracts)

    matrix["options_chain_snapshot"] = _try(
        lambda: {
            "results": len(
                cli.get("/v3/snapshot/options/SPX", params={"limit": 25}).get("results") or []
            )
        }
    )

    # per-contract minute bars for a sample contract (if we found one)
    sample = matrix["options_contracts"].get("sample_ticker")
    if sample:
        matrix["options_contract_1m"] = _try(
            lambda: {
                "contract": sample,
                "bars": len(
                    cli.aggregates(
                        sample,
                        1,
                        "minute",
                        (today - dt.timedelta(days=30)).isoformat(),
                        recent_end,
                        max_pages=1,
                    )
                ),
            }
        )
    else:
        matrix["options_contract_1m"] = {"ok": False, "error": "no_sample_contract"}

    # 4) Short volume (off-exchange ATS) — dark-pool-adjacent vs UW prints.
    matrix["short_volume"] = _try(
        lambda: {
            "results": len(
                cli.get(
                    "/stocks/v1/short-volume",
                    params={"ticker": "SPY", "date": (today - dt.timedelta(days=4)).isoformat()},
                ).get("results")
                or cli.get("/stocks/v1/short-volume", params={"ticker": "SPY"}).get("results")
                or []
            )
        }
    )

    # 5) WebSocket — note only (no streaming this PR).
    matrix["websocket"] = {"note": "not probed (no streaming work this PR); see websocket llms.txt"}

    cli.close()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(matrix, indent=2, default=str))

    print("=== Massive entitlement matrix ===")
    print(json.dumps(matrix, indent=2, default=str))
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
