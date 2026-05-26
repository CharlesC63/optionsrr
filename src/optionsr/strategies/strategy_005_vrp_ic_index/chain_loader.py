"""ORATS ``hist-eod-strikes`` chain loader for the iron-condor sim.

Mirrors the cache-then-subprocess pattern of
:mod:`optionsr.strategies.strategy_005_vrp_ic_index.orats_loader`
(which only loads cores + summaries) — extracted into its own
module so the iron-condor sim has a self-contained data dependency.

Cache layout::

    <cache_dir>/hist-eod-strikes/<TICKER>/<asof>_dte<low>-<high>.parquet

One parquet per (ticker, trade_date, dte_window). Invalidate by
``rm -rf data/cache/orats/hist-eod-strikes``.

The CLI invocation is identical to the production
``orats data hist-eod-strikes --ticker T --trade-date D --dte L,H``
call documented in the ORATS skill. ``ORATS_TOKEN`` is resolved from
env or ``~/.optionsrr/.env`` exactly as the production cores/summaries
loader does.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import subprocess
from pathlib import Path

import pandas as pd

__all__ = [
    "ChainLoadError",
    "load_chain",
    "make_cached_chain_loader",
]

LOGGER = logging.getLogger("strategy_005.chain_loader")

_ENDPOINT = "hist-eod-strikes"
_FIELDS = (
    "strike",
    "delta",
    "callBidPrice",
    "callAskPrice",
    "putBidPrice",
    "putAskPrice",
    "expirDate",
    "dte",
)


class ChainLoadError(RuntimeError):
    """Raised when the ORATS CLI returns a non-zero exit or unparseable JSON."""


def _ensure_token_in_env(env: dict[str, str]) -> dict[str, str]:
    if env.get("ORATS_TOKEN"):
        return env
    home_env = Path.home() / ".optionsrr" / ".env"
    if home_env.is_file():
        for line in home_env.read_text().splitlines():
            if line.startswith("ORATS_TOKEN="):
                env["ORATS_TOKEN"] = line.split("=", 1)[1].strip()
                break
    return env


def _run_cli(
    *,
    ticker: str,
    trade_date: dt.date,
    dte_low: int,
    dte_high: int,
    timeout_s: float = 30.0,
) -> list[dict]:
    env = _ensure_token_in_env(dict(os.environ))
    cmd = [
        "orats",
        "data",
        _ENDPOINT,
        "--ticker",
        ticker.upper(),
        "--trade-date",
        trade_date.isoformat(),
        "--dte",
        f"{dte_low},{dte_high}",
        "--fields",
        ",".join(_FIELDS),
        "--format",
        "json",
    ]
    proc = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    if proc.returncode != 0:
        raise ChainLoadError(
            f"orats {_ENDPOINT} for {ticker} @ {trade_date} failed "
            f"(rc={proc.returncode}): {proc.stderr.strip()[:400]}"
        )
    raw = proc.stdout
    for i, ch in enumerate(raw):
        if ch in "[{":
            raw = raw[i:]
            break
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ChainLoadError(
            f"orats {_ENDPOINT} for {ticker} @ {trade_date} returned "
            f"non-JSON output: {e}; first 200 chars: {proc.stdout[:200]!r}"
        ) from e
    if isinstance(parsed, dict):
        return [parsed]
    return list(parsed)


def _cache_path(
    cache_dir: Path, ticker: str, trade_date: dt.date, dte_low: int, dte_high: int
) -> Path:
    return (
        cache_dir
        / _ENDPOINT
        / ticker.upper()
        / f"{trade_date.isoformat()}_dte{dte_low}-{dte_high}.parquet"
    )


def _read_cache(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    try:
        return pd.read_parquet(path)
    except Exception:  # pragma: no cover — corrupted cache
        LOGGER.warning("chain cache read failed at %s; re-pulling", path)
        return None


def _write_cache(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def load_chain(
    ticker: str,
    trade_date: dt.date,
    *,
    dte_low: int = 25,
    dte_high: int = 45,
    cache_dir: Path | None = Path("data/cache/orats"),
) -> pd.DataFrame | None:
    """Load one (ticker, trade_date) chain slice in the [dte_low, dte_high] window.

    Returns ``None`` on any of:
      - empty CLI response
      - ORATS calendar block (holiday / weekend / future) — CLI exits rc=1
      - CLI / parse failure (logged as warning, NOT raised — the iron-
        condor sim treats missing chains as skip events).

    Otherwise returns a DataFrame with the columns in
    :data:`_FIELDS`.
    """
    if cache_dir is not None:
        cache_dir = Path(cache_dir)
        cached = _read_cache(_cache_path(cache_dir, ticker, trade_date, dte_low, dte_high))
        if cached is not None:
            return cached if not cached.empty else None

    try:
        rows = _run_cli(
            ticker=ticker,
            trade_date=trade_date,
            dte_low=dte_low,
            dte_high=dte_high,
        )
    except ChainLoadError as e:
        LOGGER.info("chain fetch skipped %s @ %s: %s", ticker, trade_date, e)
        return None

    df = pd.DataFrame(rows)
    if df.empty:
        LOGGER.info("chain %s @ %s: empty response", ticker, trade_date)
        if cache_dir is not None:
            _write_cache(_cache_path(cache_dir, ticker, trade_date, dte_low, dte_high), df)
        return None
    if cache_dir is not None:
        _write_cache(_cache_path(cache_dir, ticker, trade_date, dte_low, dte_high), df)
    return df


def make_cached_chain_loader(
    *,
    dte_low: int = 25,
    dte_high: int = 45,
    cache_dir: Path | None = Path("data/cache/orats"),
):
    """Return a ``(ticker, trade_date) -> chain_df_or_None`` callable.

    Convenience for :func:`simulate_iron_condor_pnl`'s
    ``orats_chain_loader`` arg.
    """

    def _loader(ticker: str, trade_date: dt.date) -> pd.DataFrame | None:
        return load_chain(
            ticker,
            trade_date,
            dte_low=dte_low,
            dte_high=dte_high,
            cache_dir=cache_dir,
        )

    return _loader
