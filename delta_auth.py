"""
Request signing for Delta Exchange India's authenticated (trading) endpoints.

Delta's auth scheme (verify against current docs before going live):
  signature_payload = method + timestamp + request_path + query_string + body
  signature = HMAC_SHA256(api_secret, signature_payload)  -> hex digest

Headers sent: api-key, timestamp, signature.

IMPORTANT: Field names / exact signing format can change between exchange
API versions. Before running with DRY_RUN = False, place one tiny test
order and confirm the response looks correct, ideally on a testnet /
demo account if Delta India offers one for your account tier.
"""
import hashlib
import hmac
import time
import json
import requests

import config


class DeltaAuthClient:
    def __init__(self):
        self.base_url = config.DELTA_BASE_URL.rstrip("/")
        self.api_key = config.API_KEY
        self.api_secret = config.API_SECRET
        self.session = requests.Session()

    def _sign(self, method: str, path: str, query_string: str, body: str, timestamp: str) -> str:
        payload = method + timestamp + path + query_string + body
        return hmac.new(
            self.api_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def request(self, method: str, path: str, params: dict = None, body: dict = None):
        params = params or {}
        query_string = ""
        if params:
            query_string = "?" + "&".join(f"{k}={v}" for k, v in params.items())

        body_str = json.dumps(body) if body else ""
        timestamp = str(int(time.time()))

        signature = self._sign(method, path, query_string, body_str, timestamp)

        headers = {
            "api-key": self.api_key,
            "timestamp": timestamp,
            "signature": signature,
            "Content-Type": "application/json",
        }

        url = self.base_url + path
        resp = self.session.request(
            method, url, params=params, data=body_str if body else None,
            headers=headers, timeout=15,
        )
        try:
            data = resp.json()
        except ValueError:
            resp.raise_for_status()
            raise
        if not resp.ok:
            raise RuntimeError(f"Delta API error {resp.status_code}: {data}")
        return data
