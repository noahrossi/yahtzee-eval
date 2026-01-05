from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from yahtzee_eval.game.types import GameState, KeepDecision, ScoreDecision


@dataclass
class PlayerResponse:
    """Wrapper for player decisions with metadata."""

    decision: KeepDecision | ScoreDecision
    raw_response: str | None = None  # For LLM players - the raw text response
    response_time_ms: float | None = None  # Response latency
    tokens_used: int | None = None  # For LLM players
    retry_count: int = 0  # How many retries were needed
    # Full conversation trajectory: list of {"role": str, "content": str}
    conversation: list[dict[str, str]] = field(default_factory=list)


class Player(ABC):
    """Abstract base class for Yahtzee players."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the player's name/identifier."""
        ...

    @abstractmethod
    async def decide(self, state: GameState, can_reroll: bool) -> PlayerResponse:
        """Make a decision given the current game state.

        Args:
            state: Current game state including dice, scorecard, turn info
            can_reroll: Whether the player can choose to reroll (False on 3rd roll)

        Returns:
            PlayerResponse containing either:
            - KeepDecision: Which dice to keep (if can_reroll is True and player wants to reroll)
            - ScoreDecision: Which category to score in

        Note:
            Even if can_reroll is True, the player may choose to score immediately
            by returning a ScoreDecision.
        """
        ...

    async def on_game_start(self, game_seed: int) -> None:
        """Called when a new game starts. Override for setup logic."""
        pass

    async def on_game_end(self, final_score: int) -> None:
        """Called when a game ends. Override for cleanup logic."""
        pass
