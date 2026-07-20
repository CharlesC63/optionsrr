"""IND-2 (§13-IND): enforce the indicator-originals freeze at CI, not just a banner.

`docs/indicators/originals/*.md` are the verbatim operator-uploaded GROUND TRUTH the
clean-room `tos`/`tsp` ports were derived from ("Read-only ground truth: never edit
the script blocks"). Until now that was a prose banner with no enforcement: a silent
edit to the ground truth — or a new unpinned originals file — would go undetected and
could quietly invalidate every golden-vector claim derived from it.

This test hash-pins the originals against a committed manifest and fails CI (the
required `pytest` check) on ANY drift:
  * a pinned file whose bytes changed  -> sha mismatch,
  * a new originals `*.md` not in the manifest -> unpinned-file failure,
  * a manifest entry whose file was removed/renamed -> stale-entry failure.

Legitimately updating an original (a fresh operator upload) is a deliberate two-part
change: replace the file AND update `ORIGINALS_MANIFEST.sha256` in the same commit —
which is exactly the visible, reviewable event the pin exists to force.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

ORIGINALS_DIR = Path(__file__).resolve().parents[2] / "docs" / "indicators" / "originals"
MANIFEST = ORIGINALS_DIR / "ORIGINALS_MANIFEST.sha256"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _parse_manifest() -> dict[str, str]:
    pins: dict[str, str] = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        sha, name = line.split(maxsplit=1)
        pins[name.strip()] = sha.strip()
    return pins


def _present_originals() -> set[str]:
    return {p.name for p in ORIGINALS_DIR.glob("*.md")}


def test_manifest_exists() -> None:
    assert MANIFEST.is_file(), f"missing originals integrity manifest: {MANIFEST}"


def test_manifest_covers_exactly_the_present_originals() -> None:
    pins = set(_parse_manifest())
    present = _present_originals()
    unpinned = present - pins
    stale = pins - present
    assert (
        not unpinned
    ), f"originals present but NOT hash-pinned (add to manifest): {sorted(unpinned)}"
    assert (
        not stale
    ), f"manifest pins files that no longer exist (remove stale entries): {sorted(stale)}"


def test_each_original_matches_its_pinned_hash() -> None:
    pins = _parse_manifest()
    drift = {
        name: (pinned, _sha256(ORIGINALS_DIR / name))
        for name, pinned in pins.items()
        if _sha256(ORIGINALS_DIR / name) != pinned
    }
    assert not drift, (
        "indicator ground-truth originals changed without a manifest update "
        f"(edit the file AND ORIGINALS_MANIFEST.sha256 in the same commit): {drift}"
    )
