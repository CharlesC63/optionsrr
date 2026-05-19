"""PR-G stubs must raise ``NotImplementedError`` citing their landing PR.

Pins the PR-letter in the error message so a future contributor who
imports the wrong stub gets a useful navigation aid.
"""

from __future__ import annotations

import pytest

from optionsr.pipeline.ship_metrics import compute_ship_metrics

# Note: ``backfill_feature`` (PR-H), ``generate_labels`` (PR-I),
# ``build_training_matrix`` (PR-J), and ``walk_forward`` (PR-K) are
# no longer stubs.  Their stub-raises tests were removed when each
# PR landed.  PR-L will follow the same pattern.


def test_compute_ship_metrics_stub_raises():
    with pytest.raises(NotImplementedError, match="PR-L"):
        compute_ship_metrics()
