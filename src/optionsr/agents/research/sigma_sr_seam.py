"""R9(a) — the empirical cross-trial ``sigma_SR`` activation seam (LOCK-035 am-002 D4).

``lib/afml/dsr.deflated_sharpe`` scales the Bailey-Lopez de Prado eq.-17
selection-bias hurdle by ``sigma_SR``. Today that falls back to ``sr_std`` --
the candidate's OWN estimation error rather than the dispersion across the N
trials actually searched -- so the hurdle is a LOWER bound and every published
DSR is an UPPER bound (see ``dsr.SIGMA_SR_BASIS_NOTE``).

The empirical upgrade is verdict-changing, so LOCK-035 amendment 002 D4 requires
it to activate ONLY behind a config flag, never by a silent code edit -- the
condition stated at ``optionsr_logs/FUGU_TRANSITION_PROMPT_2026-07-19.md:128``
("the empirical path activating only behind the config seam"). This module is
that seam and nothing else: it reads one boolean out of
``config/sigma_sr_empirical.yaml``.

Fail-safe-INERT by construction: a missing, unreadable, malformed, or
non-boolean file reads as ``False``. Inertness is the safe direction here --
``False`` preserves today's byte-identical behaviour, whereas a spuriously
``True`` read would route the loop into the fail-closed halt.

Nothing in this module computes, stores, or influences a verdict. It holds no
gate constant (LOCK-027 section 7).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

__all__ = ["SIGMA_SR_SEAM_CONFIG", "sigma_sr_empirical_binding"]

#: Repo-relative path of the seam file. ``parents[4]`` walks
#: ``.../src/optionsr/agents/research/sigma_sr_seam.py`` -> repo root, matching
#: ``agents/research/payoff_transport.py``'s own config resolution.
SIGMA_SR_SEAM_CONFIG = Path(__file__).resolve().parents[4] / "config" / "sigma_sr_empirical.yaml"


@lru_cache(maxsize=8)
def sigma_sr_empirical_binding(path: Path | None = None) -> bool:
    """``True`` iff ``config/sigma_sr_empirical.yaml`` sets ``binding: true``.

    The default, and the only value supported this cycle, is ``False``. A
    ``True`` read does NOT activate the empirical path: the per-event
    trial-Sharpe populator is deliberately not built, so the research loop
    treats ``True`` as a fail-closed HALT (``research.loop_halt``) rather than
    silently gating on an unmeasured ``sigma_trial`` -- exactly what master-plan
    DF-6 forbids.

    Args:
        path: Override for tests. ``None`` -> :data:`SIGMA_SR_SEAM_CONFIG`.

    Returns:
        The flag, or ``False`` on any absence/read/parse failure.
    """
    import yaml

    target = SIGMA_SR_SEAM_CONFIG if path is None else Path(path)
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError:
        return False
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError:
        return False
    if not isinstance(data, dict):
        return False
    return data.get("binding") is True
