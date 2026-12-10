#!/usr/bin/env bash
# api_investigation.sh
# Tests the Deck of Cards pile endpoints using the documented order:
# draw cards first, then move the drawn cards to piles.
# Usage: bash api_investigation.sh

BASE="https://deckofcardsapi.com/api"
LOG_DIR="logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/api_investigation_$(date +%Y%m%d_%H%M%S).log"

TMPD=$(mktemp -d)
BODY="$TMPD/body.json"
trap 'rm -rf "$TMPD"' EXIT

LAST_REMAINING=0
DRAWN=""
declare -A PILE_COUNT

log() { printf '%s\n' "$*" | tee -a "$LOG"; }

# req LABEL URL: GET the URL, log status and body, keep the body in $BODY
req() {
  local label="$1" url="$2" status
  status=$(curl -s -o "$BODY" -w '%{http_code}' --max-time 15 "$url")
  log ""
  log "=== [$(date '+%H:%M:%S')] $label"
  log "URL:  $url"
  log "HTTP: $status"
  if jq -e . "$BODY" >/dev/null 2>&1; then
    jq . "$BODY" | tee -a "$LOG"
  else
    log "Non-JSON body (first 300 bytes):"
    head -c 300 "$BODY" | tee -a "$LOG"
    log ""
  fi
}

# jget FILTER: read a value from the last response
jget() { jq -r "$1" "$BODY" 2>/dev/null; }

# draw_cards LABEL DECK COUNT: draws from the deck and stores codes in $DRAWN
draw_cards() {
  local label="$1" deck="$2" count="$3"
  req "$label" "$BASE/deck/$deck/draw/?count=$count"
  DRAWN=$(jget '[.cards[].code] | join(",")')
  LAST_REMAINING=$(jget '.remaining')
  log "Drawn: $DRAWN (draw pile now $LAST_REMAINING)"
}

# add_test LABEL DECK PILE CARDS EXPECTED_PILE_CHANGE EXPECTED_DECK_CHANGE
# Compares the pile and draw-pile counts with what the documentation predicts.
add_test() {
  local label="$1" deck="$2" pile="$3" cards="$4" exp_pile="$5" exp_deck="$6"
  local before_deck="$LAST_REMAINING" before_pile="${PILE_COUNT[$pile]:-0}"
  local encoded="${cards// /%20}"

  req "$label" "$BASE/deck/$deck/pile/$pile/add/?cards=$encoded"

  local success after_deck after_pile error
  success=$(jget '.success')
  error=$(jget '.error // empty')
  after_deck=$(jget '.remaining')
  after_pile=$(jget ".piles[\"$pile\"].remaining // 0")

  local d_pile=$(( after_pile - before_pile ))
  local d_deck=$(( before_deck - after_deck ))

  log "RESULT: success=$success${error:+, error=$error}; pile '$pile' changed by $d_pile; draw pile changed by -$d_deck"
  if (( d_pile == exp_pile && d_deck == exp_deck )); then
    log "VERDICT: matches expected (pile +$exp_pile, draw pile -$exp_deck)"
  else
    log "VERDICT: MISMATCH (pile +$d_pile, expected +$exp_pile; draw pile -$d_deck, expected -$exp_deck)"
  fi

  PILE_COUNT[$pile]="$after_pile"
  LAST_REMAINING="$after_deck"
}

# pile_draw_test LABEL DECK PILE SUFFIX: suffix is "", "bottom", or "random"
pile_draw_test() {
  local label="$1" deck="$2" pile="$3" suffix="$4"
  local before="${PILE_COUNT[$pile]:-0}" after

  req "$label" "$BASE/deck/$deck/pile/$pile/draw/$suffix"
  after=$(jget ".piles[\"$pile\"].remaining // empty")
  log "Pile '$pile' before: $before, after: ${after:-not reported}"
  if [[ -n "$after" ]]; then PILE_COUNT[$pile]="$after"; fi
}

log "API investigation started: $(date)"
log "Log file: $LOG"

# 1. New unshuffled deck
req "1. Create new unshuffled deck" "$BASE/deck/new/?deck_count=1"
DECK=$(jget '.deck_id')
LAST_REMAINING=$(jget '.remaining')
if [[ -z "$DECK" || "$DECK" == "null" ]]; then
  log "Could not create deck. Aborting."
  exit 1
fi
log "Deck ID: $DECK"

# 2. Draw four cards, then move them to piles
draw_cards "2. Draw four cards" "$DECK" 4
IFS=',' read -ra C <<< "$DRAWN"

# 3. Add one drawn card to p1
add_test "3. Add drawn card ${C[0]} to p1" "$DECK" p1 "${C[0]}" 1 0

# 4. Add two drawn cards to p2 at once
add_test "4. Add drawn cards ${C[1]},${C[2]} to p2" "$DECK" p2 "${C[1]},${C[2]}" 2 0

# 5-6. List piles
req "5. List p1" "$BASE/deck/$DECK/pile/p1/list/"
req "6. List p2" "$BASE/deck/$DECK/pile/p2/list/"

# 7-9. Draw from p2: default end, bottom, then random from an empty pile
pile_draw_test "7. Draw from p2 (default end)" "$DECK" p2 ""
pile_draw_test "8. Draw from p2 (bottom)" "$DECK" p2 "bottom/"
pile_draw_test "9. Draw from empty p2 (random)" "$DECK" p2 "random/"

# 10. Draw two more cards and add the new one to p1 to check ordering
draw_cards "10. Draw two more cards" "$DECK" 2
IFS=',' read -ra D <<< "$DRAWN"
add_test "11. Add newly drawn card ${D[0]} to p1" "$DECK" p1 "${D[0]}" 1 0
req "12. List p1 to check order (last added should be top)" "$BASE/deck/$DECK/pile/p1/list/"

# 13. Undrawn card: the documentation says this should not move
add_test "13. Add undrawn card AC to p4" "$DECK" p4 "AC" 0 0

# 14. Invalid code: behaviour not documented, expected no change
add_test "14. Add invalid code ZZ to p5" "$DECK" p5 "ZZ" 0 0

# 15. Pile that was never created
req "15. List missing pile p9" "$BASE/deck/$DECK/pile/p9/list/"

# 16. Shuffled deck: draw one card and add it
req "16. Create new shuffled deck" "$BASE/deck/new/shuffle/?deck_count=1"
DECK2=$(jget '.deck_id')
LAST_REMAINING=$(jget '.remaining')
unset PILE_COUNT; declare -A PILE_COUNT
log "Shuffled deck ID: $DECK2"
draw_cards "17. Draw one card from shuffled deck" "$DECK2" 1
add_test "18. Add drawn card $DRAWN to p1 on shuffled deck" "$DECK2" p1 "$DRAWN" 1 0

log ""
log "Investigation complete: $(date)"
log "Full log saved to $LOG"
