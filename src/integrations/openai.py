"""Opt-in OpenAI client using the existing bounded private worker protocol."""

from collections.abc import Mapping, Sequence
import os
import sys

from .gemini import GeminiClient


class OpenAIClient(GeminiClient):
    """Reuse the five-second process supervisor with the OpenAI worker."""

    def __init__(self, api_key: str, *, worker_command: Sequence[str] | None = None) -> None:
        super().__init__(api_key, worker_command=worker_command or (
            sys.executable, "-m", "src.integrations.openai_worker",
        ))


def configured_client(environment: Mapping[str, str] | None = None) -> OpenAIClient | None:
    """Read only the application environment after explicit enablement."""
    environment = os.environ if environment is None else environment
    if environment.get("LAB_BOOKING_AI_ENABLED") != "1":
        return None
    api_key = environment.get("OPENAI_API_KEY", "").strip()
    return OpenAIClient(api_key) if api_key else None
