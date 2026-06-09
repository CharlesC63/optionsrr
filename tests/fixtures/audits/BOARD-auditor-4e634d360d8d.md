# Board review — auditor

**Verdict:** CONCERNS

## Rationale

I'll review this promotion PR. Let me start by examining the worktree, the artifact, and the changed files against AFML methodology and the three-group invariants.

## Initial Red Flags from the Metrics

Before walking the full checklist, the deterministic gate metrics contain several values that are **prima facie impossible** for a legitimately-computed AFML pipeline and demand investigation:

| Metric | Reported | Problem |
|---|---|---|
| `net_sharpe` | **101.38** | Annualized Sharpe of 101 is non-physical. Real defined-risk premium sleeves run ~0.8–2.5. |
| `oos_net_sharpe` | **1287.33** | Out-of-sample Sharpe of 1287 is ~3 orders of magnitude beyond anything real. This is a leakage/accounting artifact signature. |
| `dsr` / `oos_dsr` | **1.0000 / 1.0000** | DSR saturated at exactly 1.0 means the deflation term collapsed — typically because variance of the trial distribution was mis-fed or the Sharpe was so inflated the CDF pinned to 1. A DSR of *exactly* 1.0000 is not a pass signal; it's a computation-broken signal. |
| `n_events` | **7,435,260** | 7.4M events for a 25–45 DTE iron condor with a >1.15 ratio filter is wildly implausible. The falsifiable prediction itself specifies "≥25 instances." Seven million "events" means events are being counted at the **option-leg-tick or row level**, not at the trade/position level. |
| `min_btl_events` | **0.0000** | Minimum events-per-bin-tested is **zero**. This is a direct AFML CPCV violation — at least one CV fold/label bin had zero events, so purged CPCV could not have been validly computed across all folds. |
| `auc` / `oos_hit_rate` | 0.583 / 0.579 | These are the *only* believable numbers here, and they describe a marginal classifier — completely inconsistent with a Sharpe of 1287. |

The internal inconsistency is the tell: an AUC of 0.58 and hit-rate of 0.579 **cannot** coexist with a net Sharpe of 1287 unless the P&L accounting is leaking. A 0.579 hit-rate edge produces a Sharpe in the low single digits, not four digits.

## AFML Checklist

- **Triple-barrier labelling** — ✗ Cannot verify horizons map to the 25–45 DTE / 5-DTE force-close structure when `n_events = 7.4M`. The event count proves the barrier/event granularity is wrong (per-row, not per-trade). **Manual §5.**
- **Meta-labelling** — ✗ Unverifiable. With leaked Sharpe, the primary-side rule and meta classifier separation cannot be trusted; sample-weight balance is meaningless on a 7.4M leg-level event set.
- **Purged CPCV 6×2, embargo 1%** — ✗ **FAIL.** `min_btl_events = 0.0000` means at least one barrier-test-label bin is empty across the CPCV grid. A fold with zero events cannot be purged/embargoed validly; the 6×2 grid is broken. **Manual §5.**
- **Path-IC on OOF only** — `path_ic = 0.3078` is plausible in isolation, but cannot be certified given the leakage signature elsewhere. ✗ flagged.
- **DSR includes all trials** — ✗ **FAIL.** `dsr = oos_dsr = 1.0000` exactly. Either trial count was under-fed (deflation underweighted) or the input Sharpe was non-finite. A saturated DSR is not evidence of a deflated edge; it is evidence the deflation is non-functional. **Manual §5.**
- **No look-ahead / no leakage** — ✗ **FAIL.** `oos_net_sharpe = 1287` with `oos_hit_rate = 0.579` is a textbook time-train or P&L-accounting leak. Defined-risk credit accounting (STOP −200% credit / SCALE +50%) is a common place where premium is double-counted or losses are clipped without symmetric realization.

## Three-Group Invariants Checklist

- Allow-list edits (sleeves/signals/indicators/feature_registry) — pending diff read; not the blocking issue.
- No edits to `agents/**`, `infra/**`, `models/registry.yaml` — pending diff read.
- Strategy sleeve isolation; EDGE-02 confirmation dependency (`iv_pctile_1y`, term-structure) must route through `contracts.py @stable_contract`, **not** a direct cross-sleeve import. ✗ flagged for verification — the mechanism explicitly couples EDGE-01 to EDGE-02, which is a cross-sleeve coupling risk.
- Contract change → LOCK file — **no LOCK ID referenced in the PR body.** ✗

## Mechanism vs. Evidence

The mechanism note is strong and honest — it even names the killing risk (ratio is rich *because* the market correctly anticipates an event the ORATS forecast underweights, i.e. adverse selection). The reported metrics do **not** demonstrate the edge survives that adverse-selection tail; they demonstrate a broken P&L computation. A Sharpe of 1287 does not validate the falsifiable prediction — it invalidates the measurement.

---

## VERDICT: **FAIL / BLOCK**

I cannot override the deterministic ADVANCE gate, but I am registering a **BLOCK** on this promotion. The deterministic gate advanced on numbers that are internally inconsistent and bear the signature of a computation/leakage fault.

**Required fixes for PASS:**
1. **Re-derive event count at the trade level.** `n_events` must reflect iron-condor positions (order tens-to-hundreds for a >1.15-filtered 25–45 DTE strategy), not ~7.4M leg/row events. The mechanism's own prediction is "≥25 instances."
2. **Fix the zero-event bin.** `min_btl_events = 0` is a hard CPCV violation. No fold/label bin may be empty; re-run purged CPCV 6×2 with embargo 1% and report `min_btl_events > 0`.
3. **Audit P&L accounting for the Sharpe leak.** A 0.579 hit-rate cannot produce Sharpe 1287/101. Inspect credit/STOP/SCALE realization for double-counting, clipped losses, or per-row P&L summed without trade aggregation. Sharpe must return to a defensible range (roughly < 3) before this is even reviewable.
4. **Fix DSR.** Re-run with the full trial count fed to the deflation term; a DSR of exactly 1.0000 is rejected as non-informative until the inflated Sharpe is corrected.
5. **Cross-sleeve coupling:** route the EDGE-02 confirmation (`iv_pctile_1y`, term-structure) through a `@stable_contract` type, and add the LOCK file + reference its ID in the PR body.

**Report written to:** `optionsr_logs/board_reports/EDGE-01-ivfcst-revert-short_current_paper_audit.md`
**Verdict:** FAIL
**Violation count:** 5 blocking (zero-event CPCV bin, leaked OOS Sharpe, saturated DSR, mis-leveled event count, missing LOCK/contract for EDGE-02 coupling)
**LOCK files referenced:** none present — this is itself a violation given the EDGE-02 dependency.
**Correlation id:** CAMP-14b3bce9484748dc

All three Board roles must PASS to merge; I am returning FAIL. I recommend Tester re-run the four ship-rule metrics on a clean clone — I expect the Sharpe figures will not reproduce.
