from typing import Protocol

from yahtzee_eval.game.types import GameState, KeepDecision, ScoreDecision


class OptimalOracle(Protocol):
    """Interface for optimal move computation.

    Implement this protocol to enable decision accuracy metrics.
    The eval framework will work without an oracle, but you'll only
    get score-based metrics (not decision accuracy).
    """

    def get_optimal_keep(self, state: GameState) -> KeepDecision:
        """Return the optimal dice to keep given current state.

        Args:
            state: Current game state

        Returns:
            The optimal KeepDecision
        """
        ...

    def get_optimal_category(self, state: GameState) -> ScoreDecision:
        """Return the optimal category to score given final dice.

        Args:
            state: Current game state (with final dice for the turn)

        Returns:
            The optimal ScoreDecision
        """
        ...


class StubOracle:
    """Placeholder oracle that indicates no optimal comparison is available.

    Use this when you don't have an optimal solver implemented yet.
    The eval runner will detect this and skip decision accuracy metrics.
    """

    def get_optimal_keep(self, state: GameState) -> KeepDecision | None:
        """Returns None - no optimal comparison available."""
        return None

    def get_optimal_category(self, state: GameState) -> ScoreDecision | None:
        """Returns None - no optimal comparison available."""
        return None

    @property
    def is_available(self) -> bool:
        """Check if this oracle can provide optimal moves."""
        return False
