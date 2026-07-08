import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io

import config


def ocr_pages(doc: fitz.Document, page_numbers: list[int]) -> str:
    """Render the given pages to images and run Tesseract OCR on them.
    Only called for pages that text_extractor flagged as image-only, so we
    never pay the (much higher) OCR cost on pages that already have a text layer."""
    text_chunks = []

    for page_num in page_numbers:
        page = doc[page_num]
        # 300 DPI-ish zoom for decent OCR accuracy without being too slow
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        page_text = pytesseract.image_to_string(img, lang=config.OCR_LANGUAGE)
        text_chunks.append(page_text.strip())

    return "\n\n".join(text_chunks)