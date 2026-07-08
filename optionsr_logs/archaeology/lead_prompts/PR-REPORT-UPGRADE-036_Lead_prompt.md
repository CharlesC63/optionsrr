# PR-REPORT-UPGRADE-036 — Quant-grade research memo (lit + empirics + Board + charts)

**Branch:** `pr/report-upgrade-036`
**Base:** `main` (must include `d031e52` PR-AUTOROUTE-032)
**Open as PR vs `main`. Do not self-merge.**

**Audit-driven addendum (2026-06-09 smoke #3):** the report renders `minBTL events: 0.0` whenever `n_study=1` because `false_strategy_min_backtest_length` correctly returns 0 with no multiple-testing penalty. That is mathematically valid but visually misleading. In `src/optionsr/agents/research/reports.py`, when emitting the gate line, if `n_study <= 1` render `minBTL events: N/A (n_study=1)` instead of `0.0`. Add a unit test in `tests/agents/research/test_reports.py` covering both n_study=1 (renders N/A) and n_study>=2 (renders numeric).

---

## User-imposed hard rules (LOCK-aware)

- **NO `Co-Authored-By: Claude` and NO `🤖 Generated with Claude Code`** in any commit message, PR title, or PR body.
- Do **not** type the 8-letter word starting with "promo" in any commit/PR title or body — write "advancement gate" or "LOCK-N gate". This is enforced by `.claude/hooks/ship-rule-check.sh`.
- Do **not** modify the deterministic gate or any LOCK-pinned file. Reports.py is the ONLY production write site you change inside `research/`. The `auth.py`, `loop.py`, `board.py`, `cemetery.py`, `hypothesis.py`, `types.py` files may be **read-only** unless explicitly listed below.
- Do **not** introduce new top-level dependencies. `matplotlib` and `numpy` are already in `requirements*.txt` — use them.
- All file writes are local (no S3 / no network) — persistence is a future PR.
- Charts MUST render headlessly (`matplotlib.use("Agg")` at module top) — CI has no display.
- Branch must be clean before opening PR (`git status -sb` shows only `## pr/report-upgrade-036`).

## Why this PR

`reports.py` currently writes a thin template (~45 lines of markdown) that only echoes fields produced upstream. A reviewer (Charles) asked for a **professional quant memo** instead. Three layers are missing:

1. **Literature / precedent** — what published work supports or contradicts this mechanism; nearest cemetery entry; ex-ante prior strength.
2. **Empirical depth** — per-ticker breakdown, return distribution, equity curve, drawdown, Sharpe bootstrap CI, OOS-vs-IS coherence, cost sensitivity, capacity sketch.
3. **Critique** — the three-Opus Board verdicts should appear on **every** cycle (not only on gate-ADVANCE), so the auditor / tester / risk lenses sharpen FAIL/UNDERPOWERED/BLOCKED reports too.

Plus embedded charts (PNG, written next to the markdown) so the memo reads visual, not just numeric.

## Allow-list (files you MAY add or modify)

### MAY MODIFY
- `src/optionsr/agents/research/reports.py` — orchestrate the new memo layers
- `src/optionsr/agents/research/loop.py` — call Board on **every** cycle (see "Board-on-every-cycle" section below). Minimal, surgical edit.
- `src/optionsr/agents/research/__init__.py` — re-export new public names

### MAY CREATE (new files)
- `src/optionsr/agents/research/memo/__init__.py`
- `src/optionsr/agents/research/memo/literature.py` — `LiteratureAgent` (Claude Sonnet-4) — 1 prompt, ~120 LOC
- `src/optionsr/agents/research/memo/empirics.py` — pure-numpy/pandas analytics — ~300 LOC
- `src/optionsr/agents/research/memo/charts.py` — matplotlib chart writer — ~250 LOC
- `src/optionsr/agents/research/memo/critique.py` — wraps `run_board` with FAIL-aware framing — ~120 LOC
- `src/optionsr/agents/research/memo/composer.py` — composes the final memo markdown — ~250 LOC
- `tests/agents/research/memo/test_*.py` — unit tests for each module
- `tests/agents/research/test_reports_upgrade.py` — golden-snapshot for an end-to-end memo using a fake CampaignResult

### MUST NOT MODIFY
- `src/optionsr/agents/research/auth.py`
- `src/optionsr/agents/research/board.py` (you call its existing `run_board` — do not change its signature or behavior)
- `src/optionsr/agents/research/cemetery.py`
- `src/optionsr/agents/research/hypothesis.py`
- `src/optionsr/agents/research/types.py`
- `src/optionsr/agents/research/autoroute.py`
- `lib/afml/gates.py`
- Anything under `src/optionsr/sleeves/`, `src/optionsr/data/`, `src/optionsr/strategies/`

## Required public API (additions)

```python
# memo/empirics.py
@dataclass(frozen=True)
class EmpiricalSummary:
    per_ticker: dict[str, dict[str, float]]      # ticker -> {n, mean_pnl, hit_rate, sharpe}
    pnl_distribution: dict[str, float]           # mean, median, std, skew, kurt, min, max, p5, p95
    drawdown: dict[str, float]                   # max_dd, max_dd_duration_days, recovery_days
    sharpe_bootstrap_ci: tuple[float, float, float]  # (lo, point, hi) at 95%
    is_oos_coherence: dict[str, float]           # is_sharpe, oos_sharpe, ratio, sign_agreement
    cost_sensitivity: dict[float, float]         # cost_multiplier -> mean_pnl_after_costs
    capacity_sketch: dict[str, float]            # avg_contracts, peak_concurrent, est_capacity_usd
    nearest_cemetery: dict[str, str] | None      # signal_id, reason, sharpe, similarity_note

def compute_empirics(
    campaign: CampaignResult,
    cemetery_path: Path,
    *,
    cost_grid: tuple[float, ...] = (0.5, 1.0, 1.5, 2.0),
) -> EmpiricalSummary: ...

# memo/charts.py
def write_charts(
    out_dir: Path,
    campaign: CampaignResult,
    empirics: EmpiricalSummary,
    *,
    correlation_id: str,
) -> dict[str, Path]:
    """Returns {chart_name: relative_path}. Writes PNGs to out_dir.
    Required charts:
      - equity_curve.png      : cumulative pnl, IS + OOS overlaid
      - return_histogram.png  : per-event pnl histogram with KDE
      - drawdown.png          : underwater plot
      - per_ticker_bar.png    : mean pnl by ticker, error bars = std/sqrt(n)
      - cost_sensitivity.png  : pnl vs cost_multiplier line plot
    All charts:
      - matplotlib.use("Agg") at module top (no GUI)
      - figsize=(7, 4), dpi=110
      - title + axis labels, no smiley/emoji
      - savefig(..., bbox_inches="tight")
    """

# memo/literature.py
@dataclass(frozen=True)
class LiteratureNote:
    prior_strength: str                  # "weak" | "moderate" | "strong"
    supporting_refs: list[str]           # 1-line citations (author year, claim)
    contradicting_refs: list[str]
    analogs: list[str]                   # nearest published edges
    ex_ante_summary: str                 # 1 paragraph

class LiteratureAgent:
    def __init__(self, client_factory: Callable[[], Anthropic] | None = None,
                 model: str = "claude-sonnet-4-5"): ...
    def summarize(self, hypothesis: Hypothesis) -> LiteratureNote:
        """Single Claude call. Prompt the model to ground each claim in
        published work it can name. If it has nothing solid, return weak prior
        and an empty refs list -- never fabricate citations."""

# memo/critique.py
@dataclass(frozen=True)
class CritiqueBundle:
    board: BoardOutcome | None           # None only if Board genuinely cannot run (e.g. no campaign data)
    framing: str                         # "gate-advance" | "gate-fail" | "underpowered" | "blocked"

def run_critique(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    gate: GateOutcome | None,
    empirics: EmpiricalSummary | None,
    reviewers: Mapping[str, BoardReviewer],
) -> CritiqueBundle:
    """Run the existing Board (board.run_board) with a context that includes
    the gate verdict + empirics summary, and a framing hint telling the
    reviewers this is a {fail|advance|underpowered|blocked} cycle. Reviewers
    must still write independent verdicts; framing only orients them.
    Reuse board.run_board verbatim -- do NOT reimplement Board logic."""

# memo/composer.py
def compose_memo(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    gate: GateOutcome | None,
    empirics: EmpiricalSummary | None,
    charts: dict[str, Path] | None,
    literature: LiteratureNote | None,
    critique: CritiqueBundle | None,
    outcome: str,
    correlation_id: str,
    now: datetime,
) -> str:
    """Returns the full memo markdown string. See 'Required memo layout' below."""
```

## Required memo layout (the markdown the composer emits)

The memo MUST have these sections, in this order, with these exact H2 titles:

```
# Edge memo — <edge_id>

**Written:** <iso>
**Correlation id:** <cid>
**Hypothesis:** <hid>  ·  **Sleeve:** <sleeve>
**Outcome:** <one-line outcome>

## Executive summary
<3-5 sentences. What the edge claims, what the gate said, what we recommend
next (more data / cemetery / paper / hold). Composer writes this from the
inputs -- no LLM call.>

## 1. Hypothesis & mechanism
<full mechanism text from hypothesis.mechanism, unchanged>

## 2. Literature & prior
<LiteratureNote rendering: prior strength + supporting / contradicting refs +
analogs + ex_ante_summary. If LiteratureNote is None or weak with no refs,
print "Prior: weak. No published references located." and continue -- never
invent citations.>

## 3. Edge spec
<trigger / confirmation / structure / stops / sample_target table>

## 4. Deterministic gate
<gate verdict + metrics table + interpretation paragraph from composer
(template, no LLM). Include LOCK references the gate cited.>

## 5. Empirical analysis
### 5.1 PnL distribution
<table: mean, median, std, skew, kurt, min, max, p5, p95>
![Return histogram](./<cid>/return_histogram.png)
### 5.2 Equity curve & drawdown
![Equity curve](./<cid>/equity_curve.png)
![Drawdown](./<cid>/drawdown.png)
<table: max_dd, max_dd_duration_days, recovery_days>
### 5.3 Per-ticker breakdown
![Per ticker](./<cid>/per_ticker_bar.png)
<table: ticker | n | mean_pnl | hit_rate | sharpe>
### 5.4 IS vs OOS coherence
<table: is_sharpe, oos_sharpe, ratio, sign_agreement> + 1-paragraph reading.
### 5.5 Cost sensitivity
![Cost sensitivity](./<cid>/cost_sensitivity.png)
<table: cost_multiplier | mean_pnl_after_costs>
### 5.6 Capacity sketch
<table: avg_contracts, peak_concurrent, est_capacity_usd>

## 6. Sharpe bootstrap CI
<single line: 95% CI = (lo, point, hi); n_bootstrap = 1000; method = stationary
block, block_size = sqrt(n) >

## 7. Nearest cemetery analog
<if empirics.nearest_cemetery is not None: signal_id, retirement_reason,
final_sharpe_252d, 1-line similarity note. If None: "No comparable cemetery
entry within similarity threshold.">

## 8. Board critique
### 8.1 Auditor — <verdict>
<verbatim auditor verdict text>
### 8.2 Tester — <verdict>
<verbatim tester verdict text>
### 8.3 Risk — <verdict>
<verbatim risk verdict text>
<If critique.board is None: "Board did not run: <reason>." -- never fabricate.>

## 9. Calibration & next step
<deterministic from outcome bucket: cemeteried / paper / blocked / underpowered.
Same legal-text calibration note that exists in today's writer is preserved.>

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
```

## Wiring changes (the ONLY edits outside memo/)

### `reports.py`
Refactor `write_edge_report` to delegate to `compose_memo`. Keep the public signature **unchanged**:

```python
def write_edge_report(
    reports_dir: Path,
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
    board: BoardOutcome | None,           # kept for back-compat; ignored if critique injected
    outcome: str,
    correlation_id: str,
    now: datetime | None = None,
    # NEW (all default None for back-compat):
    cemetery_path: Path | None = None,
    literature_agent: LiteratureAgent | None = None,
    board_reviewers: Mapping[str, BoardReviewer] | None = None,
    chart_dir: Path | None = None,
    cost_grid: tuple[float, ...] = (0.5, 1.0, 1.5, 2.0),
) -> Path: ...
```

If `cemetery_path` is None → skip nearest-analog lookup, print "(not computed)".
If `literature_agent` is None → emit "Prior: not requested." in §2.
If `board_reviewers` is None → emit "Board: not requested." in §8.
If `chart_dir` is None → skip §5 chart embedding (still emit tables).

This preserves existing call sites (they get the old thin output) until the loop is updated. **Existing tests must still pass unchanged.**

### `loop.py`
**Board-on-every-cycle.** Today Board only runs when the gate ADVANCEs. Change `run_cycle` to also call Board on FAIL / UNDERPOWERED / BLOCKED **only when `cfg.board_on_every_cycle is True`**. Default `False` → zero behavior change for existing callers. The smoke harness (and tests) opt in by setting `LoopConfig(board_on_every_cycle=True, ...)`. Add the field to `LoopConfig` with default `False`. No new dependencies on `lib/afml`.

Document this in the existing `LoopConfig` docstring. Do NOT change the gate, the cemetery write, the discovery_inbox write, or the promotion path.

### `__init__.py`
Re-export: `LiteratureAgent`, `LiteratureNote`, `EmpiricalSummary`, `CritiqueBundle`, `compute_empirics`, `write_charts`, `run_critique`, `compose_memo`.

## Tests (all must pass)

- `tests/agents/research/memo/test_empirics.py` — feed synthetic `CampaignResult` (50 events, 3 tickers, known distribution) → assert per-ticker counts, drawdown calc, bootstrap CI bracket, cost-sensitivity monotonicity. Hermetic, no I/O.
- `tests/agents/research/memo/test_charts.py` — call `write_charts` to a `tmp_path` → assert 5 PNGs exist, each > 1 KB, all use `Agg` backend. No content assertion.
- `tests/agents/research/memo/test_literature.py` — inject a stub `LiteratureAgent` that returns a fixed `LiteratureNote` → assert no network call, returns the stub.
- `tests/agents/research/memo/test_critique.py` — inject a stub Board → assert `run_critique` calls `board.run_board` with the right framing string per outcome bucket.
- `tests/agents/research/memo/test_composer.py` — feed full inputs → snapshot-test the memo markdown against `tests/agents/research/memo/snapshots/full_memo.md`. Snapshot must include all 9 sections.
- `tests/agents/research/test_reports_upgrade.py` — call `write_edge_report` with all new kwargs set → file exists, all 9 H2 sections present, chart PNGs exist.
- `tests/agents/research/test_reports.py` — **existing tests MUST still pass without modification.** Back-compat is non-negotiable.

## Verification you must run before opening the PR

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
PYTHONPATH=src .venv/bin/python3.12 -m pytest tests/agents/research/ -q
PYTHONPATH=src .venv/bin/python3.12 -m pytest tests/ -q --ignore=tests/integration -x
ruff check src/optionsr/agents/research/ tests/agents/research/
ruff format --check src/optionsr/agents/research/ tests/agents/research/
.venv/bin/python3.12 -m import_linter --config importlinter.toml
```

All five must be green. CI repeats them; do not push if any fails locally.

Also run a **manual visual smoke** of the composer to confirm a chart renders:

```bash
PYTHONPATH=src .venv/bin/python3.12 - <<'PY'
import tempfile, pathlib
from datetime import datetime, UTC
from optionsr.agents.research.types import Hypothesis, CampaignResult, GateOutcome
from optionsr.agents.research import write_edge_report
# build a fake CampaignResult with deterministic data; call write_edge_report;
# print the path; open the PNGs and confirm they have non-zero size.
PY
```

Include the PNG sizes (one line each) in the PR body.

## Commit + PR discipline

- Single feature commit titled: `feat(research): quant-grade memo writer with charts + Board-every-cycle (PR-REPORT-UPGRADE-036)`
- Body sections: **What / Why / How / Verification**. No robot signatures. No 8-letter "promo*" word.
- Body MUST include: file count + lines added/removed, the `pytest -q` summary, ruff + import-linter result, list of the 5 PNG filenames produced by the visual smoke with their sizes.
- Push branch, open PR vs `main`, do **not** self-merge.
- If CI is BEHIND main, rebase (do not merge) onto latest main, re-run tests locally, force-push with lease.
- Report the PR URL + CI state in your final message. Stop. Charles merges.

## What "done" looks like

A `git diff main` showing: 1 modified `reports.py` (now ~80 LOC orchestrator), 1 modified `loop.py` (one new field + one new branch ~10 LOC), 1 modified `__init__.py`, the 6 new `memo/*.py` files (~1100 LOC total), the 7 test files, the snapshot directory, and one new test fixture under `tests/agents/research/memo/fixtures/`. No edits anywhere else. All CI green. PR open vs main. Final message to Charles names the PR URL, the CI summary, and the 5 chart filenames with sizes.

Stop after the PR is open. Charles decides when to merge.
