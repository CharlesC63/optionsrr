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
