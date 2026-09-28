"""
RAG orchestration: ingestion pipeline and query answering.
"""

import os

from google import genai

from src.config import Settings
from src.db import MongoVectorStore
from src.embeddings import embed_texts
from src.logging_setup import get_logger
from src.parser import chunk_text, extract_text_from_file, hash_file

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = (".txt", ".docx", ".pdf")


def ingest_directory(
    client: genai.Client,
    store: MongoVectorStore,
    settings: Settings,
    data_dir: str,
    owner_id: str,
) -> None:
    """
    Process every supported file in data_dir for one owner.

    Skips files whose content hash matches what's already stored (no
    wasted API calls on an unchanged file), and replaces stale chunks
    when a file has changed instead of appending duplicates.
    """
    logger.info("Starting ingestion for owner=%s from %s", owner_id, data_dir)

    for file_name in os.listdir(data_dir):
        if not file_name.endswith(SUPPORTED_EXTENSIONS):
            continue

        file_path = os.path.join(data_dir, file_name)
        current_hash = hash_file(file_path)
        stored_hash = store.get_file_hash(owner_id, file_name)

        if current_hash == stored_hash:
            logger.info("Skipping %s — unchanged since last ingest", file_name)
            continue

        logger.info("Parsing %s", file_name)
        raw_text = extract_text_from_file(file_path)
        chunks = chunk_text(
            raw_text, settings.chunk_size_words, settings.chunk_overlap_words
        )
        if not chunks:
            logger.warning("No extractable text in %s — skipping", file_name)
            continue

        vectors = embed_texts(client, settings, chunks, task_type="RETRIEVAL_DOCUMENT")

        records = [
            {
                "owner_id": owner_id,
                "source_file": file_name,
                "file_hash": current_hash,
                "chunk_id": idx,
                "text": chunk,
                "embedding": vector,
            }
            for idx, (chunk, vector) in enumerate(zip(chunks, vectors))
        ]

        store.replace_file_chunks(owner_id, file_name, records)
        logger.info("Inserted %d chunk(s) from %s", len(records), file_name)


def ask_question(
    client: genai.Client,
    store: MongoVectorStore,
    settings: Settings,
    owner_id: str,
    query: str,
    result_limit: int = 6,
    debug: bool = False,
) -> str:
    """Embed the query, retrieve context scoped to owner_id, and generate an answer."""
    query_vectors = embed_texts(client, settings, [query], task_type="RETRIEVAL_QUERY")
    results = store.vector_search(owner_id, query_vectors[0], limit=result_limit)

    if debug:
        if not results:
            logger.info("DEBUG: vector_search returned 0 chunks for owner=%s", owner_id)
        for i, r in enumerate(results):
            preview = r["text"][:120].replace("\n", " ")
            logger.info(
                "DEBUG: chunk %d | score=%.4f | source=%s | %s...",
                i + 1, r["score"], r["source_file"], preview,
            )

    if not results:
        return "I cannot find this information in the provided files."

    relevant = [r for r in results if r["score"] >= settings.min_relevance_score]
    if not relevant:
        if debug:
            logger.info(
                "DEBUG: all %d chunk(s) below min_relevance_score=%.2f",
                len(results), settings.min_relevance_score,
            )
        return "I cannot find this information in the provided files."

    context_str = "\n\n".join(
        f"[Source: {r['source_file']} | relevance: {r['score']:.2f}]\n{r['text']}"
        for r in relevant
    )
    prompt = f"""You are answering a question using the context chunks below, which may come
from different parts of one or more documents. Synthesize information across
multiple chunks if needed — the answer doesn't have to sit in a single chunk.

Only use facts present in the context. If, after considering all chunks
together, the context truly does not contain the answer, reply exactly with:
'I cannot find this information in the provided files.'

[Context]
{context_str}

[Question]
{query}
"""

    response = client.models.generate_content(
        model=settings.generation_model, contents=prompt
    )
    return response.text