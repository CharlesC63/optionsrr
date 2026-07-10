"""Secret-value redaction for worklogs, memos, tool logs, and tracebacks (rail R7).

The 2026-07-10 red-team mandated that every operator-visible artifact the
autonomous loop emits (tool-call logs, memo payloads, PR bodies, captured
exceptions) is routed through a filter that strips anything matching the
credential VALUES in ``~/.optionsrr/.env``. A failed API call must never
surface an auth header.

Only value-bearing credentials are redacted (env names containing KEY / TOKEN /
SECRET / PASSWORD, values >= 8 chars). Config identifiers (profile names,
hostnames, bucket names) are deliberately NOT redacted — they appear throughout
committed history and redacting e.g. ``127.0.0.1`` would shred logs (G-1 scan
finding, 2026-07-10).
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

__all__ = ["redact", "secret_values"]

_DOTFILE = Path.home() / ".optionsrr" / ".env"
_CREDENTIAL_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD", re.IGNORECASE)
_MIN_LEN = 8


@lru_cache(maxsize=4)
def secret_values(dotfile: str | None = None) -> tuple[tuple[str, str], ...]:
    """(env_name, value) pairs to redact, from the dotfile + live process env.

    Cached per-path (the dotfile does not change mid-run). Never raises: an
    unreadable dotfile contributes nothing.
    """
    pairs: dict[str, str] = {}
    path = Path(dotfile) if dotfile else _DOTFILE
    try:
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            name = name.strip().removeprefix("export ").strip()
            value = value.strip().strip("\"'")
            if _CREDENTIAL_NAME.search(name) and len(value) >= _MIN_LEN:
                pairs[name] = value
    except OSError:
        pass
    for name, value in os.environ.items():
        if _CREDENTIAL_NAME.search(name) and len(value) >= _MIN_LEN:
            pairs.setdefault(name, value)
    # Longest values first so overlapping secrets never leave fragments.
    return tuple(sorted(pairs.items(), key=lambda kv: -len(kv[1])))


def redact(text: str, *, dotfile: str | None = None) -> str:
    """Replace every known credential value in *text* with ``[REDACTED:<NAME>]``."""
    if not text:
        return text
    for name, value in secret_values(dotfile):
        if value in text:
            text = text.replace(value, f"[REDACTED:{name}]")
    return text
