"""Phase-8 backfill harness (PR-H).

Sweep an as_of grid, call a sleeve-supplied ``compute_fn`` per step,
and write scalar outputs through the existing per-ticker Parquet
writer.  See ``docs/design/phase8.md`` §4 for the design.

The harness is sleeve-agnostic: heterogeneous compute signatures across
sleeves (f1's ``pd.Series``, f7's ``dict + summaries_dict``, f9's
``alerts + spot``, f13's ``payload + ticker + as_of`` ...) are absorbed
by ``fetch_inputs_fn``.  This module never imports from
``optionsr.signals`` or ``optionsr.sleeves`` — contract 4
("Pipeline layer isolation") in ``pyproject.toml`` exists to keep it
that way.
"""

from __future__ import annotations

import datetime as dt
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import yaml

from optionsr.io.per_ticker_writer import write_per_ticker
from optionsr.pipeline.models import BackfillFailure, BackfillReport

__all__ = ["ReplayableClient", "UWReplayClient", "backfill_feature"]


@runtime_checkable
class ReplayableClient(Protocol):
    """A client that exposes ``replay_mode: bool``.

    The harness refuses to run against a client whose ``replay_mode`` is
    False (phase8.md §4.3 #3) — that's the hard guard against burning
    paid API quota on a multi-month sweep when you meant to replay
    cached snapshots.  Sleeve fixture/replay clients set
    ``replay_mode = True``; the live HTTP client leaves it absent or
    False.
    """

    replay_mode: bool


@runtime_checkable
class UWReplayClient(Protocol):
    """Read-only typed interface for UW backfill-replay data sources (PR-M).

    Adds an enumeration surface on top of :class:`ReplayableClient`:
    callers need to know which ``(ticker, as_of)`` pairs the source can
    answer *before* calling :func:`backfill_feature`.

    PR-M ships:
      * ``SyntheticUWReplayClient`` in
        ``tests/sleeves/S_FLOW_meta/conftest.py`` — in-memory
        deterministic payloads keyed on ``(ticker, as_of)``.

    PR-M2 (deferred) ships:
      * ``S3UWReplayClient`` — reads
        ``s3://optionsr-uw/snapshots/...``.

    The existing :class:`SFlowClient` (PR-E) intentionally does NOT
    satisfy this Protocol — it lacks ``list_tickers`` / ``list_as_ofs``
    because it's a live HTTP wrapper, not a replay source.  That
    asymmetry is the §13b ping-1 resolution in PR-M.md.  Python
    Protocols are structural (no inheritance required), so the
    Synthetic and S3 implementations satisfy it without importing
    from this module.
    """

    replay_mode: bool

    def fetch_inputs(self, *, as_of: dt.datetime, ticker: str) -> Mapping[str, Any]:
        """Return the dict that the sleeve's ``compute(...)`` unpacks.

        For S_FLOW this is
        ``{"payload": flow_alerts_response, "spot_payload": spot_exposures_response}``
        — the shape ``SFlowClient.fetch_*`` already produces today.
        """

    def list_tickers(self) -> Sequence[str]:
        """All tickers with at least one snapshot in this source."""

    def list_as_ofs(
        self,
        *,
        ticker: str,
        start: dt.datetime,
        end: dt.datetime,
        step: dt.timedelta,
    ) -> Sequence[dt.datetime]:
        """All available ``as_of`` times in ``[start, end)`` at ``step``
        cadence for ``ticker``.  ``backfill_feature`` enumerates sweeps
        from this surface.
        """


def _require_utc(value: dt.datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() != dt.timedelta(0):
        raise ValueError(f"{name} must be tz-aware UTC (got {value!r})")


def _load_universe_tickers(universe_path: Path | None) -> tuple[set[str], Path]:
    """Load the flat ``tickers`` list from ``config/universe.yaml``.

    Defaults to the repo's pinned universe (the same file ``universe_lock``
    CI checks).  Callers may pass a fixture path for tests.
    """
    path = universe_path or (Path(__file__).resolve().parents[3] / "config" / "universe.yaml")
    with path.open() as fh:
        cfg = yaml.safe_load(fh)
    tickers = cfg.get("tickers", []) if isinstance(cfg, dict) else []
    if not isinstance(tickers, list) or not all(isinstance(t, str) for t in tickers):
        raise ValueError(f"universe.yaml at {path} has malformed `tickers` list")
    return {t.upper() for t in tickers}, path


def _file_exists_for(
    sleeve: str, feature: str, ticker: str, as_of: dt.datetime, root: Path
) -> bool:
    """Reproduce the writer's deterministic path and probe for existence.

    Duplicating the 5-line path construction is intentional — the writer
    is frozen.  Both call sites get updated together if the scheme
    changes.
    """
    as_of_utc = as_of.astimezone(dt.UTC)
    partition = (
        Path(root)
        / sleeve
        / feature
        / f"ticker={ticker.upper()}"
        / f"asof_date={as_of_utc.strftime('%Y-%m-%d')}"
        / f"part-{as_of_utc.strftime('%H%M%S')}.parquet"
    )
    return partition.exists()


def backfill_feature(
    *,
    sleeve: str,
    feature: str,
    ticker: str,
    start: dt.datetime,
    end: dt.datetime,
    step: dt.timedelta,
    compute_fn: Callable[..., float],
    fetch_inputs_fn: Callable[..., Mapping[str, Any]],
    root: Path,
    skip_existing: bool = True,
    universe_path: Path | None = None,
) -> BackfillReport:
    """Sweep ``[start, end)`` at cadence ``step`` and write feature scalars.

    See ``docs/design/phase8.md`` §4.1 for the spec and §4.3 for the
    hard guards (UTC tzinfo, end>start, step explosion cap, replay-mode
    client, ticker in universe).

    ``fetch_inputs_fn`` must be a **bound method** on a
    :class:`ReplayableClient` whose ``replay_mode`` is True; a free
    function is rejected.  This is the design intent — callers wire
    ``fetch_inputs_fn=client.fetch_inputs``.

    Exceptions raised by ``compute_fn`` or ``fetch_inputs_fn`` are
    captured as :class:`BackfillFailure` entries (capped at 100;
    further failures bump ``overflow_count``) — the harness never
    propagates them.
    """
    # --- Hard guards (§4.3) -------------------------------------------------
    _require_utc(start, "start")
    _require_utc(end, "end")
    if end <= start:
        raise ValueError(f"end must be > start (got start={start!r}, end={end!r})")
    if step <= dt.timedelta(0):
        raise ValueError(f"step must be positive (got {step!r})")

    n_steps_estimate = (end - start) / step
    if n_steps_estimate > 100_000:
        raise ValueError(f"step explosion: (end-start)/step={n_steps_estimate:.0f} > 100_000")

    client = getattr(fetch_inputs_fn, "__self__", None)
    if not isinstance(client, ReplayableClient):
        raise ValueError(
            "backfill_feature requires fetch_inputs_fn to be a bound method on a "
            f"ReplayableClient (exposing replay_mode: bool); got {fetch_inputs_fn!r}"
        )
    if not client.replay_mode:
        raise ValueError(
            "backfill_feature refuses to run against a client with replay_mode=False; "
            f"got client={client!r}"
        )

    universe, universe_path_used = _load_universe_tickers(universe_path)
    if ticker.upper() not in universe:
        raise ValueError(f"{ticker} not in universe ({universe_path_used})")

    # --- Iterate ------------------------------------------------------------
    t0 = time.monotonic()
    failures: list[BackfillFailure] = []
    overflow_count = 0
    n_attempted = n_written = n_skipped = n_failed = 0

    as_of = start
    while as_of < end:
        n_attempted += 1
        try:
            if skip_existing and _file_exists_for(sleeve, feature, ticker, as_of, root):
                n_skipped += 1
                as_of += step
                continue

            inputs = fetch_inputs_fn(as_of=as_of, ticker=ticker)
            value = compute_fn(**inputs)
            write_per_ticker(
                sleeve=sleeve,
                feature=feature,
                ticker=ticker,
                as_of=as_of,
                value=float(value),
                root=root,
            )
            n_written += 1
        except Exception as exc:
            # Per PR-G's BackfillReport validator, n_failed and overflow_count
            # are disjoint: n_attempted = n_written + n_skipped + n_failed
            # + overflow_count. n_failed counts captured failures (≤100);
            # overflow_count tracks excess beyond the cap.
            if len(failures) < 100:
                n_failed += 1
                failures.append(
                    BackfillFailure(
                        as_of=as_of,
                        exception_class=type(exc).__name__,
                        exception_message=repr(exc)[:500],
                    )
                )
            else:
                overflow_count += 1
        as_of += step

    return BackfillReport(
        sleeve=sleeve,
        feature=feature,
        ticker=ticker.upper(),
        start=start,
        end=end,
        step_seconds=int(step.total_seconds()),
        n_attempted=n_attempted,
        n_written=n_written,
        n_skipped_existing=n_skipped,
        n_failed=n_failed,
        failures=failures,
        overflow_count=overflow_count,
        elapsed_seconds=time.monotonic() - t0,
    )
