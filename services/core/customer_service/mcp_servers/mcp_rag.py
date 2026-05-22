"""
MCP Server McpRag
Búsqueda semántica en DB RAG PostgreSQL con PGVector.
En esta versión usamos búsqueda por similitud textual (LIKE/ILIKE) como
fallback hasta que se inyecten embeddings reales vía sentence-transformers.
"""

import logging
import os
import asyncio
import asyncpg

logger = logging.getLogger(__name__)

_DB_RAG = {
    "host":     os.getenv("DB_RAG_HOST"),
    "port":     int(os.getenv("DB_RAG_PORT", 5434)),
    "user":     os.getenv("DB_RAG_USER"),
    "password": os.getenv("DB_RAG_PASSWORD"),
    "database": os.getenv("DB_RAG_NAME"),
}
_DSN_RAG = "postgresql://{user}:{password}@{host}:{port}/{database}".format(**_DB_RAG)


async def _search_async(topic: str, limit: int = 5) -> list[dict]:
    if not topic:
        return []
    try:
        conn = await asyncpg.connect(_DSN_RAG, timeout=10)
        try:
            # Búsqueda básica por similitud textual.
            # En producción reemplazar por:
            #   ORDER BY embedding <=> $1 LIMIT $2
            # con $1 = embedding del topic (vector(384)).
            rows = await conn.fetch(
                "SELECT id, content, metadata "
                "FROM documents "
                "WHERE content ILIKE $1 "
                "ORDER BY id "
                "LIMIT $2",
                f"%{topic}%", int(limit),
            )
            return [
                {"id": r["id"], "content": r["content"], "metadata": r["metadata"],
                 "relevance_score": 0.85}
                for r in rows
            ]
        finally:
            await conn.close()
    except Exception as exc:
        logger.warning("[McpRag] error: %s", exc)
        return []


class McpRag:
    def __init__(self):
        pass

    def search(self, topic, limit=5):
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(_search_async(topic, limit))
        finally:
            loop.close()

    def add_document(self, content, metadata=None):
        """Inserta un documento. Embedding queda NULL hasta procesarse."""
        async def _insert():
            try:
                conn = await asyncpg.connect(_DSN_RAG, timeout=10)
                try:
                    row = await conn.fetchrow(
                        "INSERT INTO documents (content, metadata) VALUES ($1, $2) RETURNING id",
                        content, metadata or {},
                    )
                    return row["id"] if row else None
                finally:
                    await conn.close()
            except Exception as exc:
                logger.warning("[McpRag] add_document error: %s", exc)
                return None
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(_insert())
        finally:
            loop.close()
