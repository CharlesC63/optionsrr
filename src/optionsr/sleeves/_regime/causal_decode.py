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


def forward_filter_states(model: Any, X: np.ndarray) -> np.ndarray:
    """Causal online filtering: argmax of ``P(state_t | obs_0..obs_t)`` per bar.

    Uses the HMM transition matrix but **only past and present** observations — the
    state at bar ``t`` never depends on bars ``> t`` (unlike Viterbi smoothing). This
    is the proper real-time decode an online classifier could serve.
    """
    framelogprob = _framelogprob(model, X)
    log_startprob = np.log(np.asarray(model.startprob_) + _EPS)
    log_transmat = np.log(np.asarray(model.transmat_) + _EPS)
    n_obs, n_states = framelogprob.shape
    states = np.empty(n_obs, dtype="int64")

    log_alpha = log_startprob + framelogprob[0]
    log_alpha -= logsumexp(log_alpha)
    states[0] = int(np.argmax(log_alpha))
    for t in range(1, n_obs):
        # predicted prior for t: logsumexp over previous state of alpha[i] + A[i, j]
        predicted = logsumexp(log_alpha[:, None] + log_transmat, axis=0)
        log_alpha = predicted + framelogprob[t]
        log_alpha -= logsumexp(log_alpha)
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
