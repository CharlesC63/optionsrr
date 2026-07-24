"""R9(a) / LOCK-035 amendment 002 D4 — the empirical sigma_SR config seam.

The seam exists to satisfy the FUGU condition that the empirical cross-trial
sigma_SR path activate ONLY behind a config flag
(``optionsr_logs/FUGU_TRANSITION_PROMPT_2026-07-19.md:128``). These tests pin
that it ships INERT, that the shipped repo config is inert, and that every
failure mode reads as inert rather than as an accidental activation.
"""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.research.sigma_sr_seam import (
    SIGMA_SR_SEAM_CONFIG,
    sigma_sr_empirical_binding,
)


def _read(path: Path) -> bool:
    sigma_sr_empirical_binding.cache_clear()
    try:
        return sigma_sr_empirical_binding(path)
    finally:
        sigma_sr_empirical_binding.cache_clear()


def test_shipped_repo_config_is_inert() -> None:
    # The seam file must exist in the repo and must be OFF. A flip is a
    # verdict-changing operator act gated on a further LOCK amendment.
    assert SIGMA_SR_SEAM_CONFIG.is_file(), f"missing seam config: {SIGMA_SR_SEAM_CONFIG}"
    assert _read(SIGMA_SR_SEAM_CONFIG) is False
    text = SIGMA_SR_SEAM_CONFIG.read_text(encoding="utf-8")
    assert "binding: false" in text
    assert "activation_amendment: null" in text


def test_binding_true_is_read(tmp_path: Path) -> None:
    p = tmp_path / "seam.yaml"
    p.write_text("schema_version: 1\nbinding: true\n", encoding="utf-8")
    assert _read(p) is True


def test_binding_false_is_read(tmp_path: Path) -> None:
    p = tmp_path / "seam.yaml"
    p.write_text("schema_version: 1\nbinding: false\n", encoding="utf-8")
    assert _read(p) is False


def test_missing_file_reads_inert(tmp_path: Path) -> None:
    assert _read(tmp_path / "absent.yaml") is False


def test_malformed_yaml_reads_inert(tmp_path: Path) -> None:
    p = tmp_path / "seam.yaml"
    p.write_text("binding: [unclosed\n", encoding="utf-8")
    assert _read(p) is False


def test_non_boolean_binding_reads_inert(tmp_path: Path) -> None:
    # "true"/1/yes-as-string must NOT activate: only a real YAML boolean does.
    for body in ('binding: "true"\n', "binding: 1\n", "binding: null\n", "schema_version: 1\n"):
        p = tmp_path / "seam.yaml"
        p.write_text(body, encoding="utf-8")
        assert _read(p) is False, body


def test_scalar_document_reads_inert(tmp_path: Path) -> None:
    p = tmp_path / "seam.yaml"
    p.write_text("just a string\n", encoding="utf-8")
    assert _read(p) is False
