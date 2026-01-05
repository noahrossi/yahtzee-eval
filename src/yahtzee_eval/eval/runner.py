"""Evaluation runner with async parallelism."""

import asyncio
from dataclasses import asdict, dataclass, field
from typing import Any

from yahtzee_eval.game.engine import MoveValidationError, YahtzeeGame
from yahtzee_eval.game.types import (
    KeepDecision,
)
from yahtzee_eval.players.base import Player
from yahtzee_eval.players.llm import LLMValidationError


@dataclass
class MoveRecord:
    """Record of a single move in a game."""

    turn_number: int
    roll_number: int
    dice: list[int]
    available_categories: list[str]
    decision_type: str  # "keep" or "score"
    decision: dict  # The actual decision made
    score_achieved: int | None  # Only for score decisions
    raw_response: str | None
    response_time_ms: float | None
    tokens_used: int | None
    retry_count: int
    error: str | None = None
    # Full conversation trajectory: list of {"role": str, "content": str}
    conversation: list[dict[str, str]] = field(default_factory=list)


@dataclass
class GameRecord:
    """Record of a complete game."""

    game_index: int
    seed: int
    player_name: str
    moves: list[MoveRecord] = field(default_factory=list)
    final_score: int | None = None
    completed: bool = False
    error: str | None = None
    total_tokens: int = 0
    total_time_ms: float = 0.0
    total_retries: int = 0
    invalid_move_count: int = 0

    def to_dict(self) -> dict:
        """Convert this GameRecord to a dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "GameRecord":
        """Create a GameRecord from a dictionary."""
        moves = [MoveRecord(**m) for m in data.get("moves", [])]
        return cls(
            game_index=data["game_index"],
            seed=data["seed"],
            player_name=data["player_name"],
            moves=moves,
            final_score=data.get("final_score"),
            completed=data.get("completed", False),
            error=data.get("error"),
            total_tokens=data.get("total_tokens", 0),
            total_time_ms=data.get("total_time_ms", 0.0),
            total_retries=data.get("total_retries", 0),
            invalid_move_count=data.get("invalid_move_count", 0),
        )


@dataclass
class EvalConfig:
    """Configuration for an evaluation run."""

    num_games: int = 10
    base_seed: int = 42
    max_concurrent: int = 5  # Max parallel games


class EvalRunner:
    """Runs evaluation games with async parallelism."""

    def __init__(self, config: EvalConfig):
        self.config = config

    async def play_single_game(
        self,
        player: Player,
        game_index: int,
        turn_callback: Any | None = None,
    ) -> GameRecord:
        """Play a single game and record all moves.

        Args:
            player: The player to evaluate
            game_index: Index of this game (used for seeding)
            turn_callback: Optional async callback() called after each turn completes

        Returns:
            Complete record of the game
        """
        seed = self.config.base_seed + game_index
        game = YahtzeeGame.new_game(seed)

        record = GameRecord(
            game_index=game_index,
            seed=seed,
            player_name=player.name,
        )

        await player.on_game_start(seed)

        try:
            while not game.is_game_over():
                state = game.get_state()
                actions = game.get_available_actions()
                can_reroll = actions["can_reroll"]

                # Get player decision
                try:
                    response = await player.decide(state, can_reroll)
                except LLMValidationError as e:
                    # Player failed to provide valid response after retries
                    record.moves.append(
                        MoveRecord(
                            turn_number=state.turn_number,
                            roll_number=state.turn_state.roll_number,
                            dice=list(state.turn_state.current_dice.values),
                            available_categories=[
                                c.value for c in state.scorecard.available_categories()
                            ],
                            decision_type="error",
                            decision={},
                            score_achieved=None,
                            raw_response=e.raw_response,
                            response_time_ms=None,
                            tokens_used=None,
                            retry_count=0,
                            error=e.message,
                        )
                    )
                    record.invalid_move_count += 1
                    record.error = f"Invalid move: {e.message}"
                    break

                # Record the move
                decision = response.decision
                move_record = MoveRecord(
                    turn_number=state.turn_number,
                    roll_number=state.turn_state.roll_number,
                    dice=list(state.turn_state.current_dice.values),
                    available_categories=[
                        c.value for c in state.scorecard.available_categories()
                    ],
                    decision_type="keep"
                    if isinstance(decision, KeepDecision)
                    else "score",
                    decision=(
                        {"keep": list(decision.keep)}
                        if isinstance(decision, KeepDecision)
                        else {"category": decision.category.value}
                    ),
                    score_achieved=None,
                    raw_response=response.raw_response,
                    response_time_ms=response.response_time_ms,
                    tokens_used=response.tokens_used,
                    retry_count=response.retry_count,
                    conversation=response.conversation,
                )

                # Update stats
                record.total_retries += response.retry_count
                if response.tokens_used:
                    record.total_tokens += response.tokens_used
                if response.response_time_ms:
                    record.total_time_ms += response.response_time_ms

                # Apply the move
                try:
                    if isinstance(decision, KeepDecision):
                        game.apply_keep_decision(decision)
                    else:
                        score = game.apply_score_decision(decision)
                        move_record.score_achieved = score
                        # Turn completed - notify callback
                        if turn_callback:
                            await turn_callback()
                except MoveValidationError as e:
                    # This shouldn't happen if LLM player validates correctly
                    move_record.error = e.message
                    record.invalid_move_count += 1
                    record.error = f"Move validation failed: {e.message}"
                    record.moves.append(move_record)
                    break

                record.moves.append(move_record)

            # Game completed successfully
            if not record.error:
                record.final_score = game.get_final_score()
                record.completed = True

        except Exception as e:
            record.error = f"Unexpected error: {str(e)}"

        await player.on_game_end(record.final_score or 0)

        return record

    async def run_evaluation(
        self, player: Player, progress_callback: Any | None = None
    ) -> list[GameRecord]:
        """Run a full evaluation with multiple games.

        Args:
            player: The player to evaluate
            progress_callback: Optional async callback(completed, total) for progress.
                               Progress is reported per turn (13 turns per game).

        Returns:
            List of game records
        """
        semaphore = asyncio.Semaphore(self.config.max_concurrent)
        completed_turns = 0
        total_turns = self.config.num_games * 13  # 13 turns per game

        async def play_with_semaphore(game_index: int) -> GameRecord:
            nonlocal completed_turns

            async def on_turn_complete() -> None:
                nonlocal completed_turns
                completed_turns += 1
                if progress_callback:
                    await progress_callback(completed_turns, total_turns)

            async with semaphore:
                record = await self.play_single_game(
                    player, game_index, turn_callback=on_turn_complete
                )
                return record

        tasks = [play_with_semaphore(i) for i in range(self.config.num_games)]
        records = await asyncio.gather(*tasks)

        return list(records)

    async def run_comparison(
        self, players: list[Player], progress_callback: Any | None = None
    ) -> dict[str, list[GameRecord]]:
        """Run evaluation for multiple players.

        All players play the same games (same seeds) for fair comparison.

        Args:
            players: List of players to evaluate
            progress_callback: Optional async callback(player_name, completed, total)

        Returns:
            Dictionary mapping player names to their game records
        """
        results = {}

        for player in players:

            async def player_progress(completed: int, total: int) -> None:
                if progress_callback:
                    await progress_callback(player.name, completed, total)

            records = await self.run_evaluation(player, player_progress)
            results[player.name] = records

        return results
