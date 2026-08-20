"""B5 Stage 1: binomial-null versioning + the population-labeled disclosure.

ONE module owns the null bookkeeping surface (the B1 lesson — two report
surfaces rendering independently is how contradictions ship): the config
loader, the tape-drift table computation, and the disclosure renderer that
BOTH the memo composer and the legacy edge report import.

ZERO GATE CHANGE. The gate's binomial null stays the runner's injectable
default (0.5, version "v0-half"); this module records what was used and
prints what it means. The ratified B5 sentence ("the LOCK-027 drift-aware
null wired into grid selection") is NOT satisfied by this stage — Stage 2
(decision packet ND-6..ND-12) is the wiring; the disclosure says so in
every rendering (packet §2.1, the ND-1 interim framing).

Population honesty rails baked in (attack-panel conditions, packet §4 C1
row): the tape table prints ALL holds in the fixed config set (none
chosen); the return convention is pinned and printed; the universe is
labeled as the population it actually is, with a recomputable sha256
descriptor; and NO comparator p-value against the strategy's wins is ever
computed here — that number spans [0, 1] as a function of operator-owned
choices.

NAMED CONTENT DELTAS pending a one-line operator ruling (fix-round record,
2026-08-20): relative to packet §2.1 deliverable 3, the rendered disclosure
(1) keys content (b)/(c) to the campaign's own MEASURED win rates and omits
the packet's frozen-UNMANAGED-artifact exhibit numbers (EDGE-15
-$47..-$51/lot at binom_p 2.2e-24..5.7e-55; EDGE-13 wr 0.26-0.35,
binom_p~=1.0), and (2) prints content (a)'s "0.52-0.56 drift tape" band as
"a drifting tape" without the band. Both narrowings share one rationale:
those numbers describe the frozen unmanaged artifacts / the LOCK-027-era
tape, not the managed campaign the memo covers — stamping them into every
future managed memo would itself be an I4 population hazard. The operator
either sanctions the narrowings or directs the numbers added with their
true population labels.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

__all__ = [
    "DriftNullConfigError",
    "NULL_VERSION_V0",
    "NULL_VERSION_V0_FIXED",
    "binom_null_disclosure_lines",
    "disclosure_for_campaign",
    "load_drift_null_config",
    "tape_drift_table",
]

# The version tag for "the fixed 0.5 null on both legs" — the state every
# pre-Stage-1 artifact is in (absent block ≡ this version). The tag CERTIFIES
# the value: a "v0-half" record whose p0 fields are not exactly 0.5 is
# internally inconsistent and the replication seam fails it closed.
NULL_VERSION_V0 = "v0-half"

# A fixed symmetric scalar null whose value is NOT 0.5 — produced only when a
# runner is constructed with an injected ``drift_null`` (test seams,
# operator-directed reruns). The value rides p0_discovery/p0_oos; the tag can
# therefore never contradict the value fields.
NULL_VERSION_V0_FIXED = "v0-fixed"

_RETURN_CONVENTION = "close_to_close_strict"


class DriftNullConfigError(ValueError):
    """Missing / malformed config/drift_null.yaml — always a loud failure."""


def _repo_config_path() -> Path:
    # src/optionsr/agents/research/binom_null.py -> repo root is parents[4]
    return Path(__file__).resolve().parents[4] / "config" / "drift_null.yaml"


def load_drift_null_config(config_path: Path | None = None) -> dict[str, Any]:
    """The ND-3/ND-4 disclosure parameters, fail-loud (no fallback values)."""
    import yaml

    path = config_path or _repo_config_path()
    if not path.is_file():
        raise DriftNullConfigError(f"drift-null config missing: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("disclosure"), dict):
        raise DriftNullConfigError(f"drift-null config malformed (no disclosure mapping): {path}")
    disclosure = raw["disclosure"]
    holds = disclosure.get("holds_trading_days")
    convention = disclosure.get("return_convention")
    if not isinstance(holds, list) or not holds or not all(isinstance(h, int) for h in holds):
        raise DriftNullConfigError(f"holds_trading_days malformed in {path}")
    if convention != _RETURN_CONVENTION:
        raise DriftNullConfigError(
            f"return_convention {convention!r} is not the pinned "
            f"{_RETURN_CONVENTION!r} ({path}); the convention is operator-set "
            "config — this loader refuses an unpinned value rather than "
            "printing a number whose population is ambiguous"
        )
    return raw


def tape_drift_table(
    *,
    universe: Sequence[str],
    windows: Mapping[str, tuple[Any, Any]],
    bars_loader: Callable[..., Any],
    holds: Sequence[int],
) -> dict[str, Any]:
    """The pooled unconditional tape P(fwd > 0) table, population-labeled.

    Population: (ticker, day) pairs whose BOTH endpoints (day and day+hold
    trading days) fall inside the loaded window's bar frame — no forward
    return reaches beyond the window. Convention: STRICT close-to-close
    (ties are non-wins). Load bookkeeping is PER LEG — a ticker can load
    for one leg and fail for the other (a delisting between windows), and
    the leg where it loaded counts it while the leg where it failed names
    it (``tickers_unloaded[leg][ticker] -> cause``) — so no leg's stated
    population ever contradicts its true one. An empty (ticker, day)
    population records p0 = None, never 0.0: under the strict convention
    0.0 is a legitimate MEASURED value (an all-ties tape), so a sentinel
    would be indistinguishable from a measurement. Pair counts are
    recorded PER HOLD (self-describing; no field a consumer could
    attribute to the wrong column). REPORT-ONLY: nothing here feeds any
    gate statistic.
    """
    sorted_universe = sorted(str(t) for t in universe)
    tape_p0: dict[str, dict[str, float | None]] = {}
    n_population: dict[str, dict[str, int]] = {}
    n_tickers_loaded: dict[str, int] = {}
    tickers_unloaded: dict[str, dict[str, str]] = {}
    for leg, (start, end) in windows.items():
        wins: dict[int, int] = dict.fromkeys(holds, 0)
        totals: dict[int, int] = dict.fromkeys(holds, 0)
        unloaded: dict[str, str] = {}
        for ticker in sorted_universe:
            try:
                frame = bars_loader(ticker, start, end)
            except Exception as exc:  # report-only pass: the CAUSE is recorded, never masked
                unloaded[ticker] = type(exc).__name__
                continue
            if frame is None or len(frame) == 0:
                unloaded[ticker] = "empty_frame"
                continue
            closes = [float(c) for c in frame["close"].tolist()]
            for hold in holds:
                n_pairs = max(0, len(closes) - int(hold))
                totals[hold] += n_pairs
                wins[hold] += sum(1 for i in range(n_pairs) if closes[i + int(hold)] > closes[i])
        tape_p0[leg] = {str(h): (wins[h] / totals[h]) if totals[h] else None for h in holds}
        n_population[leg] = {str(h): totals[h] for h in holds}
        n_tickers_loaded[leg] = len(sorted_universe) - len(unloaded)
        tickers_unloaded[leg] = dict(sorted(unloaded.items()))
    return {
        "tape_p0": tape_p0,
        "n_population": n_population,
        "universe_sha256": hashlib.sha256(",".join(sorted_universe).encode("utf-8")).hexdigest(),
        "n_tickers_requested": len(sorted_universe),
        "n_tickers_loaded": n_tickers_loaded,
        "tickers_unloaded": tickers_unloaded,
        "windows": {leg: [_iso(start), _iso(end)] for leg, (start, end) in windows.items()},
        "holds_trading_days": [int(h) for h in holds],
        "return_convention": _RETURN_CONVENTION,
        "source": "daily bars via the campaign runner's bars seam",
    }


def _iso(day: Any) -> str:
    return day.isoformat() if hasattr(day, "isoformat") else str(day)


def disclosure_for_campaign(campaign: Any) -> list[str]:
    """The ONE campaign-level entry point both report surfaces call (memo
    composer §4 AND the legacy edge report — the B1 lesson: two surfaces,
    one source). Renders only when the campaign PRICED its management AND
    carries the null block (the packet scopes the disclosure to managed
    verdict memos); everything else splices ``[]`` byte-identically."""
    managed_memo = getattr(campaign, "managed_memo", None)
    block = getattr(campaign, "binom_null", None)
    if managed_memo is None or block is None:
        return []
    return binom_null_disclosure_lines(
        block,
        discovery_win_rate=_win_rate(getattr(campaign, "net_pnls", None)),
        oos_win_rate=_win_rate(getattr(campaign, "oos_net_stopfill", None)),
    )


def _win_rate(series: Sequence[float] | None) -> float | None:
    if not series:
        return None
    return sum(1 for x in series if x > 0) / len(series)


def binom_null_disclosure_lines(
    block: Mapping[str, Any] | None,
    *,
    discovery_win_rate: float | None,
    oos_win_rate: float | None,
) -> list[str]:
    """The shared disclosure rendering (memo composer AND legacy report).

    Renders packet §2.1 deliverable 3 content (a)-(e), keyed to MEASURED
    win rates (never an LLM-assigned per-structure label — ND-3(iv)), with
    the population-labeled tape table and the explicit no-comparator
    statement. ``[]`` when no block rides the campaign (pre-Stage-1
    results stay byte-identical).
    """
    if not block:
        return []
    version = block.get("null_version", NULL_VERSION_V0)
    p0_d = block.get("p0_discovery")
    p0_o = block.get("p0_oos")
    is_half = p0_d == 0.5 and p0_o == 0.5
    wr_d = "n/a" if discovery_win_rate is None else f"{discovery_win_rate:.4f}"
    wr_o = "n/a" if oos_win_rate is None else f"{oos_win_rate:.4f}"
    # The prose states the null the campaign ACTUALLY used — never a
    # hardcoded 0.5 beside interpolated non-0.5 values (I4), and the
    # 0.5-specific class statements never ride a non-0.5 null.
    null_desc = f"a fixed {p0_d} null" if p0_d == p0_o else "fixed per-leg nulls"
    head = (
        f"> **BINOMIAL-NULL DISCLOSURE ({version}; B5 Stage 1 — the ratified "
        "B5 sentence, the LOCK-027 drift-aware null wired into grid "
        "selection, is NOT yet satisfied):** every binomial statistic in "
        f"this campaign is read against {null_desc} "
        f"(p0_discovery={p0_d}, p0_oos={p0_o}) — a FIXED null, the shape "
        "LOCK-027 names anti-conservative on a drifting tape. This "
        f"campaign's measured gate-series win rates: discovery {wr_d}, OOS {wr_o}. "
    )
    if is_half:
        head += (
            "For premium-class structures (win rates structurally above 0.5) a "
            "crit_binom pass is NOT evidence of edge; for low-win-rate "
            "debit-class structures a crit_binom FAIL is structural, not "
            "evidence against edge — the information is in the mean/Sharpe/DSR "
            "legs. "
        )
    else:
        head += (
            f"This campaign's binomials were computed against an INJECTED "
            f"fixed null ({version}), NOT the 0.5 default — the "
            "premium/debit class statements written for the 0.5 null do not "
            "apply as written. "
        )
    head += (
        "BH cell selection under a fixed null is drift-blind: the "
        "selected-cell identity on premium-class families may be "
        "unreliable. No comparator p-value against the strategy's wins is "
        "printed here — that number is a function of operator-owned "
        "hold/universe/direction choices (decision packet ND-3)."
    )
    lines = ["", head]
    drift = block.get("reported_drift")
    if not drift:
        lines.append(
            "> Population-labeled tape drift: no tape drift table was "
            "computed for this campaign (the bars pass runs on managed "
            "campaigns only)."
        )
        return lines
    holds = drift.get("holds_trading_days") or []
    n_requested = drift.get("n_tickers_requested")
    lines.append(
        f"> Population-labeled tape drift (report-only; {drift.get('return_convention')}; "
        f"the campaign's coverage universe of {n_requested} tickers, sha256 "
        f"`{str(drift.get('universe_sha256'))[:12]}…`; per-leg loaded counts and "
        "per-hold (ticker, day) pair counts printed beside each value):"
    )
    for leg in ("discovery", "oos"):
        leg_p0 = (drift.get("tape_p0") or {}).get(leg)
        if leg_p0 is None:
            continue
        window = (drift.get("windows") or {}).get(leg, ["?", "?"])
        n_loaded = (drift.get("n_tickers_loaded") or {}).get(leg, "?")
        n_pop = (drift.get("n_population") or {}).get(leg) or {}
        cells = []
        for h in holds:
            value = leg_p0.get(str(h))
            rendered = "n/a" if value is None else f"{value:.4f}"
            cells.append(f"h={h}: {rendered} (n={n_pop.get(str(h), '?')})")
        lines.append(
            f"> — {leg} window {window[0]}..{window[1]} "
            f"({n_loaded} of {n_requested} tickers loaded): " + " · ".join(cells)
        )
        unloaded = (drift.get("tickers_unloaded") or {}).get(leg) or {}
        if unloaded:
            named = [f"{t} ({cause})" for t, cause in list(unloaded.items())[:8]]
            overflow = len(unloaded) - 8
            lines.append(
                f">   unloaded ({leg}): "
                + ", ".join(named)
                + (f" [+{overflow} more]" if overflow > 0 else "")
            )
        if holds and all(leg_p0.get(str(h)) is None for h in holds):
            lines.append(
                f">   DEGENERATE ({leg}): zero (ticker, day) pairs at every hold — "
                "tape p0 NOT measured (missing data, not an all-ties tape)."
            )
    return lines
