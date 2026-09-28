"""
Embedding generation, with batching and retries.

Why: calling the embed API once per chunk in a tight loop is slow and
has no protection against a transient network blip or rate limit —
one failed call kills the whole ingestion run. This module batches
chunks into groups and retries each batch with exponential backoff.
"""

import time

from google import genai
from google.genai import types

from src.config import Settings
from src.logging_setup import get_logger

logger = get_logger(__name__)

MAX_RETRIES = 3
BATCH_SIZE = 20  # Gemini's embed_content accepts a list of contents per call.


def embed_texts(
    client: genai.Client,
    settings: Settings,
    texts: list[str],
    task_type: str,
) -> list[list[float]]:
    """
    Embed a list of texts in batches, retrying failed batches with
    exponential backoff. Returns vectors in the same order as `texts`.
    """
    all_vectors: list[list[float]] = []

    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        vectors = _embed_batch_with_retry(client, settings, batch, task_type)
        all_vectors.extend(vectors)

    return all_vectors


def _embed_batch_with_retry(
    client: genai.Client,
    settings: Settings,
    batch: list[str],
    task_type: str,
) -> list[list[float]]:
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.models.embed_content(
                model=settings.embedding_model,
                contents=batch,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=settings.embedding_dimensions,
                ),
            )
            return [e.values for e in response.embeddings]
        except Exception as error:  # Broad on purpose: network/API errors vary.
            last_error = error
            wait_seconds = 2**attempt  # 2s, 4s, 8s
            logger.warning(
                "Embedding batch failed (attempt %d/%d): %s — retrying in %ds",
                attempt,
                MAX_RETRIES,
                error,
                wait_seconds,
            )
            time.sleep(wait_seconds)

    raise RuntimeError(
        f"Embedding batch failed after {MAX_RETRIES} attempts"
    ) from last_error
