#!/usr/bin/env python3
"""Thin CLI wrapper around :mod:`optionsr.agents.swarm.spawn`.

Run with the repo on the path, e.g.::

    uv run python scripts/swarm/spawn.py --work-order <id> --dry-run
"""

from __future__ import annotations

import sys

from optionsr.agents.swarm.spawn import main

if __name__ == "__main__":
    sys.exit(main())
