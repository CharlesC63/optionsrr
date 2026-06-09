#!/usr/bin/env bash
# A1.3 hook test (CI job: guild_hook). Exercises .claude/hooks/guild-check.sh.
#
#   1. lead-a   touching infra/foo.tf                  -> exit 1, "BLOCKED: guild=lead-a"
#   2. lead-infra touching src/optionsr/sleeves/A.py   -> exit 1
#   3. lead-platform touching src/optionsr/lib/afml/gates.py -> exit 0
#   4. unset ACTIVE_GUILD                              -> exit 1, "ACTIVE_GUILD not set"
#   5. unknown ACTIVE_GUILD=lead-zzz                   -> exit 1
#   6. staged-diff path: lead-a stages infra/x.tf in a temp repo -> exit 1
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
HOOK="$REPO_ROOT/.claude/hooks/guild-check.sh"

pass=0
fail=0

check() {  # desc want_rc want_substr guild -- args...
  local desc="$1" want_rc="$2" want_sub="$3" guild="$4"; shift 4
  [ "$1" = "--" ] && shift
  local out rc
  if [ "$guild" = "UNSET" ]; then
    out="$(env -u ACTIVE_GUILD bash "$HOOK" "$@" 2>&1)"; rc=$?
  else
    out="$(ACTIVE_GUILD="$guild" bash "$HOOK" "$@" 2>&1)"; rc=$?
  fi
  if [ "$rc" -ne "$want_rc" ]; then
    echo "FAIL [$desc]: rc=$rc want=$want_rc; out: $out"; fail=$((fail+1)); return
  fi
  if [ -n "$want_sub" ] && ! grep -qF "$want_sub" <<<"$out"; then
    echo "FAIL [$desc]: missing '$want_sub'; out: $out"; fail=$((fail+1)); return
  fi
  echo "ok   [$desc]"; pass=$((pass+1))
}

check "1 lead-a -> infra"        1 "BLOCKED: guild=lead-a" lead-a        -- infra/foo.tf
check "2 lead-infra -> sleeves"  1 "BLOCKED"               lead-infra    -- src/optionsr/sleeves/A.py
check "3 lead-platform -> lib"   0 ""                      lead-platform -- src/optionsr/lib/afml/gates.py
check "4 unset ACTIVE_GUILD"     1 "ACTIVE_GUILD not set"  UNSET         -- src/optionsr/lib/x.py
check "5 unknown guild"          1 "not a known guild"     lead-zzz      -- src/optionsr/lib/x.py

# 6. staged-diff path through a throwaway git repo.
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
(
  cd "$TMP"
  git init -q
  mkdir -p infra && echo x > infra/x.tf
  git add infra/x.tf
  out="$(ACTIVE_GUILD=lead-a bash "$HOOK" --staged 2>&1)"; rc=$?
  if [ "$rc" -eq 1 ] && grep -qF "BLOCKED: guild=lead-a" <<<"$out"; then
    echo "ok   [6 staged-diff lead-a -> infra]"
  else
    echo "FAIL [6 staged-diff]: rc=$rc out: $out"; exit 1
  fi
) || fail=$((fail+1))

echo "---"
echo "guild_hook: ${pass} passed, ${fail} failed"
[ "$fail" -eq 0 ]
