"""Initialize PostgreSQL schema, seed data, and pgvector policy embeddings."""

from __future__ import annotations

import argparse
from pathlib import Path
import psycopg

from app.config import PROJECT_ROOT, get_settings
from app.rag.ingest import ingest_policies


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize Postgres schema and ingest policy docs.")
    parser.add_argument("--force-ingest", action="store_true", help="Re-embed and overwrite policy chunks.")
    args = parser.parse_args()

    settings = get_settings()
    sql_path = PROJECT_ROOT / "db" / "init.sql"
    sql_text = sql_path.read_text(encoding="utf-8")

    print(f"Connecting to Postgres: {settings.database_url}")
    with psycopg.connect(settings.database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql_text)
        conn.commit()
    print("Schema and seed data applied successfully.")

    count = ingest_policies(force=args.force_ingest)
    print(f"Policy chunks in pgvector: {count}")


if __name__ == "__main__":
    main()
