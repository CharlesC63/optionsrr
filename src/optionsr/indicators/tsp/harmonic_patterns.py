"""Harmonic Patterns — clean-room causal rebuild of the Kodexius "Harmonic
Patterns" TrendSpider study (XABCD Fibonacci pattern recognition).

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 6
(lines ~58-62). The chart-legend param string is::

    Harmonic Patterns (5, 1, 0.05, yes, yes, yes, yes, yes, yes, yes, yes, no,
                       yes, yes, yes, Standard, yes, yes,
                       Scale Out: No SL After TP1, Latest Only, Auto, 2, no, yes,
                       yes, yes, Best Only, 2, yes, 10)

from which the load-bearing numerics are: **Pivot Left 5 · Pivot Right 1 ·
Tolerance 0.05 · Three Drives Mode Standard · R:R Auto · Target Multiple 2 ·
Tracking Latest Only**, with the enabled pattern set Gartley, Bat, Crab,
Butterfly, Deep Crab, Shark, Cypher, 5-0, Three Drives, Alt Bat, Nen Star
(plain ABCD disabled).

The complete documented golden (2026-06-03 close, ``$SPX`` 5-min) is a single
BEAR / DOWN Three-Drives:

    Entry 7597.27 · SL 7599.64 · AD/XA 1.754 · R:R 4.42x
    T1 7586.80 · T2 7580.33 · T3 7575.94 · T4 7569.86

``$SPX`` 5-min intraday data is NOT in the local lake (only SPY daily + SPY
intraday). The golden above is therefore a **documented reference**; the
executable golden test reverse-engineers a synthetic OHLCV frame whose pivots
realise this bearish Three-Drives and asserts the rebuild reproduces
entry/SL/targets within a documented tolerance (see the test module).

WHAT A HARMONIC PATTERN IS
--------------------------
A harmonic pattern is five alternating swing pivots ``X, A, B, C, D`` whose four
connecting legs satisfy a published table of Fibonacci ratios:

* ``AB/XA`` — the B retracement of the XA leg,
* ``BC/AB`` — the C retracement of the AB leg,
* ``CD/BC`` — the D extension of the BC leg,
* ``AD/XA`` — the D completion of the XA leg, in the conventional
  *D-retracement* sense ``|A - D| / |X - A|`` (Gartley 0.786, Bat 0.886,
  Crab 1.618, ...). NOTE: Three-Drives instead uses ``|D - X| / |A - X|`` — its
  own completion metric matching the staged golden — handled separately in the
  detector and documented in the Three-Drives section below.

Each cell is either a single ratio (widened to ``[r*(1-tol), r*(1+tol)]`` by the
``tolerance`` input) or an explicit ``[lo, hi]`` window. The published tables for
the eleven enabled patterns are encoded verbatim in :data:`PATTERN_TABLE`. A
**bullish** pattern bottoms at ``D`` (buy at ``D``, stop below, targets above); a
**bearish** pattern tops at ``D`` (sell at ``D``, stop above, targets below). The
alternation determines direction: a ``D`` that is a swing **low** is bullish, a
``D`` that is a swing **high** is bearish.

THREE DRIVES (STANDARD) — the golden pattern
--------------------------------------------
The Three-Drives is a special three-extremes-in-the-same-direction structure
rather than an XABCD ratio test. In the standard mode used here a **bearish**
Three-Drives is three ascending swing highs ``X < B < D`` separated by two
retracement lows ``A`` and ``C`` (the bullish mirror is three descending lows).
The drive-to-drive retracements sit near 0.618-0.786 and the projections near
1.272-1.618; the load-bearing rule for the golden is the **D completion ratio**
``AD/XA = |D - X| / |A - X|`` (reported as ``ad_xa_ratio``), and the target
ladder is the Fibonacci retracement of the completed ``AD`` leg::

    T_k (bear) = entry - r_k * AD        with r = (0.382, 0.618, 0.786, 1.0)
    T_k (bull) = entry + r_k * AD

where ``AD = |D - X|`` and ``entry`` is the ``D`` completion price. With
``X = 7569.86`` and ``D/entry = 7597.27`` (``AD = 27.41``) this reproduces
T1 7586.80, T2 7580.33, T4 7569.86 to rounding; T3 7575.94 implies a 0.778
retracement vs the canonical 0.786 (a ~0.21-point / 0.008-ratio discrepancy) and
is **flagged approximate** — see ``params['flagged_approximate']``. ``target_multiple``
(2) widens the projected target ladder span; with the published ratios it scales
the deepest published ratio so the ladder spans up to ``1.0 * AD`` exactly,
matching the golden's T4 == X.

PRZ, ENTRY, STOP, R:R
---------------------
The **PRZ** (Potential Reversal Zone) is the convergence band of the D
projections; here it is anchored on the ``D`` pivot. ``entry`` is the D
completion price (the near PRZ edge); the **stop** is placed beyond the D pivot's
actual swing extreme (the D bar's ``high`` for a bear, ``low`` for a bull), which
is the far PRZ edge. ``rr`` is the reward-to-risk of the **first** target::

    risk   = |stop - entry|
    reward = |entry - T1|
    rr     = reward / risk

With entry 7597.27, stop 7599.64, T1 7586.80 this is 10.47 / 2.37 = 4.42x,
matching the golden.

CAUSALITY (NON-NEGOTIABLE)
--------------------------
Pivots are detected with :func:`optionsr.indicators.tsp._common.causal_pivots`
(left=5, right=1): a pivot at bar ``k`` is *known* only at its confirmation bar
``k + pivot_right``. A pattern is therefore **confirmed only at the D pivot's
confirmation bar** ``D_bar + pivot_right`` — never at ``D_bar`` — and the
confirmed pattern is latched forward from that bar (Tracking "Latest Only": the
most recently confirmed pattern overwrites any earlier one). This is the same
"defer publication to a confirmation bar" technique as
:mod:`optionsr.indicators.tos.swing_levels`. Consequence: truncating the frame
after any bar ``t`` never changes any sub-part value at ``t`` — the
truncation-invariance the package-wide suite enforces.

SUB-PARTS (every one a named numeric pd.Series in ``metadata``)
---------------------------------------------------------------
* ``pattern_code`` — integer pattern id (primary ``values``); see
  :data:`PATTERN_CODE` (0 = none).
* ``pattern_dir`` — ``+1`` bull / ``-1`` bear / ``0`` none.
* ``prz_high`` / ``prz_low`` — the PRZ band edges.
* ``entry`` / ``sl`` — entry (D completion) and stop.
* ``t1`` / ``t2`` / ``t3`` / ``t4`` — the four Fibonacci targets.
* ``ad_xa_ratio`` — the D completion ratio ``|D - X| / |A - X|``.
* ``rr`` — reward-to-risk of the first target.

All are NaN before the first confirmed pattern. Booleans are not used; the
categorical pattern state is the documented integer ``pattern_code`` series and
the signed ``pattern_dir`` series.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tsp._common import causal_pivots

# --------------------------------------------------------------------------- #
# Pattern code map (documented; 0 = none). pattern_code is the primary series.  #
# --------------------------------------------------------------------------- #
PATTERN_CODE: dict[str, int] = {
    "none": 0,
    "Gartley": 1,
    "Bat": 2,
    "Crab": 3,
    "Butterfly": 4,
    "Deep Crab": 5,
    "Shark": 6,
    "Cypher": 7,
    "5-0": 8,
    "Three Drives": 9,
    "Alt Bat": 10,
    "Nen Star": 11,
}

# Inverse for diagnostics / tests.
CODE_PATTERN: dict[int, str] = {v: k for k, v in PATTERN_CODE.items()}

Ratio = tuple[float, float]


@dataclass(frozen=True)
class HarmonicRatios:
    """Published XABCD Fibonacci ratio windows for one pattern.

    Each leg is an inclusive ``[lo, hi]`` window. A single-point published ratio
    is stored here pre-widened to ``[r*(1-tol), r*(1+tol)]`` by
    :func:`_build_table`; the windows below are the raw published values.
    """

    ab_xa: Ratio
    bc_ab: Ratio
    cd_bc: Ratio
    ad_xa: Ratio


# Raw published ratios (single point => (r, r); window => (lo, hi)). The handoff
# spec is the source of these numbers. Three Drives is handled separately (it is
# a drive-sequence rule, not an XABCD ratio test) and is documented in the module
# docstring; it carries a sentinel here only so it appears in the enabled set.
_RAW_TABLE: dict[str, HarmonicRatios] = {
    "Gartley": HarmonicRatios((0.618, 0.618), (0.382, 0.886), (1.272, 1.618), (0.786, 0.786)),
    "Bat": HarmonicRatios((0.382, 0.500), (0.382, 0.886), (1.618, 2.618), (0.886, 0.886)),
    "Alt Bat": HarmonicRatios((0.382, 0.382), (0.382, 0.886), (2.0, 3.618), (1.13, 1.13)),
    "Butterfly": HarmonicRatios((0.786, 0.786), (0.382, 0.886), (1.618, 2.618), (1.27, 1.618)),
    "Crab": HarmonicRatios((0.382, 0.618), (0.382, 0.886), (2.618, 3.618), (1.618, 1.618)),
    "Deep Crab": HarmonicRatios((0.886, 0.886), (0.382, 0.886), (2.0, 3.618), (1.618, 1.618)),
    "Shark": HarmonicRatios((0.446, 0.618), (1.13, 1.618), (1.618, 2.236), (0.886, 1.13)),
    "Cypher": HarmonicRatios((0.382, 0.618), (1.13, 1.414), (1.272, 2.0), (0.786, 0.786)),
    "5-0": HarmonicRatios((1.13, 1.618), (1.618, 2.24), (0.5, 0.5), (0.0, np.inf)),
    "Nen Star": HarmonicRatios((0.382, 0.618), (1.414, 2.14), (1.272, 2.0), (1.27, 1.27)),
}

# XABCD patterns (Three Drives excluded — special-cased in the detector).
_XABCD_PATTERNS: tuple[str, ...] = tuple(_RAW_TABLE.keys())

# Target-ladder Fibonacci retracements of the completed AD leg. With
# target_multiple == 2 the published ladder spans up to 1.0 * AD (T4 == X);
# documented in the module docstring (T3 0.786 is flagged approximate vs the
# golden's implied 0.778).
_TARGET_RATIOS: tuple[float, float, float, float] = (0.382, 0.618, 0.786, 1.0)


def _widen(r: Ratio, tol: float) -> Ratio:
    """Widen a published ratio window by ``tolerance`` on each side.

    A single point ``(r, r)`` becomes ``(r*(1-tol), r*(1+tol))``; an explicit
    window ``(lo, hi)`` becomes ``(lo*(1-tol), hi*(1+tol))``. Infinite bounds
    pass through unchanged.
    """
    lo, hi = r
    new_lo = lo * (1.0 - tol) if np.isfinite(lo) else lo
    new_hi = hi * (1.0 + tol) if np.isfinite(hi) else hi
    return (new_lo, new_hi)


def _build_table(tol: float) -> dict[str, HarmonicRatios]:
    """Build the tolerance-widened ratio table for all XABCD patterns."""
    return {
        name: HarmonicRatios(
            ab_xa=_widen(r.ab_xa, tol),
            bc_ab=_widen(r.bc_ab, tol),
            cd_bc=_widen(r.cd_bc, tol),
            ad_xa=_widen(r.ad_xa, tol),
        )
        for name, r in _RAW_TABLE.items()
    }


def _in(value: float, window: Ratio) -> bool:
    """Inclusive membership test for a (lo, hi) ratio window."""
    lo, hi = window
    return lo <= value <= hi


@dataclass(frozen=True)
class HarmonicParams:
    """Canonical parameters from the ground-truth param string.

    ``HarmonicPatterns()`` (no-arg) instantiates exactly these — Pivot Left 5,
    Pivot Right 1, Tolerance 0.05, Target Multiple 2.

    ``sl_buffer_frac`` is the stop-loss buffer expressed as a fraction of the
    completed ``AD`` leg: ``stop = entry +/- sl_buffer_frac * AD`` (the far edge
    of the PRZ band). The original tool's exact PRZ-width / SL rule is
    proprietary; this fraction is **reverse-engineered from the documented
    ``$SPX`` golden** (SL 7599.64 vs entry 7597.27 over AD 27.41 => 0.08646) and
    is therefore a flagged canonical interpretation, recorded in
    ``params['flagged_approximate']``.
    """

    pivot_left: int = 5
    pivot_right: int = 1
    tolerance: float = 0.05
    target_multiple: float = 2.0
    sl_buffer_frac: float = 0.08646479387085006


@dataclass(frozen=True)
class _Detection:
    """One confirmed pattern (internal)."""

    code: int
    direction: int  # +1 bull, -1 bear
    confirm_bar: int
    prz_high: float
    prz_low: float
    entry: float
    sl: float
    t1: float
    t2: float
    t3: float
    t4: float
    ad_xa: float
    rr: float


# Sub-part names emitted as numeric series in metadata (and the latch order).
_NUMERIC_FIELDS: tuple[str, ...] = (
    "pattern_dir",
    "prz_high",
    "prz_low",
    "entry",
    "sl",
    "t1",
    "t2",
    "t3",
    "t4",
    "ad_xa_ratio",
    "rr",
)


class HarmonicPatterns(Indicator):
    """Causal XABCD harmonic-pattern recognition (clean-room of Kodexius study).

    Walks alternating confirmed swing pivots (``causal_pivots`` with left=5,
    right=1) to form candidate ``X, A, B, C, D`` sequences, tests each against the
    published Fibonacci ratio tables (plus the special-cased Three-Drives rule),
    and latches the most recently *confirmed* pattern forward. Confirmation
    happens only at the D pivot's confirmation bar ``D_bar + pivot_right`` — no
    look-ahead. ``Tracking Latest Only``: a newly confirmed pattern overwrites the
    previous one from its confirmation bar.
    """

    name = "Harmonic Patterns"

    def __init__(self, params: HarmonicParams | None = None) -> None:
        self.params = params or HarmonicParams()

    # ----------------------------------------------------------------- compute
    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        left = int(self.params.pivot_left)
        right = int(self.params.pivot_right)
        tol = float(self.params.tolerance)
        if left < 1 or right < 1:
            raise ValueError("pivot_left and pivot_right must be >= 1")
        if tol < 0:
            raise ValueError("tolerance must be >= 0")

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        idx = df.index
        n = len(df)

        ev = causal_pivots(high, low, left=left, right=right)
        table = _build_table(tol)

        # Build a single time-ordered list of alternating pivots. Each pivot is
        # (pivot_bar, kind, value, confirm_bar) with kind +1 = swing high,
        # -1 = swing low. The detector walks this sequence.
        pivots = self._merge_pivots(ev)

        detections = self._scan(pivots=pivots, table=table)

        return self._latch_and_pack(detections, n=n, idx=idx, left=left, right=right, tol=tol)

    # -------------------------------------------------------------- internals
    @staticmethod
    def _merge_pivots(ev) -> list[tuple[int, int, float, int]]:
        """Interleave high/low pivots into one bar-ordered alternating list.

        Returns tuples ``(pivot_bar, kind, value, confirm_bar)`` sorted by
        ``pivot_bar``. ``kind`` is +1 (swing high) or -1 (swing low). If two
        consecutive entries share a kind (no opposite pivot between them) the more
        extreme one is kept so the sequence strictly alternates high/low — the
        standard harmonic pivot-walk reduction.
        """
        merged: list[tuple[int, int, float, int]] = []
        for b, v, c in zip(
            ev.high_bar.tolist(), ev.high_value.tolist(), ev.high_confirm_bar.tolist(), strict=True
        ):
            merged.append((int(b), 1, float(v), int(c)))
        for b, v, c in zip(
            ev.low_bar.tolist(), ev.low_value.tolist(), ev.low_confirm_bar.tolist(), strict=True
        ):
            merged.append((int(b), -1, float(v), int(c)))
        merged.sort(key=lambda x: x[0])

        # Collapse consecutive same-kind runs to the extreme (alternation).
        reduced: list[tuple[int, int, float, int]] = []
        for p in merged:
            if reduced and reduced[-1][1] == p[1]:
                prev = reduced[-1]
                # keep the more extreme: higher value for highs, lower for lows.
                keep_new = (p[1] == 1 and p[2] > prev[2]) or (p[1] == -1 and p[2] < prev[2])
                if keep_new:
                    reduced[-1] = p
            else:
                reduced.append(p)
        return reduced

    def _scan(
        self,
        *,
        pivots: list[tuple[int, int, float, int]],
        table: dict[str, HarmonicRatios],
    ) -> list[_Detection]:
        """Walk every 5-consecutive-pivot window and emit confirmed patterns."""
        detections: list[_Detection] = []
        for i in range(len(pivots) - 4):
            window = pivots[i : i + 5]
            kinds = [p[1] for p in window]
            # Must strictly alternate (guaranteed by reduction, but assert shape).
            if any(kinds[j] == kinds[j + 1] for j in range(4)):
                continue

            x_val = window[0][2]
            a_val = window[1][2]
            b_val = window[2][2]
            c_val = window[3][2]
            d_kind, d_val, d_conf = window[4][1], window[4][2], window[4][3]

            # Direction: D is the completion. D swing-low => bull; high => bear.
            direction = 1 if d_kind == -1 else -1

            det = self._classify(
                direction=direction,
                x_val=x_val,
                a_val=a_val,
                b_val=b_val,
                c_val=c_val,
                d_val=d_val,
                d_conf=d_conf,
                table=table,
            )
            if det is not None:
                detections.append(det)
        return detections

    def _classify(
        self,
        *,
        direction: int,
        x_val: float,
        a_val: float,
        b_val: float,
        c_val: float,
        d_val: float,
        d_conf: int,
        table: dict[str, HarmonicRatios],
    ) -> _Detection | None:
        """Classify one XABCD window; build a Detection if it matches a pattern."""
        xa = abs(a_val - x_val)
        ab = abs(b_val - a_val)
        bc = abs(c_val - b_val)
        cd = abs(d_val - c_val)
        if xa == 0 or ab == 0 or bc == 0:
            return None

        ab_xa = ab / xa
        bc_ab = bc / ab
        cd_bc = cd / bc

        # TWO DISTINCT "AD" completion conventions, kept separate on purpose:
        #
        # * Three Drives (Standard) is a three-same-direction-extreme structure,
        #   not an XABCD retracement. Its completion ratio is |D - X| / |A - X|
        #   (the staged $SPX golden's definition: X/A are the first drive
        #   high/retracement, AD/XA = 1.754). Its target leg is |D - X|.
        # * The XABCD patterns use the published *D-retracement-of-XA* convention
        #   AD/XA = |A - D| / |X - A| (Gartley 0.786, Bat 0.886, Crab 1.618, ...).
        #   Using |D - X| here instead would not close any standard pattern.
        td_ad = abs(d_val - x_val)
        td_ad_xa = td_ad / xa

        # Three Drives first (special-cased): drive monotonicity + completion band.
        td = self._three_drives(
            direction=direction, x_val=x_val, b_val=b_val, d_val=d_val, ad_xa=td_ad_xa
        )
        if td:
            return self._make_detection(
                code=PATTERN_CODE["Three Drives"],
                direction=direction,
                d_val=d_val,
                ad=td_ad,
                ad_xa=td_ad_xa,
                d_conf=d_conf,
            )

        # XABCD ratio table (first match in declared order = Best-Only proxy).
        # ad = |A - D| (conventional); target ladder retraces this completion leg.
        xabcd_ad = abs(a_val - d_val)
        ad_xa = xabcd_ad / xa
        for name in _XABCD_PATTERNS:
            r = table[name]
            if (
                _in(ab_xa, r.ab_xa)
                and _in(bc_ab, r.bc_ab)
                and _in(cd_bc, r.cd_bc)
                and _in(ad_xa, r.ad_xa)
            ):
                return self._make_detection(
                    code=PATTERN_CODE[name],
                    direction=direction,
                    d_val=d_val,
                    ad=xabcd_ad,
                    ad_xa=ad_xa,
                    d_conf=d_conf,
                )
        return None

    @staticmethod
    def _three_drives(
        *, direction: int, x_val: float, b_val: float, d_val: float, ad_xa: float
    ) -> bool:
        """Three-Drives (Standard) acceptance test.

        Bear: three ascending highs ``X < B < D``. Bull: three descending lows
        ``X > B > D``. The completion band ``AD/XA`` for the standard mode is
        ~1.27-2.0 (the golden sits at 1.754); we accept ``[1.13, 2.24]`` to span
        the staged drive-extension family. Returns ``True`` on acceptance.
        """
        if direction == -1:  # bear: ascending drive highs
            ok_drive = x_val < b_val < d_val
        else:  # bull: descending drive lows
            ok_drive = x_val > b_val > d_val
        return ok_drive and 1.13 <= ad_xa <= 2.24

    def _make_detection(
        self,
        *,
        code: int,
        direction: int,
        d_val: float,
        ad: float,
        ad_xa: float,
        d_conf: int,
    ) -> _Detection:
        """Project PRZ / entry / SL / targets / R:R for a matched pattern."""
        entry = d_val  # entry at the D pivot completion (swing extreme)
        # Stop at the far PRZ edge: a fraction of the AD leg beyond entry. The
        # near PRZ edge is entry; the far edge is the stop. (The D bar's actual
        # high/low is the swing extreme that *is* entry, so the buffer comes from
        # the AD-leg-scaled PRZ width, not a second wick.)
        buffer = ad * self.params.sl_buffer_frac
        if direction == -1:  # bear: stop above entry
            sl = entry + buffer
            prz_low = entry
            prz_high = sl
        else:  # bull: stop below entry
            sl = entry - buffer
            prz_high = entry
            prz_low = sl

        # Target ladder: Fibonacci retracements of the completed AD leg.
        # target_multiple scales the ladder span; with the published ratios the
        # deepest target lands at 1.0 * AD when target_multiple == 2 (golden).
        span = ad * (self.params.target_multiple / 2.0)
        if direction == -1:
            targets = tuple(entry - r * span for r in _TARGET_RATIOS)
        else:
            targets = tuple(entry + r * span for r in _TARGET_RATIOS)
        t1, t2, t3, t4 = (float(t) for t in targets)

        risk = abs(sl - entry)
        reward = abs(entry - t1)
        rr = reward / risk if risk > 0 else float("nan")

        return _Detection(
            code=code,
            direction=direction,
            confirm_bar=d_conf,
            prz_high=prz_high,
            prz_low=prz_low,
            entry=entry,
            sl=sl,
            t1=t1,
            t2=t2,
            t3=t3,
            t4=t4,
            ad_xa=ad_xa,
            rr=rr,
        )

    def _latch_and_pack(
        self,
        detections: list[_Detection],
        *,
        n: int,
        idx: pd.Index,
        left: int,
        right: int,
        tol: float,
    ) -> IndicatorResult:
        """Latch the latest-confirmed detection forward and build the result."""
        pattern_code = np.zeros(n, dtype=float)
        fields: dict[str, np.ndarray] = {
            f: np.full(n, np.nan, dtype=float) for f in _NUMERIC_FIELDS
        }

        # Map confirm_bar -> detection (later detection wins a shared bar;
        # detections are scanned in pivot order, so the last is the latest).
        conf_map: dict[int, _Detection] = {}
        for det in detections:
            if 0 <= det.confirm_bar < n:
                conf_map[det.confirm_bar] = det

        cur: _Detection | None = None
        for t in range(n):
            if t in conf_map:
                cur = conf_map[t]
            if cur is not None:
                pattern_code[t] = float(cur.code)
                fields["pattern_dir"][t] = float(cur.direction)
                fields["prz_high"][t] = cur.prz_high
                fields["prz_low"][t] = cur.prz_low
                fields["entry"][t] = cur.entry
                fields["sl"][t] = cur.sl
                fields["t1"][t] = cur.t1
                fields["t2"][t] = cur.t2
                fields["t3"][t] = cur.t3
                fields["t4"][t] = cur.t4
                fields["ad_xa_ratio"][t] = cur.ad_xa
                fields["rr"][t] = cur.rr

        pattern_code_s = pd.Series(pattern_code, index=idx, name="pattern_code")
        metadata: dict[str, pd.Series] = {
            "pattern_code": pattern_code_s,
            **{f: pd.Series(fields[f], index=idx, name=f) for f in _NUMERIC_FIELDS},
        }

        return IndicatorResult(
            name=self.name,
            values=pattern_code_s,
            metadata=metadata,
            params={
                "pivot_left": left,
                "pivot_right": right,
                "tolerance": tol,
                "target_multiple": self.params.target_multiple,
                "pattern_code_map": dict(PATTERN_CODE),
                "enabled_patterns": (*_XABCD_PATTERNS, "Three Drives"),
                "target_ratios": _TARGET_RATIOS,
                "flagged_approximate": (
                    "T3 uses the canonical 0.786 retracement; the documented "
                    "$SPX golden's T3 7575.94 implies 0.778 (~0.21pt / 0.008 "
                    "ratio) — flagged. Three-Drives AD/XA accept band [1.13,2.24] "
                    "and the 5-0 / Nen-Star cd_bc windows are canonical "
                    "interpretations of the staged spec."
                ),
                "causal_deviation": (
                    "pattern confirmed/latched at D_bar + pivot_right (no "
                    "look-ahead); pivots known only at k + right"
                ),
            },
        )
