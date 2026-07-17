"""The R9' publication-time rail — reader-level enforcement (LOCK-048 am-002 A2).

Every mirrored row carries the pair ``(event_date, published_at)``:

* ``event_date`` — the economic date of the datum (earnings announcement date,
  FRED observation date, short-interest settlement date, insider transaction
  date, 13F quarter end, index trade date). String ``YYYY-MM-DD`` (lake date
  convention, matching the ``strikes`` partitions).
* ``published_at`` — the UTC timestamp at which the datum became publicly
  knowable (EDGAR acceptance datetime, FRED/ALFRED vintage date, FINRA
  dissemination date, pinned end-of-day for same-evening publications).

The rail is **enforced in this module, not by convention**: features may join
mirror rows ONLY where ``published_at <= t``. :func:`pit_filter` /
:func:`pit_join` / :class:`MirrorReader` refuse frames that lack the rail
columns, refuse naive (timezone-less) timestamps, refuse null ``published_at``
values, and drop every row published after the as-of instant. There is no
bypass parameter — a consumer that wants unfiltered rows must not come through
this reader.

**As-of pin.** ``as_of`` accepts either a tz-aware timestamp (used exactly) or
a plain ``datetime.date``, which is pinned to **23:59:59 America/New_York on
that date** — "information available by the end of US trading day t". A naive
timestamp is a hard error, never guessed at.

**Point-in-time snapshots.** Snapshot-kind sources (the EDGAR security master)
publish one dated snapshot per operator run; :func:`select_pit_snapshot` picks
the latest ``snapshot_date <= t`` and :meth:`MirrorReader.load_security_master`
applies it before the row-level rail.
"""

from __future__ import annotations

import datetime as dt
import logging
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from optionsr.ingest.mirrors.schemas import get_mirror_schema, validate_mirror_frame

__all__ = [
    "RAIL_COLUMNS",
    "MirrorReader",
    "PublicationTimeRailError",
    "as_of_to_utc",
    "pit_filter",
    "pit_join",
    "require_rail",
    "select_pit_snapshot",
]

logger = logging.getLogger("optionsr.ingest.mirrors.rail")

#: The two binding rail columns (LOCK-048 am-002 A2). Present on EVERY row of
#: EVERY mirrored source; reader-enforced, never a convention.
RAIL_COLUMNS: tuple[str, str] = ("event_date", "published_at")

#: US market timezone for the end-of-day as-of pin.
_US_EASTERN = ZoneInfo("America/New_York")

#: Default local mirror root (research loop's bucket cache; R8 — the loop
#: never touches a vendor or public endpoint).
DEFAULT_MIRRORS_CACHE = Path("data/cache/mirrors")


class PublicationTimeRailError(RuntimeError):
    """A frame/join violates the R9' publication-time rail (never degraded)."""


def as_of_to_utc(as_of: dt.date | dt.datetime | pd.Timestamp) -> pd.Timestamp:
    """Normalise an as-of instant to a tz-aware UTC timestamp (pin above).

    * tz-aware datetime/Timestamp -> converted to UTC, used exactly.
    * plain ``datetime.date`` -> 23:59:59 America/New_York on that date.
    * naive datetime/Timestamp -> :class:`PublicationTimeRailError` (a naive
      instant is ambiguous by construction; the rail never guesses).
    """
    if isinstance(as_of, pd.Timestamp):
        if as_of.tzinfo is None:
            raise PublicationTimeRailError(
                f"naive as_of timestamp {as_of!r} refused — the R9' rail requires a "
                "tz-aware instant (or a plain date, pinned to 23:59:59 US/Eastern)."
            )
        return as_of.tz_convert("UTC")
    if isinstance(as_of, dt.datetime):  # must precede the dt.date check (subclass)
        if as_of.tzinfo is None:
            raise PublicationTimeRailError(
                f"naive as_of datetime {as_of!r} refused — the R9' rail requires a "
                "tz-aware instant (or a plain date, pinned to 23:59:59 US/Eastern)."
            )
        return pd.Timestamp(as_of).tz_convert("UTC")
    if isinstance(as_of, dt.date):
        eod = dt.datetime(as_of.year, as_of.month, as_of.day, 23, 59, 59, tzinfo=_US_EASTERN)
        return pd.Timestamp(eod).tz_convert("UTC")
    raise PublicationTimeRailError(f"unsupported as_of type {type(as_of).__name__}")


def require_rail(frame: pd.DataFrame, source: str) -> None:
    """Hard-fail unless *frame* satisfies the rail invariants.

    Checks: both rail columns present; ``published_at`` is tz-aware datetime;
    no null ``published_at`` (an unknown publication instant can never be
    proven ``<= t``, so it is an error, not a keep); ``event_date`` non-null.
    """
    missing = [c for c in RAIL_COLUMNS if c not in frame.columns]
    if missing:
        raise PublicationTimeRailError(
            f"{source}: rail columns {missing} absent — every mirrored row must carry "
            "(event_date, published_at) (LOCK-048 am-002 A2)."
        )
    pub = frame["published_at"]
    if not isinstance(pub.dtype, pd.DatetimeTZDtype):
        raise PublicationTimeRailError(
            f"{source}: published_at dtype {pub.dtype} refused — must be a tz-aware "
            "datetime column (stored UTC)."
        )
    if pub.isna().any():
        n = int(pub.isna().sum())
        raise PublicationTimeRailError(
            f"{source}: {n} row(s) with null published_at — an unknown publication "
            "instant cannot be proven <= t; fix the ingest, never default it."
        )
    if frame["event_date"].isna().any():
        n = int(frame["event_date"].isna().sum())
        raise PublicationTimeRailError(f"{source}: {n} row(s) with null event_date.")


def pit_filter(
    frame: pd.DataFrame,
    as_of: dt.date | dt.datetime | pd.Timestamp,
    *,
    source: str = "<frame>",
) -> pd.DataFrame:
    """Rows of *frame* with ``published_at <= as_of`` — the rail's core cut.

    Validates the rail invariants first (:func:`require_rail`); a row published
    after ``as_of`` can never appear in the result.
    """
    require_rail(frame, source)
    cutoff = as_of_to_utc(as_of)
    keep = frame["published_at"].dt.tz_convert("UTC") <= cutoff
    dropped = int((~keep).sum())
    if dropped:
        logger.debug("R9' rail: %s dropped %d row(s) published after %s", source, dropped, cutoff)
    return frame.loc[keep].reset_index(drop=True)


def pit_join(
    features: pd.DataFrame,
    mirror: pd.DataFrame,
    *,
    on: str | list[str],
    as_of: dt.date | dt.datetime | pd.Timestamp,
    source: str = "<mirror>",
    how: str = "left",
) -> pd.DataFrame:
    """Join *mirror* onto a feature frame, admitting ONLY rows published <= as_of.

    The mirror side is :func:`pit_filter`-ed BEFORE the merge, so a row
    published after ``as_of`` cannot leak into the feature frame no matter what
    the join keys say. ``how`` may not widen the feature index (only ``left``
    and ``inner`` are legal).
    """
    if how not in ("left", "inner"):
        raise PublicationTimeRailError(
            f"pit_join(how={how!r}) refused — only 'left'/'inner' keep the feature "
            "frame authoritative."
        )
    visible = pit_filter(mirror, as_of, source=source)
    return features.merge(visible, on=on, how=how)


def select_pit_snapshot(
    snapshot_dates: list[str],
    as_of: dt.date | dt.datetime | pd.Timestamp,
) -> str | None:
    """Latest snapshot with ``snapshot_date <= as_of`` (dates as ``YYYY-MM-DD``).

    The as-of date is the DATE part of the pinned as-of instant (US/Eastern
    end-of-day for plain dates). Returns None when every snapshot postdates
    ``as_of`` — the caller must treat that as "no security master yet", never
    silently use a future snapshot.
    """
    cutoff = as_of_to_utc(as_of).tz_convert(_US_EASTERN).date().isoformat()
    eligible = sorted(d for d in snapshot_dates if d <= cutoff)
    return eligible[-1] if eligible else None


class MirrorReader:
    """The ONLY legal research-loop entry into the mirrored sources (R8 + R9').

    Reads per-source parquet partitions from the LOCAL mirror root (the bucket
    cache under ``data/cache/mirrors`` by default — layout per
    :mod:`optionsr.ingest.mirrors.lake`) and applies the publication-time rail
    on every load. ``as_of`` is REQUIRED — there is no unfiltered load.
    """

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root is not None else DEFAULT_MIRRORS_CACHE

    def _source_dir(self, source: str) -> Path:
        return self.root / source

    def load(
        self,
        source: str,
        as_of: dt.date | dt.datetime | pd.Timestamp,
    ) -> pd.DataFrame:
        """All rows of a month-partitioned source published on or before ``as_of``."""
        schema = get_mirror_schema(source)
        if schema.kind != "month":
            raise PublicationTimeRailError(
                f"{source} is a {schema.kind}-kind source — use load_security_master()."
            )
        src_dir = self._source_dir(source)
        files = sorted(src_dir.glob("yyyy=*/mm=*/*.parquet"))
        if not files:
            raise FileNotFoundError(
                f"no local mirror partitions for {source!r} under {src_dir} — the research "
                "loop reads the bucket mirror only (R8); run the operator ingest first."
            )
        frame = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
        validate_mirror_frame(frame, source)
        return pit_filter(frame, as_of, source=source)

    def snapshot_dates(self, source: str = "sec_master") -> list[str]:
        """Published snapshot dates for a snapshot-kind source (sorted ascending)."""
        src_dir = self._source_dir(source)
        out = []
        for p in sorted(src_dir.glob("snapshot_date=*")):
            label = p.name.split("=", 1)[1]
            if any(p.glob("*.parquet")):
                out.append(label)
        return out

    def load_security_master(
        self,
        as_of: dt.date | dt.datetime | pd.Timestamp,
        *,
        source: str = "sec_master",
    ) -> pd.DataFrame:
        """The latest security-master snapshot with ``snapshot_date <= as_of``.

        Point-in-time by construction: later snapshots are invisible, and the
        row-level rail still applies on top (a snapshot published after
        ``as_of`` contributes nothing even if its date label predates it).
        """
        schema = get_mirror_schema(source)
        if schema.kind != "snapshot":
            raise PublicationTimeRailError(f"{source} is not a snapshot-kind source.")
        dates = self.snapshot_dates(source)
        if not dates:
            raise FileNotFoundError(
                f"no local {source!r} snapshots under {self._source_dir(source)}."
            )
        pick = select_pit_snapshot(dates, as_of)
        if pick is None:
            raise PublicationTimeRailError(
                f"{source}: every snapshot postdates as_of={as_of!r} (earliest {dates[0]}) — "
                "refusing to serve a future snapshot."
            )
        snap_dir = self._source_dir(source) / f"snapshot_date={pick}"
        files = sorted(snap_dir.glob("*.parquet"))
        frame = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
        validate_mirror_frame(frame, source)
        return pit_filter(frame, as_of, source=source)
