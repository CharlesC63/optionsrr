#!/usr/bin/env python3
"""Thin CLI wrapper around :mod:`optionsr.agents.swarm.dispatch`.

    uv run python scripts/swarm/dispatch.py --once --dry-run
"""

from __future__ import annotations

import sys

from optionsr.agents.swarm.dispatch import main

if __name__ == "__main__":
    sys.exit(main())
