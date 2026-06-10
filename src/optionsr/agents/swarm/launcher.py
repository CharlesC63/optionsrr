"""Spawn a guild Lead as an autonomous Claude Code subprocess.

A Lead boots headless (``claude -p``) inside its own git worktree, with:
- ``ACTIVE_GUILD`` exported (the guild hook reads it),
- a per-worktree ``pre-commit``/``pre-push`` hook installed (so an allow-list
  violation hard-fails at commit time, not at PR review),
- a system prompt that pins its allow-list, the WorkOrder, "open a PR; never
  self-merge", and the requires-other-guild escape hatch.

Concurrency: ≤ 1 Lead per guild (an ``O_EXCL`` lock under
``optionsr_logs/work_orders/_locks/<guild>.lock``).

The pure pieces (:func:`build_system_prompt`, :func:`build_lead_invocation`) are
unit-tested; :func:`spawn_lead` supports ``dry_run=True`` (returns the planned
:class:`LeadInvocation` without spawning) so the CLI smoke can inspect the exact
command + env.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.swarm.guild_check import load_allowlists
from optionsr.agents.swarm.queue import WorkOrderQueue
from optionsr.agents.swarm.work_order import GUILDS, WorkOrder

__all__ = [
    "GuildBusyError",
    "LeadInvocation",
    "build_lead_invocation",
    "build_system_prompt",
    "spawn_lead",
]

_REPO_ROOT = Path(__file__).resolve().parents[4]
_GUILD_HOOK = _REPO_ROOT / ".claude" / "hooks" / "guild-check.sh"


def _resolve_main_repo_root(start: Path = _REPO_ROOT) -> Path:
    """Return the root of the *main* repository checkout.

    When this module is imported from a git worktree, ``_REPO_ROOT`` (derived
    from ``__file__``) resolves to the worktree root, not the main checkout.
    Using ``git rev-parse --git-common-dir`` obtains the shared ``.git``
    directory path — its parent is always the main repository root regardless
    of which worktree the calling process lives in.

    Falls back to ``start`` on any error (git unavailable, not a git repo).
    ``--path-format=absolute`` (git ≥ 2.31) ensures an absolute path is
    returned in both the main checkout and worktree cases; the
    ``(start / out).resolve()`` branch handles older gits that return a
    relative path.
    """
    try:
        out = subprocess.run(
            [
                "git",
                "-C",
                str(start),
                "rev-parse",
                "--path-format=absolute",
                "--git-common-dir",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        git_common_dir = Path(out) if Path(out).is_absolute() else (start / out).resolve()
        return git_common_dir.parent
    except (subprocess.CalledProcessError, OSError):
        return start  # fail-open: use the module-file-relative root


_MAIN_REPO_ROOT = _resolve_main_repo_root()
_DEFAULT_CLAUDE_BIN = "claude"
# bypassPermissions is required for headless `-p` Leads: `acceptEdits` only
# auto-approves file edits and blocks all Bash (git/gh/uv/pytest), which has
# no interactive operator to resolve in a detached session — every Lead stalls
# on the first git call. Safety is not the permission prompt; it is the
# layered firewall: SWARM_GH_TOKEN lacks merge scope (Lead cannot self-merge),
# the per-worktree guild-check.sh hook gates pre-commit/pre-push by allowlist,
# and the `autonomy-test` label keeps PRs out of normal CI merge paths.
_DEFAULT_PERMISSION_MODE = "bypassPermissions"


class GuildBusyError(RuntimeError):
    """A Lead for this guild is already active (the guild lock is held)."""


@dataclass(frozen=True)
class LeadInvocation:
    """A fully-resolved (but not-yet-spawned) Lead subprocess plan."""

    guild: str
    work_order_id: str
    worktree: Path
    branch: str
    argv: list[str]
    env: dict[str, str]
    system_prompt: str

    def command_preview(self) -> str:
        """A copy-pasteable, env-prefixed preview (system prompt elided)."""
        shown = [a if a != self.system_prompt else "<SYSTEM_PROMPT>" for a in self.argv]
        return f"ACTIVE_GUILD={self.env.get('ACTIVE_GUILD')} " + " ".join(shown)


def _guild_role(guild: str, allowlists: dict[str, dict[str, object]]) -> str:
    spec = allowlists.get(guild, {})
    role = spec.get("role")
    return str(role) if role else guild


def build_system_prompt(
    guild: str, wo: WorkOrder, allowlists: dict[str, dict[str, object]] | None = None
) -> str:
    """The guild-pinning system prompt (A1.2 + the A1.4 no-merge clause)."""
    al = allowlists if allowlists is not None else load_allowlists()
    if guild not in al:
        raise KeyError(f"unknown guild {guild!r}")
    spec = al[guild]
    allow = list(spec.get("allow", [])) + list(spec.get("carveouts", []))
    deny = list(spec.get("deny", []))
    role = _guild_role(guild, al)
    allow_lines = [f"  - {g}" for g in allow] or ["  - (none)"]
    deny_lines = [f"  - {g}" for g in deny] or ["  - (none)"]
    return "\n".join(
        [
            f"You are {guild} ({role}), an autonomous Lead in the OptionsRR build swarm.",
            "",
            "## Your WorkOrder",
            wo.to_json(),
            "",
            "## Path allow-list (a pre-commit hook REJECTS commits outside it)",
            "ALLOW:",
            *allow_lines,
            "DENY:",
            *deny_lines,
            "",
            "## Rules (non-negotiable)",
            "1. Do ONLY what the WorkOrder asks; stay strictly inside your allow-list.",
            "2. If the work REQUIRES touching a path outside your allow-list, do NOT touch",
            "   it. Fail the WorkOrder instead: call",
            f"   optionsr.agents.swarm.queue.fail({wo.id!r}, 'requires_other_guild: <path> -> <guild>')",
            "   and state which guild must take it.",
            "3. Open a PR for your branch against main and STOP. DO NOT self-merge.",
            "   NEVER run `gh pr merge` — you have no token scope for it; the operator merges.",
            "4. No `Co-Authored-By: Claude` / `Generated with Claude Code` trailers in commits or the PR.",
        ]
    )


# A1.4 — token env vars a Lead must NOT inherit (any reaches a merge-capable
# token; `gh` ALSO falls back to the operator keyring unless GH_CONFIG_DIR is
# isolated).
_GH_TOKEN_VARS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
# Operator-provided, no-merge-scope token (e.g. pull_request:write) a Lead may use
# to OPEN a PR. Absent it, the Lead has no GitHub access (fail-closed).
_SWARM_TOKEN_VAR = "SWARM_GH_TOKEN"


def _harden_github_credentials(env: dict[str, str], worktree: Path) -> None:
    """Make the operator merge gate a HARD control, not a prompt instruction.

    Strips every inherited GitHub token and isolates ``gh``'s config dir to a
    per-Lead empty dir, so ``gh`` cannot fall back to the operator's keyring /
    hosts.yml (verified: an isolated GH_CONFIG_DIR + stripped tokens makes
    ``gh auth status`` report "not logged in"). The Lead authenticates ONLY via an
    operator-supplied ``SWARM_GH_TOKEN`` — which MUST lack merge/admin scope; with
    none it has no GitHub credential at all (cannot merge, and cannot open a PR
    until the operator wires a scoped token). :func:`spawn_lead` creates the dir.
    """
    swarm_token = env.get(_SWARM_TOKEN_VAR)
    for var in _GH_TOKEN_VARS:
        env.pop(var, None)
    env["GH_CONFIG_DIR"] = str(Path(worktree) / ".gh-config")
    if swarm_token:
        env["GH_TOKEN"] = swarm_token


def build_lead_invocation(
    guild: str,
    wo: WorkOrder,
    worktree: Path,
    branch: str,
    *,
    claude_bin: str = _DEFAULT_CLAUDE_BIN,
    permission_mode: str = _DEFAULT_PERMISSION_MODE,
    model: str | None = None,
    base_env: dict[str, str] | None = None,
    allowlists: dict[str, dict[str, object]] | None = None,
) -> LeadInvocation:
    """Build the headless ``claude -p`` command + env for a Lead (no side effects)."""
    if guild not in GUILDS:
        raise KeyError(f"unknown guild {guild!r}")
    system_prompt = build_system_prompt(guild, wo, allowlists)
    task = (
        f"Execute WorkOrder {wo.id} ({wo.kind}) exactly as pinned in your system prompt, "
        "then open a PR against main and stop. Do not self-merge."
    )
    argv = [
        claude_bin,
        "-p",
        task,
        "--append-system-prompt",
        system_prompt,
        "--permission-mode",
        permission_mode,
        "--add-dir",
        str(worktree),
    ]
    if model:
        argv += ["--model", model]
    env = dict(base_env if base_env is not None else os.environ)
    env["ACTIVE_GUILD"] = guild  # the hook reads this
    # Route the Lead's activity-log writes to the main repository's durable
    # ledger (not the disposable worktree copy).  setdefault so an operator-
    # exported override wins, mirroring how SWARM_GH_TOKEN is operator-supplied.
    env.setdefault(
        "OPTIONSRR_ACTIVITY_ROOT",
        str(_MAIN_REPO_ROOT / "optionsr_logs" / "activity"),
    )
    _harden_github_credentials(env, worktree)
    return LeadInvocation(
        guild=guild,
        work_order_id=wo.id,
        worktree=worktree,
        branch=branch,
        argv=argv,
        env=env,
        system_prompt=system_prompt,
    )


def _short(wo_id: str) -> str:
    return wo_id.replace("-", "")[:8]


def _acquire_guild_lock(guild: str, lock_dir: Path, work_order_id: str = "") -> Path:
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock = lock_dir / f"{guild}.lock"
    payload = json.dumps(
        {
            "pid": os.getpid(),
            "started_at": datetime.now(UTC).isoformat(),
            "work_order_id": work_order_id,
        }
    ).encode()
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError as exc:
        raise GuildBusyError(f"a {guild} Lead is already active ({lock})") from exc
    try:
        os.write(fd, payload)
    finally:
        os.close(fd)
    return lock


def _ensure_worktree(worktree: Path, branch: str, base: str) -> None:
    if worktree.exists():
        return
    worktree.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "-C", str(_REPO_ROOT), "worktree", "add", "-B", branch, str(worktree), base],
        check=True,
        capture_output=True,
        text=True,
    )


def _install_guild_hook(worktree: Path) -> None:
    """Install the guild hook as the worktree's pre-commit/pre-push (worktree-scoped).

    Best-effort: enables ``extensions.worktreeConfig`` and points
    ``core.hooksPath`` at a worktree-local hooks dir, so the main repo and
    operator sessions keep their default (no) hooks.
    """
    hooks_dir = worktree / ".swarm-hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    for event in ("pre-commit", "pre-push"):
        hook = hooks_dir / event
        mode = "--staged" if event == "pre-commit" else "--push"
        hook.write_text(f'#!/usr/bin/env bash\nexec "{_GUILD_HOOK}" {mode}\n', encoding="utf-8")
        hook.chmod(0o755)
    subprocess.run(
        ["git", "-C", str(worktree), "config", "extensions.worktreeConfig", "true"],
        check=False,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(worktree), "config", "--worktree", "core.hooksPath", str(hooks_dir)],
        check=False,
        capture_output=True,
        text=True,
    )


def spawn_lead(
    guild: str,
    work_order_id: str,
    *,
    worktree_root: Path,
    queue: WorkOrderQueue | None = None,
    base: str = "origin/main",
    dry_run: bool = False,
    claude_bin: str = _DEFAULT_CLAUDE_BIN,
    permission_mode: str = _DEFAULT_PERMISSION_MODE,
    model: str | None = None,
) -> LeadInvocation | subprocess.Popen[bytes]:
    """Spawn (or, with ``dry_run``, plan) a Lead for ``work_order_id``.

    Returns the :class:`LeadInvocation` when ``dry_run`` (nothing is created or
    spawned); otherwise acquires the guild lock, creates the worktree, installs
    the hook, spawns ``claude -p`` (prompt on argv), and returns the ``Popen``.
    """
    if guild not in GUILDS:
        raise KeyError(f"unknown guild {guild!r}")
    q = queue if queue is not None else WorkOrderQueue()
    wo = q.get(work_order_id)
    short = _short(wo.id)
    worktree = Path(worktree_root) / f"lead-{guild}-{short}"
    branch = f"lead/{guild}/{short}"

    invocation = build_lead_invocation(
        guild,
        wo,
        worktree,
        branch,
        claude_bin=claude_bin,
        permission_mode=permission_mode,
        model=model,
    )
    if dry_run:
        return invocation

    _acquire_guild_lock(guild, q.root / "_locks", wo.id)
    _ensure_worktree(worktree, branch, base)
    _install_guild_hook(worktree)
    # Isolated, empty gh config dir so `gh` cannot reach the operator keyring.
    Path(invocation.env["GH_CONFIG_DIR"]).mkdir(parents=True, exist_ok=True)
    # Always-on session log for forensics (per-WO, append).
    log_dir = Path("optionsr_logs/swarm")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_fh = open(log_dir / f"{wo.id}.log", "ab", buffering=0)
    return subprocess.Popen(
        invocation.argv,
        cwd=str(worktree),
        env=invocation.env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
