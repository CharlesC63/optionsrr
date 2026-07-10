#!/bin/bash
# LOCK-048 ratification — OPERATOR-RUN ONLY (D40: the hand-commit is the
# operator's act; the build agent staged the draft and this script, nothing more).
set -euo pipefail
cd /Users/charleslyding/Documents/Projects/optionsrr

SRC=optionsr_logs/decisions/_staging/LOCK-048_DRAFT_quant_army_activation_and_strikes_universe.md
DST=optionsr_logs/decisions/LOCK-048_quant_army_activation_and_strikes_universe.md

[ -f "$SRC" ] || { echo "draft not found (already ratified?)"; exit 1; }
git mv "$SRC" "$DST"

python3 - <<'EOF'
from pathlib import Path
p = Path("optionsr_logs/decisions/LOCK-048_quant_army_activation_and_strikes_universe.md")
s = p.read_text()
s = s.replace(
    """**Status:** STAGED DRAFT — awaiting operator ratification (GATE 1 of the
2026-07-10 autonomous-loop build). Per D40/D55 the agent stages; the operator
hand-commits the ratified LOCK into `optionsr_logs/decisions/` and appends its
hash to `lock_manifest.txt`. This file carries NO authority until then.""",
    """**Status:** RATIFIED — operator hand-commit 2026-07-10 (GATE 1 proceed
received in-session; staged by the build agent per D40/D55, ratified here).""",
)
s = s.replace(
    "- Operator: ____________________ (ratifies by hand-commit per D40/D55)",
    "- Operator: Charles Lyding — RATIFIED by hand-commit, 2026-07-10",
)
p.write_text(s)
print("status + signature updated")
EOF

(cd optionsr_logs/decisions && shasum -a 256 LOCK-048_quant_army_activation_and_strikes_universe.md >> lock_manifest.txt)
echo "manifest tail: $(tail -1 optionsr_logs/decisions/lock_manifest.txt)"

git add optionsr_logs/decisions/
git commit -m "LOCK-048 RATIFIED — Quant-Army activation + strikes-universe expansion (operator hand-commit, GATE 1)"
git push origin main
echo "LOCK-048 ratified and pushed."
