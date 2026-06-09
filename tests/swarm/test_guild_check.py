"""Hermetic tests for the guild path-allow-list matcher (Phase A1.3)."""

from __future__ import annotations

import pytest

from optionsr.agents.swarm import guild_check as gc

_AL = gc.load_allowlists()


@pytest.mark.parametrize(
    "guild,path,allowed",
    [
        ("lead-a", "src/optionsr/sleeves/A.py", True),
        ("lead-a", "infra/foo.tf", False),  # case 1
        ("lead-a", "src/optionsr/agents/swarm/queue.py", False),  # Quants deny agents/**
        ("lead-infra", "src/optionsr/sleeves/A.py", False),  # case 2
        ("lead-infra", "infra/main.tf", True),
        ("lead-platform", "src/optionsr/lib/afml/gates.py", True),  # case 3
        ("lead-platform", "src/optionsr/agents/swarm/queue.py", True),  # carve-out
        ("lead-platform", "src/optionsr/agents/research/board.py", False),  # platform deny
        ("lead-runtime", "src/optionsr/agents/research/board.py", True),
        ("lead-runtime", "src/optionsr/agents/swarm/queue.py", False),  # swarm = platform
        ("lead-platform", "tests/swarm/test_queue.py", True),  # tests universal
    ],
)
def test_path_matching(guild: str, path: str, allowed: bool) -> None:
    assert (gc.violations_for(guild, [path], _AL) == []) is allowed


def test_unknown_guild_raises() -> None:  # case 5 (lib level)
    with pytest.raises(KeyError):
        gc.violations_for("lead-zzz", ["x"], _AL)


def test_glob_translation_segments() -> None:
    star = gc._glob_to_regex("src/*/x.py")
    assert star.match("src/a/x.py") and not star.match("src/a/b/x.py")
    dstar = gc._glob_to_regex("src/**")
    assert dstar.match("src/a/b/c.py") and dstar.match("src/a.py")


def test_main_unset_active_guild_blocks(monkeypatch: pytest.MonkeyPatch) -> None:  # case 4
    monkeypatch.delenv("ACTIVE_GUILD", raising=False)
    assert gc.main(["infra/foo.tf"]) == 1


def test_main_unknown_guild_blocks(monkeypatch: pytest.MonkeyPatch) -> None:  # case 5 (CLI)
    monkeypatch.setenv("ACTIVE_GUILD", "lead-zzz")
    assert gc.main(["anything"]) == 1


def test_main_allows_in_lane(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACTIVE_GUILD", "lead-platform")
    assert gc.main(["src/optionsr/lib/x.py", "tests/swarm/test_x.py"]) == 0


def test_main_blocks_violation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACTIVE_GUILD", "lead-a")
    assert gc.main(["src/optionsr/sleeves/ok.py", "infra/bad.tf"]) == 1
