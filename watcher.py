"""
Watches WATCH_FOLDER for PDFs and enqueues them into Postgres for processing.

Run this ONE time as a long-lived process (e.g. under systemd). It does two things:
  1. On startup: scans the folder once and enqueues any file not already tracked
     (this is what handles your initial 1000+ existing files).
  2. Ongoing: listens for filesystem "created" events and enqueues new files
     as they arrive.

Actual processing happens in separate worker.py processes -- this file's only
job is cheap, fast ingestion so new files are never blocked behind slow OCR/AI work.
"""

import os
import time
import logging

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

import config
import db
from pipeline import compute_file_hash

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("watcher")


def enqueue(filepath: str):
    if not filepath.lower().endswith(".pdf"):
        return
    try:
        file_hash = compute_file_hash(filepath)
        db.enqueue_file(filepath, file_hash)
        log.info(f"Enqueued: {filepath}")
    except Exception as e:
        log.error(f"Failed to enqueue {filepath}: {e}")


def backfill_existing_files():
    log.info(f"Backfilling existing files in {config.WATCH_FOLDER} ...")
    count = 0
    for root, _, files in os.walk(config.WATCH_FOLDER):
        for name in files:
            if name.lower().endswith(".pdf"):
                enqueue(os.path.join(root, name))
                count += 1
    log.info(f"Backfill complete: {count} PDF(s) scanned.")


class NewFileHandler(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory:
            # small delay to let large files finish writing to disk before hashing
            time.sleep(1)
            enqueue(event.src_path)


def main():
    db.init_schema()
    backfill_existing_files()

    observer = Observer()
    observer.schedule(NewFileHandler(), config.WATCH_FOLDER, recursive=True)
    observer.start()
    log.info(f"Watching {config.WATCH_FOLDER} for new files...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()