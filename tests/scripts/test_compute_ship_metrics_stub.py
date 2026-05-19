"""PR-M scope-deviation stub for ``scripts/compute_ship_metrics.py``.

The stub exists because phase8.md §11's "no-op until PR-N" promise
didn't hold once PR-M landed a new ``sleeves/S_FLOW_meta/`` directory
that the path-filter step in ``ship-rule.yml`` detects.  PR-N will
replace the stub with the real CLI; this test pins the stub's
contract so the replacement doesn't silently regress the JSON shape
the workflow consumes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_STUB = _REPO_ROOT / "scripts" / "compute_ship_metrics.py"


def test_compute_ship_metrics_stub_writes_minimal_json(tmp_path: Path):
    """The stub exits 0, accepts the workflow's CLI args, and writes
    a ``ship == null`` JSON marker.
    """
    out_path = tmp_path / "ship_runs" / "S_FLOW_meta-pr-24.json"
    result = subprocess.run(
        [
            sys.executable,
            str(_STUB),
            "--sleeve",
            "S_FLOW_meta",
            "--strict",
            "--out",
            str(out_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"stub must exit 0; got {result.returncode}.\n"
        f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    )
    assert out_path.exists(), f"stub did not create --out path: {out_path}"
    payload = json.loads(out_path.read_text())
    assert payload["sleeve"] == "S_FLOW_meta"
    assert (
        payload["ship"] is None
    ), "stub must return ship=null (strictly weaker than PR-N's true/false)"
    assert payload["stub_version"] == "PR-M"
    assert payload["reason"] == "stub-pending-PR-N"


def test_compute_ship_metrics_stub_ignores_unknown_args(tmp_path: Path):
    """The stub accepts unknown args without erroring — guards against
    future workflow flag additions breaking PR-M's CI gate.
    """
    out_path = tmp_path / "ship.json"
    result = subprocess.run(
        [
            sys.executable,
            str(_STUB),
            "--sleeve",
            "S_FLOW_meta",
            "--out",
            str(out_path),
            "--future-flag-not-yet-supported",
            "value",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert out_path.exists()
