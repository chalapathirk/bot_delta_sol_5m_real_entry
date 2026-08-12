"""
Minimal REST client for Delta Exchange India public market-data endpoints.
No API key needed for candles / products (public data).
"""
import time
import requests
import pandas as pd

import config
from delta_auth import DeltaAuthClient


class DeltaClient:
    def __init__(self, base_url: str = config.DELTA_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self._auth = None  # lazily created, only needed for order placement
        self._product_id_cache = {}

    @property
    def auth(self) -> DeltaAuthClient:
        if self._auth is None:
            self._auth = DeltaAuthClient()
        return self._auth

    def _get_with_retry(self, url: str, params: dict = None, timeout: int = 15,
                         retries: int = 3, backoff_seconds: float = 5):
        """
        GET with retry + exponential backoff, for transient network issues
        (DNS resolution failures, connection resets, timeouts, etc.).
        Raises the last exception if all retries are exhausted.
        """
        headers = {"Connection": "close"}  # avoid reusing a stale keep-alive connection
        last_exc = None
        for attempt in range(1, retries + 1):
            try:
                resp = self.session.get(url, params=params, headers=headers, timeout=timeout)
                resp.raise_for_status()
                return resp
            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout) as e:
                last_exc = e
                if attempt < retries:
                    wait = backoff_seconds * attempt  # 5s, 10s, 15s...
                    print(f"[network] GET {url} failed (attempt {attempt}/{retries}): {e}. "
                          f"Retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    print(f"[network] GET {url} failed after {retries} attempts: {e}")
        raise last_exc

    def get_products(self):
        """Return the raw product list - useful for finding the exact symbol."""
        url = f"{self.base_url}/v2/products"
        resp = self._get_with_retry(url)
        return resp.json().get("result", [])

    def find_symbols_containing(self, text: str):
        """Helper: list symbols whose name contains `text` (case-insensitive)."""
        text = text.upper()
        products = self.get_products()
        return [p["symbol"] for p in products if text in p.get("symbol", "").upper()]

    def get_product_id(self, symbol: str) -> int:
        """Resolve a symbol to Delta's numeric product_id, required for orders."""
        if symbol in self._product_id_cache:
            return self._product_id_cache[symbol]
        for p in self.get_products():
            if p.get("symbol") == symbol:
                self._product_id_cache[symbol] = p["id"]
                return p["id"]
        raise ValueError(f"Symbol '{symbol}' not found on Delta India. Run find_symbol.py.")

    # ------------------------------------------------------------------
    # Trading (authenticated) - real money if config.DRY_RUN is False
    # ------------------------------------------------------------------
    def place_market_order(self, symbol: str, side: str, size: int, reduce_only: bool = False):
        """side: 'buy' or 'sell'. size: number of contracts."""
        if config.DRY_RUN:
            print(f"[DRY_RUN] Would place MARKET {side.upper()} order, size={size}, "
                  f"symbol={symbol}, reduce_only={reduce_only}")
            return {"dry_run": True, "side": side, "size": size, "reduce_only": reduce_only}

        product_id = self.get_product_id(symbol)
        body = {
            "product_id": product_id,
            "size": size,
            "side": side,
            "order_type": "market_order",
            "time_in_force": "ioc",
            "reduce_only": reduce_only,
        }
        return self.auth.request("POST", "/v2/orders", body=body)

    def place_stop_market_order(self, symbol: str, side: str, size: int, stop_price: float,
                                 reduce_only: bool = True):
        """
        Places a protective stop order that lives on the exchange (fires even
        if this script goes offline). side should be the CLOSING side
        (i.e. 'sell' to protect a long, 'buy' to protect a short).

        NOTE: verify 'stop_order' / trigger field names against current Delta
        India docs before relying on this in production - exchanges change
        these fairly often.
        """
        if config.DRY_RUN:
            print(f"[DRY_RUN] Would place STOP {side.upper()} order, size={size}, "
                  f"stop_price={stop_price}, symbol={symbol}")
            return {"dry_run": True, "side": side, "size": size, "stop_price": stop_price}

        product_id = self.get_product_id(symbol)
        body = {
            "product_id": product_id,
            "size": size,
            "side": side,
            "order_type": "market_order",
            "stop_order_type": "stop_loss_order",
            "stop_price": str(stop_price),
            "stop_trigger_method": "last_traded_price",
            "reduce_only": reduce_only,
        }
        return self.auth.request("POST", "/v2/orders", body=body)

    def cancel_order(self, symbol: str, order_id):
        if config.DRY_RUN:
            print(f"[DRY_RUN] Would cancel order {order_id}")
            return {"dry_run": True, "order_id": order_id}
        product_id = self.get_product_id(symbol)
        body = {"id": order_id, "product_id": product_id}
        return self.auth.request("DELETE", "/v2/orders", body=body)

    def get_open_orders(self, symbol: str = None):
        if config.DRY_RUN:
            return []
        params = {}
        if symbol:
            params["product_id"] = self.get_product_id(symbol)
        result = self.auth.request("GET", "/v2/orders", params=params)
        return result.get("result", [])

    def get_position(self, symbol: str):
        if config.DRY_RUN:
            return None
        product_id = self.get_product_id(symbol)
        result = self.auth.request("GET", "/v2/positions", params={"product_id": product_id})
        return result.get("result")

    def get_candles(self, symbol: str, resolution: str, lookback: int) -> pd.DataFrame:
        """
        Fetch the most recent `lookback` candles for `symbol` at `resolution`.
        Returns a DataFrame sorted oldest -> newest with columns:
        time, open, high, low, close, volume
        """
        period_seconds = self._resolution_to_seconds(resolution)
        end = int(time.time())
        start = end - period_seconds * (lookback + 5)
        return self.get_candles_between(symbol, resolution, start, end)

    @staticmethod
    def _resolution_to_seconds(resolution: str) -> int:
        unit = resolution[-1]
        value = int(resolution[:-1])
        seconds_per_unit = {"m": 60, "h": 3600, "d": 86400}.get(unit)
        if seconds_per_unit is None:
            raise ValueError(f"Unsupported resolution: {resolution}")
        return value * seconds_per_unit

    def get_candles_between(self, symbol: str, resolution: str, start: int, end: int) -> pd.DataFrame:
        """Single-shot fetch for a start/end window (subject to Delta's per-request candle cap)."""
        url = f"{self.base_url}/v2/history/candles"
        params = {"resolution": resolution, "symbol": symbol, "start": start, "end": end}
        resp = self._get_with_retry(url, params=params)
        data = resp.json().get("result", [])
        if not data:
            return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume"])

        df = pd.DataFrame(data)
        df = df[["time", "open", "high", "low", "close", "volume"]].astype(float)
        df["time"] = df["time"].astype(int)
        df = df.sort_values("time").reset_index(drop=True)
        return df

    def get_candles_range_paginated(self, symbol: str, resolution: str, start: int, end: int,
                                     max_candles_per_request: int = 2000,
                                     sleep_between_requests: float = 0.25) -> pd.DataFrame:
        """
        Fetches candles across a wide date range by paging through in chunks,
        since exchanges cap how many candles a single request can return.
        Used by backtest.py to pull a full year of 15m candles.
        """
        period_seconds = self._resolution_to_seconds(resolution)
        chunk_seconds = period_seconds * max_candles_per_request

        frames = []
        cursor = start
        while cursor < end:
            chunk_end = min(cursor + chunk_seconds, end)
            print(f"  fetching {symbol} {resolution} candles "
                  f"{time.strftime('%Y-%m-%d', time.gmtime(cursor))} -> "
                  f"{time.strftime('%Y-%m-%d', time.gmtime(chunk_end))} ...")
            df_chunk = self.get_candles_between(symbol, resolution, cursor, chunk_end)
            if not df_chunk.empty:
                frames.append(df_chunk)
            cursor = chunk_end
            time.sleep(sleep_between_requests)

        if not frames:
            return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume"])

        full = pd.concat(frames, ignore_index=True)
        full = full.drop_duplicates(subset="time").sort_values("time").reset_index(drop=True)
        return full