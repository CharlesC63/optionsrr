"""Hermetic tests for the causal HMM decoders used by the regime validation audit."""

from __future__ import annotations

import numpy as np
import pytest
from hmmlearn.hmm import GaussianHMM

from optionsr.sleeves._regime.causal_decode import (
    forward_filter_states,
    single_obs_states,
)


def _fitted_hmm(seed: int = 0, n_states: int = 3, n_obs: int = 300, dim: int = 4):
    rng = np.random.RandomState(seed)
    # Three well-separated Gaussian blobs concatenated so the HMM has real structure.
    blocks = [rng.randn(n_obs // 3, dim) + shift for shift in (-4.0, 0.0, 4.0)]
    x = np.vstack(blocks)
    model = GaussianHMM(n_components=n_states, covariance_type="full", random_state=seed, n_iter=20)
    model.fit(x)
    return model, x


class TestSingleObs:
    def test_matches_per_bar_predict(self) -> None:
        # single_obs_states must equal what the server computes: predict(x[t:t+1]).
        model, x = _fitted_hmm()
        xt = x[:40]
        got = single_obs_states(model, xt)
        server = np.array([int(model.predict(xt[i : i + 1])[0]) for i in range(len(xt))])
        np.testing.assert_array_equal(got, server)

    def test_is_memoryless(self) -> None:
        # Each bar decoded independently -> permuting later bars cannot change earlier.
        model, x = _fitted_hmm()
        full = single_obs_states(model, x[:50])
        prefix = single_obs_states(model, x[:20])
        np.testing.assert_array_equal(full[:20], prefix)


class TestForwardFilterCausality:
    def test_prefix_stable_is_causal(self) -> None:
        # The defining causal property: filtering at bar t uses only obs[0..t], so the
        # decoded prefix is invariant to appending future bars.
        model, x = _fitted_hmm()
        full = forward_filter_states(model, x[:80])
        for k in (5, 20, 50):
            prefix = forward_filter_states(model, x[:k])
            np.testing.assert_array_equal(full[:k], prefix)

    def test_viterbi_is_not_causal(self) -> None:
        # Contrast: full-sequence Viterbi (the validated decode) is NOT prefix-stable.
        # A sticky 2-state HMM with an ambiguous first bar followed by a run that
        # clearly belongs to the other state: smoothing reassigns the first bar using
        # the future run — exactly the look-ahead the audit is about.
        model = GaussianHMM(n_components=2, covariance_type="full")
        model.startprob_ = np.array([0.5, 0.5])
        model.transmat_ = np.array([[0.97, 0.03], [0.03, 0.97]])
        model.means_ = np.array([[-1.0], [1.0]])
        model.covars_ = np.array([[[0.25]], [[0.25]]])
        seq = np.array([[0.0]] + [[1.0]] * 12)  # ambiguous bar 0, then a state-1 run

        full_viterbi = model.predict(seq)
        prefix_viterbi = model.predict(seq[:1])
        # The first bar's Viterbi state flips once the future run is visible...
        assert full_viterbi[0] != prefix_viterbi[0]
        # ...while the causal filter does NOT flip it (prefix-stable).
        assert forward_filter_states(model, seq)[0] == forward_filter_states(model, seq[:1])[0]

    def test_first_bar_matches_single_obs(self) -> None:
        # At t=0 the filter has only startprob+emission -> identical to the single-obs.
        model, x = _fitted_hmm()
        ff = forward_filter_states(model, x[:30])
        so = single_obs_states(model, x[:30])
        assert ff[0] == so[0]

    def test_uses_transitions_so_differs_from_single_obs(self) -> None:
        # The filter's temporal smoothing makes it differ from the memoryless decode on
        # at least some bars (otherwise the transition matrix would be doing nothing).
        model, x = _fitted_hmm()
        ff = forward_filter_states(model, x[:200])
        so = single_obs_states(model, x[:200])
        assert (ff != so).any()


@pytest.mark.parametrize("decoder", [forward_filter_states, single_obs_states])
def test_output_shape_and_range(decoder) -> None:
    model, x = _fitted_hmm()
    states = decoder(model, x[:60])
    assert states.shape == (60,)
    assert states.min() >= 0 and states.max() < model.n_components
