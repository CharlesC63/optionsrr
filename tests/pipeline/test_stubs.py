"""PR-G stubs must raise ``NotImplementedError`` citing their landing PR.

Pins the PR-letter in the error message so a future contributor who
imports the wrong stub gets a useful navigation aid.
"""

from __future__ import annotations

import pytest

from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.pipeline.stitch import build_training_matrix
from optionsr.pipeline.walk_forward import walk_forward

# Note: ``backfill_feature`` (PR-H) and ``generate_labels`` (PR-I) are
# no longer stubs. Their stub-raises tests were removed when each PR
# landed. PR-J/PR-K/PR-L will follow the same pattern.


def test_build_training_matrix_stub_raises():
    with pytest.raises(NotImplementedError, match="PR-J"):
        build_training_matrix()


def test_walk_forward_stub_raises():
    with pytest.raises(NotImplementedError, match="PR-K"):
        walk_forward()


def test_compute_ship_metrics_stub_raises():
    with pytest.raises(NotImplementedError, match="PR-L"):
        compute_ship_metrics()
