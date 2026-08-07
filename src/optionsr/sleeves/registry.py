"""System-score registry: the ``system:`` dataset seam (PR-SYS-CORE-042).

LOCK-034 D2 makes the operator's deck systems the primary side models. Each
system is a deterministic rule-based composite encoded as a continuous
``system_score`` column that the campaign runner thresholds like any other
trigger series. Lake datasets resolve through ``orats_lake.load_iv``; system
scores are computed from the indicator layer on Massive bars, so they need
their own first-class dataset path. The convention:

    EdgeSpec.dataset = "system:<system_id>"   (e.g. "system:squeeze_ultra")

routes :meth:`EdgeCampaignRunner._build_triggers` here instead of the lake.

Registration is EXPLICIT — a literal dict, no auto-discovery — because the
H-book system rosters are FIXED (LOCK-034 D1; roster changes only via LOCK).
Each system PR (SYS-043+) adds exactly one literal entry pointing at its score
function under the system's H-book package (``sleeves/H0..H3/<system>/``).

Score functions are CAUSAL (the indicator layer is truncation-invariant by CI
and the composition must not break that) and lake-only: no network, a bars
cache miss yields an EMPTY frame (see ``sleeves/_bars.py``), never a fetch.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

__all__ = [
    "SYSTEM_DATASET_PREFIX",
    "SYSTEM_SCORES",
    "ScoreFrameFn",
    "load_system_scores",
    "system_id_for",
]

# EdgeSpec.dataset values carrying this prefix resolve through SYSTEM_SCORES
# instead of the ORATS lake. The id after the prefix is the snake_case system
# id from docs/sleeves/catalog.md (e.g. "squeeze_ultra").
SYSTEM_DATASET_PREFIX = "system:"

# ScoreFrameFn(ticker, *, start, end, bars_loader=None) -> pd.DataFrame with
# columns [trade_date, system_score, ...named sub-components]. One row per
# trade_date (the LOCK-031 one-row-per-(ticker, trade_date) dedup still applies
# on the runner side as an invariant, but score frames are already daily).
ScoreFrameFn = Callable[..., Any]


def _squeeze_ultra_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H3 Squeeze-Ultra score (PR-SYS-SQUEEZE-043).

    The import happens per call so importing the registry stays light (the
    score function pulls pandas + the indicator layer); the registration
    itself remains the explicit literal entry below.
    """
    from optionsr.sleeves.H3.squeeze_ultra.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


def _raf_full_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H2 RAF-full score (PR-SYS-RAF-047).

    The import happens per call so importing the registry stays light (the
    score function pulls pandas + the indicator layer); the registration
    itself remains the explicit literal entry below.
    """
    from optionsr.sleeves.H2.raf_full.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


def _weekly_wires_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H2 Weekly-Wires score (PR-SYS-WIRES-046).

    Same convention as the Squeeze-Ultra shim above: the per-call import
    keeps the registry import light; the registration itself remains the
    explicit literal entry below.
    """
    from optionsr.sleeves.H2.weekly_wires.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


def _true_momentum_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H3 TrueMomentum score (TrueMomentum encoding, 2026-08-01).

    Same convention as the Squeeze-Ultra shim above: the per-call import
    keeps the registry import light; the registration itself remains the
    explicit literal entry below.
    """
    from optionsr.sleeves.H3.true_momentum.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


def _monster_momo_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H1 Monster-MOMO score (monster_momo encoding, 2026-08-02).

    Same convention as the Squeeze-Ultra shim above: the per-call import
    keeps the registry import light; the registration itself remains the
    explicit literal entry below.
    """
    from optionsr.sleeves.H1.monster_momo.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


def _tenx_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H2 10x (tenx) score (tenx encoding, 2026-08-02;
    third-bar re-encode 2026-08-04, ruling amendment — PROGRESS add. 17
    item 8).

    Same convention as the Squeeze-Ultra shim above: the per-call import
    keeps the registry import light; the registration itself remains the
    explicit literal entry below.
    """
    from optionsr.sleeves.H2.tenx.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


def _squeeze_anticipation_score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """Lazy shim for the H2 squeeze-anticipation score (encoding 2026-08-07;
    operator testimony — PROGRESS SESSION-26 addenda 40/40a; book H2 is an
    OPERATOR-CONFIRM proposal, spec header item 2).

    Same convention as the Squeeze-Ultra shim above: the per-call import
    keeps the registry import light; the registration itself remains the
    explicit literal entry below.
    """
    from optionsr.sleeves.H2.squeeze_anticipation.primary_model import score_frame

    return score_frame(ticker, start=start, end=end, bars_loader=bars_loader)


# EXPLICIT literal registrations ONLY (fixed-roster discipline, LOCK-034 D1).
# Each system PR adds one entry pointing at its score function.
SYSTEM_SCORES: dict[str, ScoreFrameFn] = {
    "squeeze_ultra": _squeeze_ultra_score_frame,  # H3 (PR-SYS-SQUEEZE-043)
    "raf_full": _raf_full_score_frame,  # H2 (PR-SYS-RAF-047)
    "weekly_wires": _weekly_wires_score_frame,  # H2 (PR-SYS-WIRES-046)
    "true_momentum": _true_momentum_score_frame,  # H3 (TrueMomentum encoding 2026-08-01)
    "monster_momo": _monster_momo_score_frame,  # H1 (monster_momo encoding 2026-08-02)
    "tenx": _tenx_score_frame,  # H2 (tenx 2026-08-02, RULING 2 — add. 11; third-bar amendment 2026-08-04 — add. 17 item 8)
    "squeeze_anticipation": _squeeze_anticipation_score_frame,  # H2 proposed (system #8, testimony 2026-08-07 — add. 40/40a; roster addition operator-pending)
}


def system_id_for(dataset: str) -> str | None:
    """The system id from a ``system:<id>`` dataset value, else ``None``.

    ``None`` for lake datasets (no prefix) and for a bare/blank ``system:``
    value — callers treat both as "not a resolvable system dataset".
    """
    if not dataset.startswith(SYSTEM_DATASET_PREFIX):
        return None
    system_id = dataset[len(SYSTEM_DATASET_PREFIX) :].strip()
    return system_id or None


def load_system_scores(
    ticker: str,
    dataset: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> Any:
    """``load_iv``-shaped adapter: route a ``system:`` dataset to its score fn.

    Mirrors the ``orats_lake.load_iv(ticker, dataset, *, start, end)`` calling
    convention so the runner's loader seam stays uniform. Raises ``KeyError``
    on an unknown or unparseable system id — the runner's default seam wraps
    this (exception -> ``None`` -> honest blocked routing), and the edge
    backlog marks unregistered ids ``blocked_on_engine`` before a campaign
    ever loads, so the raise is a defense-in-depth tripwire, not a hot path.
    """
    system_id = system_id_for(dataset)
    if system_id is None:
        raise KeyError(
            f"not a system dataset: {dataset!r} "
            f"(expected {SYSTEM_DATASET_PREFIX!r} + a registered system id)"
        )
    score_fn = SYSTEM_SCORES.get(system_id)
    if score_fn is None:
        registered = sorted(SYSTEM_SCORES) or ["<none yet>"]
        raise KeyError(
            f"system id {system_id!r} is not registered in SYSTEM_SCORES "
            f"(registered: {registered}); each system PR registers its score "
            "function explicitly — no auto-discovery (LOCK-034 D1)"
        )
    if bars_loader is None:
        return score_fn(ticker, start=start, end=end)
    return score_fn(ticker, start=start, end=end, bars_loader=bars_loader)
