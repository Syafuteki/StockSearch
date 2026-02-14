import datetime as dt
import logging
import os
from typing import Any

import requests

logger = logging.getLogger(__name__)


class JQuantsClient:
    def __init__(self, base_url: str = "https://api.jquants.com/v2", api_key: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.getenv("JQUANTS_API_KEY")
        if not self.api_key:
            raise ValueError("JQUANTS_API_KEY is required")

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        resp = requests.get(
            url,
            params=params or {},
            headers={"x-api-key": self.api_key},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def fetch_listed_info(self) -> list[dict[str, Any]]:
        data = self._get("/listed/info")
        return data.get("info", data.get("listed_info", []))

    def fetch_daily_quotes(self, code: str, from_date: dt.date, to_date: dt.date) -> list[dict[str, Any]]:
        cursor = None
        rows: list[dict[str, Any]] = []
        while True:
            params: dict[str, Any] = {
                "code": code,
                "from": from_date.strftime("%Y-%m-%d"),
                "to": to_date.strftime("%Y-%m-%d"),
            }
            if cursor:
                params["pagination_key"] = cursor
            data = self._get("/prices/daily_quotes", params=params)
            chunk = data.get("daily_quotes", data.get("quotes", []))
            rows.extend(chunk)
            cursor = data.get("pagination_key")
            if not cursor:
                break
        return rows
