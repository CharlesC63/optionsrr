"""Alpaca credential resolution + redaction + .env fallback tests (LOCK-029 amendment-1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.broker.config import (
    AlpacaCredentials,
    load_dotenv_value,
    resolve_alpaca_credentials,
)
from optionsr.agents.broker.errors import BrokerAuthError

# tests/agents/broker/test_alpaca_config.py -> parents[3] == repo root
_REPO_ROOT = Path(__file__).resolve().parents[3]

_PAPER_ENV = {
    "ALPACA_PAPER_API_KEY": "paper-key",
    "ALPACA_PAPER_API_SECRET": "paper-secret",
}


# --- redaction -------------------------------------------------------------


def test_credentials_repr_redacts_token_material() -> None:
    creds = AlpacaCredentials(env="paper", api_key="THE_KEY", api_secret="THE_SECRET")
    for rendered in (repr(creds), str(creds), f"{creds}"):
        assert "THE_KEY" not in rendered
        assert "THE_SECRET" not in rendered
        assert "<redacted>" in rendered
    # the secret bytes are nowhere in the rendered string
    assert "THE_KEY" not in repr(creds)
    assert "THE_SECRET" not in repr(creds)


# --- resolution ------------------------------------------------------------


def test_resolve_from_environ() -> None:
    creds = resolve_alpaca_credentials("paper", environ=_PAPER_ENV)
    assert creds.env == "paper"
    assert creds.api_key == "paper-key"
    assert creds.api_secret == "paper-secret"


def test_resolve_defaults_to_paper() -> None:
    creds = resolve_alpaca_credentials(environ=_PAPER_ENV)
    assert creds.env == "paper"


def test_resolve_missing_raises_without_leaking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Isolate BOTH dotfile fallbacks: the operator's real repo-root .env now
    # exists with live paper credentials (2026-07-30), so without isolation
    # this test would resolve them instead of raising — a test must never
    # read live operator state.
    from optionsr.agents.broker import config as broker_config

    monkeypatch.setattr(broker_config, "_REPO_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    sentinel = "RESOLVED_SENTINEL_VALUE_4471"
    with pytest.raises(BrokerAuthError) as exc:
        resolve_alpaca_credentials("paper", environ={"ALPACA_PAPER_API_KEY": sentinel})
    msg = str(exc.value)
    assert "ALPACA_PAPER_API_SECRET" in msg
    assert sentinel not in msg  # a resolved credential value is never echoed


def test_resolve_from_dotfile(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ALPACA_PAPER_API_KEY=dot-key  # inline comment\n" 'ALPACA_PAPER_API_SECRET="dot-secret"\n',
        encoding="utf-8",
    )
    creds = resolve_alpaca_credentials("paper", environ={}, dotfile=env_file)
    assert creds.api_key == "dot-key"
    assert creds.api_secret == "dot-secret"


def test_process_env_beats_dotfile(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ALPACA_PAPER_API_KEY=dot-key\nALPACA_PAPER_API_SECRET=dot-secret\n",
        encoding="utf-8",
    )
    creds = resolve_alpaca_credentials(
        "paper",
        environ={"ALPACA_PAPER_API_KEY": "env-wins"},
        dotfile=env_file,
    )
    assert creds.api_key == "env-wins"  # process env
    assert creds.api_secret == "dot-secret"  # dotfile


def test_resolve_rejects_bad_env() -> None:
    with pytest.raises(ValueError):
        resolve_alpaca_credentials("live", environ=_PAPER_ENV)  # type: ignore[arg-type]


# --- shared dotenv parser edge cases (port of the tastytrade cases) ---------


def test_load_dotenv_missing_file(tmp_path: Path) -> None:
    assert load_dotenv_value(tmp_path / "nope.env", "ALPACA_PAPER_API_KEY") is None


def test_load_dotenv_quoted_value_with_hash(tmp_path: Path) -> None:
    # A '#' inside a quoted value is part of the value, not an inline comment.
    env_file = tmp_path / ".env"
    env_file.write_text('ALPACA_PAPER_API_SECRET="ab#cd#ef"\n', encoding="utf-8")
    assert load_dotenv_value(env_file, "ALPACA_PAPER_API_SECRET") == "ab#cd#ef"


def test_load_dotenv_unquoted_inline_comment(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("ALPACA_PAPER_API_KEY=plainval   # a comment\n", encoding="utf-8")
    assert load_dotenv_value(env_file, "ALPACA_PAPER_API_KEY") == "plainval"


def test_load_dotenv_blank_lines_and_unterminated_quote(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        '\n\n# comment only\nALPACA_PAPER_API_KEY="unterminated\n',
        encoding="utf-8",
    )
    # best-effort: an unterminated quote yields the remainder verbatim.
    assert load_dotenv_value(env_file, "ALPACA_PAPER_API_KEY") == "unterminated"


# --- .env.example hygiene --------------------------------------------------


def test_env_example_declares_alpaca_vars_as_empty_placeholders() -> None:
    lines = (_REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    declared: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        declared[key.strip()] = value.split("#", 1)[0].strip()
    for var in ("ALPACA_PAPER_API_KEY", "ALPACA_PAPER_API_SECRET"):
        assert var in declared, f"{var} missing from .env.example"
        assert declared[var] == "", f"{var} must be a placeholder (empty) in .env.example"
