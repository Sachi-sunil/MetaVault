import hashlib
import fitz  # PyMuPDF

from extracrors import embedded_metadata, text_extractor, ocr_extractor, heuristics, ai_extractor
import config


def compute_file_hash(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _missing_fields(result: dict) -> list[str]:
    return [f for f in ("title", "author", "publication_year") if not result.get(f)]


def process_file(filepath: str) -> dict:
    """Runs the full pipeline and returns a dict matching the `documents`
    table columns, ready for db.save_result(). Never raises -- errors are
    captured in the result so the worker can mark the row 'failed' and move on."""

    result = {
        "status": "done",
        "title": None, "author": None, "publication_year": None,
        "title_source": None, "author_source": None, "year_source": None,
        "extraction_method": None,
        "ai_calls_made": 0,
        "raw_text_excerpt": None,
        "error_message": None,
    }

    try:
        doc = fitz.open(filepath)
    except Exception as e:
        result["status"] = "failed"
        result["error_message"] = f"Could not open PDF: {e}"
        return result

    try:
        # --- Step 1: embedded metadata (cheapest -- no parsing at all) ---
        embedded = embedded_metadata.extract_embedded_metadata(doc)
        for field in ("title", "author", "publication_year"):
            if embedded.get(field):
                result[field] = embedded[field]
                result[f"{field}_source"] = "embedded"
        result["extraction_method"] = "embedded"

        if not _missing_fields(result):
            return result  # done -- no text extraction or AI needed at all

        # --- Step 2: text layer from first few pages ---
        text, pages_needing_ocr = text_extractor.extract_text_from_pages(doc)
        result["extraction_method"] = "text"

        # --- Step 3: OCR only the specific pages that lack a text layer ---
        if pages_needing_ocr:
            ocr_text = ocr_extractor.ocr_pages(doc, pages_needing_ocr)
            text = (text + "\n\n" + ocr_text).strip()
            result["extraction_method"] = "ocr"

        result["raw_text_excerpt"] = text[:4000] if text else None

        if not text.strip():
            # Nothing to work with at all (blank/corrupt/unsupported pages)
            pass
        else:
            # --- Step 4: cheap heuristics on whatever text we now have ---
            if not result["title"]:
                guess = heuristics.guess_title(text)
                if guess:
                    result["title"], result["title_source"] = guess, "heuristic"
            if not result["author"]:
                guess = heuristics.guess_author(text)
                if guess:
                    result["author"], result["author_source"] = guess, "heuristic"
            if not result["publication_year"]:
                guess = heuristics.guess_year(text)
                if guess:
                    result["publication_year"], result["year_source"] = guess, "heuristic"

            # --- Step 5: AI, only for whatever is STILL missing ---
            still_missing = _missing_fields(result)
            if still_missing and config.ANTHROPIC_API_KEY:
                ai_result = ai_extractor.extract_missing_fields(text, still_missing)
                for field in still_missing:
                    if ai_result.get(field):
                        result[field] = ai_result[field]
                        result[f"{field}_source"] = "ai"
                result["ai_calls_made"] = 1

        return result

    except Exception as e:
        result["status"] = "failed"
        result["error_message"] = str(e)
        return result

    finally:
        doc.close()