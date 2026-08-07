"""Squeeze-anticipation system sleeve — H2 weekly book (encoding, 2026-08-07;
book proposal OPERATOR-CONFIRM).

The seventh LOCK-034 D2 system primary: a deterministic, causal
``system_score`` encoded from the operator's personally-traded system #8
"squeeze anticipation" — OPERATIVE SOURCE: the operator testimony recorded
VERBATIM in PROGRESS SESSION-26 addendum 40 (2026-08-07) as amended by
addendum 40a (the RULING-2 pattern: operator practice is the taught
source; there is no deck).

THE TESTIMONY (addendum 40, verbatim): "I used to trade setups with the
squeeze ultra with raf pro arrow or hilo elite arrow as confirmation";
trigger: "there are squeeze dots but if there is a bullish setup but the
momentum is going down the raf pro with ready and buy arrow would allow me
to enter the position. the squeeze ofcourse didnt fire and the opposite
applies for bearish"; "Arrow already present at trigger."; "Both sides,
daily charts."; "long calls/puts, debit spreads/ credit spreads and exit
on signal fade." AS AMENDED (addendum 40a, verbatim): "the bullish regime
read (any of: 8>13>21 stack / higher-timeframe RAF /higher timer frame
MomentumReversal arrow /higher time frame HolbLohb buy arrow), and the RAF
ready+buy or HiLo Elite arrow already present. Bearish mirror. NaN".

The composite primary is an ANTICIPATION entry INSIDE compression: squeeze
dots ON (not fired) AND histogram momentum ADVERSE to the trade direction
(the discount) AND the regime OR-gate's encoded DAILY leg (the 8>13>21
stack; the three HIGHER-TIMEFRAME legs are OPERATOR-PENDING — the twins
have no completed-period HTF branch and an OR-gate degrades stricter,
never look-ahead) AND entry permission ALREADY PRESENT (RAF ready+buy
arrow or HiLoElite buy arrow, carried parameterlessly); bearish mirror;
NaN fail-closed. Under LOCK-034 D2 the system primary triggers; the
squeeze ladder/release, raw histogram, alternative stack reading, raw
arrows + recency counters, and HiLo thrust are meta-labeler/fade-study
confirmation features only, never standalone triggers. The taught
conjunction is encoded AS TAUGHT (the arrows are part of the entry, like
the monster_momo b7c2499 question); a scan-alone-style decomposition
(arrows as standalone D2 confirmation instead of in-conjunction) is a
chartered-variant question recorded for ratification (spec.yaml header).

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H2/squeeze_anticipation.yaml``;
  the lock_manifest.txt hash pin is OPERATOR-PENDING — the manifest is
  operator-only, LOCK-040 am-003, so the LOCK-023 drift gate stays red on
  the etching BY DESIGN until ratification).
* ``features.py``      — the compression/momentum/regime/permission trigger
  components + confirmation surface, composed ONLY from the
  truncation-invariant indicator layer + bars.
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the signed indicator-function composition.

Tests live under ``tests/sleeves/H2/`` (the repo-wide ``testpaths`` root,
so CI collects them); ``meta_labeler.py`` / ``pipeline.py`` /
``bet_sizing.py`` arrive with the meta-labeling phase, not this PR.
"""
