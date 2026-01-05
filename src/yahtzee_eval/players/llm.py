import json
import os
import time
from dataclasses import dataclass

import httpx

from yahtzee_eval.game.types import (
    Category,
    GameState,
    KeepDecision,
    ScoreDecision,
)
from yahtzee_eval.prompts.templates import (
    SYSTEM_PROMPT,
    build_error_feedback,
    build_move_prompt,
)

from .base import Player, PlayerResponse


class LLMParseError(Exception):
    """Raised when LLM response cannot be parsed."""

    def __init__(self, message: str, raw_response: str):
        self.message = message
        self.raw_response = raw_response
        super().__init__(message)


class LLMValidationError(Exception):
    """Raised when LLM response is parseable but invalid."""

    def __init__(self, message: str, raw_response: str):
        self.message = message
        self.raw_response = raw_response
        super().__init__(message)


@dataclass
class LLMConfig:
    """Configuration for LLM player."""

    model: str
    api_key: str | None = None
    base_url: str = "https://openrouter.ai/api/v1"
    max_retries: int = 2
    temperature: float = 0.0
    timeout: float = 30.0

    def __post_init__(self) -> None:
        if self.api_key is None:
            self.api_key = os.environ.get("OPENROUTER_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenRouter API key required. Set OPENROUTER_API_KEY env var or pass api_key."
            )


class LLMPlayer(Player):
    """A player that uses an LLM via OpenRouter to make decisions."""

    def __init__(self, config: LLMConfig):
        """Initialize LLM player.

        Args:
            config: LLM configuration including model and API key
        """
        self.config = config
        self.client = httpx.AsyncClient(
            base_url=config.base_url,
            headers={
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
            },
            timeout=config.timeout,
        )

        # Track stats for this player
        self.total_tokens = 0
        self.total_requests = 0
        self.total_retries = 0

    @property
    def name(self) -> str:
        return self.config.model

    async def _call_llm(self, messages: list[dict]) -> tuple[str, int, float]:
        """Make a single LLM API call.

        Args:
            messages: Chat messages to send

        Returns:
            Tuple of (response_text, tokens_used, response_time_ms)
        """
        start_time = time.perf_counter()

        response = await self.client.post(
            "/chat/completions",
            json={
                "model": self.config.model,
                "messages": messages,
                "temperature": self.config.temperature,
            },
        )
        response.raise_for_status()

        elapsed_ms = (time.perf_counter() - start_time) * 1000

        data = response.json()
        content = data["choices"][0]["message"]["content"]
        tokens = data.get("usage", {}).get("total_tokens", 0)

        self.total_tokens += tokens
        self.total_requests += 1

        return content, tokens, elapsed_ms

    def _parse_response(
        self, raw_response: str, can_reroll: bool, available_categories: list[Category]
    ) -> KeepDecision | ScoreDecision:
        """Parse and validate LLM response.

        Args:
            raw_response: Raw text from LLM
            can_reroll: Whether rerolling is allowed
            available_categories: Categories that can still be scored

        Returns:
            Parsed decision

        Raises:
            LLMParseError: If response cannot be parsed as JSON
            LLMValidationError: If response is invalid for current game state
        """
        # Try to extract JSON from response (handle markdown code blocks)
        text = raw_response.strip()
        if text.startswith("```"):
            # Remove markdown code block
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
            text = text.strip()

        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMParseError(f"Invalid JSON: {e}", raw_response)

        if not isinstance(data, dict):
            raise LLMParseError("Response must be a JSON object", raw_response)

        action = data.get("action")
        if action not in ("keep", "score"):
            raise LLMParseError(
                f"action must be 'keep' or 'score', got '{action}'", raw_response
            )

        if action == "keep":
            if not can_reroll:
                raise LLMValidationError(
                    "Cannot reroll - this is your final roll", raw_response
                )

            keep = data.get("keep")
            if not isinstance(keep, list) or len(keep) != 5:
                raise LLMParseError("keep must be a list of 5 booleans", raw_response)

            if not all(isinstance(k, bool) for k in keep):
                raise LLMParseError("keep values must be true or false", raw_response)

            return KeepDecision(keep=tuple(keep))

        else:  # action == "score"
            category_str = data.get("category")
            if not category_str:
                raise LLMParseError(
                    "score action requires 'category' field", raw_response
                )

            # Try to match category
            try:
                category = Category(category_str.lower())
            except ValueError:
                valid = [c.value for c in Category]
                raise LLMValidationError(
                    f"Invalid category '{category_str}'. Valid: {valid}", raw_response
                )

            if category not in available_categories:
                available = [c.value for c in available_categories]
                raise LLMValidationError(
                    f"Category '{category_str}' already used. Available: {available}",
                    raw_response,
                )

            return ScoreDecision(category=category)

    async def decide(self, state: GameState, can_reroll: bool) -> PlayerResponse:
        """Make a decision using the LLM.

        Includes retry logic with error feedback.
        """
        available = state.scorecard.available_categories()
        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_move_prompt(state, can_reroll)},
        ]

        last_error: str | None = None
        last_raw: str = ""
        total_tokens = 0
        total_time_ms = 0.0
        retries = 0

        for attempt in range(1 + self.config.max_retries):
            if attempt > 0:
                # Add error feedback for retry
                retries += 1
                self.total_retries += 1
                error_feedback = build_error_feedback(last_error, last_raw)
                messages.append(
                    {
                        "role": "user",
                        "content": build_move_prompt(state, can_reroll, error_feedback),
                    }
                )

            try:
                raw_response, tokens, elapsed_ms = await self._call_llm(messages)
                total_tokens += tokens
                total_time_ms += elapsed_ms
                last_raw = raw_response

                decision = self._parse_response(raw_response, can_reroll, available)

                # Add successful response to conversation for complete trajectory
                messages.append({"role": "assistant", "content": raw_response})

                return PlayerResponse(
                    decision=decision,
                    raw_response=raw_response,
                    response_time_ms=total_time_ms,
                    tokens_used=total_tokens,
                    retry_count=retries,
                    conversation=list(messages),  # Copy of full conversation
                )

            except (LLMParseError, LLMValidationError) as e:
                last_error = e.message
                last_raw = e.raw_response
                # Add assistant's invalid response to conversation
                messages.append({"role": "assistant", "content": e.raw_response})

        # All retries exhausted - still return conversation for debugging
        raise LLMValidationError(
            f"Failed after {self.config.max_retries} retries. Last error: {last_error}",
            last_raw,
        )

    async def close(self) -> None:
        """Close the HTTP client."""
        await self.client.aclose()
