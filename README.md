# Delta Exchange India -> Telegram Signal Bot (SOL, 15m)

Sends BUY/SELL alerts to Telegram when your SuperTrend + EMA setup fires on
SOL, using Delta Exchange India's public candle data. **It only sends
alerts — it does not place real orders.**

## Files
- `config.py` — all settings (symbol, EMA/SuperTrend params, Telegram creds, API keys, quantity, polling, DRY_RUN)
- `delta_client.py` — pulls candles from Delta India's public REST API, and places/cancels orders
- `delta_auth.py` — HMAC request signing for the authenticated (order-placing) endpoints
- `indicators.py` — EMA + SuperTrend(3, 1.5) (Wilder ATR smoothing, the standard method)
- `strategy.py` — the entry/SL/target rules and open-trade state
- `bot.py` — the main polling loop
- `find_symbol.py` — one-off helper to find the exact SOL symbol on Delta India
- `backtest.py` — backtests the exact same rules over a year of history, outputs `backtest_trades.csv` and an equity curve chart
- `requirements.txt`

Sends BUY/SELL alerts to Telegram **and can place the real market orders on
Delta Exchange India** (entry + protective stop). Target is still closed by
the script itself, since it's a candle-condition, not a fixed price.

## Setup
1. `pip install -r requirements.txt`
2. Create a Telegram bot via @BotFather, get the token.
3. Get your chat ID (message your bot, then hit
   `https://api.telegram.org/bot<TOKEN>/getUpdates` and read `chat.id`).
4. Fill in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `config.py`.
5. Generate a Delta India API key (Account -> API Management) with
   **trading permission only, no withdrawal permission**. Fill in
   `API_KEY` / `API_SECRET` in `config.py`.
6. Run `python find_symbol.py` to confirm the exact SOL contract symbol
   Delta India uses right now, and set `SYMBOL` in `config.py` accordingly.
7. Leave `DRY_RUN = True` (the default) and run `python bot.py` for at
   least a few signal cycles. You'll get Telegram alerts and console logs
   of exactly what orders *would* be placed, with zero real orders sent.
8. Once you're confident the signals and order sizing look right, set
   `DRY_RUN = False` in `config.py` to go live.

## Live trading — how orders are placed
- **Entry**: a market order for `QUANTITY` (150) contracts, in the
  direction of the signal.
- **Stop loss**: if `PLACE_EXCHANGE_STOP_LOSS = True` (default), a real
  stop-market order is also placed on the exchange at the SL price, so
  you're protected even if this script crashes or loses its connection.
  The script also double-checks SL itself as a backup.
- **Target**: since "0 candle low/high vs EMA47" isn't a fixed price, it
  can't be a native exchange order — the script watches for it and sends
  a reduce-only market order to close the position the moment it's met
  (and only after the 30-minute arming delay).
- Before closing on target, or if the script's own SL check fires, it
  also cancels the now-unneeded stop order on the exchange.
- Each loop, if not in dry run, the script checks your live position size
  — if it's already 0, it assumes the exchange-side stop order filled and
  clears its own trade state accordingly.

**Verify the auth/order field names in `delta_auth.py` and
`delta_client.py` against Delta India's current API docs before relying on
this with real money** — exchanges do change these, and I implemented them
from the standard/documented pattern rather than a live-tested call.

## Backtesting (1 year)
`python backtest.py` pulls ~35,000 15m candles for `SYMBOL` (paginated,
takes a few minutes and prints progress), then replays the exact same
`check_buy_signal` / `check_sell_signal` rules from `strategy.py` — so the
backtest and the live bot can never drift out of sync with each other.

It outputs:
- `backtest_trades.csv` — every trade with entry/exit time, price, exit
  reason (SL vs TARGET), points P&L, and R-multiple
- `backtest_equity_curve.png` — cumulative R-multiple over the trade
  sequence
- console summary: win rate, average R, total R, profit factor, max
  drawdown, and a breakdown by direction and exit reason

**Backtest-specific assumptions** (kept close to the live bot's logic but
adapted since we're replaying history rather than watching a wall clock):
- Entry fills at the -1 candle's close (same price the signal used).
- The 30-minute target-arm delay is measured in candle time (2 completed
  15m candles), not wall-clock time.
- Target exits at that candle's close once armed and triggered; SL exits
  at the exact SL price. If both conditions land on the same candle, SL is
  assumed to win (the conservative assumption).
- Only one trade is open at a time, matching `SINGLE_TRADE_AT_A_TIME`.
- P&L is in raw price points x quantity, and R-multiples — it does **not**
  include Delta's contract multiplier, fees, slippage, or funding costs.
  Multiply by your contract's real point value for actual ₹/$ P&L, and
  treat the win rate as optimistic since real fills will be slightly worse.

I validated the backtest engine's logic against synthetic random-walk data
(runs cleanly, produces sane trade logs) — I don't have live network access
in this environment to pull real Delta India history, so the first real
run against actual SOL data will be on your machine.

## How the rules were interpreted
Candle numbering follows your spec: **-2** = closed candle two back, **-1**
= the most recently closed candle, **0** = the candle currently forming
(live).

**BUY**
- -1 candle bullish (close > open)
- -1 close > SuperTrend(3, 1.5)
- EMA15 > EMA25 > EMA47 (on the -1 candle)
- -1 low > SuperTrend(3, 1.5)
- -2 close < SuperTrend(3, 1.5)
- EMA200 < SuperTrend(3, 1.5) on both -1 and -2
- Entry ≈ -1 candle close, Quantity = 150 contracts
- Stop Loss = -1 candle low
- Target: once 30 minutes have passed since entry, triggers the first time
  the live (0) candle's low < EMA47

**SELL** mirrors this exactly (bearish candle, EMA15<EMA25<EMA47, price
below SuperTrend, EMA200 > SuperTrend, SL = -1 candle high, target = 0
candle high > EMA47).

## Things worth double-checking before you rely on this
- **Symbol**: Delta India's exact symbol string for SOL perpetuals can
  change — always verify with `find_symbol.py`.
- **SuperTrend variant**: I used Wilder-smoothed ATR (the common
  TradingView-style SuperTrend). If the SuperTrend you're used to (e.g. from
  a specific charting platform) uses simple-average ATR instead, the line
  will differ slightly — let me know and I can swap the smoothing method.
- **"0 candle" target check**: since Delta's historical-candle endpoint
  only returns closed candles, the "live" 0-candle here is approximated by
  polling every `POLL_INTERVAL_SECONDS` and reading whatever the latest
  candle bucket currently looks like. For true tick-by-tick accuracy you'd
  want the WebSocket feed instead — happy to add that if you want tighter
  precision.
- Test on Delta's testnet or with small size first, since this hasn't been
  run against live Delta India data yet — only synthetic data.

Not financial advice — this is just an implementation of the rules you gave me.
