"""Causal (online) HMM state decoders — validation tooling for the regime audit.

The LOCK-006 CPCV validates the twin against labels built from
``GaussianHMM.predict`` (full-sequence **Viterbi**), a *smoothing* decode: the state
at bar ``t`` depends on bars ``t+1..T``. The deployed server
(``agents/regime.py::_run_inference``) instead decodes each bar as a **1-bar sequence**
— a memoryless single-observation argmax that uses neither the transition matrix nor any
temporal context. Neither matches a *causal online filter* (the proper real-time decode).

This module provides the two causal decoders the audit re-scores against:

* :func:`forward_filter_states` — online forward filtering: the filtered posterior
  ``P(state_t | obs_0..obs_t)`` argmax. Uses the transition matrix but only PAST data.
* :func:`single_obs_states` — the server's decode: ``argmax_s log π_s + log b_s(obs_t)``
  per bar, independently (what ``model.predict(x[t:t+1])`` reduces to).

Both consume a *fitted* ``hmmlearn`` Gaussian HMM and the standardised observation matrix.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.special import logsumexp

_EPS = 1e-300


def _framelogprob(model: Any, X: np.ndarray) -> np.ndarray:
    """Per-bar per-state emission log-probabilities, shape (T, n_components)."""
    return np.asarray(model._compute_log_likelihood(np.asarray(X, dtype="float64")))


# ---------------------------------------------------------------------------
# Shared forward-filter primitives.
#
# These are the per-step pieces of the online forward filter, factored out so a
# *streaming* caller (e.g. ``agents/regime.py``, which classifies one bar at a
# time and must carry ``alpha_{t-1}`` across bars) and the *batch* decoder below
# share one implementation — no second copy of the recursion to drift.
# ---------------------------------------------------------------------------
def log_startprob(model: Any) -> np.ndarray:
    """Log of the HMM initial-state distribution (floored at ``_EPS``)."""
    return np.log(np.asarray(model.startprob_) + _EPS)


def log_transmat(model: Any) -> np.ndarray:
    """Log of the HMM transition matrix (floored at ``_EPS``)."""
    return np.log(np.asarray(model.transmat_) + _EPS)


def emission_logprob(model: Any, X: np.ndarray) -> np.ndarray:
    """Per-bar per-state emission log-probabilities, shape (T, n_components).

    Public alias of the framewise emission log-likelihood so streaming callers
    obtain emission numerics identical to the batch decoder.
    """
    return _framelogprob(model, X)


def filter_init(log_start: np.ndarray, emission_t: np.ndarray) -> np.ndarray:
    """Cold-start filtered log-posterior at ``t=0``: ``normalize(log π + log b(o_0))``.

    There is no transition term yet, so ``argmax`` of this equals the served
    single-observation argmax (``single_obs_states``) — day-one behavior is
    unchanged; temporal smoothing accrues from bar 1 onward via :func:`filter_step`.
    """
    log_alpha = log_start + emission_t
    log_alpha -= logsumexp(log_alpha)
    return log_alpha


def filter_step(
    log_alpha_prev: np.ndarray, log_trans: np.ndarray, emission_t: np.ndarray
) -> np.ndarray:
    """One causal forward-filter step ``alpha_{t-1} → alpha_t`` (normalized log-posterior).

    ``predicted = logsumexp_i(alpha_{t-1}[i] + A[i, j])`` then
    ``alpha_t = normalize(predicted + log b(o_t))``. Uses only past+present
    observations — the state at ``t`` never depends on bars ``> t``.
    """
    predicted = logsumexp(log_alpha_prev[:, None] + log_trans, axis=0)
    log_alpha = predicted + emission_t
    log_alpha -= logsumexp(log_alpha)
    return log_alpha


def forward_filter_states(model: Any, X: np.ndarray) -> np.ndarray:
    """Causal online filtering: argmax of ``P(state_t | obs_0..obs_t)`` per bar.

    Uses the HMM transition matrix but **only past and present** observations — the
    state at bar ``t`` never depends on bars ``> t`` (unlike Viterbi smoothing). This
    is the proper real-time decode an online classifier could serve.

    The recursion is expressed via the shared :func:`filter_init` / :func:`filter_step`
    primitives so the streaming server decode (``agents/regime.py``) stays bit-for-bit
    consistent with this batch reference.
    """
    framelogprob = emission_logprob(model, X)
    log_start = log_startprob(model)
    log_trans = log_transmat(model)
    n_obs = framelogprob.shape[0]
    states = np.empty(n_obs, dtype="int64")

    log_alpha = filter_init(log_start, framelogprob[0])
    states[0] = int(np.argmax(log_alpha))
    for t in range(1, n_obs):
        log_alpha = filter_step(log_alpha, log_trans, framelogprob[t])
        states[t] = int(np.argmax(log_alpha))
    return states


def single_obs_states(model: Any, X: np.ndarray) -> np.ndarray:
    """The served decode: ``argmax_s (log startprob_s + log emission_s(obs_t))`` per bar.

    Equivalent to ``model.predict(X[t:t+1])[0]`` for each bar (Viterbi on a length-1
    sequence) — memoryless, no transition matrix, no temporal context. This is exactly
    what ``agents/regime.py::_run_inference`` computes for each classification.
    """
    framelogprob = _framelogprob(model, X)
    log_startprob = np.log(np.asarray(model.startprob_) + _EPS)
    return np.argmax(log_startprob[None, :] + framelogprob, axis=1).astype("int64")
