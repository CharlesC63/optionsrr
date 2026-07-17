"""LOCK-040 — Tests for ``scripts/lint_quant_charter.py``.

Covers the eight D9 cases. Fixtures are generated in ``tmp_path`` so no
on-disk fixture tree is required; the lint contract itself is the source
of truth.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

# Load the lint module by path so the test does not depend on package layout.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_LINT_PATH = _REPO_ROOT / "scripts" / "lint_quant_charter.py"
_spec = importlib.util.spec_from_file_location("lint_quant_charter", _LINT_PATH)
assert _spec is not None and _spec.loader is not None
_mod = importlib.util.module_from_spec(_spec)
sys.modules["lint_quant_charter"] = _mod
_spec.loader.exec_module(_mod)

lint_charter = _mod.lint_charter
CharterLintError = _mod.CharterLintError


# ---------------------------------------------------------------------------
# Fixture factory — writes a charter file under tmp_path/quants/<id>/charter.md
# ---------------------------------------------------------------------------
def _write_charter(
    tmp_path: Path,
    quant_id: str,
    *,
    authority_class: str = "deterministic",
    write_scope: list[str] | None = None,
    read_scope: list[str] | None = None,
    artifact_kinds: list[str] | None = None,
    lock_id: str = "LOCK-041",
    created_at: str = "2026-06-21",
    extra_frontmatter: dict[str, str] | None = None,
    skip_keys: tuple[str, ...] = (),
    sections: tuple[str, ...] = (
        "# Quant Charter — {qid}",
        "## Mandate",
        "Research the volatility risk premium on equity ETFs.",
        "## Authority boundary",
        "Deterministic: byte-reproducible outputs; no LLM at decision time.",
        "## Termination",
        "Retired by the operator via a successor LOCK.",
    ),
) -> Path:
    if write_scope is None:
        if authority_class == "operator":
            write_scope = ["**"]
        elif authority_class == "llm_advisory":
            write_scope = [
                f"quants/{quant_id}/**",
                "optionsr_logs/memos/**",
                "optionsr_logs/soft_signals/**",
            ]
        elif authority_class == "hybrid":
            write_scope = [
                f"quants/{quant_id}/**",
                f"quants/{quant_id}/notes/llm/**",
                "optionsr_logs/memos/**",
                "feature_registry/**",
            ]
        else:
            write_scope = [
                f"quants/{quant_id}/**",
                "feature_registry/**",
                "optionsr_logs/memos/**",
            ]
    if read_scope is None:
        read_scope = ["**"]
    if artifact_kinds is None:
        artifact_kinds = ["code", "memo", "audit"]

    fm_lines = [
        f"quant_id: {quant_id}",
        f"authority_class: {authority_class}",
        f"created_at: {created_at}",
        f"lock_id: {lock_id}",
        f"write_scope: {write_scope}",
        f"read_scope: {read_scope}",
        f"artifact_kinds: {artifact_kinds}",
    ]
    fm_lines = [line for line in fm_lines if not any(line.startswith(f"{k}:") for k in skip_keys)]
    if extra_frontmatter:
        for k, v in extra_frontmatter.items():
            fm_lines.append(f"{k}: {v}")

    body = "\n".join(s.format(qid=quant_id) for s in sections)
    text = "---\n" + "\n".join(fm_lines) + "\n---\n\n" + body + "\n"

    qdir = tmp_path / "quants" / quant_id
    qdir.mkdir(parents=True, exist_ok=True)
    path = qdir / "charter.md"
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# D9.1 — valid deterministic
# ---------------------------------------------------------------------------
def test_valid_deterministic(tmp_path: Path) -> None:
    path = _write_charter(tmp_path, "vrp_research", authority_class="deterministic")
    lint_charter(path)  # must not raise


# ---------------------------------------------------------------------------
# D9.2 — valid hybrid (must include the llm-notes namespace)
# ---------------------------------------------------------------------------
def test_valid_hybrid(tmp_path: Path) -> None:
    path = _write_charter(tmp_path, "regime_hybrid", authority_class="hybrid")
    lint_charter(path)


# ---------------------------------------------------------------------------
# D9.3 — valid llm_advisory
# ---------------------------------------------------------------------------
def test_valid_llm_advisory(tmp_path: Path) -> None:
    path = _write_charter(tmp_path, "soft_observer", authority_class="llm_advisory")
    lint_charter(path)


# ---------------------------------------------------------------------------
# D9.4 — invalid authority class
# ---------------------------------------------------------------------------
def test_invalid_authority_class(tmp_path: Path) -> None:
    path = _write_charter(tmp_path, "bad_class", authority_class="omniscient")
    with pytest.raises(CharterLintError, match="authority_class invalid"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# D9.5 — missing prose section
# ---------------------------------------------------------------------------
def test_missing_section(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "no_termination",
        authority_class="deterministic",
        sections=(
            "# Quant Charter — {qid}",
            "## Mandate",
            "Just a mandate; nothing else.",
            "## Authority boundary",
            "Deterministic only.",
            # No ## Termination section
        ),
    )
    with pytest.raises(CharterLintError, match="## Termination"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# D9.6 — bad write_scope (broker path for hybrid)
# ---------------------------------------------------------------------------
def test_bad_write_scope_broker(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "broker_grabber",
        authority_class="hybrid",
        write_scope=[
            "quants/broker_grabber/**",
            "quants/broker_grabber/notes/llm/**",
            "src/optionsr/agents/broker/**",  # FORBIDDEN
        ],
    )
    with pytest.raises(CharterLintError, match="forbidden for 'hybrid'"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# D9.7 — hybrid quant missing the LLM-notes namespace claim
# ---------------------------------------------------------------------------
def test_bad_hybrid_llm_dir(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "hybrid_no_llm_ns",
        authority_class="hybrid",
        write_scope=[
            "quants/hybrid_no_llm_ns/**",
            "feature_registry/**",
            # missing quants/hybrid_no_llm_ns/notes/llm/**
        ],
    )
    with pytest.raises(CharterLintError, match="hybrid namespace rule"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# D9.8 — missing required frontmatter key
# ---------------------------------------------------------------------------
def test_missing_required_key(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "no_lock_id",
        authority_class="deterministic",
        skip_keys=("lock_id",),
    )
    with pytest.raises(CharterLintError, match="missing required keys"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# Bonus — llm_advisory writing outside its allowed prefixes
# ---------------------------------------------------------------------------
def test_llm_advisory_out_of_scope(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "rogue_advisor",
        authority_class="llm_advisory",
        write_scope=["src/optionsr/agents/research/**"],
    )
    with pytest.raises(CharterLintError, match="not allowed for llm_advisory"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# Bonus — quant_id must match parent directory
# ---------------------------------------------------------------------------
def test_quant_id_must_match_parent(tmp_path: Path) -> None:
    path = _write_charter(tmp_path, "mismatch_a")
    # Hack: rewrite frontmatter quant_id to a value that doesn't match parent
    text = path.read_text().replace("quant_id: mismatch_a", "quant_id: mismatch_b")
    path.write_text(text)
    with pytest.raises(CharterLintError, match="does not match parent directory"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# Canonical charter.yaml (LOCK-041 §D5 template schema) — the artifact that
# write_scope enforcement (scripts/lint_quant_write_scope.py, the pre-commit
# hook, and CI) actually reads.
# ---------------------------------------------------------------------------
def _write_yaml_charter(
    tmp_path: Path,
    quant_id: str,
    *,
    authority_class: str = "llm_advisory",
    write_scope: list[str] | None = None,
    skip_keys: tuple[str, ...] = (),
) -> Path:
    if write_scope is None:
        write_scope = [
            f"quants/{quant_id}/**",
            f"optionsr_logs/memos/{quant_id}/**",
            f"optionsr_logs/soft_signals/{quant_id}/**",
        ]
    lines = [
        "lock_id: LOCK-041",
        f'quant_id: "{quant_id}"',
        f"authority_class: {authority_class}",
        'created_at: "2026-07-08T23:32:07Z"',
        'lock_ref: "LOCK-041"',
        'charter_version: "1.1"',
        'owner: "Charles Lyding (operator)"',
        "write_scope:",
        *[f'  - "{p}"' for p in write_scope],
    ]
    lines = [line for line in lines if not any(line.startswith(f"{k}:") for k in skip_keys)]
    qdir = tmp_path / "quants" / quant_id
    qdir.mkdir(parents=True, exist_ok=True)
    path = qdir / "charter.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_valid_yaml_charter_template_shape(tmp_path: Path) -> None:
    # Mirrors quants/_template/charter.yaml.template (and the instantiated
    # hermes charter on branch quant/hermes) — must lint clean.
    path = _write_yaml_charter(tmp_path, "hermes")
    lint_charter(path)  # must not raise


def test_yaml_charter_missing_required_key(tmp_path: Path) -> None:
    path = _write_yaml_charter(tmp_path, "keyless", skip_keys=("lock_ref",))
    with pytest.raises(CharterLintError, match="missing required keys"):
        lint_charter(path)


def test_yaml_charter_invalid_authority_class(tmp_path: Path) -> None:
    path = _write_yaml_charter(tmp_path, "bad_class_yaml", authority_class="omniscient")
    with pytest.raises(CharterLintError, match="authority_class invalid"):
        lint_charter(path)


def test_yaml_charter_gates_real_path_forbidden(tmp_path: Path) -> None:
    path = _write_yaml_charter(
        tmp_path,
        "gate_grabber",
        authority_class="hybrid",
        write_scope=[
            "quants/gate_grabber/**",
            "quants/gate_grabber/notes/llm/**",
            "src/optionsr/lib/afml/gates.py",  # FORBIDDEN (real path)
        ],
    )
    with pytest.raises(CharterLintError, match="forbidden for 'hybrid'"):
        lint_charter(path)


def test_yaml_charter_gates_lock040_alias_forbidden(tmp_path: Path) -> None:
    path = _write_yaml_charter(
        tmp_path,
        "alias_grabber",
        authority_class="deterministic",
        write_scope=[
            "quants/alias_grabber/**",
            "lib/afml/gates.py",  # FORBIDDEN (LOCK-040 §D4 literal shorthand)
        ],
    )
    with pytest.raises(CharterLintError, match="forbidden for 'deterministic'"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# Regression — the gates.py alias in _FORBIDDEN_FOR_DET_HYB used to read
# "lib/optionsr/afml/gates.py", which matched neither the real repo path nor
# the LOCK-040 §D4 shorthand, so a charter.md claiming the shorthand passed.
# ---------------------------------------------------------------------------
def test_md_charter_gates_lock040_alias_forbidden(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "md_alias_grabber",
        authority_class="deterministic",
        write_scope=[
            "quants/md_alias_grabber/**",
            "lib/afml/gates.py",  # FORBIDDEN (LOCK-040 §D4 literal shorthand)
        ],
    )
    with pytest.raises(CharterLintError, match="forbidden for 'deterministic'"):
        lint_charter(path)


def test_md_charter_gates_real_path_forbidden(tmp_path: Path) -> None:
    path = _write_charter(
        tmp_path,
        "md_gate_grabber",
        authority_class="deterministic",
        write_scope=[
            "quants/md_gate_grabber/**",
            "src/optionsr/lib/afml/gates.py",  # FORBIDDEN (real path)
        ],
    )
    with pytest.raises(CharterLintError, match="forbidden for 'deterministic'"):
        lint_charter(path)


# ---------------------------------------------------------------------------
# Pattern reality — every _FORBIDDEN_FOR_DET_HYB entry must anchor to a real
# repo path, except entries explicitly annotated as intentional aliases.
# ---------------------------------------------------------------------------
_INTENTIONAL_ALIASES = frozenset({"lib/afml/gates.py"})


def test_forbidden_patterns_anchor_to_real_repo_paths() -> None:
    for prefix in _mod._FORBIDDEN_FOR_DET_HYB:
        if prefix in _INTENTIONAL_ALIASES:
            continue
        assert (
            _REPO_ROOT / prefix.rstrip("/")
        ).exists(), f"forbidden prefix {prefix!r} matches no real repo path"
