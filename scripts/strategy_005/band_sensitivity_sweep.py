"""Conjunction-aware sensitivity diagnostic for Strategy 005's three real bands.

PR #85's post-recalibration `--live` verdict was `INSUFFICIENT_TRIGGERS`
(5 / 3,368): the vrp_adj 1.10 → 1.05 recalibration improved the
trigger count, but exposed two new bottlenecks — the ivRank1y and
ts_vrp_ratio bands. PR #84's sensitivity sweep was single-knob (vrp_adj
in isolation, 123 cells clear at 1.05) which gave a misleadingly clean
answer; this script fixes that methodological gap with a **conjunction-
aware joint sweep** of all 3 real bands under the FULL AND.

Methodology
===========

The Strategy 005 primary rule ANDs five conditions; the two L3 stubs
(`gex_net_sign`, `oscillator_state`) are permissive in live_panel.py,
so the three ORATS-real bands are what bind in practice:

    vrp_adj         >= V              (card: 1.05)
    ivRank1y        in [I_lo, I_hi]   (card: [0.30, 0.80])
    ts_vrp_ratio    in [T_lo, T_hi]   (card: [0.95, 1.10])

The script computes four artifacts:

A. **One-band-at-a-time (OBAT) marginals.** Vary one knob across its
   grid; hold the other two bands at card values. Count triggers under
   the FULL AND. Five marginal tables (V, I_lo, I_hi, T_lo, T_hi).

B. **Pairwise heatmaps.** Vary two band knobs at a time, hold the third
   at card. Three heatmaps: (V × I_lo), (V × T_lo), (I_lo × T_lo).

C. **Filter contribution attribution.** Per panel row, record which
   bands it fails. Counts by pass-tier and per-band kill rate.

D. **Classifier (B1-B5).** Selects the most defensible joint
   loosening per :func:`classify_band_verdict`.

This script is read-only with respect to strategy specs. The
verdict it writes IS the deliverable; the next-PR operator decides
whether (and how) to amend.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
    TRAINING_UNIVERSE_3,
)

LOGGER = logging.getLogger("strategy_005.band_sensitivity_sweep")

# Sweep grids — chosen tight to limit computational scope.
V_GRID: tuple[float, ...] = (1.00, 1.02, 1.05, 1.07, 1.10)
I_LO_GRID: tuple[float, ...] = (0.20, 0.25, 0.30, 0.35)
I_HI_GRID: tuple[float, ...] = (0.70, 0.75, 0.80, 0.85, 0.90)
T_LO_GRID: tuple[float, ...] = (0.90, 0.93, 0.95, 0.97)
T_HI_GRID: tuple[float, ...] = (1.05, 1.08, 1.10, 1.12, 1.15)

# Card values (post-PR #85). Source of truth: feature_registry/feature_cards/
# strategy_005_vrp_ic_index.yaml::signal_formula.entry_filters.
CARD_V: float = 1.05
CARD_I_LO: float = 0.30
CARD_I_HI: float = 0.80
CARD_T_LO: float = 0.95
CARD_T_HI: float = 1.10

DSR_FLOOR: int = 30
DEFAULT_START = dt.date(2021, 12, 1)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DECISIONS_DIR = _REPO_ROOT / "optionsr_logs" / "decisions"
_DIAGNOSTICS_DIR = _REPO_ROOT / "optionsr_logs" / "diagnostics"

Verdict = Literal[
    "B1_vrp_dominant",
    "B2_ivRank_dominant",
    "B3_ts_vrp_dominant",
    "B4_joint_binding",
    "B5_no_safe_calibration",
]


# --- Predicate primitives ----------------------------------------------------


def _vrp_pass(panel: pd.DataFrame, v: float) -> pd.Series:
    return panel["vrp_adj"] >= v


def _ivrank_pass(panel: pd.DataFrame, i_lo: float, i_hi: float) -> pd.Series:
    return panel["ivRank1y"].between(i_lo, i_hi, inclusive="both")


def _tsvrp_pass(panel: pd.DataFrame, t_lo: float, t_hi: float) -> pd.Series:
    return panel["ts_vrp_ratio"].between(t_lo, t_hi, inclusive="both")


def _full_and(
    panel: pd.DataFrame,
    *,
    v: float,
    i_lo: float,
    i_hi: float,
    t_lo: float,
    t_hi: float,
) -> pd.Series:
    return _vrp_pass(panel, v) & _ivrank_pass(panel, i_lo, i_hi) & _tsvrp_pass(panel, t_lo, t_hi)


def _count_full_and(panel: pd.DataFrame, **kwargs) -> int:
    return int(_full_and(panel, **kwargs).sum())


# --- A. OBAT marginal sweeps --------------------------------------------------


@dataclass(frozen=True, slots=True)
class _BandKnob:
    name: str
    grid: tuple[float, ...]
    card_value: float
    # Returns a count() callable for a specific grid value.
    apply: object


def _card_kwargs() -> dict[str, float]:
    return {
        "v": CARD_V,
        "i_lo": CARD_I_LO,
        "i_hi": CARD_I_HI,
        "t_lo": CARD_T_LO,
        "t_hi": CARD_T_HI,
    }


def compute_obat_marginal(panel: pd.DataFrame, knob: str, grid: Sequence[float]) -> pd.DataFrame:
    """Vary one knob; hold the other four bands at card. Count full-AND triggers.

    Args:
        panel: Live feature panel (MultiIndexed by (trade_date, ticker)).
        knob: One of ``'v'``, ``'i_lo'``, ``'i_hi'``, ``'t_lo'``, ``'t_hi'``.
        grid: Sweep values for that knob.

    Returns:
        DataFrame with columns ``[value, triggers, delta_vs_card, is_card]``.
    """
    valid = {"v", "i_lo", "i_hi", "t_lo", "t_hi"}
    if knob not in valid:
        raise ValueError(f"knob must be in {valid}, got {knob!r}")
    base = _card_kwargs()
    card_count = _count_full_and(panel, **base)
    rows: list[dict] = []
    card_values = {
        "v": CARD_V,
        "i_lo": CARD_I_LO,
        "i_hi": CARD_I_HI,
        "t_lo": CARD_T_LO,
        "t_hi": CARD_T_HI,
    }
    for val in grid:
        kwargs = dict(base)
        kwargs[knob] = float(val)
        n = _count_full_and(panel, **kwargs)
        rows.append(
            {
                "value": float(val),
                "triggers": n,
                "delta_vs_card": n - card_count,
                "is_card": float(val) == card_values[knob],
            }
        )
    return pd.DataFrame(rows)


# --- B. Pairwise heatmaps ----------------------------------------------------


def compute_pairwise_heatmap(
    panel: pd.DataFrame,
    knob_row: str,
    grid_row: Sequence[float],
    knob_col: str,
    grid_col: Sequence[float],
) -> pd.DataFrame:
    """2D sweep of two knobs (held: the other three at card).

    Returns a DataFrame indexed by ``grid_row`` with columns ``grid_col``
    whose cells are trigger counts under the FULL AND.
    """
    valid = {"v", "i_lo", "i_hi", "t_lo", "t_hi"}
    if knob_row not in valid or knob_col not in valid:
        raise ValueError(f"knobs must be in {valid}")
    if knob_row == knob_col:
        raise ValueError("knob_row and knob_col must differ")
    base = _card_kwargs()
    out: dict[float, list[int]] = {c: [] for c in grid_col}
    for r in grid_row:
        for c in grid_col:
            kwargs = dict(base)
            kwargs[knob_row] = float(r)
            kwargs[knob_col] = float(c)
            out[c].append(_count_full_and(panel, **kwargs))
    return pd.DataFrame(out, index=list(grid_row))


# --- C. Filter contribution attribution ---------------------------------------


@dataclass(frozen=True, slots=True)
class FilterContribution:
    """Counts of how panel rows split across band-pass status (at card values)."""

    total_rows: int
    pass_all_3: int
    fail_vrp_only: int
    fail_ivRank_only: int
    fail_ts_vrp_only: int
    fail_two_or_more: int
    # Per-band kill rate: rows where exactly THIS band's predicate is False
    # (regardless of how the other bands evaluated). Sums to >= total_rows
    # for rows that fail multiple bands.
    vrp_kills: int
    ivRank_kills: int
    ts_vrp_kills: int


def compute_filter_contribution(panel: pd.DataFrame) -> FilterContribution:
    """Per-band kill counts at card band values."""
    v_ok = _vrp_pass(panel, CARD_V)
    i_ok = _ivrank_pass(panel, CARD_I_LO, CARD_I_HI)
    t_ok = _tsvrp_pass(panel, CARD_T_LO, CARD_T_HI)

    # Tier breakdown.
    pass_count = v_ok.astype(int) + i_ok.astype(int) + t_ok.astype(int)
    total = int(len(panel))
    pass_all_3 = int((pass_count == 3).sum())
    pass_2 = pass_count == 2
    fail_vrp_only = int((pass_2 & ~v_ok).sum())
    fail_ivRank_only = int((pass_2 & ~i_ok).sum())
    fail_ts_vrp_only = int((pass_2 & ~t_ok).sum())
    fail_two_or_more = int((pass_count <= 1).sum())

    return FilterContribution(
        total_rows=total,
        pass_all_3=pass_all_3,
        fail_vrp_only=fail_vrp_only,
        fail_ivRank_only=fail_ivRank_only,
        fail_ts_vrp_only=fail_ts_vrp_only,
        fail_two_or_more=fail_two_or_more,
        vrp_kills=int((~v_ok).sum()),
        ivRank_kills=int((~i_ok).sum()),
        ts_vrp_kills=int((~t_ok).sum()),
    )


# --- D. Classifier -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CandidateBands:
    """A proposed loosening tuple + the joint trigger count it produces."""

    v: float
    i_lo: float
    i_hi: float
    t_lo: float
    t_hi: float
    joint_triggers: int


@dataclass(frozen=True, slots=True)
class BandVerdict:
    hypothesis: Verdict
    reasoning: str
    contribution: FilterContribution
    candidate: CandidateBands | None
    notes: list[str] = field(default_factory=list)


def _candidate_max_loosening_count(panel: pd.DataFrame) -> int:
    """Triggers under the widest knobs in every grid (sanity ceiling)."""
    return _count_full_and(
        panel,
        v=min(V_GRID),
        i_lo=min(I_LO_GRID),
        i_hi=max(I_HI_GRID),
        t_lo=min(T_LO_GRID),
        t_hi=max(T_HI_GRID),
    )


def _pick_balanced_candidate(panel: pd.DataFrame) -> CandidateBands:
    """Greedy candidate: loosen each knob just enough to clear DSR_FLOOR jointly.

    Loosens by one grid step (in the looser direction) per knob in priority
    order — vrp_adj, ivRank_lo, ts_vrp_ratio_lo, then upper bounds — until
    the joint count reaches DSR_FLOOR or no more loosening remains.
    """
    state = _card_kwargs()
    # Loosening order: (knob, sorted grid in direction-of-loosening).
    plan: list[tuple[str, list[float]]] = [
        ("v", [g for g in sorted(V_GRID) if g < CARD_V]),  # lower V loosens
        ("i_lo", [g for g in sorted(I_LO_GRID) if g < CARD_I_LO]),
        ("t_lo", [g for g in sorted(T_LO_GRID) if g < CARD_T_LO]),
        ("i_hi", [g for g in sorted(I_HI_GRID, reverse=True) if g > CARD_I_HI]),
        ("t_hi", [g for g in sorted(T_HI_GRID, reverse=True) if g > CARD_T_HI]),
    ]
    # Apply one step at a time, round-robin, until we hit the floor.
    pointers = {k: 0 for k, _ in plan}
    while _count_full_and(panel, **state) < DSR_FLOOR:
        advanced = False
        for knob, choices in plan:
            i = pointers[knob]
            if i >= len(choices):
                continue
            state[knob] = choices[i]
            pointers[knob] = i + 1
            advanced = True
        if not advanced:
            break
    return CandidateBands(
        v=state["v"],
        i_lo=state["i_lo"],
        i_hi=state["i_hi"],
        t_lo=state["t_lo"],
        t_hi=state["t_hi"],
        joint_triggers=_count_full_and(panel, **state),
    )


def classify_band_verdict(panel: pd.DataFrame) -> BandVerdict:
    """Classify which band is binding and propose a candidate loosening."""
    contrib = compute_filter_contribution(panel)
    candidate = _pick_balanced_candidate(panel)
    ceiling = _candidate_max_loosening_count(panel)

    # B5: even max loosening can't reach the floor.
    if ceiling < DSR_FLOOR:
        return BandVerdict(
            hypothesis="B5_no_safe_calibration",
            reasoning=(
                f"Even at the loosest grid values across all three bands "
                f"(V={min(V_GRID)}, I in [{min(I_LO_GRID)}, {max(I_HI_GRID)}], "
                f"T in [{min(T_LO_GRID)}, {max(T_HI_GRID)}]), only {ceiling} "
                f"rows trigger jointly — below the DSR floor of {DSR_FLOOR}. "
                f"Strategy 005 does not work on liquid index ETFs at any "
                f"defensible band combination. Next move: expand training "
                f"universe (e.g., add sector ETFs) OR pivot strategy."
            ),
            contribution=contrib,
            candidate=None,
        )

    # B1-B4 dispatch on which "fail X only" tier dominates.
    fail_only = {
        "vrp": contrib.fail_vrp_only,
        "ivRank": contrib.fail_ivRank_only,
        "ts_vrp": contrib.fail_ts_vrp_only,
    }
    total_fail_only = sum(fail_only.values())

    if total_fail_only == 0 and contrib.pass_all_3 < DSR_FLOOR:
        # No single-band-only kill dominates because almost every row fails
        # >= 2 bands. That's joint-binding.
        hypothesis: Verdict = "B4_joint_binding"
        reasoning = (
            f"At card band values, only {contrib.pass_all_3} rows pass all 3 "
            f"bands and only {total_fail_only} pass exactly 2 (i.e., almost "
            f"every kill happens on >=2 bands simultaneously). No single band "
            f"dominates; ALL 3 are co-binding. Candidate "
            f"loosening across all 3 bands together (greedy round-robin from "
            f"the grid). Joint trigger count under candidate: "
            f"{candidate.joint_triggers}."
        )
    else:
        # Pick the band whose fail-only tier dominates.
        dominant = max(fail_only.items(), key=lambda kv: kv[1])
        dominant_band = dominant[0]
        if dominant[1] == 0 or dominant[1] < 0.5 * max(1, total_fail_only):
            hypothesis = "B4_joint_binding"
            reasoning = (
                f"At card band values, the fail-only tiers split "
                f"approximately evenly ({fail_only}). No single band "
                f"dominates by the 50% rule; ALL 3 are partially-binding. "
                f"Joint candidate triggers: {candidate.joint_triggers}."
            )
        elif dominant_band == "vrp":
            hypothesis = "B1_vrp_dominant"
            reasoning = (
                f"At card bands, vrp_adj alone kills {contrib.fail_vrp_only} "
                f"otherwise-2-of-3-passing rows (vs ivRank {contrib.fail_ivRank_only}, "
                f"ts_vrp {contrib.fail_ts_vrp_only}). The vrp_adj 1.05 cutoff "
                f"remains the primary bottleneck even post-PR #85; further "
                f"loosening (e.g., 1.02) is the next amendment candidate."
            )
        elif dominant_band == "ivRank":
            hypothesis = "B2_ivRank_dominant"
            reasoning = (
                f"At card bands, the ivRank1y band kills "
                f"{contrib.fail_ivRank_only} otherwise-2-of-3-passing rows "
                f"(vs vrp {contrib.fail_vrp_only}, ts_vrp "
                f"{contrib.fail_ts_vrp_only}). Widening the ivRank1y band "
                f"is the next amendment candidate."
            )
        else:  # ts_vrp
            hypothesis = "B3_ts_vrp_dominant"
            reasoning = (
                f"At card bands, the ts_vrp_ratio band kills "
                f"{contrib.fail_ts_vrp_only} otherwise-2-of-3-passing rows "
                f"(vs vrp {contrib.fail_vrp_only}, ivRank "
                f"{contrib.fail_ivRank_only}). Widening the ts_vrp_ratio band "
                f"is the next amendment candidate."
            )

    return BandVerdict(
        hypothesis=hypothesis,
        reasoning=reasoning,
        contribution=contrib,
        candidate=candidate,
    )


# --- IO ----------------------------------------------------------------------


def _matrix_to_jsonable(df: pd.DataFrame) -> list[dict]:
    out: list[dict] = []
    for idx, row in df.iterrows():
        rec: dict = {"index": float(idx) if isinstance(idx, (int, float, np.number)) else str(idx)}
        for col in df.columns:
            v = row[col]
            if isinstance(v, (np.integer, int)):
                rec[str(col)] = int(v)
            elif isinstance(v, (np.floating, float)):
                rec[str(col)] = float(v) if np.isfinite(v) else None
            else:
                rec[str(col)] = v
        out.append(rec)
    return out


def write_json_dump(
    *,
    obat: dict[str, pd.DataFrame],
    pairwise: dict[str, pd.DataFrame],
    verdict: BandVerdict,
    start: dt.date,
    end: dt.date,
    tickers: Sequence[str],
    out_dir: Path = _DIAGNOSTICS_DIR,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    path = out_dir / f"strategy_005_band_sensitivity_{today}.json"
    payload = {
        "schema_version": 1,
        "generated_utc": dt.datetime.now(tz=dt.UTC).isoformat(timespec="seconds"),
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "tickers": list(tickers),
        "grids": {
            "v": list(V_GRID),
            "i_lo": list(I_LO_GRID),
            "i_hi": list(I_HI_GRID),
            "t_lo": list(T_LO_GRID),
            "t_hi": list(T_HI_GRID),
        },
        "card_values": {
            "v": CARD_V,
            "i_lo": CARD_I_LO,
            "i_hi": CARD_I_HI,
            "t_lo": CARD_T_LO,
            "t_hi": CARD_T_HI,
        },
        "dsr_floor": DSR_FLOOR,
        "obat": {k: _matrix_to_jsonable(v) for k, v in obat.items()},
        "pairwise": {k: _matrix_to_jsonable(v) for k, v in pairwise.items()},
        "verdict": {
            "hypothesis": verdict.hypothesis,
            "reasoning": verdict.reasoning,
            "contribution": asdict(verdict.contribution),
            "candidate": (asdict(verdict.candidate) if verdict.candidate else None),
        },
    }
    path.write_text(json.dumps(payload, indent=2))
    return path


def _obat_table_md(name: str, df: pd.DataFrame) -> str:
    lines = [
        f"### OBAT marginal — {name}",
        "",
        "| value | triggers | Δ vs card | is_card |",
        "|------:|---------:|----------:|:-------:|",
    ]
    for _, row in df.iterrows():
        mark = "✓" if bool(row["is_card"]) else " "
        lines.append(
            f"| {row['value']:.3f} | {int(row['triggers']):>5d} | "
            f"{int(row['delta_vs_card']):+6d} | {mark} |"
        )
    return "\n".join(lines)


def _pairwise_table_md(title: str, df: pd.DataFrame, knob_row: str, knob_col: str) -> str:
    cols = list(df.columns)
    header = (
        "| "
        + f"{knob_row} \\ {knob_col}".ljust(20)
        + " | "
        + " | ".join(f"{c:.3f}" for c in cols)
        + " |"
    )
    sep = "|" + ("-" * 22) + "|" + "|".join(["---:"] * len(cols)) + "|"
    lines = [f"### Pairwise heatmap — {title}", "", header, sep]
    for idx, row in df.iterrows():
        cells = " | ".join(f"{int(row[c]):>5d}" for c in cols)
        lines.append(f"| {f'{idx:.3f}'.ljust(20)} | {cells} |")
    return "\n".join(lines)


def render_decision_record(
    *,
    obat: dict[str, pd.DataFrame],
    pairwise: dict[str, pd.DataFrame],
    verdict: BandVerdict,
    start: dt.date,
    end: dt.date,
    tickers: Sequence[str],
    json_path: Path,
) -> str:
    today = dt.date.today().isoformat()
    contrib = verdict.contribution
    body: list[str] = [
        f"# STRATEGY 005 — Joint-Band Sensitivity ({today})",
        "",
        "**Status:** Diagnostic complete · Decision pending",
        "**Depends on:** PR #85 (`6ce8d74`) — LOCK-023 amendment 003 " "(vrp_adj 1.10 → 1.05)",
        f"**Panel window:** {start.isoformat()} → {end.isoformat()}",
        f"**Training universe:** {', '.join(tickers)}",
        "**Methodology:** PR #84 was single-knob (vrp_adj only); this PR is "
        "conjunction-aware (all 3 real bands under the full AND).",
        "",
        "## Filter contribution attribution",
        "",
        "(at current card band values: V=1.05, I in [0.30, 0.80], T in [0.95, 1.10])",
        "",
        "| Tier                              | Count | % of panel |",
        "|-----------------------------------|------:|-----------:|",
        f"| Pass all 3 bands (= live triggers) | {contrib.pass_all_3:>5d} | {100 * contrib.pass_all_3 / max(contrib.total_rows, 1):.2f}% |",
        f"| Pass 2/3, fail vrp_adj only        | {contrib.fail_vrp_only:>5d} | {100 * contrib.fail_vrp_only / max(contrib.total_rows, 1):.2f}% |",
        f"| Pass 2/3, fail ivRank1y only       | {contrib.fail_ivRank_only:>5d} | {100 * contrib.fail_ivRank_only / max(contrib.total_rows, 1):.2f}% |",
        f"| Pass 2/3, fail ts_vrp_ratio only   | {contrib.fail_ts_vrp_only:>5d} | {100 * contrib.fail_ts_vrp_only / max(contrib.total_rows, 1):.2f}% |",
        f"| Pass ≤ 1/3                         | {contrib.fail_two_or_more:>5d} | {100 * contrib.fail_two_or_more / max(contrib.total_rows, 1):.2f}% |",
        f"| **Total panel rows**               | **{contrib.total_rows:>5d}** | 100.00% |",
        "",
        "Per-band kill counts (rows where THIS band's predicate is False, "
        "regardless of others):",
        "",
        "| Band         | Kills | Kill rate |",
        "|--------------|------:|----------:|",
        f"| vrp_adj      | {contrib.vrp_kills:>5d} | {100 * contrib.vrp_kills / max(contrib.total_rows, 1):.2f}% |",
        f"| ivRank1y     | {contrib.ivRank_kills:>5d} | {100 * contrib.ivRank_kills / max(contrib.total_rows, 1):.2f}% |",
        f"| ts_vrp_ratio | {contrib.ts_vrp_kills:>5d} | {100 * contrib.ts_vrp_kills / max(contrib.total_rows, 1):.2f}% |",
        "",
        "## A. OBAT marginal sweeps (hold other 4 bands at card)",
        "",
        _obat_table_md("vrp_adj (V)", obat["v"]),
        "",
        _obat_table_md("ivRank1y_lo (I_lo)", obat["i_lo"]),
        "",
        _obat_table_md("ivRank1y_hi (I_hi)", obat["i_hi"]),
        "",
        _obat_table_md("ts_vrp_ratio_lo (T_lo)", obat["t_lo"]),
        "",
        _obat_table_md("ts_vrp_ratio_hi (T_hi)", obat["t_hi"]),
        "",
        "## B. Pairwise heatmaps (hold 3rd band at card)",
        "",
        _pairwise_table_md(
            "vrp_adj × ivRank1y_lo (T held at card [0.95, 1.10])",
            pairwise["v_x_i_lo"],
            "V",
            "I_lo",
        ),
        "",
        _pairwise_table_md(
            "vrp_adj × ts_vrp_ratio_lo (I held at card [0.30, 0.80])",
            pairwise["v_x_t_lo"],
            "V",
            "T_lo",
        ),
        "",
        _pairwise_table_md(
            "ivRank1y_lo × ts_vrp_ratio_lo (V held at card 1.05)",
            pairwise["i_lo_x_t_lo"],
            "I_lo",
            "T_lo",
        ),
        "",
        "## Verdict",
        "",
        f"**Classification:** `{verdict.hypothesis}`",
        "",
        verdict.reasoning,
    ]

    if verdict.candidate is not None:
        body.extend(
            [
                "",
                "## Candidate band tuple (proposal for follow-up amendment)",
                "",
                "| Band               | Card value | Candidate | Direction |",
                "|--------------------|-----------:|----------:|:---------:|",
                f"| vrp_adj            | {CARD_V:.3f} | {verdict.candidate.v:.3f} | "
                f"{'looser' if verdict.candidate.v < CARD_V else 'same'} |",
                f"| ivRank1y_lo        | {CARD_I_LO:.3f} | {verdict.candidate.i_lo:.3f} | "
                f"{'looser' if verdict.candidate.i_lo < CARD_I_LO else 'same'} |",
                f"| ivRank1y_hi        | {CARD_I_HI:.3f} | {verdict.candidate.i_hi:.3f} | "
                f"{'looser' if verdict.candidate.i_hi > CARD_I_HI else 'same'} |",
                f"| ts_vrp_ratio_lo    | {CARD_T_LO:.3f} | {verdict.candidate.t_lo:.3f} | "
                f"{'looser' if verdict.candidate.t_lo < CARD_T_LO else 'same'} |",
                f"| ts_vrp_ratio_hi    | {CARD_T_HI:.3f} | {verdict.candidate.t_hi:.3f} | "
                f"{'looser' if verdict.candidate.t_hi > CARD_T_HI else 'same'} |",
                f"| **JOINT TOTAL**    | — | **{verdict.candidate.joint_triggers}** triggers | (DSR floor: {DSR_FLOOR}) |",
                "",
                "Selection criteria:",
                f"- **Joint trigger count >= {DSR_FLOOR}** (CPCV k=5 sample-size floor; ~6 positives/fold)",
                "- **Each band's loosening is defensible** vs strategy memo's economic intent",
                "- **Greedy round-robin** loosening (no single band carries the full burden)",
            ]
        )

    body.extend(
        [
            "",
            "## Implications (no action taken in this PR)",
            "",
            "- **If `B1_vrp_dominant`:** Recalibrate vrp_adj further (within the empirical evidence base).",
            "- **If `B2_ivRank_dominant`:** LOCK-023 amendment 004 for the ivRank1y band only.",
            "- **If `B3_ts_vrp_dominant`:** LOCK-023 amendment 004 for the ts_vrp_ratio band only.",
            "- **If `B4_joint_binding`:** LOCK-023 amendment 004 with small loosening across all 3 bands (multi-knob).",
            "- **If `B5_no_safe_calibration`:** Expand training universe (e.g., add sector ETFs) OR pivot strategy.",
            "",
            "**This PR makes no code or charter changes.** It produces evidence; the operator decides the next move.",
            "",
            "## Appendix: raw JSON",
            "",
            f"See `{_safe_relative(json_path)}` for the full sweep matrices + per-tier attribution.",
        ]
    )
    return "\n".join(body) + "\n"


def _safe_relative(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(_REPO_ROOT))
    except ValueError:
        return str(path)


def write_decision_record(
    *,
    obat: dict[str, pd.DataFrame],
    pairwise: dict[str, pd.DataFrame],
    verdict: BandVerdict,
    start: dt.date,
    end: dt.date,
    tickers: Sequence[str],
    json_path: Path,
    out_dir: Path = _DECISIONS_DIR,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    path = out_dir / f"STRATEGY_005_BAND_SENSITIVITY_{today}.md"
    path.write_text(
        render_decision_record(
            obat=obat,
            pairwise=pairwise,
            verdict=verdict,
            start=start,
            end=end,
            tickers=tickers,
            json_path=json_path,
        )
    )
    return path


def print_summary(verdict: BandVerdict) -> None:
    print()
    print("=" * 64)
    print(f"joint-band sensitivity — verdict: {verdict.hypothesis}")
    print("=" * 64)
    c = verdict.contribution
    print(f"Total panel rows         : {c.total_rows}")
    print(f"Pass all 3 (live trigs)  : {c.pass_all_3}")
    print(f"Pass 2/3, fail vrp_adj   : {c.fail_vrp_only}")
    print(f"Pass 2/3, fail ivRank1y  : {c.fail_ivRank_only}")
    print(f"Pass 2/3, fail ts_vrp    : {c.fail_ts_vrp_only}")
    print(f"Pass <= 1/3              : {c.fail_two_or_more}")
    print()
    print("Per-band kill counts:")
    print(f"  vrp_adj      : {c.vrp_kills}")
    print(f"  ivRank1y     : {c.ivRank_kills}")
    print(f"  ts_vrp_ratio : {c.ts_vrp_kills}")
    print()
    if verdict.candidate is not None:
        cd = verdict.candidate
        print(
            f"Candidate band tuple:\n"
            f"  V    = {cd.v}\n"
            f"  I in [{cd.i_lo}, {cd.i_hi}]\n"
            f"  T in [{cd.t_lo}, {cd.t_hi}]\n"
            f"  → joint triggers = {cd.joint_triggers} (DSR floor: {DSR_FLOOR})"
        )
    print()
    print(f"Reasoning: {verdict.reasoning}")


# --- CLI ---------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    ap = argparse.ArgumentParser(
        description="Strategy 005 joint-band sensitivity sweep.",
    )
    ap.add_argument(
        "--start",
        type=lambda s: dt.date.fromisoformat(s),
        default=DEFAULT_START,
    )
    ap.add_argument(
        "--end",
        type=lambda s: dt.date.fromisoformat(s),
        default=dt.date.today(),
    )
    ap.add_argument("--tickers", nargs="+", default=list(TRAINING_UNIVERSE_3))
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache/orats"),
    )
    ap.add_argument(
        "--decisions-dir",
        type=Path,
        default=_DECISIONS_DIR,
    )
    ap.add_argument(
        "--diagnostics-dir",
        type=Path,
        default=_DIAGNOSTICS_DIR,
    )
    args = ap.parse_args(argv)

    LOGGER.info(
        "band sensitivity sweep: tickers=%s window=%s → %s",
        args.tickers,
        args.start,
        args.end,
    )
    panel = build_live_feature_panel(
        tickers=tuple(args.tickers),
        start=args.start,
        end=args.end,
        cache_dir=args.cache_dir,
    )
    LOGGER.info("panel rows (post-NaN-drop): %d", len(panel))

    obat = {
        "v": compute_obat_marginal(panel, "v", V_GRID),
        "i_lo": compute_obat_marginal(panel, "i_lo", I_LO_GRID),
        "i_hi": compute_obat_marginal(panel, "i_hi", I_HI_GRID),
        "t_lo": compute_obat_marginal(panel, "t_lo", T_LO_GRID),
        "t_hi": compute_obat_marginal(panel, "t_hi", T_HI_GRID),
    }
    pairwise = {
        "v_x_i_lo": compute_pairwise_heatmap(panel, "v", V_GRID, "i_lo", I_LO_GRID),
        "v_x_t_lo": compute_pairwise_heatmap(panel, "v", V_GRID, "t_lo", T_LO_GRID),
        "i_lo_x_t_lo": compute_pairwise_heatmap(panel, "i_lo", I_LO_GRID, "t_lo", T_LO_GRID),
    }
    verdict = classify_band_verdict(panel)

    json_path = write_json_dump(
        obat=obat,
        pairwise=pairwise,
        verdict=verdict,
        start=args.start,
        end=args.end,
        tickers=args.tickers,
        out_dir=args.diagnostics_dir,
    )
    record_path = write_decision_record(
        obat=obat,
        pairwise=pairwise,
        verdict=verdict,
        start=args.start,
        end=args.end,
        tickers=args.tickers,
        json_path=json_path,
        out_dir=args.decisions_dir,
    )

    print_summary(verdict)
    print(
        json.dumps(
            {
                "verdict": verdict.hypothesis,
                "record": str(record_path),
                "json": str(json_path),
                "pass_all_3": verdict.contribution.pass_all_3,
                "candidate_joint": (
                    verdict.candidate.joint_triggers if verdict.candidate else None
                ),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
