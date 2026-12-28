"""Builds the agent, and checks that its prompt fits. The prompt itself comes from prompt.py."""

from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.settings import ModelSettings

# Far more than a chat reply needs, so it only stops a runaway one.
MAX_REPLY_TOKENS = 500


def build_agent(model: Model, prompt: str) -> Agent[None, str]:
    """Return an agent that writes replies. It has no tools, so it can only write text."""
    # Thinking made replies take 5 to 14 seconds instead of under one.
    settings = ModelSettings(thinking=False, max_tokens=MAX_REPLY_TOKENS)
    return Agent(model, instructions=prompt, model_settings=settings)


def estimate_tokens(text: str) -> int:
    """Guess the token count, erring high. Bytes are used because Hindi script needs more."""
    return len(text.encode()) // 3 + 1


def is_too_long(message: str, tokens_so_far: int, context_length: int) -> bool:
    """Whether Ollama may silently cut the prompt. `tokens_so_far` includes the prompt."""
    return tokens_so_far + estimate_tokens(message) + MAX_REPLY_TOKENS > context_length
