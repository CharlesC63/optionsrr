#!/usr/bin/env python
"""P1.5 six-dimension institutional AFML data audit driver (GATE 4 prerequisite).

Wires the hermetic dimension engines in ``optionsr.data.audit`` (d1..d6) to the
live substrate — the ONLY place live seams are constructed. Import is
credential-free; only ``main()`` touches the network. EVERY S3 call — including
the ones inside the ``load_iv`` / ``load_raw_bars`` lake readers — goes through
a budget-charging client proxy (:class:`_BudgetedClient`, R4): a ceiling breach
raises, the run records HALTED, and the exit code is 1 regardless of check
statuses. Data ingress is bucket-only (R8): nothing on this path CALLS a vendor
endpoint (the imported ``_orats_base`` helper file also defines the retired
ORATS REST constant, but only its S3-client factory is used here).

Output: ``optionsr_logs/audits/DATA_AUDIT_703_<as_of>/`` with ``report.md``,
``verdicts.json``, ``exceptions.parquet`` (every violating row/day
addressable), and ``data_contract.md``. A PARTIAL ``--dimensions`` run writes
to ``DATA_AUDIT_703_<as_of>__partial-<dims>/`` and can never exit 0 — only the
full six-dimension run can satisfy GATE 4. Exit code: 0 = PASS (full run
only), 2 = PASS-WITH-SKIPS or partial run (not GATE-4-satisfying), 1 = FAIL or
budget HALT (failures are repair items; the audit re-runs after P1.1/P1.2/P1.3).

The legacy GREEN/AMBER/RED sampler (``optionsr.data.lake_audit``) remains
available via ``--legacy`` (requires S3; incompatible with ``--skip-s3``).

Example (local-mirror-first; S3 for manifests + the bounded d5 SMV sample)::

    PYTHONPATH=src python scripts/audit_research_lake.py \
        --start 2016-07-05 --end 2026-06-24 --dimensions all
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import traceback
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
_SPLIT_EVENT_ALLOWLIST = REPO_ROOT / "config" / "audit_split_event_allowlist.yaml"

#: d5 recon universe cap (pre-declared): the SMV sample is intersected with the
#: top-N strikes-manifest tickers by total ``n_rows`` before any bars read, so
#: the bars fan-out is bounded to N tickers instead of the ~5,800-name full
#: market. n_rows ranks by chain size — a liquidity proxy that biases the
#: sample TOWARD the names campaigns actually trade.
_RECON_TICKER_CAP = 200


class _BudgetedClient:
    """S3 client proxy: charges every call to the R4 budget BEFORE it runs.

    ``get_object`` bytes are charged from ``ContentLength`` at response time —
    before the body is read — so a ceiling breach interrupts the transfer
    consumer-side. A breach anywhere sets ``tripped`` (the driver forces exit 1
    even if a lake reader swallowed the raised error as a failed read).
    """

    def __init__(self, inner: Any, budget: Any) -> None:
        self._inner = inner
        self._budget = budget
        self.tripped = False

    def _charge(self, **kw: int) -> None:
        try:
            self._budget.charge(**kw)
        except Exception:
            self.tripped = True
            raise

    def get_object(self, **kw: Any) -> Any:
        self._charge(requests=1)
        resp = self._inner.get_object(**kw)
        # requests=0: the request was already charged; this is the byte leg.
        self._charge(requests=0, nbytes=int(resp.get("ContentLength") or 0))
        return resp

    def list_objects_v2(self, **kw: Any) -> Any:
        self._charge(requests=1)
        return self._inner.list_objects_v2(**kw)

    def head_object(self, **kw: Any) -> Any:
        self._charge(requests=1)
        return self._inner.head_object(**kw)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def _is_missing_key_error(exc: Exception) -> bool:
    """True only for not-found S3 errors — credential/throttle errors stay loud."""
    code = ""
    resp = getattr(exc, "response", None)
    if isinstance(resp, dict):
        code = str(resp.get("Error", {}).get("Code", ""))
    return code in ("NoSuchKey", "404", "NotFound") or exc.__class__.__name__ == "NoSuchKey"


def _trading_sessions(first: date, last: date) -> Sequence[date]:
    """XNYS sessions in [first, last] (the intraday.py calendar pattern)."""
    import exchange_calendars as xcals

    cal = xcals.get_calendar("XNYS")
    return [ts.date() for ts in cal.sessions_in_range(str(first), str(last))]


def _s3_text(client: Any, bucket: str, key: str) -> str | None:
    try:
        body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception as exc:
        if _is_missing_key_error(exc):
            return None  # genuinely absent -> the consuming check SKIPs
        raise  # credentials / throttle / budget: LOUD, never a silent SKIP
    return body.decode("utf-8")


def _s3_parquet(client: Any, bucket: str, key: str) -> Any:
    import pandas as pd

    try:
        body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception as exc:
        if _is_missing_key_error(exc):
            return None
        raise
    return pd.read_parquet(io.BytesIO(body))


def _local_month_sidecars() -> dict[str, dict[str, Any]] | None:
    """Local staging sidecars (this Mac IS the transcode host; S3 copies exist
    under ``orats/_manifests/strikes_transcode/`` for other hosts — a portable
    fallback is a follow-up, disclosed in the report when the seam is None)."""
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


def _disclosed_truncated_days(path: Path = _TRUNCATED_DISCLOSURE) -> tuple[str, ...]:
    if not path.exists():
        return ()
    return tuple(
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )


def _load_split_event_allowlist(path: Path = _SPLIT_EVENT_ALLOWLIST) -> tuple[tuple[str, str], ...]:
    """The operator-adjudicated (ticker, ISO-date) event-day pairs (H-7 seam).

    Absent file -> empty tuple (the d5 check evaluates every candidate and
    discloses 'allowlist' counts of 0); malformed entries are dropped rather
    than voiding the run. Dates are normalized to ISO strings (yaml may parse
    an unquoted date as datetime.date).
    """
    if not path.exists():
        return ()
    import yaml

    doc = yaml.safe_load(path.read_text()) or {}
    pairs: list[tuple[str, str]] = []
    for entry in doc.get("events") or []:
        if not isinstance(entry, dict):
            continue
        ticker = str(entry.get("ticker", "")).strip().upper()
        day = str(entry.get("date", "")).strip()
        if ticker and day:
            pairs.append((ticker, day))
    return tuple(pairs)


def _pick_sample_days(
    days: Sequence[date], sample_days: int, excluded: Sequence[str]
) -> list[date]:
    """Evenly-spread sample, never including disclosed truncated days."""
    pool = [d for d in days if d.isoformat() not in set(excluded)]
    if not pool:
        return []
    step = max(1, len(pool) // sample_days)
    return pool[::step][:sample_days]


def _recon_tickers(strikes_manifest: Any, cap: int = _RECON_TICKER_CAP) -> frozenset[str]:
    totals = strikes_manifest.groupby("ticker")["n_rows"].sum().sort_values(ascending=False)
    return frozenset(str(t) for t in totals.head(cap).index)


def _smv_spot_sampler_factory(
    client: Any,
    *,
    sample_days: int,
    start: date,
    end: date,
    excluded_days: Sequence[str],
    tickers: frozenset[str],
) -> Callable[[], Any]:
    """Sample (ticker, trade_date, stk_px, spot_px) from raw SMV mirror zips.

    The lake DROPPED ``stkPx``/``spot_px`` at transcode (O-0: spot for basis
    checks comes from Massive raw bars) — the raw mirror zip is the only
    remaining source; both fields exist in the V1 (37-col) and V2 (39-col)
    headers. Bounded three ways: ``sample_days`` zips, the disclosed truncated
    days excluded up front, and each day's frame intersected with the
    pre-declared ``_RECON_TICKER_CAP`` recon universe BEFORE it can drive any
    bars read. A malformed zip / schema-drift day is skipped and counted (the
    83-day disclosure is exact today, but the sampler must not let one bad
    mirror object void the other five dimensions); budget breaches propagate.
    """

    def _sample() -> Any:
        import zipfile

        import pandas as pd

        from optionsr.ingest.orats.strikes_transcode import (
            CANONICAL_BUCKET,
            SchemaDriftError,
            list_smv_zip_keys,
            read_smv_zip,
        )
        from optionsr.lib.s3_budget import S3BudgetExceededError

        keys = list_smv_zip_keys(client, list(range(start.year, end.year + 1)))
        days = sorted(d for d in keys if start <= d <= end)
        picked = _pick_sample_days(days, sample_days, excluded_days)
        frames, skipped = [], []
        for day in picked:
            try:
                body = client.get_object(Bucket=CANONICAL_BUCKET, Key=keys[day])["Body"].read()
                raw = read_smv_zip(body)
            except S3BudgetExceededError:
                raise  # R4 HALT — never absorbed
            except (zipfile.BadZipFile, SchemaDriftError, OSError) as exc:
                skipped.append(f"{day}: {exc.__class__.__name__}")
                continue
            raw = raw[raw["ticker"].astype(str).isin(tickers)]
            if raw.empty:
                continue
            grp = raw.groupby(raw["ticker"].astype(str))
            spot = grp["stkPx"].first().rename("stk_px").to_frame()
            spot["spot_px"] = grp["spot_px"].first()
            # H-5: per-(ticker, day) stkPx cardinality — nunique > 1 marks a
            # cash index whose stkPx is a per-expiration implied forward
            # curve; the d5 consistency check excludes such tickers.
            spot["stkpx_nunique"] = grp["stkPx"].nunique()
            spot = spot.reset_index()
            spot["trade_date"] = day.isoformat()
            frames.append(spot[["ticker", "trade_date", "stk_px", "spot_px", "stkpx_nunique"]])
        if skipped:
            print(f"[audit] d5 sampler skipped {len(skipped)} day(s): {skipped}", flush=True)
        if not frames:
            return pd.DataFrame(
                columns=["ticker", "trade_date", "stk_px", "spot_px", "stkpx_nunique"]
            )
        return pd.concat(frames, ignore_index=True)

    return _sample


#: Mirror prefix of the raw Massive day files on the research bucket (the P1.1
#: source-of-truth; matches ingest/massive_bars/config.py day_aggs_prefix).
_DAY_AGGS_PREFIX = "massive/us_stocks_sip/day_aggs_v1"


def _raw_line_verbatim(line: str) -> str:
    """The VERBATIM ticker of one raw day-file DATA line, '' for a header.

    Header detection is STRUCTURAL, not name-based: a data line's second field
    (volume) parses as a number, a header's does not — so a vintage headed
    ``Ticker,...``/``symbol,...`` can never inject its label as a ticker, and a
    real one-letter name like ``T`` on a data line is never dropped. No
    normalization: marker names (``CpK``) stay distinct — the d2 namespace
    check needs them verbatim to count the D-1 ingest exclusions.
    """
    fields = line.split(",", 2)
    if len(fields) < 2:
        return ""
    try:
        float(fields[1])
    except ValueError:
        return ""  # non-numeric second field: a header (or malformed) line
    return fields[0].strip()


def _raw_line_close(line: str) -> float | None:
    """The CLOSE (4th CSV field) of one raw day-file DATA line, None otherwise.

    The vendor flat-file field order is pinned:
    ``ticker,volume,open,close,high,low,window_start,transactions`` — the
    close is field index 3. Header/data discrimination is the SAME structural
    rule as ``_raw_line_verbatim`` (a data line's second field parses as a
    number), so a header can never contribute a close; a malformed or
    non-numeric close yields None (the ticker then simply has no raw close
    that day — the consuming d3 vendor-mirror check keeps its FAIL, never
    fabricates equality).
    """
    fields = line.split(",", 4)
    if len(fields) < 4:
        return None
    try:
        float(fields[1])
    except ValueError:
        return None  # non-numeric second field: a header (or malformed) line
    try:
        return float(fields[3])
    except ValueError:
        return None


def _raw_line_ticker(line: str) -> str:
    """The (normalized) INGESTIBLE ticker of one raw data line, '' otherwise.

    Applies the D-1 ingest contract BEFORE folding (operator decision
    2026-07-15, P15_RUN2_TRIAGE.md): a lowercase-marker name (``CpK``, ``PLMr``)
    returns '' because the by-ticker ingest drops it at source — after the D-1
    re-derivation the derived table carries no marker rows, so a folded seam
    that reported ``CPK`` present from a ``CpK`` row would create FALSE
    'provable loss' hits in the d1/d6 raw-reconciliation. Ingestible names are
    normalized with the SAME ``safe_ticker`` transform the by-ticker lake keys
    use (upper, ``/``->``-``) so the derived-vs-raw membership test compares
    one namespace — a verbatim mismatch could only ever produce a silent PASS.
    """
    name = _raw_line_verbatim(line)
    if not name:
        return ""
    from optionsr.ingest.massive_bars.paths import is_equity_lake_ticker, safe_ticker

    if not is_equity_lake_ticker(name):
        return ""  # D-1: marker instrument — never ingested, never a lake loss
    return safe_ticker(name)


def _raw_day_tickers_factory(
    client: Any, bucket: str
) -> tuple[
    Callable[[date], set[str] | None],
    Callable[[date], set[str] | None],
    Callable[[date], dict[str, float] | None],
]:
    """(folded, verbatim, closes) raw day-file seams sharing one fetch + cache per day.

    Folded (INGESTIBLE names only, safe_ticker namespace — the D-1 ingest
    contract applied by ``_raw_line_ticker``) drives the d1/d6
    raw-reconciliation: ground truth for separating provable lake loss
    (raw-present, derived-missing) from vendor no-trade sparsity — the SIP
    publishes no daily bar on a zero-trade day, and a marker instrument is
    never ingested so it must never register as raw-present. Verbatim (ALL
    data-line names, marker names included) drives the d2 namespace-collision
    check (ingestible fold collisions + the D-1 excluded-marker count).
    Closes (per-ticker close, SAME D-1 filter + safe_ticker fold as folded;
    the 4th CSV field per ``_raw_line_close``) drives the d3 vendor-mirror
    verification of leak-fingerprint groups (lake close == raw close on both
    bracket days => adjustment leak impossible by construction). One GET per
    distinct day, memoized (the cache is bounded by the consuming checks'
    pre-declared day caps, not here); missing-key -> None (the consuming
    check records the absent file as a FAIL exception); credentials /
    throttle / budget errors stay LOUD (R4 breaches propagate).
    """
    cache: dict[date, tuple[set[str], set[str], dict[str, float]] | None] = {}

    def _fetch(day: date) -> tuple[set[str], set[str], dict[str, float]] | None:
        if day in cache:
            return cache[day]
        key = f"{_DAY_AGGS_PREFIX}/{day.year:04d}/{day.month:02d}/{day.isoformat()}.csv.gz"
        try:
            body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
        except Exception as exc:
            if _is_missing_key_error(exc):
                cache[day] = None
                return None
            raise
        import gzip
        import io

        folded: set[str] = set()
        verbatim: set[str] = set()
        closes: dict[str, float] = {}
        with gzip.open(io.BytesIO(body), mode="rt", encoding="utf-8") as fh:
            for line in fh:
                raw_name = _raw_line_verbatim(line)
                if not raw_name:
                    continue
                verbatim.add(raw_name)
                folded_name = _raw_line_ticker(line)
                if folded_name:
                    folded.add(folded_name)
                    close = _raw_line_close(line)
                    if close is not None:
                        closes[folded_name] = close
        cache[day] = (folded, verbatim, closes)
        return cache[day]

    def _folded(day: date) -> set[str] | None:
        got = _fetch(day)
        return None if got is None else got[0]

    def _verbatim(day: date) -> set[str] | None:
        got = _fetch(day)
        return None if got is None else got[1]

    def _closes(day: date) -> dict[str, float] | None:
        got = _fetch(day)
        return None if got is None else got[2]

    return _folded, _verbatim, _closes


def _alias_fold_probe() -> Sequence[tuple[str, str, str]]:
    """d6 alias seam — the driver (a script, outside the LOCK-007 src layer
    chain) may legally import the agents layer; the data-layer engine may not."""
    from optionsr.agents.research.generated_hypothesis import occupied_column_keys

    registry = [{"dataset": "cores", "trigger_column": "atm_iv_30d", "trigger_op": ">="}]
    return sorted(occupied_column_keys([], generated_registry=registry))


def _out_dir_name(as_of: str, wanted: Sequence[str], all_keys: Sequence[str]) -> str:
    if list(wanted) == list(all_keys):
        return f"DATA_AUDIT_703_{as_of}"
    return f"DATA_AUDIT_703_{as_of}__partial-{'-'.join(wanted)}"


def _exit_code(verdict: str, *, partial: bool, budget_tripped: bool) -> int:
    if budget_tripped or verdict == "FAIL":
        return 1
    if partial:
        return 2  # a partial run can never certify GATE 4
    return {"PASS": 0, "PASS-WITH-SKIPS": 2}.get(verdict, 1)


def main() -> int:
    parser = argparse.ArgumentParser(description="P1.5 six-dimension AFML data audit.")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2016, 7, 5))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 6, 24))
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--out-dir", type=Path, default=Path("optionsr_logs/audits"))
    parser.add_argument("--dimensions", default="all", help="all | comma list, e.g. d1,d4")
    parser.add_argument("--sample-tickers", type=int, default=25)
    parser.add_argument("--sample-days", type=int, default=24)
    parser.add_argument("--budget-requests", type=int, default=20_000)
    parser.add_argument("--budget-gb", type=float, default=8.0)
    parser.add_argument(
        "--skip-s3",
        action="store_true",
        help="local-only: EVERY S3-backed seam (incl. load_bars/load_iv) is None -> SKIPPED",
    )
    parser.add_argument("--legacy", action="store_true", help="run the legacy sampler instead")
    args = parser.parse_args()

    if args.legacy and args.skip_s3:
        parser.error("--legacy needs S3; it is incompatible with --skip-s3")
    if args.legacy:
        return _legacy_main(args)

    # Imported lazily so --help and unit tests never construct an S3 client.
    import functools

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
    from optionsr.data.audit.types import (
        AuditContext,
        AuditRun,
        CheckResult,
        DimensionResult,
        render_markdown,
        to_json,
    )
    from optionsr.data.historical._orats_base import _get_s3_client
    from optionsr.ingest.massive_bars.paths import MANIFEST_RELKEY, corpactions_relkey
    from optionsr.ingest.orats.iv_surface import IV_SURFACE_MANIFEST_KEY
    from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

    budget = S3Budget(
        max_requests=args.budget_requests,
        max_bytes=int(args.budget_gb * 1024**3),
    )
    client = None if args.skip_s3 else _BudgetedClient(_get_s3_client(), budget)
    bucket = orats_lake.LAKE_BUCKET

    strikes_manifest = iv_surface_manifest = None
    bars_sha256_lines = corpactions = smv_sampler = None
    load_iv = load_bars = raw_day_tickers = raw_day_verbatim = raw_day_closes = None
    if client is not None:
        # All lake reads (manifests here; per-partition reads inside the
        # loaders) flow through the SAME budgeted client (R4).
        factory = lambda: client  # noqa: E731 - one-line seam
        load_iv = functools.partial(orats_lake.load_iv, client_factory=factory)
        load_bars = functools.partial(massive_bars_lake.load_raw_bars, client_factory=factory)
        raw_day_tickers, raw_day_verbatim, raw_day_closes = _raw_day_tickers_factory(client, bucket)
        strikes_manifest = _s3_parquet(client, bucket, orats_lake.UNIVERSE_MANIFEST_KEY)
        iv_surface_manifest = _s3_parquet(client, bucket, IV_SURFACE_MANIFEST_KEY)
        sha_text = _s3_text(client, bucket, MANIFEST_RELKEY)
        bars_sha256_lines = sha_text.splitlines() if sha_text else None
        splits = _s3_parquet(client, bucket, corpactions_relkey("splits"))
        dividends = _s3_parquet(client, bucket, corpactions_relkey("dividends"))
        if splits is not None and dividends is not None:
            corpactions = {"splits": splits, "dividends": dividends}
        if strikes_manifest is not None:
            smv_sampler = _smv_spot_sampler_factory(
                client,
                sample_days=args.sample_days,
                start=args.start,
                end=args.end,
                excluded_days=_disclosed_truncated_days(),
                tickers=_recon_tickers(strikes_manifest),
            )

    ctx = AuditContext(
        as_of=args.as_of,
        start=args.start,
        end=args.end,
        out_dir=args.out_dir,
        trading_sessions=_trading_sessions,
        load_iv=load_iv,
        load_bars=load_bars,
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
        split_event_allowlist=_load_split_event_allowlist(),
        raw_day_tickers=raw_day_tickers,
        raw_day_verbatim_tickers=raw_day_verbatim,
        raw_day_closes=raw_day_closes,
        alias_fold_probe=_alias_fold_probe,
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

    dims: list[Any] = []
    halted = False
    for key in wanted:
        mod = modules[key]
        print(f"[audit] running {mod.DIMENSION} — {mod.TITLE}", flush=True)
        try:
            dims.append(mod.run(ctx))
        except S3BudgetExceededError as exc:
            halted = True
            dims.append(
                _crash_dimension(mod, f"R4 budget HALT: {exc}", DimensionResult, CheckResult)
            )
            break  # HALT: no further S3 spend
        except Exception:
            # One dimension crashing must not void the others' results — but a
            # crash is a FAIL (never a skip), with the traceback preserved.
            dims.append(
                _crash_dimension(mod, traceback.format_exc(limit=8), DimensionResult, CheckResult)
            )
    run = AuditRun(as_of=args.as_of, dimensions=tuple(dims))

    partial = list(wanted) != list(modules)
    out_dir = args.out_dir / _out_dir_name(args.as_of, wanted, list(modules))
    out_dir.mkdir(parents=True, exist_ok=True)
    thresholds = [t for key in wanted for t in modules[key].THRESHOLDS]
    (out_dir / "report.md").write_text(render_markdown(run, thresholds=thresholds))
    (out_dir / "verdicts.json").write_text(to_json(run))
    run.all_exceptions().to_parquet(out_dir / "exceptions.parquet", index=False)
    _write_data_contract(out_dir, thresholds)

    tripped = halted or bool(client is not None and client.tripped)
    code = _exit_code(run.verdict, partial=partial, budget_tripped=tripped)
    print(
        f"[audit] verdict={run.verdict} partial={partial} budget_tripped={tripped} "
        f"budget={budget.snapshot()} exit={code} -> {out_dir}"
    )
    return code


def _crash_dimension(mod: Any, detail: str, dimension_result: Any, check_result: Any) -> Any:
    return dimension_result(
        dimension=mod.DIMENSION,
        title=mod.TITLE,
        checks=(
            check_result(
                check_id=f"{mod.DIMENSION}__crashed",
                status="FAIL",
                threshold="dimension completes without raising",
                measured="unhandled exception",
                detail=detail[-2000:],
            ),
        ),
    )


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
        "  Massive close basis is MEASURED by d5 over a bounded recon universe",
        f"  (top-{_RECON_TICKER_CAP} manifest tickers by n_rows) — closes the O-5 #4",
        "  stated assumption in `src/optionsr/sleeves/A/iron_condor_sim.py:63-67`.",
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
