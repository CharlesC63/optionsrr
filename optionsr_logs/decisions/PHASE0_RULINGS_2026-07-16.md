# Phase-0 rulings record — 2026-07-16 (CONSOLIDATED_PLAN Phase 0)

**Status:** RATIFIED — operator direction in-session, 2026-07-17 ("lets do
them", covering the presented next-steps list that named this hand-commit;
executed per the LOCK-048 am-002 precedent: moved from `_staging/`, status
line updated, manifest hash appended in the same commit). Nothing here changes
a gate constant, a roster, or a threshold; every ruling below is
documentation/sequencing under existing locks.

**Provenance:** the operator collected the Phase-0 rulings in-session
(2026-07-16 ~23:30 EDT). Ruling 1 (am-002) was an explicit operator selection;
rulings 2–4 were delegated in-session to the build agent's recommendation
("what do you recommend"), which matched the CONSOLIDATED_PLAN's
defaults-if-silent ledger in each case; rulings 5–6 are the ledger defaults
applied unmodified. The hand-commit of this record is the operator's
ratification of that delegation.

---

## Ruling 1 — 0.1: LOCK-048 amendment 002 v2 RATIFIED

Executed separately: hand-commit `b7e147c` (moved from `_staging/`, manifest
hash appended). Recorded here for the Phase-0 ledger only.

## Ruling 2 — 0.2a: arm-now (A-Day-1 → C1 → GATE 4 ack), hardening in parallel

Sequencing only — **no arming authority is granted or implied by this
record.** GATE 4 still requires the operator's literal `proceed GATE 4 daily`
after the C1 build exists and A-Day-1 PRs are merged. Rationale: the dataset
is frozen (mine-until-dry, SESSION-9 amendment 2), so hardening days are pure
delay; every item that changes what a backtest can conclude is in A-Day-1;
A-Days-2/3 items (constant single-sourcing R3/R4, report-only PBO P-2, prereg
pins P-3) do not alter verdicts and land in parallel post-arming; promotion is
held by R6′ regardless (no survivor can reach the registry without the
operator squash-merge).

## Ruling 3 — P-4: DSR trial-count semantics — accept LOCK-035 as-is + document

LOCK-035 stands unamended: DSR `N` = local `n_study` + the generated-family
cumulative floor; the global ledger count remains advisory-only. The semantics
are to be documented in the A1 memo and the data contract (P-3 carries the A1
text). Rationale: family counts already bind generated specs; the principled
upgrade is empirical cross-trial Var[SR] via `deflated_sharpe(trial_sharpes=…)`
fed by P-1's per-trial persistence — scheduled as backlog E1 and requiring its
own LOCK amendment (it changes verdict inputs). Extending the cumulative floor
now would be a crude interim that E1 supersedes.

## Ruling 4 — P-5: Stage-A FDR — keep Benjamini-Hochberg, PRDS rationale recorded

BH stands (no code change; LOCK-027 unamended). Written rationale: the Stage-A
grid is a family of one-sided tests over nested threshold grids of monotone
statistics — as a cell's threshold tightens, its event subset is a refinement
of the looser cell's, and the test statistics are co-monotone in the underlying
edge. This is the canonical positive-regression-dependence (PRDS-on-each-null)
shape under which Benjamini–Yekutieli (2001, Thm 1.2) proves BH controls FDR at
the nominal level. The BY log(m) correction guards arbitrary dependence we do
not have and would cost real power on a frozen 19-year panel for no added
honesty. If a future grid mixes anti-correlated statistic families (e.g.
opposite-signed edges over disjoint event sets in one BH family), this
rationale must be revisited in a LOCK-027 amendment before that grid runs.

## Ruling 5 — 0.3: `regime_v0_1_0` — exempting note (stays in `current_paper`)

`regime_v0_1_0` remains in `models/registry.yaml:current_paper` as an
**infrastructure classifier**, validated under the LOCK-006 path
(HMM-likelihood improvement + LightGBM-AUC + HMM/LGB agreement — the metrics
recorded in the registry entry), NOT under the four-metric strategy ship rule,
which does not apply to it (it is a classifier, not a strategy; it holds no
trading authority and no capital). Its presence in `current_paper` is not a
precedent for any strategy entry: strategies enter only via the LOCK-030
am-001 operator squash-merge flow. No registry edit is required or authorized
by this ruling.

## Ruling 6 — ΔOI experimental family: keep, capped

`d_oi_net_1d` stays as ratified in LOCK-048 am-002 A1.7: ROLE experimental,
capped at ONE pre-registered campaign family. Recorded here only because the
plan's open-decisions ledger listed it.

## Conditions

1. No arming (GATE 4), no promotion, no paper/live (LOCK-029) authority is
   granted or implied.
2. Gate constants, book rosters, `liquid_priced` thresholds: unchanged.
3. Rulings 3 and 4 are documentation of existing behavior; any future change
   to DSR-N semantics or the FDR procedure requires a LOCK-035 / LOCK-027
   amendment respectively.

## Signatures

- Operator: Charles Lyding — RATIFIED by in-session direction, 2026-07-17
- Drafted by: build session 2026-07-16 (Claude, D55 seam), staged only.
