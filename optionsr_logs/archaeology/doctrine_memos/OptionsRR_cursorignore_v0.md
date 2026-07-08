# `.cursorignore` v0 — OptionsRR

**Save as:** `/Users/charleslyding/Documents/Projects/optionsrr/.cursorignore`
**No file extension** (just `.cursorignore`, not `.cursorignore.md`)
**Ratified by:** part of the four-orchestrator bootstrap (D54); companion to `.cursorrules`
**Applier:** Cursor (per D55 — Cursor is exclusive git-commit seam)
**Commit message:** `chore: install .cursorignore v0 (indexer + AI-context exclusions)`

---

## Content to paste into `.cursorignore` (start below this line, do NOT include this header)

```
# .cursorignore — files Cursor should skip when indexing and reading
# Companion to .cursorrules (D54/D55 four-orchestrator model)

# ============================================================
# LARGE DATA ARTIFACTS — don't waste index tokens
# ============================================================
optionsr_logs/probes/*.parquet
optionsr_logs/probes/**/*.parquet
optionsr_logs/audits/*.db
optionsr_logs/audits/*.sqlite
optionsr_logs/audits/*.sqlite3
optionsr_logs/**/*.log
optionsr_logs/**/*.json.gz
optionsr_logs/**/*.tar.gz

# ORATS raw zips if any are locally staged
**/ORATS_SMV_Strikes_*.zip
ORATS_Historical_Bulk/

# Parquet, feather, arrow anywhere in repo (data, not code)
**/*.parquet
**/*.feather
**/*.arrow

# ============================================================
# PYTHON NOISE
# ============================================================
.venv/
venv/
env/
__pycache__/
*.pyc
*.pyo
*.pyd
.pytest_cache/
.mypy_cache/
.ruff_cache/
*.egg-info/
build/
dist/

# ============================================================
# EDITOR + OS NOISE
# ============================================================
.DS_Store
Thumbs.db
*.swp
*.swo
*~
node_modules/

# ============================================================
# LOCAL SECRETS AND ENV — NEVER INDEX
# ============================================================
.env
.env.local
.env.*.local
*.pem
*.key
*.p12
.aws/
credentials/
secrets/

# ============================================================
# ICLOUD CONFLICT ARTIFACTS (L32) — do not index
# ============================================================
**/* 2.md
**/* 2.py
**/* 2.txt
**/* 2.json
**/* 2.yaml
**/* 2.yml
**/*.pdf.icloud

# ============================================================
# BELT-AND-SUSPENDERS UN-IGNORES — DOCTRINE MUST BE INDEXED
# ============================================================
# These override broader patterns above so doctrine stays visible to Cursor.
!.cursorrules
!.cursorignore
!docs/**
!LOCK-*.md
!optionsr_logs/memos/**
!optionsr_logs/checkpoints/**
!optionsr_logs/decisions/**
!optionsr_logs/governance/**
!docs/HANDOFF_STATE.md
!docs/orchestrator_charter.md
!docs/master_plan/**
!docs/lessons.md
```

---

## How to apply (Cursor's task, not Computer's)

**Option A — via Cursor Composer (recommended, matches D55):**

1. Open Cursor at `/Users/charleslyding/Documents/Projects/optionsrr`
2. `Cmd+I` to open Composer
3. Paste this prompt:

> Create a new file at repo root named `.cursorignore` (no extension). Content: copy the entire block between the two ``` markers in `optionsr_logs/memos/OptionsRR_cursorignore_v0.md` — the block starts with `# .cursorignore — files Cursor should skip when indexing and reading` and ends with the `!docs/lessons.md` line. Do not include the memo's header, do not include the outer ``` fences, do not add any additional lines. Then stop for my review — do not commit.

4. Review the diff in Cursor
5. At terminal:
   ```bash
   cd /Users/charleslyding/Documents/Projects/optionsrr
   git add .cursorignore
   git commit -c commit.gpgSign=false -m "chore: install .cursorignore v0 (indexer + AI-context exclusions)"
   ```

**Option B — direct paste (fastest, still respects D55 because you commit at the terminal):**

1. At terminal:
   ```bash
   cd /Users/charleslyding/Documents/Projects/optionsrr
   ```
2. Open in your editor of choice: `code .cursorignore` or `nano .cursorignore` or `vim .cursorignore`
3. Paste the content from the block above (between the ``` markers)
4. Save
5. Commit:
   ```bash
   git add .cursorignore
   git commit -c commit.gpgSign=false -m "chore: install .cursorignore v0 (indexer + AI-context exclusions)"
   ```

---

## Post-install verification

After the file is committed, restart Cursor's indexer to pick up the new rules:

- Command Palette (`Cmd+Shift+P`) → `Codebase: Reindex` (or similar; check current wording in Cursor)
- Wait for reindex to complete
- Verify the new patterns took effect: try referencing a `.parquet` file in Composer — Cursor should say the file is ignored

---

## Post-install: add to HANDOFF_STATE.md

Under "Recently completed" append:
```
| .cursorignore v0 installation | Cursor | 2026-07-03 | <commit SHA> |
```

Then Gate 0 item 8 (Cursor install + workspace open) becomes complete.

---

**END `.cursorignore` v0**
