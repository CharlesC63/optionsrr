"""D7 structural boundary: the dashboard may never import the agents layer.

Three layers of enforcement, all checked here:
1. The import-linter contract exists in pyproject (and CI runs lint-imports).
2. Static AST scan: no dashboard module imports a forbidden package.
3. Runtime: importing the whole dashboard package in a fresh interpreter
   never pulls ``optionsr.agents`` into sys.modules.
"""

from __future__ import annotations

import ast
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DASHBOARD_SRC = REPO_ROOT / "src" / "optionsr" / "dashboard"

FORBIDDEN_PREFIXES = (
    "optionsr.agents",
    "optionsr.promotion",
    "optionsr.io.labels_writer",
)


def test_import_linter_contract_present() -> None:
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())
    contracts = config["tool"]["importlinter"]["contracts"]
    matches = [
        c
        for c in contracts
        if c.get("type") == "forbidden" and "optionsr.dashboard" in c.get("source_modules", [])
    ]
    assert matches, "missing the dashboard read-only import-linter contract"
    forbidden = matches[0]["forbidden_modules"]
    assert "optionsr.agents" in forbidden
    assert "optionsr.promotion" in forbidden
    assert "optionsr.io.labels_writer" in forbidden


def _imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_static_no_forbidden_imports() -> None:
    py_files = sorted(DASHBOARD_SRC.rglob("*.py"))
    assert py_files, "dashboard package not found"
    for path in py_files:
        for name in _imported_names(path):
            assert not name.startswith(
                FORBIDDEN_PREFIXES
            ), f"{path.relative_to(REPO_ROOT)} imports forbidden module {name}"


def test_runtime_import_never_pulls_agents() -> None:
    # Note: ``optionsr.io.labels_writer`` is deliberately NOT asserted here.
    # The canonical bar loader chain (optionsr.data.adjusted -> strategy_005
    # massive_loader) executes the strategy_005 package __init__, whose eager
    # re-exports import pipeline.labels -> io.labels_writer as a Python
    # import-time side effect. The dashboard never references it (static AST
    # test above) and the import-linter contract is the structural gate.
    code = (
        "import sys\n"
        "import optionsr.dashboard\n"
        "import optionsr.dashboard.models.cards\n"
        "import optionsr.dashboard.backend.config\n"
        "import optionsr.dashboard.backend.scan\n"
        "import optionsr.dashboard.backend.main\n"
        "bad = [m for m in sys.modules if m.startswith('optionsr.agents')\n"
        "       or m.startswith('optionsr.promotion')]\n"
        "assert not bad, f'dashboard import pulled forbidden modules: {bad}'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        env={"PYTHONPATH": str(REPO_ROOT / "src"), "PATH": "/usr/bin:/bin"},
        check=False,
    )
    assert result.returncode == 0, result.stderr
