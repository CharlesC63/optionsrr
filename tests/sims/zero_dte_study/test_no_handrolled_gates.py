"""LOCK-027 §7 recurrence tripwire — repo-wide.

The 0DTE study engine was written the day after LOCK-025 fixed the advancement
gate; it hand-rolled its own gate from the un-amended manual §5 text and silently
re-created both failure modes. LOCK-027 §7 binds: **no module outside ``lib/afml/``
may hand-roll an advancement/screen verdict.**

PR-3 (EOD backtester green-light) widens this tripwire from ``src/optionsr/sims/**``
to **all of ``src/optionsr/**``** — the precondition the chain handoff names
("gates via lib/afml/gates.py only … the tripwire test must cover src/optionsr/**").
The single source of truth, ``lib/afml/gates.py`` (where the thresholds are *defined*
as named constants), is the only file allowlisted.

The scan uses :mod:`tokenize`, so it sees only real numeric literals adjacent to a
comparison operator — docstrings, comments, named-constant references
(``auc >= SHIP_AUC_MIN``), and string mentions of the thresholds never trip it.
"""

from __future__ import annotations

import tokenize
from pathlib import Path

# The ship-rule / screen thresholds that must live ONLY in lib/afml/gates.py.
_GATE_VALUES = {0.95, 0.04, 0.55}
_COMPARISONS = {"<", ">", "<=", ">=", "==", "!="}

_SRC_ROOT = Path(__file__).resolve().parents[3] / "src" / "optionsr"
# Single source of truth: the gate thresholds are DEFINED here (as named
# constants via ``=`` assignment, never a comparison), so this file is exempt.
_ALLOWLIST = {(_SRC_ROOT / "lib" / "afml" / "gates.py").resolve()}


def _src_py_files() -> list[Path]:
    # Skip macOS/iCloud duplicate artifacts ("foo 2.py") and pycache — they are
    # never tracked/checked-out in CI; scanning them locally would be noise.
    return sorted(
        p
        for p in _SRC_ROOT.rglob("*.py")
        if " " not in p.name and "__pycache__" not in p.parts and p.resolve() not in _ALLOWLIST
    )


def _significant_tokens(path: Path) -> list[tokenize.TokenInfo]:
    skip = {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENCODING,
        tokenize.ENDMARKER,
    }
    with path.open("rb") as fh:
        return [t for t in tokenize.tokenize(fh.readline) if t.type not in skip]


def _violations(path: Path) -> list[str]:
    toks = _significant_tokens(path)
    out: list[str] = []
    for i, tok in enumerate(toks):
        if tok.type != tokenize.NUMBER:
            continue
        try:
            val = float(tok.string)
        except ValueError:
            continue
        if val not in _GATE_VALUES:
            continue
        prev_op = toks[i - 1].string if i > 0 and toks[i - 1].type == tokenize.OP else ""
        next_op = (
            toks[i + 1].string if i + 1 < len(toks) and toks[i + 1].type == tokenize.OP else ""
        )
        if prev_op in _COMPARISONS or next_op in _COMPARISONS:
            out.append(f"{path}:{tok.start[0]}: hand-rolled gate literal {tok.string!r}")
    return out


def test_no_handrolled_gate_literals_in_src() -> None:
    """No module under src/optionsr/** (except lib/afml/gates.py) may compare against a
    bare four-metric/screen threshold literal — they must call gates.* or reference the
    named SHIP_* constants (LOCK-027 §7; PR-3 EOD green-light precondition)."""
    found: list[str] = []
    for path in _src_py_files():
        found.extend(_violations(path))
    assert not found, (
        "LOCK-027 §7 violation — a module under src/optionsr/ hand-rolls an "
        "advancement/screen verdict. The four-metric / screen thresholds "
        "(0.95 / 0.04 / 0.55) must live ONLY in optionsr.lib.afml.gates; callers must "
        "call gates.stage_a_screen / stage_b_gate / delta1_oos_verdict or reference the "
        "named SHIP_* constants. Offenders:\n  " + "\n  ".join(found)
    )


def test_allowlist_resolves_to_a_real_file() -> None:
    """Guard: the single-source-of-truth allowlist must point at a file that exists,
    so a future move of gates.py cannot silently neuter the allowlist."""
    assert _ALLOWLIST == {(_SRC_ROOT / "lib" / "afml" / "gates.py").resolve()}
    for p in _ALLOWLIST:
        assert p.is_file(), f"allowlisted gates source missing: {p}"


def test_tripwire_detects_a_planted_literal(tmp_path: Path) -> None:
    """Self-test: the tokenizer scan flags a real comparison but not a docstring or a
    named-constant reference."""
    good = tmp_path / "good.py"
    good.write_text(
        '"""path_ic >= 0.04 is documented here."""\nx = 1\nif auc >= SHIP_AUC_MIN:\n    pass\n'
    )
    assert _violations(good) == []
    bad = tmp_path / "bad.py"
    bad.write_text("auc = 0.6\nif auc >= 0.55:\n    pass\n")
    assert _violations(bad), "tripwire failed to detect a planted comparison literal"
