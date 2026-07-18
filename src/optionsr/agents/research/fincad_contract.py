"""FinCAD [Li-26] inference-time look-ahead-bias suppression system-contract (R4).

A large model has read most of the financial literature and market history in
its training corpus; when asked to ORIGINATE a mechanism-first edge it can
silently reason backward from KNOWN historical outcomes (a specific crash, a
named factor's realised decay) rather than forward from an economic mechanism.
That is *parametric look-ahead bias* — the leakage lives in the model weights,
not in the backtest windows, so the P2.5 discovery/OOS split and the #260
post-cutoff subsample cannot detect it. Li et al. (2026) name it and show that
an explicit inference-time instruction to reason from mechanism (and to cite a
mechanism source that PRE-DATES the evaluation era) measurably suppresses it.

This module is the CONTRACT TEXT only — pure, no IO, hermetically testable. It
returns a ``system=`` string that the caller threads into
``messages_create_with_fallback``; ``fincad_system(False)`` returns ``None`` so
the caller adds NO ``system`` kwarg and the model call (and its redacted
``_prompt_hash``) stays byte-identical to today. It is REPORT-ONLY / opt-in: the
default-off flag lives in ``config/generator_diversification.yaml`` and is
resolved by :mod:`optionsr.agents.research.generator_diversification`. Nothing
here touches the deterministic four-metric gate (``lib/afml/gates.py``).
"""

from __future__ import annotations

__all__ = ["FINCAD_SUPPRESSION_SYSTEM", "fincad_system"]


# The literal contract. It (1) NAMES "parametric look-ahead bias" verbatim so an
# auditor can grep the exact term; (2) orders reasoning from ECONOMIC MECHANISM,
# not recall of specific historical dates/outcomes; (3) requires a mechanism
# citation that pre-dates 2007 (before the modern options-data era the fund
# evaluates over), so the reasoning is anchored to a source that could not
# encode the fund's own evaluation window.
FINCAD_SUPPRESSION_SYSTEM = (
    "You are subject to a FinCAD look-ahead-suppression contract.\n\n"
    "RISK — PARAMETRIC LOOK-AHEAD BIAS. Your training corpus contains market "
    "history and published results the fund's evaluation windows will re-test. "
    "If you reason BACKWARD from a specific historical outcome you recall — a "
    "named crash, a dated regime, a factor whose realised performance you "
    "already know — you inject parametric look-ahead bias: leakage that lives in "
    "your weights, invisible to the discovery/out-of-sample split. This is "
    "forbidden.\n\n"
    "REQUIRED REASONING ORDER. Derive every proposal FORWARD from an ECONOMIC "
    "MECHANISM: who is on the losing side of the trade, why they transact anyway, "
    "and why the effect persists rather than being arbitraged away. Do NOT rely "
    "on recall of specific historical dates, specific realised returns, or the "
    "known outcome of any specific past event. If a mechanism is only plausible "
    "because you remember it 'worked' on a particular date, discard it.\n\n"
    "MECHANISM CITATION. Ground the mechanism in a source that PRE-DATES 2007 — "
    "an academic or practitioner reference for the economic behaviour, not for "
    "any dataset outcome. State it in the 'mechanism_citation' field with its "
    "publication year. A pre-2007 citation demonstrates the mechanism is prior "
    "theory, not hindsight fitted to the fund's evaluation era.\n\n"
    "You have ZERO trading authority; a deterministic validator and the "
    "four-metric gate dispose of your output."
)


def fincad_system(enabled: bool) -> str | None:
    """Return the FinCAD suppression contract when ``enabled`` else ``None``.

    ``None`` is the load-bearing default: the caller MUST omit the ``system``
    kwarg entirely (not pass ``system=None``) when this returns ``None``, so both
    ``client.messages.create`` and the redacted ``_prompt_hash(messages, system)``
    inputs remain byte-identical to the pre-R4 call.
    """
    return FINCAD_SUPPRESSION_SYSTEM if enabled else None
