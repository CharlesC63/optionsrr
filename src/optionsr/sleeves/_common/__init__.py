"""Shared, structure-agnostic option-sim primitives for Sleeve-A sims (PR-SIM-01).

This package holds the cost model, ORATS chain expiry/strike selection, quote
validation, and the per-event panel runner that every Sleeve-A directional /
vertical PnL simulator reuses, so the seven wired structures share ONE column
contract and ONE skip convention.
"""
