"""
Centralized configuration.

Why this file exists: scattering os.getenv() calls across the codebase
means a missing env var only fails deep inside a request, with a
confusing error. Loading and validating everything here means the app
fails fast, at startup, with a clear message.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    mongo_uri: str
    db_name: str = "rag-app"
    collection_name: str = "test"
    vector_index_name: str = "autoembed_index"
    min_relevance_score: float = 0.65
    embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = 768
    generation_model: str = "gemini-3.5-flash-lite"
    chunk_size_words: int = 400
    chunk_overlap_words: int = 60


def load_settings() -> Settings:
    """Read required env vars and fail immediately if any are missing."""
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    mongo_uri = os.getenv("MONGO_URI")

    missing = [
        name
        for name, value in [
            ("GEMINI_API_KEY", gemini_api_key),
            ("MONGO_URI", mongo_uri),
        ]
        if not value
    ]
    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Check your .env file against .env.example."
        )

    return Settings(gemini_api_key=gemini_api_key, mongo_uri=mongo_uri)
