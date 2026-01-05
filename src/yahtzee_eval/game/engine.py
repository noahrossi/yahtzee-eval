"""Yahtzee game engine with deterministic seeding."""

import random
from dataclasses import dataclass, field
from typing import Generator

from .types import (
    Category,
    Dice,
    GameState,
    KeepDecision,
    ScoreDecision,
    Scorecard,
    TurnState,
)
from .scoring import calculate_score, is_yahtzee


@dataclass
class MoveValidationError(Exception):
    """Raised when an invalid move is attempted."""

    message: str
    error_type: str  # For tracking error types in metrics


class SeededRNG:
    """Deterministic random number generator for reproducible dice rolls."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed)

    def roll_dice(self, count: int = 5) -> tuple[int, ...]:
        """Roll the specified number of dice."""
        return tuple(self.rng.randint(1, 6) for _ in range(count))


@dataclass
class YahtzeeGame:
    """Manages a single game of Yahtzee with deterministic dice."""

    rng: SeededRNG
    state: GameState = field(init=False)

    def __post_init__(self) -> None:
        """Initialize a new game."""
        initial_dice = Dice(self.rng.roll_dice())
        self.state = GameState(
            turn_number=1,
            turn_state=TurnState(roll_number=1, current_dice=initial_dice),
            scorecard=Scorecard(),
        )

    @classmethod
    def new_game(cls, seed: int) -> "YahtzeeGame":
        """Create a new game with the given seed."""
        return cls(rng=SeededRNG(seed))

    def get_state(self) -> GameState:
        """Return the current game state."""
        return self.state

    def is_game_over(self) -> bool:
        """Check if the game is complete."""
        return self.state.is_game_over()

    def validate_keep_decision(self, decision: KeepDecision) -> None:
        """Validate a keep decision.

        Raises:
            MoveValidationError: If the decision is invalid
        """
        if self.state.turn_state.roll_number >= 3:
            raise MoveValidationError(
                "Cannot reroll after third roll - must score",
                error_type="reroll_after_third",
            )

        if decision.keep_all:
            # Keeping all dice is valid - means player is done rolling
            return

    def validate_score_decision(self, decision: ScoreDecision) -> None:
        """Validate a scoring decision.

        Raises:
            MoveValidationError: If the decision is invalid
        """
        if self.state.scorecard.is_category_used(decision.category):
            raise MoveValidationError(
                f"Category '{decision.category.value}' has already been scored",
                error_type="category_already_used",
            )

    def apply_keep_decision(self, decision: KeepDecision) -> None:
        """Apply a keep decision - reroll dice not being kept.

        Args:
            decision: Which dice to keep

        Raises:
            MoveValidationError: If the decision is invalid
        """
        self.validate_keep_decision(decision)

        if decision.keep_all:
            # Player chooses to stop rolling
            return

        # Count how many dice to reroll
        reroll_count = sum(1 for keep in decision.keep if not keep)

        # Roll new dice
        new_rolls = self.rng.roll_dice(reroll_count)

        # Build new dice values
        new_values = []
        roll_idx = 0
        for i, keep in enumerate(decision.keep):
            if keep:
                new_values.append(self.state.turn_state.current_dice.values[i])
            else:
                new_values.append(new_rolls[roll_idx])
                roll_idx += 1

        # Update state
        self.state.turn_state = TurnState(
            roll_number=self.state.turn_state.roll_number + 1,
            current_dice=Dice(tuple(new_values)),
        )

    def apply_score_decision(self, decision: ScoreDecision) -> int:
        """Apply a scoring decision - score the current dice in the chosen category.

        Args:
            decision: Which category to score

        Returns:
            The score achieved

        Raises:
            MoveValidationError: If the decision is invalid
        """
        self.validate_score_decision(decision)

        dice = self.state.turn_state.current_dice
        category = decision.category

        # Calculate base score
        score = calculate_score(dice, category)

        # Handle Yahtzee bonus
        if is_yahtzee(dice):
            yahtzee_score = self.state.scorecard.get_score(Category.YAHTZEE)
            if yahtzee_score is not None and yahtzee_score > 0:
                # Already scored a Yahtzee with points - add bonus
                self.state.scorecard.yahtzee_bonus_count += 1

        # Record the score
        self.state.scorecard.set_score(category, score)

        # Start new turn if game not over
        if not self.is_game_over():
            new_dice = Dice(self.rng.roll_dice())
            self.state = GameState(
                turn_number=self.state.turn_number + 1,
                turn_state=TurnState(roll_number=1, current_dice=new_dice),
                scorecard=self.state.scorecard,
            )

        return score

    def get_final_score(self) -> int:
        """Get the final score of the game."""
        return self.state.scorecard.grand_total()

    def get_available_actions(self) -> dict:
        """Get the available actions for the current state.

        Returns:
            Dictionary with 'can_reroll' boolean and 'available_categories' list
        """
        return {
            "can_reroll": self.state.turn_state.can_reroll(),
            "available_categories": self.state.scorecard.available_categories(),
        }


def play_game_with_player(
    game: YahtzeeGame,
    player: "Player",  # Forward reference to avoid circular import
) -> Generator[tuple[GameState, KeepDecision | ScoreDecision], None, int]:
    """Generator that plays a game, yielding state and decisions.

    This allows external code to observe all decisions made during the game.

    Yields:
        Tuples of (state_before_decision, decision_made)

    Returns:
        Final score
    """
    # This function would be used by the eval runner
    # Implementation will be in the eval module to avoid circular imports
    raise NotImplementedError("Use EvalRunner.play_game instead")
