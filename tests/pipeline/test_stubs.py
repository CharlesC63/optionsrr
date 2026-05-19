"""PR-G stubs must raise ``NotImplementedError`` citing their landing PR.

Pins the PR-letter in the error message so a future contributor who
imports the wrong stub gets a useful navigation aid.
"""

from __future__ import annotations


# Note: every pipeline stub from PR-G has been replaced by a real
# implementation (PR-H..PR-L).  The corresponding stub-raises tests
# were removed in each PR.  This file remains as the destination for
# any future stub modules.
