#!/usr/bin/env bash
# UserPromptSubmit hook — if the prompt contains "promote" or "ship",
# verify that a fresh `optionsr_logs/ship_runs/*.json` exists with all four
# ship-rule metrics passing. Else abort the prompt.
#
# Four-metric ship rule:
#   AUC      >= 0.55
#   path_ic  >= 0.04
#   DSR      >  0.95
#   sharpe   >  1.0
#
# Exit code semantics for UserPromptSubmit hooks:
#   0 = allow prompt
#   2 = block prompt, message goes back to the user/agent
#
# The user prompt is delivered on stdin as JSON (Claude Code contract).
# Extract `.prompt` and grep for the trigger words.

set -u

find_repo_root() {
  local d
  d="$(pwd)"
  while [[ "$d" != "/" ]]; do
    if [[ -f "$d/pyproject.toml" ]]; then
      echo "$d"
      return 0
    fi
    d="$(dirname "$d")"
  done
  return 1
}

REPO_ROOT="$(find_repo_root)" || exit 0
cd "$REPO_ROOT" || exit 0

# Read JSON payload from stdin (non-blocking).
PAYLOAD="$(cat 2>/dev/null || echo '')"

# Extract prompt text. Prefer jq; fall back to grep.
if command -v jq >/dev/null 2>&1; then
  PROMPT_TEXT="$(echo "$PAYLOAD" | jq -r '.prompt // empty' 2>/dev/null || echo '')"
else
  PROMPT_TEXT="$(echo "$PAYLOAD" | grep -oE '"prompt"[[:space:]]*:[[:space:]]*"[^"]*"' | sed 's/^"prompt"[[:space:]]*:[[:space:]]*"//; s/"$//' || echo '')"
fi

# Lowercase for case-insensitive match.
PROMPT_LOWER="$(echo "$PROMPT_TEXT" | tr '[:upper:]' '[:lower:]')"

# Trigger: only block on an actual IMPERATIVE promotion command, not the
# descriptive noun "promotion" (which saturates this repo's normal discussion
# and, via subagent prompts, false-blocked legitimate research/audit work).
# `\bpromote\b` (word-boundary) matches the verb "promote" but NOT "promotion"
# / "promote_fn"; it must appear near a promotion TARGET (paper/live/sleeve/…),
# or an imperative "ship … to paper/live" phrase must be present.
if ! echo "$PROMPT_LOWER" | grep -qE '(\bpromote\b[^.!?]{0,40}\b(paper|live|current_paper|current_live|sleeve|strategy|edge|model)\b|\b(paper|live|current_paper|current_live)\b[^.!?]{0,40}\bpromote\b|\bship\b[[:space:]]+(it\b|the[[:space:]]+sleeve\b|to[[:space:]]+(paper|live)\b))'; then
  exit 0
fi

# LOCK-006 exemption: regime work is a classifier, not a strategy, and is
# explicitly exempt from the four-metric ship rule. Skip enforcement when
# the prompt is clearly about regime / classifier work.
if echo "$PROMPT_LOWER" | grep -qE '(regime|lock-006|classifier|_regime/|sleeves/_regime|hmm|lightgbm)'; then
  exit 0
fi

# scripts/promote.py is the registry-write module itself; allow prompts that
# only mention it as a file path (no actual promotion intent verb nearby).
# Heuristic: if "promote" only appears inside the literal token "promote.py"
# or "scripts/promote", and none of the strong trigger phrases fire, allow.
if echo "$PROMPT_LOWER" | grep -qE 'promote\.py|scripts/promote' && \
   ! echo "$PROMPT_LOWER" | grep -qE '\b(promote (the|this|sleeve|model|to)|promotion of|ship to (paper|live)|ship the sleeve|ship sleeve)\b'; then
  exit 0
fi

SHIP_RUNS_DIR="$REPO_ROOT/optionsr_logs/ship_runs"

if [[ ! -d "$SHIP_RUNS_DIR" ]]; then
  echo "BLOCK: promotion language detected but $SHIP_RUNS_DIR does not exist. Run scripts/compute_ship_metrics.py first." >&2
  exit 2
fi

# Find the newest *.json file in ship_runs/.
LATEST_JSON="$(ls -1t "$SHIP_RUNS_DIR"/*.json 2>/dev/null | head -n 1 || echo '')"

if [[ -z "$LATEST_JSON" ]]; then
  echo "BLOCK: promotion language detected but no ship_runs/*.json exists. Run scripts/compute_ship_metrics.py first." >&2
  exit 2
fi

# Freshness: must be < 24h old.
NOW="$(date +%s)"
MTIME="$(stat -f %m "$LATEST_JSON" 2>/dev/null || stat -c %Y "$LATEST_JSON" 2>/dev/null || echo 0)"
AGE=$(( NOW - MTIME ))
if (( AGE > 86400 )); then
  echo "BLOCK: latest ship_runs JSON ($(basename "$LATEST_JSON")) is older than 24h. Re-run scripts/compute_ship_metrics.py." >&2
  exit 2
fi

# Validate four metrics. Requires jq.
if ! command -v jq >/dev/null 2>&1; then
  echo "BLOCK: jq not installed. Install jq to validate ship_runs JSON, or run scripts/compute_ship_metrics.py with --strict." >&2
  exit 2
fi

AUC="$(jq -r '.auc // 0'        "$LATEST_JSON")"
IC="$(jq -r '.path_ic // 0'     "$LATEST_JSON")"
DSR="$(jq -r '.dsr // 0'        "$LATEST_JSON")"
SHARPE="$(jq -r '.sharpe // 0'  "$LATEST_JSON")"

FAIL=0
awk -v v="$AUC"    'BEGIN{ if (v+0 < 0.55) exit 1 }'  || { echo "FAIL: auc=$AUC < 0.55" >&2;   FAIL=1; }
awk -v v="$IC"     'BEGIN{ if (v+0 < 0.04) exit 1 }'  || { echo "FAIL: path_ic=$IC < 0.04" >&2; FAIL=1; }
awk -v v="$DSR"    'BEGIN{ if (v+0 <= 0.95) exit 1 }' || { echo "FAIL: dsr=$DSR <= 0.95" >&2;   FAIL=1; }
awk -v v="$SHARPE" 'BEGIN{ if (v+0 <= 1.0) exit 1 }'  || { echo "FAIL: sharpe=$SHARPE <= 1.0" >&2; FAIL=1; }

if (( FAIL == 1 )); then
  echo "BLOCK: ship-rule check failed on $LATEST_JSON. Cannot proceed with promotion language." >&2
  exit 2
fi

exit 0
