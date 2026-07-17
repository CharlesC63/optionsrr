"""Tests for scripts/lint_quant_write_scope.py — LOCK-041 §D7.5."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from scripts.lint_quant_write_scope import (
    FORBIDDEN_PATTERNS,
    LintError,
    _extract_quant_id_from_ref,
    _load_charter,
    _match_pattern,
    check_files,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]

# FORBIDDEN_PATTERNS entries that intentionally match no repo path today
# (annotated in scripts/lint_quant_write_scope.py). Everything else MUST
# anchor to a real repo path, or the pattern silently enforces nothing.
_INTENTIONAL_SHADOW_GUARDS = frozenset({"lib/afml/gates.py"})


# ----- pattern matching -----


def test_pattern_recursive_glob_matches_nested() -> None:
    assert _match_pattern("quants/alice/foo/bar.py", "quants/alice/**")


def test_pattern_recursive_glob_matches_root_of_prefix() -> None:
    assert _match_pattern("quants/alice", "quants/alice/**")


def test_pattern_recursive_glob_does_not_match_sibling() -> None:
    assert not _match_pattern("quants/bob/foo.py", "quants/alice/**")


def test_pattern_exact_match() -> None:
    assert _match_pattern("README.md", "README.md")
    assert not _match_pattern("README.md", "LICENSE")


def test_pattern_single_level_glob() -> None:
    assert _match_pattern("foo.py", "*.py")
    # fnmatch '*' DOES match slashes in fnmatchcase — that's a known caveat,
    # documented behavior; recursive patterns should use '/**'.


# ----- write_scope acceptance -----


def test_file_inside_write_scope_accepted() -> None:
    violations = check_files(
        ["quants/alice/foo.py"],
        ["quants/alice/**"],
        "llm_advisory",
    )
    assert violations == []


def test_file_outside_write_scope_rejected() -> None:
    violations = check_files(
        ["src/optionsr/core.py"],
        ["quants/alice/**"],
        "llm_advisory",
    )
    assert len(violations) == 1
    assert "OUT-OF-SCOPE" in violations[0]


def test_multiple_scope_patterns_all_honored() -> None:
    scope = [
        "quants/alice/**",
        "optionsr_logs/memos/alice/**",
        "optionsr_logs/soft_signals/alice/**",
    ]
    files = [
        "quants/alice/strategies/foo.py",
        "optionsr_logs/memos/alice/2026-06-21.md",
        "optionsr_logs/soft_signals/alice/sig01.json",
    ]
    assert check_files(files, scope, "llm_advisory") == []


def test_mixed_in_and_out_of_scope() -> None:
    scope = ["quants/alice/**"]
    files = ["quants/alice/foo.py", "quants/bob/bar.py"]
    violations = check_files(files, scope, "llm_advisory")
    assert len(violations) == 1
    assert "quants/bob/bar.py" in violations[0]


# ----- LOCK-040 §D4 forbidden paths -----


def test_forbidden_broker_path_rejected_even_if_in_scope() -> None:
    # Even with a permissive scope, broker is forbidden for non-operators.
    violations = check_files(
        ["src/optionsr/agents/broker/tasty.py"],
        ["**"],
        "llm_advisory",
    )
    assert any("FORBIDDEN" in v for v in violations)


def test_forbidden_contracts_path_rejected() -> None:
    violations = check_files(
        ["src/optionsr/contracts.py"],
        ["**"],
        "hybrid",
    )
    assert any("FORBIDDEN" in v for v in violations)


def test_forbidden_decisions_path_rejected_for_quant() -> None:
    violations = check_files(
        ["optionsr_logs/decisions/LOCK-099_foo.md"],
        ["**"],
        "deterministic",
    )
    assert any("FORBIDDEN" in v for v in violations)


def test_operator_class_can_touch_forbidden_paths() -> None:
    # Operator is the sole exception. (In practice the operator authority
    # class is reserved and won't appear in registry, but the check_files
    # function allows it.)
    violations = check_files(
        ["src/optionsr/contracts.py"],
        ["**"],
        "operator",
    )
    assert violations == []


@pytest.mark.parametrize("authority_class", ["deterministic", "hybrid", "llm_advisory"])
@pytest.mark.parametrize(
    "path",
    [
        "src/optionsr/agents/broker/tasty.py",
        "src/optionsr/contracts.py",
        # Regression: FORBIDDEN_PATTERNS used to contain only the LOCK-040
        # shorthand "lib/afml/gates.py", which never matched the real repo
        # path — so a non-operator quant could write to gates.py unlinted.
        "src/optionsr/lib/afml/gates.py",
        # The LOCK-040 §D4 literal shorthand stays blocked as a shadow-path
        # guard (a diff must not smuggle a copy of gates.py there).
        "lib/afml/gates.py",
        "models/registry.yaml",
        "optionsr_logs/decisions/LOCK-099_foo.md",
    ],
)
def test_every_forbidden_pattern_fires_for_non_operator(path: str, authority_class: str) -> None:
    violations = check_files([path], ["**"], authority_class)
    assert any(
        "FORBIDDEN" in v for v in violations
    ), f"{path} not rejected for authority_class={authority_class}"


def test_forbidden_patterns_anchor_to_real_repo_paths() -> None:
    """Every FORBIDDEN pattern must match a real repo path (or be an
    explicitly annotated shadow-path guard) — a typo'd pattern silently
    disables LOCK-040 §D4 enforcement."""
    for pattern in FORBIDDEN_PATTERNS:
        if pattern in _INTENTIONAL_SHADOW_GUARDS:
            continue
        base = pattern[:-3] if pattern.endswith("/**") else pattern
        assert (
            _REPO_ROOT / base
        ).exists(), f"FORBIDDEN pattern {pattern!r} matches no real repo path"


# ----- _load_charter -----


def _make_charter(tmp_path: Path, quant_id: str, body: str) -> Path:
    quant_dir = tmp_path / "quants" / quant_id
    quant_dir.mkdir(parents=True)
    charter = quant_dir / "charter.yaml"
    charter.write_text(body, encoding="utf-8")
    return charter


def test_load_charter_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(LintError, match="charter not found"):
        _load_charter(tmp_path, "alice")


def test_load_charter_bad_id_raises(tmp_path: Path) -> None:
    with pytest.raises(LintError, match="fails regex"):
        _load_charter(tmp_path, "Alice")


def test_load_charter_malformed_yaml_raises(tmp_path: Path) -> None:
    _make_charter(tmp_path, "alice", "write_scope: [\n")
    with pytest.raises(LintError, match="YAML parse error"):
        _load_charter(tmp_path, "alice")


def test_load_charter_missing_write_scope_raises(tmp_path: Path) -> None:
    _make_charter(
        tmp_path,
        "alice",
        textwrap.dedent(
            """\
            authority_class: llm_advisory
            """
        ),
    )
    with pytest.raises(LintError, match="missing 'write_scope'"):
        _load_charter(tmp_path, "alice")


def test_load_charter_missing_authority_class_raises(tmp_path: Path) -> None:
    _make_charter(
        tmp_path,
        "alice",
        textwrap.dedent(
            """\
            write_scope:
              - "quants/alice/**"
            """
        ),
    )
    with pytest.raises(LintError, match="missing 'authority_class'"):
        _load_charter(tmp_path, "alice")


def test_load_charter_write_scope_not_list_raises(tmp_path: Path) -> None:
    _make_charter(
        tmp_path,
        "alice",
        textwrap.dedent(
            """\
            authority_class: llm_advisory
            write_scope: not_a_list
            """
        ),
    )
    with pytest.raises(LintError, match="'write_scope' must be a list"):
        _load_charter(tmp_path, "alice")


def test_load_charter_happy_path(tmp_path: Path) -> None:
    _make_charter(
        tmp_path,
        "alice",
        textwrap.dedent(
            """\
            authority_class: llm_advisory
            write_scope:
              - "quants/alice/**"
            """
        ),
    )
    data = _load_charter(tmp_path, "alice")
    assert data["authority_class"] == "llm_advisory"
    assert data["write_scope"] == ["quants/alice/**"]


# ----- branch ref extraction -----


def test_extract_id_from_short_ref() -> None:
    assert _extract_quant_id_from_ref("quant/alice") == "alice"


def test_extract_id_from_full_ref() -> None:
    assert _extract_quant_id_from_ref("refs/heads/quant/alice") == "alice"


def test_extract_id_from_main_returns_none() -> None:
    assert _extract_quant_id_from_ref("main") is None


def test_extract_id_from_bad_branch_returns_none() -> None:
    assert _extract_quant_id_from_ref("quant/Alice") is None
    assert _extract_quant_id_from_ref("quants/alice") is None
    assert _extract_quant_id_from_ref("quant/") is None
