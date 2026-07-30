"""``scripts/promote.py --canary`` / ``--canary-retire`` — the canary allowlist
writer (LOCK-029 amendment 002).

What these tests pin:

1. Happy path: a valid D2 canary manifest lands exactly one entry in the
   ``canary:`` tier of ``strategy_allowlist.yaml``; retire removes it.
2. Occupancy: while the tier holds an entry whose expiry is today-or-later
   (UTC), a second add is refused — ONE canary at a time, fund-wide (D3.3).
3. An EXPIRED entry is replaceable: it is dropped and the new entry lands.
4. Strict validation: bad underlying, package quantity != 1, past/today
   expiry, missing/empty purpose, bad structure, unknown fields all refuse
   with a nonzero exit and NO write.
5. The ``paper:``/``live:`` tiers and the file's header comments are
   byte-preserved — only the ``canary:`` section is rewritten.
6. The ship-rule manifest assert is NEVER invoked on canary paths (am-002 D3),
   and the canary path never touches ``models/registry.yaml`` and never runs
   git (the ceremony is the operator squash-merge, not a writer commit).

All tests run against tmp_path with the module's path constants patched — no
network, no writes to the real allowlist/registry.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "promote.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("promote_canary_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


promote_mod = _load()

# The implementation runs the canary calendar on UTC dates; the tests must use
# the same clock or the today/yesterday boundary cases go flaky at midnight.
_TODAY = datetime.now(UTC).date()

# Baseline allowlist with header comments and a POPULATED paper tier, so the
# byte-preservation assertions are non-trivial.
_BASELINE = (
    "# Live strategy allowlist for the L1 Intent node (LOCK-029 amendment-1 §A5).\n"
    "#\n"
    "# Single writer: scripts/promote.py (LOCK-002 firewall extension, §A5).\n"
    "schema_version: 1\n"
    "paper:\n"
    "  - strat_alpha_v1\n"
    "live: []\n"
)


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Patch every path constant to tmp_path; seed allowlist + registry."""
    allowlist = tmp_path / "config" / "runtime" / "strategy_allowlist.yaml"
    allowlist.parent.mkdir(parents=True)
    allowlist.write_text(_BASELINE, encoding="utf-8")

    registry = tmp_path / "models" / "registry.yaml"
    registry.parent.mkdir()
    registry.write_text("cemetery: {}\ncurrent_live: {}\ncurrent_paper: {}\n", encoding="utf-8")

    monkeypatch.setattr(promote_mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(promote_mod, "ALLOWLIST_PATH", allowlist)
    monkeypatch.setattr(promote_mod, "REGISTRY_PATH", registry)
    monkeypatch.setattr(
        promote_mod, "PROMOTIONS_LOG_DIR", tmp_path / "optionsr_logs" / "promotions"
    )
    return tmp_path


def _manifest(tmp_path: Path, *, drop: str | None = None, **overrides: Any) -> Path:
    """Write a canary manifest; override or drop fields to build bad shapes."""
    m: dict[str, Any] = {
        "strategy_id": "canary_spy_vertical_v1",
        "purpose": "Prove L1-L5 emits, fills, and reconciles one SPY vertical in paper.",
        "max_package_quantity": 1,
        "underlyings": ["SPY"],
        "structures": ["vertical", "single"],
        "expires": (_TODAY + timedelta(days=14)).isoformat(),
    }
    m.update(overrides)
    if drop is not None:
        del m[drop]
    p = tmp_path / "canary_manifest.yaml"
    p.write_text(yaml.safe_dump(m), encoding="utf-8")
    return p


def _allowlist_path(env: Path) -> Path:
    return env / "config" / "runtime" / "strategy_allowlist.yaml"


def _read_allowlist(env: Path) -> dict[str, Any]:
    return yaml.safe_load(_allowlist_path(env).read_text(encoding="utf-8"))


def _seed_canary_entry(env: Path, strategy_id: str, expires: str) -> None:
    """Append a canary section to the baseline allowlist directly."""
    _allowlist_path(env).write_text(
        _BASELINE
        + (
            "canary:\n"
            f"  - strategy_id: {strategy_id}\n"
            '    purpose: "Seeded by test."\n'
            "    max_package_quantity: 1\n"
            "    underlyings: [SPY]\n"
            "    structures: [vertical]\n"
            f'    expires: "{expires}"\n'
        ),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 1. Happy path: add, then retire
# ---------------------------------------------------------------------------


def test_canary_add_happy_path(env: Path, tmp_path: Path) -> None:
    rc = promote_mod.main(["--canary", str(_manifest(tmp_path))])
    assert rc == 0

    data = _read_allowlist(env)
    assert data["schema_version"] == 1
    assert data["paper"] == ["strat_alpha_v1"]
    assert data["live"] == []
    assert len(data["canary"]) == 1
    entry = data["canary"][0]
    assert entry == {
        "strategy_id": "canary_spy_vertical_v1",
        "purpose": "Prove L1-L5 emits, fills, and reconciles one SPY vertical in paper.",
        "max_package_quantity": 1,
        "underlyings": ["SPY"],
        "structures": ["vertical", "single"],
        "expires": (_TODAY + timedelta(days=14)).isoformat(),
    }


def test_canary_add_writes_activity_log(env: Path, tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    rc = promote_mod.main(["--canary", str(manifest)])
    assert rc == 0

    logs = list((env / "optionsr_logs" / "promotions").glob("*_canary_*_add.json"))
    assert len(logs) == 1
    log = json.loads(logs[0].read_text(encoding="utf-8"))
    assert log["mode"] == "add"
    assert log["tier"] == "canary"
    assert log["strategy_id"] == "canary_spy_vertical_v1"
    assert log["lock_ref"] == "LOCK-029 amendment 002"
    assert log["entry"]["max_package_quantity"] == 1
    assert log["manifest_path"] == str(manifest)
    assert len(log["manifest_sha256"]) == 64


def test_canary_retire_happy_path(env: Path, tmp_path: Path) -> None:
    assert promote_mod.main(["--canary", str(_manifest(tmp_path))]) == 0
    rc = promote_mod.main(["--canary-retire", "canary_spy_vertical_v1"])
    assert rc == 0

    data = _read_allowlist(env)
    assert data["canary"] == []
    assert data["paper"] == ["strat_alpha_v1"]
    assert data["live"] == []

    logs = list((env / "optionsr_logs" / "promotions").glob("*_canary_*_retire.json"))
    assert len(logs) == 1
    log = json.loads(logs[0].read_text(encoding="utf-8"))
    assert log["mode"] == "retire"
    assert log["removed_entry"]["strategy_id"] == "canary_spy_vertical_v1"
    assert log["remaining"] == []


def test_canary_retire_absent_id_errors(env: Path) -> None:
    with pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--canary-retire", "never_added"])
    assert exc_info.value.code == 1
    # No canary tier appears from a failed retire; file untouched.
    assert _allowlist_path(env).read_text(encoding="utf-8") == _BASELINE


# ---------------------------------------------------------------------------
# 2/3. Occupancy refusal + expired-entry-is-replaceable
# ---------------------------------------------------------------------------


def test_occupancy_refusal_unexpired_entry(
    env: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert promote_mod.main(["--canary", str(_manifest(tmp_path))]) == 0
    before = _allowlist_path(env).read_text(encoding="utf-8")

    second = _manifest(tmp_path, strategy_id="canary_second_v1")
    with pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--canary", str(second)])
    assert exc_info.value.code == 1
    assert "ONE canary" in capsys.readouterr().err
    # The refusal left the file byte-identical.
    assert _allowlist_path(env).read_text(encoding="utf-8") == before


def test_occupancy_refusal_entry_expiring_today(env: Path, tmp_path: Path) -> None:
    """expires == today is today-or-later: still occupied (VOID only AFTER it)."""
    _seed_canary_entry(env, "canary_today_v1", _TODAY.isoformat())
    with pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--canary", str(_manifest(tmp_path, strategy_id="canary_new_v1"))])
    assert exc_info.value.code == 1
    assert [r["strategy_id"] for r in _read_allowlist(env)["canary"]] == ["canary_today_v1"]


def test_expired_entry_is_replaceable(env: Path, tmp_path: Path) -> None:
    _seed_canary_entry(env, "canary_stale_v1", (_TODAY - timedelta(days=1)).isoformat())
    rc = promote_mod.main(["--canary", str(_manifest(tmp_path, strategy_id="canary_fresh_v1"))])
    assert rc == 0

    ids = [r["strategy_id"] for r in _read_allowlist(env)["canary"]]
    assert ids == ["canary_fresh_v1"]

    logs = list((env / "optionsr_logs" / "promotions").glob("*_canary_*_add.json"))
    assert len(logs) == 1
    log = json.loads(logs[0].read_text(encoding="utf-8"))
    assert log["expired_dropped"] == ["canary_stale_v1"]


# ---------------------------------------------------------------------------
# 4. Validation failures — each refuses with exit 1 and writes nothing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "kwargs"),
    [
        ("bad_underlying", {"underlyings": ["SPY", "QQQ"]}),
        ("underlyings_not_a_list", {"underlyings": "SPY"}),
        ("empty_underlyings", {"underlyings": []}),
        ("bad_structure", {"structures": ["condor"]}),
        ("package_qty_2", {"max_package_quantity": 2}),
        ("package_qty_bool", {"max_package_quantity": True}),
        ("past_expiry", {"expires": (_TODAY - timedelta(days=1)).isoformat()}),
        ("today_expiry_not_future", {"expires": _TODAY.isoformat()}),
        ("garbage_expiry", {"expires": "not-a-date"}),
        ("missing_purpose", {"drop": "purpose"}),
        ("empty_purpose", {"purpose": "   "}),
        ("missing_strategy_id", {"drop": "strategy_id"}),
        ("unknown_field", {"metrics": {"auc": 0.99}}),
    ],
)
def test_validation_failures_refuse_and_do_not_write(
    env: Path, tmp_path: Path, label: str, kwargs: dict[str, Any]
) -> None:
    manifest = _manifest(tmp_path, **kwargs)
    with pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--canary", str(manifest)])
    assert exc_info.value.code == 1, label
    assert _allowlist_path(env).read_text(encoding="utf-8") == _BASELINE, label


def test_missing_manifest_file_refused(env: Path, tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--canary", str(tmp_path / "does_not_exist.yaml")])
    assert exc_info.value.code == 1


def test_malformed_allowlist_refused(env: Path, tmp_path: Path) -> None:
    """A file missing the paper:/live: tiers is never a license to rewrite it."""
    _allowlist_path(env).write_text("schema_version: 1\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--canary", str(_manifest(tmp_path))])
    assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# 5. paper:/live: tiers and header comments are byte-preserved
# ---------------------------------------------------------------------------


def test_paper_live_tiers_and_comments_byte_preserved_on_add(env: Path, tmp_path: Path) -> None:
    assert promote_mod.main(["--canary", str(_manifest(tmp_path))]) == 0
    text = _allowlist_path(env).read_text(encoding="utf-8")
    # Everything that was in the file before the add is still there, byte for
    # byte, as a prefix — the canary section is purely appended.
    assert text.startswith(_BASELINE)


def test_paper_live_tiers_and_comments_byte_preserved_on_retire(env: Path, tmp_path: Path) -> None:
    assert promote_mod.main(["--canary", str(_manifest(tmp_path))]) == 0
    assert promote_mod.main(["--canary-retire", "canary_spy_vertical_v1"]) == 0
    text = _allowlist_path(env).read_text(encoding="utf-8")
    assert text == _BASELINE + "canary: []\n"


# ---------------------------------------------------------------------------
# 6. Ship-rule assert never runs; registry never touched; no git
# ---------------------------------------------------------------------------


def test_ship_rule_assert_not_invoked_on_canary_paths(
    env: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """am-002 D3: the canary path is EXEMPT from the ship-rule manifest assert."""

    def _boom(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("ship-rule assert must not run on canary paths (am-002 D3)")

    monkeypatch.setattr(promote_mod, "_assert_manifest_metrics_clear_ship_rule", _boom)
    assert promote_mod.main(["--canary", str(_manifest(tmp_path))]) == 0
    assert promote_mod.main(["--canary-retire", "canary_spy_vertical_v1"]) == 0


def test_canary_path_never_touches_registry_or_git(
    env: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The canary tier is not a registry slot and the ceremony is the operator
    squash-merge — no models/registry.yaml write, no git commit."""

    def _no_git(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the canary path must not run git (ceremony = operator PR)")

    monkeypatch.setattr(promote_mod, "_git", _no_git)
    registry = env / "models" / "registry.yaml"
    registry_before = registry.read_bytes()

    assert promote_mod.main(["--canary", str(_manifest(tmp_path))]) == 0
    assert promote_mod.main(["--canary-retire", "canary_spy_vertical_v1"]) == 0

    assert registry.read_bytes() == registry_before


# ---------------------------------------------------------------------------
# CLI mutual exclusion
# ---------------------------------------------------------------------------


def test_canary_mutually_exclusive_with_other_modes(env: Path, tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    rc = promote_mod.main(["--canary", str(manifest), "--slot", "cemetery"])
    assert rc == 1
    rc = promote_mod.main(["--canary", str(manifest), "--canary-retire", "x"])
    assert rc == 1
    rc = promote_mod.main(["--canary-retire", "x", "--from-merged-manifest", "EDGE-001"])
    assert rc == 1
    # None of the refused invocations wrote anything.
    assert _allowlist_path(env).read_text(encoding="utf-8") == _BASELINE
