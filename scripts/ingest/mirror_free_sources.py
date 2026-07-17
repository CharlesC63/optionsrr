"""OPERATOR-RUN free-source mirror ingest (LOCK-048 amendment 002, Decision A2).

Fetches the free public sources and publishes them as immutable ``mirrors/``
partitions on the research bucket (+ local mirror). THIS SCRIPT IS THE ONLY
PLACE THE FREE-SOURCE ENDPOINTS ARE CONTACTED (R8): it lives under scripts/,
is never imported by anything in src/, and the research loop consumes only the
mirrored parquet through :class:`optionsr.ingest.mirrors.rail.MirrorReader`.

Sources and endpoints (formats documented in the per-source src modules):

  sec_8k        EDGAR quarterly master.idx + per-filing SGML headers
                (optionsr.ingest.mirrors.sec_8k) — Item 2.02 earnings index,
                Aug 2004 -> present.
  sec_master    company_tickers.json + submissions + companyfacts
                (optionsr.ingest.mirrors.sec_master) — PIT snapshot per run.
  fred          ALFRED vintage observations (optionsr.ingest.mirrors.fred);
                requires --fred-api-key and --fred-series.
  cboe          {VIX,VIX3M,VVIX,SKEW}_History.csv (optionsr.ingest.mirrors.cboe).
  finra_regsho  CNMSshvol daily files (optionsr.ingest.mirrors.finra).
  finra_short_interest / finra_ats
                FINRA API files; REQUIRE --dissemination-date /
                --published-date from FINRA's schedule (the files carry no
                publication stamp; the rail never defaults one).
  form4 / form13f
                master.idx discovery + ownership / information-table XML
                (optionsr.ingest.mirrors.sec_ownership).

SEC fair-access: a descriptive User-Agent is REQUIRED (--sec-user-agent
"name email"); requests are throttled to <= 8/s. FRED requires the operator's
own API key. No credentialed vendor endpoint is ever touched.

R4 budget: the LOCK-048 am-002 condition-2 ceiling (100k S3 requests / 10 GB
up) is pinned in ``optionsr.ingest.mirrors.lake.mirrors_budget`` — this driver
cannot construct a larger budget; overrun HALTs (never degrades).

Examples (operator shell, never the research loop):

    PYTHONPATH=src python scripts/ingest/mirror_free_sources.py \
        --source cboe --publish

    PYTHONPATH=src python scripts/ingest/mirror_free_sources.py \
        --source sec_8k --year 2024 --qtr 1 \
        --sec-user-agent "OptionsRR operator charleslyding97@gmail.com" --publish

    PYTHONPATH=src python scripts/ingest/mirror_free_sources.py \
        --source finra_short_interest --input-file si_20260630.csv \
        --dissemination-date 2026-07-09 --publish

Without ``--publish`` the run is a dry run: fetch + normalize + report row
counts, write NOTHING (no S3, no local mirror).
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import logging
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.ingest.mirrors import cboe, finra, fred, sec_8k, sec_master, sec_ownership
from optionsr.ingest.mirrors.lake import mirrors_budget, publish_source_frame
from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
from optionsr.lib.s3_budget import S3BudgetExceededError

LOGGER = logging.getLogger("mirror_free_sources")

DEFAULT_LOCAL_MIRROR = Path("data/cache/mirrors")
DEFAULT_STAGING = Path("data/cache/mirrors_staging")

_SEC_ARCHIVES = "https://www.sec.gov/Archives"
_SEC_INDEX = "https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{qtr}/master.idx"
_SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
_SEC_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
_SEC_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
_CBOE_HISTORY = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv"
_FINRA_REGSHO = "https://cdn.finra.org/equity/regsho/daily/CNMSshvol{yyyymmdd}.txt"
_FRED_OBS = (
    "https://api.stlouisfed.org/fred/series/observations?series_id={series}"
    "&api_key={key}&file_type=json&realtime_start=1776-07-04&realtime_end=9999-12-31"
)

_SEC_THROTTLE_S = 0.125  # <= 8 req/s, inside SEC's 10 req/s fair-access cap

#: Embedded-XML extractors, namespace-prefix aware (real EDGAR submissions mix
#: bare ``<informationTable>`` and prefixed ``<ns1:informationTable>`` forms).
_OWNERSHIP_DOC_RE = re.compile(r"<(?P<tag>(?:[A-Za-z0-9_.-]+:)?ownershipDocument)[\s>]")
_INFO_TABLE_RE = re.compile(r"<(?P<tag>(?:[A-Za-z0-9_.-]+:)?informationTable)[\s>]")


def _extract_embedded_xml(raw: str, pattern: re.Pattern[str]) -> str | None:
    """The first ``<[ns:]tag ...>...</[ns:]tag>`` slice of *raw*, or None."""
    m = pattern.search(raw)
    if m is None:
        return None
    close = f"</{m.group('tag')}>"
    end = raw.find(close, m.start())
    if end < 0:
        return None
    return raw[m.start() : end + len(close)]


def _fetch(url: str, *, user_agent: str | None, throttle: float = 0.0) -> bytes:
    """One GET against a free public endpoint (operator-run only)."""
    if throttle:
        time.sleep(throttle)
    headers = {"User-Agent": user_agent} if user_agent else {}
    req = urllib.request.Request(url, headers=headers)
    LOGGER.info("GET %s", url)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def _require_sec_ua(args: argparse.Namespace, parser: argparse.ArgumentParser) -> str:
    if not args.sec_user_agent:
        parser.error("--sec-user-agent 'name email' is required for SEC sources (fair access)")
    return str(args.sec_user_agent)


# --------------------------------------------------------------------------
# Per-source fetch -> normalized frame
# --------------------------------------------------------------------------


def _build_sec_8k(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[Any, ...]:
    ua = _require_sec_ua(args, parser)
    if args.year is None or args.qtr is None:
        parser.error("--source sec_8k requires --year and --qtr")
    idx_url = _SEC_INDEX.format(year=args.year, qtr=args.qtr)
    index = sec_8k.parse_master_index(
        _fetch(idx_url, user_agent=ua, throttle=_SEC_THROTTLE_S).decode("latin-1")
    )
    headers: dict[str, str] = {}
    for filename in index["filename"]:
        url = f"{_SEC_ARCHIVES}/{filename}"
        headers[filename] = _fetch(url, user_agent=ua, throttle=_SEC_THROTTLE_S).decode(
            "latin-1", errors="replace"
        )
    frame = sec_8k.normalize_8k(index, headers)
    return frame, (idx_url,)


def _build_sec_master(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[Any, ...]:
    ua = _require_sec_ua(args, parser)
    fetched_at = pd.Timestamp.now(tz="UTC")
    snapshot_date = fetched_at.tz_convert("America/New_York").date()
    tickers = sec_master.parse_company_tickers(_fetch(_SEC_TICKERS, user_agent=ua))
    if args.limit_ciks:
        tickers = tickers.head(args.limit_ciks)
    submissions: dict[int, dict[str, Any]] = {}
    facts: dict[int, dict[str, Any]] = {}
    ciks = [int(c) for c in tickers["cik"].unique()]
    failures = 0
    for cik in ciks:
        try:
            submissions[cik] = json.loads(
                _fetch(_SEC_SUBMISSIONS.format(cik=cik), user_agent=ua, throttle=_SEC_THROTTLE_S)
            )
            facts[cik] = json.loads(
                _fetch(_SEC_FACTS.format(cik=cik), user_agent=ua, throttle=_SEC_THROTTLE_S)
            )
        except Exception as exc:
            failures += 1
            LOGGER.warning("sec_master: cik %d fetch failed (%s) — empty fields", cik, exc)
    # A throttled/blocked run must ABORT, not publish a mostly-empty PIT
    # snapshot (repairing one costs an R3' --mirror-version bump). The
    # snapshot is immutable once published; refuse it while it is still cheap.
    failure_rate = failures / len(ciks) if ciks else 0.0
    if failure_rate > args.max_cik_failure_rate:
        raise RuntimeError(
            f"sec_master: {failures}/{len(ciks)} per-CIK fetches failed "
            f"({failure_rate:.1%} > --max-cik-failure-rate "
            f"{args.max_cik_failure_rate:.1%}) — aborting the snapshot instead of "
            "publishing a mostly-empty one; re-run when SEC stops throttling."
        )
    frame = sec_master.build_snapshot(
        tickers, submissions, facts, snapshot_date=snapshot_date, fetched_at_utc=fetched_at
    )
    return frame, (_SEC_TICKERS,)


def _build_fred(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[Any, ...]:
    if not args.fred_api_key or not args.fred_series:
        parser.error("--source fred requires --fred-api-key and --fred-series A,B,C")
    frames, urls = [], []
    for series in [s.strip().upper() for s in args.fred_series.split(",") if s.strip()]:
        url = _FRED_OBS.format(series=series, key=args.fred_api_key)
        frames.append(fred.normalize_fred(_fetch(url, user_agent=None), series))
        urls.append(url.replace(str(args.fred_api_key), "***"))
    return pd.concat(frames, ignore_index=True), tuple(urls)


def _build_cboe(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[Any, ...]:
    frames, urls = [], []
    for symbol in cboe.CBOE_SYMBOLS:
        url = _CBOE_HISTORY.format(symbol=symbol)
        frames.append(cboe.normalize_cboe_history(_fetch(url, user_agent=None), symbol))
        urls.append(url)
    return pd.concat(frames, ignore_index=True), tuple(urls)


def _build_finra_regsho(
    args: argparse.Namespace, parser: argparse.ArgumentParser
) -> tuple[Any, ...]:
    if not args.date:
        parser.error("--source finra_regsho requires --date YYYY-MM-DD")
    day = dt.date.fromisoformat(args.date)
    url = _FINRA_REGSHO.format(yyyymmdd=day.strftime("%Y%m%d"))
    frame = finra.normalize_regsho_daily(_fetch(url, user_agent=None))
    return frame, (url,)


def _build_finra_file(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[Any, ...]:
    """finra_short_interest / finra_ats from an operator-downloaded file.

    The FINRA API needs registration; the browse-catalog files download by
    hand. The normalizers stamp publication from the REQUIRED schedule dates.
    """
    if not args.input_file:
        parser.error(f"--source {args.source} requires --input-file (FINRA download)")
    records = pd.read_csv(args.input_file, sep=None, engine="python")
    if args.source == "finra_short_interest":
        if not args.dissemination_date:
            parser.error("--dissemination-date YYYY-MM-DD required (FINRA schedule)")
        frame = finra.normalize_short_interest(
            records, dissemination_date=dt.date.fromisoformat(args.dissemination_date)
        )
    else:
        if not args.published_date:
            parser.error("--published-date YYYY-MM-DD required (FINRA dissemination calendar)")
        frame = finra.normalize_ats_weekly(
            records, published_date=dt.date.fromisoformat(args.published_date)
        )
    return frame, (f"file://{Path(args.input_file).resolve()}",)


def _build_ownership(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[Any, ...]:
    ua = _require_sec_ua(args, parser)
    if args.year is None or args.qtr is None:
        parser.error(f"--source {args.source} requires --year and --qtr")
    forms = ("4", "4/A") if args.source == "form4" else ("13F-HR", "13F-HR/A")
    idx_url = _SEC_INDEX.format(year=args.year, qtr=args.qtr)
    index = sec_8k.parse_master_index(
        _fetch(idx_url, user_agent=ua, throttle=_SEC_THROTTLE_S).decode("latin-1"),
        forms=forms,
    )
    if args.limit_ciks:
        index = index.head(args.limit_ciks)
    if args.source == "form4":
        payloads = []
        for r in index.itertuples(index=False):
            raw = _fetch(
                f"{_SEC_ARCHIVES}/{r.filename}", user_agent=ua, throttle=_SEC_THROTTLE_S
            ).decode("latin-1", errors="replace")
            header = sec_8k.parse_sgml_header(raw)
            xml = _extract_embedded_xml(raw, _OWNERSHIP_DOC_RE)
            if xml is None:
                LOGGER.warning("form4: %s carries no ownershipDocument — skipped", r.filename)
                continue
            payloads.append((str(header["accession"]), xml, header["published_at"]))
        return sec_ownership.normalize_form4(payloads), (idx_url,)
    frames = []
    for r in index.itertuples(index=False):
        raw = _fetch(
            f"{_SEC_ARCHIVES}/{r.filename}", user_agent=ua, throttle=_SEC_THROTTLE_S
        ).decode("latin-1", errors="replace")
        header = sec_8k.parse_sgml_header(raw)
        xml = _extract_embedded_xml(raw, _INFO_TABLE_RE)
        if xml is None:
            LOGGER.warning("form13f: %s carries no informationTable — skipped", r.filename)
            continue
        frames.append(
            sec_ownership.normalize_13f(
                xml,
                accession=str(header["accession"]),
                manager_cik=int(r.cik),
                period_of_report=dt.date.fromisoformat(str(header["event_date"])),
                published_at=header["published_at"],  # type: ignore[arg-type]
            )
        )
    if not frames:
        # Nothing to normalize; main() skips the publish on an empty frame.
        LOGGER.info("form13f: no information tables under %s — nothing to publish", idx_url)
        return pd.DataFrame(), (idx_url,)
    return pd.concat(frames, ignore_index=True), (idx_url,)


_BUILDERS = {
    "sec_8k": _build_sec_8k,
    "sec_master": _build_sec_master,
    "fred": _build_fred,
    "cboe": _build_cboe,
    "finra_regsho": _build_finra_regsho,
    "finra_short_interest": _build_finra_file,
    "finra_ats": _build_finra_file,
    "form4": _build_ownership,
    "form13f": _build_ownership,
}

#: script --source -> mirror dataset name (mostly identity; cboe fans in).
_SOURCE_DATASET = {**{k: k for k in _BUILDERS}, "cboe": "cboe_index"}


def _default_client_factory() -> Any:  # pragma: no cover - network
    from optionsr.data.historical._orats_base import _get_s3_client

    return _get_s3_client()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--source", required=True, choices=sorted(_BUILDERS))
    parser.add_argument("--publish", action="store_true", help="publish (default: dry run)")
    parser.add_argument("--year", type=int, help="EDGAR index year (sec_8k/form4/form13f)")
    parser.add_argument("--qtr", type=int, choices=(1, 2, 3, 4), help="EDGAR index quarter")
    parser.add_argument("--date", help="trade date YYYY-MM-DD (finra_regsho)")
    parser.add_argument("--input-file", help="operator-downloaded FINRA file")
    parser.add_argument("--dissemination-date", help="FINRA SI dissemination date YYYY-MM-DD")
    parser.add_argument("--published-date", help="FINRA ATS publication date YYYY-MM-DD")
    parser.add_argument("--fred-api-key", help="operator's FRED API key")
    parser.add_argument("--fred-series", help="comma-separated FRED series ids")
    parser.add_argument("--sec-user-agent", help="SEC fair-access User-Agent: 'name email'")
    parser.add_argument("--limit-ciks", type=int, help="cap EDGAR per-name fetch fan-out")
    parser.add_argument(
        "--max-cik-failure-rate",
        type=float,
        default=0.02,
        help="sec_master: abort the snapshot (no publish) when more than this "
        "fraction of per-CIK fetches fail — a throttled run must never publish "
        "a mostly-empty PIT snapshot (repair costs an R3' --mirror-version bump)",
    )
    parser.add_argument(
        "--mirror-version",
        type=int,
        default=1,
        help="R3' version: republishing an existing partition with different bytes "
        "requires this to EXCEED the coverage manifest's recorded version",
    )
    parser.add_argument("--bucket", default=OPTIONSRR_RESEARCH_BUCKET)
    parser.add_argument("--local-mirror", type=Path, default=DEFAULT_LOCAL_MIRROR)
    parser.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    parser.add_argument(
        "--budget-requests",
        type=int,
        default=None,
        help="R4 request ceiling (default = LOCK-048 am-002 pin; larger is refused in code)",
    )
    parser.add_argument(
        "--budget-gb",
        type=float,
        default=None,
        help="R4 upload ceiling in GB (default = LOCK-048 am-002 pin; larger refused)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    fetched_at = pd.Timestamp.now(tz="UTC")
    frame, urls = _BUILDERS[args.source](args, parser)
    dataset = _SOURCE_DATASET[args.source]
    LOGGER.info("%s: normalized %d rows (dataset %s)", args.source, len(frame), dataset)

    if frame.empty:
        LOGGER.info("%s: 0 rows — nothing to publish.", args.source)
        return 0

    if not args.publish:
        buf = io.StringIO()
        frame.head(5).to_string(buf)
        LOGGER.info("dry run — nothing written. head:\n%s", buf.getvalue())
        return 0

    kwargs: dict[str, int] = {}
    if args.budget_requests is not None:
        kwargs["max_requests"] = args.budget_requests
    if args.budget_gb is not None:
        kwargs["max_bytes"] = int(args.budget_gb * 1024**3)
    budget = mirrors_budget(**kwargs)  # refuses ceilings above the LOCK pin

    client = _default_client_factory()
    try:
        sidecar = publish_source_frame(
            client,
            bucket=args.bucket,
            source=dataset,
            frame=frame,
            budget=budget,
            source_urls=urls,
            fetched_at_utc=fetched_at.isoformat(),
            mirror_version=args.mirror_version,
            local_mirror=args.local_mirror,
            staging_dir=args.staging,
        )
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info(
        "done. partitions=%s final budget: %s",
        {k: v for k, v in sorted(sidecar.partitions.items())},
        budget.snapshot(),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
