# Game Rules

This document defines how the Deck of Cards game behaves. It is the reference for implementation and tests. If the code and this document disagree, fix the code or update this document with a recorded decision in `PROMPTS.md`.

---

## 1. Terms

| Term | Meaning |
|---|---|
| **Pack** | The shuffled 52-card deck created at the start of a game. |
| **Draw pile** | The cards still in the pack that have not been drawn. Drawing takes the top card. |
| **Discard pile** | A pile the player builds by placing drawn cards face down. Each discard pile has an ID such as `p1`, `p2`, and so on. |
| **Current pile** | The discard pile that receives the next card. |
| **Top card** | The most recently placed card on a pile. |
| **Bottom card** | The first card placed on a pile. |
| **Count** | The number of cards on a pile, including the King that started it. |
| **Transaction** | Any single game action: starting the game, drawing a card, placing a card, starting a pile, or ending the game. Each transaction creates one log entry. |

Card codes follow the API format: rank then suit, for example `KH` for the King of hearts. Rank `K` means King. Suit is `S`, `H`, `D`, or `C`. The ten is `0`, for example `0S`.

---

## 2. Starting State

When a game starts:

1. A new deck is created and shuffled.
2. The draw pile holds all 52 cards.
3. There are no discard piles.
4. There is no current pile.
5. The transaction count is zero.

The game then logs a `GAME_START` entry showing the deck ID and the draw pile size.

---

## 3. Core Loop

The game repeats the following steps until the draw pile is empty:

1. **Draw.** Take the top card of the draw pile. The draw pile size drops by one.
2. **Check for a King.** If the card is a King, apply the King rule (section 4). Otherwise, go to step 3.
3. **Discard.** Place the card face down on the current pile. If no pile exists yet, create the first pile (`p1`) and make it the current pile. The card becomes the new top card of that pile.
4. **Log.** Write one log entry for the transaction.

Cards are placed face down. The game never reveals a discarded card.

---

## 4. King Rule

When a King is drawn:

1. A new discard pile is created with the next free ID (`p2`, `p3`, and so on).
2. The King is placed as the first card of the new pile.
3. The new pile becomes the current pile.
4. The previous pile is not changed. Its cards, top card, and bottom card stay the same.
5. The King counts as one card in the new pile. The count starts at 1.

A King always starts a new pile, even when the current pile is already empty or when the previous King was just placed. This is consistent and simple to test.

---

## 5. End Condition

The game ends when the draw pile is empty.

- The game ends after the last card has been drawn and handled. If the last card is a non-King, it is placed on the current pile.
- If the last card is a King, it starts a new pile with a count of 1, and the game ends. The King is not left out of the piles.

When the game ends, it writes a `GAME_END` entry with the reason `DRAW_PILE_EMPTY` and prints the final report.

---

## 6. Reporting

After the game ends, the game prints one line for each pile, in the order the piles were created:

| Field | Value |
|---|---|
| Pile ID | The pile identifier, such as `p1`. |
| Top card | The most recently placed card on the pile. |
| Bottom card | The first card placed on the pile. For a pile started by a King, this is the King. |
| Count | The number of cards on the pile. |

If no cards were drawn, the report states that there are no piles.

The report uses the application's own pile model. It does not call the API pile endpoints.

---

## 7. Logging

### 7.1 Format

Each transaction writes one line in key=value format. Fields are separated by spaces. Values that contain spaces are quoted.

### 7.2 Fields

| Field | Required | Description |
|---|---|---|
| `ts` | Yes | UTC timestamp in ISO 8601 format, with milliseconds. |
| `seq` | Yes | Transaction sequence number, starting at 1 for each game. |
| `game` | Yes | Deck ID from the API. |
| `action` | Yes | One of `GAME_START`, `DRAW`, `DISCARD`, `PILE_START`, `GAME_END`, `ERROR`. |
| `card` | Only for card actions | Card code, such as `KH`. |
| `source` | Only for `DRAW` | Always `draw_pile`. |
| `dest` | Only for `DISCARD` and `PILE_START` | Destination pile ID, such as `p2`. |
| `draw_left` | Yes | Number of cards left in the draw pile after the transaction. |
| `dest_count` | For `DISCARD` and `PILE_START` | Number of cards on the destination pile after the transaction. |
| `reason` | For `PILE_START`, `GAME_END`, `ERROR` | Short reason, such as `KING_DRAWN`, `DRAW_PILE_EMPTY`, `INTERRUPTED`, or `API_FAILURE`. |

### 7.3 Example

```
ts=2026-12-11T10:15:02.114Z seq=1 game=3f8emg8iist6 action=GAME_START draw_left=52
ts=2026-12-11T10:15:02.350Z seq=2 game=3f8emg8iist6 action=DRAW card=7H source=draw_pile draw_left=51
ts=2026-12-11T10:15:02.351Z seq=3 game=3f8emg8iist6 action=DISCARD card=7H dest=p1 draw_left=51 dest_count=1
ts=2026-12-11T10:15:02.402Z seq=4 game=3f8emg8iist6 action=DRAW card=KH source=draw_pile draw_left=50
ts=2026-12-11T10:15:02.403Z seq=5 game=3f8emg8iist6 action=PILE_START card=KH dest=p2 draw_left=50 dest_count=1 reason=KING_DRAWN
ts=2026-12-11T10:15:02.410Z seq=6 game=3f8emg8iist6 action=GAME_END draw_left=0 reason=DRAW_PILE_EMPTY
```

A King draw produces two entries: a `DRAW` entry and a `PILE_START` entry. This keeps each entry to one state change.

### 7.4 Log levels and output

- Every transaction is written to the log file under `logs/`.
- `ERROR` entries are also written to standard error.
- Logs are append-only. A new game never overwrites an earlier log.

---

## 8. Edge Cases

| Case | Decision |
|---|---|
| The draw pile is empty at the start (the API returns no cards). | The game writes `GAME_START` and `GAME_END` with reason `DRAW_PILE_EMPTY`. No piles are created, and the report says there are no piles. |
| The first card drawn is a King. | It starts `p1`, as any King does. There is no separate rule for the first card. |
| The first card drawn is not a King. | The first discard creates `p1`. The King rule does not apply until a King is drawn. |
| A single King is drawn in the middle of a game. | A new pile starts with that King. The previous pile is unchanged. |
| Several Kings are drawn in a row. | Each King starts its own pile with a count of 1. Each new pile becomes the current pile in turn. No pile is ever empty. |
| The last card drawn is a King. | The King starts a new pile with a count of 1, and the game ends. This is recorded in section 5. |
| The last card drawn is not a King. | It is placed on the current pile, and the game ends. |
| A deck has four Kings. | A game can have at most five piles. If the first card is a non-King, `p1` plus four King piles gives five. If the first card is a King, there are four piles. |
| The draw request fails with a transient error (connection, timeout, 5xx, 429). | The SDK retries with exponential backoff, as set out in `docs/api-notes.md`. If retries are exhausted, the game stops. |
| The draw request fails with a permanent error (400 or `success: false`). | The game stops. An `ERROR` entry is logged with reason `API_FAILURE`. The report shows the state reached so far. |
| The API returns a card code that is not one of the 52 valid codes. | The card is rejected. The game stops and logs an `ERROR` entry. The card is not placed. |
| The draw pile returns 404 "Not enough cards remaining" before the game counts it empty. | This is treated as the end condition, not as an error. The game logs `GAME_END` with reason `DRAW_PILE_EMPTY`. |
| The user interrupts the game (Ctrl+C). | The game stops after the current transaction. It logs `GAME_END` with reason `INTERRUPTED` and prints the report for the state reached. |
| The log file cannot be written. | The game stops. An audit trail is a requirement, so the game does not continue without one. |
| The same card appears twice. | This cannot happen with one shuffled deck. The SDK rejects a duplicate code if one is ever returned, and logs an `ERROR` entry. |
| A card is placed before it is drawn. | This cannot happen in the game. The game only places cards it has just drawn. The SDK's validation also blocks it. |

---

## 9. Out of Scope

The following are not part of the current rules. They can be added later as documented rule changes:

- Scoring
- Winning or losing conditions beyond the end condition
- Multiple decks in one game
- Reshuffling discard piles back into the draw pile
- Turning cards face up

---

## 10. Revision History

| Date | Change |
|---|---|
| 2026-12-11 | Initial rules, written before implementation. |
