"""pgvector semantic retriever for HR and IT policy documents."""

from __future__ import annotations

from typing import Any

from openai import OpenAI
from pgvector.psycopg import register_vector
import psycopg
from psycopg.rows import dict_row

from app.config import get_settings


def search_policies(query: str, top_k: int = 4, min_similarity: float = 0.25) -> list[dict[str, Any]]:
    """Retrieve the top-k matching HR/IT policy chunks with source citations."""
    settings = get_settings()
    if not settings.has_openai_key:
        raise RuntimeError("OPENAI_API_KEY is required for policy semantic search.")

    client = OpenAI(api_key=settings.openai_api_key)
    emb_resp = client.embeddings.create(
        model=settings.openai_embedding_model,
        input=query.strip(),
    )
    query_vec = emb_resp.data[0].embedding

    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT doc_name,
                       section_title,
                       chunk_index,
                       content,
                       1 - (embedding <=> %s::vector) AS similarity
                FROM policy_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (query_vec, query_vec, top_k),
            )
            rows = cur.fetchall()

    results: list[dict[str, Any]] = []
    for r in rows:
        sim = float(r["similarity"])
        if sim < min_similarity:
            continue
        results.append(
            {
                "doc_name": r["doc_name"],
                "section_title": r["section_title"],
                "chunk_index": r["chunk_index"],
                "similarity": round(sim, 4),
                "citation": f"{r['doc_name']} § {r['section_title']}",
                "content": r["content"],
            }
        )
    return results
