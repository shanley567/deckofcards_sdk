# sdk/exceptions.py
from __future__ import annotations
from typing import Any


class DeckSDKError(Exception):
    """Base class for every error raised by the SDK."""


class ApiError(DeckSDKError):
    """The API returned an HTTP error or `success: false`."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class NetworkError(DeckSDKError):
    """No usable response after retries (connection failure or timeout)."""


class InvalidInputError(DeckSDKError):
    """Arguments failed local validation. No request is sent."""
