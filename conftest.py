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
