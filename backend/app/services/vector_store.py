"""Chroma client factory for local development or a remote Chroma server.

Embedding generation is deliberately kept outside this module so ingestion and
querying can use the same explicitly selected embedding model.
"""

from functools import lru_cache

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import get_settings


@lru_cache
def get_chroma_client():
    settings = get_settings()
    mode = settings.chroma_mode.lower()

    if mode == "local":
        return chromadb.PersistentClient(path=settings.chroma_persist_dir)

    if mode == "http":
        headers = {"Authorization": f"Bearer {settings.chroma_api_key}"} if settings.chroma_api_key else None
        return chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
            ssl=settings.chroma_ssl,
            headers=headers,
        )

    raise ValueError("CHROMA_MODE must be 'local' or 'http' in this scaffold.")
