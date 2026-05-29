# OptionsRR Project Handoff — 2026-05-29

**Audience:** Fresh Claude Code session (or any new agent) with no prior context. Read this end-to-end before doing anything. This is the canonical onboarding doc as of `main @ 78ad924` (PR #99 merged).

**Reader's goal after this doc:** Kick off **PR-VolSell-Theory-Rederive** (spec embedded in §10) with the hook-safe kickoff line in §11.

---

## 0. Repo + Environment

- **Repo:** `CharlesC63/optionsrr` (GitHub)
- **Local path:** `/Users/charleslyding/Documents/Projects/optionsrr/`
- **Branch:** `main` is the only long-lived branch. All work happens on `feature/*` or `chore/*` branches → PR → squash-merge → branch deleted.
- **Python:** 3.12.12 via `.venv/` (in-repo). Activate with `source .venv/bin/activate` or call `.venv/bin/python` directly. If `pip install` is needed after dependency churn, `.venv` may need a rebuild — heads-up only.
- **Machine:** Charles's MacBook Pro M3 Max (`2DA9DD60-BEA5-5E0B-ADCE-7F08517BAAC7`). Mac mini M4 also available (rarely used).
- **CI:** GitHub Actions. 9 status checks: `contract-compat`, `import_linter`, `lock_integrity`, `per_ticker_guard`, `pytest`, `registry_guard`, `ship-rule`, `trial_manifest_guard`, `universe_lock`. All must be green before merge. Auto-merge is **disabled** at the repo level — squash-merge manually via `gh pr merge <N> --squash --delete-branch`.

### Critical CLI tools

| Tool | Use |
|---|---|
| `gh` | All GitHub interaction (PRs, status checks, comments, merges). **Never** use a browser for GitHub. |
| `git` | Standard. `git push -u origin <branch>` for new branches. |
| `orats data ...` | ORATS CLI — options data. See `skills/user/orats-api/` for full reference. |
| `pc` | User's personal-computer CLI (file pushes Mac↔sandbox). Active device pre-selected. |

---

## 1. Project Identity

**OptionsRR** is a quantitative options-trading research platform. Goal: build, validate, and deploy autonomous options strategies with rigorous statistical gating (López de Prado AFML methodology).

**Core architecture (high level):**

- `src/optionsr/data/` — market-data layer. `marketstate/` is the unified provider (live ↔ historical with caching). ORATS for options; **NEVER Polygon/ThetaData** (those are deprecated paths; the user has banned them).
- `src/optionsr/signals/S_IV/` — IV signal layer. Contains the ORATS client. **Do not modify `ORATS_BASE_URL`** in `client.py` (deliberately frozen).
- `src/optionsr/strategies/strategy_NNN_*/` — strategy implementations. One folder per strategy.
- `feature_registry/strategy_charter/` — immutable charter cards defining each strategy's spec. **Charter amendments require `LOCK-NNN charter amendment per decision record` tagline in the commit.**
- `optionsr_logs/` — all research artifacts. Subdirs:
  - `decisions/` — LOCK-NNN.md decision records (immutable history).
  - `audits/` — parquet event logs from every diagnostic/gate run.
  - `memos/` — PR-level summary memos.
  - `policies/` — campaign-wide standing rules (e.g. `CAMPAIGN_STANDING_RULES.md`).
  - `strategy_NNN/` — per-strategy artifact dumps (gate JSONs, label parquets, REPORTs).
  - `handoffs/` — per-PR Lead prompts (this doc lives here). Most are stale/untracked; that's fine.

**Active strategies:**

- **Strategy 001 ("Cap-Rev"):** capacity-reversion. Mostly idle; not the current focus.
- **Strategy 005 ("Vol-Sell"):** volatility-selling via iron condors. **This is the entire current campaign.**

---

## 2. Standing Rules (verbatim from user — preserve forever)

These are explicit user directives accumulated over months. Violating any of them breaks trust.

### Commits & PRs

1. **NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code`** in any commit message or PR body.
2. **Per-PR approval gate.** User says "merge it" / "approved" / "squash-merge it" → then you merge. Never merge without explicit go-ahead.
3. **The 8-letter word starting with "promo"** (P-R-O-M-O-T-E) is BLOCKED by `.claude/hooks/ship-rule-check.sh`. Write **"advancement gate"** or **"LOCK-018 gate"** instead. The CI check `ship-rule` enforces this.
4. **Charter immutability.** Any commit touching `feature_registry/strategy_charter/` MUST contain the exact phrase `LOCK-NNN charter amendment per decision record` in the commit body. Enforced by `registry_guard` CI.
5. **STANDING RULE PR #95** (lives in `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md`): "any base-strategy parameter selection touches walk-forward validation before LOCK governance."

### Communication style

6. "You're writing too much" — be concise. Lead responses with status displays / tables, not preamble.
7. Always display **campaign progress table** at the end of every response.
8. No emojis unless the user explicitly asks.
9. Never use "scrape/scraping/crawl/crawling" — use "collect/extract/gather/fetch".

### Operational

10. **GitHub URLs → `gh` CLI**, never `browser_task`. The system reminder enforces this.
11. **Write PR Lead prompts to files** (sandbox + `pc push` to Mac), not inline in chat.
12. **AWS commands** must run in the user's real Terminal, not the sandbox.
13. "Forget the token rotation for now."
14. "Forget the automation for now" — no `schedule_cron`, no recurring tasks.
15. **Universe is "Option B":** Tier 1+2+3 ETFs (23 tickers) for the *full* training universe. LOCK-024 narrowed Strategy 005 to **SPY + QQQ + IWM** (3-ETF).
16. When the user's prompt is `~ %` they're in `$HOME`, not the repo. **Always prepend** `cd /Users/charleslyding/Documents/Projects/optionsrr &&` to any command for them.
17. ORATS for options data. Never substitute another provider.
18. "No I'm going to keep going like we did" — momentum mode. Don't pause to plan when the next step is obvious from the diagnostic ladder.

### Verbal labels

- "Vol-Sell" ≡ Strategy 005
- "AFML Gate" ≡ LOCK-018
- "Cap-Rev" ≡ Strategy 001

### Hook-safe kickoff

When asking the user to start a Claude Code session on a PR, use this exact template:

> Read and execute the file at `optionsr_logs/handoffs/PR-NAME_Lead_prompt.md` end-to-end now. Use the branch name specified in that file.

This phrasing avoids the `ship-rule` hook's banned word filter.

---

## 3. Strategy 005 ("Vol-Sell") Charter — As Locked Today

| Parameter | Value | Locked by |
|---|---|---|
| Structure | Short iron condor | charter |
| Universe | SPY + QQQ + IWM | LOCK-024 |
| `short_delta` | 0.30 | charter |
| `wing_delta` | **0.10** (frozen by theory-rederive) | LOCK-024 (will reconfirm via LOCK-025 if Outcome A) |
| `target_dte` | **45** | LOCK-024 (will reconfirm) |
| `dte_band` | (38, 52) | derived ±7d |
| `management_style` | **close_at_50pct** | LOCK-024 |
| `cost_bps` | 5.0 | charter |
| Signal bands | V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] | LOCK-023 amendment 004 |

**Signal logic (verbal):** Enter short condor when `iv30d / orFcst20d` exceeds the upper threshold (overpriced IV), exit on profit target (close_at_50pct = take 50% of max credit) or DTE expiry. ORATS provides the IV; the `orFcst20d` realized-vol forecast is also ORATS cores-only.

---

## 4. Diagnostic Ladder — Full Narrative

The campaign that culminated in today's DOUBLE-RED was a structured ladder of diagnostics, each one ruling something in or out. Here is what we learned at each step and why it shaped the next.

### 3.1 Feature-lag audit — RULED OUT

**Question:** Were features being leaked from the future into the labels?
**Method:** Audited every feature's timestamp vs label timestamp.
**Finding:** Clean. No look-ahead bias.
**Implication:** Whatever's wrong, it's not data leakage. Move on.

### 3.2 Primary-rule subset audit — RULED OUT

**Question:** Maybe the V/I/T band combination is too restrictive (over-fit subset of signal space)?
**Method:** Tested various subsets of the band rules on full universe.
**Finding:** Subsets didn't materially change the picture. The rule isn't the problem.
**Implication:** The rule fires *correctly*; the rule's edge itself is what's in question. Move to economics.

### 3.3 Iron-condor sim — exposed BASE-EDGE issue

**Question:** Forget the signal — does an iron condor on this universe even *have* edge?
**Method:** Simulated iron condors at structural params without any signal filter (always-on).
**Finding:** The base structure was barely profitable, sometimes negative, depending on params.
**Implication:** We can't validate a signal on top of a structure that itself doesn't earn. **The diagnostic ladder is now about base-strategy economics first, signal second.**

### 3.4 (= 3.5) Base-strategy edge audit — Outcome A (in-sample)

**Question:** Across structural parameters (wing delta, DTE, management), where does the base condor earn?
**Method:** Sweep — multiple wing_delta × DTE × management_style combos, no signal filter, in-sample.
**Finding:** Outcome A — found in-sample positive edge in a region of the parameter space.
**Implication:** Edge exists. Next: zoom in on management.

### 3.5 (= 3.6) Management-knob fine sweep — peak at close_at_30pct (in-sample)

**Question:** Within the winning region, what's the optimal management style?
**Method:** Fine sweep over `close_at_Npct` for N in [20, 25, 30, 35, 40, 50, 60, 70, 80].
**Finding:** Peak Sharpe at `close_at_30pct` in-sample. `close_at_50pct` was close (literature standard).
**Implication:** **STANDING RULE triggered (PR #95):** before declaring a winner, this must clear walk-forward validation. We did NOT just pick 30pct and move on.

### 3.6 (= 3.7) Wing-delta fine sweep — PARKED

Lower priority. Wing-delta at 0.10 came from Sinclair *Volatility Trading* (dealer-flow standard). Not the bottleneck; revisit only if theory-rederive fails on a known-good wing.

### 3.7 (= 3.8) Walk-forward validation — Outcome C, breach, LOCK-024 BLOCKED

**Question:** Does the in-sample peak hold out-of-sample under walk-forward CV?
**Method:** `walk_forward.py` — expanding window, 5 folds, single SPY/QQQ/IWM universe.
**Finding:** Outcome C — pooled OOS Sharpe didn't survive. Specifically the `f2` fold breached.
**Implication:** LOCK-024 (which would have promoted close_at_30pct) was BLOCKED. The fine-sweep peak was likely overfit. **This is exactly what walk-forward is for.**

### 3.8 (= 3.9) Walk-forward on EXPANDED universe (23 ETFs) — Outcome with pooled OOS Sharpe +1.16

**Question:** Was the f2 breach a sample-size problem? If we train on the full 23-ETF universe, does the structure earn out-of-sample?
**Method:** `run_walk_forward_expanded.py` — same walk-forward but on the full tier 1+2+3 universe.
**Finding:** Pooled OOS Sharpe of **+1.16**. Looked great on the surface.
**Implication:** Promising — but raw Sharpe is not a statistical gate. Time for the formal AFML advancement gate.

### 3.9 LOCK-018 Gate Re-run — DOUBLE-RED (PR #98, merged 1ec9c63)

The big one. Re-ran the LOCK-018 gate suite (DSR, PBO, bootstrap CI, CV consistency) on the locked Strategy 005 variant, with **dual label sets** (in-sample N=758, OOS N=543) and `n_trials=40` for DSR (penalizes the size of the grid search we did to find the variant).

| Hurdle | OOS (N=543) | In-sample (N=758) | Threshold | Verdict |
|---|---|---|---|---|
| **DSR p-value (n_trials=40)** | **0.6719** | **0.1183** | < 0.05 | **FAIL / FAIL** |
| PBO | 0.5000 | 0.5000 | < 0.5 | MARG / MARG |
| Bootstrap Sharpe LB | -0.053 | +0.923 | > 0 | MARG / PASS |
| CV consistency | 4/5, mean 3.51 | 5/5, mean 2.07 | ≥4/5 & >0.5 | PASS / PASS |

**Verdict: DOUBLE-RED.** The walk-forward result (+1.16 pooled OOS Sharpe) *survived* but the Deflated Sharpe Ratio (DSR) — which penalizes for the 40-variant grid search we did to find this configuration — says the result is **not statistically distinguishable from chance**. The bootstrap LB is also negative OOS.

**Implication:** Outcome D — L2/regime feature stack work is FROZEN. We cannot in good conscience add complexity (L2 features, regime classifiers, multi-agent layers) on top of a base that hasn't cleared statistical gating.

### Why we're doing one more PR (theory-rederive)

The grid-search DSR penalty is the killer. If we had picked our parameters from *theory* — not searched — the `n_trials` in DSR drops to 1, which dramatically reduces the deflation. The user's directive:

> Do ONE more PR — theory-driven re-derivation (Option B). Pick wing delta from dealer-flow heuristics (0.10 or 0.15), DTE from theta-decay literature (30 or 45), management fixed at 50% credit. Walk-forward single tuple on SPY/QQQ/IWM. Gate with n_trials=1.

This is **PR-VolSell-Theory-Rederive** — fully specified in §10 below.

---

## 5. LOCK Manifest (active decisions)

These are the immutable decision records that govern the campaign. Read the .md in `optionsr_logs/decisions/` for each.

| LOCK | Subject | Status |
|---|---|---|
| LOCK-012 | (older — see manifest) | merged |
| LOCK-014 | Charter restructure | merged |
| LOCK-015 | (collision file `LOCK-015 2.md` still untracked locally — inspect if needed) | merged |
| LOCK-016 | Phase 9 hold | resolved |
| LOCK-017 | (older) | merged |
| LOCK-018 | **AFML advancement gate** (the four-hurdle statistical battery) | active |
| LOCK-019 | Schema resolution | merged |
| LOCK-020 | Build-1 path | merged |
| LOCK-022 | (recent) | merged |
| LOCK-023 | Vol-Sell amendment 004 (band thresholds V/I/T) | active |
| **LOCK-024** | **Strategy 005 narrowed to SPY/QQQ/IWM, structural params locked at wing=0.10/DTE=45/close_at_50pct** | active |
| LOCK-025 | **GATED** — fires if PR-VolSell-Theory-Rederive returns Outcome A | pending |

The full manifest lives in `optionsr_logs/decisions/lock_manifest.txt`.

---

## 6. Recent PR Log

| # | Title | Outcome | SHA | Branch (deleted) |
|---|---|---|---|---|
| #93 | base-strategy edge audit (3.5) | merged | 31a522c | feature/.../base-edge-audit |
| #94 | (superseded by #98) | closed | — | feature/.../mgmt-knob-sweep |
| #95 | (superseded by #98) | closed | — | feature/.../wf-validation |
| #96 | (superseded by #98) | closed | — | feature/.../wf-expanded |
| **#97** | **LOCK-024 amendment (3-ETF, params locked)** | **merged** | **df90b10** | feature/vol-sell-lock-024-amendment-3etf |
| **#98** | **LOCK-018 Gate Re-run (DOUBLE-RED, superset of #94/#95/#96)** | **merged** | **1ec9c63** | feature/vol-sell-lock-018-gate-rerun |
| **#99** | **docs: backfill PROGRESS.md** | **merged** | **78ad924** | chore/restore-progress-md-pr94-98 |

PRs #94/#95/#96 were closed unmerged after we discovered #98 was the full superset (all their code rolled into one branch). Don't be confused by their "closed unmerged" status — their work *is* on main, via #98.

**Open PRs: 0.** Main is at **`78ad924`** as of this writing.

---

## 7. Repo Layout Cheat-Sheet

```
optionsrr/
├── src/optionsr/
│   ├── data/
│   │   ├── marketstate/       # unified provider, live+historical, cached
│   │   └── historical/        # ORATS backfill, cli, cache
│   ├── signals/
│   │   └── S_IV/              # IV signal layer (ORATS client lives here)
│   ├── strategies/
│   │   ├── strategy_001_cap_rev/
│   │   └── strategy_005_vrp_ic_index/
│   │       ├── __init__.py
│   │       ├── base_edge_sweep.py        # diagnostic 3.5
│   │       ├── lock_018_gate.py          # the four-hurdle battery (PR #98)
│   │       └── walk_forward.py           # walk-forward CV (PR #98)
│   └── ...
├── scripts/
│   └── strategy_005/
│       ├── run_lock_018_gate_rerun.py
│       ├── run_management_knob_sweep.py
│       ├── run_walk_forward_expanded.py
│       └── run_walk_forward_validation.py
├── tests/strategies/strategy_005/
│   ├── test_lock_018_gate.py
│   ├── test_management_knob_sweep.py
│   ├── test_walk_forward.py
│   └── test_walk_forward_expanded.py
├── feature_registry/
│   └── strategy_charter/      # immutable charters (LOCK-NNN tagline required)
├── optionsr_logs/
│   ├── decisions/             # LOCK-NNN.md (immutable)
│   ├── audits/                # parquet event/summary logs
│   ├── memos/                 # PR summaries
│   ├── policies/              # CAMPAIGN_STANDING_RULES.md
│   ├── handoffs/              # PR-NAME_Lead_prompt.md files (mostly stale, untracked)
│   └── strategy_005/
│       └── lock_018_rerun/    # PR #98 artifacts: REPORT.md, in_sample/, oos/, labels_*.parquet
├── .claude/
│   └── hooks/
│       └── ship-rule-check.sh # blocks the P-word
├── .venv/                     # Python 3.12.12
├── PROGRESS.md                # campaign log (restored by PR #99)
└── pyproject.toml
```

---

## 8. PROGRESS.md Convention

A running log file at the repo root. Each PR (and significant diagnostic decision) gets a dated entry. **Append-only** — never rewrite history. PR #99 restored 251 lines that had drifted between local and main.

Format per entry (loose):

```
## YYYY-MM-DD — PR #NN — Short Title

**Branch:** feature/...
**Outcome:** Merged/Closed/Outcome-X
**Key numbers:** Sharpe / DSR / PBO / etc.
**Implication:** What changed in the campaign.
```

---

## 9. Decision Tree After PR-VolSell-Theory-Rederive

Three possible outcomes from the theory-rederive run. Each has a pre-decided next step so we don't deliberate mid-campaign:

| Outcome | Definition | Next action |
|---|---|---|
| **A — Clean pass** | DSR p < 0.05 OOS *and* in-sample (n_trials=1), PBO < 0.5, bootstrap LB > 0 OOS, CV ≥ 4/5 | **Fire LOCK-025.** Move to L2/regime feature work (gated until now). |
| **B — Mixed (one MARG hurdle)** | Three hurdles pass, one is MARG (e.g. bootstrap LB barely negative) | User decides: amend LOCK-024 with a follow-up theory tweak, or accept and proceed cautiously. |
| **C / D — Fail** | Same shape as #98 DOUBLE-RED | **Deprecate Strategy 005.** Write LOCK-026 deprecation memo. Move research focus to Strategy 001 ("Cap-Rev") or a new candidate. |

---

## 10. EMBEDDED PR SPEC — PR-VolSell-Theory-Rederive_Lead_prompt.md

This is the next PR. Self-contained — Claude Code can kick off from this spec alone.

---

### PR-VolSell-Theory-Rederive — Lead Prompt

**Branch:** `feature/vol-sell-theory-rederive`

**Goal:** Re-derive Strategy 005's structural parameters from theory (not grid search). Validate the single resulting tuple via walk-forward + LOCK-018 gate with `n_trials=1` (no deflation penalty for search breadth).

**Theory-derived tuple (FROZEN — do not search, do not sweep):**

| Parameter | Value | Citation |
|---|---|---|
| `wing_delta` | 0.10 | Sinclair, *Volatility Trading* — dealer-flow standard for short condors |
| `target_dte` | 45 | Tasty Trade research — theta-decay sweet spot |
| `dte_band` | (38, 52) | ±7d symmetric around target |
| `management_style` | `close_at_50pct` | Sinclair / Tasty / Cohen literature consensus |
| `short_delta` | 0.30 | Unchanged from LOCK-024 |
| `cost_bps` | 5.0 | Unchanged |
| Universe | SPY + QQQ + IWM | LOCK-024 |
| Bands | V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] | LOCK-023 amendment 004 |

**Tasks (in order):**

1. **Create branch** `feature/vol-sell-theory-rederive` off latest `main`.
2. **Run walk-forward** on the single tuple above using `scripts/strategy_005/run_walk_forward_validation.py` (the SPY/QQQ/IWM variant, not expanded). Output to `optionsr_logs/strategy_005/theory_rederive/wf_*.parquet|.json`.
3. **Run LOCK-018 gate** using `scripts/strategy_005/run_lock_018_gate_rerun.py` with `--n-trials 1` flag (or equivalent — verify the script supports it; if not, add it in the same PR and write a test). Dual label sets (in-sample + OOS), same hurdles as PR #98:
   - DSR p < 0.05 (one-sided, `n_trials=1`)
   - PBO < 0.5
   - Bootstrap Sharpe LB > 0
   - CV consistency ≥ 4/5, mean > 0.5
4. **Write REPORT.md** at `optionsr_logs/strategy_005/theory_rederive/REPORT.md` with the verdict matrix (same shape as PR #98 REPORT).
5. **Decision memo** at `optionsr_logs/decisions/STRATEGY_005_THEORY_REDERIVE_2026-MM-DD.md` summarizing outcome and citing the next action from §9 of the project handoff.
6. **Update PROGRESS.md** with the dated entry.
7. **No charter changes** in this PR (LOCK-025 lives in a separate PR if Outcome A).

**Hurdles (Outcome decision):**

| Outcome | Trigger | What to do at end of PR |
|---|---|---|
| A | All 4 hurdles PASS on OOS (in-sample also passing) | REPORT marks Outcome A; campaign progresses to LOCK-025 in a follow-up PR. |
| B | 3 PASS, 1 MARG OOS | REPORT marks Outcome B; user decides next step. |
| C/D | Any FAIL OOS | REPORT marks Outcome C/D; campaign deprecates Strategy 005 in a follow-up PR. |

**Hard constraints:**

- `n_trials=1` is non-negotiable. The whole point of this PR is the no-search DSR computation.
- Do not modify `src/optionsr/signals/S_IV/client.py` `ORATS_BASE_URL`.
- Do not use Polygon or ThetaData.
- Commit messages must not contain `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do not use the 8-letter word starting with "promo" — say "advancement gate" or "LOCK-018 gate".
- All 9 CI checks must be green before requesting merge.
- Charter folder (`feature_registry/strategy_charter/`) is untouched in this PR.

**Done means:**

- Branch pushed to origin.
- PR opened against `main` via `gh pr create` with full body (verdict matrix, decision tree pointer).
- All 9 CI checks green.
- REPORT.md + decision memo + PROGRESS.md entry committed.
- PR awaiting user merge approval (do NOT merge — the user merges).

---

## 11. Hook-Safe Kickoff Line

Paste this into Claude Code in the repo root to start the next PR:

> Read and execute the file at `optionsr_logs/handoffs/PROJECT_HANDOFF_2026-05-29.md` end-to-end now. Use the branch name specified in §10 (`feature/vol-sell-theory-rederive`).

(Alternatively, if the dedicated PR file `optionsr_logs/handoffs/PR-VolSell-Theory-Rederive_Lead_prompt.md` is preferred as the kickoff target, reference that filename instead — same content embedded in §10.)

---

## 12. Open Local Items (not blockers)

- `optionsr_logs/decisions/LOCK-015 2.md` — macOS collision artifact, untracked. Inspect once and either delete or merge into `LOCK-015.md`. Low priority.
- ~45 stale handoff `.md` files in `optionsr_logs/handoffs/` — left untracked deliberately (user decision today). Convention going forward: keep handoffs untracked unless they're the canonical project handoff (this file).
- `.venv/` had ~350 macOS collision files (`Filename 2.py`) cleaned today. If `pip install` issues surface, rebuild `.venv` from `pyproject.toml`.

---

## 13. What NOT to Do (common pitfalls discovered this session)

1. **Don't trust local PR status alone.** PRs #94/#95/#96 looked "merged" locally because the user had merged them into a feature branch, but never clicked the GitHub merge button. Always verify with `gh pr view <N> --json state,mergeCommit`.
2. **Don't assume code is on main just because it's referenced in a Lead prompt.** Check `git log main --oneline | grep <feature>` before drafting downstream prompts that depend on it.
3. **Don't ask the user to run commands without `cd` to the repo.** They're frequently in `$HOME` when starting a new terminal.
4. **Don't search-and-replace parameter values without re-running walk-forward.** Per STANDING RULE PR #95.
5. **Don't add L2/regime features yet.** They're FROZEN until the base strategy clears a clean DSR. This is the entire point of the theory-rederive PR.

---

## 14. Quick-Reference Commands

```bash
# Always start a terminal session with:
cd /Users/charleslyding/Documents/Projects/optionsrr && git checkout main && git pull --ff-only origin main

# Check open PRs:
gh pr list --repo CharlesC63/optionsrr --state open

# Check PR status:
gh pr view <N> --repo CharlesC63/optionsrr --json mergeStateStatus,statusCheckRollup

# Merge a PR (after user approval):
gh pr merge <N> --repo CharlesC63/optionsrr --squash --delete-branch

# Run the walk-forward (SPY/QQQ/IWM, single tuple):
.venv/bin/python scripts/strategy_005/run_walk_forward_validation.py --help

# Run the LOCK-018 gate:
.venv/bin/python scripts/strategy_005/run_lock_018_gate_rerun.py --help

# ORATS sanity check:
orats data delayed-cores --ticker SPY --fields iv30d,orFcst20d,impliedMove
```

---

## 15. Final Note to the Reader

This campaign has been disciplined research, not feature-piling. Every PR ruled something in or out. The DOUBLE-RED on PR #98 is not a failure of the campaign — it's the gate working as designed. The theory-rederive is our last shot at clearing Strategy 005 with statistical rigor; if it fails, we deprecate honestly and move on.

The user values: rigor over speed, honest negative results over hopeful positive ones, written records over chat memory, and concise status displays over verbose explanations.

Now go execute §10.

— End of handoff —
