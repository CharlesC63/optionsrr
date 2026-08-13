# EXTERNAL TRADER-TOOL SURFACE PROTOCOL (ORATS dashboard et al.)

**STATUS: PROPOSAL — binds nothing until the operator ratifies; sessions
SHOULD follow it voluntarily meanwhile.** Drafted 2026-08-13 from the
three-wave ORATS exploration (assessment, grid mining, wave-3 tools);
sources: ORATS_TOOL_ASSESSMENT_2026-08-13.md,
ORATS_GRID_AND_TOOLS_SYNTHESIS_2026-08-13.md.

## The five rules

1. **Operator-run browser acts only.** External trader tools are never
   scripted, never called from the research path, never touched by the
   loop (LOCK-048: research reads the lake exclusively). A session may
   drive the browser only under a live operator directive, read-only
   toward the fund's record, and never presses order/trade/autotrade/save
   surfaces (LOCK-029 broker allowlist).
2. **No external statistic is ever evidence.** Sharpes, p-values, win
   rates, grid ranks, optimizer uplifts — vocabulary and cross-check
   material only. They enter no gate, no verdict, no config, no memo
   claim of edge. Same-vendor-data tools (ORATS dashboard vs our SMV
   lake) can cross-check IMPLEMENTATIONS, never confirm RESULTS.
3. **Search-derived ideas carry the searcher's multiplicity.** Anything
   inspired by a browsable ranking or optimizer menu charges the FULL
   underlying search universe at admission (grid: the per-family badge
   count, e.g. 1.65M; optimizer menu: ~450 effective trials/strategy;
   Trade Ideas: the underlying grid, not the visible rows). Worked
   template: the gatekeeper's Stage-1 arithmetic in
   ORATS_GRID_MINING_2026-08-13_raw.jsonl — at ship-rule SR*=1.0 a full
   grid charge exceeds the lake's span, so grid-TOP configs are
   inadmissible as direct candidates; only feature derivations (no
   trial) and mechanism-first re-derivations survive.
4. **Provenance blocks are mandatory and verbatim.** Every externally
   inspired candidate/feature carries the Stage-2 provenance template
   (source surface, view, capture file, date, selection history). A
   missing or edited field is an automatic rejection at review.
5. **Execution-adjacent surfaces are void for the fund.** Live trade
   feeds, scan-to-order bridges, autotrade toggles: the charter's
   operator-never-hand-picks-trades line makes their outputs unusable in
   the fund's record for any purpose. (The operator as a private trader
   is outside this protocol's scope — but nothing from that use enters
   the repo.)

## Recording template (per use)

- memo entry: surface + directive + capture files + what was concluded
- if a candidate results: the Stage-2 provenance block + deflation charge
- if a cross-check results: engines compared, tolerances, mark-basis
  notes, and the population each number describes
