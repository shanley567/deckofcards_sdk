# sdk/transport.py
from __future__ import annotations
import time
from typing import Any, Callable

import requests

from .exceptions import ApiError, NetworkError

BASE_URL = "https://deckofcardsapi.com/api/deck"
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


class HttpClient:
    def __init__(
        self,
        session: Any = None,
        base_url: str = BASE_URL,
        timeout: float = 10.0,
        max_retries: int = 3,
        backoff: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._session = session or requests.Session()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_retries = max_retries
        self._backoff = backoff
        self._sleep = sleep

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self._base_url}/{path.lstrip('/')}"
        attempt = 0
        while True:
            try:
                response = self._session.get(url, params=params, timeout=self._timeout)
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt >= self._max_retries:
                    raise NetworkError(f"Request failed after {attempt + 1} attempts: {exc}") from exc
            else:
                if response.status_code not in RETRYABLE_STATUS:
                    return self._parse(response)
                if attempt >= self._max_retries:
                    raise ApiError(
                        f"HTTP {response.status_code} after {attempt + 1} attempts",
                        status_code=response.status_code,
                    )
            self._sleep(self._backoff * (2 ** attempt))
            attempt += 1

    @staticmethod
    def _parse(response: Any) -> dict[str, Any]:
        try:
            payload = response.json()
        except ValueError as exc:
            raise ApiError("Response was not JSON", status_code=response.status_code) from exc
        if response.status_code >= 400 or payload.get("success") is False:
            raise ApiError(
                str(payload.get("error", "Request failed")),
                status_code=response.status_code,
                payload=payload,
            )
        return payload
