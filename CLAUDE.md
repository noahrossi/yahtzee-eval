# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
uv sync

# Install with dev dependencies
uv sync --extra dev

# Run all tests
uv run pytest

# Run a single test file
uv run pytest tests/test_game.py

# Run a specific test
uv run pytest tests/test_game.py::TestScoring::test_yahtzee -v

# Run the CLI
uv run yahtzee-eval run --models "anthropic/claude-3.5-sonnet" --games 10

# View results
uv run yahtzee-eval show results/<hash>.json
```

## Architecture

This is an LLM evaluation framework that tests how well LLMs play Yahtzee.

### Core Modules

**`game/`** - Yahtzee game engine with deterministic seeding
- `types.py`: Core dataclasses (Dice, Scorecard, GameState, KeepDecision, ScoreDecision)
- `scoring.py`: All 13 category scoring functions
- `engine.py`: YahtzeeGame class with seeded RNG for reproducible dice rolls

**`players/`** - Player implementations
- `base.py`: Abstract Player class with `async decide(state, can_reroll) -> PlayerResponse`
- `llm.py`: LLMPlayer using OpenRouter API with retry logic and conversation tracking
- `random_player.py`: Random baseline for comparison
- `optimal.py`: Stub interface for future optimal play oracle

**`eval/`** - Evaluation orchestration
- `runner.py`: EvalRunner with async parallel game execution, progress callbacks per turn
- `metrics.py`: Computes final_score_mean, completion_rate, invalid_move_rate, etc.
- `results.py`: JSON serialization including full conversation trajectories

**`prompts/`** - LLM prompt construction
- `templates.py`: SYSTEM_PROMPT with Yahtzee rules, build_move_prompt() for game state

**`cli.py`** - Click CLI with Rich output

### Key Design Patterns

- **Deterministic seeding**: Games use seeded RNG so all models face identical dice sequences
- **Turn-based progress**: Progress callbacks fire after each of 13 turns (not per game)
- **Conversation logging**: Full LLM conversation trajectory stored in results JSON
- **Retry with feedback**: Invalid LLM responses get error feedback and up to 2 retries

### Environment

Requires `OPENROUTER_API_KEY` environment variable for LLM evaluation.
