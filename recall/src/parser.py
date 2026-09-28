"""
Text extraction, chunking, and content hashing.

Two upgrades over a naive version:
1. Chunking respects paragraph boundaries instead of cutting mid-sentence
   at a fixed word count — this measurably improves retrieval quality
   because a chunk stays a coherent unit of meaning.
2. Each file gets a content hash, so the ingestion step (in rag.py) can
   detect "this file hasn't changed since last run" and skip re-embedding
   it, and detect "this file changed" and replace its old chunks.
"""

import hashlib
import os

import docx
import pypdf


def extract_text_from_file(file_path: str) -> str:
    """Read a .txt, .docx, or .pdf file and return its raw text."""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".txt":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    if ext == ".docx":
        doc = docx.Document(file_path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs)

    if ext == ".pdf":
        reader = pypdf.PdfReader(file_path)
        pages = []
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                pages.append(extracted)
        return "\n\n".join(pages)

    raise ValueError(f"Unsupported format: {ext}")


def hash_file(file_path: str) -> str:
    """Return a stable SHA-256 hash of a file's bytes, for change detection."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        # Read in chunks so large files don't get loaded into memory at once.
        for block in iter(lambda: f.read(8192), b""):
            hasher.update(block)
    return hasher.hexdigest()


def chunk_text(
    text: str, chunk_size_words: int = 400, overlap_words: int = 60
) -> list[str]:
    """
    Split text into overlapping chunks, breaking on paragraph boundaries
    where possible instead of an arbitrary word count.

    Strategy: accumulate whole paragraphs into a chunk until adding the
    next one would exceed chunk_size_words, then start a new chunk that
    repeats the last `overlap_words` words for context continuity.
    """
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return []

    chunks: list[str] = []
    current_words: list[str] = []

    for paragraph in paragraphs:
        paragraph_words = paragraph.split()

        # If a single paragraph alone exceeds the chunk size, split it by
        # words as a fallback — otherwise it would never fit anywhere.
        if len(paragraph_words) > chunk_size_words:
            if current_words:
                chunks.append(" ".join(current_words))
                current_words = []
            for i in range(0, len(paragraph_words), chunk_size_words - overlap_words):
                piece = paragraph_words[i : i + chunk_size_words]
                chunks.append(" ".join(piece))
            continue

        if len(current_words) + len(paragraph_words) > chunk_size_words:
            chunks.append(" ".join(current_words))
            # Carry the tail of the previous chunk forward for continuity.
            overlap = current_words[-overlap_words:] if overlap_words else []
            current_words = overlap + paragraph_words
        else:
            current_words.extend(paragraph_words)

    if current_words:
        chunks.append(" ".join(current_words))

    return chunks
