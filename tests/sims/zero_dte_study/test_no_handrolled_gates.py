"""LOCK-027 §7 recurrence tripwire.

The 0DTE study engine was written the day after LOCK-025 fixed the advancement
gate; it hand-rolled its own gate from the un-amended manual §5 text and silently
re-created both failure modes. LOCK-027 §7 binds: **no module outside ``lib/afml/``
may hand-roll an advancement/screen verdict.**

This test greps ``src/optionsr/sims/**`` for hand-rolled gate literals
(``> 0.95`` / ``>= 0.04`` / ``>= 0.55`` and friends in *comparison context*) and
fails with a pointer to LOCK-027 §7. It uses :mod:`tokenize` so it sees only real
numeric literals adjacent to comparison operators — docstrings, comments, and
string mentions of the thresholds never trip it.
"""

from __future__ import annotations

import tokenize
from pathlib import Path

# The ship-rule / screen thresholds that must live ONLY in lib/afml/gates.py.
_GATE_VALUES = {0.95, 0.04, 0.55}
_COMPARISONS = {"<", ">", "<=", ">=", "==", "!="}

_SIMS_ROOT = Path(__file__).resolve().parents[3] / "src" / "optionsr" / "sims"


def _sims_py_files() -> list[Path]:
    # Skip macOS/iCloud duplicate artifacts ("foo 2.py") and pycache — they are
    # never tracked/checked-out in CI; scanning them locally would be noise.
    return sorted(
        p for p in _SIMS_ROOT.rglob("*.py") if " " not in p.name and "__pycache__" not in p.parts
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


def test_no_handrolled_gate_literals_in_sims() -> None:
    found: list[str] = []
    for path in _sims_py_files():
        found.extend(_violations(path))
    assert not found, (
        "LOCK-027 §7 violation — a module under src/optionsr/sims/ hand-rolls an "
        "advancement/screen verdict. The four-metric / screen thresholds "
        "(0.95 / 0.04 / 0.55) must live ONLY in optionsr.lib.afml.gates; the study "
        "engine must call gates.stage_a_screen / stage_b_gate / delta1_oos_verdict. "
        "Offenders:\n  " + "\n  ".join(found)
    )


def test_tripwire_detects_a_planted_literal(tmp_path: Path) -> None:
    """Self-test: the tokenizer scan flags a real comparison but not a docstring."""
    good = tmp_path / "good.py"
    good.write_text('"""path_ic >= 0.04 is documented here."""\nx = 1\n')
    assert _violations(good) == []
    bad = tmp_path / "bad.py"
    bad.write_text("auc = 0.6\nif auc >= 0.55:\n    pass\n")
    assert _violations(bad), "tripwire failed to detect a planted comparison literal"
