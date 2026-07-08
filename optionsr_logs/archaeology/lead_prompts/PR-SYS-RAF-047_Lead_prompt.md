# PR-SYS-RAF-047 — RAF-full exhaustion system sleeve (H2)

**Branch:** `pr/sys-raf-047` off `main` (must include the same four ancestors as
SYS-WIRES-046; may run in parallel with it — disjoint files). Open as PR vs `main`. Do not
self-merge. **Template:** PR-SYS-SQUEEZE-043 (#154) conventions exactly. Quants scope.
**Source system:** RAF Pro deck (2021-08-28, on file): the extreme-exhaustion BUY
checklist — Green Ready + Green Aim + oscillator oversold (≤ −1.2) + buy arrow, with NO
squeeze present ("extreme exhaustion comes with extreme volatility — there will be no
squeeze, or a squeeze will just be ending").

## Hard rules
Same as SYS-WIRES-046, including: grid from day one `[50,55,60,65,70]`, prereg-grid
recording verified, the mandatory **reachability test** (a constructive textbook-setup
fixture — fresh Ready+Aim+arrow at f3 = −2.0 with squeeze_type 0 — MUST score ≥ 75), and
simultaneously-satisfiable components (they co-occur by construction in the deck's own
checklist; assert it in the fixture).

## The system (pre-registered — implement, don't optimize; long side only in v1)

### Score components (daily, per ticker; map to the ACTUAL ReadyAimFire sub-part names —
read `src/optionsr/indicators/tos/ready_aim_fire.py` first, never guess)
1. **exhaustion_sequence (weight 0.50):** the deck's escalation ladder — Ready present
   0.4; Ready+Aim 0.7; Ready+Aim+buy-arrow (FIRE +3 or the buy-arrow sub-part) 1.0;
   states latch within a 5-session window (a Ready four sessions before the arrow still
   counts — the deck's "Aim will repeat while the pattern is intact").
2. **oscillator_depth (weight 0.30):** 0 if the oscillator > −1.2; linear from −1.2 → 0.5
   to −2.4 → 1.0 (capped). Uses the same sub-part the ±1.2 OverboughtOversold param
   governs.
3. **no_squeeze (weight 0.20):** `SqueezeUltra.squeeze_type == 0` today → 1.0; squeeze
   ending (type > 0 yesterday, 0 today) → 1.0; else 0.

`system_score = 100·Σ(wᵢ·cᵢ)`.

### Spec.yaml
`system_id: raf_full` · `book: H2` · `dataset: system:raf_full` · grid `[50,55,60,65,70]`
· universe: 22-ETF chain universe · `expected_events_per_year: 15–60` · structures:
primary `debit_vertical` (deck: OTM call debit spread, buy ~Δ30 / sell ~Δ10, DTE 10–20
band, ≥3:1 reward profile noted as documentation) via the #155 configurable params,
alternate `long_call` · exit_policy documented from the deck (half at mean-reversion to
the 21 EMA; remainder toward +1 to +2 ATR) with the trader-agent-scope honesty note.

### Mechanism statement (refine, don't replace)
Sequential exhaustion patterns at oscillator extremes mark forced-flow depletion:
capitulating longs and margin-driven sellers finish transacting, and with no squeeze
(i.e., already-expanded volatility) the marginal seller is exhausted rather than coiling.
The reversion target is the re-accumulation zone (21 EMA). Losing side: capitulators
selling lows under constraint and late momentum shorts chasing an extended move. Persists
because forced selling recurs and catching it requires acting exactly when it is most
uncomfortable. Falsifiable: ≥30 triggered events with post-cost mean ≤ 0, or no better
than random-day same-structure entries.

## Deliverables, tests, smoke, acceptance
Identical structure to #154 + the #156 per-cell smoke reporting + the reachability test.
UNDERPOWERED/FAIL acceptable; surprising ADVANCE → Board scrutiny. PROGRESS.md section.
Out of scope: RAF-fast (H1 variant, later), sell-side mirror, formula tuning, mining,
dashboard.

**End of PR-SYS-RAF-047 handoff.**
