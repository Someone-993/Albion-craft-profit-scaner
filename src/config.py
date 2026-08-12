from __future__ import annotations

REGIONS = {
    "Europe": "https://europe.albion-online-data.com",
    "Americas": "https://west.albion-online-data.com",
    "Asia": "https://east.albion-online-data.com",
}

CITIES = [
    "Bridgewatch",
    "Fort Sterling",
    "Lymhurst",
    "Martlock",
    "Thetford",
    "Caerleon",
]

# Default crafting return rate in royal cities without focus.
DEFAULT_RRR = 15.0

# Marketplace fees
SETUP_FEE = 0.025
TAX_PREMIUM = 0.04
TAX_FREE = 0.08

# Buy materials via buy orders
BUY_ORDER_FEE = 0.025

# API batching — keep requests small and slow to avoid HTTP 429.
PRICE_BATCH_SIZE = 40
HISTORY_BATCH_SIZE = 40
HISTORY_DAYS = 7
REQUEST_DELAY_SEC = 2.0
MAX_API_RETRIES = 10
RATE_LIMIT_BASE_WAIT_SEC = 8.0
