# sdk/models.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Any


def to_int(value: Any) -> int:
    """The API returns counts as either strings or numbers."""
    return int(str(value).strip())


@dataclass(frozen=True)
class Card:
    code: str   # e.g. "0S" (ten of spades)
    value: str  # e.g. "10", "KING"
    suit: str   # e.g. "SPADES"

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> "Card":
        return cls(code=str(data["code"]), value=str(data["value"]), suit=str(data["suit"]))


@dataclass(frozen=True)
class OperationResult:
    success: bool
    deck_id: str
    cards: tuple[Card, ...]
    remaining: int               # cards left in the draw pile
    pile: str | None = None
    pile_remaining: int | None = None


@dataclass(frozen=True)
class PileListing:
    name: str
    cards: tuple[Card, ...]      # in the order the API returns them (bottom to top)
    remaining: int
