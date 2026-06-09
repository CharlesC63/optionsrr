"""CI check (A1.3): guild_allowlists.yaml is a faithful mirror of CLAUDE.md.

CLAUDE.md is the source of truth. This pins the CLAUDE.md-derived path globs and
asserts (a) they still appear in CLAUDE.md (so the test's model is current) and
(b) the YAML guild they map to carries them — catching drift in either file.
"""

from __future__ import annotations

import re
from pathlib import Path

from optionsr.agents.swarm import guild_check as gc

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CLAUDE_MD = (_REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")

# CLAUDE.md-derived path globs, by the guild(s) they map to.
_QUANTS_ALLOW = [
    "src/optionsr/sleeves/**",
    "src/optionsr/signals/**",
    "src/optionsr/indicators/**",
    "feature_registry/**",
    "notebooks/research/**",
]
_QUANTS_DENY = ["src/optionsr/agents/**", "infra/**", "models/registry.yaml"]
_PLATFORM_ALLOW = ["src/optionsr/contracts.py", "src/optionsr/lib/**"]
_INFRA_ALLOW = ["infra/**", "models/registry.yaml"]
_RUNTIME_ALLOW = ["src/optionsr/agents/**"]

_QUANTS_GUILDS = ("lead-a", "lead-b", "lead-c")


def _claude_has(glob: str) -> bool:
    # globs appear as `backtick`-quoted tokens in CLAUDE.md.
    return f"`{glob}`" in _CLAUDE_MD


def test_six_guilds_present() -> None:
    al = gc.load_allowlists()
    assert set(al) == {"lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime"}


def test_quants_leads_share_one_allowlist() -> None:
    al = gc.load_allowlists()
    a, b, c = (al[g] for g in _QUANTS_GUILDS)
    assert a["allow"] == b["allow"] == c["allow"]
    assert a.get("deny") == b.get("deny") == c.get("deny")


def test_quants_globs_match_claude_md() -> None:
    al = gc.load_allowlists()
    spec = al["lead-a"]
    for glob in _QUANTS_ALLOW:
        assert _claude_has(glob), f"{glob} missing from CLAUDE.md — drift"
        assert glob in spec["allow"], f"{glob} missing from lead-a allow"
    for glob in _QUANTS_DENY:
        assert _claude_has(glob)
        assert glob in spec.get("deny", [])


def test_platform_infra_runtime_globs_match_claude_md() -> None:
    al = gc.load_allowlists()
    for glob in _PLATFORM_ALLOW:
        assert _claude_has(glob)
        assert glob in al["lead-platform"]["allow"]
    for glob in _INFRA_ALLOW:
        assert _claude_has(glob)
        assert glob in al["lead-infra"]["allow"]
    for glob in _RUNTIME_ALLOW:
        assert _claude_has(glob)
        assert glob in al["lead-runtime"]["allow"]


def test_swarm_carveout_is_declared_for_platform() -> None:
    # The agents/swarm carve-out is intentionally NOT in CLAUDE.md; it must live
    # under carveouts (audited), not silently in allow.
    al = gc.load_allowlists()
    carve = al["lead-platform"].get("carveouts", [])
    assert "src/optionsr/agents/swarm/**" in carve
    assert not _claude_has("src/optionsr/agents/swarm/**")  # genuinely an addition


def test_claude_md_has_guild_section() -> None:
    assert re.search(r"^##\s+Guild allow/deny", _CLAUDE_MD, re.MULTILINE)
