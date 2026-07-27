# LOCK-048 amendment 006 — the `strikes_ext` REOPEN: a bounded, directional, non-propagating completion of an under-complete partition

**Status:** RATIFIED — effective on the operator's squash-merge of the pull request that
lands this file, which `docs/master_plan/MASTER_PLAN_v2.md` §6.4 step 5 defines as "the
constitutional commit". Nothing in this file asserts that ratification has already
occurred.
**Date drafted:** 2026-07-27
**Operator:** Charles Lyding
**Amends:** LOCK-048 amendment 005 (`LOCK-048_amendment_005_df2_strikes_field_recovery.md`,
RATIFIED 2026-07-24, `9e26feb`) — Decision **A2(e)** only, which requires the DF-2 build to
"carry the DF-1 honest-data-gate + R3/R3′/R4 rails"
(`optionsr_logs/decisions/LOCK-048_amendment_005_df2_strikes_field_recovery.md:54-55`).
This amendment states, for the `strikes_ext` dataset only, exactly what "carry RAIL-R3′"
means at the partition-overwrite boundary. **am-005 A1, A3, and all three Conditions are
unchanged**; in particular Condition 2 (frozen `strikes` v1 byte-stability, CI-invariant)
is untouched and unqualified.
**Supersedes:** nothing.
**Folds:** nothing.
**Number provenance:** `LOCK-048_amendment_005_df2_strikes_field_recovery.md` is the
highest LOCK-048 amendment on disk at drafting time. Four-probed absent at `5714796`:
`ls -la optionsr_logs/decisions/LOCK-048_amendment_006*.md` (no matches);
`find . -name "LOCK-048_amendment_006*" -not -path './.git/*'` (empty);
`grep -RHn "amendment_006\|amendment 006" src/ tests/ scripts/ docs/ optionsr_logs/decisions/`
(empty); no `amendment_006` line in `optionsr_logs/decisions/lock_manifest.txt`. This
record takes **006**. No top-level LOCK number is taken or reserved by this file.
**Interacts with:** LOCK-048 amendment 001 (`:80-83`, the general lake-writer rail
statement — "R3 atomic immutable writes + sidecar-only resume; R4 `S3Budget`
HALT-never-degrade; byte-stability (never overwrite a clean partition)"); LOCK-048
amendment 002 (`:26`, `:89`); LOCK-048 amendment 003 Decision A2 (`:50-52`, "no
re-derivation, no version bump" for a sidecar-only resume); LOCK-049 D1.2(b) (data
contracts — "byte-stability or versioning rails … `config/data_coverage.yaml` bindings")
and D3.1 (the `RAIL-R3` / `RAIL-R3′` namespace).
**Scope:** `src/optionsr/ingest/orats/strikes_ext.py`,
`scripts/ingest/derive_strikes_ext.py`, the `datasets.strikes_ext` block of
`config/data_coverage.yaml`, and `tests/ingest/orats/test_strikes_ext_transcode.py`.
**No change to:** gate constants (`lib/afml/gates.py`), the four-metric ship rule, book or
signal-sleeve rosters, `liquid_priced` thresholds, column roles or aliases, the am-003
publish ceilings, the frozen `strikes` v1 contract, `models/registry.yaml`, or any
promotion / paper / live authority. No arming (GATE 4) and no LOCK-029 authority is
granted or implied.
**Supporting evidence:** PR #296 (MERGED `59b1571`, 2026-07-26) — the build that
introduced the reopen; PR #306 (`fix/strikes-ext-directional-reopen`, head `5714796`) —
the directional fix and the documentation reconciliation this record ratifies.

**Citation convention (binding on this record).** This record follows the SAME doctrine as
LOCK-049 and LOCK-051: a reference to a **mutable source file** (`src/`, `tests/`, `scripts/`,
`config/`) is a **CONTENT citation** — the path plus the exact symbol, statement or sentence
relied on, in backticks — never a bare line number. Line numbers are used ONLY for ratified,
hash-pinned `optionsr_logs/decisions/**` ledger entries, which are never edited in place and
whose lines therefore cannot drift. This is not stylistic: this record is byte-immutable once
ratified (LOCK-049 D1.4), and a line number that decays on the next refactor would silently
falsify it. An earlier draft of this file carried `src/` line numbers pinned to an
intermediate head of PR #306; a single six-line docstring edit moved every one of them, which
is the failure mode this convention exists to prevent. Code references are resolved against
PR #306 head **`5714796`**; where a line is cited as it stood *before* PR #306 it is marked
`@origin/main` (`c90e572`).

---

## Context — what happened, in order

1. **am-005 A2(e)** required the DF-2 build to carry RAIL-R3 / RAIL-R3′ / RAIL-R4 and left
   build detail to the build PR: *"The exact column set and roles are pinned in the DF-2
   build PR under this amendment (a further amendment is NOT required for that build,
   provided it conforms to A1)"* (`:56-57`).

2. **PR #296** (merged `59b1571`) built `strikes_ext` and, to fix a real defect — a vendor
   day that failed at source and later healed could never be republished, leaving a
   `strikes_ext` partition permanently missing a trading day that `strikes` has, breaking
   the am-005 A1 1:1 join silently — added a **reopen** path: an existing S3 partition
   could be overwritten at an **unchanged** `derivation_version` on a `logger.warning`.
   The exemption was disclosed in the #296 PR body ("*A reopen-authorised month overwrites
   with a logged warning rather than demanding a version bump — completing an
   under-complete partition is not a re-derivation*") and the operator squash-merged it.

3. **The exemption was direction-blind.** It keyed off a month-level `stage_fingerprint`,
   a one-way hash of the staged-day set, which moves identically whether a day arrived or
   vanished (the `elif reopen_authorised:` branch of `_publish_partition` @origin/main). A partial
   staging clear therefore republished a **complete** month as one **missing a trading
   day**, at an unchanged version, exit 0, WARNING only — the exact inverse of the defect
   #296 set out to fix. Reproduced end-to-end against the real module. **Latent, never
   live**: `strikes_ext` has never run against the real lake and
   the `strikes_ext` block of `config/data_coverage.yaml` still reads `status: pending-first-derivation`.

4. **The record disagreed with the code.** Both operator-facing surfaces, and the module's
   own docstrings, asserted the version bump was the *only* route to an overwrite:
   the module docstring's RAIL-R3 bullet @origin/main ("an existing S3 partition is
   NEVER silently overwritten with different bytes; that needs an explicit
   `derivation_version` bump"), `_publish_partition`'s docstring @origin/main ("a silent re-derivation is never
   allowed"), `scripts/ingest/derive_strikes_ext.py` @origin/main ("R3'; never a silent
   overwrite"), and the `datasets.strikes_ext` comment block of `config/data_coverage.yaml` @origin/main ("re-derivation only
   via an explicit `--derivation-version` bump (R3', never a silent overwrite)"). The
   exemption's only description on `main` is an inline code comment at
   the inline comment inside that `elif reopen_authorised:` branch @origin/main.

5. **PR #306** makes the authorisation directional and reconciles the surfaces. This
   amendment ratifies the resulting rule and bounds it.

---

## Decision A1 — the REOPEN is authorised, and only in this exact form

For the `strikes_ext` dataset, and for no other, an existing published partition MAY be
overwritten at an **unchanged** `derivation_version` when, and only when, **the frame
being published carries strictly MORE distinct `trade_date` values than the number
recorded for that exact `(ticker, year, month)` partition**. That is a **completion of an
under-complete publish** — a vendor day that failed at source and healed, or a top-up day
zip — not a re-derivation, and it therefore requires no version bump. It is never silent:
it emits a WARNING naming the data key, the version, and **both** day counts
(the `strikes_ext: REOPEN overwrite %s at v%d — %d -> %d trading days` warning in
`_publish_partition`, `src/optionsr/ingest/orats/strikes_ext.py`).

Four properties are binding, not incidental:

**A1.1 — the floor is the PARTITION, never a staging-side signal.** The comparison is
against the `n_days` the coverage manifest records for that partition
(`class RecordedPartition` and `def load_recorded_partitions` in
`src/optionsr/ingest/orats/strikes_ext.py`), with the per-ticker done record as fallback while the
manifest lags an R4 HALT (the `recorded.setdefault(...)` backfill from `prior.months` in
`def run_ticker`, same module). A staging watermark may NOT be used: it records
what was *staged*, which can sit **below** what is *published*, so a fresh staging root
plus a partial re-mirror reads as "growth" and shortens a complete partition
(`test_fresh_staging_root_cannot_shorten_a_published_month`). The reopen watermark is a
**liveness** signal — it decides what is *looked at*, never what may be *overwritten*.

**A1.2 — the test is PER PARTITION, never per month.** A month-level day set cannot see a
per-ticker trade date disappear: a re-stage that drops ticker T while a new day arrives
grows the month and silently shortens T
(`test_day_loss_is_refused_per_ticker_when_the_month_grows`).

**A1.3 — the WARNING is mandatory and must name both counts.** RAIL-R3′ forbids a *silent*
overwrite. Removing the counts from the log, or downgrading it below WARNING, re-opens the
breach and is forbidden without a further amendment.

**A1.4 — an explicit `--derivation-version` bump above the recorded version continues to
authorise anything**, including a shortened partition, and must say so in the log
(the `strikes_ext: RE-DERIVING %s v%d -> v%d` warning, and the
`LOSES %d trading day(s) in this re-derivation` warning that follows it when the bump
shortens a partition).

## Decision A2 — what is NOT authorised (four hard refusals)

Each of the following is a `DerivationVersionError` — a hard stop, non-zero exit, no
partial publish. None may be relaxed without a further amendment.

| Condition | Disposition | Cite |
|---|---|---|
| **FEWER** trading days than recorded, at an unchanged version | **REFUSED**, naming both counts and the remedy | the `elif n_days < prior.n_days:` branch raising `republishing would DROP ... trading day(s)` |
| **SAME** day count, **different bytes** | **REFUSED** — a vendor **restatement** is a re-derivation and demands a bump | the trailing `else:` raising `a vendor restatement, not a heal` |
| Different bytes with **NO coverage-manifest row** (the R4-HALT / crash orphan) | **REFUSED** — an unrecorded object is never blind-overwritten | the `elif prior is None:` branch raising `carries NO coverage-manifest row` |
| Recorded version **>** requested version | **REFUSED** — no downgrade of a re-derived partition | the `prior.derivation_version > derivation_version` guard raising `refusing to downgrade` |

The existence probe that makes all four reachable is **UNCONDITIONAL** — it must not be
gated on a coverage-manifest row (the `# The existence probe is UNCONDITIONAL.` comment and the `budget.charge(requests=1)` /
`client.head_object(...)` pair that follows it; the tightening merged as PR #298).

## Decision A3 — the residual, recorded and accepted

The day-count test proves that **no day was lost**. It does **not** prove that the
**retained** days are byte-unchanged. A republish that simultaneously **gains** a day and
**restates** an already-published one rides in on the gain, at an unchanged version. This
is a **known, bounded, accepted** residual, not an oversight. It is:

- pinned by a test that asserts the behaviour rather than hiding it —
  `test_growth_does_not_launder_a_concurrent_restatement` in
  `tests/ingest/orats/test_strikes_ext_transcode.py`;
- stated in `_publish_partition`'s docstring (`Its one documented limitation: a republish that
both gains a day AND restates an existing one rides in on the gain`), in the driver
  (`scripts/ingest/derive_strikes_ext.py`), and in the
  `config/data_coverage.yaml` `strikes_ext` mirror;
- never silent — both day counts are logged on every reopen.

Closing it would require a per-day content digest of the published partition on every
republish (a GET + parse of every existing partition), which is an R4-budget decision, not
a correctness decision. **It is deliberately not taken here.** If a future run shows
vendor restatements are common, the remedy is a further amendment plus a budget line, not
a quiet tightening.

## Decision A4 — the exemption does NOT propagate

The REOPEN is **`strikes_ext`-only**. Verified at `5714796`: `grep -n "reopen"` over
`src/optionsr/ingest/orats/iv_surface.py`, `src/optionsr/ingest/orats/iv_surface_v2.py`,
and `src/optionsr/ingest/mirrors/lake.py` returns **nothing** — every other lake writer
refuses any different-bytes overwrite at an unchanged version, without exception.

That asymmetry is **intentional and binding**:

- `iv_surface` / `iv_surface_v2` / `underlying_features` are **whole-frame** derivations
  whose output depends on the run roster (`dollar_vol_pctile_21d` is cross-sectional —
  the `dollar_vol_pctile_21d` cross-sectional computation in
  `src/optionsr/ingest/massive_bars/underlying_features.py`), so "more days" does
  not imply "superset"; for them a roster change **is** a re-derivation.
- `strikes_ext` is a **per-contract melt of per-day source files**, keyed 1:1 to the frozen
  `strikes` chain (am-005 A1), where a missing day is a *defect in the publish* rather than
  a *different derivation*.

Adding a reopen to any other writer — including a later `strikes_ext`-style directional
test on `iv_surface`, whose coverage manifest already carries `n_days`
(its coverage-manifest `n_days` column) — **requires its own amendment**. Copying
this one by analogy is expressly forbidden.

## Decision A5 — documentation parity is a binding invariant

The reopen must be described identically in **four** places, and a divergence between them
is a defect to be fixed forward, not tolerated:

1. `src/optionsr/ingest/orats/strikes_ext.py` — the module docstring rail list AND
   `_publish_partition`'s docstring;
2. `scripts/ingest/derive_strikes_ext.py` — the operator-run driver;
3. the `datasets.strikes_ext` block of `config/data_coverage.yaml` — the human-readable
   mirror (the enforcing registry remains code, per the same block's enforcing-registry note);
4. this record.

A statement in any of (1)–(3) that the version bump is the **only** route to an overwrite
is FALSE as of PR #296 and must not be restored. This decision is a **recording** rule in
the sense of LOCK-049 D1.1: (2) and (3) describe what the code does; they do not bind it.
Where (1)–(3) and this record disagree, **this record governs** (LOCK-049 D1.3) and the
divergence must be fixed in code, not by re-reading the LOCK.

## Decision A6 — this record supplies authority PROSPECTIVELY, and adjudicates nothing about PR #296

**This amendment does not rule on whether PR #296 breached LOCK-049 D1.2.** It supplies the
missing ledger authority from its own ratification forward and expressly declines the
retrospective question. The abstention is deliberate: LOCK-049 D1.4 makes a ratified record
byte-immutable, so an adjudication inscribed here could never be corrected — and an earlier
draft of this record reached the opposite conclusion on three grounds that do not survive
checking. They are recorded as **WITHDRAWN**, so that a later reader does not mistake their
absence for an oversight and re-derive them:

(a) *Withdrawn.* The draft asserted that the only ratified operational gloss of RAIL-R3 is
    am-001's *"byte-stability (never overwrite a **clean** partition)"*
    (`LOCK-048_amendment_001_cores_summaries_universe.md:82`), so that a partition missing a
    trading day is not "clean" and may be overwritten. It is not the only gloss.
    `LOCK-049_one_way_ratification_channel.md:277` — inside D3.1, which `:273` makes
    *"mandatory in all new text — LOCKs, plans, audits, code comments"* — glosses the rails
    as *"R3 = atomic immutable writes / partition byte-stability · R3′ = versioned
    re-derivation"*, carrying **no "clean" qualifier**, and it was ratified later than am-001.
(b) *Withdrawn.* am-003 Decision A2's *"no re-derivation, no version bump"*
    (`LOCK-048_amendment_003_publish_ceilings.md:50-52`) governs a sidecar-only RESUME of a
    halted run writing keys that were never written. It does not reach the overwrite of an
    existing object with different bytes.
(c) *Withdrawn.* The draft argued RAIL-R3′'s home is a handoff, which under D1.1 never binds.
    But `LOCK-048_amendment_005_df2_strikes_field_recovery.md:54-55` A2(e) requires this very
    build to *"carry the DF-1 honest-data-gate + R3/R3′/R4 rails"*, which carries the rail
    into a ratified LOCK by reference. The draft further called am-005's next sentence an
    "express build delegation" covering the rails; the grammatical subject of that sentence
    is *"The exact column set and roles"* (`:56-57`), so reading it as a delegation over the
    RAILS is an argument, not a fact.

What is recorded as FACT, because it is checkable and undisputed: #296 left three surfaces
and two docstrings asserting the opposite of what the code does — one of them
(`config/data_coverage.yaml`) a surface LOCK-049 D1.2(b) names by path. PR #306 cures every
one of them forward (A5), including the module docstring's own rail bullet, which #306's
first three commits had left untouched and its fourth (`5714796`) reconciles. Nothing
published is disturbed either way: `strikes_ext` has never been derived
(`config/data_coverage.yaml`, the `strikes_ext` block's `status: pending-first-derivation`), so no partition's
provenance is re-opened.

---

## Conditions

1. No gate constants, book or sleeve rosters, `liquid_priced` thresholds, publish ceilings,
   column roles, column aliases, or the four-metric ship rule change. No arming (GATE 4)
   and no paper/live (LOCK-029) authority is granted or implied.
2. **Frozen `strikes` v1 byte-stability is untouched.** am-005 A1 and am-005 Condition 2
   continue to bind without qualification. `strikes_ext` writes only under its own
   `historical/{ticker}/strikes_ext/…` prefix and never a `strikes` object; the
   v1-byte-stability CI invariant (`test_v1_strikes_byte_stability`)
   is unchanged. **This amendment exempts nothing about `strikes`.**
3. This amendment authorises **no derivation run**. The first real `strikes_ext` transcode
   remains the DEFERRED operator step am-005's hard-safety note reserves. This record MUST
   be ratified **before** that first run — not because am-005 Condition 3 requires it
   (Condition 3 pins *"the DF-2 build's column set, roles, and aliases"*,
   `LOCK-048_amendment_005_df2_strikes_field_recovery.md:74-75`, which says nothing about
   overwrite semantics), but for the direct reason: until this record exists, a run that
   takes the reopen path executes an overwrite of real S3 objects under no ledger authority
   at all. Ratifying afterwards would be a retroactive blessing of writes already made.
4. `strikes_ext` still does **not** appear in the am-003 Decision A1 ceiling table; the
   driver currently borrows the `underlying_features` row (4,000,000 requests / 15 GB).
   This amendment does **not** cure that. A ceiling for `strikes_ext` — and the four open
   scale findings recorded in the #296 PR body — remain a further-amendment item, and
   Condition 3 of this record is not satisfied by ratifying this one.
5. Any relaxation of A2's four refusals, any weakening of A1.3's WARNING, and any extension
   of the reopen to a second dataset each require a further amendment. Re-deriving the
   rule from the code is not a substitute for amending this record.

## Signatures

- Operator: Charles Lyding — ratification is the squash-merge of the PR that lands this
  file (MASTER_PLAN_v2 §6.4 step 5).
- Drafted by: advisory session (Claude), 2026-07-27, outside
  `optionsr_logs/decisions/**`, with no write authority over that path
  (LOCK-040 amendment 003 §A1/§A2). Drafting proposes; only the operator's merge ratifies
  (LOCK-049 D1.5).
