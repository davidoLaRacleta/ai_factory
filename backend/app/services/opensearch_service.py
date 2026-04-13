"""OpenSearch vector store service."""

from __future__ import annotations
from typing import Any
import structlog
from app.core.config import settings

logger = structlog.get_logger(__name__)


class OpenSearchService:
    def __init__(self):
        from opensearchpy import AsyncOpenSearch
        self.client = AsyncOpenSearch(
            hosts=[{"host": settings.OPENSEARCH_HOST, "port": settings.OPENSEARCH_PORT}],
            http_auth=(settings.OPENSEARCH_USER, settings.OPENSEARCH_PASSWORD),
            use_ssl=settings.OPENSEARCH_USE_SSL,
            verify_certs=settings.OPENSEARCH_VERIFY_CERTS,
            ssl_show_warn=False,
        )

    async def search(
        self,
        index: str,
        query: str,
        top_k: int = 5,
        search_type: str = "hybrid",
        embedding: list[float] | None = None,
    ) -> list[dict]:
        """Lexical, semantic, or hybrid search."""
        if search_type == "semantic" and embedding:
            body = {
                "size": top_k,
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": embedding,
                            "k": top_k,
                        }
                    }
                },
            }
        elif search_type == "hybrid" and embedding:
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
            # Lexical BM25
            body = {
                "size": top_k,
                "query": {
                    "multi_match": {
                        "query": query,
                        "fields": ["text", "title^2"],
                        "type": "best_fields",
                    }
                },
            }

        response = await self.client.search(index=index, body=body)
        hits = response.get("hits", {}).get("hits", [])
        return [
            {
                "id": h["_id"],
                "score": h["_score"],
                **h["_source"],
            }
            for h in hits
        ]

    async def index_document(self, index: str, doc_id: str, document: dict) -> dict:
        return await self.client.index(index=index, id=doc_id, body=document)

    async def create_index(self, index: str, mapping: dict) -> dict:
        if not await self.client.indices.exists(index=index):
            return await self.client.indices.create(index=index, body=mapping)
        return {"acknowledged": True, "already_exists": True}

    async def delete_index(self, index: str) -> dict:
        return await self.client.indices.delete(index=index)

    async def list_indices(self) -> list[str]:
        response = await self.client.cat.indices(format="json")
        return [i["index"] for i in response if not i["index"].startswith(".")]
