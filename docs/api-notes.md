# Deck of Cards API Notes

Source: `deckofcardsapi.com/api/...`
Last verified: 2026-12-10 (log: `logs/api_investigation_20261210_225933.log`)

This document records how the Deck of Cards API actually behaves, based on live investigation. Each finding is labelled:

- **Observed**: reproduced in the 2026-12-10 investigation run.
- **Reported**: listed in the project spec, not reproduced in that run.

Treat the API as permissive and inconsistent. Validate inputs and reconcile state on the client side.

---

## 1. Endpoints Used

| Purpose | Method | Path | Notes |
|---|---|---|---|
| Create deck | GET | `/deck/new/?deck_count={n}` | Returns `deck_id`, `remaining`, `shuffled`. |
| Create shuffled deck | GET | `/deck/new/shuffle/?deck_count={n}` | `shuffled` is `true` in the response. |
| Draw from deck | GET | `/deck/{deck_id}/draw/?count={n}` | Returns `cards` and the draw pile's `remaining`. |
| Add to pile | GET | `/deck/{deck_id}/pile/{pile}/add/?cards={codes}` | Comma-separated codes. Response includes every pile on the deck. |
| List pile | GET | `/deck/{deck_id}/pile/{pile}/list/` | Returns `remaining` and `cards` (cards key omitted when empty). |
| Draw from pile (default) | GET | `/deck/{deck_id}/pile/{pile}/draw/` | Takes the last card in the pile (observed). |
| Draw from pile (bottom) | GET | `/deck/{deck_id}/pile/{pile}/draw/bottom/` | Takes the first card in the pile (observed). |
| Draw from pile (random) | GET | `/deck/{deck_id}/pile/{pile}/draw/random/` | Returns 404 when the pile is empty (observed). |

---

## 2. Observed Behaviour

### 2.1 Deck creation and drawing

- **Observed:** A new deck returns 52 cards with `shuffled` set to `false` (unshuffled) or `true` (shuffled).
- **Observed:** Drawing reduces the draw pile's `remaining` by the number of cards drawn. Example: 52 → 48 after drawing 4.
- **Observed:** Card codes use `0` for the ten. A ten of spades is `0S`, not `10S`. The `value` field reads `"10"`. Parse the code and the value separately, and never build codes from the `value` field.
- **Observed:** Deck IDs are 12-character lowercase alphanumeric strings. Do not hardcode or assume a format.

### 2.2 Adding drawn cards to piles

- **Observed:** Adding a card that has been drawn moves it into the pile. The pile's count increases by the number of cards added, and the draw pile's `remaining` does not change.
- **Observed:** Adding an undrawn card (`AC` to pile `p4`) returns `success: true`, but the pile count stays at 0 and the card is not moved.
- **Observed:** Adding an invalid code (`ZZ` to pile `p5`) returns `success: true`, and the pile count stays at 0.
- **Observed:** Adding an undrawn or invalid card still creates the pile key in the response, with `remaining: 0`. The pile appears to exist even though it holds nothing.
- **Observed:** Add responses include every pile on the deck, not only the pile that was changed.

### 2.3 Listing piles

- **Observed:** `list` returns the `cards` array only when the pile has cards. An empty pile returns `remaining: 0` with no `cards` key.
- **Observed:** Listing a pile that was never created (`p9`) returns `success: true` and omits the pile from `piles`. Treat an absent key as a count of zero.
- **Observed:** Card order in `cards` matches insertion order. The last element is the card that the default pile draw removes.

### 2.4 Drawing from piles

- **Observed:** Default draw (`/draw/`) removes the last card in the list. In the run, `[2S, 3S]` produced `3S`.
- **Observed:** Bottom draw (`/draw/bottom/`) removes the first card in the list. In the run, `[2S]` after the first draw produced `2S`.
- **Observed:** Drawing from an empty pile with `/draw/random/` returns HTTP 404 with the body `{"success": false, "error": "Not enough cards remaining to draw 1 additional"}`. The 404 body does not report the pile's remaining count.
- **Observed:** Pile draw responses include the updated `piles` object, so you can reconcile counts without a second call.

### 2.5 Response types

- **Observed:** In this run, all count fields (`remaining`, pile `remaining`) were JSON integers.
- **Reported:** Counts may sometimes be returned as strings. Parse every count with `int()` and handle conversion errors.

---

## 3. Reported Issues Not Reproduced

These came from the project spec. The 2026-12-10 run did not test them, so re-verify before relying on them.

- **Reported:** Listing a pile before any cards have been added can return `500 Internal Server Error`. The run listed `p9` only after other piles existed, and it never listed a pile with zero history. Test this directly before depending on the behaviour.
- **Reported:** Adding undrawn cards returns `success: true` without moving them. Confirmed in the run (Section 2.2).
- **Reported:** Invalid codes return `success: true`. Confirmed in the run (Section 2.2).

---

## 4. Production Requirements

### 4.1 Client-side validation

The API does not reject bad input reliably, so the SDK must reject it first.

- Validate every card code against the 52-card set before sending it. Valid ranks are `A`, `2`–`9`, `0`, `J`, `Q`, `K`. Valid suits are `S`, `D`, `C`, `H`.
- Validate that a card is in the app's tracked "drawn" set before adding it to a pile. The API will accept undrawn cards silently.
- Validate pile names before use, and keep them in the app model rather than relying on the API to create them.

### 4.2 State reconciliation

- The application model is the source of truth for pile contents and card orientation (see the design decision in the project spec).
- Use the `piles` object in each response to reconcile counts. If a pile key is absent, treat it as 0.
- Treat a pile that the API reports as 0 but the model reports as non-zero as a discrepancy. Log it and stop the affected operation.

### 4.3 Error handling and retry policy

| Condition | Retry? | Action |
|---|---|---|
| Connection error | Yes | Exponential backoff with jitter. |
| Timeout | Yes | Exponential backoff with jitter. |
| HTTP 5xx | Yes | Exponential backoff with jitter. |
| HTTP 429 | Yes | Exponential backoff. Honour `Retry-After` if present. |
| HTTP 400 | No | Raise a validation exception. |
| HTTP 404 | No | Raise a not-found exception. For an empty pile draw, map to an "empty pile" domain error. |
| `success: false` | No | Raise an API exception with the `error` message. |
| `success: true` but card not moved | No | Raise a state exception. Do not retry. |

- Set a maximum retry count and maximum backoff interval. Document both in the SDK configuration.
- Do not retry non-idempotent operations blindly. Adding a card to a pile is safe to retry only if the model first checks whether the card is already in the pile.

### 4.4 Parsing

- Parse counts with `int()` and reject values that cannot be converted.
- Parse the card `code` as the source of truth. Do not infer rank from `value`.
- Handle a missing `cards` key as an empty list.
- Handle a missing pile key as zero.

### 4.5 Logging

- Log every request and response summary: method, path, status, `success`, and count changes.
- Log every state discrepancy, including undrawn adds and invalid codes that returned `success: true`.
- Do not log full image URLs or other unnecessary response fields.

---

## 5. Open Questions

- Whether `/pile/{pile}/list/` returns 500 for a pile with no history.
- Whether deck IDs expire, and after how long.
- Whether rate limits apply, and their exact thresholds.
- Whether the string-typed count responses described in the spec occur in practice.
- Whether pile draws preserve order in all cases (the run covered one pile only).

---

## 6. Revision History

| Date | Change |
|---|---|
| 2026-12-10 | Initial notes from the API investigation run. |
