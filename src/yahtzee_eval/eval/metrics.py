"""Metrics computation for evaluation results."""

import statistics
from collections import Counter
from dataclasses import dataclass

from .runner import GameRecord


@dataclass
class EvalMetrics:
    """Computed metrics for an evaluation run."""

    # Basic stats
    player_name: str
    num_games: int
    games_completed: int
    completion_rate: float

    # Score metrics
    final_score_mean: float
    final_score_std: float
    final_score_min: int
    final_score_max: int

    # Error metrics
    invalid_move_rate: float
    retry_rate: float
    total_retries: int

    # Performance metrics
    avg_response_time_ms: float
    total_tokens: int
    avg_tokens_per_game: float

    # Detailed breakdowns
    error_types: dict[str, int]
    score_distribution: dict[str, int]  # Buckets: <100, 100-150, 150-200, etc.

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "player_name": self.player_name,
            "num_games": self.num_games,
            "games_completed": self.games_completed,
            "completion_rate": self.completion_rate,
            "final_score_mean": self.final_score_mean,
            "final_score_std": self.final_score_std,
            "final_score_min": self.final_score_min,
            "final_score_max": self.final_score_max,
            "invalid_move_rate": self.invalid_move_rate,
            "retry_rate": self.retry_rate,
            "total_retries": self.total_retries,
            "avg_response_time_ms": self.avg_response_time_ms,
            "total_tokens": self.total_tokens,
            "avg_tokens_per_game": self.avg_tokens_per_game,
            "error_types": self.error_types,
            "score_distribution": self.score_distribution,
        }


def _score_bucket(score: int) -> str:
    """Categorize score into a bucket."""
    if score < 100:
        return "<100"
    elif score < 150:
        return "100-149"
    elif score < 200:
        return "150-199"
    elif score < 250:
        return "200-249"
    elif score < 300:
        return "250-299"
    else:
        return "300+"


def compute_metrics(records: list[GameRecord]) -> EvalMetrics:
    """Compute evaluation metrics from game records.

    Args:
        records: List of completed game records

    Returns:
        Computed metrics
    """
    if not records:
        raise ValueError("No game records to compute metrics from")

    player_name = records[0].player_name
    num_games = len(records)

    # Separate completed vs failed games
    completed_games = [r for r in records if r.completed]
    games_completed = len(completed_games)
    completion_rate = games_completed / num_games if num_games > 0 else 0.0

    # Score metrics (only for completed games)
    if completed_games:
        scores = [r.final_score for r in completed_games if r.final_score is not None]
        if scores:
            final_score_mean = statistics.mean(scores)
            final_score_std = statistics.stdev(scores) if len(scores) > 1 else 0.0
            final_score_min = min(scores)
            final_score_max = max(scores)
        else:
            final_score_mean = 0.0
            final_score_std = 0.0
            final_score_min = 0
            final_score_max = 0
    else:
        final_score_mean = 0.0
        final_score_std = 0.0
        final_score_min = 0
        final_score_max = 0

    # Error metrics
    total_moves = sum(len(r.moves) for r in records)
    total_invalid = sum(r.invalid_move_count for r in records)
    invalid_move_rate = total_invalid / total_moves if total_moves > 0 else 0.0

    total_retries = sum(r.total_retries for r in records)
    retry_rate = total_retries / total_moves if total_moves > 0 else 0.0

    # Performance metrics
    total_time = sum(r.total_time_ms for r in records)
    avg_response_time = total_time / total_moves if total_moves > 0 else 0.0

    total_tokens = sum(r.total_tokens for r in records)
    avg_tokens_per_game = total_tokens / num_games if num_games > 0 else 0.0

    # Error type breakdown
    error_types: Counter[str] = Counter()
    for record in records:
        for move in record.moves:
            if move.error:
                # Extract error type from message
                if "already used" in move.error.lower():
                    error_types["category_already_used"] += 1
                elif "invalid json" in move.error.lower():
                    error_types["invalid_json"] += 1
                elif "cannot reroll" in move.error.lower():
                    error_types["invalid_reroll"] += 1
                else:
                    error_types["other"] += 1

    # Score distribution
    score_dist: Counter[str] = Counter()
    for record in completed_games:
        if record.final_score is not None:
            bucket = _score_bucket(record.final_score)
            score_dist[bucket] += 1

    return EvalMetrics(
        player_name=player_name,
        num_games=num_games,
        games_completed=games_completed,
        completion_rate=completion_rate,
        final_score_mean=final_score_mean,
        final_score_std=final_score_std,
        final_score_min=final_score_min,
        final_score_max=final_score_max,
        invalid_move_rate=invalid_move_rate,
        retry_rate=retry_rate,
        total_retries=total_retries,
        avg_response_time_ms=avg_response_time,
        total_tokens=total_tokens,
        avg_tokens_per_game=avg_tokens_per_game,
        error_types=dict(error_types),
        score_distribution=dict(score_dist),
    )


def compare_players(
    results: dict[str, list[GameRecord]],
) -> list[tuple[str, EvalMetrics]]:
    """Compute and rank metrics for multiple players.

    Args:
        results: Dictionary mapping player names to their game records

    Returns:
        List of (player_name, metrics) tuples, sorted by mean score descending
    """
    metrics_list = []
    for player_name, records in results.items():
        metrics = compute_metrics(records)
        metrics_list.append((player_name, metrics))

    # Sort by mean score (descending)
    metrics_list.sort(key=lambda x: x[1].final_score_mean, reverse=True)

    return metrics_list
