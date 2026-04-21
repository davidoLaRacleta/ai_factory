"""
OpenSearch vector store service.

Wraps the ``opensearch-py`` async client to provide lexical (BM25),
semantic (k-NN), and hybrid search, as well as index management helpers.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)


class OpenSearchService:
    """Async client wrapper for an OpenSearch (or Elasticsearch-compatible) cluster.

    Connection parameters are read from application settings.  A new
    ``AsyncOpenSearch`` instance is created per service object; callers
    should not share instances across coroutines without care.
    """

    def __init__(self):
        """Initialise the async OpenSearch client from application settings."""
        from opensearchpy import AsyncOpenSearch

        self.client = AsyncOpenSearch(
            hosts=[{"host": settings.OPENSEARCH_HOST, "port": settings.OPENSEARCH_PORT}],
            http_auth=(settings.OPENSEARCH_USER, settings.OPENSEARCH_PASSWORD),
            use_ssl=settings.OPENSEARCH_USE_SSL,
            verify_certs=settings.OPENSEARCH_VERIFY_CERTS,
            ssl_show_warn=False,   # suppress noisy SSL warnings in dev
        )

    async def search(
        self,
        index: str,
        query: str,
        top_k: int = 5,
        search_type: str = "hybrid",
        embedding: list[float] | None = None,
    ) -> list[dict]:
        """Search an index and return the top-K matching documents.

        Three search strategies are supported:

        * ``"semantic"`` — pure k-NN vector search (requires ``embedding``).
        * ``"hybrid"`` — BM25 + k-NN boosted combination (requires
          ``embedding``).  Lexical gets 0.4, vector gets 0.6.
        * ``"lexical"`` (default when no embedding is provided) — BM25
          ``multi_match`` on ``text`` and ``title`` fields.

        Args:
            index: Name of the OpenSearch index to query.
            query: Plain-text query string (used for lexical/hybrid search).
            top_k: Maximum number of documents to return.
            search_type: One of ``"semantic"``, ``"hybrid"``, or
                ``"lexical"``.
            embedding: Pre-computed query embedding vector (required for
                ``"semantic"`` and ``"hybrid"`` modes).

        Returns:
            A list of dicts, each containing at minimum ``id`` and
            ``score`` plus all fields from ``_source``.
        """
        # Choose the DSL query body based on the requested search strategy
        if search_type == "semantic" and embedding:
            # Pure vector search via the k-NN plugin
            body = {
                "size": top_k,
                "query": {
                    "knn": {
                        "embedding": {"vector": embedding, "k": top_k}
                    }
                },
            }
        elif search_type == "hybrid" and embedding:
            # Combined lexical + vector search with weighted boosting
            body = {
                "size": top_k,
                "query": {
                    "bool": {
                        "should": [
                            {"match": {"text": {"query": query, "boost": 0.4}}},
                            {"knn": {"embedding": {"vector": embedding, "k": top_k, "boost": 0.6}}},
                        ]
                    }
                },
            }
        else:
            # Default: BM25 multi-field lexical search
            body = {
                "size": top_k,
                "query": {
                    "multi_match": {
                        "query": query,
                        "fields": ["text", "title^2"],   # boost title field
                        "type": "best_fields",
                    }
                },
            }

        response = await self.client.search(index=index, body=body)
        hits = response.get("hits", {}).get("hits", [])

        # Flatten each hit into a single dict: id + score + all source fields
        return [
            {
                "id": h["_id"],
                "score": h["_score"],
                **h["_source"],
            }
            for h in hits
        ]

    async def index_document(self, index: str, doc_id: str, document: dict) -> dict:
        """Index (insert or replace) a single document.

        Args:
            index: Target index name.
            doc_id: Document ID (used as the OpenSearch ``_id``).
            document: Document body to store (must be JSON-serialisable).

        Returns:
            The raw OpenSearch index response dict.
        """
        return await self.client.index(index=index, id=doc_id, body=document)

    async def create_index(self, index: str, mapping: dict) -> dict:
        """Create an index if it does not already exist.

        Args:
            index: Name of the index to create.
            mapping: Full OpenSearch mapping body (settings + mappings).

        Returns:
            The OpenSearch ``create`` response, or
            ``{"acknowledged": True, "already_exists": True}`` if the
            index was already present.
        """
        # Skip creation if the index already exists to avoid errors
        if not await self.client.indices.exists(index=index):
            return await self.client.indices.create(index=index, body=mapping)
        return {"acknowledged": True, "already_exists": True}

    async def delete_index(self, index: str) -> dict:
        """Delete an index and all its documents.

        Args:
            index: Name of the index to delete.

        Returns:
            The raw OpenSearch delete-index response dict.
        """
        return await self.client.indices.delete(index=index)

    async def list_indices(self) -> list[str]:
        """List all user-created indices in the cluster.

        System indices (those whose name starts with ``.``) are excluded
        from the result.

        Returns:
            A list of index name strings.
        """
        response = await self.client.cat.indices(format="json")

        # Filter out internal/system indices (e.g. .kibana, .opendistro_*)
        return [i["index"] for i in response if not i["index"].startswith(".")]
