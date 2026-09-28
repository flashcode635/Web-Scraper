"""
Application entry point.

For 5 users sharing one deployment, each user's documents live under
data/<owner_id>/ and are isolated in MongoDB by an `owner_id` field —
see src/db.py for why that matters. Run with:

    python main.py --owner alice --ingest
    python main.py --owner alice --query "What is the refund policy?"
"""

import argparse
import os

from dotenv import parser
from google import genai

from src.config import load_settings
from src.db import MongoVectorStore
from src.logging_setup import get_logger
from src.rag import ask_question, ingest_directory

logger = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="MongoDB + Gemini RAG CLI")
    parser.add_argument("--owner", required=True, help="User ID that scopes documents")
    parser.add_argument("--ingest", action="store_true", help="Ingest data/<owner>/")
    parser.add_argument("--query", type=str, help="Question to ask")
    parser.add_argument(
        "--limit", type=int, default=6, help="Number of chunks to retrieve"
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="Print retrieved chunks and their relevance scores before answering",
    )
    args = parser.parse_args()

    settings = load_settings()
    client = genai.Client(api_key=settings.gemini_api_key)
    store = MongoVectorStore(settings)

    if args.ingest:
        data_dir = os.path.join("data", args.owner)
        if not os.path.isdir(data_dir):
            logger.error("No such directory: %s", data_dir)
            return
        ingest_directory(client, store, settings, data_dir, owner_id=args.owner)

    if args.query:
        answer = ask_question(
            client, store, settings, args.owner, args.query,
            result_limit=args.limit, debug=args.debug,
        )
        print("\n--- Answer ---")
        print(answer)


if __name__ == "__main__":
    main()
