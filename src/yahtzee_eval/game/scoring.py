"""Scoring logic for all Yahtzee categories."""

from collections import Counter

from .types import Category, Dice, Scorecard


def score_upper_section(dice: Dice, target: int) -> int:
    """Score upper section categories (ones through sixes).

    Sum of all dice showing the target number.
    """
    return sum(v for v in dice.values if v == target)


def score_n_of_a_kind(dice: Dice, n: int) -> int:
    """Score N of a kind (3 or 4).

    If N or more dice show the same value, score is sum of all dice.
    Otherwise, score is 0.
    """
    counts = Counter(dice.values)
    if any(count >= n for count in counts.values()):
        return sum(dice.values)
    return 0


def score_full_house(dice: Dice) -> int:
    """Score full house.

    Three of one value and two of another = 25 points.
    """
    counts = Counter(dice.values)
    values = sorted(counts.values())
    if values == [2, 3]:
        return 25
    return 0


def score_small_straight(dice: Dice) -> int:
    """Score small straight.

    Four consecutive dice = 30 points.
    Valid sequences: 1-2-3-4, 2-3-4-5, or 3-4-5-6
    """
    unique = set(dice.values)
    straights = [{1, 2, 3, 4}, {2, 3, 4, 5}, {3, 4, 5, 6}]
    for straight in straights:
        if straight.issubset(unique):
            return 30
    return 0


def score_large_straight(dice: Dice) -> int:
    """Score large straight.

    Five consecutive dice = 40 points.
    Valid sequences: 1-2-3-4-5 or 2-3-4-5-6
    """
    sorted_dice = dice.sorted_values()
    if sorted_dice == (1, 2, 3, 4, 5) or sorted_dice == (2, 3, 4, 5, 6):
        return 40
    return 0


def score_yahtzee(dice: Dice) -> int:
    """Score Yahtzee.

    All five dice showing the same value = 50 points.
    """
    if len(set(dice.values)) == 1:
        return 50
    return 0


def score_chance(dice: Dice) -> int:
    """Score chance.

    Sum of all dice, no requirements.
    """
    return sum(dice.values)


def calculate_score(dice: Dice, category: Category) -> int:
    """Calculate the score for a given dice roll and category.

    Args:
        dice: The current dice values
        category: The category to score

    Returns:
        The score for this combination (may be 0 if requirements not met)
    """
    match category:
        # Upper section
        case Category.ONES:
            return score_upper_section(dice, 1)
        case Category.TWOS:
            return score_upper_section(dice, 2)
        case Category.THREES:
            return score_upper_section(dice, 3)
        case Category.FOURS:
            return score_upper_section(dice, 4)
        case Category.FIVES:
            return score_upper_section(dice, 5)
        case Category.SIXES:
            return score_upper_section(dice, 6)

        # Lower section
        case Category.THREE_OF_A_KIND:
            return score_n_of_a_kind(dice, 3)
        case Category.FOUR_OF_A_KIND:
            return score_n_of_a_kind(dice, 4)
        case Category.FULL_HOUSE:
            return score_full_house(dice)
        case Category.SMALL_STRAIGHT:
            return score_small_straight(dice)
        case Category.LARGE_STRAIGHT:
            return score_large_straight(dice)
        case Category.YAHTZEE:
            return score_yahtzee(dice)
        case Category.CHANCE:
            return score_chance(dice)


def calculate_final_score(scorecard: Scorecard) -> dict:
    """Calculate all final scoring components.

    Returns:
        Dictionary with upper_total, upper_bonus, lower_total, yahtzee_bonus, grand_total
    """
    return {
        "upper_total": scorecard.upper_section_total(),
        "upper_bonus": scorecard.upper_section_bonus(),
        "lower_total": scorecard.lower_section_total(),
        "yahtzee_bonus": scorecard.yahtzee_bonus_count * 100,
        "grand_total": scorecard.grand_total(),
    }


def is_yahtzee(dice: Dice) -> bool:
    """Check if dice form a Yahtzee (all same value)."""
    return len(set(dice.values)) == 1
