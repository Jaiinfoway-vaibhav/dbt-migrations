"""Redis cache for RAG query results.

Provides caching for:
- Query results (semantic search)
- LLM-generated answers
- Embeddings

Significantly reduces response time for repeated queries.
"""

import os
import json
import hashlib
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class CacheConfig:
    """Redis cache configuration."""
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: Optional[str] = None
    # TTL in seconds
    query_ttl: int = 3600  # 1 hour for query results
    answer_ttl: int = 1800  # 30 minutes for LLM answers
    embedding_ttl: int = 86400  # 24 hours for embeddings
    enabled: bool = True
    prefix: str = "rag:"


def load_cache_config() -> CacheConfig:
    """Load cache configuration from environment."""
    from dotenv import load_dotenv

    # Try to load .env from project root
    project_root = Path(__file__).parent.parent.parent.parent.parent
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    return CacheConfig(
        host=os.getenv("REDIS_HOST", "localhost"),
        port=int(os.getenv("REDIS_PORT", "6379")),
        db=int(os.getenv("REDIS_DB", "0")),
        password=os.getenv("REDIS_PASSWORD"),
        query_ttl=int(os.getenv("CACHE_QUERY_TTL", "3600")),
        answer_ttl=int(os.getenv("CACHE_ANSWER_TTL", "1800")),
        embedding_ttl=int(os.getenv("CACHE_EMBEDDING_TTL", "86400")),
        enabled=os.getenv("CACHE_ENABLED", "true").lower() == "true",
        prefix=os.getenv("CACHE_PREFIX", "rag:"),
    )


class RedisCache:
    """Redis-based cache for RAG operations.

    Provides caching with automatic TTL management and cache key generation.
    Falls back gracefully if Redis is unavailable.
    """

    def __init__(self, config: Optional[CacheConfig] = None):
        self.config = config or load_cache_config()
        self._client = None
        self._available = False
        self._initialized = False

    async def _init_client(self):
        """Initialize Redis client lazily."""
        if self._initialized:
            return

        self._initialized = True

        if not self.config.enabled:
            logger.info("Redis cache disabled via configuration")
            return

        try:
            import redis.asyncio as redis

            self._client = redis.Redis(
                host=self.config.host,
                port=self.config.port,
                db=self.config.db,
                password=self.config.password,
                decode_responses=True,
                socket_timeout=5.0,
                socket_connect_timeout=5.0,
            )

            # Test connection
            await self._client.ping()
            self._available = True
            logger.info(f"✅ Redis cache connected at {self.config.host}:{self.config.port}")

        except ImportError:
            logger.warning("redis package not installed. Install with: pip install redis")
            self._available = False
        except Exception as e:
            logger.warning(f"Redis cache not available: {e}")
            self._available = False

    @property
    def is_available(self) -> bool:
        """Check if cache is available."""
        return self._available

    def _generate_key(self, prefix: str, *args) -> str:
        """Generate a cache key from prefix and arguments."""
        # Create a hash of the arguments for a consistent key
        key_data = json.dumps(args, sort_keys=True, default=str)
        key_hash = hashlib.md5(key_data.encode()).hexdigest()
        return f"{self.config.prefix}{prefix}:{key_hash}"

    async def get_query_results(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Optional[List[Dict[str, Any]]]:
        """Get cached query results.

        Args:
            query: The search query
            top_k: Number of results
            filters: Optional metadata filters

        Returns:
            List of cached results or None if not cached
        """
        await self._init_client()
        if not self._available:
            return None

        try:
            key = self._generate_key("query", query, top_k, filters)
            cached = await self._client.get(key)

            if cached:
                logger.debug(f"Cache HIT for query: {query[:50]}...")
                return json.loads(cached)

            logger.debug(f"Cache MISS for query: {query[:50]}...")
            return None

        except Exception as e:
            logger.warning(f"Cache get error: {e}")
            return None

    async def set_query_results(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]],
        results: List[Dict[str, Any]],
    ) -> bool:
        """Cache query results.

        Args:
            query: The search query
            top_k: Number of results
            filters: Optional metadata filters
            results: Results to cache

        Returns:
            True if cached successfully
        """
        await self._init_client()
        if not self._available:
            return False

        try:
            key = self._generate_key("query", query, top_k, filters)
            await self._client.setex(
                key,
                self.config.query_ttl,
                json.dumps(results),
            )
            logger.debug(f"Cached query results: {query[:50]}...")
            return True

        except Exception as e:
            logger.warning(f"Cache set error: {e}")
            return False

    async def get_answer(
        self,
        query: str,
        context_hash: str,
    ) -> Optional[str]:
        """Get cached LLM answer.

        Args:
            query: The user query
            context_hash: Hash of the context used for generation

        Returns:
            Cached answer or None
        """
        await self._init_client()
        if not self._available:
            return None

        try:
            key = self._generate_key("answer", query, context_hash)
            cached = await self._client.get(key)

            if cached:
                logger.debug(f"Cache HIT for answer: {query[:50]}...")
                return cached

            return None

        except Exception as e:
            logger.warning(f"Cache get error: {e}")
            return None

    async def set_answer(
        self,
        query: str,
        context_hash: str,
        answer: str,
    ) -> bool:
        """Cache LLM answer.

        Args:
            query: The user query
            context_hash: Hash of the context used
            answer: The generated answer

        Returns:
            True if cached successfully
        """
        await self._init_client()
        if not self._available:
            return False

        try:
            key = self._generate_key("answer", query, context_hash)
            await self._client.setex(
                key,
                self.config.answer_ttl,
                answer,
            )
            logger.debug(f"Cached answer: {query[:50]}...")
            return True

        except Exception as e:
            logger.warning(f"Cache set error: {e}")
            return False

    async def get_embedding(self, text: str) -> Optional[List[float]]:
        """Get cached embedding for text.

        Args:
            text: Text to get embedding for

        Returns:
            Cached embedding or None
        """
        await self._init_client()
        if not self._available:
            return None

        try:
            key = self._generate_key("emb", text)
            cached = await self._client.get(key)

            if cached:
                return json.loads(cached)

            return None

        except Exception as e:
            logger.warning(f"Cache get error: {e}")
            return None

    async def set_embedding(self, text: str, embedding: List[float]) -> bool:
        """Cache embedding for text.

        Args:
            text: The text
            embedding: The embedding vector

        Returns:
            True if cached successfully
        """
        await self._init_client()
        if not self._available:
            return False

        try:
            key = self._generate_key("emb", text)
            await self._client.setex(
                key,
                self.config.embedding_ttl,
                json.dumps(embedding),
            )
            return True

        except Exception as e:
            logger.warning(f"Cache set error: {e}")
            return False

    async def invalidate_document(self, document_id: str) -> int:
        """Invalidate all cached results for a document.

        When a document is updated or deleted, this clears related caches.

        Args:
            document_id: Document ID to invalidate

        Returns:
            Number of keys deleted
        """
        await self._init_client()
        if not self._available:
            return 0

        try:
            # We can't know which queries referenced this document,
            # so we clear all query caches when a document changes.
            # This is conservative but ensures correctness.
            pattern = f"{self.config.prefix}query:*"
            keys = []

            async for key in self._client.scan_iter(match=pattern):
                keys.append(key)

            if keys:
                deleted = await self._client.delete(*keys)
                logger.info(f"Invalidated {deleted} cached queries for document {document_id}")
                return deleted

            return 0

        except Exception as e:
            logger.warning(f"Cache invalidation error: {e}")
            return 0

    async def clear_all(self) -> bool:
        """Clear all RAG caches.

        Returns:
            True if cleared successfully
        """
        await self._init_client()
        if not self._available:
            return False

        try:
            pattern = f"{self.config.prefix}*"
            keys = []

            async for key in self._client.scan_iter(match=pattern):
                keys.append(key)

            if keys:
                await self._client.delete(*keys)
                logger.info(f"Cleared {len(keys)} cache entries")

            return True

        except Exception as e:
            logger.warning(f"Cache clear error: {e}")
            return False

    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dictionary with cache stats
        """
        await self._init_client()
        if not self._available:
            return {
                "available": False,
                "enabled": self.config.enabled,
            }

        try:
            info = await self._client.info("memory")
            # keyspace info available but not currently used
            await self._client.info("keyspace")

            # Count RAG keys
            query_count = 0
            answer_count = 0
            embedding_count = 0

            async for key in self._client.scan_iter(match=f"{self.config.prefix}query:*"):
                query_count += 1
            async for key in self._client.scan_iter(match=f"{self.config.prefix}answer:*"):
                answer_count += 1
            async for key in self._client.scan_iter(match=f"{self.config.prefix}emb:*"):
                embedding_count += 1

            return {
                "available": True,
                "enabled": self.config.enabled,
                "host": self.config.host,
                "port": self.config.port,
                "memory_used": info.get("used_memory_human", "unknown"),
                "cached_queries": query_count,
                "cached_answers": answer_count,
                "cached_embeddings": embedding_count,
                "ttl_query": self.config.query_ttl,
                "ttl_answer": self.config.answer_ttl,
                "ttl_embedding": self.config.embedding_ttl,
            }

        except Exception as e:
            logger.warning(f"Cache stats error: {e}")
            return {
                "available": False,
                "error": str(e),
            }

    async def close(self):
        """Close Redis connection."""
        if self._client:
            await self._client.close()
            self._client = None
            self._available = False
            logger.info("Redis cache connection closed")
