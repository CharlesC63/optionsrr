"""Banned-vendor-import guard — makes a §10B doctrine claim actually enforced.

CLAUDE.md hard rules: "``ib_async``/IBKR retired; never ``ib_insync``" and
"Never introduce Polygon/ThetaData." The §10B `done` list claimed a
"banned-imports guard" existed, but an audit (2026-07-20) found it was doctrine
only — no CI check, test, pre-commit hook, or import-linter contract prevented
reintroduction. (import-linter's forbidden contracts can't see an *uninstalled*
external package, so a grep-precise scan is the right tool here.)

This scans the first-party tree (``src`` / ``tests`` / ``scripts``) for actual
IMPORT STATEMENTS of the four banned roots and fails if any reappears. It is
import-precise — bare word mentions in comments/strings (e.g. the "polygon-style
provider" lineage note, or "IBKR/ib_async retired" in pyproject) are NOT flagged.
IBKR is retired in fact today (zero imports); this keeps it that way, and runs in
the required ``pytest`` check so a reintroducing PR fails CI.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_ROOTS = ("src", "tests", "scripts")

#: Retired IBKR SDKs + the two forbidden market-data vendors (import roots).
_BANNED = ("ib_insync", "ib_async", "polygon", "thetadata")

#: `import <root>[.sub]` or `from <root>[.sub] import ...`, with a right word
#: boundary so `polygon` never matches `polygon_client`/`ibis`/etc.
_IMPORT_RE = re.compile(r"^\s*(?:import|from)\s+(" + "|".join(_BANNED) + r")(?!\w)")


def _iter_py() -> list[Path]:
    files: list[Path] = []
    for root in _ROOTS:
        d = _REPO / root
        if d.is_dir():
            files += [p for p in d.rglob("*.py") if ".claude" not in p.parts]
    return files


_PY = _iter_py()


def test_probe_is_non_vacuous() -> None:
    """The scanner flags real banned imports and spares legit code — otherwise a
    green run below would be meaningless."""
    assert _PY, "no python files found — the glob is broken"
    for planted in (
        "import ib_insync",
        "from ib_async import IB",
        "import polygon.rest",
        "from thetadata import ThetaClient",
        "    import polygon",  # indented
    ):
        assert _IMPORT_RE.match(planted), f"scanner FAILED to flag banned import {planted!r}"
    for legit in (
        "import ibis",  # not a banned root
        "import polygon_client",  # different package, not the polygon SDK
        "from optionsr.ingest.massive import client",
        "# polygon-style provider (Massive)",  # comment mention
        "    'thetadata is retired',  # string mention",
        "import pandas as pd",
    ):
        assert not _IMPORT_RE.match(legit), f"scanner WRONGLY flagged {legit!r}"


def test_no_banned_vendor_imports() -> None:
    """No first-party module imports a retired/forbidden vendor SDK."""
    offenders: list[str] = []
    for p in _PY:
        for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if _IMPORT_RE.match(line):
                offenders.append(f"{p.relative_to(_REPO)}:{lineno}: {line.strip()}")
    assert not offenders, (
        "BANNED vendor import(s) found — CLAUDE.md retires IBKR (ib_async/ib_insync) "
        "and forbids Polygon/ThetaData:\n  " + "\n  ".join(offenders)
    )
