"""Per-guild path allow-list enforcement (the swarm firewall).

A spawned Lead runs with ``ACTIVE_GUILD`` set; ``.claude/hooks/guild-check.sh``
(installed per-Lead-worktree by the launcher) delegates here at commit/push time.
This module is the single source of the matching logic, shared by the bash hook
and the pytest suite.

**Closed-by-default:** a missing or unknown ``ACTIVE_GUILD`` is a hard fail. The
hook is never wired into the shared ``.claude/settings.json`` — only into Lead
worktrees — so the operator's own sessions are unaffected.

CLI (invoked by the hook)::

    python -m optionsr.agents.swarm.guild_check [PATH ...]        # explicit paths
    python -m optionsr.agents.swarm.guild_check --staged          # git diff --cached
    python -m optionsr.agents.swarm.guild_check --push [BASE]      # vs origin/main

Exit 0 = all changed paths allowed; exit 1 = a violation (or no/unknown guild).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

__all__ = [
    "GuildAllowlists",
    "default_allowlists_path",
    "is_allowed",
    "load_allowlists",
    "violations_for",
]

# repo root = .../<repo>/src/optionsr/agents/swarm/guild_check.py -> parents[4]
_REPO_ROOT = Path(__file__).resolve().parents[4]

GuildAllowlists = dict[str, dict[str, Any]]


def default_allowlists_path() -> Path:
    env = os.environ.get("GUILD_ALLOWLISTS")
    if env:
        return Path(env)
    return _REPO_ROOT / ".claude" / "guild_allowlists.yaml"


@lru_cache(maxsize=8)
def _load_cached(path_str: str) -> GuildAllowlists:
    data = yaml.safe_load(Path(path_str).read_text(encoding="utf-8")) or {}
    guilds = data.get("guilds", {})
    if not isinstance(guilds, dict):
        raise ValueError(f"{path_str}: top-level 'guilds' mapping missing or malformed")
    return guilds


def load_allowlists(path: Path | str | None = None) -> GuildAllowlists:
    """Load and cache the guild → {allow, deny, carveouts} mapping."""
    p = Path(path) if path is not None else default_allowlists_path()
    return _load_cached(str(p))


def _glob_to_regex(glob: str) -> re.Pattern[str]:
    """Translate a path glob to a regex. ``**`` spans path segments; ``*`` and
    ``?`` stay within one segment."""
    out: list[str] = []
    i = 0
    while i < len(glob):
        two = glob[i : i + 2]
        if two == "**":
            out.append(".*")
            i += 2
            if i < len(glob) and glob[i] == "/":  # absorb the slash after **
                i += 1
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def _matches_any(path: str, globs: list[str]) -> bool:
    return any(_glob_to_regex(g).match(path) for g in globs)


def is_allowed(path: str, guild_spec: dict[str, Any]) -> bool:
    """A path is allowed iff it matches an allow-or-carveout glob AND no deny glob."""
    allow = list(guild_spec.get("allow", [])) + list(guild_spec.get("carveouts", []))
    deny = list(guild_spec.get("deny", []))
    if _matches_any(path, deny):
        return False
    return _matches_any(path, allow)


def violations_for(
    guild: str, paths: list[str], allowlists: GuildAllowlists | None = None
) -> list[str]:
    """Return the subset of ``paths`` the ``guild`` may NOT write. Raises
    ``KeyError`` for an unknown guild (the caller maps that to a hard fail)."""
    al = allowlists if allowlists is not None else load_allowlists()
    if guild not in al:
        raise KeyError(guild)
    spec = al[guild]
    return [p for p in paths if p.strip() and not is_allowed(p.strip(), spec)]


def _git_changed(mode: str, base: str) -> list[str]:
    if mode == "staged":
        cmd = ["git", "diff", "--cached", "--name-only"]
    else:  # push
        cmd = ["git", "diff", "--name-only", f"{base}...HEAD"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return [ln for ln in out.stdout.splitlines() if ln.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="guild-check", description=__doc__)
    parser.add_argument("paths", nargs="*", help="explicit changed paths (else use git)")
    parser.add_argument("--staged", action="store_true", help="check git diff --cached")
    parser.add_argument("--push", action="store_true", help="check diff vs --base")
    parser.add_argument("--base", default="origin/main", help="base ref for --push")
    parser.add_argument("--allowlists", default=None, help="override guild_allowlists.yaml path")
    args = parser.parse_args(argv)

    guild = os.environ.get("ACTIVE_GUILD", "").strip()
    if not guild:
        print("BLOCKED: ACTIVE_GUILD not set (closed-by-default)", file=sys.stderr)
        return 1

    allowlists = load_allowlists(args.allowlists)
    if guild not in allowlists:
        print(
            f"BLOCKED: ACTIVE_GUILD={guild} is not a known guild (closed-by-default)",
            file=sys.stderr,
        )
        return 1

    if args.paths:
        paths = list(args.paths)
    else:
        paths = _git_changed("push" if args.push else "staged", args.base)

    bad = violations_for(guild, paths, allowlists)
    if bad:
        for p in bad:
            print(f"BLOCKED: guild={guild} attempted to write {p}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entrypoint
    raise SystemExit(main())
