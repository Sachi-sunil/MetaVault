import re
import fitz  # PyMuPDF


def extract_embedded_metadata(doc: fitz.Document) -> dict:
    """Read the PDF's built-in metadata dictionary. Returns whichever of
    title/author/year it can find; missing fields are left as None so the
    pipeline knows to keep looking."""
    meta = doc.metadata or {}

    title = (meta.get("title") or "").strip() or None
    author = (meta.get("author") or "").strip() or None

    year = None
    # PDF dates look like "D:20180523120000+00'00'"
    for date_field in ("creationDate", "modDate"):
        raw = meta.get(date_field) or ""
        match = re.search(r"D:(\d{4})", raw)
        if match:
            year = int(match.group(1))
            break

    # Guard against junk: many PDF producers stamp "Untitled" / the filename / a tool name
    if title and title.lower() in {"untitled", "untitled document", "microsoft word"}:
        title = None

    return {"title": title, "author": author, "publication_year": year}