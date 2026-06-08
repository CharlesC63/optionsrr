"""tastytrade credential resolution (LOCK-028).

Credentials arrive ONLY via the environment, with a fallback to a git-ignored
project-root ``.env`` (the operator-selected source). They are NEVER hardcoded,
NEVER committed, and NEVER logged. The credential object redacts on ``repr``/``str``
so token material cannot leak into a traceback or a log line.

Environment variable sets::

    prod   TT_ENV, TT_CLIENT_ID, TT_CLIENT_SECRET, TT_REFRESH_TOKEN
    cert   TT_CERT_CLIENT_ID, TT_CERT_CLIENT_SECRET, TT_CERT_REFRESH_TOKEN

A ``.env.example`` carries placeholders only; ``.env`` is git-ignored.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from optionsr.agents.broker.errors import BrokerAuthError

__all__ = ["TastytradeCredentials", "load_dotenv_value", "resolve_credentials"]

BrokerEnv = Literal["cert", "prod"]

# This file: src/optionsr/agents/broker/config.py
#   parents[0]=broker [1]=agents [2]=optionsr [3]=src [4]=repo root
_REPO_ROOT = Path(__file__).resolve().parents[4]

_PROD_VARS: dict[str, str] = {
    "client_id": "TT_CLIENT_ID",
    "client_secret": "TT_CLIENT_SECRET",
    "refresh_token": "TT_REFRESH_TOKEN",
}
_CERT_VARS: dict[str, str] = {
    "client_id": "TT_CERT_CLIENT_ID",
    "client_secret": "TT_CERT_CLIENT_SECRET",
    "refresh_token": "TT_CERT_REFRESH_TOKEN",
}


@dataclass(frozen=True)
class TastytradeCredentials:
    """Resolved OAuth credentials for one environment. Redacts on repr/str."""

    env: BrokerEnv
    client_id: str
    client_secret: str
    refresh_token: str

    def __repr__(self) -> str:  # never leak token material
        return f"TastytradeCredentials(env={self.env!r}, client_id=<redacted>, client_secret=<redacted>, refresh_token=<redacted>)"

    __str__ = __repr__


def load_dotenv_value(path: Path, key: str) -> str | None:
    """Parse ``key=value`` from a tiny ``.env`` dotfile. None if absent/unreadable."""
    if not path.is_file():
        return None
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == key:
                v = v.strip()
                if v and v[0] in ("'", '"'):
                    # quoted value: take the quoted span verbatim (a '#' inside
                    # the quotes is part of the value, not an inline comment).
                    quote = v[0]
                    end = v.find(quote, 1)
                    if end != -1:
                        return v[1:end] or None
                    v = v[1:]  # unterminated quote: best-effort
                else:
                    # unquoted value: a '#' begins an inline comment.
                    v = v.split("#", 1)[0].strip()
                return v or None
    except OSError:
        return None
    return None


def _resolve_value(
    key: str,
    environ: dict[str, str],
    dotfiles: tuple[Path, ...],
) -> str | None:
    val = environ.get(key)
    if val:
        return val.strip()
    for df in dotfiles:
        dv = load_dotenv_value(df, key)
        if dv:
            return dv
    return None


def resolve_credentials(
    env: BrokerEnv,
    *,
    environ: dict[str, str] | None = None,
    dotfile: Path | None = None,
) -> TastytradeCredentials:
    """Resolve the credential set for ``env`` from process env then a ``.env``.

    Resolution order per field: process environment, then the explicit
    ``dotfile`` (if given), then ``$CWD/.env``, then the repo-root ``.env``.
    Fails loud (``BrokerAuthError``) if any field is missing -- never silently
    proceeds with partial credentials.
    """
    if env not in ("cert", "prod"):
        raise ValueError(f"env must be 'cert' or 'prod', got {env!r}")
    src = dict(os.environ if environ is None else environ)
    dotfiles: tuple[Path, ...] = tuple(
        p for p in (dotfile, Path.cwd() / ".env", _REPO_ROOT / ".env") if p is not None
    )

    var_map = _CERT_VARS if env == "cert" else _PROD_VARS
    resolved: dict[str, str] = {}
    missing: list[str] = []
    for field, var_name in var_map.items():
        value = _resolve_value(var_name, src, dotfiles)
        if value is None:
            missing.append(var_name)
        else:
            resolved[field] = value

    if missing:
        raise BrokerAuthError(
            f"Missing tastytrade {env} credentials: {', '.join(sorted(missing))}. "
            "Set them in the environment or a git-ignored project-root .env "
            "(see .env.example). Never commit credential values."
        )

    return TastytradeCredentials(
        env=env,
        client_id=resolved["client_id"],
        client_secret=resolved["client_secret"],
        refresh_token=resolved["refresh_token"],
    )
