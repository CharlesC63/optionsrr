# Evidence-class amendment drafts — SHARED HEADER AND RECORDED FACTS

> STATUS: **DRAFT — STAGING ONLY.** `optionsr_logs/decisions/**` is
> operator-only. This file and its four sibling option drafts live in
> `_staging/` and wire NOTHING today. None of them is in
> `lock_manifest.txt`; none is visible to `lock_integrity.yml` (which does
> `cd optionsr_logs/decisions` then `for f in LOCK-*.md`, no recursion —
> `lock_integrity.yml:36,60`), to `lock-ratification-completeness.yml`
> (manifest-driven only), or to `lock-ledger-disk-sync.yml`
> (`find … -maxdepth 1`, `lock-ledger-disk-sync.yml:42`). Ratification is a
> separate operator act, not performed by this bundle.

This file is the shared front matter for the four mutually-exclusive drafts:

- `LOCK-0NN-am-DRAFT-evidence-class-option1-strict.md`
- `LOCK-0NN-am-DRAFT-evidence-class-option2-label.md`
- `LOCK-0NN-am-DRAFT-evidence-class-option3-screen.md`
- `LOCK-0NN-am-DRAFT-evidence-class-option4-hybrid.md`

At ratification the chosen option is merged with this header into ONE file
named per the ratified number (see "Number allocation" below) and moved into
`optionsr_logs/decisions/`.

---

## Number allocation — NOT YET ALLOCATED, operator decision OD-J8

The tranche-2 central allocation table binds LOCK-049/050/051, LOCK-035
am-001/002/003, and LOCK-040 am-003 to other remediation items. **It allocates
NOTHING to this item.** Verified free at HEAD `c3f4d85`:

- `LOCK-027_validation_recalibration.md` exists; `ls optionsr_logs/decisions/ |
  grep LOCK-027` returns exactly one file, so **LOCK-027 has ZERO amendments**
  and `LOCK-027_amendment_001_*.md` is free.
- `LOCK-030_amendment_001_operator_squash_merge_promotion.md` exists, so
  `LOCK-030_amendment_002_*.md` is the next free LOCK-030 amendment.

Those are the natural targets, but this bundle does not claim them — see
`RESIDUAL_DECISIONS.md` OD-J8. Whatever number is chosen, the filename MUST
match `^LOCK-[0-9]{3}_amendment_.*\.md$`, which is what exempts it from the
master-plan §6 ledger-sync requirement (`lock-ledger-disk-sync.yml:44-46`). A
short form such as `LOCK-030-am-002.md` would NOT match and would fail CI
demanding a §6 row in `docs/master_plan/MASTER_PLAN_v2.md`.

---

## Shared header (all four options)

**Status:** DRAFT (pre-operator-commit) — flip to `RATIFIED` on ratification.
**Amends:** LOCK-030 (autonomous research loop; self-promote to paper, live
capital human-gated) and LOCK-034 (Charter v2: every v2 system begins at
RESEARCH).
**Does NOT amend:** LOCK-027. No gate constant changes; `lib/afml/gates.py` is
untouched and LOCK-027 §7 is preserved.
**Scope (implementation, deferred — see "Deferred implementation" below):**
`src/optionsr/agents/reporting/a1_pre_paper.py`,
`src/optionsr/agents/research/loop.py`,
`config/generator_diversification.yaml`, `tests/**`.
`models/registry.yaml` is operator-only (LOCK-040 §D4) and is deliberately NOT
written by this amendment — `registry_guard.yml:45-48` requires a
`Signed-off-by: promote.py` or `X-Promoted-By: promote.py` trailer on any
commit touching it.
**Authority:** operator ratification, acting on Fable-5 audit R9(d)
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:144`).

### Scope correction carried into the ratified text

The audit files R9(d) under "R9 [lead-platform + operator; **LOCK amendment to
LOCK-035/E1**]" (`audit:144`). LOCK-035 governs how `n_study` is sourced for the
generated family and disclaims gate math. An evidence-class rule is a
PROMOTION-AUTHORITY rule, so it is filed against LOCK-030 + LOCK-034 instead.
Filing it against LOCK-035 would put a promotion ceiling inside a multiplicity
record.

### Carve-out (all four options)

`regime_v0_1_0` (`models/registry.yaml:36`, `lock_ref: LOCK-006` at `:45`,
`promoted_at: '2026-05-20T04:08:19Z'` at `:76`) sits in `current_paper`
(`registry:35-36`). It is a REGIME-CLASSIFIER infrastructure model, not an alpha
system. It is explicitly OUT of scope; nothing here demotes or re-adjudicates
it. "System" in this amendment means a Charter-v2 alpha system under
`feature_registry/strategy_charter_v2/**`. Without this carve-out a rule phrased
"cannot upgrade a system past RESEARCH" reads as an implicit demotion of a model
that was never an alpha system — an omission the audit itself does not flag.

### Recorded facts (all four options) — with their verification status

1. **The post-cutoff machinery R9(d) asks for ALREADY EXISTS.**
   `src/optionsr/agents/research/lookahead.py` implements a post-cutoff
   subsample probe (`:300 post_cutoff_subsample_probe`) and a
   parametrization-brittleness probe (`:441`), with a reusable entry point
   `run_lookahead_harness` (`:638-646`), an operator-owned config
   `config/model_knowledge_cutoffs.yaml` (`lookahead.py:108`;
   `config:39 owner: "operator"`), and a CLI driver
   `scripts/research/llm_lookahead_probe.py` (`:17,:99`). It is CLI-only and
   report-only; it is wired into no loop, gate, or promotion path.
   **The audit never names it.** Precisely: `grep -ic "post-cutoff"` over the
   audit returns **2** (lines 26 and 144 — line 144 IS R9(d) itself);
   `grep -ic "look-ahead"` returns **7**; but `grep -ic "lookahead"` returns
   **0**, `grep -ic "run_lookahead_harness"` returns **0**, and
   `grep -ic "model_knowledge_cutoffs"` returns **0**. R9(d) is therefore a
   WIRING-AND-POLICY request against machinery that already exists, not a build
   request — which makes Options 3 and 4 far cheaper than the audit implies.

2. **No confirmed knowledge cutoff exists for the production generator.**
   `models/registry.yaml:19-25` sets `claude_models.hypothesis_agent.primary:
   claude-fable-5`, `fallback: claude-opus-4-8`, `feature_flag:
   FABLE5_HYPOTHESIS`, `feature_flag_default: true`.
   `config/model_knowledge_cutoffs.yaml:50-52` records `claude-fable-5:
   knowledge_cutoff: null, confirmed: false`; `:62-64` records
   `claude-opus-4-8: knowledge_cutoff: "2026-01-31", confirmed: false`.
   `resolve_knowledge_cutoff` (`lookahead.py:136-180`) raises
   `CutoffUnavailableError` on a null cutoff (`:168-173`) — it never invents a
   date.

3. **The reporting path cannot see that config at all (blocking defect for
   Options 2 and 4).** `a1_pre_paper._generating_model_and_cutoff`
   (`a1_pre_paper.py:261-290`) resolves the cutoff ONLY from
   `models/registry.yaml`: `hyp.get("knowledge_cutoff")` at `:281`, then
   `model_block.get("knowledge_cutoff")` at `:285`. **`knowledge_cutoff` does
   not appear anywhere in `models/registry.yaml`** (`grep -n knowledge_cutoff
   models/registry.yaml` → rc=1, zero hits). `config/model_knowledge_cutoffs.yaml`
   has exactly ONE consumer under `src/` — `lookahead.py:108` — and
   `a1_pre_paper.py` does not import `lookahead` at all. Any evidence-class
   label computed today therefore receives `cutoff=None` and is permanently the
   most-conservative class, no matter what the operator confirms. This is fixed
   by the wiring condition below, not by editing the registry.

4. **Panel span vs cutoff, on the six real grid campaigns.** The loop's derived
   windows are discovery `2016-07-05 → 2025-02-14` and OOS
   `2025-04-21 → 2026-04-20`, identical across all six. Applying the only
   available (unconfirmed) date, `2026-01-31`, and pooling the gate cell's
   discovery+OOS legs exactly as `lookahead._pool_cell` does (`:573-577`):
   **4 of 6 have ZERO post-cutoff events**, and **2 of 6 clear the probe's own
   power floor of 30 pre AND 30 post events** (`lookahead.py:331`,
   `MEMO_MIN_PRE_EVENTS`/`MEMO_MIN_POST_EVENTS` at `:82-83` = `STAGE_A_MIN_EVENTS`
   = 30 at `gates.py:82`) — CAMP-15f64c72 at 9776/190 and CAMP-fbf485b4 at
   1273/46. Essentially all current backtest evidence is pre-cutoff by
   construction, since the bars panel floor is `2016-07-05`
   (`config/data_coverage.yaml:112`).
   **PROVENANCE:** these counts are transcribed in
   `_staging/PBO_OBSERVATIONS_2026-07-23.json`. The six source artifacts are
   NOT in version control — `.git/info/exclude:35` excludes the whole
   `optionsr_logs/research/` tree — so they exist on one machine and cannot be
   re-derived by CI or by another clone. The snapshot carries each source
   file's sha256 so the transcription is checkable on that machine. Do not
   describe these numbers as repo-verifiable.

5. **Both LLM look-ahead controls are GRID-ONLY, on the same campaign class.**
   `_grid_pbo` runs only on the grid path (`campaign_runner.py:700`) and
   `lookahead.select_cell` raises `"campaign artifact has no grid block"` on a
   single-threshold artifact (`lookahead.py:584-586`). Curated single-threshold
   campaigns get NEITHER control. This is the same structural hole as audit M2
   (`audit:90`) and should be tracked as one finding, not two.

6. **Retroactive effect: NONE.** `models/registry.yaml:34` is
   `current_live: {}`, and the production promotion terminal
   `optionsr_logs/research/held_promotions/` **has never been created on disk in
   either checkout** — four-probe: exact-path `ls` fails in both roots, basename
   `find` empty, `find -type d` empty, but symbol `grep -RHn` over
   `src/ tests/ scripts/ docs/` returns 14 hits (e.g. `loop.py:15`,
   `promotion_bridge.py:81`, `run_loop_cycle.py:210`,
   `scripts/ci/check_promo_branch.py:49`,
   `docs/architecture/promotion_flow.md:10`). It is a named-but-unmaterialised
   path, not an absent symbol.

### Deferred implementation (binding contract, executed under a separate item)

This amendment is DOC-ONLY at ratification. Implementation is deferred, and the
following is the complete contract the implementing change must satisfy. It is
recorded here so the ratified text is not self-inconsistent with the code.

**(I1) Cutoff wiring — REQUIRED before any option that computes a class
(Options 2 and 4), otherwise the label is inert.**
In `a1_pre_paper._generating_model_and_cutoff` (`a1_pre_paper.py:261-290`),
after the existing registry lookup yields `cutoff is None`, resolve from the
single source of truth instead:

```python
from optionsr.agents.research.lookahead import (
    CutoffUnavailableError,
    resolve_knowledge_cutoff,
)
...
if cutoff is None and isinstance(primary, str):
    try:
        resolved = resolve_knowledge_cutoff(
            primary,
            config_path=_repo_root() / "config" / "model_knowledge_cutoffs.yaml",
        )
    except CutoffUnavailableError:
        resolved = None
    if resolved is not None:
        cutoff = resolved.cutoff.isoformat()
        confirmed = resolved.confirmed
```

`config_path` MUST be passed explicitly. `lookahead.DEFAULT_CUTOFF_CONFIG` is a
**relative** `Path("config/model_knowledge_cutoffs.yaml")` (`lookahead.py:108`),
so relying on the default silently depends on the process CWD, while every other
path in `a1_pre_paper` is resolved from `_repo_root()` (`a1_pre_paper.py:136`,
used at `:141,:146,:258`). The amendment further declares
`config/model_knowledge_cutoffs.yaml` the SINGLE source of truth for model
cutoffs and declares `models/registry.yaml` deliberately NOT extended with a
`knowledge_cutoff` field, because `registry_guard.yml:45-48` makes that file
unwritable by this work.
A test MUST assert the packet's class flips from the most-conservative class to
the post-cutoff class when a confirmed cutoff is present.

**(I2) Boundary convention — reuse, never re-invent.** POST means
`event.date() > cutoff` — `a1_pre_paper.py:300` and `lookahead.py:321` already
agree on this, and `lookahead.py:309-311` documents it. Do not add a second
convention.

**(I3) Probe invocation (Options 3 and 4).** `run_lookahead_harness`
(`lookahead.py:638-646`) takes a **parsed artifact `Mapping`** plus a required
keyword `model_id`. The loop holds `campaign.artifact_uri`
(`types.py:73`), which is a `file://` string built at `campaign_runner.py:840`
(`f"file://{path.resolve()}"`) — or a `blocked://…` string at
`campaign_runner.py:1081`. The implementing change MUST therefore:
  (a) skip when the URI scheme is not `file://`;
  (b) strip the `file://` prefix before calling
      `lookahead.load_campaign_artifact` (`:557-559`), which does a plain
      `Path(path).read_text()` and would treat a URI as a relative path;
  (c) resolve `model_id` via
      `optionsr.agents.research.auth.resolve_model("hypothesis_agent")`
      (`auth.py:143-158`) — returning `(primary, fallback)` — selecting between
      them with `auth.feature_flag_enabled("hypothesis_agent")`
      (`auth.py:161-183`, honouring `FABLE5_HYPOTHESIS`). Do not re-read the
      registry by hand.
  (d) map EVERY raise to a recorded, non-crashing verdict:
      `CutoffUnavailableError` → `PROBE_UNRUNNABLE`;
      `ValueError("campaign artifact has no grid block")` (`:586`),
      `ValueError("campaign artifact grid has no cells")` (`:589`) and
      `ValueError("… has no per_trial block (P-1) …")` (`:565-568`) →
      `PROBE_NOT_APPLICABLE`. Never a silent skip; never a fabricated cutoff;
      never an uncaught exception in a cycle.

**(I4) Probe placement relative to the promotion-cap slot — OPERATOR DECISION
OD-J7, not an implementation detail.** `loop.py:1035-1041` documents the
existing fail-safe ordering and `:1042 cfg.controls.record_promotion()` runs
BEFORE `:1043 write_auto_promotion_record(...)` precisely so a failed write
over-counts rather than under-counts the cap. A hard block placed AFTER
`record_promotion()` burns a cap slot on a promotion that never happened; placed
BEFORE it, a probe exception could let an extra promotion through. The ratified
text must state which, and the answer is a policy call. Until OD-J7 is answered
the implementing change MUST NOT be written.
