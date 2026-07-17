"""R8 ingress isolation for the free-source mirrors (LOCK-048 am-002 A2).

The research loop consumes ONLY the bucket / local mirror. The operator-run
fetch lives in ``scripts/ingest/mirror_free_sources.py`` and must be
unreachable from the loop's import graph; the loop-importable package
``optionsr.ingest.mirrors`` must be structurally incapable of a network fetch.
These are static guards over the source tree — hermetic, no imports executed.
"""

from __future__ import annotations

import ast
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_MIRRORS_PKG = _REPO_ROOT / "src" / "optionsr" / "ingest" / "mirrors"
_OPERATOR_SCRIPT = _REPO_ROOT / "scripts" / "ingest" / "mirror_free_sources.py"

#: Modules that can open a socket (directly or via a client library). The
#: mirrors package normalizes bytes it is HANDED; it never fetches.
_NETWORK_MODULES = {
    "urllib",
    "urllib3",
    "requests",
    "httpx",
    "aiohttp",
    "http",
    "socket",
    "ftplib",
    "websockets",
    "boto3",
    "botocore",
}

#: Vendor hosts the research loop must never reference (R8). The free-source
#: hosts (sec.gov, stlouisfed.org, cboe.com, finra.org) may appear in
#: DOCSTRINGS as operator documentation — but only ever inside docstrings,
#: which the AST import scan below cannot execute.
_VENDOR_HOSTS = ("api.orats.io", "files.massive.com", "api.massive.com")


def _module_files() -> list[Path]:
    files = sorted(_MIRRORS_PKG.glob("*.py"))
    assert files, f"mirrors package missing at {_MIRRORS_PKG}"
    return files


def test_mirrors_package_imports_no_network_capable_module() -> None:
    for path in _module_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            roots: list[str] = []
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = [node.module.split(".")[0]]
            bad = sorted(set(roots) & _NETWORK_MODULES)
            assert not bad, (
                f"{path.relative_to(_REPO_ROOT)} imports network-capable module(s) {bad} — "
                "the research-loop-importable mirrors package must be structurally "
                "incapable of a fetch (R8); fetching lives ONLY in the operator script."
            )


def test_mirrors_package_never_references_vendor_hosts() -> None:
    for path in _module_files():
        text = path.read_text(encoding="utf-8")
        for host in _VENDOR_HOSTS:
            assert host not in text, f"{path.relative_to(_REPO_ROOT)} references {host} (R8)"


def test_operator_script_exists_and_is_not_an_importable_package() -> None:
    assert _OPERATOR_SCRIPT.is_file(), "operator ingest script missing"
    # scripts/ingest is intentionally NOT a package: nothing on the research
    # loop's import path can reach the fetch code.
    assert not (_REPO_ROOT / "scripts" / "ingest" / "__init__.py").exists()
    assert not (_REPO_ROOT / "scripts" / "__init__.py").exists()


def test_nothing_under_src_imports_from_scripts() -> None:
    """No module under src/ may import the ``scripts`` tree (docstring
    references are documentation and fine; imports are the leak vector)."""
    hits: list[str] = []
    for path in (_REPO_ROOT / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name.split(".")[0] == "scripts" for alias in node.names):
                    hits.append(str(path.relative_to(_REPO_ROOT)))
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] == "scripts":
                    hits.append(str(path.relative_to(_REPO_ROOT)))
    assert not hits, f"src/ must never import from scripts/: {sorted(set(hits))}"
