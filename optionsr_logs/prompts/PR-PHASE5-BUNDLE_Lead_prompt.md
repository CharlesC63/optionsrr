# PR-PHASE5-BUNDLE — Lead Prompt (Cursor `agent`) — v2 (path-drift corrected)

**Role:** Lead-Platform · **Branch base:** `origin/main` @ `534f63a` (post-am-003 merge)
**Ceremony:** Phase 5 bundle — Massive stocks/indices ingest artifacts + Phase 3.5 audit synthesis + 4 expert opinions filed
**Commit seam:** you (D55). Computer never commits.
**Sign-off style:** NO `Co-Authored-By: Claude`, NO `🤖 Generated with Claude Code`.
**Commit invocation:** `git -c commit.gpgSign=false commit -m "..."` (GPG broken — `-c` BEFORE subcommand).
**Python:** `~/.local/bin/uv run --no-sync python`.
**ACK protocol:** reply `Proceed` (case-strict) after reading; do NOT start work until operator says `Proceed` back.

---

## 1. Context

Post-am-003 merge (`534f63a`), working tree holds Phase-5 artifacts reworked to route through `OPTIONSRR_RESEARCH_BUCKET`. Env health verified 2026-07-05 22:18 EDT (`uv sync --reinstall-package optionsr --extra dev`).

**Path convention confirmed:** canonical audits directory is `optionsr_logs/audits/` (**plural** — matches `drift_register_2026-06-30.md`, `FABLE5_FULL_AUDIT_*`, and 30+ existing sibling files). `optionsr_logs/audit/` (singular) does not exist and must not be created. **The Phase 3.5 synthesis text on Desktop currently references the singular path — this is a discovery-time artifact from Computer's drafting and must be corrected in Commit 2 before filing.**

**Files to be filed (all shared from Computer to operator via chat):**
- Synthesis: on operator Desktop at `~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md`
- Opinion A (microstructure): shared as asset — operator must save to a working location before Cursor runs Commit 2
- Opinion B (survivorship): shared as asset
- Opinion C (AFML): shared as asset
- Opinion D (statistical): shared as asset

---

## 2. Deliverables — 2 commits, 1 PR

### Commit 1 — `feat(ingest): Massive flat-files ingest + stocks/indices manifests (Phase 5 bundle part 1)`

Stage exactly these 4 paths:

- `scripts/ingest_massive_flatfiles.py`
- `tests/test_lake_access_allowlist.py`
- `data/manifests/ingest_703_stocks_2026-07-04.json`
- `data/manifests/ingest_703_indices_2026-07-05.json`

**Pre-commit verification (paste all outputs in PR description):**

```bash
# a) Ingest script routes through the constant, no literal in executable code
grep -nE 'optionsrr-703-research-569016464204' scripts/ingest_massive_flatfiles.py
grep -n 'OPTIONSRR_RESEARCH_BUCKET' scripts/ingest_massive_flatfiles.py

# b) Allowlist +1
git diff --stat tests/test_lake_access_allowlist.py

# c) Manifests parse
~/.local/bin/uv run --no-sync python -c "import json; [json.load(open(p)) for p in ('data/manifests/ingest_703_stocks_2026-07-04.json','data/manifests/ingest_703_indices_2026-07-05.json')]; print('both manifests parse cleanly')"

# d) Tests green
~/.local/bin/uv run --no-sync python -m pytest tests/lib/test_buckets.py tests/test_lake_access_allowlist.py -v

# e) Ingest script imports (editable install verified healthy 22:18 EDT)
~/.local/bin/uv run --no-sync python -c "import importlib.util; spec = importlib.util.spec_from_file_location('ingest', 'scripts/ingest_massive_flatfiles.py'); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); print('DEST_BUCKET_DEFAULT =', mod.DEST_BUCKET_DEFAULT)"
```

**Commit message:**

```
feat(ingest): Massive flat-files ingest + stocks/indices manifests (Phase 5 bundle part 1)

- scripts/ingest_massive_flatfiles.py: reworked post-am-003 to import
  OPTIONSRR_RESEARCH_BUCKET from optionsr.lib.buckets; no literal
  bucket string in executable code.
- data/manifests/ingest_703_{stocks,indices}_*.json: SHA256 manifests
  for the two completed Massive substrates on the 703 bucket
  (5,026 stocks objects @ 42.8 GiB + 1,768 indices objects @ 120 GiB).
- tests/test_lake_access_allowlist.py: +1 allowlist entry for the
  ingest script's read path.

ORATS manifest deferred to follow-up PR pending Phase 4.5 audit
completion (sync ~31% at commit time).

Refs: LOCK-045 am-003, Phase 5 bundle, M15
```

---

### Commit 2 — `docs(audit): file Phase 3.5 audit synthesis + 4 expert opinions under optionsr_logs/audits/phase3.5/`

**Step 2a — Create canonical directory:**

```bash
mkdir -p optionsr_logs/audits/phase3.5
```

**Step 2b — Record synthesis provenance (mandatory, paste in PR description):**

```bash
sha256sum ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md
wc -l ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md
```

**Step 2c — Fix synthesis References section (path drift correction).** The synthesis body contains a References section pointing to `optionsr_logs/audit/phase3.5/opinion_{A,B,C,D}.md` (singular `audit`). The canonical repo convention is **plural `audits/`** and the opinion filenames include a suffix. Rewrite the References section in-place on the Desktop file BEFORE moving:

```bash
# View the current References section
grep -n "opinion_[A-D]" ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md
```

The existing References section reads:

```
- `optionsr_logs/audit/phase3.5/opinion_A_microstructure.md`
- `optionsr_logs/audit/phase3.5/opinion_B_survivorship.md`
- `optionsr_logs/audit/phase3.5/opinion_C_afml.md`
- `optionsr_logs/audit/phase3.5/opinion_D_stats.md`
```

Replace with (note plural `audits/` + preserved filenames — the filenames themselves stay identical):

```
- `optionsr_logs/audits/phase3.5/opinion_A_microstructure.md`
- `optionsr_logs/audits/phase3.5/opinion_B_survivorship.md`
- `optionsr_logs/audits/phase3.5/opinion_C_afml.md`
- `optionsr_logs/audits/phase3.5/opinion_D_stats.md`
```

Also correct the header preamble which reads `optionsr_logs/audit/phase3.5/opinion_{A,B,C,D}.md`:

```bash
grep -n "audit/phase3.5" ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md
```

**All occurrences of `optionsr_logs/audit/phase3.5/` (singular) → `optionsr_logs/audits/phase3.5/` (plural).** Also check for `optionsr_logs/audit/phase3.5/data/` and `optionsr_logs/audit/phase3.5/samples/` mentions near the end of the References section — those directory names also need `audit` → `audits` corrections. Use `sed -i '' 's|optionsr_logs/audit/phase3.5|optionsr_logs/audits/phase3.5|g' ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md` (BSD sed syntax for macOS) if you prefer batch replacement — then re-verify with `grep -n "audit/phase3.5" ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md` (should return zero hits).

**Record post-fix SHA to prove the only change was the path correction:**

```bash
sha256sum ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md
# Paste in PR description as "Post-path-fix SHA"
```

**Step 2d — Move synthesis into canonical location:**

```bash
mv ~/Desktop/OptionsRR_DataAudit_Phase3.5_Report.md \
   optionsr_logs/audits/phase3.5/OptionsRR_DataAudit_Phase3.5_Report.md
```

**Step 2e — File the four expert opinions.** Operator will save these from the chat share into a temp working location (e.g., `~/Downloads/` or a scratch dir). Filenames MUST be preserved verbatim (they are referenced in the corrected synthesis References section):

- `opinion_A_microstructure.md`
- `opinion_B_survivorship.md`
- `opinion_C_afml.md`
- `opinion_D_stats.md`

Move all four into place:

```bash
# Source: Computer pushed all four opinion files to /tmp/opinions_phase3.5/
# on 2026-07-05 22:26 EDT via `pc push` from sandbox. Sizes verified against
# sandbox originals: 19470 / 21365 / 25801 / 19761 bytes.
SRC="/tmp/opinions_phase3.5"
for f in opinion_A_microstructure.md opinion_B_survivorship.md opinion_C_afml.md opinion_D_stats.md; do
  if [[ ! -f "${SRC}/${f}" ]]; then
    echo "MISSING: ${SRC}/${f}" && exit 1
  fi
  mv "${SRC}/${f}" "optionsr_logs/audits/phase3.5/${f}"
done

# Verify /tmp is empty of these files after move (mv semantics)
ls /tmp/opinions_phase3.5/ 2>/dev/null && echo "WARN: /tmp source dir not empty after mv" || echo "source dir clean"
rmdir /tmp/opinions_phase3.5 2>/dev/null && echo "source dir removed"
```

**Step 2f — Verify all 5 files landed:**

```bash
ls -la optionsr_logs/audits/phase3.5/
# Expected: 5 files (synthesis + 4 opinions), all present, none empty
for f in optionsr_logs/audits/phase3.5/*.md; do
  echo "$(wc -l < "$f") lines : $(sha256sum "$f" | cut -c1-16) : $f"
done
```

Paste this output in PR description.

**Step 2g — Stage and commit:**

```bash
git add optionsr_logs/audits/phase3.5/
git status  # confirm exactly 5 new files, nothing else
```

**Commit message:**

```
docs(audit): file Phase 3.5 audit synthesis + 4 expert opinions under optionsr_logs/audits/phase3.5/

Files the operator-reviewed synthesis (moved from Desktop) alongside
the four parallel expert opinion reports that fed it:
  - OptionsRR_DataAudit_Phase3.5_Report.md (synthesis, operator-edited)
  - opinion_A_microstructure.md (Expert A)
  - opinion_B_survivorship.md  (Expert B)
  - opinion_C_afml.md          (Expert C — AFML methodology)
  - opinion_D_stats.md         (Expert D — statistical/distributional)

Path drift corrected: synthesis originally referenced
`optionsr_logs/audit/phase3.5/` (singular). Canonical repo convention
is `optionsr_logs/audits/` (plural, matches drift_register and
FABLE5_FULL_AUDIT siblings). All internal references updated in-place
before filing; body content otherwise unchanged (pre- and post-fix
SHA256 recorded in PR description).

Verdict recorded in synthesis: Conditional PASS — institutional-grade
+ AFML-ready for liquid-underlying subset. 3 P0 items, 5 P1 items
encoded for pipeline. LOCK-047 doctrine skeleton included in
synthesis §"LOCK-047 doctrine — what should land".

Refs: Phase 3.5 audit, LOCK-045 am-003 (M1.1 corp-actions P0),
      SIVB parking decision (2026-07-05)
```

---

## 3. What you do NOT do

- ❌ Include the ORATS manifest — sync in flight, Phase 4.5 audit hasn't run yet
- ❌ Rework the audit synthesis body content — only the References section + preamble path strings are edited; verdict, findings, tables, LOCK-047 doctrine section all preserved byte-for-byte
- ❌ Create `optionsr_logs/audit/` (singular) — canonical is plural `audits/`
- ❌ Rename the opinion files — filenames are already referenced in the corrected synthesis
- ❌ Squash the two commits — feat + docs are distinct
- ❌ Include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`
- ❌ Sign with GPG — use `-c commit.gpgSign=false`
- ❌ Touch any file under `optionsr_logs/decisions/**` — D40, this PR has no ratification component

## 4. PR structure

- **Title:** `PR-PHASE5-BUNDLE — Massive ingest artifacts + Phase 3.5 audit synthesis & opinions filed`
- **Base:** `main` @ `534f63a`
- **Body sections (required):**
  1. Summary — 2 commits, what and why
  2. Commit 1 verification (paste all 5 grep/pytest/import outputs)
  3. Commit 2 audit filing:
     - Pre-fix synthesis SHA + line count
     - Post-path-fix synthesis SHA (proves only path strings changed)
     - `audit/phase3.5` grep post-fix (must be zero hits)
     - 5-file listing with per-file SHA prefix + line count
  4. Deferred to follow-up — ORATS manifest, Phase 4.5 audit dispatch
  5. Flags for operator — any deviation from this prompt

## 5. When done

- Push branch `pr/phase5-bundle`
- Open PR with the structure above
- Wait for CI green (should be trivial — no code path changes beyond ingest script/allowlist, no LOCK touches)
- Ping operator with PR link + verification output
- Do **not** merge — baton returns to operator

---

**ACK protocol:** reply `Proceed` (case-strict) when you have read this in full. Operator will reply `Proceed` back to authorize execution.
