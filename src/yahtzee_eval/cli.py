"""CLI for Yahtzee LLM evaluation."""

import asyncio
import secrets
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TaskProgressColumn,
)
from rich.table import Table

from yahtzee_eval.eval import EvalConfig, EvalResults, EvalRunner, compare_players
from yahtzee_eval.players import LLMConfig, LLMPlayer, RandomPlayer

console = Console()


@click.group()
def cli() -> None:
    """Yahtzee LLM Evaluation Framework."""
    pass


@cli.command()
@click.option(
    "--models",
    "-m",
    required=True,
    help="Comma-separated list of model names (e.g., 'anthropic/claude-3.5-sonnet,openai/gpt-4o')",
)
@click.option(
    "--games",
    "-g",
    default=10,
    help="Number of games per model",
)
@click.option(
    "--seed",
    "-s",
    default=42,
    help="Base random seed for reproducibility",
)
@click.option(
    "--output",
    "-o",
    default=None,
    help="Output file path (default: results/<random_hash>.json)",
)
@click.option(
    "--include-random/--no-include-random",
    default=True,
    help="Include random baseline player",
)
@click.option(
    "--max-concurrent",
    default=5,
    help="Maximum concurrent games",
)
@click.option(
    "--temperature",
    default=0.0,
    help="LLM temperature (default: 0.0)",
)
@click.option(
    "--timeout",
    default=30.0,
    help="LLM request timeout in seconds (default: 30.0)",
)
@click.option(
    "--max-retries",
    default=2,
    help="Maximum retries for invalid LLM responses (default: 2)",
)
@click.option(
    "--base-url",
    default="https://openrouter.ai/api/v1",
    help="LLM API base URL (default: OpenRouter)",
)
def run(
    models: str,
    games: int,
    seed: int,
    output: str | None,
    include_random: bool,
    max_concurrent: int,
    temperature: float,
    timeout: float,
    max_retries: int,
    base_url: str,
) -> None:
    """Run evaluation on specified models."""
    # Generate unique run ID if no output specified
    if output is None:
        run_id = secrets.token_hex(4)  # 32 bits = 8 hex chars
        output = f"results/{run_id}.json"

    model_list = [m.strip() for m in models.split(",")]

    console.print(
        Panel(
            f"[bold]Yahtzee LLM Evaluation[/bold]\n\n"
            f"Models: {', '.join(model_list)}\n"
            f"Games per model: {games}\n"
            f"Seed: {seed}\n"
            f"Include random baseline: {include_random}\n"
            f"Output: {output}",
            title="Configuration",
        )
    )

    async def run_eval() -> EvalResults:
        config = EvalConfig(
            num_games=games,
            base_seed=seed,
            max_concurrent=max_concurrent,
        )
        runner = EvalRunner(config)

        all_results = {}

        # Create players
        players = []

        if include_random:
            players.append(RandomPlayer(seed=seed))

        for model in model_list:
            try:
                llm_config = LLMConfig(
                    model=model,
                    base_url=base_url,
                    max_retries=max_retries,
                    temperature=temperature,
                    timeout=timeout,
                )
                players.append(LLMPlayer(llm_config))
            except ValueError as e:
                console.print(f"[red]Error creating player for {model}: {e}[/red]")
                return None

        # Run evaluations (progress is per-turn, 13 turns per game)
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            for player in players:
                total_turns = games * 13
                task_id = progress.add_task(
                    f"[cyan]{player.name}",
                    total=total_turns,
                )

                async def update_progress(completed: int, total: int) -> None:
                    progress.update(task_id, completed=completed)

                records = await runner.run_evaluation(player, update_progress)
                all_results[player.name] = records

                # Mark complete
                progress.update(task_id, completed=total_turns)

                # Close LLM player client if applicable
                if isinstance(player, LLMPlayer):
                    await player.close()

        return EvalResults.create(
            base_seed=seed,
            num_games=games,
            results=all_results,
        )

    results = asyncio.run(run_eval())

    if results is None:
        console.print("[red]Evaluation failed[/red]")
        return

    # Save results
    results.save(output)
    console.print(f"\n[green]Results saved to {output}[/green]\n")

    # Display summary
    _display_results(results)


@cli.command()
@click.argument("results_file", type=click.Path(exists=True))
def show(results_file: str) -> None:
    """Display results from a previous evaluation."""
    results = EvalResults.load(results_file)
    _display_results(results)


@cli.command()
@click.argument("results_dir", type=click.Path(exists=True))
def leaderboard(results_dir: str) -> None:
    """Show aggregate leaderboard from multiple result files."""
    results_path = Path(results_dir)
    result_files = list(results_path.glob("*.json"))

    if not result_files:
        console.print(f"[red]No result files found in {results_dir}[/red]")
        return

    # Aggregate metrics across all files
    all_metrics: dict[str, list] = {}

    for file in result_files:
        try:
            results = EvalResults.load(file)
            for player, metrics in results.player_metrics.items():
                if player not in all_metrics:
                    all_metrics[player] = []
                all_metrics[player].append(metrics)
        except Exception as e:
            console.print(f"[yellow]Warning: Could not load {file}: {e}[/yellow]")

    # Compute aggregates
    table = Table(title="Yahtzee Eval Leaderboard (Aggregated)")
    table.add_column("Rank", style="cyan")
    table.add_column("Model", style="bold")
    table.add_column("Avg Score", justify="right")
    table.add_column("Games", justify="right")
    table.add_column("Completion", justify="right")
    table.add_column("Error Rate", justify="right")

    aggregated = []
    for player, metrics_list in all_metrics.items():
        total_games = sum(m.games_completed for m in metrics_list)
        if total_games == 0:
            continue

        # Weighted average by games completed
        weighted_score = (
            sum(m.final_score_mean * m.games_completed for m in metrics_list)
            / total_games
        )

        total_attempts = sum(m.num_games for m in metrics_list)
        completion = total_games / total_attempts if total_attempts > 0 else 0

        total_moves = sum(m.num_games * 13 * 3 for m in metrics_list)  # Approximate
        total_errors = sum(
            int(m.invalid_move_rate * m.num_games * 13 * 3) for m in metrics_list
        )
        error_rate = total_errors / total_moves if total_moves > 0 else 0

        aggregated.append(
            {
                "player": player,
                "avg_score": weighted_score,
                "games": total_games,
                "completion": completion,
                "error_rate": error_rate,
            }
        )

    # Sort by average score
    aggregated.sort(key=lambda x: x["avg_score"], reverse=True)

    for rank, entry in enumerate(aggregated, 1):
        table.add_row(
            str(rank),
            entry["player"],
            f"{entry['avg_score']:.1f}",
            str(entry["games"]),
            f"{entry['completion']:.1%}",
            f"{entry['error_rate']:.1%}",
        )

    console.print(table)


def _display_results(results: EvalResults) -> None:
    """Display evaluation results in a rich table."""
    ranked = compare_players(results.player_results)

    # Summary table
    table = Table(title="Yahtzee Eval Results")
    table.add_column("Rank", style="cyan")
    table.add_column("Model", style="bold")
    table.add_column("Avg Score", justify="right")
    table.add_column("Std Dev", justify="right")
    table.add_column("Min-Max", justify="right")
    table.add_column("Completion", justify="right")
    table.add_column("Error Rate", justify="right")
    table.add_column("Tokens", justify="right")

    for rank, (player, metrics) in enumerate(ranked, 1):
        table.add_row(
            str(rank),
            player,
            f"{metrics.final_score_mean:.1f}",
            f"{metrics.final_score_std:.1f}",
            f"{metrics.final_score_min}-{metrics.final_score_max}",
            f"{metrics.completion_rate:.1%}",
            f"{metrics.invalid_move_rate:.1%}",
            f"{metrics.total_tokens:,}" if metrics.total_tokens else "N/A",
        )

    console.print(table)

    # Score distribution
    console.print("\n[bold]Score Distribution:[/bold]")
    for player, metrics in ranked:
        if metrics.score_distribution:
            dist_str = ", ".join(
                f"{bucket}: {count}"
                for bucket, count in sorted(metrics.score_distribution.items())
            )
            console.print(f"  {player}: {dist_str}")


if __name__ == "__main__":
    cli()
