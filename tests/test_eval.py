"""Tests for the evaluation runner."""

import pytest

from yahtzee_eval.eval import EvalConfig, EvalRunner, compute_metrics
from yahtzee_eval.game import Dice, GameState, Scorecard, TurnState
from yahtzee_eval.players import RandomPlayer


class TestRandomPlayer:
    @pytest.mark.asyncio
    async def test_random_player_makes_decisions(self):
        player = RandomPlayer(seed=42)

        state = GameState(
            turn_number=1,
            turn_state=TurnState(roll_number=1, current_dice=Dice((1, 2, 3, 4, 5))),
            scorecard=Scorecard(),
        )

        response = await player.decide(state, can_reroll=True)
        assert response.decision is not None


class TestEvalRunner:
    @pytest.mark.asyncio
    async def test_play_single_game(self):
        player = RandomPlayer(seed=42)
        config = EvalConfig(num_games=1, base_seed=42)
        runner = EvalRunner(config)

        record = await runner.play_single_game(player, game_index=0)

        assert record.completed
        assert record.final_score is not None
        assert record.final_score > 0
        assert len(record.moves) > 0

    @pytest.mark.asyncio
    async def test_run_evaluation(self):
        player = RandomPlayer(seed=42)
        config = EvalConfig(num_games=5, base_seed=42)
        runner = EvalRunner(config)

        records = await runner.run_evaluation(player)

        assert len(records) == 5
        assert all(r.completed for r in records)
        assert all(r.final_score is not None for r in records)


class TestMetrics:
    @pytest.mark.asyncio
    async def test_compute_metrics(self):
        player = RandomPlayer(seed=42)
        config = EvalConfig(num_games=10, base_seed=42)
        runner = EvalRunner(config)

        records = await runner.run_evaluation(player)
        metrics = compute_metrics(records)

        assert metrics.player_name == "random"
        assert metrics.num_games == 10
        assert metrics.games_completed == 10
        assert metrics.completion_rate == 1.0
        assert metrics.final_score_mean > 0
        assert metrics.invalid_move_rate == 0.0
