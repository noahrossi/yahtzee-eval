import random

from yahtzee_eval.game.types import (
    Category,
    GameState,
    KeepDecision,
    ScoreDecision,
)

from .base import Player, PlayerResponse


class RandomPlayer(Player):
    """A player that makes random valid moves.

    Useful as a baseline to ensure LLMs are at least better than random.
    """

    def __init__(self, seed: int | None = None):
        """Initialize random player.

        Args:
            seed: Optional seed for reproducibility
        """
        self.rng = random.Random(seed)
        self._name = "random"

    @property
    def name(self) -> str:
        return self._name

    async def decide(self, state: GameState, can_reroll: bool) -> PlayerResponse:
        """Make a random valid decision."""
        available = state.scorecard.available_categories()

        if can_reroll:
            # 50% chance to reroll vs score
            if self.rng.random() < 0.5:
                # Random keep decision
                keep = tuple(self.rng.choice([True, False]) for _ in range(5))
                return PlayerResponse(decision=KeepDecision(keep=keep))

        # Score in a random available category
        category = self.rng.choice(available)
        return PlayerResponse(decision=ScoreDecision(category=category))
