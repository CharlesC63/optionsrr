"""Credential resolution + redaction tests (LOCK-028)."""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.broker.config import (
    TastytradeCredentials,
    load_dotenv_value,
    resolve_credentials,
)
from optionsr.agents.broker.errors import BrokerAuthError

_CERT_ENV = {
    "TT_CERT_CLIENT_ID": "cert-id",
    "TT_CERT_CLIENT_SECRET": "cert-secret",
    "TT_CERT_REFRESH_TOKEN": "cert-refresh",
}
_PROD_ENV = {
    "TT_CLIENT_ID": "prod-id",
    "TT_CLIENT_SECRET": "prod-secret",
    "TT_REFRESH_TOKEN": "prod-refresh",
}


def test_credentials_repr_redacts_token_material() -> None:
    creds = TastytradeCredentials(
        env="cert",
        client_id="THE_ID",
        client_secret="THE_SECRET",
        refresh_token="THE_REFRESH",
    )
    for rendered in (repr(creds), str(creds), f"{creds}"):
        assert "THE_SECRET" not in rendered
        assert "THE_REFRESH" not in rendered
        assert "THE_ID" not in rendered
        assert "<redacted>" in rendered


def test_resolve_from_environ_cert() -> None:
    creds = resolve_credentials("cert", environ=_CERT_ENV)
    assert creds.env == "cert"
    assert creds.client_id == "cert-id"
    assert creds.client_secret == "cert-secret"
    assert creds.refresh_token == "cert-refresh"


def test_resolve_from_environ_prod() -> None:
    creds = resolve_credentials("prod", environ=_PROD_ENV)
    assert creds.env == "prod"
    assert creds.client_id == "prod-id"


def test_resolve_missing_raises_without_leaking() -> None:
    sentinel = "RESOLVED_SENTINEL_VALUE_9173"
    with pytest.raises(BrokerAuthError) as exc:
        resolve_credentials("cert", environ={"TT_CERT_CLIENT_ID": sentinel})
    msg = str(exc.value)
    assert "TT_CERT_CLIENT_SECRET" in msg
    assert "TT_CERT_REFRESH_TOKEN" in msg
    assert sentinel not in msg  # a resolved credential value is never echoed


def test_resolve_from_dotfile(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TT_CERT_CLIENT_ID=dot-id\n"
        "TT_CERT_CLIENT_SECRET=dot-secret  # inline comment\n"
        'TT_CERT_REFRESH_TOKEN="dot-refresh"\n',
        encoding="utf-8",
    )
    creds = resolve_credentials("cert", environ={}, dotfile=env_file)
    assert creds.client_id == "dot-id"
    assert creds.client_secret == "dot-secret"
    assert creds.refresh_token == "dot-refresh"


def test_process_env_beats_dotfile(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TT_CERT_CLIENT_ID=dot-id\n"
        "TT_CERT_CLIENT_SECRET=dot-secret\n"
        "TT_CERT_REFRESH_TOKEN=dot-refresh\n",
        encoding="utf-8",
    )
    creds = resolve_credentials(
        "cert",
        environ={"TT_CERT_CLIENT_ID": "env-wins", **{}},
        dotfile=env_file,
    )
    # client_id from process env, the rest from the dotfile
    assert creds.client_id == "env-wins"
    assert creds.client_secret == "dot-secret"


def test_load_dotenv_value_missing_file(tmp_path: Path) -> None:
    assert load_dotenv_value(tmp_path / "nope.env", "TT_CERT_CLIENT_ID") is None


def test_load_dotenv_quoted_value_with_hash(tmp_path: Path) -> None:
    # A '#' inside a quoted value is part of the value, not an inline comment.
    env_file = tmp_path / ".env"
    env_file.write_text('TT_CERT_CLIENT_SECRET="ab#cd#ef"\n', encoding="utf-8")
    assert load_dotenv_value(env_file, "TT_CERT_CLIENT_SECRET") == "ab#cd#ef"


def test_load_dotenv_unquoted_inline_comment(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("TT_CERT_CLIENT_ID=plainval   # a comment\n", encoding="utf-8")
    assert load_dotenv_value(env_file, "TT_CERT_CLIENT_ID") == "plainval"


def test_resolve_rejects_bad_env() -> None:
    with pytest.raises(ValueError):
        resolve_credentials("paper", environ=_CERT_ENV)  # type: ignore[arg-type]
