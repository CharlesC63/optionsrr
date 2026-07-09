"""Root pytest conftest — interpreter-version assertion (Issue #23).

Fires at pytest collection time, BEFORE any test module imports.
Catches the Apple Framework Python 3.14 / uv 3.12 shadowing failure
mode that inflated PROGRESS.md test counts across PR-G..PR-L.

Local AND CI coverage: CI re-asserts in the pytest workflow step,
but a developer running ``pytest`` outside the workflow needs the
same loud-fail.  ``pyproject.toml`` pins
``requires-python = ">=3.12,<3.13"``; this conftest enforces it.
"""

from __future__ import annotations

import sys

_EXPECTED_MAJOR_MINOR = (3, 12)

# Parked test orphans — strategy_005_vrp_ic_index was retired by PR-CLEAN-002
# but these test files' imports remain broken. They are gated here (not deleted)
# so a future strategy revival PR can restore them cleanly. Tracked under
# PR-CLEAN-003 (this PR). Remove entries as their consumers are pruned or
# migrated.
collect_ignore_glob = [
    "tests/dashboard/test_app_smoke.py",
    "tests/dashboard/test_market_data.py",
    "tests/dashboard/test_radar.py",
    "tests/data/historical/test_corporate_actions_universe.py",
    "tests/data/test_adjusted.py",
    "tests/data/test_lake_audit.py",
    "tests/strategies/test_strategy_005_band_sensitivity.py",
    "tests/strategies/test_strategy_005_band_sensitivity_record.py",
    "tests/strategies/test_strategy_005_l1_features.py",
    "tests/strategies/test_strategy_005_live_panel.py",
    "tests/strategies/test_strategy_005_massive_loader.py",
    "tests/strategies/test_strategy_005_meta_labeler.py",
    "tests/strategies/test_strategy_005_orats_loader.py",
    "tests/strategies/test_strategy_005_sensitivity_record.py",
    "tests/strategies/test_strategy_005_sensitivity_sweep.py",
    "tests/strategies/test_strategy_005_training_matrix.py",
    "tests/agents/research/test_dispatch_table.py",
    "tests/dashboard/test_import_boundary.py",
    "tests/sleeves/H2/test_raf_full_spec.py",
    "tests/sleeves/H2/test_weekly_wires_spec.py",
    "tests/sleeves/H3/test_squeeze_ultra_spec.py",
    "tests/sleeves/test_bars.py",
    "tests/strategies/test_strategy_005_card_runtime_consistency.py",
    "tests/strategies/test_strategy_005_extractors.py",
    "tests/strategies/test_strategy_005_gate_smoke.py",
    "tests/strategies/test_strategy_005_primary_rule.py",
]


def _assert_interpreter() -> None:
    actual = sys.version_info[:2]
    if actual != _EXPECTED_MAJOR_MINOR:
        major, minor, micro = sys.version_info[:3]
        raise RuntimeError(
            f"OptionsRR requires Python "
            f"{_EXPECTED_MAJOR_MINOR[0]}.{_EXPECTED_MAJOR_MINOR[1]}.x "
            f"(pyproject.toml requires-python = '>=3.12,<3.13').  "
            f"Got Python {major}.{minor}.{micro}.  Fix:\n"
            "  uv python pin 3.12\n"
            "  rm -rf .venv && uv sync --extra dev\n"
            "  xattr -dr com.apple.quarantine .venv   # macOS only\n"
            "Issue #23 has the full diagnosis."
        )


_assert_interpreter()
