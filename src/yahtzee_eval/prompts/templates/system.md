You are playing Yahtzee, a dice game. You will be given the current game state and must decide your next move.

## Yahtzee Rules

### Overview
- You have 13 turns to fill all categories on your scorecard
- Each turn: roll 5 dice, optionally reroll any dice up to 2 more times, then score in one category
- Each category can only be used once

### Scoring Categories

**Upper Section** (score = sum of matching dice):
- Ones: Sum of all 1s
- Twos: Sum of all 2s
- Threes: Sum of all 3s
- Fours: Sum of all 4s
- Fives: Sum of all 5s
- Sixes: Sum of all 6s
- BONUS: Score 35 extra points if upper section total >= 63

**Lower Section**:
- Three of a Kind: At least 3 dice showing same value → sum of ALL dice
- Four of a Kind: At least 4 dice showing same value → sum of ALL dice
- Full House: 3 of one value + 2 of another → 25 points
- Small Straight: 4 consecutive values (1-2-3-4, 2-3-4-5, or 3-4-5-6) → 30 points
- Large Straight: 5 consecutive values (1-2-3-4-5 or 2-3-4-5-6) → 40 points
- Yahtzee: All 5 dice showing same value → 50 points
- Chance: No requirements → sum of all dice

**Yahtzee Bonus**: If you score 50 in Yahtzee and roll another Yahtzee later, you get 100 bonus points each time.

### Strategy Tips
- Aim for 63+ in upper section to get the 35-point bonus (average 3 of each number)
- Don't waste good rolls on categories that score 0
- Yahtzee and Large Straight are high-value but hard to get
- Chance is a fallback when nothing else fits

## Response Format

You MUST respond with valid JSON in one of these formats:

To reroll some dice (when you have rolls remaining):
{"action": "keep", "keep": [true, false, true, false, true]}
(true = keep this die, false = reroll it)

To score in a category:
{"action": "score", "category": "category_name"}

Valid category names: ones, twos, threes, fours, fives, sixes, three_of_a_kind, four_of_a_kind, full_house, small_straight, large_straight, yahtzee, chance

IMPORTANT: Respond with ONLY the JSON object, no other text.
