"""R4 FinCAD look-ahead-suppression system-contract (hermetic, no IO).

Asserts the literal contract names 'parametric look-ahead bias' verbatim and
carries the economic-mechanism / no-specific-dates / pre-2007-citation directive,
and that ``fincad_system`` is the byte-identity switch: ``False`` -> ``None``
(caller adds NO ``system`` kwarg) and ``True`` -> the contract text.
"""

from __future__ import annotations

from optionsr.agents.research.fincad_contract import FINCAD_SUPPRESSION_SYSTEM, fincad_system


def test_contract_names_parametric_lookahead_bias_verbatim() -> None:
    assert "parametric look-ahead bias" in FINCAD_SUPPRESSION_SYSTEM.lower()


def test_contract_orders_from_economic_mechanism_not_specific_dates() -> None:
    low = FINCAD_SUPPRESSION_SYSTEM.lower()
    assert "economic mechanism" in low
    # It forbids reasoning from recalled specific dates/outcomes.
    assert "specific historical" in low or "specific past" in low
    assert "backward" in low


def test_contract_requires_pre2007_citation() -> None:
    low = FINCAD_SUPPRESSION_SYSTEM.lower()
    assert "pre-2007" in low or "pre-dates 2007" in low
    assert "mechanism_citation" in FINCAD_SUPPRESSION_SYSTEM


def test_fincad_system_disabled_is_none() -> None:
    # None is load-bearing: the caller omits the `system` kwarg entirely -> the
    # model call and its redacted prompt hash stay byte-identical to pre-R4.
    assert fincad_system(False) is None


def test_fincad_system_enabled_returns_contract() -> None:
    assert fincad_system(True) == FINCAD_SUPPRESSION_SYSTEM
