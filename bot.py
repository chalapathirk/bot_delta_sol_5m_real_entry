"""
Main entry point.

Run:  python bot.py

Loop:
  1. Fetch recent candles from Delta Exchange India.
  2. Compute SuperTrend + EMAs.
  3. If no open trade (or SINGLE_TRADE_AT_A_TIME is False), check for a new
     BUY / SELL setup on the most-recently-closed candle.
  4. If a trade is open, check SL and (once armed, 30 min after entry)
     target on the live/current candle.
  5. Send Telegram alerts for entries, SL hits, and target hits.
"""
import os
import threading
import time
import traceback
from datetime import datetime, timezone
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Flask
from waitress import serve

import config
from delta_client import DeltaClient
from indicators import add_all_indicators
from strategy_15m import label_candles, check_buy_signal, check_sell_signal, OpenTrade
from telegram_notifier import send_message

# ---- health-check server (required for Render Web Service port detection) ----
_health_app = Flask(__name__)


@_health_app.route("/")
@_health_app.route("/health")
def health():
    return "ok", 200


def start_health_server():
    """Starts a minimal production WSGI server (waitress) in a daemon thread
    so Render sees an open port immediately, independent of the trading
    loop's state. Using waitress instead of Flask's app.run() avoids the
    'development server' warning and is safe for production use."""
    port = int(os.environ.get("PORT", 10000))

    def _run():
        serve(_health_app, host="0.0.0.0", port=port)

    threading.Thread(target=_run, daemon=True).start()
    print(f"Health check server listening on port {port}")


# 2. Convert to Indian Standard Time (IST)
def get_ist_time(candletime: int) -> str:
    dt_utc = datetime.fromtimestamp(candletime, tz=timezone.utc)
    return dt_utc.astimezone(ZoneInfo("Asia/Kolkata")).timestamp()

def fmt_time(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def entry_message(direction: str, candle_time: int, entry_price: float, sl: float) -> str:
    return (
        f"🚀 <b>Bulliish Breakout Signal</b>\n"
        f"<b>{direction} SIGNAL — SOL/USD (Delta India)</b>\n"
        f"Timeframe: {config.RESOLUTION}\n"
        f"Signal candle close time: {fmt_time(get_ist_time(candle_time))}\n"
        f"Entry (approx, at -1 candle high): {entry_price}\n"
        f"Stop Loss: {sl}\n"
        f"Quantity: {config.QUANTITY} contracts\n"
        f"Target: watching for 0-candle "
        f"{'low < EMA47' if direction == 'BUY' else 'high > EMA47'} "
        f"(armed {config.TARGET_ARM_DELAY_MINUTES} min after entry)"
    )


def sl_message(direction: str, sl: float, candle_time: int) -> str:
    return (
        f"🚀 <b>Bulliish Breakout Signal</b>\n"
        f"<b>STOP LOSS HIT — {direction} SOL/USD</b>\n"
        f"SL level: {sl}\n"
        f"Candle time: {fmt_time(get_ist_time(candle_time))}"
    )


def target_message(direction: str, candle_time: int) -> str:
    return (
        f"🚀 <b>Bulliish Breakout Signal</b>\n"
        f"<b>TARGET HIT — {direction} SOL/USD</b>\n"
        f"Candle time: {fmt_time(get_ist_time(candle_time))}"
    )


def main():
    start_health_server()  # bind $PORT immediately so Render's health check passes

    client = DeltaClient()
    open_trade = None
    last_signal_candle_time = None  # avoid re-alerting on the same closed candle

    mode = "DRY RUN (no real orders)" if config.DRY_RUN else "LIVE — placing real orders"
    print(f"Starting Delta India -> Telegram signal bot... [{mode}]")
    send_message(f"Delta India signal bot started. Mode: <b>{mode}</b>")

    while True:
        try:
            df = client.get_candles(config.SYMBOL, config.RESOLUTION, config.CANDLE_LOOKBACK)
            if len(df) < max(config.EMA_TREND, 50) + 5:
                print("Not enough candle history yet, waiting...")
                time.sleep(config.POLL_INTERVAL_SECONDS)
                continue

            df = add_all_indicators(df, config)
            c0, c1, c2, c3,c0_is_forming = label_candles(df, config.TIMEFRAME_MINUTES)
            if c0 is None:
                time.sleep(config.POLL_INTERVAL_SECONDS)
                continue

            # ---- manage an existing open trade first ----
            if open_trade is not None:
                exchange_closed = False
                if not config.DRY_RUN:
                    pos = client.get_position(config.SYMBOL)
                    if pos is None or float(pos.get("size", 0)) == 0:
                        exchange_closed = True

                if exchange_closed:
                    send_message(
                        f"Position for {open_trade.direction} trade appears closed on the "
                        f"exchange (likely the stop order filled)."
                    )
                    print("Exchange-side close detected (stop order likely filled).")
                    open_trade = None

                elif open_trade.check_stop_loss(c0):
                    close_side = "sell" if open_trade.direction == "BUY" else "buy"
                    client.place_market_order(config.SYMBOL, close_side, open_trade.quantity, reduce_only=True)
                    if open_trade.stop_order_id:
                        client.cancel_order(config.SYMBOL, open_trade.stop_order_id)
                    send_message(sl_message(open_trade.direction, open_trade.stop_loss, c0.time))
                    print(f"SL hit for {open_trade.direction} trade. Closed position.")
                    open_trade = None

                elif open_trade.check_target(c0):
                    close_side = "sell" if open_trade.direction == "BUY" else "buy"
                    client.place_market_order(config.SYMBOL, close_side, open_trade.quantity, reduce_only=True)
                    if open_trade.stop_order_id:
                        client.cancel_order(config.SYMBOL, open_trade.stop_order_id)
                    send_message(target_message(open_trade.direction, c0.time))
                    print(f"Target hit for {open_trade.direction} trade. Closed position.")
                    open_trade = None

            # ---- look for a new entry on the most-recently-closed candle ----
            can_look_for_entry = (open_trade is None) or (not config.SINGLE_TRADE_AT_A_TIME)
            if can_look_for_entry and c1.time != last_signal_candle_time:
                signal = None
                if check_buy_signal(c1, c2, c3):
                    signal = "BUY"
                    entry_side, close_side = "buy", "sell"
                    sl = c1.low
                elif check_sell_signal(c1, c2, c3):
                    signal = "SELL"
                    entry_side, close_side = "sell", "buy"
                    sl = c1.high

                if signal:
                    if signal == "BUY":
                        entry_price = c1.high
                    elif signal == "SELL":
                        entry_price = c1.low
                    order_result = client.place_market_order(config.SYMBOL, entry_side, config.QUANTITY)
                    print(f"Entry order result: {order_result}")

                    stop_order_id = None
                    if config.PLACE_EXCHANGE_STOP_LOSS:
                        stop_result = client.place_stop_market_order(
                            config.SYMBOL, close_side, config.QUANTITY, stop_price=sl
                        )
                        print(f"Stop order result: {stop_result}")
                        stop_order_id = stop_result.get("result", {}).get("id") if not config.DRY_RUN else None

                    open_trade = OpenTrade(
                        direction=signal,
                        entry_price=entry_price,
                        stop_loss=sl,
                        entry_time=int(time.time()),
                        ema_slow_at_entry=c1.ema_slow,
                        stop_order_id=stop_order_id,
                    )
                    send_message(entry_message(signal, c1.time, entry_price, sl))
                    print(f"{signal} signal at {fmt_time(c1.time)}")
                    last_signal_candle_time = c1.time

        except Exception as e:
            print("Error in main loop:", e)
            traceback.print_exc()

        time.sleep(config.POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()