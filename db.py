import psycopg2
import psycopg2.extras
from contextlib import contextmanager

import config


@contextmanager
def get_conn():
    conn = psycopg2.connect(config.DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()


def init_schema():
    """Run once at startup (idempotent) to create the table if missing."""
    with get_conn() as conn, conn.cursor() as cur, open("schema.sql") as f:
        cur.execute(f.read())
        conn.commit()


def enqueue_file(filepath: str, file_hash: str):
    """Insert a new pending row. No-op if this exact filepath is already tracked."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO documents (filepath, file_hash, status)
            VALUES (%s, %s, 'pending')
            ON CONFLICT (filepath) DO NOTHING
            """,
            (filepath, file_hash),
        )
        conn.commit()


def is_hash_already_done(file_hash: str) -> bool:
    """Dedup guard: if this exact file content was already processed under a
    different path (e.g. a copy/move), don't reprocess or re-call the AI."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM documents WHERE file_hash = %s AND status = 'done' LIMIT 1",
            (file_hash,),
        )
        return cur.fetchone() is not None


def claim_next_pending():
    """Atomically claim one pending row for this worker using SKIP LOCKED,
    so multiple worker processes can run concurrently without collisions."""
    with get_conn() as conn:
        conn.autocommit = False
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, filepath, file_hash FROM documents
                WHERE status = 'pending'
                ORDER BY id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
                """
            )
            row = cur.fetchone()
            if row:
                cur.execute(
                    "UPDATE documents SET status = 'processing', updated_at = now() WHERE id = %s",
                    (row["id"],),
                )
            conn.commit()
        return row


def save_result(doc_id: int, result: dict):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE documents SET
                status = %(status)s,
                title = %(title)s,
                author = %(author)s,
                publication_year = %(publication_year)s,
                title_source = %(title_source)s,
                author_source = %(author_source)s,
                year_source = %(year_source)s,
                extraction_method = %(extraction_method)s,
                ai_calls_made = %(ai_calls_made)s,
                raw_text_excerpt = %(raw_text_excerpt)s,
                error_message = %(error_message)s,
                processed_at = now(),
                updated_at = now()
            WHERE id = %(id)s
            """,
            {**result, "id": doc_id},
        )
        conn.commit()