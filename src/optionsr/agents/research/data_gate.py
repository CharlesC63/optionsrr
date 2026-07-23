"""DF-1 honest S3-materialization data-gate (§12A DATA FOUNDATION REBUILD).

A fail-CLOSED preflight for the research loop: a campaign whose trigger DATASET
is not materialized in the S3 research lake is blocked-on-data BEFORE it runs, so
the loop can never "complete" a campaign degenerately off the stale SPY-warm
local cache (``data/cache/orats_lake``) while the lake itself is empty for that
dataset. This closes the SESSION-16 false-negative source: an ETF/index campaign
firing 150 unconditional trades off SPY's one warm cache partition (CAMP-9159),
while a single-name campaign for the same dataset blocked cleanly — a DIShonest,
universe-dependent block instead of an honest one.

Semantics (deliberately narrow — the floor, not the ceiling, of data honesty):

* **Dataset-level, not column-level.** The gate asks "does this dataset have ANY
  materialized partition in S3?", NOT "does the trigger column exist?". A
  materialized dataset that is missing the specific trigger column still routes
  through the runner's existing honest missing-column block
  (``_build_triggers`` -> ``blocked_on_data`` "not in the lake"), which carries
  the P3.4 known-gap / retest routing. Splitting the two keeps that path — and
  its tests — unchanged: this gate only fires on TOTAL dataset absence
  (the hvs/dailies-style gap), the exact thing the local cache was masking.
* **Reads S3 directly, cache-bypassed.** The default probe reads the lake with
  ``cache_dir=None`` so its verdict reflects S3, never a stale
  ``data/cache/orats_lake`` partition — which is why it does not inherit the
  false-negative it exists to close (the "ignore the cache" half of DF-1).
* **Not a coverage-completeness check.** Per-ticker coverage and
  coverage-window freshness stay owned by
  :func:`data_coverage.windows_fully_covered` (the coverage report) and the
  DF-3/DF-5 derivations. This gate is total-absence only.

Scope: only S3 lake datasets (:func:`gated_datasets`, sourced from
``orats_lake.DATASETS``) are gated here. ``system:``-prefixed rule-based scores
and UW dealer-flow/GEX datasets are gated upstream (the system-score registry /
the GEX-availability predicate in ``EdgeCampaignRunner._blocked_reason``) and are
skipped by :func:`is_gated_dataset`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from functools import lru_cache
from typing import Any, NamedTuple

__all__ = [
    "DEFAULT_PROBE_TICKER_CAP",
    "DEFAULT_PROBE_WINDOW_DAYS",
    "MaterializationProbe",
    "gated_datasets",
    "is_gated_dataset",
    "probe_materialized",
]


class MaterializationProbe(NamedTuple):
    """Outcome of an S3-materialization probe, carrying BOTH interpretations.

    * ``materialized`` — the dataset has ≥1 non-empty partition in the sample.
    * ``confirmed_absent`` — the dataset is *definitively* absent: every probed
      ticker returned an empty frame with **zero probe errors**. This is
      deliberately narrower than ``not materialized``: a probe that raised
      (transient S3 error) leaves the dataset *unconfirmed*, neither materialized
      nor confirmed-absent.
    * ``reason`` — human-readable explanation.

    Two consumers read this differently, on purpose. The campaign GATE fails
    CLOSED — it blocks on ``not materialized`` (errors included), because running
    a campaign it cannot confirm has data is the exact false-negative it exists to
    prevent. The destructive PURGE fails SAFE — it deletes only on
    ``confirmed_absent``, because for an S3-absent dataset the local cache is the
    only copy and a transient probe error must never trigger a delete.
    """

    materialized: bool
    confirmed_absent: bool
    reason: str


#: Bounded ticker sample per probe. A materialized dataset short-circuits on the
#: first non-empty ticker; a truly-absent one costs at most this many loads
#: (memoised per dataset by the caller), so a large predicate-derived universe
#: never turns the gate into a full-universe sweep.
DEFAULT_PROBE_TICKER_CAP = 32

#: The probe reads a bounded recent slice of the campaign's discovery window
#: (``[discovery_end - N days, discovery_end]``). Recent in-sample data is where
#: a materialized dataset is most reliably present, and a narrow window keeps the
#: absent-dataset probe cheap (one to a few month-partitions per ticker).
DEFAULT_PROBE_WINDOW_DAYS = 62


@lru_cache(maxsize=1)
def gated_datasets() -> frozenset[str]:
    """The S3 lake datasets the materialization gate governs.

    Sourced lazily from ``orats_lake.DATASETS`` so the gate and the reader share
    one vocabulary (no hand-maintained duplicate to drift). Lazy + cached so
    importing this module stays free of ``orats_lake``'s pandas/boto3 weight.
    """
    from optionsr.data.orats_lake import DATASETS

    return frozenset(DATASETS)


def is_gated_dataset(dataset: str) -> bool:
    """True iff ``dataset`` is an S3 lake dataset subject to the gate.

    ``system:``-prefixed and non-lake (UW/dealer-flow) datasets return False:
    they are not materialized in the ORATS lake and are gated elsewhere.
    """
    return dataset in gated_datasets()


def probe_materialized(
    dataset: str,
    universe: tuple[str, ...],
    *,
    loader: Callable[..., Any],
    window: tuple[date, date],
    ticker_cap: int = DEFAULT_PROBE_TICKER_CAP,
) -> MaterializationProbe:
    """Does ``dataset`` have ANY non-empty partition in S3 over ``window``?

    Probes up to ``ticker_cap`` tickers from ``universe`` via ``loader`` (called
    ``loader(ticker, dataset, start=..., end=...)`` -> DataFrame | None) and
    short-circuits on the first non-empty frame. Materialization is dataset-level
    — the trigger column is NOT required here (see module docstring).

    Returns a :class:`MaterializationProbe`. ``materialized`` is True on the first
    non-empty frame. ``confirmed_absent`` is True ONLY when every probed ticker
    returned an empty frame with **zero errors** — a probe that raised leaves the
    dataset unconfirmed (``materialized=False, confirmed_absent=False``), so the
    gate still fails CLOSED (blocks on ``not materialized``) while the destructive
    purge stays SAFE (acts only on ``confirmed_absent``).
    """
    start, end = window
    sampled = list(universe)[:ticker_cap]
    span = f"{start.isoformat()}..{end.isoformat()}"
    if not sampled:
        # Nothing probed -> cannot confirm anything (gate blocks; purge preserves).
        return MaterializationProbe(False, False, f"{dataset}: empty universe — nothing to probe")

    errors: list[str] = []
    for ticker in sampled:
        try:
            frame = loader(ticker, dataset, start=start, end=end)
        except Exception as exc:
            errors.append(f"{ticker}: {type(exc).__name__}: {exc}")
            continue
        if frame is not None and len(frame) > 0:
            return MaterializationProbe(
                True,
                False,
                f"{dataset}: materialized in S3 — non-empty partition for {ticker} over {span}",
            )

    if errors:
        # Some/all probes raised: NOT materialized, but NOT confirmed-absent either.
        return MaterializationProbe(
            False,
            False,
            f"{dataset}: not confirmed materialized in S3 over {span} "
            f"({len(sampled)} tickers probed; {len(errors)} raised, first: {errors[0]})",
        )
    # Every probe returned cleanly empty: definitively absent.
    return MaterializationProbe(
        False,
        True,
        f"{dataset}: no non-empty partition in S3 over {span} "
        f"across {len(sampled)} probed tickers — absent from the lake",
    )
