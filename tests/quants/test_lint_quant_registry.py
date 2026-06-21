"""Tests for scripts/lint_quant_registry.py — LOCK-041 §D7.4."""

from __future__ import annotations

import textwrap

import pytest

from scripts.lint_quant_registry import LintError, lint


# ----- helpers -----


def _registry(quants_block: str = "[]") -> str:
    return textwrap.dedent(
        f"""\
        version: 1
        quants: {quants_block}
        """
    )


def _entry(
    qid: str = "alice",
    authority_class: str = "llm_advisory",
    created_at: str = "2026-06-21T05:00:00Z",
    lock_ref: str = "LOCK-044",
    status: str = "active",
    retired_at: str | None = None,
    retired_lock_ref: str | None = None,
) -> str:
    ra = "null" if retired_at is None else f'"{retired_at}"'
    rl = "null" if retired_lock_ref is None else f'"{retired_lock_ref}"'
    return textwrap.dedent(
        f"""\
        - id: {qid}
          authority_class: {authority_class}
          created_at: "{created_at}"
          lock_ref: {lock_ref}
          status: {status}
          retired_at: {ra}
          retired_lock_ref: {rl}
        """
    )


def _wrap(entries: str) -> str:
    indented = textwrap.indent(entries, "  ")
    return f"version: 1\nquants:\n{indented}"


# ----- happy paths -----


def test_empty_registry_passes() -> None:
    lint(_registry("[]"))


def test_single_active_quant_passes() -> None:
    lint(_wrap(_entry()))


def test_multiple_distinct_quants_pass() -> None:
    block = _entry("alice") + _entry("bob", lock_ref="LOCK-045")
    lint(_wrap(block))


def test_retired_quant_with_both_fields_passes() -> None:
    block = _entry(
        status="retired",
        retired_at="2026-07-01T00:00:00Z",
        retired_lock_ref="LOCK-099",
    )
    lint(_wrap(block))


# ----- shape failures -----


def test_missing_version_fails() -> None:
    with pytest.raises(LintError, match="version must be 1"):
        lint("quants: []\n")


def test_wrong_version_fails() -> None:
    with pytest.raises(LintError, match="version must be 1"):
        lint("version: 2\nquants: []\n")


def test_quants_not_list_fails() -> None:
    with pytest.raises(LintError, match="'quants' must be a list"):
        lint("version: 1\nquants: not_a_list\n")


def test_malformed_yaml_fails() -> None:
    with pytest.raises(LintError, match="YAML parse error"):
        lint("version: 1\nquants: [\n")


# ----- entry-level failures -----


def test_bad_id_regex_uppercase_fails() -> None:
    with pytest.raises(LintError, match="fails regex"):
        lint(_wrap(_entry(qid="Alice")))


def test_bad_id_regex_too_short_fails() -> None:
    with pytest.raises(LintError, match="fails regex"):
        lint(_wrap(_entry(qid="a")))


def test_bad_id_regex_starts_with_digit_fails() -> None:
    with pytest.raises(LintError, match="fails regex"):
        lint(_wrap(_entry(qid="1alice")))


def test_invalid_authority_class_fails() -> None:
    with pytest.raises(LintError, match="authority_class"):
        lint(_wrap(_entry(authority_class="operator")))


def test_invalid_status_fails() -> None:
    with pytest.raises(LintError, match="status"):
        lint(_wrap(_entry(status="paused")))


def test_active_with_retired_at_fails() -> None:
    with pytest.raises(LintError, match="active must have null"):
        lint(
            _wrap(
                _entry(
                    status="active",
                    retired_at="2026-07-01T00:00:00Z",
                    retired_lock_ref="LOCK-099",
                )
            )
        )


def test_retired_missing_retired_at_fails() -> None:
    with pytest.raises(LintError, match="status=retired requires"):
        lint(_wrap(_entry(status="retired", retired_lock_ref="LOCK-099")))


def test_missing_required_field_fails() -> None:
    block = textwrap.dedent(
        """\
        - id: alice
          authority_class: llm_advisory
          created_at: "2026-06-21T05:00:00Z"
          lock_ref: LOCK-044
          status: active
        """
    )
    with pytest.raises(LintError, match="missing required keys"):
        lint(_wrap(block))


def test_duplicate_id_fails() -> None:
    block = _entry("alice") + _entry("alice", lock_ref="LOCK-045")
    with pytest.raises(LintError, match="duplicate quant id"):
        lint(_wrap(block))


# ----- immutability failures -----


def test_immutability_unchanged_passes() -> None:
    base = _wrap(_entry("alice"))
    current = _wrap(_entry("alice"))
    lint(current, base)


def test_immutability_authority_class_change_fails() -> None:
    base = _wrap(_entry("alice", authority_class="llm_advisory"))
    current = _wrap(_entry("alice", authority_class="hybrid"))
    with pytest.raises(LintError, match="immutable field 'authority_class'"):
        lint(current, base)


def test_immutability_created_at_change_fails() -> None:
    base = _wrap(_entry("alice", created_at="2026-06-21T05:00:00Z"))
    current = _wrap(_entry("alice", created_at="2026-06-22T05:00:00Z"))
    with pytest.raises(LintError, match="immutable field 'created_at'"):
        lint(current, base)


def test_immutability_new_entry_allowed() -> None:
    base = _wrap(_entry("alice"))
    current = _wrap(_entry("alice") + _entry("bob", lock_ref="LOCK-045"))
    lint(current, base)


def test_immutability_status_flip_allowed() -> None:
    base = _wrap(_entry("alice"))
    current = _wrap(
        _entry(
            "alice",
            status="retired",
            retired_at="2026-07-01T00:00:00Z",
            retired_lock_ref="LOCK-099",
        )
    )
    lint(current, base)
