"""Historical MarketState provider and supporting types (PR-Q.4 / LOCK-015).

Public surface:

    from optionsr.data.marketstate import HistoricalMarketStateProvider
    from optionsr.data.marketstate import (
        HistoricalDataError,
        HistoricalDataMissing,
        HistoricalDataPreIPO,
        HistoricalDataStub,
    )
"""

from optionsr.data.marketstate._errors import (
    HistoricalDataError,
    HistoricalDataMissing,
    HistoricalDataPreIPO,
    HistoricalDataStub,
)
from optionsr.data.marketstate.historical_provider import HistoricalMarketStateProvider

__all__ = [
    "HistoricalDataError",
    "HistoricalDataMissing",
    "HistoricalDataPreIPO",
    "HistoricalDataStub",
    "HistoricalMarketStateProvider",
]
