# PR-I: Phase 8 label generator (`pipeline/labels.py`)

**Branch**: `feat/phase8-label-generator` (flat, no extra slashes)
**Base**: `main` (must be at or after PR-H merge — verify with `git log --oneline -1`)
**Source of truth**: `docs/design/phase8.md` §3.2 (label Parquet schema), §5 (label generator spec)
**Sibling lib**: `src/optionsr/lib/afml/labels.py` — `triple_barrier_labels(...)` (the wrapper target)

---

## 0. Pre-flight (must all be green BEFORE touching code)

```bash
git checkout main
git pull --ff-only origin main
git log --oneline -1                              # expect PR-H squash commit
uv sync --extra dev
uv run pytest -q                                  # baseline: 636+ passed (after PR-H lands)
uv run lint-imports                               # expect 5 contracts kept, 0 broken
```

If `pytest` cannot import `vcr`, see PROGRESS.md PR-G entry — fix is `uv python pin 3.12 && rm -rf .venv && uv sync --extra dev`. `.python-version` is gitignored intentionally (per-developer).

Branch off only when pre-flight is clean:

```bash
git checkout -b feat/phase8-label-generator
```

---

## 1. Scope summary

Phase-8 PR-I, per phase8.md §11. Adds the label generator (`pipeline/labels.py`) — the third sleeve of the pipeline package after PR-G's models and PR-H's backfill harness.

### What this PR DOES

- Implements `generate_labels(...)` in `src/optionsr/pipeline/labels.py` — a thin wrapper around `lib/afml/labels.triple_barrier_labels` that adapts the in-lib output to the §3.2 Parquet schema and writes via the existing per-ticker writer.
- Adds `LabelsReport` Pydantic model (this PR-I lands it, NOT PR-G — phase8.md §5 doesn't define the report shape; we ship a minimal one and let PR-J / PR-K extend if needed).
- Adds 6 test anchors per phase8.md §5.4 plus 2 wrapper-adapter tests for the lib↔Parquet conversion seams.
- Removes the `NotImplementedError("lands in PR-I")` stub.

### What this PR does NOT do

- No stitch logic (PR-J).
- No walk-forward (PR-K).
- No ship metrics (PR-L).
- No new sleeves, no CLI changes (PR-M / PR-N).
- No new vendor — `close` comes from the **same UW spot-exposures replay snapshots** S_FLOW already uses (§5.2).
- No live API calls anywhere, including tests.

---

## 2. The AFML lib signature drift — resolved up front

**phase8.md §5.1 sketches the call as**:
```python
triple_barrier_labels(close=..., events=..., pt_sl=(pt_sigma, sl_sigma), num_bars=..., min_ret=0.0)
```

**The actual `src/optionsr/lib/afml/labels.py` signature is**:
```python
def triple_barrier_labels(
    events: pd.DataFrame,      # must have `close` column + monotonic index
    pt: float = 1.25,
    sl: float = 1.0,
    vert: int = 20,            # BARS, not seconds
    vol: pd.Series | None = None,
) -> pd.DataFrame:             # cols: label, ret, barrier, t_exit
```

This is the same paraphrase-vs-transcribe drift PR-G caught. **The lib API wins; PR-I adapts.** Six adaptation points the wrapper must handle:

| §5.1 sketch / §3.2 schema | Lib reality | Adapter logic |
|---|---|---|
| `close=` (separate Series) | `events.close` column | Build `events_with_close` by joining `events` against `close.reindex(events.as_of)` |
| `pt_sl=(pt_sigma, sl_sigma)` tuple | `pt: float, sl: float` separate | Pass as `pt=pt_sigma, sl=sl_sigma` |
| `num_bars=...` from `horizon: timedelta` | `vert: int` in bars | Compute `vert = int(horizon.total_seconds() / bar_seconds)` where `bar_seconds = (close.index[1] - close.index[0]).total_seconds()` |
| `min_ret=0.0` | Not in lib | Drop — lib doesn't expose it |
| Output: `pt_touch`, `sl_touch`, `meta_ret` (§3.2) | Lib: `label, ret, barrier, t_exit` | See §3.2 mapping below |
| Output: `t1` timestamp (§3.2) | Lib: `t_exit` int offset | `t1 = close.index[event_position + t_exit]` |

### §3.2 column → lib column mapping (in the wrapper)

```python
result = pd.DataFrame({
    "ticker":   ticker,                                          # constant
    "as_of":    events.as_of.values,                             # passthrough
    "t1":       close.index.values[event_positions + lib_out.t_exit.values],
    "label":    lib_out.label.astype("int8"),                    # already in {-1, 0, +1}
    "pt_touch": np.where(lib_out.barrier == "pt", lib_out.ret, np.nan),
    "sl_touch": np.where(lib_out.barrier == "sl", lib_out.ret, np.nan),
    "meta_ret": lib_out.ret.astype("float64"),                   # always defined per §3.2
    "sigma_t":  sigma.values,                                    # computed pre-call
    "h_seconds": int(horizon.total_seconds()),                   # constant per call
    "label_name": label_name,                                    # constant per call
})
```

`event_positions` = `close.index.get_indexer(events.as_of)` — the integer positions of event times in the close-index. Look-ahead guard (§5.3 #3) must run BEFORE this, so every position is in range.

`label_name` is a required argument to `generate_labels(...)` — caller passes the exact partition name (e.g. `"tb_h30m_tp1.5sigma_sl1.0sigma"`); the wrapper does not synthesize it. This keeps the wrapper free of name-generation policy.

---

## 3. Files to create / edit

### 3.1 `src/optionsr/pipeline/labels.py` (replaces stub)

```python
"""Phase-8 label generator (PR-I) — triple-barrier labels on UW spot price.

Thin wrapper around ``lib/afml/labels.triple_barrier_labels`` that adapts
the lib output to the §3.2 Parquet schema and writes via the per-ticker
writer.  See ``docs/design/phase8.md`` §3.2 and §5 for the contract.
"""

from __future__ import annotations

import datetime as dt
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from optionsr.io.per_ticker_writer import write_per_ticker
from optionsr.lib.afml.labels import triple_barrier_labels

logger = logging.getLogger(__name__)


# ---- LabelsReport ---------------------------------------------------------


class LabelsReport(BaseModel):
    """Return type of ``generate_labels``.

    Not specified in phase8.md §5 — this PR-I lands a minimal shape;
    extend in PR-J/PR-K if stitch or walk-forward need more diagnostics.
    """

    model_config = ConfigDict(arbitrary_types_allowed=False)  # only scalars

    ticker: str
    label_name: str
    n_events_in: int = Field(ge=0)
    n_events_after_horizon_drop: int = Field(ge=0)
    n_labels_written: int = Field(ge=0)
    n_pt: int = Field(ge=0)
    n_sl: int = Field(ge=0)
    n_vert: int = Field(ge=0)
    horizon_seconds: int = Field(ge=1)
    pt_sigma: float = Field(gt=0.0)
    sl_sigma: float = Field(gt=0.0)
    sigma_window: int = Field(ge=2)
    elapsed_seconds: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _counts_balance(self) -> "LabelsReport":
        if self.n_pt + self.n_sl + self.n_vert != self.n_labels_written:
            raise ValueError(
                "n_pt + n_sl + n_vert must equal n_labels_written "
                f"(got {self.n_pt}+{self.n_sl}+{self.n_vert} != "
                f"{self.n_labels_written})"
            )
        if self.n_labels_written > self.n_events_in:
            raise ValueError("n_labels_written cannot exceed n_events_in")
        return self


# ---- Public API ----------------------------------------------------------


def generate_labels(
    *,
    ticker: str,
    events: pd.DataFrame,           # cols: as_of (UTC), close (float)
    horizon: dt.timedelta,
    pt_sigma: float,
    sl_sigma: float,
    sigma_window: int,
    label_name: str,
    labels_root: Path,
) -> LabelsReport:
    """Generate §3.2 triple-barrier labels and write to per-ticker Parquet.

    See ``docs/design/phase8.md`` §5 for spec, §5.3 for hard guards.
    """
    # ... see §4 below for the implementation outline
```

The implementation follows the seven-step recipe in §4 of this handoff.

### 3.2 `src/optionsr/pipeline/__init__.py` — add `LabelsReport` to re-exports

Add `LabelsReport` to the import list and `__all__`. The other 9 model classes from PR-G stay as-is.

### 3.3 `tests/pipeline/test_labels.py` (new, ~280 LOC)

Implements all 6 §5.4 anchors plus 2 adapter-seam tests:

| # | Test | What it pins |
|---|------|--------------|
| 1 | `test_triple_barrier_synthetic_up` | flat then +3σ at t+10min → `label == +1`, `pt_touch ≈ +0.03`, `t1` = touch bar |
| 2 | `test_triple_barrier_synthetic_down` | flat then -3σ → `label == -1`, `sl_touch ≈ -0.03` |
| 3 | `test_triple_barrier_vertical_only` | flat throughout → `label == 0`, `pt_touch` NaN, `sl_touch` NaN, `meta_ret ≈ 0` |
| 4 | `test_label_drops_events_past_horizon_edge` | last event has no future bars → dropped with log; Parquet has N-1 rows |
| 5 | `test_label_rejects_unsorted_events` | `pytest.raises(ValueError, match="sorted")` |
| 6 | `test_label_partition_layout` | files land at `{labels_root}/labels/{label_name}/ticker={TICKER}/asof_date=YYYY-MM-DD/part-HHMMSS.parquet` |
| 7 (adapter) | `test_wrapper_converts_t_exit_to_t1_timestamp` | lib returns `t_exit=5`; wrapper resolves to correct timestamp from close index |
| 8 (adapter) | `test_wrapper_drops_min_ret_arg_gracefully` | `min_ret` is in §5.1 sketch but not lib; wrapper does not pass it; pin behavior |

### 3.4 `tests/pipeline/test_stubs.py` — remove `labels` from the stub-raises list

The stub-raises test in PR-G covers 5 stubs. Drop the `labels` entry now that the stub is replaced. Update the parametrize list from 5 entries to 4.

---

## 4. Implementation outline (`generate_labels` body)

```
Step 1: Hard guards (§5.3) — fail fast with clear messages
  - Assert events sorted ASC by as_of           → ValueError("events must be sorted by as_of ascending")
  - Assert events.as_of is tz-aware UTC          → ValueError("events.as_of must be tz-aware UTC")
  - Assert close.index is tz-aware UTC           → ValueError("close index must be tz-aware UTC")
  - Assert pt_sigma > 0 and sl_sigma > 0         → ValueError
  - Assert horizon > 0                           → ValueError
  - Assert sigma_window >= 2                     → ValueError

Step 2: Reconstruct close Series from events
  - The lib expects events with a `close` column + monotonic index
  - In our caller pattern, `events` is (as_of, close) tuples
  - Build `close = events.set_index("as_of")["close"].sort_index()`

Step 3: Compute sigma_t (§5.1 step 1)
  - sigma = close.pct_change().ewm(span=sigma_window).std()
  - Drop the first NaN row (no return defined)

Step 4: Look-ahead drop (§5.3 #3)
  - max_bar = close.index.max()
  - keep_mask = events.as_of + horizon <= max_bar
  - n_dropped = (~keep_mask).sum()
  - if n_dropped > 0: logger.info("Dropped %d events past horizon edge", n_dropped)
  - events = events[keep_mask].copy()

Step 5: Compute vert (bars) from horizon (seconds)
  - bar_seconds = int((close.index[1] - close.index[0]).total_seconds())
  - vert = max(1, int(horizon.total_seconds() / bar_seconds))
  - Note: bar_seconds is computed from the FIRST gap — for non-uniform indices the
    lib's `t_exit` semantics still work (it walks the path bar-by-bar), but
    `vert` becomes "approximately N bars," and the §3.2 `h_seconds` field still
    records the requested horizon in seconds, not the rounded bar count.

Step 6: Call the lib
  - events_with_close = events.set_index("as_of").join(close.rename("close"), how="left")
  - lib_out = triple_barrier_labels(
        events=events_with_close,
        pt=pt_sigma,
        sl=sl_sigma,
        vert=vert,
        vol=sigma.reindex(events_with_close.index),
    )

Step 7: Adapt to §3.2 schema + write
  - event_positions = close.index.get_indexer(events_with_close.index)
  - result = build the §3.2 DataFrame per the mapping table in §2
  - write_per_ticker(
        df=result,
        root=labels_root,
        sleeve="labels",
        feature=label_name,         # writer's "feature" axis = our label_name
        ticker=ticker,
    )
  - Build LabelsReport with counts: n_pt = (label == 1).sum(), etc.
  - return LabelsReport(...)
```

---

## 5. Hard guards (transcribed from phase8.md §5.3, in implementation order)

1. **Sorted events**: `events.as_of.is_monotonic_increasing` must be `True`. Otherwise the triple-barrier path-walk assumes monotonic time and produces garbage. Raise `ValueError("events must be sorted by as_of ascending")`.
2. **tz-aware UTC**: every `events.as_of` AND every `close.index` value must be tz-aware UTC. Re-use the same `_require_utc` helper pattern from `pipeline/models.py` if convenient (do NOT import the private function; copy the 5-line check into a new helper at the top of `labels.py` to keep models.py's surface stable).
3. **No look-ahead**: drop every event where `as_of + horizon > close.index.max()`. Log the drop count at INFO level. Without this, t1 silently clamps to the last bar = label leak.
4. **Barrier params positive**: `pt_sigma > 0` and `sl_sigma > 0`. Zero or negative is a typo.
5. **Horizon positive**: `horizon.total_seconds() > 0`.
6. **sigma_window sane**: `sigma_window >= 2`. EWM std with span 1 is undefined.

---

## 6. Test fixtures — keep deterministic, NO live data

Phase-8 PoC label tests use synthetic close series, not UW replay snapshots. This keeps test execution under 5s and avoids cassette maintenance.

```python
import pandas as pd
import datetime as dt

UTC = dt.timezone.utc

def _flat_then_jump(jump_at_idx: int, jump_pct: float, n: int = 60):
    """Build a 60-bar 1-minute UTC index, all 100.0 except a jump at `jump_at_idx`."""
    idx = pd.date_range("2026-01-01T14:30:00Z", periods=n, freq="1min", tz=UTC)
    close = pd.Series([100.0] * n, index=idx)
    close.iloc[jump_at_idx:] *= (1.0 + jump_pct)
    return close

# For the up-jump test: jump_pct=+0.03, jump_at_idx=10, single event at idx 0
# Expected: pt barrier hit at idx 10, label=+1, pt_touch≈+0.03, t1=idx[10]
```

`sigma` for tests is pinned (e.g. `0.01`) by passing a manual `vol` series rather than relying on the EWM default — this de-couples test brittleness from sigma_window choice.

---

## 7. Verifier suite — must pass BEFORE asking to push

```bash
uv run ruff check src/optionsr/pipeline/labels.py tests/pipeline/test_labels.py
uv run ruff format --check src/optionsr/pipeline/labels.py tests/pipeline/test_labels.py
uv run pytest tests/pipeline/test_labels.py -v          # expect 8 passed
uv run pytest tests/pipeline -v                          # expect 26 passed (was 18 in PR-G + PR-H delta)
uv run pytest -q                                         # baseline + delta
uv run lint-imports                                      # expect 5 contracts kept (unchanged from PR-G)
```

Expected test count delta: **+7 net** (8 new in test_labels.py, -1 from test_stubs.py parametrize reduction).

---

## 8. Files staged for commit

Exactly these paths — no others, no force-add of gitignored files:

```
src/optionsr/pipeline/__init__.py            # add LabelsReport export
src/optionsr/pipeline/labels.py              # full implementation (replaces stub)
tests/pipeline/test_labels.py                # new (~280 LOC)
tests/pipeline/test_stubs.py                 # drop labels from parametrize
PROGRESS.md                                  # PR-I entry per §10 of this handoff
```

Do NOT stage:
- `.python-version` (gitignored — see PR-G PROGRESS.md note)
- Pre-existing formatter drift on the ~32 files Claude doesn't own
- Any macOS Finder duplicate (`... 2.py` paths)

---

## 9. Planned commit message

```
feat(pipeline): PR-I — Phase 8 label generator

- Implement src/optionsr/pipeline/labels.py: triple-barrier wrapper that
  adapts lib/afml/labels.triple_barrier_labels output to the phase8.md
  §3.2 Parquet schema and writes via the existing per-ticker writer
- Add LabelsReport Pydantic model (phase8.md §5 leaves the report shape
  unspecified; ship a minimal counts-balanced model)
- Tests: 6 anchors per phase8.md §5.4 (synthetic up/down/vertical,
  horizon-edge drop, unsorted-event rejection, partition layout) + 2
  adapter-seam tests (t_exit→t1 timestamp resolution; min_ret arg
  dropped per lib signature)

Wrapper adapts six lib-vs-spec drift points; see PROGRESS.md for the
full mapping table.

Refs docs/design/phase8.md §3.2, §5, §5.1, §5.2, §5.3, §5.4, §11, §12.
Lands as PR-I of the Phase-8 PR plan (PR-G..PR-O).
```

(No `Co-Authored-By` trailer — match PR-G / PR-H commit style.)

---

## 10. PROGRESS.md entry to append

Use the same section format as PR-G (date · platform · PR title; bulleted file list; "Spec deviations" subsection if any; pre-flight gates green). The mandatory items:

1. **Lib-vs-spec drift table** (the 6-row mapping table from §2 of this handoff) — reviewers should see the wrapper adapter logic captured.
2. **Test-count delta**: baseline (post-PR-H) → new total, with the +7 net broken down.
3. **Hard-guard inventory**: list the 6 guards from §5 of this handoff with line refs.
4. **§3.2 column mapping**: which lib output column maps to which §3.2 column. This is the single most important thing for reviewers because it's the part that's NOT in phase8.md.

---

## 11. PR body

Use the same structure as PR-G #17: Summary / DOES / does NOT do / Spec deviations / Environment note (drop if PR-H also documented venv state — refer back instead) / CI / Refs.

The "Spec deviations" section MUST include:
- The 6-row lib-vs-spec drift table from §2 (header: "Lib API drift from phase8.md §5.1 sketch — resolved in wrapper")
- A note that `LabelsReport` is a PR-I addition, not from phase8.md (the design doc is silent on it)
- No `🤖 Generated with [Claude Code]` trailer (consistent with PR-G #17)

---

## 12. After CI green

Same merge flow as PR-G #17:

```bash
gh pr merge <N> --squash --delete-branch
git checkout main
git pull --ff-only origin main
git branch -D feat/phase8-label-generator
```

Then ping Charles for PR-J kickoff (stitch — phase8.md §6, builds `TrainingMatrix` from this PR-I's labels + S_FLOW features).

---

## 13. Locked design decisions (do not re-ask)

These three questions were raised in an earlier draft of this handoff and have been resolved. Implement as specified; **do not ping for confirmation**.

1. **`label_name` synthesis policy — LOCKED: no helper in PR-I.**
   Wrapper takes `label_name` as a required argument. Do **not** add a `format_label_name(horizon, pt_sigma, sl_sigma)` helper in this PR. The synthesis helper is deferred to PR-N when the CLI needs it (phase8.md §11). Tests pass `label_name="tb_h30m_tp1.5sigma_sl1.0sigma"` literally — no string-building logic exercised here.

2. **Non-uniform bar gaps — LOCKED: `# TODO(phase-9)` comment.**
   `vert = horizon_seconds / bar_seconds` assumes constant cadence. For Phase 8 PoC the UW snapshots are 1-min so this is exact. Add a single-line comment at the conversion site:
   ```python
   # TODO(phase-9): non-uniform bar gaps will need event-pos lookup
   #                instead of integer-division vert resolution.
   vert = int(horizon_seconds // bar_seconds)
   ```
   No runtime guard, no warning, no logging — just the comment. Do not add a test for non-uniform gaps (out of scope).

3. **`LabelsReport` location — LOCKED: `pipeline/labels.py`.**
   `LabelsReport` ships in `src/optionsr/pipeline/labels.py` alongside `generate_labels`, **NOT** in `pipeline/models.py`. PR-G's `models.py` is frozen — do not edit it in this PR. If a later PR (PR-J/PR-K) needs `LabelsReport` from a third location, that PR re-locates the model; do not pre-emptively move it.

4. **Labels-Parquet writer — LOCKED: new `optionsr.io.labels_writer`.**
   `write_per_ticker` emits a single-scalar 5-column row (`sleeve, feature, ticker, as_of, value`); phase8.md §3.2's labels schema is 10 columns. The two schemas are structurally incompatible, so PR-I ships a **new sibling writer** at `src/optionsr/io/labels_writer.py`:
   ```python
   write_labels_partition(
       *, label_name: str, ticker: str, asof_date: dt.date,
       rows: pd.DataFrame, root: Path,
   ) -> Path
   ```
   The pinned `pyarrow.Schema` (`LABELS_SCHEMA`) lives in that module so PR-J's stitch reader projects exactly the §3.2 column set. `write_per_ticker` stays frozen. Partition layout (locked here, not in phase8.md):
   ```
   {root}/_labels/{label_name}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-000000.parquet
   ```
   Leading underscore on `_labels` keeps labels outside the feature-store `{sleeve}/{feature}/...` glob. Filename is fixed `part-000000.parquet` (one file per (label_name, ticker, asof_date) — re-runs overwrite atomically via `.tmp` rename, same pattern as `write_per_ticker`). A new import-linter contract (Contract 6, "Labels writer is pipeline-internal") forbids signals/sleeves/agents/indicators from importing `labels_writer`; only `optionsr.pipeline.*` may. 3 anchor tests in `tests/io/test_labels_writer.py` (round-trip, atomic-rename, partition-path) + 3 guard tests (empty rows, naive as_of, missing columns).

---

## 13b. Anything else ambiguous

If you encounter ambiguity that **isn't** covered by §13 above or by phase8.md, ping before guessing — same rule as PR-G. Don't ping on questions §13 already answers.
