"""Core data types for Yahtzee game."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class Category(str, Enum):
    """All 13 Yahtzee scoring categories."""

    # Upper section
    ONES = "ones"
    TWOS = "twos"
    THREES = "threes"
    FOURS = "fours"
    FIVES = "fives"
    SIXES = "sixes"

    # Lower section
    THREE_OF_A_KIND = "three_of_a_kind"
    FOUR_OF_A_KIND = "four_of_a_kind"
    FULL_HOUSE = "full_house"
    SMALL_STRAIGHT = "small_straight"
    LARGE_STRAIGHT = "large_straight"
    YAHTZEE = "yahtzee"
    CHANCE = "chance"


UPPER_SECTION = {
    Category.ONES,
    Category.TWOS,
    Category.THREES,
    Category.FOURS,
    Category.FIVES,
    Category.SIXES,
}

LOWER_SECTION = {
    Category.THREE_OF_A_KIND,
    Category.FOUR_OF_A_KIND,
    Category.FULL_HOUSE,
    Category.SMALL_STRAIGHT,
    Category.LARGE_STRAIGHT,
    Category.YAHTZEE,
    Category.CHANCE,
}

UPPER_BONUS_THRESHOLD = 63
UPPER_BONUS_POINTS = 35


@dataclass(frozen=True)
class Dice:
    """Represents the 5 dice in Yahtzee."""

    values: tuple[int, int, int, int, int]

    def __post_init__(self) -> None:
        if len(self.values) != 5:
            raise ValueError("Must have exactly 5 dice")
        for v in self.values:
            if not 1 <= v <= 6:
                raise ValueError(f"Dice value must be 1-6, got {v}")

    def sorted_values(self) -> tuple[int, int, int, int, int]:
        """Return dice values in sorted order."""
        return tuple(sorted(self.values))  # type: ignore

    def __str__(self) -> str:
        return f"[{', '.join(str(v) for v in self.values)}]"


@dataclass
class Scorecard:
    """Tracks scores for all categories. None means not yet scored."""

    ones: int | None = None
    twos: int | None = None
    threes: int | None = None
    fours: int | None = None
    fives: int | None = None
    sixes: int | None = None
    three_of_a_kind: int | None = None
    four_of_a_kind: int | None = None
    full_house: int | None = None
    small_straight: int | None = None
    large_straight: int | None = None
    yahtzee: int | None = None
    chance: int | None = None

    # Track Yahtzee bonus (100 points each additional Yahtzee after first)
    yahtzee_bonus_count: int = 0

    def get_score(self, category: Category) -> int | None:
        """Get the score for a category."""
        return getattr(self, category.value)

    def set_score(self, category: Category, score: int) -> None:
        """Set the score for a category."""
        setattr(self, category.value, score)

    def is_category_used(self, category: Category) -> bool:
        """Check if a category has already been scored."""
        return self.get_score(category) is not None

    def available_categories(self) -> list[Category]:
        """Return list of categories not yet scored."""
        return [c for c in Category if not self.is_category_used(c)]

    def upper_section_total(self) -> int:
        """Calculate upper section total (before bonus)."""
        total = 0
        for cat in UPPER_SECTION:
            score = self.get_score(cat)
            if score is not None:
                total += score
        return total

    def upper_section_bonus(self) -> int:
        """Calculate upper section bonus (35 if total >= 63)."""
        if self.upper_section_total() >= UPPER_BONUS_THRESHOLD:
            return UPPER_BONUS_POINTS
        return 0

    def lower_section_total(self) -> int:
        """Calculate lower section total (including Yahtzee bonuses)."""
        total = 0
        for cat in LOWER_SECTION:
            score = self.get_score(cat)
            if score is not None:
                total += score
        total += self.yahtzee_bonus_count * 100
        return total

    def grand_total(self) -> int:
        """Calculate final score."""
        return (
            self.upper_section_total()
            + self.upper_section_bonus()
            + self.lower_section_total()
        )

    def is_complete(self) -> bool:
        """Check if all categories have been scored."""
        return len(self.available_categories()) == 0


@dataclass(frozen=True)
class KeepDecision:
    """Player's decision about which dice to keep."""

    keep: tuple[bool, bool, bool, bool, bool]

    def __post_init__(self) -> None:
        if len(self.keep) != 5:
            raise ValueError("Must specify keep for exactly 5 dice")

    @property
    def keep_all(self) -> bool:
        """Check if keeping all dice (ending the turn early)."""
        return all(self.keep)

    def __str__(self) -> str:
        return f"Keep: {self.keep}"


@dataclass(frozen=True)
class ScoreDecision:
    """Player's decision about which category to score."""

    category: Category

    def __str__(self) -> str:
        return f"Score: {self.category.value}"


# Union type for any player decision
Decision = KeepDecision | ScoreDecision


@dataclass
class TurnState:
    """State within a single turn."""

    roll_number: int  # 1, 2, or 3
    current_dice: Dice

    def can_reroll(self) -> bool:
        """Check if player can still reroll."""
        return self.roll_number < 3


@dataclass
class GameState:
    """Complete state of a Yahtzee game."""

    turn_number: int  # 1-13
    turn_state: TurnState
    scorecard: Scorecard = field(default_factory=Scorecard)

    def is_game_over(self) -> bool:
        """Check if the game is complete."""
        return self.scorecard.is_complete()

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "turn_number": self.turn_number,
            "roll_number": self.turn_state.roll_number,
            "current_dice": list(self.turn_state.current_dice.values),
            "available_categories": [c.value for c in self.scorecard.available_categories()],
            "scorecard": {
                cat.value: self.scorecard.get_score(cat)
                for cat in Category
            },
            "current_score": self.scorecard.grand_total(),
            "upper_section_total": self.scorecard.upper_section_total(),
            "upper_bonus_achieved": self.scorecard.upper_section_bonus() > 0,
            "yahtzee_bonus_count": self.scorecard.yahtzee_bonus_count,
        }
