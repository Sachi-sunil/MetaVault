import fitz  # PyMuPDF
import config


def extract_text_from_pages(doc: fitz.Document, max_pages: int = None):
    """Pull the text layer from the first `max_pages` pages.

    Returns (text, pages_needing_ocr) where pages_needing_ocr is a list of
    0-indexed page numbers that had (near) no extractable text -- i.e. they
    are likely scanned images and need OCR.
    """
    max_pages = max_pages or config.MAX_PAGES_FOR_TEXT
    n = min(max_pages, doc.page_count)

    text_chunks = []
    pages_needing_ocr = []

    for i in range(n):
        page_text = doc[i].get_text().strip()
        if len(page_text) < config.MIN_CHARS_FOR_REAL_TEXT:
            pages_needing_ocr.append(i)
        else:
            text_chunks.append(page_text)

    return "\n\n".join(text_chunks), pages_needing_ocr