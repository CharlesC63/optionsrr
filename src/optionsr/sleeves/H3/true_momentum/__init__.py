"""TrueMomentum system sleeve — H3 position book (TrueMomentum encoding, 2026-08-01).

The fourth LOCK-034 D2 system primary: a deterministic, causal composite
``system_score`` encoded from the operator's TrueMomentum Evolution (TMS Pro)
system — source deck ``2026 Sam True Momentum System Pro Class-1.pdf``
(sha256 8a9a040053ecedfb6df8a69abe8992974efad2e66f220ab77a39a27eabb24676,
class date 2026-05-16), extraction memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` section 2.5.
Long-side only in v1 — the deck's Trend Sell mirror (slide 96) is a future
system variant.

The primary IS the deck's own automated trigger: the ST_TrueMomentumScore
Buy bubble (deck slides 85, 94, 96, 99 — "green/red bubbles need no extra
confirmation"). Under LOCK-034 D2 the system primary triggers; the
TrueMomentum / HiLoElite / SwingLevels indicator sub-parts are meta-labeler
confirmation features only, never standalone triggers.

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H3/true_momentum.yaml``; the
  lock_manifest.txt hash pin is OPERATOR-PENDING — the manifest is
  operator-only, LOCK-040 am-003).
* ``features.py``      — the deck-literal bubble components, composed ONLY
  from the truncation-invariant indicator layer + bars.
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the deck-literal composition.

Tests live under ``tests/sleeves/H3/`` (the repo-wide ``testpaths`` root, so
CI collects them); ``meta_labeler.py`` / ``pipeline.py`` / ``bet_sizing.py``
arrive with the meta-labeling phase, not this PR.
"""
