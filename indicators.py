"""
EMA and SuperTrend indicator calculations.

SuperTrend uses Wilder's smoothing for ATR, which is the standard/most
common way SuperTrend is implemented (e.g. TradingView's built-in script).
"""
import numpy as np
import pandas as pd


def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def _wilder_atr(df: pd.DataFrame, period: int) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)

    tr = pd.concat(
        [
            (high - low),
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    # Wilder's smoothing == RMA, equivalent to ewm with alpha = 1/period
    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    return atr


def supertrend(df: pd.DataFrame, atr_period: int, multiplier: float) -> pd.DataFrame:
    """
    Adds 'supertrend' (the line value) and 'supertrend_dir' (1 = uptrend,
    -1 = downtrend) columns to a copy of df and returns it.
    """
    df = df.copy()
    atr = _wilder_atr(df, atr_period)
    hl2 = (df["high"] + df["low"]) / 2

    basic_upper = hl2 + multiplier * atr
    basic_lower = hl2 - multiplier * atr

    final_upper = basic_upper.copy()
    final_lower = basic_lower.copy()

    idx = df.index

    for i in range(1, len(df)):
        curr_label = idx[i]
        prev_label = idx[i - 1]
        prev_close = df.loc[prev_label, "close"]

        if basic_upper.loc[curr_label] < final_upper.loc[prev_label] or prev_close > final_upper.loc[prev_label]:
            final_upper.loc[curr_label] = basic_upper.loc[curr_label]
        else:
            final_upper.loc[curr_label] = final_upper.loc[prev_label]

        if basic_lower.loc[curr_label] > final_lower.loc[prev_label] or prev_close < final_lower.loc[prev_label]:
            final_lower.loc[curr_label] = basic_lower.loc[curr_label]
        else:
            final_lower.loc[curr_label] = final_lower.loc[prev_label]

    st = pd.Series(index=df.index, dtype=float)
    direction = pd.Series(index=df.index, dtype=int)

    st.loc[idx[0]] = final_upper.loc[idx[0]]
    direction.loc[idx[0]] = -1

    for i in range(1, len(df)):
        curr_label = idx[i]
        prev_label = idx[i - 1]
        close = df.loc[curr_label, "close"]

        if st.loc[prev_label] == final_upper.loc[prev_label]:
            if close <= final_upper.loc[curr_label]:
                st.loc[curr_label] = final_upper.loc[curr_label]
                direction.loc[curr_label] = -1
            else:
                st.loc[curr_label] = final_lower.loc[curr_label]
                direction.loc[curr_label] = 1
        else:
            if close >= final_lower.loc[curr_label]:
                st.loc[curr_label] = final_lower.loc[curr_label]
                direction.loc[curr_label] = 1
            else:
                st.loc[curr_label] = final_upper.loc[curr_label]
                direction.loc[curr_label] = -1

    df.loc[:, "supertrend"] = st
    df.loc[:, "supertrend_dir"] = direction
    return df


def add_all_indicators(df: pd.DataFrame, cfg) -> pd.DataFrame:
    df = supertrend(df, cfg.SUPERTREND_ATR_PERIOD, cfg.SUPERTREND_MULTIPLIER)
    df.loc[:, "ema_fast"] = ema(df["close"], cfg.EMA_FAST)
    df.loc[:, "ema_mid"] = ema(df["close"], cfg.EMA_MID)
    df.loc[:, "ema_slow"] = ema(df["close"], cfg.EMA_SLOW)
    return df