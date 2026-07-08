"""
Processes files from the queue. Safe to run MULTIPLE copies of this script at
once (in separate terminals/containers/systemd units) -- Postgres's
`FOR UPDATE SKIP LOCKED` guarantees two workers never grab the same row, so
this is your scaling knob: more workers = more parallel throughput.

Usage:
    python worker.py
"""

import time
import logging

import config
import db
from pipeline import process_file

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")


def run_once() -> bool:
    """Claim and process one file. Returns True if a file was processed,
    False if the queue was empty (caller should sleep before retrying)."""
    row = db.claim_next_pending()
    if row is None:
        return False

    log.info(f"Processing: {row['filepath']}")

    # Dedup guard: identical content already processed under a different path
    if db.is_hash_already_done(row["file_hash"]):
        db.save_result(row["id"], {
            "status": "done", "title": None, "author": None, "publication_year": None,
            "title_source": "duplicate", "author_source": None, "year_source": None,
            "extraction_method": "duplicate", "ai_calls_made": 0,
            "raw_text_excerpt": None, "error_message": "Duplicate of an already-processed file",
        })
        log.info(f"Skipped duplicate: {row['filepath']}")
        return True

    result = process_file(row["filepath"])
    db.save_result(row["id"], result)

    if result["status"] == "failed":
        log.warning(f"Failed: {row['filepath']} -- {result['error_message']}")
    else:
        log.info(
            f"Done: {row['filepath']} -- "
            f"title={result['title']!r} ({result['title_source']}), "
            f"author={result['author']!r} ({result['author_source']}), "
            f"year={result['publication_year']} ({result['year_source']}), "
            f"ai_calls={result['ai_calls_made']}"
        )
    return True


def main():
    log.info("Worker started, polling for pending files...")
    while True:
        processed = run_once()
        if not processed:
            time.sleep(config.POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()