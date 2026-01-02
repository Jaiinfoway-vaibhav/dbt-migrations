"""Send downloaded attachments to RAG service for processing."""

import logging
import httpx
from typing import Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class DocumentIndexer:
    """Indexes documents by sending them to the RAG service."""

    def __init__(self, rag_service_url: str):
        """Initialize document indexer.

        Args:
            rag_service_url: URL of RAG service (e.g., "http://localhost:8002")
        """
        self.rag_service_url = rag_service_url

    async def index_document(
        self,
        file_path: str,
        metadata: dict
    ) -> Optional[dict]:
        """Send document to RAG service for processing.

        Args:
            file_path: Absolute path to the file to index
            metadata: Metadata dict with activity_id, user_id, source, timestamp

        Returns:
            Dict with document_id and chunks list, or None if failed
            {
                "document_id": "uuid",
                "chunks": [
                    {"chunk_id": 0, "vector_id": "vec_123"},
                    ...
                ]
            }
        """
        try:
            file_path_obj = Path(file_path)

            if not file_path_obj.exists():
                logger.error(f"File not found: {file_path}")
                return None

            # Prepare multipart form data
            async with httpx.AsyncClient(timeout=120.0) as client:
                with open(file_path, "rb") as f:
                    files = {"file": (file_path_obj.name, f, "application/octet-stream")}

                    # Include metadata as form fields
                    data = {
                        "activity_id": metadata.get("activity_id", ""),
                        "user_id": metadata.get("user_id", ""),
                        "source": metadata.get("source", ""),
                        "timestamp": metadata.get("timestamp", "")
                    }

                    # POST to RAG service upload endpoint
                    response = await client.post(
                        f"{self.rag_service_url}/api/documents/upload",
                        files=files,
                        data=data
                    )

                if response.status_code != 200:
                    logger.error(f"RAG service upload failed for {file_path}: {response.text}")
                    return None

                result = response.json()

                logger.info(
                    f"✓ Indexed document {file_path_obj.name} "
                    f"(doc_id: {result.get('document_id')}, "
                    f"chunks: {len(result.get('chunks', []))})"
                )

                return result

        except httpx.TimeoutException:
            logger.error(f"Timeout indexing document {file_path}")
            return None
        except Exception as e:
            logger.error(f"Error indexing document {file_path}: {e}")
            return None

    async def index_multiple_documents(
        self,
        files: list[dict],
        base_metadata: dict
    ) -> list[dict]:
        """Index multiple documents.

        Args:
            files: List of file info dicts from AttachmentDownloader
            base_metadata: Base metadata to apply to all documents

        Returns:
            List of successful indexing results
        """
        results = []

        for file_info in files:
            result = await self.index_document(
                file_path=file_info["file_path"],
                metadata={
                    **base_metadata,
                    "mime_type": file_info.get("mime_type"),
                    "file_size": file_info.get("size")
                }
            )

            if result:
                # Merge file info with indexing result
                results.append({
                    **file_info,
                    "document_id": result["document_id"],
                    "chunks": result["chunks"],
                    "vector_ids": [chunk["vector_id"] for chunk in result["chunks"]]
                })

        logger.info(f"Successfully indexed {len(results)}/{len(files)} documents")

        return results
