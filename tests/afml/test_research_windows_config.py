"""Tests for :mod:`optionsr.lib.afml.research_windows` (LOCK-027 am-002 D3.1).

The loader is the single seam through which the confirmatory OOS span reaches
BOTH its consumers (``agents.research.windows`` and ``lib.afml.power``), so its
failure behaviour is the whole point: every malformation FAILS LOUD and nothing
ever falls back to a code literal — the defect the re-siting repairs is a
silently hardcoded window, and a fallback would reinstate it the moment the
config went missing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.lib.afml.research_windows import (
    RESEARCH_WINDOWS_CONFIG_PATH,
    RESEARCH_WINDOWS_SCHEMA_VERSION,
    ResearchWindowsConfigError,
    load_oos_span_days,
)


def _write(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


class TestFailLoud:
    def test_missing_file_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ResearchWindowsConfigError, match="missing"):
            load_oos_span_days(tmp_path / "absent.yaml")

    def test_malformed_yaml_raises(self, tmp_path: Path) -> None:
        p = _write(tmp_path / "bad.yaml", "oos_span_days: [unclosed")
        with pytest.raises(ResearchWindowsConfigError, match="unreadable/malformed"):
            load_oos_span_days(p)

    def test_non_mapping_top_level_raises(self, tmp_path: Path) -> None:
        p = _write(tmp_path / "list.yaml", "- 365\n")
        with pytest.raises(ResearchWindowsConfigError, match="not a mapping"):
            load_oos_span_days(p)

    def test_missing_schema_version_raises(self, tmp_path: Path) -> None:
        p = _write(tmp_path / "noschema.yaml", "oos_span_days: 365\n")
        with pytest.raises(ResearchWindowsConfigError, match="schema_version"):
            load_oos_span_days(p)

    def test_wrong_schema_version_raises(self, tmp_path: Path) -> None:
        p = _write(tmp_path / "v99.yaml", "schema_version: 99\noos_span_days: 365\n")
        with pytest.raises(ResearchWindowsConfigError, match="schema_version"):
            load_oos_span_days(p)

    def test_missing_key_raises(self, tmp_path: Path) -> None:
        p = _write(tmp_path / "nokey.yaml", "schema_version: 1\n")
        with pytest.raises(ResearchWindowsConfigError, match="'oos_span_days' is missing"):
            load_oos_span_days(p)

    @pytest.mark.parametrize(
        "value",
        ["'365'", "365.0", "true", "null", "[365]"],
        ids=["string", "float", "bool", "null", "list"],
    )
    def test_non_integer_value_raises(self, tmp_path: Path, value: str) -> None:
        # A day count is a COUNT: 365.0, "365", true, null and [365] all refuse.
        # (bool is an int subclass in Python — rejected explicitly.)
        p = _write(tmp_path / "badval.yaml", f"schema_version: 1\noos_span_days: {value}\n")
        with pytest.raises(ResearchWindowsConfigError, match="must be an integer"):
            load_oos_span_days(p)

    @pytest.mark.parametrize("value", [0, -1, -365])
    def test_non_positive_value_raises(self, tmp_path: Path, value: int) -> None:
        p = _write(tmp_path / "nonpos.yaml", f"schema_version: 1\noos_span_days: {value}\n")
        with pytest.raises(ResearchWindowsConfigError, match="must be > 0"):
            load_oos_span_days(p)


class TestShippedConfig:
    def test_default_path_is_the_repo_config(self) -> None:
        assert RESEARCH_WINDOWS_CONFIG_PATH.name == "research_windows.yaml"
        assert RESEARCH_WINDOWS_CONFIG_PATH.parent.name == "config"
        assert RESEARCH_WINDOWS_CONFIG_PATH.is_file()

    def test_shipped_config_loads_a_positive_integer(self) -> None:
        """The VALUE is deliberately not pinned here.

        365 is the shipped value-in-force and 1095 is the PROPOSED successor
        (STAGED LOCK-027 am-002); the operator flips the config in the
        ratifying merge, and this suite must hold under BOTH states — a test
        pinning 365 would turn the operator's ratification into a red build.
        """
        value = load_oos_span_days()
        assert isinstance(value, int)
        assert not isinstance(value, bool)
        assert value > 0

    def test_explicit_valid_config_round_trips(self, tmp_path: Path) -> None:
        for days in (365, 1095):
            p = _write(
                tmp_path / f"span{days}.yaml",
                f"schema_version: {RESEARCH_WINDOWS_SCHEMA_VERSION}\noos_span_days: {days}\n",
            )
            assert load_oos_span_days(p) == days
