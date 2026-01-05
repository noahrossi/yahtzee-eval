"""Results serialization and loading."""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .metrics import EvalMetrics, compute_metrics
from .runner import GameRecord


@dataclass
class EvalResults:
    """Complete results from an evaluation run."""

    # Metadata
    timestamp: str
    base_seed: int
    num_games: int

    # Results per player
    player_results: dict[str, list[GameRecord]] = field(default_factory=dict)
    player_metrics: dict[str, EvalMetrics] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        base_seed: int,
        num_games: int,
        results: dict[str, list[GameRecord]],
    ) -> "EvalResults":
        """Create results from game records.

        Args:
            base_seed: Seed used for game generation
            num_games: Number of games per player
            results: Dictionary mapping player names to game records

        Returns:
            EvalResults instance with computed metrics
        """
        metrics = {
            player: compute_metrics(records)
            for player, records in results.items()
        }

        return cls(
            timestamp=datetime.now().isoformat(),
            base_seed=base_seed,
            num_games=num_games,
            player_results=results,
            player_metrics=metrics,
        )

    def save(self, path: str | Path) -> None:
        """Save results to a JSON file.

        Args:
            path: Path to save the results file
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "metadata": {
                "timestamp": self.timestamp,
                "base_seed": self.base_seed,
                "num_games": self.num_games,
            },
            "metrics": {
                player: metrics.to_dict()
                for player, metrics in self.player_metrics.items()
            },
            "games": {
                player: [r.to_dict() for r in records]
                for player, records in self.player_results.items()
            },
        }

        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: str | Path) -> "EvalResults":
        """Load results from a JSON file.

        Args:
            path: Path to the results file

        Returns:
            EvalResults instance
        """
        path = Path(path)

        with open(path) as f:
            data = json.load(f)

        # Reconstruct game records
        player_results = {}
        for player, games in data.get("games", {}).items():
            player_results[player] = [GameRecord.from_dict(g) for g in games]

        # Reconstruct metrics
        player_metrics = {}
        for player, metrics_data in data.get("metrics", {}).items():
            player_metrics[player] = EvalMetrics(**metrics_data)

        return cls(
            timestamp=data["metadata"]["timestamp"],
            base_seed=data["metadata"]["base_seed"],
            num_games=data["metadata"]["num_games"],
            player_results=player_results,
            player_metrics=player_metrics,
        )
