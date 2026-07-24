"""Armed-tick checkout preflight (R13 / LOCK-035 amendment 001 §A6).

Between 2026-07-18 and 2026-07-21 the research loop adjudicated four generated
campaigns from a checkout of ``main`` that did not contain the DF-1 honest-data
gate (``optionsr.agents.research.data_gate``) and that had diverged from
``origin/main``. Their results are VOID under LOCK-035 am-001 A1(a); their
multiplicity spend stays COUNTED under A1(b). This module is the structural half
of that record: an ARMED tick refuses to run on a checkout it cannot show to be
current.

Three clauses, evaluated in order; the first that trips is the refusal reason:

(i)   **Enumerated required modules.** Every path in :data:`REQUIRED_MODULES`
      must exist in the running checkout. This is an *enumerated tripwire list*,
      not a general proof of currency — extending it is a code change.
(ii)  **HEAD contains the newest known upstream tip.** ``git merge-base
      --is-ancestor origin/main HEAD``. The loop performs no unconditional
      fetch, so ``origin/main`` is a remote-tracking ref of bounded-but-unknown
      age. Whether this clause refreshes it first, and how it behaves when that
      refresh fails, is the operator-configured policy knob
      :data:`FETCH_MODE_ENV` (``off`` / ``soft`` / ``hard``). An UNRESOLVABLE
      ``origin/main`` is a refusal: a checkout with no upstream witness cannot be
      shown to be current.
(iii) **No dirty tracked governance path.** ``git diff --name-only HEAD -- …``
      over :data:`GOVERNANCE_PATHS` — *tracked modifications only*. Untracked
      files are deliberately NOT a trigger, so a scratch file under ``src/`` or a
      new ``_staging`` draft cannot refuse every tick.

HONEST LIMITATION (inscribed in LOCK-035 am-001 A6 as well, so no later reader
over-reads this gate): with ``FETCH_MODE_ENV=off`` clause (ii) proves only that
HEAD contains the *last-fetched* ``origin/main`` and can pass against an
arbitrarily stale remote-tracking ref. It would NOT by itself have caught the
2026-07-18/20 incident — local ``main`` was AHEAD of the then-cached
``origin/main``, and ``data_gate.py`` did not exist on any ref until 2026-07-22.
Clause (i) is what would have caught that incident.

Ordering contract (LOCK-035 am-001 A6): the caller MUST evaluate this only when
the tick is ARMED and only AFTER
``optionsr.agents.research.controls.SafetyControls.preflight_halt_reason``, so a
disabled / killed / capped / over-budget tick stays byte-identical and still
touches no network.

Every reason string is a single line (it is written into a
``CYCLES_LEDGER.md`` row's ``detail`` column). No function here raises: an
unexpected git/OS failure is itself a refusal, never a traceback into the
scheduler.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

__all__ = [
    "FETCH_MODE_ENV",
    "FETCH_MODES",
    "GOVERNANCE_PATHS",
    "REQUIRED_MODULES",
    "UPSTREAM_REF",
    "checkout_halt_reason",
    "resolve_fetch_mode",
]

#: Clause (i). Repo-relative paths that MUST exist in the running checkout.
#: Enumerated tripwire list, NOT a general staleness proof (see module docstring).
#: ``data_gate.py`` is the DF-1 honest-data gate whose absence defines the taint
#: LOCK-035 am-001 disposes of.
REQUIRED_MODULES: tuple[str, ...] = ("src/optionsr/agents/research/data_gate.py",)

#: Clause (iii). Repo-relative paths whose TRACKED working-tree divergence means
#: the running code / config / binding record is not the committed one. Chosen to
#: cover everything that changes what the loop MEASURES (``src``, ``scripts``,
#: ``config``) or what BINDS it (decisions, the two trial manifests, the model
#: registry, CLAUDE.md, CI), and to exclude every path the loop itself writes so
#: the gate cannot self-block.
GOVERNANCE_PATHS: tuple[str, ...] = (
    "src",
    "scripts",
    "config",
    "models/registry.yaml",
    ".github/workflows",
    "optionsr_logs/decisions",
    "optionsr_logs/trial_manifest.json",
    "optionsr_logs/generated_trial_manifest.json",
    "CLAUDE.md",
)

#: Clause (ii). The upstream witness and how to refresh it.
UPSTREAM_REF = "origin/main"
_UPSTREAM_REMOTE = "origin"
_UPSTREAM_BRANCH = "main"

#: Operator-configured fetch policy (LOCK-035 am-001 A6 leaves the VALUE to the
#: operator; the code only implements the three modes).
#:
#: * ``off``  — never touch the network; compare against the cached ref as-is.
#: * ``soft`` — best-effort refresh; ANY fetch failure (offline, auth, timeout)
#:              falls back to the cached ref and does NOT by itself refuse.
#: * ``hard`` — refresh required; a fetch failure is a refusal.
FETCH_MODE_ENV = "OPTIONSR_CHECKOUT_PREFLIGHT_FETCH"
FETCH_MODES: tuple[str, ...] = ("off", "soft", "hard")
_DEFAULT_FETCH_MODE = "soft"

# Bounded timeouts. Local plumbing is fast; the fetch is the only network call and
# is deliberately short so an armed tick can never hang on a dead remote.
_GIT_TIMEOUT_S = 10
_FETCH_TIMEOUT_S = 20

_PREFIX = "checkout preflight (LOCK-035 am-001 A6): "


class _GitResult:
    __slots__ = ("ok", "out")

    def __init__(self, ok: bool, out: str) -> None:
        self.ok = ok
        self.out = out


def _git(repo_root: Path, *args: str, timeout: int = _GIT_TIMEOUT_S) -> _GitResult:
    """Run ``git -C repo_root <args>``. Never raises; failure is ``ok=False``."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return _GitResult(False, "")
    return _GitResult(proc.returncode == 0, proc.stdout.strip())


def resolve_fetch_mode(env: dict[str, str] | None = None) -> str:
    """Return the configured fetch mode, defaulting to :data:`_DEFAULT_FETCH_MODE`.

    An unset or unrecognised value falls back to the default rather than
    refusing: a typo in an environment variable must not silently become a
    different policy, and the default is the safe middle (refresh best-effort,
    never fail on a network error).
    """
    source = os.environ if env is None else env
    value = str(source.get(FETCH_MODE_ENV, "")).strip().lower()
    return value if value in FETCH_MODES else _DEFAULT_FETCH_MODE


def _missing_required_modules(repo_root: Path) -> list[str]:
    return [rel for rel in REQUIRED_MODULES if not (repo_root / rel).exists()]


def _upstream_reason(repo_root: Path, *, fetch_mode: str) -> str | None:
    """Clause (ii). ``None`` when HEAD contains the newest known upstream tip."""
    fetch_note = ""
    if fetch_mode in ("soft", "hard"):
        fetched = _git(
            repo_root,
            "fetch",
            "--quiet",
            _UPSTREAM_REMOTE,
            _UPSTREAM_BRANCH,
            timeout=_FETCH_TIMEOUT_S,
        )
        if not fetched.ok:
            if fetch_mode == "hard":
                return (
                    f"{_PREFIX}could not refresh {UPSTREAM_REF} and "
                    f"{FETCH_MODE_ENV}=hard requires it"
                )
            fetch_note = (
                f"; {UPSTREAM_REF} could not be refreshed ({FETCH_MODE_ENV}=soft) "
                f"so it may be stale"
            )
    else:
        fetch_note = (
            f"; {UPSTREAM_REF} is a cached remote-tracking ref of unknown age "
            f"({FETCH_MODE_ENV}=off)"
        )

    upstream = _git(repo_root, "rev-parse", "--verify", "--quiet", f"{UPSTREAM_REF}^{{commit}}")
    if not upstream.ok or not upstream.out:
        return (
            f"{_PREFIX}{UPSTREAM_REF} is unresolvable in this checkout, so the "
            f"running code cannot be shown to be current (fail-closed)"
        )
    head = _git(repo_root, "rev-parse", "--verify", "--quiet", "HEAD")
    contains = _git(repo_root, "merge-base", "--is-ancestor", upstream.out, "HEAD")
    if not contains.ok:
        return (
            f"{_PREFIX}HEAD ({head.out[:12] or 'unknown'}) does not contain "
            f"{UPSTREAM_REF} ({upstream.out[:12]}){fetch_note}"
        )
    return None


def _dirty_governance_reason(repo_root: Path) -> str | None:
    """Clause (iii). Tracked modifications only — untracked files never trigger."""
    diff = _git(repo_root, "diff", "--name-only", "HEAD", "--", *GOVERNANCE_PATHS)
    if not diff.ok:
        return (
            f"{_PREFIX}could not read the working-tree state of the governance "
            f"paths, so the running code cannot be shown to match HEAD (fail-closed)"
        )
    dirty = sorted({line.strip() for line in diff.out.splitlines() if line.strip()})
    if dirty:
        shown = ", ".join(dirty[:5])
        more = f" (+{len(dirty) - 5} more)" if len(dirty) > 5 else ""
        return (
            f"{_PREFIX}tracked governance paths are modified relative to HEAD, "
            f"so the running code is not the committed code: {shown}{more}"
        )
    return None


def checkout_halt_reason(
    repo_root: Path | str,
    *,
    fetch_mode: str | None = None,
) -> str | None:
    """Return a single-line refusal reason for an ARMED tick, or ``None`` to proceed.

    :param repo_root: the checkout the loop is running from.
    :param fetch_mode: override the operator-configured policy (tests only).

    Fail-closed: anything that prevents the check from being carried out — no
    git, not a work tree, an unreadable index — is itself a refusal.
    """
    root = Path(repo_root)
    mode = resolve_fetch_mode() if fetch_mode is None else fetch_mode
    if mode not in FETCH_MODES:
        mode = _DEFAULT_FETCH_MODE

    inside = _git(root, "rev-parse", "--is-inside-work-tree")
    if not inside.ok or inside.out != "true":
        return (
            f"{_PREFIX}{root} is not a usable git work tree, so the running code "
            f"cannot be identified (fail-closed)"
        )

    missing = _missing_required_modules(root)
    if missing:
        return (
            f"{_PREFIX}this checkout is missing required governance module(s): "
            f"{', '.join(missing)}"
        )

    upstream = _upstream_reason(root, fetch_mode=mode)
    if upstream is not None:
        return upstream

    return _dirty_governance_reason(root)
