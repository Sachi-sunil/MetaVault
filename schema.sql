CREATE TABLE IF NOT EXISTS documents (
    id                  SERIAL PRIMARY KEY,
    filepath            TEXT UNIQUE NOT NULL,
    file_hash           TEXT NOT NULL,

    status              TEXT NOT NULL DEFAULT 'pending',
    -- pending -> processing -> done | failed

    title               TEXT,
    author              TEXT,
    publication_year    INTEGER,

    -- where each field came from, for auditability / debugging:
    -- 'embedded' | 'heuristic' | 'ocr_heuristic' | 'ai' | NULL (not found)
    title_source        TEXT,
    author_source       TEXT,
    year_source          TEXT,

    -- 'embedded' | 'text' | 'ocr'  (highest-effort method actually used on this file)
    extraction_method   TEXT,

    ai_calls_made       INTEGER NOT NULL DEFAULT 0,
    raw_text_excerpt    TEXT,           -- first pages of text, kept for debugging/re-processing
    error_message       TEXT,

    created_at          TIMESTAMP NOT NULL DEFAULT now(),
    updated_at          TIMESTAMP NOT NULL DEFAULT now(),
    processed_at        TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents(file_hash);