"""Embed and upsert policy chunks into PostgreSQL pgvector."""

from __future__ import annotations

from pathlib import Path
import logging

from pgvector.psycopg import register_vector
import psycopg

from app.config import get_settings
from app.llm.factory import embed_texts
from app.rag.chunker import load_all_policy_chunks

logger = logging.getLogger(__name__)


def ingest_policies(force: bool = False) -> int:
    """Ingest markdown policies into Postgres policy_chunks if empty or forced.

    Returns the number of chunks stored.
    """
    settings = get_settings()
    if not settings.has_llm_key:
        logger.warning("No GEMINI_API_KEY or OPENAI_API_KEY configured; skipping policy embedding ingestion.")
        return 0

    chunks = load_all_policy_chunks(Path(settings.policy_dir))
    if not chunks:
        logger.warning("No policy markdown files found in %s", settings.policy_dir)
        return 0

    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM policy_chunks")
            existing_count = cur.fetchone()[0]
            if existing_count >= len(chunks) and not force:
                logger.info("Policy vector table already populated (%d chunks).", existing_count)
                return existing_count

            texts = [c.content for c in chunks]
            embeddings = embed_texts(texts)

            if force:
                cur.execute("TRUNCATE TABLE policy_chunks RESTART IDENTITY")

            for chunk, emb in zip(chunks, embeddings):
                cur.execute(
                    """
                    INSERT INTO policy_chunks (doc_name, section_title, chunk_index, content, embedding)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (doc_name, chunk_index)
                    DO UPDATE SET
                        section_title = EXCLUDED.section_title,
                        content = EXCLUDED.content,
                        embedding = EXCLUDED.embedding
                    """,
                    (chunk.doc_name, chunk.section_title, chunk.chunk_index, chunk.content, emb),
                )
        conn.commit()
    logger.info("Ingested %d policy chunks into pgvector (%s).", len(chunks), settings.active_llm_provider)
    return len(chunks)
