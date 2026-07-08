import re
from datetime import datetime

CURRENT_YEAR = datetime.now().year

AUTHOR_PATTERNS = [
    re.compile(r"\bby\s+([A-Z][a-zA-Z.\-']+(?:\s+[A-Z][a-zA-Z.\-']+){1,3})", re.MULTILINE),
    re.compile(r"©\s*\d{4}\s+([A-Z][a-zA-Z.\-']+(?:\s+[A-Z][a-zA-Z.\-']+){1,3})"),
    re.compile(r"\bAuthor[s]?:\s*([A-Z][a-zA-Z.\-']+(?:\s+[A-Z][a-zA-Z.\-']+){1,3})", re.IGNORECASE),
]

YEAR_PATTERNS = [
    re.compile(r"©\s*(\d{4})"),
    re.compile(r"\bCopyright\s*(?:\(c\))?\s*(\d{4})", re.IGNORECASE),
    re.compile(r"\bPublished\s+in\s+(\d{4})", re.IGNORECASE),
    re.compile(r"\b(19\d{2}|20\d{2})\b"),  # last-resort: any plausible 4-digit year
]


def guess_title(text: str) -> str | None:
    """Heuristic: the title is usually one of the first few non-trivial lines
    on the cover page -- short, not all-caps boilerplate, no trailing period."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in lines[:15]:
        if 4 <= len(line) <= 140 and not line.lower().startswith(("page ", "chapter", "table of contents")):
            return line
    return None


def guess_author(text: str) -> str | None:
    for pattern in AUTHOR_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    return None


def guess_year(text: str) -> int | None:
    for pattern in YEAR_PATTERNS:
        match = pattern.search(text)
        if match:
            year = int(match.group(1))
            if 1400 <= year <= CURRENT_YEAR:
                return year
    return None