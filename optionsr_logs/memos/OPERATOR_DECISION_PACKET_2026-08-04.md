# OPERATOR DECISION PACKET — 2026-08-04

Consolidates every open operator decision as of this date into one actionable
queue, ordered by urgency. Form follows `D45_DETERMINATION_PACKET_2026-07-30.md`
/ `PR313_DECISION_PACKET_2026-07-30.md`. Every item was re-verified against its
source this session; citations are `path:line`. Per LOCK-040 §D6.1 nothing here
sets a number that becomes a cost/sizing/risk/gate value — recommendations name
options and processes; the operator decides and sets values.

Legend — urgency tiers:
- **T0 (active breakage / act now):** items 1–3
- **T1 (calendar-bound, ~2026-08-06 fleet completion):** items 4–5
- **T2 (blocks the 7/7 encoding board):** items 6–7
- **T3 (blocks ratification / campaign prereg, post-KILL-lift):** items 8–10
- **T4 (security / hygiene, no path blocked):** items 11–12
- **Appendix:** SESSION-25 queue items verified RESOLVED (no decision needed).

---

## 1. UW token: renew or retire (NOW ACTIVE — burning a failed launchd fire every market slot) — T0

**Context.** The SESSION-25 deferral ("UW renew deferred (edge-confidence
condition; recommended launchctl unload of the two zerodte plists meanwhile —
operator action)", `PROGRESS.md:12602-12604`) is no longer a dormant item: the
capture job now fires and fails live. `~/Library/Logs/optionsrr/capture.log`
(tail, verified 2026-08-04) shows repeated
`GET https://api.unusualwhales.com/api/stock/SPX/stock-state "HTTP/1.1 401
Unauthorized"` followed by `capture_spx: auth failure 401 ... vendor token
dead/expired; renew it or retire the capture job (see
docs/zero_dte/CAPTURE_SETUP.md)` — every scheduled market slot burns a failed
fire. (The same log tail also shows a `ModuleNotFoundError: sniffio` from an
earlier fire — the venv-gut era, `PROGRESS.md:13235-13236` — which the
addendum-15 `uv sync` repair should have cleared; the 401s are the persistent
failure.) Capture has been frozen since 06-09 (`PROGRESS.md:12582-12583`).

**Options.**
- (a) **Renew** the UW subscription/token — restores the 0DTE capture line.
- (b) **Retire**: `launchctl unload` the two zerodte plists (the exact
  meanwhile-action SESSION-25 already recommended, `PROGRESS.md:12603`) and
  decide later whether the 0DTE study line warrants re-subscribing.
- (c) Leave as-is — a failed fire per market slot, log noise, and a dead job
  masquerading as a live one.

**RECOMMENDATION:** (b) retire/unload now, unless the operator's
edge-confidence condition for the 0DTE line has already been met — (a) and (b)
are freely reversible, (c) has no upside. Renewal can be re-decided when the
0DTE line is next prioritized (it sits behind D5 priorities 1–3 regardless).

**Decision artifact:** operator `launchctl unload` (or token renewal) +
one-line note in `PROGRESS.md`; `docs/zero_dte/CAPTURE_SETUP.md` is the
runbook the error message itself points to.

**Urgency (blocks-what):** blocks nothing on the fill path, but it is the only
item actively failing on a schedule right now.

## 2. 2026-08-03 shadow-day continuity ruling: missed day vs broken streak — T0

**Context.** The paper-shadow clean-day clock stands at 3/10 (07-30, 07-31,
08-01 — all clean: canary SPY 665/660 PCS approved L1–L3, routed:false,
placed:0; `PROGRESS.md:13226-13229`). The Mon 08-03 15:45 fire crashed at
import (`ModuleNotFoundError: yaml` from `account_state.py:31`) because the
venv was gutted, so **no 2026-08-03 shadow log exists** (`PROGRESS.md:13230-13232`).
The open question is logged verbatim in the addendum-14 operator queue:
"whether 08-03 counts as broken continuity or a missed shadow day"
(`PROGRESS.md:13248-13249`). The venv is repaired and the Tue 08-04 fire is
expected to succeed as-is (`PROGRESS.md:13260-13264`).

**Options.**
- (a) **Missed day** (clock holds at 3/10; the streak resumes 08-04): the
  failure was infrastructure (venv), not a dirty shadow result — no signal
  about the strategy or the seam was generated or lost.
- (b) **Broken streak** (reset to 0/10): strictest reading — a fire that fails
  for any reason is a failed day.
- (c) Operator defines the continuity rule generically now (e.g. what classes
  of non-fire count as missed vs broken) so this never needs re-adjudication.

**RECOMMENDATION:** (a), ideally recorded via (c)'s generic rule. The 10-day
clock exists to accumulate evidence that the seam behaves; an import crash
produced no seam evidence either way, and (b) would delay the earliest-fill
estimate by ~3 further days for a cause unrelated to what the clock measures.
The operator decides; whatever the ruling, the earliest-fill estimate
(~08-13/14, already slipped ≥1 day per `PROGRESS.md:13231-13232`) should be
restated from it.

**Decision artifact:** one-paragraph ruling appended to `PROGRESS.md` (and, if
(c), a continuity-rule note in `ROUTE_DAY_RUNBOOK_2026-07-31.md`).

**Urgency (blocks-what):** blocks the earliest-fill date (D5 priority 3) —
every day undecided is a day the clock's denominator is ambiguous.

## 3. Apply CLAUDE_MD_CORRECTIONS_PROPOSAL_2026-08-03.md (operator-only path) — T0

**Context.** `optionsr_logs/memos/CLAUDE_MD_CORRECTIONS_PROPOSAL_2026-08-03.md`
is written and paste-ready with five corrections (headings at :15, :60, :77,
:95, :125): C1 the execution seam ("seam does not exist" is load-bearing
staleness — allowlist canary entry + fully-configured risk_limits now live at
`config/runtime/`, `PROGRESS.md:13243-13246`), C2 encoded-systems count (3 →
6 of 7), C3 iv_surface v2 status, C4 the condor cost defect (**doubly stale —
resolved**: production fix landed 2026-07-30 at ccc381f, runner-seam pin at
46067ea; D5 rung 2 CLOSED, `PROGRESS.md:13279-13294`), C5 the verification
stamp. `CLAUDE.md` is operator-only (LOCK-040 am-003), so no agent can apply
it.

**Options.** (a) Apply all five as proposed; (b) apply with edits; (c) defer —
every new session keeps ingesting a false seam/condor/count picture and
re-deriving the corrections.

**RECOMMENDATION:** (a) — the proposal was cross-checked post-merge (C4
updated with ccc381f/46067ea, `PROGRESS.md:13296-13297`) and C1/C4 staleness
has already cost sessions redundant verification work.

**Decision artifact:** operator commit to `CLAUDE.md` citing the proposal memo.

**Urgency (blocks-what):** blocks nothing mechanically; corrupts every future
session's opening picture until applied. Five minutes of operator time.

## 4. KILL lift preconditions — stage the four operator acts before ~2026-08-06 — T1

**Context.** The KILL file (`optionsr_logs/research/KILL`) states the lift
recipe verbatim: "Do NOT resume (remove this file + bootstrap the launchd job
+ refuel credits + raise the ceiling) until A1 is fixed." The A1 gap is
closing: the iv_surface v2 fleet was relaunched 08-03 evening (PID 7769,
8 workers, ETA ~Thu 08-06, `PROGRESS.md:13272-13277`), after which the
evidence PR closes the gap and opens the KILL-lift window
(`PROGRESS.md:13191-13194`). The credit precondition is real: July spend was
$179.92 of the $200 ceiling (`PROGRESS.md:13233-13234`). Twelve admitted edges
await A1 (`PROGRESS.md:13233`).

**Options.** This is not either/or — it is sequencing. The four acts (remove
KILL; bootstrap the launchd job; refuel API credits; raise the spend ceiling)
are all operator-only. Choices within it: (i) lift immediately on the evidence
PR vs (ii) hold the lift until after the first paper fill (D5 orders the fill
at priority 3 above resumed generation); and the new ceiling value, which is
an operator number this packet does not propose.

**RECOMMENDATION:** pre-stage the credit refuel and ceiling decision now so
the ~08-06 evidence PR is not followed by days of idle gap; on (i)-vs-(ii),
lift on the evidence PR — the resumed loop's campaign work and the shadow
clock proceed on different resources and D5 priority 5 wants realized-fill
feedback flowing into research, not research frozen behind the fill.

**Decision artifact:** KILL file deletion + launchd bootstrap (operator acts),
credit/ceiling change wherever the spend ledger config records it, and the
gap-closure evidence PR itself.

**Urgency (blocks-what):** blocks the entire research loop (12 admitted edges
+ every post-lift campaign prereg in items 8–10). Calendar-bound to ~08-06.

## 5. P3 mirror hygiene: purge vs full re-warm (post-fleet, ~08-06) — T1

**Context.** The resume ran mirror-off, so the local
`data/cache/orats_lake/.../iv_surface` subtree is MIXED (411 tickers v2, rest
v1) and goes stale relative to S3 after the run; any consumer assuming a
uniform local-mirror schema will break
(`optionsr_logs/memos/IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:116-129`).
The runbook already flags this as "operator's choice, either is sound" and
warns "Doing NEITHER leaves the mixed-schema trap armed" (`:122, :129`).
Not actionable until the fleet finishes — do not touch `data/cache/**` while
the publish fleet is RUNNING.

**Options** (runbook `:123-128`):
- (a) **Purge:** delete the iv_surface mirror subtree after the evidence PR —
  frees ~11.5 GiB; research reads go through the facade/S3 anyway.
- (b) **Full re-warm:** operator-IAM re-download of the v2 partitions
  (~18–22 GB; needs the P2 disk headroom on a 94%-full volume,
  runbook `:110-114`).
- (c) Neither — the trap stays armed.

**RECOMMENDATION:** (a) purge. It is the direction §12A DF-1 already points
("purge/ignore `data/cache/orats_lake`", runbook `:119-121`), it frees space
on a nearly-full volume instead of consuming more, and re-warm remains
available later if a local-mirror workload materializes.

**Decision artifact:** the deletion (or re-warm) itself + a line in the
gap-closure evidence PR / `PROGRESS.md`.

**Urgency (blocks-what):** blocks nothing until the fleet completes; becomes a
latent-breakage trap for any mirror-reading consumer the moment it does.

## 6. layup EOD-encoding scope (system 7 of 7) — T2

**Context.** layup is the last unencoded operator system
(`TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md:96-97`: "REPO STATUS — unencoded
(no sleeve)"). Its **arming trigger** — intraday Vol% — is MISSING as an
indicator: `RvolByTime` is Group-3 QUEUED, not built (memo `:106-110`; needs
Massive minute bars, floor 2016-07-05, memo `:465`). The memo frames the
decision explicitly (`:511-516`): encoding a daily variant means an EOD volume
proxy replaces the deck's intraday arming trigger, "making it a *different
hypothesis* than the deck's."

**Options** (memo `:511-516`):
- (a) **Encode the daily degraded variant now**, with the honest-downgrade
  flag in the etching header (the monster_momo item-2 precedent for
  degraded-lane conventions, `H1/monster_momo.yaml:83-85`).
- (b) **Hold for RvolByTime**: build the intraday arming trigger first
  (buildable on Massive minute bars) so the encoded system matches the deck's
  hypothesis.
- (c) Defer layup entirely behind D5 priorities 1–3.

**RECOMMENDATION:** (b) unless the operator wants board completeness for its
own sake — the memo's own analysis says the EOD proxy changes the hypothesis,
and encoding a different hypothesis under the deck's name is the kind of
provenance blur §8a exists to prevent. RvolByTime also serves monster_momo's
intraday lanes and the 0DTE marketstate (memo `:465`), so it is not
layup-only work. This does not block the fill path either way.

**Decision artifact:** operator directive in `PROGRESS.md`; the eventual
etching PR (`feature_registry/strategy_charter_v2/H1/layup.yaml`) records the
scope chosen in its provenance header.

**Urgency (blocks-what):** blocks the 7/7 encoding board and the
channel-percentile family; nothing on the fill path.

## 7. RAF Pro deck audit green-light (credit-gated) — T2

**Context.** Six of seven decks are extracted; the RAF Pro deck (36 MB,
sha256 f134eb69603d9de9…, the largest) was DEFERRED by operator directive
after two credit-exhaustion failures mid-read — each retry restarts from
page 1 (`PROGRESS.md:13013-13027`). Until it is read, "the existing raf_full
encoding remains live and unaudited against its source deck"
(`PROGRESS.md:13026-13027`); the extraction memo stamps its raf_full section
"DECK EXTRACTION PENDING" (`PROGRESS.md:13024-13025`).

**Options.** (a) Green-light the single-deck reader re-run now (workflow
resume re-uses all cached extractions, `PROGRESS.md:13022`); (b) green-light
it bundled with the KILL-lift credit refuel (item 4) so one credit decision
covers both; (c) leave raf_full unaudited indefinitely.

**RECOMMENDATION:** (b) — the blocker is credits, item 4 already requires a
credit decision on the same ~08-06 horizon, and nothing consumes raf_full
before the loop resumes. (c) is the only bad option: an unaudited encoding of
the largest deck is exactly the audit-shaped risk the true_momentum extraction
proved real (three slide-prose predicates overturned by the operative source,
`PROGRESS.md:13036-13043`).

**Decision artifact:** operator green-light in `PROGRESS.md`; the RAF section
appended to `TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`.

**Urgency (blocks-what):** blocks the raf_full source audit and full board
integrity; nothing on the fill path.

## 8. tenx ratification: ten etching pendings + two reviewer asks — T3

**Context.** tenx merged first-pass as the 6th system (56d610b,
`PROGRESS.md:13160-13173`); "Ten operator-pendings in the etching header"
(`PROGRESS.md:13176`; header begins at
`feature_registry/strategy_charter_v2/H2/tenx.yaml:68` — same families as the
monster_momo list: events-per-year placeholder, arrow-recency window,
seed-table numbers, book assignment, prereg). Two reviewer asks are logged for
ratification (`PROGRESS.md:13176-13183`): (a) `docs/sleeves/catalog.md:69`
conflates §7 HOLB LOHB V2 params with §5 MomentumReversal's signalWindow=5 —
the encoding uses the §7 study the ruling literally names; one confirming
sentence is requested that §7 (not the §5 Bollinger-gated arrows) was meant;
(b) the 2-day time stop (s.133) is Setup-#2 material generalized by the memo
(exit_policy documented-not-simulated). Separately the book itself is flagged
AMBIGUOUS: H2 (weekly EM horizon, s.57-63) vs H3 (`PROGRESS.md:13175-13176`,
etching item 6).

**Options.** For (a): confirm §7 (encoding stands) or rule §5 was meant (a
different stream — re-encode). For (b) and the book: resolve at ratification
alongside the ten pendings, or leave the etching unratified.

**RECOMMENDATION:** answer reviewer ask (a) first and separately — it is one
sentence, and if the answer is §5 everything downstream of the tenx composite
changes (redraft, per the four-probe redraft rule's spirit). The ten pendings
and the H2/H3 book call can then be batched into one ratification pass with
items 9–10, since none arm anything until the KILL lift (item 4) opens
campaign prereg.

**Decision artifact:** operator ratification note (the confirming sentence for
ask (a)) + operator-set values in `H2/tenx.yaml` + the lock_manifest pin
ceremony; prereg entries post-KILL-lift.

**Urgency (blocks-what):** blocks tenx campaign prereg (post-lift); ask (a)
carries redraft risk and should not wait for the batch.

## 9. monster_momo etching operator-pending fields — T3

**Context.** The etching header lists eight operator-pending items
(`feature_registry/strategy_charter_v2/H1/monster_momo.yaml:66-109`). Items
1–3 are the "3 fields" from the briefing — the ones that are literal
operator numbers/conventions: (1) `expected_events_per_year` is a PLACEHOLDER
copied from the H3 siblings `[20, 80]` while the deck prints only "rare"
language (`:67-76`, value at `:115`); (2) the degraded daily lane's
entry-price convention, close-of-trigger-day vs next-day (`:83-85`);
(3) structure seed-table DTE/delta choices — the deck never prints deltas
(`:86-91`). Items 4–8 (`:92-109`) are the FibPocket anchor, the slide-68
recency cutoff, the trigger-conjunction variant (scan-alone vs scan AND
ema8_above_rising — an operator call at ratification, `:97-103`), the
lock_manifest pin, and the prereg act.

**Options.** Set all eight at one ratification sitting, or set items 1–3 now
and defer 4–6 to ratification proper. (Per D6.1 this packet proposes no
values; note only that the deck's "rare" language is flagged in the header as
suggesting a lower band than the copied placeholder, `:70-74` — the operator
weighs that.)

**RECOMMENDATION:** batch all eight with items 8 and 10 in a single
ratification pass once the KILL-lift window opens — nothing consumes these
values before prereg, and one sitting with all three etchings open beats three
partial passes. The gate annualizes by REALIZED events/yr regardless
(LOCK-027 §3, cited at `:75-76`), so item 1's placeholder cannot silently
leak into a gate value meanwhile.

**Decision artifact:** operator edits to `H1/monster_momo.yaml` + the
lock_manifest.txt pin (operator-only, `:104-107`) + edge_backlog/prereg
entries (`:108-109`).

**Urgency (blocks-what):** blocks monster_momo campaign prereg (post-lift);
nothing before that.

## 10. true_momentum etching operator-pendings — T3

**Context.** true_momentum merged as the 4th system after the adversarial
review re-encoded it from the operative in-repo thinkscript, overturning three
slide-prose predicates (`PROGRESS.md:13028-13043`). Its remaining pendings are
logged at `PROGRESS.md:13042-13046`: `expected_events` placeholder — with the
specific note **recalibrate post-fix**, since the first-bar-only bubble fix
killed a 1.4–3.3× event inflation (`PROGRESS.md:13039-13041`); seed-table D70
at 45-vs-21 DTE (slide 123 prints both — an operator pick between two
deck-printed values, not an invented number); the lock_manifest pin (drift
gate fails by design until ratified); edge_backlog/prereg (awaits KILL lift).

**Options.** Same shape as item 9: ratify now vs batch at the KILL-lift
window.

**RECOMMENDATION:** batch with items 8–9. One flag for the sitting: the
events-band decision here is *post-fix recalibration*, not a fresh guess —
the pre-fix inflation factor is known and should inform (operator's use of)
whatever band is set.

**Decision artifact:** operator edits to
`feature_registry/strategy_charter_v2/H3/true_momentum.yaml` + lock_manifest
pin + prereg entries.

**Urgency (blocks-what):** blocks true_momentum campaign prereg (post-lift).

## 11. ORATS token rotation + old capture.log truncation — T4

**Context.** SESSION-25 found the ORATS token had sat in plaintext in
`~/Library/Logs/optionsrr/capture.log` query strings; the
RedactQueryStringFilter now stops new leakage "but cannot un-leak the old log
(truncate/chmod suggested)" (`PROGRESS.md:12584-12586`, filter landed per
`:12552`). The operator deferred rotation to resubscription, with truncating
the old log recommended immediately (`PROGRESS.md:12604-12605`). Neither the
truncation nor the rotation has a completion record in PROGRESS since; the log
file still exists and is actively appended to (item 1's 401s land in it).

**Options.** (a) Truncate/chmod the old capture.log now, rotate the token at
ORATS resubscription (the standing deferral); (b) rotate now regardless;
(c) nothing.

**RECOMMENDATION:** (a) — it was already the ruled disposition; the only gap
is that the truncation half apparently never executed. Two commands of
operator time closes the leaked-history window.

**Decision artifact:** the truncation itself + a one-line `PROGRESS.md` note;
rotation recorded at resubscription.

**Urgency (blocks-what):** blocks nothing; open credential-hygiene exposure
until truncated.

## 12. `.claude/scheduled_tasks 2.lock` + the " 2" duplicate quarantine — T4

**Context.** A macOS duplication event left 16 untracked " 2" files cluttering
git status (6 byte-identical, 10 where the " 2" copy is stale in all 10 —
including an old `data/cemetery 2.parquet`; `PROGRESS.md:13239-13242`). The
agent-side quarantine was BLOCKED by the permission classifier — "needs
operator permission or a manual mv; `.claude/scheduled_tasks 2.lock` left for
operator regardless" (`PROGRESS.md:13297-13299`), since `.claude/**` is
operator-only (LOCK-040 am-003). The lock file is 130 bytes, dated Jun 12
(verified `ls -la` 2026-08-04).

**Options.** (a) Operator deletes `.claude/scheduled_tasks 2.lock` manually
and either grants the quarantine permission or `mv`s the other 15 himself;
(b) leave — permanent git-status noise and a stale `cemetery 2.parquet`
landmine adjacent to an append-only artifact.

**RECOMMENDATION:** (a). The stale cemetery duplicate is the one with teeth:
anything that ever globs for the cemetery could pick up the stale copy.

**Decision artifact:** the deletions/moves + a `PROGRESS.md` line; no LOCK
needed (untracked files, no ratified content touched).

**Urgency (blocks-what):** blocks nothing; hygiene with one real landmine.

---

## APPENDIX — SESSION-25 queue items verified RESOLVED (no decision needed)

Listed because the briefing carries them; both were ruled and executed:

- **XSP tier + default_tier:** operator ruled XSP → mid_cap (Option B),
  default_tier → mid_cap (option ii) (`PROGRESS.md:12600-12601`); PR #317
  staged (`:12607-12612`) and **LOCK-005 am-001 RATIFIED AND MERGED**
  (addendum 3, `PROGRESS.md:12633`; costs.yaml "now carries the ratified tier
  assignment", `:12636`).
- **CREDIT_HALT semantics:** ruled **ratify-as-built** in the same session
  (`PROGRESS.md:12602`) — preflight tick exits 0 matching the KILL/disabled
  convention; marker cleared only by operator deletion (`:12587-12588`).
- (Also from that queue: the phantom-ledger excision was ruled EXCISE
  (`:12601`) and confirmed EXECUTED 07-30, `PROGRESS.md:13293`.)

The two SESSION-25 items still open — UW renew-or-retire and ORATS
rotation/truncation — are items 1 and 11 above.

---

*Drafted 2026-08-04 by a workflow subagent. Every citation re-verified against
the working tree at HEAD 8673593. No gate/cost/sizing/risk values are proposed
anywhere in this packet (LOCK-040 §D6.1); recommendations are advisory and the
operator decides.*
