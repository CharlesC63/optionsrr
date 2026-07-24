"""CI check (A1.3, as amended by LOCK-040 amendment 003): guild_allowlists invariants.

LOCK-042 §D3/§D7.3 removed the CLAUDE.md `## Guild allow/deny` mirror; LOCK-040
amendment 003 §A3 makes `.claude/guild_allowlists.yaml` the single canonical
build-time (LOCK-042 §D11 "Sense 2") scope surface. This test therefore no longer
diffs against CLAUDE.md.

It pins the YAML against an explicit in-test spec by SET EQUALITY (bidirectional --
a YAML-only grant fails here, which the previous subset-only assertions did not
catch) and enforces the operator-only enforcement-surface deny (am-003 §A1/§A2).

The filename is retained deliberately: `.github/workflows/guild_hook.yml:36`
hardcodes it, and renaming it is a second failure mode for zero functional gain.
"""

from __future__ import annotations

import re
from pathlib import Path

from optionsr.agents.swarm import guild_check as gc

_REPO_ROOT = Path(__file__).resolve().parents[2]

_GUILDS = {"lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime"}
_QUANTS_GUILDS = ("lead-a", "lead-b", "lead-c")

# LOCK-040 amendment 003 §A2 -- no guild may write the enforcement machinery.
_OPERATOR_ONLY_DENY = [
    ".github/**",
    ".claude/**",
    "CLAUDE.md",
    "optionsr_logs/decisions/**",
]

# The pinned canonical spec. Any .claude/guild_allowlists.yaml change MUST land
# here in the SAME PR -- that is the whole point of set equality.
_SPEC: dict[str, dict[str, list[str]]] = {
    "lead-a": {
        "allow": [
            "src/optionsr/sleeves/**",
            "src/optionsr/signals/**",
            "src/optionsr/indicators/**",
            "feature_registry/**",
            "notebooks/research/**",
            "tests/**",
        ],
        "carveouts": [],
        "deny": [
            *_OPERATOR_ONLY_DENY,
            "src/optionsr/agents/**",
            "infra/**",
            "models/registry.yaml",
        ],
    },
    "lead-platform": {
        "allow": ["src/optionsr/contracts.py", "src/optionsr/lib/**", "tests/**"],
        "carveouts": [
            "src/optionsr/agents/swarm/**",
            "scripts/swarm/**",
            "docs/architecture/**",
        ],
        "deny": [
            *_OPERATOR_ONLY_DENY,
            "src/optionsr/agents/research/**",
            "models/registry.yaml",
        ],
    },
    "lead-infra": {
        "allow": ["infra/**", "terraform/**", "models/registry.yaml", "tests/**"],
        "carveouts": [],
        "deny": list(_OPERATOR_ONLY_DENY),
    },
    "lead-runtime": {
        "allow": ["src/optionsr/agents/**", "src/optionsr/broker/**", "tests/**"],
        "carveouts": [],
        "deny": [*_OPERATOR_ONLY_DENY, "src/optionsr/agents/swarm/**"],
    },
}
# lead-b / lead-c inherit via the `*quants` YAML alias.
_SPEC["lead-b"] = _SPEC["lead-a"]
_SPEC["lead-c"] = _SPEC["lead-a"]


def test_six_guilds_present() -> None:
    assert set(gc.load_allowlists()) == _GUILDS


def test_quants_leads_share_one_allowlist() -> None:
    al = gc.load_allowlists()
    a, b, c = (al[g] for g in _QUANTS_GUILDS)
    assert a["allow"] == b["allow"] == c["allow"]
    assert a.get("deny") == b.get("deny") == c.get("deny")


def test_yaml_matches_pinned_spec_exactly() -> None:
    """SET EQUALITY in both directions -- a YAML-only grant is a failure."""
    al = gc.load_allowlists()
    assert set(al) == set(_SPEC)
    for guild, want in _SPEC.items():
        got = al[guild]
        for key in ("allow", "carveouts", "deny"):
            assert set(got.get(key, [])) == set(want[key]), (
                f"{guild}.{key} drift -- yaml={sorted(set(got.get(key, [])))} "
                f"spec={sorted(set(want[key]))}"
            )


def test_enforcement_surfaces_are_operator_only() -> None:
    """The enforced may not write the enforcer (LOCK-040 amendment 003 §A2)."""
    al = gc.load_allowlists()
    probes = [
        ".github/workflows/guild_hook.yml",
        ".github/workflows/lock_integrity.yml",
        ".github/workflows/quant_write_scope.yml",
        ".claude/hooks/guild-check.sh",
        ".claude/hooks/quant-write-scope-check.sh",
        ".claude/guild_allowlists.yaml",
        ".claude/settings.json",
        "CLAUDE.md",
        "optionsr_logs/decisions/lock_manifest.txt",
    ]
    for guild, spec in al.items():
        for p in probes:
            assert not gc.is_allowed(p, spec), f"{guild} may write enforcement surface {p}"


def test_claude_md_has_no_guild_allow_deny_section() -> None:
    """LOCK-042 §D7.3 regression lock -- the mirror stays deleted.

    This inverts the old `test_claude_md_has_guild_section`, which is the
    assertion that forced commit 71b44f4 to re-add the section five days after
    LOCK-042 removed it.
    """
    claude_md = (_REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert not re.search(r"^##\s+Guild allow/deny", claude_md, re.MULTILINE)
    assert re.search(r"^##\s+Authority & write_scope", claude_md, re.MULTILINE)
