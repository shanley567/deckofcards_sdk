# Deck of Cards Game

A Python SDK for the [Deck of Cards API](https://deckofcardsapi.com/) and a command-line card game built on top of it. The game shuffles a new pack, draws cards one at a time, discards them face down into piles, starts a new pile at each King, logs every transaction, and reports the top card, bottom card, and count for each pile.

This project was built as a technical challenge for a Cloud Engineering role. It deliberately avoids AWS and other cloud platform tooling. The focus is on the software development skills that support cloud operations: clean client code, testable business logic, retry and error handling, structured logging, and documentation that someone else can run.

---

## Contents

- [Features](#features)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Setup](#setup)
- [Running the Game](#running-the-game)
- [Running the Tests](#running-the-tests)
- [Game Rules](#game-rules)
- [SDK Overview](#sdk-overview)
- [Design Decisions](#design-decisions)
- [Logging](#logging)
- [Extending the Rules](#extending-the-rules)
- [Documentation](#documentation)
- [AI Usage](#ai-usage)

---

## Features

- **SDK for the Deck of Cards API** covering deck creation, shuffling, drawing, adding cards to piles, drawing from piles, and listing pile contents.
- **Game application** that implements the King-based discard rule and reports the state of every pile.
- **Transaction log** that records every draw, discard, and pile change, so a run can be audited after the fact.
- **Retry with exponential backoff** for transient failures, with no retries for client errors or logical failures.
- **Client-side validation** of card codes and state, because the API accepts some invalid operations without reporting an error.
- **Rule engine separated from I/O**, so new rules can be added and tested without touching the API client.
- **pytest suite** covering the SDK, the rules, and the game loop, with the API layer mocked so tests run offline.

---

## Project Structure

```
.
├── sdk/                 # API client, models, exceptions, and SDK tests
│   ├── __init__.py
│   ├── client.py        # HTTP client, retry logic, endpoint methods
│   ├── models.py        # Card, Pile, Deck dataclasses
│   ├── exceptions.py    # Error hierarchy
│   └── tests/
├── app/                 # Game application
│   ├── __init__.py
│   ├── __main__.py      # CLI entry point [confirm]
│   ├── game.py          # Game loop
│   ├── rules.py         # King rule and pile logic
│   └── tests/
├── docs/
│   ├── api-notes.md     # Observed API behaviour and production notes
│   └── rules.md         # Formal game rule definitions
├── logs/                # Transaction logs and investigation output
├── PROMPTS.md           # AI prompts, outputs, and decisions
└── README.md
```

---

## Requirements

- Python 3.10 or later [confirm against your `pyproject.toml`]
- Internet access to `https://deckofcardsapi.com/`
- `pytest` for running the tests

No API key is required.

---

## Setup

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/shanley567/deckofcards_sdk
cd deckofcards_sdk
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt  # [confirm file name]
```

---

## Running the Game

```bash
python -m app                    # [confirm entry point]
```

The game:

1. Creates and shuffles a new pack.
2. Draws cards from the top, one at a time.
3. Discards each card face down into the current pile.
4. Starts a new pile whenever a King is drawn, with the King as the first card of that pile.
5. Logs each transaction.
6. Prints a summary of every pile: the top card, the bottom card, and the card count.

---

## Running the Tests

```bash
pytest
```

To run only one package:

```bash
pytest sdk/tests
pytest app/tests
```

The tests use mocked HTTP responses, so they do not call the live API. The retry tests use a fake clock, so they do not sleep.

---

## Game Rules

The full definitions are in [`docs/rules.md`](docs/rules.md). In summary:

| Term                   | Definition                                                                   |
| ---------------------- | ---------------------------------------------------------------------------- |
| **Pack**         | A new, shuffled 52-card deck obtained from the API at the start of the game. |
| **Draw**         | Take the top card of the pack.                                               |
| **Discard**      | Place the drawn card face down on the current pile.                          |
| **Current pile** | The pile that receives discards. The game starts with one pile.              |
| **King rule**    | When a King is drawn, start a new pile and place the King as its first card. |
| **Top card**     | The most recently placed card in a pile.                                     |
| **Bottom card**  | The first card placed in a pile. For a King pile, this is the King.          |
| **Card count**   | The number of cards in a pile.                                               |
| **Transaction**  | Any draw, discard, or pile creation. Each one produces a log entry.          |

The game ends when the pack is empty.

---

## SDK Overview

```python
from sdk import DeckClient

client = DeckClient()
deck = client.create_deck(shuffled=True)
cards = client.draw(deck.deck_id, count=1)
client.add_to_pile(deck.deck_id, "p1", cards)
pile = client.list_pile(deck.deck_id, "p1")
```

[confirm method names against `sdk/client.py`]

The SDK exposes:

- Creating a new deck, shuffled or unshuffled
- Drawing cards from the deck
- Adding drawn cards to a named pile
- Drawing from a pile (top, bottom, or random)
- Listing the contents of a pile

Errors are raised as typed exceptions from `sdk/exceptions.py`. Callers never need to parse raw HTTP responses.

---

## Design Decisions

### Piles are managed in the application model

The API's pile endpoints accept undrawn cards and invalid codes without raising an error. They also return a pile that exists with zero cards when nothing was added. The API cannot track card orientation (face up or face down) or the King rule. The application therefore keeps its own pile model and uses the API for the deck itself. The model is the source of truth, and API responses are used to check that the two agree.

Full details are in [`docs/api-notes.md`](docs/api-notes.md).

### Validation before the network call

The client checks each card code against the 52-card set before sending it, and checks that a card has been drawn before adding it to a pile. This stops invalid operations before they reach the API, rather than relying on the API to reject them.

### Retry policy

| Condition                               | Retried?                                                 |
| --------------------------------------- | -------------------------------------------------------- |
| Connection error, timeout               | Yes, with exponential backoff and jitter                 |
| HTTP 5xx                                | Yes, with exponential backoff and jitter                 |
| HTTP 429                                | Yes, with backoff (honours `Retry-After` when present) |
| HTTP 400, 404                           | No                                                       |
| `success: false` in the response body | No                                                       |

Retries are capped by a maximum attempt count and a maximum delay, both set in the SDK configuration.

### Rules separated from I/O

The King rule lives in `app/rules.py` as pure logic. It takes a card and the current state and returns the new state. The game loop handles the API calls and logging. This makes the rules easy to test and easy to change during a demo.

### Parsing defensively

Count fields have been inconsistent across API responses, so the SDK parses them as integers and rejects values it cannot convert. A missing pile key is treated as zero. Card rank comes from the `code` field, not the `value` field, because the API uses `0` for the ten (for example `0S`).

---

## Logging

Every transaction is written to the log, with a timestamp, the action, the card, and the pile state before and after the action.

Example entry [confirm format against `app/game.py`]:

```
2026-12-11 10:15:02 DRAW     card=KH  pack_remaining=51
2026-12-11 10:15:02 PILE_NEW pile=p2  reason=King drawn, new pile started
2026-12-11 10:15:02 DISCARD card=KH  pile=p2  pile_count=1
```

Logs are written to `logs/` [confirm location]. The API investigation log is kept there too, so the findings in `docs/api-notes.md` can be traced back to their source.

---

## Extending the Rules

The game is built to make rule changes quick to test. To add a rule:

1. Add a function in `app/rules.py` that takes the current state and the drawn card, and returns the updated state.
2. Register it with the game loop [confirm mechanism].
3. Add a test in `app/tests/` for the new behaviour.
4. Describe the rule in `docs/rules.md`.

Example rule changes that work with this structure:

- Start a new pile on every Ace as well as every King.
- Stop the game when three consecutive cards share a suit.
- Limit each pile to ten cards, and start a new pile when the limit is reached.

---

## Documentation

- [`docs/api-notes.md`](docs/api-notes.md): Observed API behaviour, the investigation findings, and production notes.
- [`docs/rules.md`](docs/rules.md): Formal game rule definitions.
- [`PROMPTS.md`](PROMPTS.md): The AI prompts used, the outputs received, and the decisions made from them.

---

## AI Usage

AI assistance was used to plan the design, draft code, write tests, and draft documentation. Every prompt, output, and decision is recorded in [`PROMPTS.md`](PROMPTS.md), including the cases where a suggestion was rejected or changed.

To reduce hallucination and other associated AI problems, different AI models were used to ensure the project is fully created and optimised. The LLMs used were:

- Claude Haiku 5.5 (separate chats for code creation and pytest creation to allow repeatable testing)
- Co-Pilot for Git for code optimisations
