"""
Configuration for the Delta Exchange India -> Telegram signal bot.

Fill in the values below before running bot.py.
"""

# ---------------------------------------------------------------------------
# Delta Exchange India API
# ---------------------------------------------------------------------------
# Public market-data endpoints on Delta India do NOT require an API key.
# Base URL for Delta Exchange India (NOT the global delta.exchange domain).
DELTA_BASE_URL = "https://api.india.delta.exchange"

# API key/secret are only needed for placing real orders (not for reading
# candles). Generate these from your Delta India account -> API Management.
# Give the key trading permissions only (no withdrawal permission).
API_KEY = "PUT_YOUR_DELTA_API_KEY_HERE"
API_SECRET = "PUT_YOUR_DELTA_API_SECRET_HERE"

# ---------------------------------------------------------------------------
# SAFETY: leave this as True until you have verified alerts/behaviour look
# correct. While True, no real orders are ever sent - everything is just
# printed/logged and you still get the Telegram alerts.
# ---------------------------------------------------------------------------
DRY_RUN = True

# Order type used for entries. Currently only "market" is implemented in
# bot.py, matching what you asked for (fills immediately, real time).
ENTRY_ORDER_TYPE = "market"

# If True, also places a real protective stop order live on the exchange
# (in addition to the script monitoring SL itself). Recommended: True,
# since it still protects you if this script crashes or loses connectivity.
PLACE_EXCHANGE_STOP_LOSS = True

# The exact symbol as listed on Delta India. Symbols change over time, so
# verify yours by running `python find_symbol.py` (included in this project)
# or by hitting GET {DELTA_BASE_URL}/v2/products and searching for "SOL".
# Common perpetual futures symbol pattern on Delta is like "SOLUSD".
SYMBOL = "SOLUSD"

# Candle resolution. Delta accepts things like '1m','5m','15m','1h', etc.
RESOLUTION = "5m"
TIMEFRAME_MINUTES = 5

# ---------------------------------------------------------------------------
# Indicator settings
# ---------------------------------------------------------------------------
SUPERTREND_ATR_PERIOD = 3
SUPERTREND_MULTIPLIER = 1.5

EMA_FAST = 15
EMA_MID = 25
EMA_SLOW = 47
EMA_TREND = 200
MIN_CANDLE_SIZE = 0.21  # minimum candle size (high-low) to consider a signal valid
ST_C2_SIZE = 0.21 # minimum size of c2 candle (supertrend-low) to consider a signal valid

# ---------------------------------------------------------------------------
# Trade / alert settings
# ---------------------------------------------------------------------------
QUANTITY = 150  # contracts

# Minutes after entry before the target condition is allowed to trigger.
TARGET_ARM_DELAY_MINUTES = 1

# Only track ONE open trade at a time (per the spec). Set False to allow the
# bot to keep tracking new signals even while a trade is open (it will still
# only alert once per new setup).
SINGLE_TRADE_AT_A_TIME = True

# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = "8965994511:AAHa5iiUnqXt-NeAd5xX6iA1AavATEnp2A4"
TELEGRAM_CHAT_ID = "-5425119529"

# ---------------------------------------------------------------------------
# Polling
# ---------------------------------------------------------------------------
# How often (seconds) the bot checks whether a new 15m candle has closed.
POLL_INTERVAL_SECONDS = 20

# How many historical candles to fetch each time (needs to be enough for
# EMA200 + supertrend warm-up).
CANDLE_LOOKBACK = 400
