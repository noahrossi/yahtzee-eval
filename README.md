# Yahtzee LLM Evaluation

Evaluate how well LLMs can play Yahtzee. Tests strategic reasoning, rule compliance, and decision quality.

## Usage

Set your OpenRouter API key:

```bash
export OPENROUTER_API_KEY=your-key-here
```

Run an evaluation:

```bash
uv run yahtzee-eval run --models "anthropic/claude-3.5-sonnet,openai/gpt-4o" --games 20
```

Results are saved to `results/<random_hash>.json`.

View results:

```bash
uv run yahtzee-eval show results/a1b2c3d4.json
```

Aggregate leaderboard from multiple runs:

```bash
uv run yahtzee-eval leaderboard results/
```

## CLI Options

```
uv run yahtzee-eval run --help

Options:
  -m, --models TEXT          Comma-separated model names (required)
  -g, --games INTEGER        Number of games per model (default: 10)
  -s, --seed INTEGER         Random seed for reproducibility (default: 42)
  -o, --output TEXT          Output file path (default: results/<hash>.json)
  --include-random           Include random baseline (default: true)
  --max-concurrent INTEGER   Max parallel games (default: 5)
```

## Metrics

- **Final score**: Average Yahtzee score across games
- **Completion rate**: % of games finished without fatal errors
- **Retry rate**: % of moves requiring retry after error feedback (e.g. invalid json or rules violation)
- **Invalid move rate**: % of responses that were invalid JSON or rule violations, even after all retries are exhausted

## How It Works

1. Each game uses deterministic dice rolls (seeded RNG) so all models face identical situations
2. LLM receives full Yahtzee rules + current game state as JSON
3. LLM responds with either a keep decision (which dice to reroll) or score decision (which category)
4. Invalid responses get error feedback and up to 2 retries
5. Full conversation trajectories are logged for analysis

## Example Results

| Rank | Model               | Avg Score | Std Dev | Min-Max | Completion | Error Rate | Tokens  |
|------|---------------------|-----------|---------|---------|------------|------------|---------|
| 1    | openai/gpt-5-mini   | 202.2     | 43.5    | 149-304 | 100.0%     | 0.0%       | 720,864 |
| 2    | openai/gpt-4.1      | 162.2     | 38.9    | 111-224 | 100.0%     | 0.0%       | 304,484 |
| 3    | openai/gpt-4.1-mini | 140.9     | 38.1    | 82-188  | 100.0%     | 0.0%       | 363,396 |
| 4    | random              | 37.9      | 11.0    | 23-59   | 100.0%     | 0.0%       | N/A     |

For reference, [optimal play](http://yahtzee.org.uk/optimal_yahtzee_TV.pdf) is ~250, which I plan on
adding to this eval in the future (see roadmap below).

## Roadmap

- [ ] **Optimal play oracle** - Integrate Yahtzee optimal strategy tables to enable decision accuracy metrics
- [ ] **Decision replay viewer** - Single-page HTML app to step through games, view LLM reasoning, and compare decisions to optimal play
- [ ] **Regret analysis** - Compute expected value loss per decision, identify which game situations cause the biggest mistakes
- [ ] **Inspect framework port** - Reimplement as an [Inspect](https://inspect.ai-safety-institute.org.uk/) eval for broader compatibility

## Maintainers

Tests are in pytest and can be run with
```bash
uv run pytest
```
