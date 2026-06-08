"""Tests for Anthropic key resolution (LOCK-030 D6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.research.auth import AnthropicAuthError, resolve_anthropic_key


def test_resolve_from_environ() -> None:
    key = resolve_anthropic_key(environ={"ANTHROPIC_API_KEY": "sk-ant-test"}, dotfile=Path("/nope"))
    assert key == "sk-ant-test"


def test_resolve_from_dotfile(tmp_path: Path) -> None:
    df = tmp_path / ".env"
    df.write_text('ANTHROPIC_API_KEY="sk-ant-fromdot"  # comment\n', encoding="utf-8")
    key = resolve_anthropic_key(environ={}, dotfile=df)
    assert key == "sk-ant-fromdot"


def test_env_beats_dotfile(tmp_path: Path) -> None:
    df = tmp_path / ".env"
    df.write_text("ANTHROPIC_API_KEY=sk-ant-dot\n", encoding="utf-8")
    key = resolve_anthropic_key(environ={"ANTHROPIC_API_KEY": "sk-ant-env"}, dotfile=df)
    assert key == "sk-ant-env"


def test_fail_loud_when_absent(tmp_path: Path) -> None:
    with pytest.raises(AnthropicAuthError) as exc:
        resolve_anthropic_key(environ={}, dotfile=tmp_path / "missing.env")
    # the error names the env var + dotfile but never a value
    assert "ANTHROPIC_API_KEY" in str(exc.value)
    assert "~/.optionsrr/.env" in str(exc.value) or ".optionsrr" in str(exc.value)


def test_empty_env_falls_through_to_dotfile(tmp_path: Path) -> None:
    df = tmp_path / ".env"
    df.write_text("ANTHROPIC_API_KEY=sk-ant-dot\n", encoding="utf-8")
    key = resolve_anthropic_key(environ={"ANTHROPIC_API_KEY": "   "}, dotfile=df)
    assert key == "sk-ant-dot"
