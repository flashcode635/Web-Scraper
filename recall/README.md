# RAG Engine (MongoDB Atlas + Gemini) — v2

Improved version of the original single-file plan, hardened for a small
multi-user deployment (~5 users).

## What changed vs. the original plan

| Issue | Fix |
| :--- | :--- |
| Re-running ingestion duplicated chunks | `db.py` hashes each file (`parser.hash_file`) and deletes+replaces that file's chunks instead of blindly inserting. Unchanged files are skipped entirely. |
| One embedding API call per chunk, no retry | `embeddings.py` batches chunks (20/call) and retries failed batches with exponential backoff. |
| Chunking cut mid-sentence at a fixed word count | `parser.chunk_text` now chunks on paragraph boundaries, only falling back to a word-count split for a single oversized paragraph. |
| No user isolation — everyone could retrieve everyone's documents | Every chunk is tagged `owner_id`; `vector_search` always filters on it via the `$vectorSearch` `filter` stage. Data lives under `data/<owner_id>/`. |
| `print()` only, no real logging | `logging_setup.py` gives timestamped, leveled logs used throughout. |
| Config scattered via `os.getenv()` | `config.py` loads and validates all env vars once, at startup, and fails with a clear message if anything's missing. |
| `.env` risk | `.gitignore` added; `.env.example` has no real values. |

## Setup

```python
python3 -m venv venv 
source venv/bin/activate
pip install -r requirements.txt
```

1. **MongoDB Atlas** — same as the original plan: create an M0 cluster,
   a `rag_db.knowledge_chunks` collection, and a Vector Search index
   named `vector_index` with this definition (unchanged, still a manual
   step in the Atlas UI — Atlas doesn't support creating vector indexes
   via the driver yet):

   ```json
   {
     "fields": [
       { "type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine" },
       { "type": "filter", "path": "owner_id" },
       { "type": "filter", "path": "source_file" }
     ]
   }
   ```

   Note the added `owner_id` filter field — required for the per-user
   isolation in `db.py` to actually use the index efficiently.

2. **Install deps**
   ```bash
   pip install -r requirements.txt
   cp .env.example .env   # then fill in real values
   ```

3. **Add documents** under `data/<owner_id>/`, e.g. `data/alice/policy.pdf`.

4. **Run**
   ```bash
   python main.py --owner alice --ingest
   python main.py --owner alice --query "What is the refund policy?"
   ```

## Still worth doing before real production use

These weren't in scope for this pass but are the next honest steps:
- **Hybrid search** (vector + `$text`) for exact terms/proper nouns — listed in the original roadmap, still valid.
- **Reranking** top-10 → top-3 with a cross-encoder before sending to Gemini.
- **Async/queue-based ingestion** if file volume grows past what a single synchronous loop comfortably handles.
- **Structured logging to a file or log aggregator** instead of stdout, once this runs somewhere other than a terminal.
