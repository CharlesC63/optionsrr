"""Squeeze-Ultra system sleeve — H3 position book (PR-SYS-SQUEEZE-043).

The first LOCK-034 D2 system primary: a deterministic, causal composite
``system_score`` encoded from the operator's verified Squeeze Ultra system
(source-verified import; lesson deck 2026-02-28 on file; deck rules in the
2026-06-09 import audit Part 2 table). Long-side only in v1 — the deck's
short mirror is a future system variant.

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml``, hash-pinned
  per LOCK-034 D5).
* ``features.py``      — the three pre-registered score components, composed
  ONLY from the truncation-invariant indicator layer + bars.
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the fixed component weights.

Tests live under ``tests/sleeves/H3/`` (the repo-wide ``testpaths`` root, so
CI collects them); ``meta_labeler.py`` / ``pipeline.py`` / ``bet_sizing.py``
arrive with the meta-labeling phase, not this PR.
"""
