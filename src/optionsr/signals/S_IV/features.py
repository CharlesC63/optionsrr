"""S-IV feature aggregator (Phase 7 PR-A2).

Re-exports the 10 ``compute`` functions from ``f1..f5e`` modules so
strategy sleeves can write::

    from optionsr.signals.S_IV import features

    smirk = features.smirk(strikes_payload)
    vrp = features.vrp_30d(summaries_payload, hist_hv_payload)

This file does NOT define new logic.  Each feature lives in its own
``f<N>.py`` per the ``implementation_uri`` field of every card under
``feature_registry/cards/f<N>.yaml`` (lint-enforced).

Manual references:
    * §12 (the 18 OptionsRR signal features)
    * §10 Phase 7 step 7.1 ("features.py — the feature computations
      producing the columns this sleeve owns per §12")
    * Appendix E (ORATS field-name mapping)

Pitfall mapping (§13) — full audit:

    #1 (never IV alone)         APPLIES.  Every feature here is raw IV
       state.  Strategy sleeves MUST combine with S-FLOW + S-GEX.
    #2 (retail-vs-institutional flow)   N/A — S-IV does not consume flow.
    #3 (politician trades as triggers)  N/A — S-SM's concern, not S-IV.
    #4 (dark-pool prints as primary)    N/A — S-DP's concern.
    #5 (market-tide on calm days)       N/A — S-NETP's concern.
    #6 (ignore decay)                   APPLIES at the *promotion* layer.
       The feature cards carry ``performance.decay_curve_path`` which
       Phase 9 + walk-forward validation populates.  Compute layer here
       is decay-agnostic.
    #7 (never mix horizons)             APPLIES.  Every function is
       tenor-locked (30d for f3/f4/f5/f5c/f5d; 30d↔90d pair for f5a;
       1y for f5b; ORATS-defined short-tenor for f5e).
"""

from __future__ import annotations

from optionsr.signals.S_IV.f1 import compute as d_cvol_z
from optionsr.signals.S_IV.f2 import compute as d_pvol_z
from optionsr.signals.S_IV.f3 import compute as volspread
from optionsr.signals.S_IV.f4 import compute as volspread_chg
from optionsr.signals.S_IV.f5 import compute as smirk
from optionsr.signals.S_IV.f5a import compute as term_slope_30_90
from optionsr.signals.S_IV.f5b import compute as iv_rank_1y
from optionsr.signals.S_IV.f5c import compute as vrp_30d
from optionsr.signals.S_IV.f5d import compute as earn_effect_norm
from optionsr.signals.S_IV.f5e import compute as contango_signed

__all__ = [
    "contango_signed",
    "d_cvol_z",
    "d_pvol_z",
    "earn_effect_norm",
    "iv_rank_1y",
    "smirk",
    "term_slope_30_90",
    "volspread",
    "volspread_chg",
    "vrp_30d",
]
