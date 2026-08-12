"""
Signal detection logic, implementing the rules exactly as specified:

BUY
  - (-1) candle is bullish (close > open)
  - (-1) close > SuperTrend(3,1.5)
  - EMA15 > EMA25 > EMA47   (checked on the -1 candle)
  - (-1) low > SuperTrend(3,1.5)
  - (-2) close < SuperTrend(3,1.5)
  - EMA200 < SuperTrend(3,1.5) on BOTH -1 and -2
  -> SL = (-1) candle low
  -> Target arms 30 min after entry; once armed, triggers the first time the
     live/current (0) candle's low < EMA47

SELL is the mirror image (bearish candle, EMA15<EMA25<EMA47, price below
SuperTrend, EMA200 > SuperTrend, SL = -1 candle high, target = 0 candle
high > EMA47).

Candle numbering (matches how the spec refers to candles):
  -2  = the closed candle before the most-recently-closed one
  -1  = the most-recently-closed candle
   0  = the candle currently forming (live, may be incomplete)
"""
from dataclasses import dataclass
from typing import Optional
import time

import pandas as pd

import config


@dataclass
class Candle:
    time: int
    open: float
    high: float
    low: float
    close: float
    supertrend: float
    ema_fast: float
    ema_mid: float
    ema_slow: float
    
def _row_to_candle(row) -> Candle:
    return Candle(
        time=int(row["time"]),
        open=row["open"],
        high=row["high"],
        low=row["low"],
        close=row["close"],
        supertrend=row["supertrend"],
        ema_fast=row["ema_fast"],
        ema_mid=row["ema_mid"],
        ema_slow=row["ema_slow"]
      )


def label_candles(df: pd.DataFrame, timeframe_minutes: int):
    """
    Returns (c0, c1, c2, c3, c0_is_forming) where c1 = '-1', c2 = '-2', c3 = '-3'.
    c0 is the latest row and may still be an incomplete/forming candle.
    """
    if len(df) < 4:
        return None, None, None, None, None

    period_seconds = timeframe_minutes * 60
    last_row = df.iloc[-1]
    now = int(time.time())
    c0_is_forming = (now - int(last_row["time"])) < period_seconds

    if c0_is_forming:
        c0 = _row_to_candle(df.iloc[-1])
        c1 = _row_to_candle(df.iloc[-2])
        c2 = _row_to_candle(df.iloc[-3])
        c3 = _row_to_candle(df.iloc[-4])
    else:
        # last candle already closed -> there is no forming "0" candle yet.
        c0 = _row_to_candle(df.iloc[-1])
        c1 = _row_to_candle(df.iloc[-2])
        c2 = _row_to_candle(df.iloc[-3])
        c3 = _row_to_candle(df.iloc[-4])
        c0_is_forming = False

    return c0, c1, c2, c3, c0_is_forming


def check_buy_signal(c1: Candle, c2: Candle, c3: Candle) -> bool:
   
    is_c1_size_ok = (c1.high - c1.low) <= config.MIN_CANDLE_SIZE
    is_c2_size_ok = (c2.high - c2.low) <= config.MIN_CANDLE_SIZE
    is_ema_slow_above_ema_fast = (c1.ema_slow < c1.ema_fast) or (c1.ema_slow < c1.ema_mid)  
    is_all_c2_ema_between_high_and_st = (c2.ema_fast < c2.high) and (c2.ema_mid < c2.high) and (c2.ema_slow < c2.high) and (c2.ema_fast > c2.supertrend) and (c2.ema_mid > c2.supertrend) and (c2.ema_slow > c2.supertrend)
    is_bullish_strategy_1 = is_c1_size_ok and (c2.close > c2.open) and (c1.close > c1.supertrend) and (c2.close > c2.supertrend) and (c2.low > c2.supertrend) and (c3.close < c3.supertrend) and (c1.ema_fast > c1.ema_mid) and (c3.ema_fast < c3.ema_mid) and c3.ema_mid < c3.supertrend and is_ema_slow_above_ema_fast and is_all_c2_ema_between_high_and_st and is_c2_size_ok
    
    is_all_c1_ema_between_high_st = (c1.ema_fast < c1.high) and (c1.ema_mid < c1.high) and (c1.ema_slow < c1.high) and (c1.ema_fast > c1.supertrend) and (c1.ema_mid > c1.supertrend) and (c1.ema_slow > c1.supertrend)
    is_all_c2_ema_between_st_low = (c2.ema_fast > c2.low) and (c2.ema_mid > c2.low) and (c2.ema_fast < c2.supertrend) and (c2.ema_mid < c2.supertrend) 
    is_ema_slow_week = c1.ema_slow < c1.ema_mid and c1.ema_slow < c1.ema_fast and c2.ema_slow < c2.ema_mid and c2.ema_slow < c2.ema_fast and c3.ema_slow < c3.ema_mid and c3.ema_slow < c3.ema_fast
    is_bullish_strategy_2 = c1.close > c1.ema_fast and c1.close > c1.supertrend and c2.close < c2.supertrend and c1.close > c1.open and is_c2_size_ok and is_c1_size_ok and c3.ema_fast < c3.ema_mid and c3.ema_mid < c3.supertrend and c3.close < c3.supertrend and is_all_c1_ema_between_high_st and is_all_c2_ema_between_st_low and is_ema_slow_week
      
    is_c1_size_ok = (c1.high - c1.low) <= config.MIN_CANDLE_SIZE
    is_c2_size_ok = (c2.high - c2.low) <= config.MIN_CANDLE_SIZE
    is_ema15_ema25_between_c2 = c2.ema_fast < c2.high and c2.ema_fast > c2.low and c2.ema_mid < c2.high and c2.ema_mid > c2.low
    is_ema15_ema25_between_c2_st_low = c2.ema_fast > c2.supertrend and c2.ema_fast < c2.low and c2.ema_mid > c2.supertrend and c2.ema_mid < c2.low
    is_ema47_between_c2 = c2.ema_slow < c2.high and c2.ema_slow > c2.low
    is_ema47_below_ema15_ema25 = c2.ema_slow < c2.ema_fast and c2.ema_slow < c2.ema_mid
    is_ema15_ema25_ok = is_ema15_ema25_between_c2 or is_ema15_ema25_between_c2_st_low
    is_ema47_above_st = c2.ema_slow > c2.supertrend
    is_ema47_ok = is_ema47_between_c2 or is_ema47_below_ema15_ema25
    is_c2_st_size_ok = (c2.high - c2.supertrend) <= config.ST_C2_SIZE
    is_bullish_strategy_3 = c2.close > c2.open and c2.high > c2.supertrend and c1.high > c1.supertrend and c1.close > c1.supertrend and c3.close > c3.supertrend and is_c2_size_ok and is_c1_size_ok and is_ema15_ema25_ok and is_ema47_between_c2 and is_ema47_ok and is_c2_st_size_ok and is_ema47_above_st
    
    return (
        is_bullish_strategy_1 or is_bullish_strategy_2 or is_bullish_strategy_3
    )


def check_sell_signal(c1: Candle, c2: Candle, c3: Candle) -> bool:
    is_c1_size_ok = (c1.high - c1.low) <= config.MIN_CANDLE_SIZE
    is_c2_size_ok = (c2.high - c2.low) <= config.MIN_CANDLE_SIZE
    is_ema_slow_below_ema_fast = (c1.ema_slow > c1.ema_fast) or (c1.ema_slow > c1.ema_mid)
    is_all_c2_ema_between_low_and_st = (c2.ema_fast > c2.low) and (c2.ema_mid > c2.low) and (c2.ema_slow > c2.low) and (c2.ema_fast < c2.supertrend) and (c2.ema_mid < c2.supertrend) and (c2.ema_slow < c2.supertrend)
    is_bearish_strategy_1 = is_c1_size_ok and (c2.close < c2.open) and (c1.close < c1.supertrend) and (c2.close < c2.supertrend) and (c2.high < c2.supertrend) and (c3.close > c3.supertrend) and (c1.ema_fast < c1.ema_mid) and (c3.ema_fast > c3.ema_mid) and c3.ema_mid > c3.supertrend and is_ema_slow_below_ema_fast and is_all_c2_ema_between_low_and_st and is_c2_size_ok

    is_all_c1_ema_between_low_st = (c1.ema_fast > c1.low) and (c1.ema_mid > c1.low) and (c1.ema_slow > c1.low) and (c1.ema_fast < c1.supertrend) and (c1.ema_mid < c1.supertrend) and (c1.ema_slow < c1.supertrend)
    is_all_c2_ema_between_st_high = (c2.ema_fast < c2.high) and (c2.ema_mid < c2.high) and (c2.ema_fast > c2.supertrend) and (c2.ema_mid > c2.supertrend)
    is_ema_slow_strong = c1.ema_slow > c1.ema_mid and c1.ema_slow > c1.ema_fast and c2.ema_slow > c2.ema_mid and c2.ema_slow > c2.ema_fast and c3.ema_slow > c3.ema_mid and c3.ema_slow > c3.ema_fast
    is_bearish_strategy_2 = c1.close < c1.ema_fast and c1.close < c1.supertrend and c2.close > c2.supertrend and c1.close < c1.open and is_c2_size_ok and is_c1_size_ok and c3.ema_fast > c3.ema_mid and c3.ema_mid > c3.supertrend and c3.close > c3.supertrend and is_all_c1_ema_between_low_st and is_all_c2_ema_between_st_high and is_ema_slow_strong

    is_c1_size_ok = (c1.high - c1.low) <= config.MIN_CANDLE_SIZE
    is_c2_size_ok = (c2.high - c2.low) <= config.MIN_CANDLE_SIZE
    is_ema15_ema25_between_c2 = c2.ema_fast < c2.high and c2.ema_fast > c2.low and c2.ema_mid < c2.high and c2.ema_mid > c2.low
    is_ema15_ema25_between_c2_st_high = c2.ema_fast < c2.supertrend and c2.ema_fast > c2.high and c2.ema_mid < c2.supertrend and c2.ema_mid > c2.high
    is_ema47_between_c2 = c2.ema_slow < c2.high and c2.ema_slow > c2.low
    is_ema47_above_ema15_ema25 = c2.ema_slow > c2.ema_fast and c2.ema_slow > c2.ema_mid
    is_ema15_ema25_ok = is_ema15_ema25_between_c2 or is_ema15_ema25_between_c2_st_high
    is_ema47_below_st = c2.ema_slow < c2.supertrend
    is_ema47_ok = is_ema47_between_c2 or is_ema47_above_ema15_ema25
    is_c2_st_size_ok = (c2.supertrend - c2.low) <= config.ST_C2_SIZE
    is_bearish_strategy_3 = c2.close < c2.open and c2.low < c2.supertrend and c1.low < c1.supertrend and c1.close < c1.supertrend and c3.close < c3.supertrend and is_c2_size_ok and is_c1_size_ok and is_ema15_ema25_ok and is_ema47_between_c2 and is_ema47_ok and is_c2_st_size_ok and is_ema47_below_st

    return (
        is_bearish_strategy_1 or is_bearish_strategy_2 or is_bearish_strategy_3
    )


@dataclass
class OpenTrade:
    direction: str          # "BUY" or "SELL"
    entry_price: float
    stop_loss: float
    entry_time: int         # epoch seconds
    ema_slow_at_entry: float
    quantity: int = config.QUANTITY
    stop_order_id: Optional[str] = None  # exchange-side SL order id, if placed

    def target_armed(self) -> bool:
        return (time.time() - self.entry_time) >= config.TARGET_ARM_DELAY_MINUTES * 60

    def check_target(self, c0: Candle) -> bool:
        if not self.target_armed():
            return False
        if self.direction == "BUY":
            return c0.low < c0.ema_slow
        else:
            return c0.high > c0.ema_slow

    def check_stop_loss(self, c0: Candle) -> bool:
        if self.direction == "BUY":
            return c0.low <= self.stop_loss
        else:
            return c0.high >= self.stop_loss
