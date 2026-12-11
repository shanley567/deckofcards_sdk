# sdk/client.py
from __future__ import annotations
import re
from typing import Sequence

from .exceptions import ApiError, InvalidInputError
from .models import Card, OperationResult, PileListing, to_int
from .transport import HttpClient

DECK_ID_RE = re.compile(r"^[a-z0-9]{12}$")
CARD_CODE_RE = re.compile(r"^[0-9AJQK][SHDC]$")
PILE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _check_deck_id(deck_id: str) -> None:
    if not isinstance(deck_id, str) or not DECK_ID_RE.match(deck_id):
        raise InvalidInputError(f"Invalid deck id: {deck_id!r}")


def _check_count(count: int) -> None:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise InvalidInputError(f"count must be a positive integer, got {count!r}")


def _check_pile(pile: str) -> None:
    if not isinstance(pile, str) or not PILE_NAME_RE.match(pile):
        raise InvalidInputError(f"Invalid pile name: {pile!r}")


def _cards(items: list[dict]) -> tuple[Card, ...]:
    return tuple(Card.from_api(item) for item in items)


class DeckClient:
    def __init__(self, http: HttpClient | None = None) -> None:
        self._http = http or HttpClient()

    def create_deck(self, *, shuffle: bool = True, deck_count: int = 1) -> str:
        _check_count(deck_count)
        path = "new/shuffle/" if shuffle else "new/"
        payload = self._http.get(path, params={"deck_count": deck_count})
        return str(payload["deck_id"])

    def draw_cards(self, deck_id: str, count: int = 1) -> OperationResult:
        _check_deck_id(deck_id)
        _check_count(count)
        payload = self._http.get(f"{deck_id}/draw/", params={"count": count})
        return OperationResult(
            success=True,
            deck_id=deck_id,
            cards=_cards(payload.get("cards", [])),
            remaining=to_int(payload["remaining"]),
        )

    def add_to_pile(self, deck_id: str, pile: str, codes: Sequence[str]) -> OperationResult:
        _check_deck_id(deck_id)
        _check_pile(pile)
        if not codes:
            raise InvalidInputError("codes must not be empty")
        for code in codes:
            if not isinstance(code, str) or not CARD_CODE_RE.match(code):
                raise InvalidInputError(f"Invalid card code: {code!r}")
        payload = self._http.get(
            f"{deck_id}/pile/{pile}/add/", params={"cards": ",".join(codes)}
        )
        return self._pile_result(payload, deck_id, pile, cards=())

    def draw_from_pile(self, deck_id: str, pile: str, count: int = 1) -> OperationResult:
        _check_deck_id(deck_id)
        _check_pile(pile)
        _check_count(count)
        payload = self._http.get(f"{deck_id}/pile/{pile}/draw/", params={"count": count})
        return self._pile_result(payload, deck_id, pile, cards=_cards(payload.get("cards", [])))

    def list_pile(self, deck_id: str, pile: str) -> PileListing:
        _check_deck_id(deck_id)
        _check_pile(pile)
        payload = self._http.get(f"{deck_id}/pile/{pile}/list/")
        piles = payload.get("piles", {})
        if pile not in piles:
            # The pile has never been created, so it is empty.
            return PileListing(name=pile, cards=(), remaining=0)
        block = piles[pile]
        return PileListing(
            name=pile,
            cards=_cards(block.get("cards", [])),
            remaining=to_int(block.get("remaining", 0)),
        )

    @staticmethod
    def _pile_result(
        payload: dict, deck_id: str, pile: str, cards: tuple[Card, ...]
    ) -> OperationResult:
        piles = payload.get("piles", {})
        pile_remaining = to_int(piles[pile]["remaining"]) if pile in piles else None
        return OperationResult(
            success=True,
            deck_id=deck_id,
            cards=cards,
            remaining=to_int(payload["remaining"]),
            pile=pile,
            pile_remaining=pile_remaining,
        )
