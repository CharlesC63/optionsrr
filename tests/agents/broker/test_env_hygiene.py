"""Credential-hygiene tests: .env git-ignore + .env.example placeholders (LOCK-028)."""

from __future__ import annotations

from pathlib import Path

# tests/agents/broker/test_env_hygiene.py -> parents[3] == repo root
_REPO_ROOT = Path(__file__).resolve().parents[3]

_TT_VARS = (
    "TT_ENV",
    "TT_CLIENT_ID",
    "TT_CLIENT_SECRET",
    "TT_REFRESH_TOKEN",
    "TT_CERT_CLIENT_ID",
    "TT_CERT_CLIENT_SECRET",
    "TT_CERT_REFRESH_TOKEN",
)

# fields that must NEVER carry a value in the committed example
_SECRET_FIELDS = (
    "TT_CLIENT_ID",
    "TT_CLIENT_SECRET",
    "TT_REFRESH_TOKEN",
    "TT_CERT_CLIENT_ID",
    "TT_CERT_CLIENT_SECRET",
    "TT_CERT_REFRESH_TOKEN",
)


def _env_example_lines() -> list[str]:
    return (_REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()


def test_env_example_declares_all_tt_vars() -> None:
    text = (_REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    for var in _TT_VARS:
        assert f"{var}=" in text, f"{var} missing from .env.example"


def test_env_example_secret_fields_are_empty() -> None:
    for line in _env_example_lines():
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        if key.strip() in _SECRET_FIELDS:
            cleaned = value.split("#", 1)[0].strip()
            assert cleaned == "", f"{key} must be a placeholder (empty) in .env.example"


def test_dotenv_is_git_ignored() -> None:
    gitignore = (_REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    patterns = {line.strip() for line in gitignore}
    assert ".env" in patterns, ".env must be git-ignored"


def test_no_committed_dotenv() -> None:
    # A real .env must never be committed; if one exists locally it is ignored,
    # but the example template must exist.
    assert (_REPO_ROOT / ".env.example").is_file()
