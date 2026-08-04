"""10x Trade Formula system sleeve — H2 weekly book (tenx encoding,
2026-08-02; third-bar re-encode 2026-08-04).

The sixth LOCK-034 D2 system primary: a deterministic, causal
``system_score`` encoded from the operator's 10x Trade Formula system —
source deck ``10x Trade Formula Slides.pdf`` (sha256
9b84289626b07f040dfeb710979c2250c43166ec08c6be926d2c2d107a0580aa, class date
2017-08-26, 133 slides), extraction memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` §2.3.

THE RULING (2026-08-02, verbatim — PROGRESS SESSION-26 addendum 11): "for
10x the triggers are the green bars for long and red bars for short and the
direction of the arrows from holb and lohb." This SUPERSEDES the extraction
memo's tenx-as-features-only proposal (memo §2.3 REPO STATUS / §5 item 5):
10x is a TRIGGER SYSTEM. AS AMENDED by the RULING AMENDMENT (2026-08-04,
verbatim — PROGRESS SESSION-26 addendum 17 item 8): "I need to upload holb
and lohb arrows. also it should trigger with the third green or third red
bar." — bar-count convention: TRANSITION BAR = new-color bar #1, so the
trigger is the 3rd consecutive green (long) / red (short) bar. The
composite primary counts consecutive bars of the ``TenXBars`` color state
(streak bar #1 = the operative alert predicates ``long and !long[1]`` /
``short and !short[1]``, originals §6:436-437) and conjoins the ``HolbLohb``
arrow direction at the trigger bar (the operator's 2026-08-04 arrows upload
byte-matches originals §7, confirming the arrow gate as-built). A STANDING
color is still NOT a trigger (s.79/82): one-shot at exactly bar #3.

The encoded lane is the deck's Setup #1 (10X bars) on DAILY bars. Under
LOCK-034 D2 the system primary triggers; the conviction dots (volume >= 50%
over the 20-bar average, s.24/46/52), the yellow no-go state (s.25/53), and
the raw ADX/DI surface are meta-labeler confirmation features only, never
standalone triggers. Setup #2 (DMI Explosion) is NOT ENCODED — its
``DMI_Oscillator(10)`` and ``TTM_Trend(6)`` components have no clean-room
twins (memo §4 items 5-6) and the ruling names only bars + arrows;
chartering that lane is an operator act.

Layout (the v1 skeleton convention, docs/sleeves/catalog.md):

* ``spec.yaml``        — the pre-registered campaign contract (validated by
  ``sleeves/_spec.py``; etched byte-identical at
  ``feature_registry/strategy_charter_v2/H2/tenx.yaml``; the
  lock_manifest.txt hash pin is OPERATOR-PENDING — the manifest is
  operator-only, LOCK-040 am-003).
* ``features.py``      — the transition/arrow trigger components +
  confirmation surface, composed ONLY from the truncation-invariant
  indicator layer + bars.
* ``primary_model.py`` — ``score_frame`` (the ``SYSTEM_SCORES`` registry
  contract) and the signed indicator-function composition.

Tests live under ``tests/sleeves/H2/`` (the repo-wide ``testpaths`` root, so
CI collects them); ``meta_labeler.py`` / ``pipeline.py`` / ``bet_sizing.py``
arrive with the meta-labeling phase, not this PR.
"""
