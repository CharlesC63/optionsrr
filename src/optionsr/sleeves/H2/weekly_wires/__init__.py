"""Weekly-Wires-L1L2 system sleeve — H2 weekly book (PR-SYS-WIRES-046).

The second LOCK-034 D2 system primary: a deterministic, causal composite
``system_score`` encoded from the operator's verified Weekly Wires system
(source-verified import; JC Weekly Wires deck, March 2022, on file; deck
rules in the 2026-06-09 import audit Part 2 table). Long side (put-credit
spreads at support tests, above the weekly 21 EMA) only in v1 — the deck's
call-credit mirror below the 21 EMA is a future system variant.

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H2/weekly_wires.yaml``, hash-pinned
  per LOCK-034 D5).
* ``features.py``      — the three pre-registered score components, composed
  ONLY from the truncation-invariant indicator layer + bars.
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the fixed component weights.

Tests live under ``tests/sleeves/H2/`` (the repo-wide ``testpaths`` root, so
CI collects them); ``meta_labeler.py`` / ``pipeline.py`` / ``bet_sizing.py``
arrive with the meta-labeling phase, not this PR.
"""
