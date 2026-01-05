"""Tests for the game engine."""

import pytest

from yahtzee_eval.game import (
    Category,
    Dice,
    KeepDecision,
    Scorecard,
    ScoreDecision,
    YahtzeeGame,
    calculate_score,
)


class TestDice:
    def test_valid_dice(self):
        dice = Dice((1, 2, 3, 4, 5))
        assert dice.values == (1, 2, 3, 4, 5)

    def test_invalid_dice_count(self):
        with pytest.raises(ValueError):
            Dice((1, 2, 3, 4))

    def test_invalid_dice_value(self):
        with pytest.raises(ValueError):
            Dice((1, 2, 3, 4, 7))

    def test_sorted_values(self):
        dice = Dice((5, 2, 4, 1, 3))
        assert dice.sorted_values() == (1, 2, 3, 4, 5)


class TestScoring:
    def test_ones(self):
        dice = Dice((1, 1, 3, 4, 5))
        assert calculate_score(dice, Category.ONES) == 2

    def test_sixes(self):
        dice = Dice((6, 6, 6, 4, 5))
        assert calculate_score(dice, Category.SIXES) == 18

    def test_three_of_a_kind(self):
        dice = Dice((3, 3, 3, 4, 5))
        assert calculate_score(dice, Category.THREE_OF_A_KIND) == 18

    def test_three_of_a_kind_no_match(self):
        dice = Dice((1, 2, 3, 4, 5))
        assert calculate_score(dice, Category.THREE_OF_A_KIND) == 0

    def test_four_of_a_kind(self):
        dice = Dice((4, 4, 4, 4, 5))
        assert calculate_score(dice, Category.FOUR_OF_A_KIND) == 21

    def test_full_house(self):
        dice = Dice((2, 2, 3, 3, 3))
        assert calculate_score(dice, Category.FULL_HOUSE) == 25

    def test_full_house_no_match(self):
        dice = Dice((1, 2, 3, 3, 3))
        assert calculate_score(dice, Category.FULL_HOUSE) == 0

    def test_small_straight(self):
        dice = Dice((1, 2, 3, 4, 6))
        assert calculate_score(dice, Category.SMALL_STRAIGHT) == 30

    def test_small_straight_middle(self):
        dice = Dice((1, 2, 3, 4, 5))
        assert calculate_score(dice, Category.SMALL_STRAIGHT) == 30

    def test_large_straight_low(self):
        dice = Dice((1, 2, 3, 4, 5))
        assert calculate_score(dice, Category.LARGE_STRAIGHT) == 40

    def test_large_straight_high(self):
        dice = Dice((2, 3, 4, 5, 6))
        assert calculate_score(dice, Category.LARGE_STRAIGHT) == 40

    def test_yahtzee(self):
        dice = Dice((5, 5, 5, 5, 5))
        assert calculate_score(dice, Category.YAHTZEE) == 50

    def test_yahtzee_no_match(self):
        dice = Dice((5, 5, 5, 5, 4))
        assert calculate_score(dice, Category.YAHTZEE) == 0

    def test_chance(self):
        dice = Dice((1, 2, 3, 4, 5))
        assert calculate_score(dice, Category.CHANCE) == 15


class TestScorecard:
    def test_available_categories(self):
        scorecard = Scorecard()
        assert len(scorecard.available_categories()) == 13

        scorecard.set_score(Category.ONES, 3)
        assert len(scorecard.available_categories()) == 12
        assert Category.ONES not in scorecard.available_categories()

    def test_upper_section_bonus(self):
        scorecard = Scorecard()
        # No bonus yet
        assert scorecard.upper_section_bonus() == 0

        # Set upper section to exactly 63
        scorecard.ones = 3
        scorecard.twos = 6
        scorecard.threes = 9
        scorecard.fours = 12
        scorecard.fives = 15
        scorecard.sixes = 18
        assert scorecard.upper_section_total() == 63
        assert scorecard.upper_section_bonus() == 35


class TestGameEngine:
    def test_new_game(self):
        game = YahtzeeGame.new_game(seed=42)
        state = game.get_state()
        assert state.turn_number == 1
        assert state.turn_state.roll_number == 1
        assert len(state.turn_state.current_dice.values) == 5

    def test_deterministic_seeding(self):
        game1 = YahtzeeGame.new_game(seed=42)
        game2 = YahtzeeGame.new_game(seed=42)

        # Same seed should produce same initial dice
        assert (
            game1.get_state().turn_state.current_dice
            == game2.get_state().turn_state.current_dice
        )

    def test_keep_decision(self):
        game = YahtzeeGame.new_game(seed=42)
        initial_dice = game.get_state().turn_state.current_dice.values

        # Keep first two dice
        game.apply_keep_decision(KeepDecision(keep=(True, True, False, False, False)))

        new_state = game.get_state()
        assert new_state.turn_state.roll_number == 2
        # First two dice should be unchanged
        assert new_state.turn_state.current_dice.values[0] == initial_dice[0]
        assert new_state.turn_state.current_dice.values[1] == initial_dice[1]

    def test_score_decision(self):
        game = YahtzeeGame.new_game(seed=42)

        # Score in chance (always valid)
        score = game.apply_score_decision(ScoreDecision(category=Category.CHANCE))

        assert score > 0
        assert game.get_state().turn_number == 2
        assert game.get_state().scorecard.is_category_used(Category.CHANCE)

    def test_complete_game(self):
        game = YahtzeeGame.new_game(seed=42)

        # Score in each category
        for category in Category:
            if not game.is_game_over():
                game.apply_score_decision(ScoreDecision(category=category))

        assert game.is_game_over()
        assert game.get_final_score() > 0
