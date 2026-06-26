"""Massive indices research-lake ingest package (M1.2).

Materialises Massive index daily aggregate flat-files into the consolidated
research lake as flat per-symbol yearly Parquet partitions. The package is
parallel to :mod:`optionsr.ingest.massive_bars` and deliberately leaves the
LOCK-014 legacy :mod:`optionsr.ingest.massive` puller unchanged; source reads may
reuse that puller's namespace mapping.
"""
