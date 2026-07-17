"""Free-source mirror set (LOCK-048 amendment 002, Decision A2).

Operator-run ingestion (scripts/ingest/mirror_free_sources.py) mirrors free
public sources — SEC EDGAR 8-K Item 2.02 earnings index, EDGAR security
master, FRED, CBOE volatility indices, FINRA short-sale files, EDGAR
Form 4 + 13F — into the research bucket under the ``mirrors/`` prefix. The
research loop consumes ONLY the bucket / local mirror through the
publication-time rail reader (:mod:`optionsr.ingest.mirrors.rail`, R9');
nothing in this package performs a network fetch.
"""
