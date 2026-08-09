"""H2-H4 (migration runbook, addendum 55): no laptop-absolute path defaults.

The Phase 0 sweep found four operator scripts whose DEFAULTS baked laptop
paths — silently wrong on any other machine. H2/H3 go fail-LOUD (required
args); H4 derives from the script's own location.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]


def _load(script: str):
    name = script.replace("/", "_").removesuffix(".py") + "_under_test"
    spec = importlib.util.spec_from_file_location(name, _REPO / "scripts" / script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    # Dataclass-bearing scripts need the module registered before exec
    # (dataclasses resolves cls.__module__ through sys.modules).
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def test_upload_orats_bulk_requires_explicit_source() -> None:
    mod = _load("upload_orats_bulk.py")
    with pytest.raises(SystemExit):
        mod.parse_args(["--dry-run"])  # no --source -> refuse loudly
    ns = mod.parse_args(["--source", "/Volumes/ORR-DATA/ORATS_Historical_Bulk", "--dry-run"])
    assert str(ns.source) == "/Volumes/ORR-DATA/ORATS_Historical_Bulk"


def test_upload_orats_bulk_relocate_requires_explicit_target() -> None:
    mod = _load("upload_orats_bulk.py")
    # --relocate without --relocate-target must refuse (no silent
    # Application-Support default dragging 181 GB onto an internal disk).
    with pytest.raises(SystemExit):
        mod.parse_args(["--source", "/tmp/x", "--relocate"])


def test_probe_orats_bulk_requires_explicit_bulk_root() -> None:
    mod = _load("probe_orats_bulk.py")
    with pytest.raises(SystemExit):
        mod.parse_args([])
    ns = mod.parse_args(["--bulk-root", "/Volumes/ORR-DATA/ORATS_Historical_Bulk"])
    assert str(ns.bulk_root) == "/Volumes/ORR-DATA/ORATS_Historical_Bulk"


def test_leakage_probes_main_checkout_default_is_derived_not_hardcoded() -> None:
    mod = _load("research/leakage_probes.py")
    assert Path(mod.DEFAULT_MAIN_CHECKOUT) == _REPO


def test_backlog_dispatcher_configures_info_logging() -> None:
    # Addendum 49 note: per-cell heartbeats are logger.info — invisible without
    # a handler. The dispatcher must configure INFO logging.
    import logging

    mod = _load("research/run_backlog_campaign.py")
    root = logging.getLogger()
    prior_level, prior_handlers = root.level, list(root.handlers)
    try:
        for h in list(root.handlers):
            root.removeHandler(h)
        root.setLevel(logging.WARNING)
        mod._configure_logging()
        assert logging.getLogger("optionsr.agents.research.campaign_runner").isEnabledFor(
            logging.INFO
        )
    finally:
        root.setLevel(prior_level)
        for h in list(root.handlers):
            root.removeHandler(h)
        for h in prior_handlers:
            root.addHandler(h)


def test_probe_strict_checks_arm_by_canonical_name_anywhere(tmp_path: Path) -> None:
    # Review finding: the silent-disarm half of H3 was unpinned. Strict
    # full-archive checks arm on the canonical NAME at any location and
    # disarm on any other name — never a machine-path comparison.
    mod = _load("probe_orats_bulk.py")
    anywhere = tmp_path / "volumes-sim" / "ORATS_Historical_Bulk"
    anywhere.mkdir(parents=True)
    assert mod._is_default_bulk_root(anywhere)
    renamed = tmp_path / "volumes-sim" / "bulk-copy"
    renamed.mkdir()
    assert not mod._is_default_bulk_root(renamed)


def test_leakage_parser_default_is_the_derived_constant() -> None:
    # Review finding: a partial revert hardcoding the parser default while
    # leaving the constant defined was caught by nothing. Pin the parser.
    mod = _load("research/leakage_probes.py")
    # main() builds its parser inline; pin the constant AND that the source
    # wires it (a parser-level probe would need main's full arg surface).
    src = (_REPO / "scripts" / "research" / "leakage_probes.py").read_text(encoding="utf-8")
    assert "default=DEFAULT_MAIN_CHECKOUT," in src
    assert '"/Users/' not in src.split("def main")[1].split("--seed")[0]
    assert Path(mod.DEFAULT_MAIN_CHECKOUT) == _REPO


def test_backlog_dispatcher_main_wires_logging() -> None:
    # Review finding: deleting the _configure_logging() CALL in main() killed
    # no test. Pin the wiring at source level (main() is exercised end-to-end
    # elsewhere; a call-site pin is the cheapest honest guard).
    src = (_REPO / "scripts" / "research" / "run_backlog_campaign.py").read_text(encoding="utf-8")
    body = src.split("def main(", 1)[1]
    assert "_configure_logging()" in body.split("args = _parse_args", 1)[0]
