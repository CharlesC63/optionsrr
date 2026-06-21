"""Broker credential resolution (LOCK-028; LOCK-029 amendment-1).

Credentials arrive ONLY via the environment, with a fallback to a git-ignored
project-root ``.env`` (the operator-selected source). They are NEVER hardcoded,
NEVER committed, and NEVER logged. Every credential object redacts on
``repr``/``str`` so token material cannot leak into a traceback or a log line.

Environment variable sets::

    tastytrade prod   TT_ENV, TT_CLIENT_ID, TT_CLIENT_SECRET, TT_REFRESH_TOKEN
    tastytrade cert   TT_CERT_CLIENT_ID, TT_CERT_CLIENT_SECRET, TT_CERT_REFRESH_TOKEN
    alpaca paper      ALPACA_PAPER_API_KEY, ALPACA_PAPER_API_SECRET

A ``.env.example`` carries placeholders only; ``.env`` is git-ignored.

``BrokerEnv`` spans both venues: ``"cert"``/``"prod"`` are the tastytrade
environments (LOCK-028); ``"paper"`` is the Alpaca paper venue (LOCK-029
amendment-1 §A4). Each adapter accepts only its own subset of the Literal.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from optionsr.agents.broker.errors import BrokerAuthError

__all__ = [
    "AlpacaCredentials",
    "TastytradeCredentials",
    "load_dotenv_value",
    "resolve_alpaca_credentials",
    "resolve_credentials",
]

BrokerEnv = Literal["cert", "paper", "prod"]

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
# Alpaca paper venue (LOCK-029 amendment-1 §A4). One API key/secret pair; the
# venue is hardcoded to paper in the adapter (no live Alpaca path exists).
_ALPACA_PAPER_VARS: dict[str, str] = {
    "api_key": "ALPACA_PAPER_API_KEY",
    "api_secret": "ALPACA_PAPER_API_SECRET",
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


@dataclass(frozen=True)
class AlpacaCredentials:
    """Resolved Alpaca paper API key/secret. Redacts on repr/str.

    ``env`` is ``"paper"`` only -- there is no live Alpaca path. A wider env
    would require a future LOCK, not a constructor argument.
    """

    env: Literal["paper"]
    api_key: str
    api_secret: str

    def __repr__(self) -> str:  # never leak token material
        return f"AlpacaCredentials(env={self.env!r}, api_key=<redacted>, api_secret=<redacted>)"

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


def resolve_alpaca_credentials(
    env: Literal["paper"] = "paper",
    *,
    environ: dict[str, str] | None = None,
    dotfile: Path | None = None,
) -> AlpacaCredentials:
    """Resolve the Alpaca paper key/secret from process env then a ``.env``.

    Resolution order per field mirrors :func:`resolve_credentials`: process
    environment, then the explicit ``dotfile`` (if given), then ``$CWD/.env``,
    then the repo-root ``.env``. Fails loud (``BrokerAuthError``) on any missing
    field -- never proceeds with partial credentials. Only ``env="paper"`` is
    accepted (there is no live Alpaca path).
    """
    if env != "paper":
        raise ValueError(f"Alpaca env must be 'paper', got {env!r}")
    src = dict(os.environ if environ is None else environ)
    dotfiles: tuple[Path, ...] = tuple(
        p for p in (dotfile, Path.cwd() / ".env", _REPO_ROOT / ".env") if p is not None
    )

    resolved: dict[str, str] = {}
    missing: list[str] = []
    for field, var_name in _ALPACA_PAPER_VARS.items():
        value = _resolve_value(var_name, src, dotfiles)
        if value is None:
            missing.append(var_name)
        else:
            resolved[field] = value

    if missing:
        raise BrokerAuthError(
            f"Missing Alpaca paper credentials: {', '.join(sorted(missing))}. "
            "Set them in the environment or a git-ignored project-root .env "
            "(see .env.example). Never commit credential values."
        )

    return AlpacaCredentials(
        env="paper",
        api_key=resolved["api_key"],
        api_secret=resolved["api_secret"],
    )
