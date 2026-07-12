#!/usr/bin/env python
"""P1.5 six-dimension institutional AFML data audit driver (GATE 4 prerequisite).

Wires the hermetic dimension engines in ``optionsr.data.audit`` (d1..d6) to the
live substrate — the ONLY place live seams are constructed. Import is
credential-free; only ``main()`` touches the network, and every S3 read is
charged to an :class:`~optionsr.lib.s3_budget.S3Budget` (R4). Data ingress is
bucket-only (R8): no vendor endpoint is referenced anywhere on this path.

Output: ``optionsr_logs/audits/DATA_AUDIT_703_<as_of>/`` with ``report.md``,
``verdicts.json``, ``exceptions.parquet`` (every violating row/day
addressable), and ``data_contract.md``. Exit code: 0 = PASS, 2 =
PASS-WITH-SKIPS (not GATE-4-satisfying — re-run once the skipped seams exist),
1 = FAIL (failures are repair items; the audit re-runs after P1.1/P1.2/P1.3).

The legacy GREEN/AMBER/RED sampler (``optionsr.data.lake_audit``) remains
available via ``--legacy`` with its bars loading repointed to the current
by-ticker lake (the strategy_005 REST loader is archaeologized).

Example (local-mirror-first; S3 only for manifests + the d5 SMV sample)::

    PYTHONPATH=src python scripts/audit_research_lake.py \
        --start 2016-07-05 --end 2026-06-24 --dimensions all
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

_STAGING_DIR = REPO_ROOT / "data" / "cache" / "orats_transcode_staging"
_CEMETERY = REPO_ROOT / "data" / "cemetery.parquet"
_TRIAL_MANIFEST = REPO_ROOT / "optionsr_logs" / "trial_manifest.json"
_IV_VALIDATION = REPO_ROOT / "optionsr_logs" / "build_2026_07_10" / "iv_surface_validation.json"
_TRUNCATED_DISCLOSURE = REPO_ROOT / "config" / "truncated_strike_days.txt"


def _trading_sessions(first: date, last: date) -> Sequence[date]:
    """XNYS sessions in [first, last] (the intraday.py calendar pattern)."""
    import exchange_calendars as xcals

    cal = xcals.get_calendar("XNYS")
    return [ts.date() for ts in cal.sessions_in_range(str(first), str(last))]


def _s3_text(client: Any, bucket: str, key: str, budget: Any) -> str | None:
    budget.charge(requests=1)
    try:
        body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception:
        return None
    budget.charge(nbytes=len(body))
    return body.decode("utf-8")


def _s3_parquet(client: Any, bucket: str, key: str, budget: Any) -> Any:
    import pandas as pd

    budget.charge(requests=1)
    try:
        body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception:
        return None
    budget.charge(nbytes=len(body))
    return pd.read_parquet(io.BytesIO(body))


def _local_month_sidecars() -> dict[str, dict[str, Any]] | None:
    if not _STAGING_DIR.is_dir():
        return None
    out: dict[str, dict[str, Any]] = {}
    for p in sorted(_STAGING_DIR.glob("*/sidecar.json")):
        try:
            s = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(s, dict) and s.get("month"):
            out[str(s["month"])] = s
    return out or None


def _disclosed_truncated_days() -> tuple[str, ...]:
    if not _TRUNCATED_DISCLOSURE.exists():
        return ()
    return tuple(
        line.strip()
        for line in _TRUNCATED_DISCLOSURE.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )


def _smv_spot_sampler_factory(
    client: Any, budget: Any, *, sample_days: int, start: date, end: date
) -> Callable[[], Any]:
    """Sample (ticker, trade_date, stk_px) from raw SMV mirror zips (d5 seam).

    The lake DROPPED ``stkPx`` at transcode (O-0: spot for basis checks comes
    from Massive raw bars) — the only remaining source is the raw mirror zip.
    Bounded: ``sample_days`` zips, evenly spread over the overlap window, every
    GET charged to the budget. The join ticker is the SMV CSV ``ticker`` column
    (equity roots == lake tickers; index sub-roots have no stock bars and drop
    out of the join anyway).
    """

    def _sample() -> Any:
        import pandas as pd

        from optionsr.ingest.orats.strikes_transcode import (
            CANONICAL_BUCKET,
            list_smv_zip_keys,
            read_smv_zip,
        )

        years = list(range(start.year, end.year + 1))
        keys = list_smv_zip_keys(client, years, budget=budget)
        days = sorted(d for d in keys if start <= d <= end)
        if not days:
            return pd.DataFrame(columns=["ticker", "trade_date", "stk_px"])
        step = max(1, len(days) // sample_days)
        picked = days[::step][:sample_days]
        frames = []
        for day in picked:
            budget.charge(requests=1)
            body = client.get_object(Bucket=CANONICAL_BUCKET, Key=keys[day])["Body"].read()
            budget.charge(nbytes=len(body))
            raw = read_smv_zip(body)
            spot = (
                raw.groupby(raw["ticker"].astype(str))["stkPx"]
                .first()
                .rename("stk_px")
                .reset_index()
            )
            spot["trade_date"] = day.isoformat()
            frames.append(spot[["ticker", "trade_date", "stk_px"]])
        return pd.concat(frames, ignore_index=True)

    return _sample


def _write_data_contract(out_dir: Path, thresholds: Sequence[Any]) -> None:
    lines = [
        "# DATA_AUDIT_703 — data contract",
        "",
        "The substrate contract this audit enforces (sources are the pinned",
        "schema constants — the audit re-checks conformance, it never redefines them):",
        "",
        "- **bars** — `optionsr.ingest.massive_bars.schemas.BARS_SCHEMA` (RAW,",
        "  volume float64 by design); lake `massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`;",
        "  manifest `_manifests/massive-stocks.sha256`.",
        "- **strikes** — O-0 contract (`optionsr_logs/build_2026_07_10/O0_SCHEMA_CONTRACT.md`)",
        "  via `optionsr.ingest.orats.schemas._REGISTRY`; PK",
        "  `(trade_date, ticker, expir_date, strike, option_type)`;",
        "  coverage manifest `orats/_manifests/strikes_universe.parquet`.",
        "- **iv_surface** — chain-DERIVED (LOCK-048 am-001 A3), decimals, versioned",
        "  (`derivation_version` in `orats/_manifests/iv_surface_universe.parquet`).",
        "- **corp actions** — `massive-stocks/corpactions/{splits,dividends}.parquet`;",
        "  RAW bars show splits, ORATS `dailies` are adjusted (never mix — the",
        "  moneyness landmine, `docs/architecture/data_dictionary.md`).",
        "- **settlement basis** — entry legs price off ORATS EOD chain quotes;",
        "  settlement uses the Massive RAW close; the residual ORATS `stkPx` vs",
        "  Massive close basis is MEASURED by d5 (closes the O-5 #4 stated",
        "  assumption in `src/optionsr/sleeves/A/iron_condor_sim.py:63-67`).",
        "- **event time** — all lakes calendar-date-keyed, tz-naive; CPCV purging",
        "  is positional (`lib/afml/cpcv.py`), protected by the d6 gap inventory.",
        "- **truncated-day disclosure** — `config/truncated_strike_days.txt`;",
        "  drift in either direction is a d1 exception until re-stamped by PR.",
        "",
        "## Pre-declared thresholds",
        "",
        "| Check | Threshold | Rationale |",
        "|---|---|---|",
    ]
    for t in thresholds:
        lines.append(f"| `{t.check_id}` | {t.description} = {t.value} | {t.rationale} |")
    (out_dir / "data_contract.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="P1.5 six-dimension AFML data audit.")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2016, 7, 5))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 6, 24))
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--out-dir", type=Path, default=Path("optionsr_logs/audits"))
    parser.add_argument("--dimensions", default="all", help="all | comma list, e.g. d1,d4")
    parser.add_argument("--sample-tickers", type=int, default=25)
    parser.add_argument("--sample-days", type=int, default=24)
    parser.add_argument("--budget-requests", type=int, default=5_000)
    parser.add_argument("--budget-gb", type=float, default=5.0)
    parser.add_argument(
        "--skip-s3",
        action="store_true",
        help="local-mirror-only: S3-backed seams become None -> SKIPPED checks",
    )
    parser.add_argument("--legacy", action="store_true", help="run the legacy sampler instead")
    args = parser.parse_args()

    if args.legacy:
        return _legacy_main(args)

    # Imported lazily so --help and unit tests never construct an S3 client.
    import pandas as pd

    from optionsr.data import massive_bars_lake, orats_lake
    from optionsr.data.audit import (
        d1_completeness,
        d2_integrity,
        d3_pit,
        d4_validity,
        d5_recon,
        d6_afml,
    )
    from optionsr.data.audit.types import AuditContext, AuditRun, render_markdown, to_json
    from optionsr.data.historical._orats_base import _get_s3_client
    from optionsr.lib.s3_budget import S3Budget

    budget = S3Budget(
        max_requests=args.budget_requests,
        max_bytes=int(args.budget_gb * 1024**3),
    )
    client = None if args.skip_s3 else _get_s3_client()
    bucket = orats_lake.LAKE_BUCKET

    strikes_manifest = iv_surface_manifest = None
    bars_sha256_lines = corpactions = smv_sampler = None
    if client is not None:
        strikes_manifest = _s3_parquet(client, bucket, orats_lake.UNIVERSE_MANIFEST_KEY, budget)
        iv_surface_manifest = _s3_parquet(
            client, bucket, "orats/_manifests/iv_surface_universe.parquet", budget
        )
        sha_text = _s3_text(client, bucket, "_manifests/massive-stocks.sha256", budget)
        bars_sha256_lines = sha_text.splitlines() if sha_text else None
        splits = _s3_parquet(client, bucket, "massive-stocks/corpactions/splits.parquet", budget)
        dividends = _s3_parquet(
            client, bucket, "massive-stocks/corpactions/dividends.parquet", budget
        )
        if splits is not None and dividends is not None:
            corpactions = {"splits": splits, "dividends": dividends}
        smv_sampler = _smv_spot_sampler_factory(
            client, budget, sample_days=args.sample_days, start=args.start, end=args.end
        )

    ctx = AuditContext(
        as_of=args.as_of,
        start=args.start,
        end=args.end,
        out_dir=args.out_dir,
        trading_sessions=_trading_sessions,
        load_iv=None if client is None else orats_lake.load_iv,
        load_bars=massive_bars_lake.load_raw_bars,
        strikes_manifest=strikes_manifest,
        iv_surface_manifest=iv_surface_manifest,
        bars_sha256_lines=bars_sha256_lines,
        month_sidecars=_local_month_sidecars(),
        corpactions=corpactions,
        cemetery=pd.read_parquet(_CEMETERY) if _CEMETERY.exists() else None,
        trial_manifest=(
            json.loads(_TRIAL_MANIFEST.read_text()) if _TRIAL_MANIFEST.exists() else None
        ),
        smv_spot_sampler=smv_sampler,
        iv_surface_validation=(
            json.loads(_IV_VALIDATION.read_text()) if _IV_VALIDATION.exists() else None
        ),
        sample_tickers=args.sample_tickers,
        sample_days=args.sample_days,
        known_truncated_days=_disclosed_truncated_days(),
    )

    modules = {
        "d1": d1_completeness,
        "d2": d2_integrity,
        "d3": d3_pit,
        "d4": d4_validity,
        "d5": d5_recon,
        "d6": d6_afml,
    }
    wanted = (
        list(modules)
        if args.dimensions == "all"
        else [d.strip() for d in args.dimensions.split(",")]
    )
    unknown = [d for d in wanted if d not in modules]
    if unknown:
        parser.error(f"unknown dimensions {unknown}; choose from {sorted(modules)}")

    dims = []
    for key in wanted:
        mod = modules[key]
        print(f"[audit] running {mod.DIMENSION} — {mod.TITLE}", flush=True)
        dims.append(mod.run(ctx))
    run = AuditRun(as_of=args.as_of, dimensions=tuple(dims))

    out_dir = args.out_dir / f"DATA_AUDIT_703_{args.as_of}"
    out_dir.mkdir(parents=True, exist_ok=True)
    thresholds = [t for key in wanted for t in modules[key].THRESHOLDS]
    (out_dir / "report.md").write_text(render_markdown(run, thresholds=thresholds))
    (out_dir / "verdicts.json").write_text(to_json(run))
    run.all_exceptions().to_parquet(out_dir / "exceptions.parquet", index=False)
    _write_data_contract(out_dir, thresholds)

    print(f"[audit] verdict={run.verdict} budget={budget.snapshot()} -> {out_dir}")
    return {"PASS": 0, "PASS-WITH-SKIPS": 2}.get(run.verdict, 1)


def _legacy_main(args: argparse.Namespace) -> int:
    """The pre-P1.5 GREEN/AMBER/RED sampler, bars repointed to the by-ticker lake."""
    from optionsr.data import lake_audit, orats_lake
    from optionsr.data.adjusted import load_corporate_actions
    from optionsr.data.massive_bars_lake import load_raw_bars

    def load_bars(tickers: list[str], *, start: date, end: date) -> Any:
        return load_raw_bars(tickers, start=start, end=end)

    result = lake_audit.audit_lake(
        chain_tickers=sorted(orats_lake.CHAIN_UNIVERSE),
        single_names=("AAPL", "TSLA", "NVDA", "AMZN", "META"),
        index_tickers=(),  # index bars live under by-symbol; out of legacy scope
        datasets=sorted(orats_lake.DATASETS),
        start=args.start,
        end=args.end,
        load_iv=orats_lake.load_iv,
        load_bars=load_bars,
        actions=load_corporate_actions(),
        as_of=args.as_of,
        split_scan_start=args.start,
        split_scan_end=args.end,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"RESEARCH_LAKE_INTEGRITY_{args.as_of}"
    (args.out_dir / f"{stem}.md").write_text(lake_audit.render_markdown(result))
    (args.out_dir / f"{stem}.coverage.json").write_text(
        json.dumps(lake_audit.coverage_manifest(result), indent=2)
    )
    print(f"[audit] legacy verdict={result.verdict} -> {args.out_dir / stem}.md")
    return 0 if result.verdict != "RED" else 1


if __name__ == "__main__":
    sys.exit(main())
