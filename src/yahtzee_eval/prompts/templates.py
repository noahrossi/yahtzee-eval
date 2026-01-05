"""Prompt templates for LLM Yahtzee players."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from yahtzee_eval.game.types import GameState

# Set up Jinja environment
TEMPLATES_DIR = Path(__file__).parent / "templates"
_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR), trim_blocks=True, lstrip_blocks=True
)

# Load system prompt from markdown file
SYSTEM_PROMPT = (TEMPLATES_DIR / "system.md").read_text()

# Load move template
_move_template = _env.get_template("move.md.jinja")


def build_move_prompt(
    state: GameState, can_reroll: bool, error_feedback: str | None = None
) -> str:
    """Build the prompt for a single move decision.

    Args:
        state: Current game state
        can_reroll: Whether the player can still reroll
        error_feedback: Optional feedback from a previous invalid move attempt

    Returns:
        The formatted prompt string
    """
    state_dict = state.to_dict()

    return _move_template.render(
        turn_number=state_dict["turn_number"],
        roll_number=state_dict["roll_number"],
        current_dice=state_dict["current_dice"],
        available_categories=state_dict["available_categories"],
        current_score=state_dict["current_score"],
        upper_section_total=state_dict["upper_section_total"],
        upper_bonus_achieved=state_dict["upper_bonus_achieved"],
        scorecard=state_dict["scorecard"],
        can_reroll=can_reroll,
        error_feedback=error_feedback,
    )


def build_error_feedback(error_message: str, raw_response: str) -> str:
    """Build error feedback for retry attempts.

    Args:
        error_message: What went wrong
        raw_response: The invalid response that was given

    Returns:
        Formatted error feedback string
    """
    return f"{error_message}. Your response was: {raw_response[:200]}"
