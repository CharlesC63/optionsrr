"""Supply-chain guard (ARCH-6): every third-party GitHub Action is SHA-pinned.

The CI in ``.github/workflows/`` guards the model registry and the LOCK ledger,
so a compromised *moving* action tag (``@v4``) would execute inside the trust
boundary. This test pins the property ARCH-6 established: every third-party
``uses:`` ref must reference a full 40-char commit SHA (with the human-readable
tag retained as a trailing ``# vN`` comment). It fails if any workflow ever
reintroduces a tag- or branch-pinned action, so the hardening cannot silently
regress. (rubric #34/#71 supply chain; RTS 6 Art 18 compensating control)

Local reusable-workflow refs (``./.github/...``) and ``docker://`` images carry
no third-party tag and are exempt.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_WORKFLOW_DIR = _REPO_ROOT / ".github" / "workflows"

# `uses: owner/repo@ref` optionally as a list item, optionally with a trailing
# `# comment`. Captures the ref and the comment separately.
_USES_RE = re.compile(r"^\s*-?\s*uses:\s*(?P<ref>\S+)(?:\s+#\s*(?P<comment>.*\S))?\s*$")
# A correctly pinned third-party ref: owner/repo(/subpath)?@<40-hex-sha>.
_SHA_PINNED_RE = re.compile(r"^[^/@\s]+/[^@\s]+@[0-9a-f]{40}$")


def _iter_uses() -> list[tuple[str, int, str, str | None]]:
    """(filename, lineno, ref, comment) for every `uses:` in the workflow dir."""
    files = sorted(_WORKFLOW_DIR.glob("*.yml")) + sorted(_WORKFLOW_DIR.glob("*.yaml"))
    out: list[tuple[str, int, str, str | None]] = []
    for f in files:
        for lineno, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            m = _USES_RE.match(line)
            if m:
                out.append((f.name, lineno, m.group("ref"), m.group("comment")))
    return out


def _is_third_party(ref: str) -> bool:
    """A pinnable third-party action (not a local ./ workflow or docker:// image)."""
    return "@" in ref and not ref.startswith(("./", ".\\", "docker://"))


_ALL_USES = _iter_uses()
_THIRD_PARTY = [(f, ln, ref, com) for (f, ln, ref, com) in _ALL_USES if _is_third_party(ref)]


def test_workflow_uses_probe_is_non_vacuous() -> None:
    """The glob must actually find workflows and third-party `uses:` refs —
    otherwise a green run below would be meaningless."""
    assert _WORKFLOW_DIR.is_dir(), f"workflow dir missing at {_WORKFLOW_DIR}"
    assert _ALL_USES, "no `uses:` refs found — glob or parser is broken"
    assert _THIRD_PARTY, "no third-party actions found — the SHA-pin check would be vacuous"


@pytest.mark.parametrize(
    "filename,lineno,ref,comment",
    _THIRD_PARTY,
    ids=[f"{f}:{ln}" for (f, ln, _ref, _com) in _THIRD_PARTY],
)
def test_third_party_action_is_sha_pinned(
    filename: str, lineno: int, ref: str, comment: str | None
) -> None:
    """Every third-party `uses:` pins a 40-char SHA and keeps the tag as a comment."""
    assert _SHA_PINNED_RE.match(ref), (
        f"{filename}:{lineno} action `{ref}` is NOT SHA-pinned. Pin it to a full "
        "40-char commit SHA (resolve with "
        "`gh api repos/<owner>/<repo>/commits/<tag> --jq .sha`) and keep the tag "
        "as a trailing `# <tag>` comment. A moving tag lets a compromised upstream "
        "release run inside the CI that guards the registry and LOCK ledger."
    )
    assert comment, (
        f"{filename}:{lineno} SHA-pinned action `{ref}` has no `# <tag>` comment — "
        "keep the human-readable version tag so the pin stays auditable/upgradable."
    )
