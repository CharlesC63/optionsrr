#!/usr/bin/env python
"""Fail if AWS keys / private keys are committed to the tree.

The research-lake wiring uses ROTATE-AFTER-USE static keys that MUST NOT be committed
(`RESEARCH_DATA_LAKE.md`); long-term the loaders use the boto3 `optionsrr` profile. This
guard is the CI backstop: it greps the working tree for secret material and exits non-zero
on any hit. Wired by ``.github/workflows/secret_scan.yml`` and runnable locally
(``PYTHONPATH=src python scripts/secret_scan.py``).

The patterns are written so this file does not self-match (e.g. ``AKIA`` is followed by a
character class, not 16 literal alphanumerics).
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

# label -> compiled pattern
_PATTERNS: dict[str, re.Pattern[str]] = {
    "aws_access_key_id": re.compile(r"AKIA[0-9A-Z]{16}"),
    "aws_temp_key_id": re.compile(r"ASIA[0-9A-Z]{16}"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "aws_secret_access_key": re.compile(r"aws_secret_access_key\s*[=:]\s*[\"']?[A-Za-z0-9/+=]{40}"),
    # Anthropic API key (LOCK-030): the research-loop LLM agents read it from
    # ~/.optionsrr/.env only; CI must catch an accidental commit.
    "anthropic_api_key": re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    # GitHub tokens (ARCH-8): distinctive prefixes -> near-zero false positives. The
    # loop credential is a GitHub token; an accidental commit must fail CI.
    "github_pat_classic": re.compile(r"ghp_[A-Za-z0-9]{36}"),
    "github_pat_fine": re.compile(r"github_pat_[A-Za-z0-9_]{22,}"),
    "github_oauth_token": re.compile(r"gh[osu]_[A-Za-z0-9]{36}"),
    # Vendor/broker credentials this repo actually handles (.env.example): ORATS,
    # Unusual Whales, tastytrade OAuth (prod + cert sandbox), Alpaca paper. Matched
    # as an assignment with a real 16+ char value, so empty placeholders
    # (``ORATS_TOKEN=``) and the ``os.environ['ORATS_TOKEN']`` access form do NOT
    # match; ``…EXAMPLE`` values are skipped by the allowlist. Deliberately NOT a
    # broad high-entropy fallback: the repo carries many legitimate sha256 pins
    # (lock_manifest, ORIGINALS_MANIFEST, artifact hashes) a generic entropy rule
    # would false-positive on. History scanning is a gitleaks-class follow-up.
    "vendor_broker_credential": re.compile(
        r"\b(?:ORATS_TOKEN|UW_TOKEN|TT_CLIENT_SECRET|TT_REFRESH_TOKEN|TT_CERT_CLIENT_SECRET|"
        r"TT_CERT_REFRESH_TOKEN|ALPACA_PAPER_API_KEY|ALPACA_PAPER_API_SECRET)"
        r"\s*[=:]\s*[\"']?[A-Za-z0-9/_+=.\-]{16,}"
    ),
}

_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "worktrees",
    "data",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    "dist",
    "build",
    ".idea",
}

_TEXT_SUFFIXES = {
    ".py",
    ".pyi",
    ".md",
    ".txt",
    ".yaml",
    ".yml",
    ".toml",
    ".cfg",
    ".ini",
    ".json",
    ".sh",
    ".env",
    ".example",
    ".thinkscript",
    ".cjs",
    ".js",
    ".ts",
    "",
}

_MAX_BYTES = 2_000_000  # skip large/binary blobs

# Known non-live tokens, allowlisted by SHA-256 so the literal key is not re-committed
# here and so any *different* real key is still caught wherever it appears. The one entry
# is a DEAD, already-rotated IAM access-key ID that was pasted in chat during PR-A1
# planning and is documented as disabled in MASTER_LOG.md / LOCK-009-v2.md. Add a new
# hash here only for a token proven not to be a live secret.
_ALLOWLIST_TOKEN_SHA256 = frozenset(
    {
        "d8bc9ccada33d49745f0cd71af8c0ddb6c7daa51d6e8ec0f48c85624b84456f1",  # rotated/disabled
    }
)


def _is_allowlisted(token: str) -> bool:
    """True for canonical ``…EXAMPLE`` placeholders or a hash-allowlisted dead token."""
    if token.endswith("EXAMPLE"):
        return True
    digest = hashlib.sha256(token.encode()).hexdigest()
    return digest in _ALLOWLIST_TOKEN_SHA256


def scan_tree(root: Path) -> list[tuple[Path, int, str]]:
    """Return ``(path, lineno, label)`` for every real secret-pattern hit under ``root``.

    Canonical ``…EXAMPLE`` placeholders and hash-allowlisted dead tokens
    (:data:`_ALLOWLIST_TOKEN_SHA256`) are skipped; everything else (new real keys) is
    reported.
    """
    findings: list[tuple[Path, int, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > _MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for label, pattern in _PATTERNS.items():
                match = pattern.search(line)
                if match is None or _is_allowlisted(match.group(0)):
                    continue
                findings.append((path.relative_to(root), lineno, label))
    return findings


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    findings = scan_tree(root)
    if not findings:
        print(
            "secret-scan: clean — no AWS / GitHub / vendor-broker keys or private keys in the tree."
        )
        return 0
    print(f"secret-scan: FAIL — {len(findings)} secret-pattern hit(s):", file=sys.stderr)
    for rel, lineno, label in findings:
        print(f"  {rel}:{lineno}  [{label}]", file=sys.stderr)
    print(
        "\nRotate the key immediately and remove it from the tree. Use the boto3 "
        "'optionsrr' profile / an instance role, never committed static keys.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
