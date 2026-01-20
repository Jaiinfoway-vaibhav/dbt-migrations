#!/usr/bin/env python3
"""
Utility script to clear orphaned chunks from vector store.

These are chunks that exist in document_embeddings but have no corresponding
document records in the documents table (usually from before persistence was fixed).

Usage:
    python clear_orphaned_chunks.py [--dry-run]
"""

import asyncio
import argparse
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from src.vector_store.pgvector_store import PgVectorStore
from src.config import Settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def clear_orphaned_chunks(dry_run: bool = False):
    """Clear chunks that have no corresponding document in the documents table."""
    settings = Settings()
    vector_store = PgVectorStore(settings=settings)

    await vector_store._ensure_initialized()
    pool = await vector_store._get_pool()

    async with pool.acquire() as conn:
        # Find orphaned chunks (chunks with document_ids not in documents table)
        orphaned_query = """
            SELECT COUNT(*) as orphaned_count
            FROM document_embeddings de
            WHERE NOT EXISTS (
                SELECT 1 FROM documents d WHERE d.document_id = de.document_id
            )
        """

        result = await conn.fetchrow(orphaned_query)
        orphaned_count = result['orphaned_count']

        logger.info(f"Found {orphaned_count} orphaned chunks")

        if orphaned_count == 0:
            logger.info("No orphaned chunks to clear!")
            return

        # Show sample of orphaned chunks
        sample_query = """
            SELECT de.document_id, de.metadata, de.created_at
            FROM document_embeddings de
            WHERE NOT EXISTS (
                SELECT 1 FROM documents d WHERE d.document_id = de.document_id
            )
            LIMIT 5
        """
        sample_rows = await conn.fetch(sample_query)
        logger.info("Sample orphaned chunks:")
        for row in sample_rows:
            logger.info(f"  - doc_id: {row['document_id']}, metadata: {row['metadata']}, created: {row['created_at']}")

        if dry_run:
            logger.info("DRY RUN - Would delete these orphaned chunks")
            return

        # Confirm deletion
        print(f"\n⚠️  This will DELETE {orphaned_count} orphaned chunks from the vector store.")
        print("These chunks have no corresponding document records and cannot be retrieved.")
        confirm = input("Type 'DELETE' to confirm: ")

        if confirm != "DELETE":
            logger.info("Cancelled - no chunks deleted")
            return

        # Delete orphaned chunks
        delete_query = """
            DELETE FROM document_embeddings de
            WHERE NOT EXISTS (
                SELECT 1 FROM documents d WHERE d.document_id = de.document_id
            )
        """
        result = await conn.execute(delete_query)
        deleted_count = int(result.split()[-1]) if result and result.split() else 0

        logger.info(f"✅ Deleted {deleted_count} orphaned chunks")

        # Verify cleanup
        remaining = await conn.fetchval(orphaned_query)
        logger.info(f"Remaining orphaned chunks: {remaining}")


async def show_stats():
    """Show statistics about chunks and documents."""
    settings = Settings()
    vector_store = PgVectorStore(settings=settings)

    await vector_store._ensure_initialized()
    pool = await vector_store._get_pool()

    async with pool.acquire() as conn:
        stats = await conn.fetchrow("""
            SELECT
                (SELECT COUNT(*) FROM document_embeddings) as total_chunks,
                (SELECT COUNT(*) FROM documents) as total_documents,
                (SELECT COUNT(*) FROM document_embeddings de
                 WHERE NOT EXISTS (
                     SELECT 1 FROM documents d WHERE d.document_id = de.document_id
                 )) as orphaned_chunks
        """)

        logger.info("=== Vector Store Statistics ===")
        logger.info(f"Total chunks:      {stats['total_chunks']}")
        logger.info(f"Total documents:   {stats['total_documents']}")
        logger.info(f"Orphaned chunks:   {stats['orphaned_chunks']}")
        logger.info(f"Valid chunks:      {stats['total_chunks'] - stats['orphaned_chunks']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clear orphaned chunks from vector store")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be deleted without deleting")
    parser.add_argument("--stats", action="store_true", help="Show statistics only")

    args = parser.parse_args()

    if args.stats:
        asyncio.run(show_stats())
    else:
        asyncio.run(clear_orphaned_chunks(dry_run=args.dry_run))
