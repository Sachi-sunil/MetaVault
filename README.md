# PDF Metadata Extraction Pipeline

Automatically extracts Title / Author / Publication Year from a large, growing
folder of PDFs, calling AI only when cheaper methods fail.

## How it decides what method to use

For every file, cheapest-first, stopping as soon as all fields are found:

1. **Embedded PDF metadata** (`doc.metadata` via PyMuPDF) — free, instant.
2. **Text layer** from the first few pages — free, fast, no OCR.
3. **OCR** (Tesseract) — only for the specific pages that step 2 found had no
   text layer (i.e. scanned/image PDFs). Never runs on pages that already
   have real text.
4. **Regex heuristics** on whatever text is now available (title = first
   plausible line on the cover page; author = "by NAME" / "© NAME" patterns;
   year = copyright-year patterns).
5. **Claude API** — called only for the fields still missing after all of the
   above, and only sent a short excerpt (not the whole document) to keep
   token cost minimal. Every stored field is tagged with its `_source` so you
   can audit how it was obtained and measure your actual AI usage rate.

Files are also deduplicated by content hash (SHA-256), so an identical PDF
saved under two filenames is never processed (or AI-billed) twice.

## Setup

```bash
# System dependency (OCR engine itself, not the Python wrapper)
sudo apt-get install tesseract-ocr

pip install -r requirements.txt
cp .env.example .env   # then fill in DATABASE_URL, WATCH_FOLDER, ANTHROPIC_API_KEY
```

Create the Postgres database referenced in `DATABASE_URL` (the app creates the
table itself on first run via `schema.sql`).

## Running

Two long-lived processes:

```bash
# Terminal 1: watches the folder, enqueues files (handles the initial 1000+ backfill too)
python watcher.py

# Terminal 2+: processes the queue -- run as many of these as you want in parallel
python worker.py
python worker.py   # a second one, a third one, etc. -- safe to run concurrently
```

In production, run each as a systemd service (or Docker container) so they
restart automatically and you can scale worker count independently of the
single watcher.

## Scaling notes

- **More throughput** → run more `worker.py` processes. Postgres's
  `SELECT ... FOR UPDATE SKIP LOCKED` guarantees no two workers claim the same
  row, so this requires no extra coordination code.
- **Minimizing AI spend** → the `ai_calls_made` and `*_source` columns let you
  query exactly what fraction of your corpus needed AI (`SELECT
  extraction_method, COUNT(*) FROM documents GROUP BY extraction_method`) and
  tune the heuristics in `extractors/heuristics.py` if that fraction is higher
  than expected — every regex you can add there is one less thing paying for
  a Claude call.
- **Reprocessing**: if you improve the heuristics or want to re-run AI with a
  better prompt, `UPDATE documents SET status='pending' WHERE ...` and the
  workers will pick the rows back up.
- **Bigger scale (10k+ files, multi-machine)**: the current design still
  works since Postgres is the shared coordination point — just point more
  workers at the same `DATABASE_URL` from different machines. If you outgrow
  simple polling, swapping to Celery + Redis is a drop-in replacement for
  `db.claim_next_pending()` / `db.save_result()`, but most workloads under
  ~100k documents won't need it.

## Schema

See `schema.sql`. Key columns: `status` (pending/processing/done/failed),
`title` / `author` / `publication_year`, and per-field `_source` columns
recording which method actually produced each value.
