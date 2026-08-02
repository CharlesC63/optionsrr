"""Monster-MOMO system sleeve — H1 2-4 day book (monster_momo encoding, 2026-08-02).

The fifth LOCK-034 D2 system primary: a deterministic, causal
``system_score`` encoded from the operator's Monster MOMO system — source
deck ``Monster MOMO June 7 Class Slides-2.pdf`` (sha256
ca6aa71a92996143347baf05c24d399651c463d21a57ddc171cbf79e0b3011fc, class date
2025-06-07, 119 slides), extraction memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` §2.6.

The primary IS the deck's own daily swing-lane trigger: the
``ST_MomentumContinuation`` scan ("rare — pay attention", slides 20/23/27;
operative BuyScan, originals §4:374). The encoded lane is the DAILY-DEGRADED
swing lane (memo §2.6 LAKE FEASIBILITY); the taught 30M GBTS timing and the
0DTE SPX index lane are NOT ENCODED (no intraday chains in the lake; the
0DTE line is separately paused). Under LOCK-034 D2 the system primary
triggers; the grey/GBTS state, fib-pocket membership, squeeze context, and
EMA8/21 stack are meta-labeler confirmation features only, never standalone
triggers. MomentumReversal is wired in BOTH deck roles (slide 70): the exit
signal (spec.yaml exit_policy) and the standalone reversal-entry raw trigger
(feature surface; chartering that lane is an operator act).

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H1/monster_momo.yaml``; the
  lock_manifest.txt hash pin is OPERATOR-PENDING — the manifest is
  operator-only, LOCK-040 am-003).
* ``features.py``      — the operative scan trigger + confirmation surface,
  composed ONLY from the truncation-invariant indicator layer + bars.
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the indicator-function composition.

Tests live under ``tests/sleeves/H1/`` (the repo-wide ``testpaths`` root, so
CI collects them); ``meta_labeler.py`` / ``pipeline.py`` / ``bet_sizing.py``
arrive with the meta-labeling phase, not this PR.
"""
