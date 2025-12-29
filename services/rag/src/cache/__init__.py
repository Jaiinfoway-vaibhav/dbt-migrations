"""Cache module for RAG service.

Provides Redis-based caching for query results and embeddings.
"""

from .redis_cache import RedisCache, CacheConfig

__all__ = ["RedisCache", "CacheConfig"]
