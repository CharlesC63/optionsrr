"""Tests for the committed-secret guard (``scripts/secret_scan.py``).

Planted secrets live only under ``tmp_path`` (never the repo). The real source tree is
asserted clean as a live guard. Fake keys are assembled from fragments so this test file
itself carries no literal credential pattern.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = REPO_ROOT / "scripts" / "secret_scan.py"
_spec = importlib.util.spec_from_file_location("secret_scan", _SCRIPT)
assert _spec is not None and _spec.loader is not None
secret_scan = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(secret_scan)

# Assembled from fragments → no literal key in this file (the repo-clean test below
# would otherwise flag it). The "caught" key is a non-EXAMPLE pattern so the
# placeholder rule does not skip it; the EXAMPLE form is exercised separately.
_FAKE_AKIA = "AKIA" + "ABCDEFGH12345678"
_FAKE_PRIV = "-----BEGIN RSA PRIVATE " + "KEY-----"
# Anthropic key shape (LOCK-030), assembled from fragments so this file is clean.
_FAKE_ANTHROPIC = "sk-ant-" + "api03-" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"


class TestScanTree:
    def test_clean_tree_passes(self, tmp_path: Path) -> None:
        (tmp_path / "ok.py").write_text("x = 1\nTOKEN = os.environ['ORATS_TOKEN']\n")
        assert secret_scan.scan_tree(tmp_path) == []

    def test_aws_access_key_caught(self, tmp_path: Path) -> None:
        (tmp_path / "leak.env").write_text(f"AWS_ACCESS_KEY_ID={_FAKE_AKIA}\n")
        hits = secret_scan.scan_tree(tmp_path)
        assert len(hits) == 1
        assert hits[0][2] == "aws_access_key_id"

    def test_private_key_block_caught(self, tmp_path: Path) -> None:
        (tmp_path / "id_rsa").write_text(f"{_FAKE_PRIV}\nMIIEv...\n")
        # ".env"-less filename with no suffix is still scanned (suffix "" allowed)
        hits = secret_scan.scan_tree(tmp_path)
        assert any(label == "private_key_block" for _, _, label in hits)

    def test_anthropic_key_caught(self, tmp_path: Path) -> None:
        (tmp_path / "leak.env").write_text(f"ANTHROPIC_API_KEY={_FAKE_ANTHROPIC}\n")
        hits = secret_scan.scan_tree(tmp_path)
        assert any(label == "anthropic_api_key" for _, _, label in hits)

    def test_example_placeholder_skipped(self, tmp_path: Path) -> None:
        # The canonical AWS "…EXAMPLE" doc key (used in the redaction test) is not real.
        (tmp_path / "doc.md").write_text("access_key=AKIA" + "IOSFODNN7EXAMPLE\n")
        assert secret_scan.scan_tree(tmp_path) == []

    def test_skips_excluded_dirs(self, tmp_path: Path) -> None:
        secret_dir = tmp_path / ".git"
        secret_dir.mkdir()
        (secret_dir / "config").write_text(f"key={_FAKE_AKIA}\n")
        assert secret_scan.scan_tree(tmp_path) == []

    def test_repo_source_tree_is_clean(self) -> None:
        # The real guard: src/, scripts/, and .github/ must carry no secret material.
        for sub in ("src", "scripts", ".github"):
            findings = secret_scan.scan_tree(REPO_ROOT / sub)
            assert findings == [], f"secret-pattern hit under {sub}/: {findings}"
