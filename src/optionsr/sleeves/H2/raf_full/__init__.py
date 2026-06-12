"""RAF-full exhaustion system sleeve — H2 weekly book (PR-SYS-RAF-047).

A LOCK-034 D2 system primary: a deterministic, causal composite
``system_score`` encoded from the operator's verified RAF Pro system (lesson
deck 2021-08-28 on file; deck rules in the 2026-06-09 import audit Part 2
table). The encoded checklist is the deck's extreme-exhaustion BUY: Green
Ready + Green Aim + oscillator oversold (<= -1.2) + buy arrow, with NO
squeeze present ("extreme exhaustion comes with extreme volatility — there
will be no squeeze, or a squeeze will just be ending"). Long-side only in v1
— the deck's sell-side mirror is a future system variant (RAF-fast, the H1
short-hold variant, is its own later PR).

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H2/raf_full.yaml``, hash-pinned
  per LOCK-034 D5).
* ``features.py``      — the three pre-registered score components, composed
  ONLY from the truncation-invariant indicator layer (``ReadyAimFire`` +
  ``SqueezeUltra`` sub-parts).
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the fixed component weights.

Tests live under ``tests/sleeves/H2/`` (the repo-wide ``testpaths`` root, so
CI collects them); ``meta_labeler.py`` / ``pipeline.py`` / ``bet_sizing.py``
arrive with the meta-labeling phase, not this PR.
"""
