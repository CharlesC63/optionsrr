"""Anthropic credential resolution for the loop's LLM agents (LOCK-030).

The Hypothesis agent and the three Board reviewers call Claude headless on the
scheduler, where Max OAuth does not apply, so they authenticate via
``ANTHROPIC_API_KEY`` resolved from ``~/.optionsrr/.env`` ONLY -- same hygiene as
``MASSIVE_API_KEY`` / ``UW_API_KEY`` (env/dotfile, never hardcoded, fail-loud if
absent, never logged). The deterministic pipeline makes no LLM calls and needs no
key.
"""

from __future__ import annotations

import os
from pathlib import Path

__all__ = ["ANTHROPIC_DOTFILE", "ANTHROPIC_ENV_VAR", "AnthropicAuthError", "resolve_anthropic_key"]

ANTHROPIC_ENV_VAR = "ANTHROPIC_API_KEY"
ANTHROPIC_DOTFILE = Path.home() / ".optionsrr" / ".env"


class AnthropicAuthError(RuntimeError):
    """Raised when ANTHROPIC_API_KEY cannot be resolved."""


def _load_dotfile_value(path: Path, key: str) -> str | None:
    if not path.is_file():
        return None
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == key:
                return v.split("#", 1)[0].strip().strip('"').strip("'") or None
    except OSError:
        return None
    return None


def resolve_anthropic_key(
    *,
    env_var: str = ANTHROPIC_ENV_VAR,
    dotfile: Path = ANTHROPIC_DOTFILE,
    environ: dict[str, str] | None = None,
) -> str:
    """Resolve the Anthropic key from the process env, then ``~/.optionsrr/.env``.

    Fails loud (never returns an empty/partial key, never logs the value).
    """
    src = os.environ if environ is None else environ
    val = src.get(env_var)
    if val and val.strip():
        return val.strip()
    dot = _load_dotfile_value(dotfile, env_var)
    if dot:
        return dot
    raise AnthropicAuthError(
        f"No Anthropic key found (tried env {env_var!r}, dotfile {dotfile}). "
        f"Set {env_var} in ~/.optionsrr/.env. Never hardcode or commit it."
    )
