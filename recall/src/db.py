"""
MongoDB connection and Vector Search queries.

Two upgrades over a naive version:
1. Dedup-safe ingestion: before inserting a file's chunks, we delete any
   existing chunks for that (source_file, owner_id) pair. Re-running
   ingestion no longer creates duplicate chunks.
2. Access control: every chunk is tagged with an `owner_id`, and
   vector_search always filters by it. Without this, any of the 5 users
   can retrieve any other user's documents — a real gap in a shared
   deployment, not just a nice-to-have.
"""

from pymongo import MongoClient
from pymongo.collection import Collection

from src.config import Settings
from src.logging_setup import get_logger

logger = get_logger(__name__)


class MongoVectorStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = MongoClient(settings.mongo_uri)
        self.db = self.client[settings.db_name]
        self.collection: Collection = self.db[settings.collection_name]
        self._ensure_indexes()

    def _ensure_indexes(self) -> None:
        """
        Non-vector index used for dedup lookups and deletes.
        (The vector index itself must still be created once, manually,
        in the Atlas UI or via the Atlas CLI — see README.)
        """
        self.collection.create_index([("source_file", 1), ("owner_id", 1)])

    def replace_file_chunks(self, owner_id: str, source_file: str, documents: list[dict]) -> None:
        """
        Atomically-enough replace: delete this file's existing chunks for
        this owner, then insert the new ones. Makes re-running ingestion
        on an unchanged or updated file safe instead of duplicating data.
        """
        deleted = self.collection.delete_many(
            {"owner_id": owner_id, "source_file": source_file}
        )
        if deleted.deleted_count:
            logger.info(
                "Removed %d stale chunk(s) for %s (owner=%s)",
                deleted.deleted_count,
                source_file,
                owner_id,
            )

        if documents:
            self.collection.insert_many(documents)

    def get_file_hash(self, owner_id: str, source_file: str) -> str | None:
        """Return the stored content hash for a file, or None if not ingested yet."""
        doc = self.collection.find_one(
            {"owner_id": owner_id, "source_file": source_file},
            {"file_hash": 1},
        )
        return doc["file_hash"] if doc else None

    def vector_search(
        self, owner_id: str, query_vector: list[float], limit: int = 3
    ) -> list[dict]:
        """
        Vector search scoped to one owner's documents only. The `filter`
        stage runs before the vector comparison, so it also keeps the
        search fast as the collection grows across users.
        """
        pipeline = [
            {
                "$vectorSearch": {
                    "index": self.settings.vector_index_name,
                    "path": "embedding",
                    "queryVector": query_vector,
                    "numCandidates": limit * 10,
                    "limit": limit,
                    "filter": {"owner_id": {"$eq": owner_id}},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "text": 1,
                    "source_file": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]
        return list(self.collection.aggregate(pipeline))
