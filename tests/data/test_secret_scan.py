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
# GitHub + vendor/broker fakes (ARCH-8), fragment-assembled so this file stays clean
# even though CI scans the whole repo.
_FAKE_GHP = "ghp" + "_" + "A1b2C3d4E5" * 3 + "A1b2C3"  # ghp_ + 36 alnum
_FAKE_GH_PAT = "github" + "_pat_" + "1a2b3c4d5e6f7g8h9i0j1k"  # github_pat_ + 22
_FAKE_VENDOR_VALUE = "s3cr3tV4lu" + "e0123456789abcdef"  # 27-char real-looking value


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

    # --- ARCH-8: GitHub tokens + vendor/broker credentials -----------------------
    def test_github_pat_classic_caught(self, tmp_path: Path) -> None:
        (tmp_path / "leak.env").write_text(f"GH_TOKEN={_FAKE_GHP}\n")
        hits = secret_scan.scan_tree(tmp_path)
        assert any(label == "github_pat_classic" for _, _, label in hits)

    def test_github_pat_fine_caught(self, tmp_path: Path) -> None:
        (tmp_path / "leak.env").write_text(f"GH_TOKEN={_FAKE_GH_PAT}\n")
        hits = secret_scan.scan_tree(tmp_path)
        assert any(label == "github_pat_fine" for _, _, label in hits)

    def test_vendor_credential_caught(self, tmp_path: Path) -> None:
        (tmp_path / "leak.env").write_text(f"ORATS_TOKEN={_FAKE_VENDOR_VALUE}\n")
        hits = secret_scan.scan_tree(tmp_path)
        assert any(label == "vendor_broker_credential" for _, _, label in hits)

    def test_tastytrade_refresh_token_caught(self, tmp_path: Path) -> None:
        (tmp_path / "leak.env").write_text(f"TT_REFRESH_TOKEN={_FAKE_VENDOR_VALUE}\n")
        hits = secret_scan.scan_tree(tmp_path)
        assert any(label == "vendor_broker_credential" for _, _, label in hits)

    def test_empty_credential_assignment_not_flagged(self, tmp_path: Path) -> None:
        # .env.example style: a name with no value must NOT trip the guard.
        (tmp_path / "env.example").write_text(
            "ORATS_TOKEN=\nUW_TOKEN=\nALPACA_PAPER_API_KEY=\nTT_CLIENT_SECRET=\n"
        )
        assert secret_scan.scan_tree(tmp_path) == []

    def test_environ_access_form_not_flagged(self, tmp_path: Path) -> None:
        # Reading the env var by name is not a leak (no ``=value`` assignment).
        (tmp_path / "ok.py").write_text(
            "tok = os.environ['ORATS_TOKEN']\nx = cfg['TT_REFRESH_TOKEN']\n"
        )
        assert secret_scan.scan_tree(tmp_path) == []

    def test_example_credential_value_skipped(self, tmp_path: Path) -> None:
        # A documented placeholder ending in EXAMPLE is skipped by the allowlist.
        (tmp_path / "doc.md").write_text("ORATS_TOKEN=REPLACEME_WITH_YOUR_EXAMPLE\n")
        assert secret_scan.scan_tree(tmp_path) == []
