"""Settings, and the rule that messages only ever go to local Ollama."""

from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
CLOUD_WARNING = "WARNING: ALLOW_CLOUD=true. Your messages may leave this machine."


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://localhost:11434"
    chat_model: str = "gemma4:12b"
    embed_model: str = "embeddinggemma"
    context_length: int = Field(default=8192, gt=0)
    allow_cloud: bool = False
    private_dir: Path = Path("private")

    @field_validator("ollama_base_url")
    @classmethod
    def strip_api_suffix(cls, url: str) -> str:
        """Store the server root. Callers add /v1 (chat) or /api (embeddings)."""
        return url.rstrip("/").removesuffix("/v1")

    @model_validator(mode="after")
    def require_local(self) -> "Settings":
        parts = urlsplit(self.ollama_base_url)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError("OLLAMA_BASE_URL must be a full http:// or https:// URL")
        if self.allow_cloud:
            return self
        if parts.hostname not in LOCAL_HOSTS:
            raise ValueError("OLLAMA_BASE_URL is not on this machine")
        for tag in (self.chat_model, self.embed_model):
            if "cloud" in tag.lower():
                raise ValueError(f"{tag!r} is a cloud model")
        return self
