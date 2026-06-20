Repo name:              optionsrr
Repo location:          ~/projects/optionsrr
GitHub repo:            <username>/optionsrr (private)
Python:                 3.12
Package manager:        uv
Linter/formatter:       ruff
Test runner:            pytest
Type checker:           mypy --strict on src/optionsr/contracts.py only
LLM for Quants leads:           Claude Opus
LLM for sleeve quants:          Claude Opus
LLM for indicator Researcher:   Claude Opus
LLM for Skeptic:                Claude Opus
LLM for Board:                  Claude Opus
LLM for Devs leads:             Claude Sonnet
LLM for coordinator:            Sonnet (default main thread)
Data stack:
  - ORATS Advanced Live Intraday (options chains, IV surface, Greeks)
  - Unusual Whales (flow, GEX, dark pool, insider, congress, net premium)
  - IBKR Market Data via ib_async (live underlying ticks/quotes)