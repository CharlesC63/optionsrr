"""Report-only research screens (B2 family).

This package deliberately lives OUTSIDE ``optionsr.agents.research`` so that no
research-loop import path can reach it: nothing in here is loop code, nothing
in here charges trials, and nothing in here imports the gate machinery. The
modules are one-way consumers of the sims and the local lake mirrors; they
produce reports for the operator, never verdicts.
"""
