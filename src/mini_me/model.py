"""The one place that connects to a model. Swap models here or in .env, nowhere else."""

from openai import DefaultAsyncHttpxClient
from pydantic_ai.models import Model
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider

from mini_me.config import Settings


def get_model(settings: Settings) -> Model:
    """Return the chat model. Settings has already refused anything that isn't local."""
    # Proxies and redirects could carry messages off this machine, so both are off.
    client = DefaultAsyncHttpxClient(trust_env=False, follow_redirects=False)
    provider = OllamaProvider(base_url=f"{settings.ollama_base_url}/v1", http_client=client)
    return OllamaModel(settings.chat_model, provider=provider)
