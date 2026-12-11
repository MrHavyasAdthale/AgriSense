"""Runtime settings, read from environment variables (or a .env file).

Secrets never live in source code (spec N7).
"""
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # .env in the repo root or backend/ (later wins); Docker passes the same values as environment variables.
    model_config = SettingsConfigDict(env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://agrisense:agrisense@localhost:5432/agrisense"

    mqtt_enabled: bool = False
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883

    chroma_host: str = "localhost"
    chroma_port: int = 8000
    # Folder of a local ChromaDB (e.g. ../data/chroma). When set it is used instead of the Chroma server.
    chroma_path: Path | None = None
    # Load the embedding models and the index at startup (in the background) so the first search is fast.
    knowledge_warmup: bool = False

    # Groq free tier for Phase 5 answers. Empty = answers fall back to showing sourced chunks.
    groq_api_key: SecretStr | None = None

    # F8 Demo Control Panel endpoints. Set DEMO_MODE=false for anything but a demo.
    demo_mode: bool = True

    config_dir: Path = BACKEND_DIR / "config"
    upload_dir: Path = BACKEND_DIR / "uploads"


@lru_cache
def get_settings() -> Settings:
    return Settings()
