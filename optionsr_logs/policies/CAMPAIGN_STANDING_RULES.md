# Campaign Standing Rules

Persistent procedural rules accumulated across the Strategy 005 campaign and
its successors. Each rule is dated to its originating PR. Rules here are
binding for all subsequent PRs unless explicitly superseded by a later
dated rule.

---

## Walk-forward gate (post-PR-#94)

**Effective:** PR-VolSell-Walk-Forward-Validation (diagnostic 3.8), 2026-05-26.

Any base-strategy parameter selection touches walk-forward validation before
LOCK governance. No charter amendment may lock structural parameters without
an Outcome A or Outcome B walk-forward pass on record.

**Rationale:** PRs #93 and #94 evaluated 37 structural-grid variants on a
single 4.5-year window. In-sample Sharpe numbers from that grid are not
defensible as forward-expectation Sharpes without an OOS replay on
disjoint time windows.

**Scope:** applies to any LOCK that pins a structural parameter (wing delta,
DTE band, short delta, management style, cost assumption, band thresholds).
Does NOT apply to data-engineering LOCKs (universe, ingest paths) or to
runtime-config LOCKs that do not affect strategy PnL.
