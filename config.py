import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
WATCH_FOLDER = os.environ["WATCH_FOLDER"]

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
AI_MODEL = os.environ.get("AI_MODEL", "claude-haiku-4-5-20251001")

MAX_PAGES_FOR_TEXT = int(os.environ.get("MAX_PAGES_FOR_TEXT", 3))
MIN_CHARS_FOR_REAL_TEXT = int(os.environ.get("MIN_CHARS_FOR_REAL_TEXT", 40))
OCR_LANGUAGE = os.environ.get("OCR_LANGUAGE", "eng")

POLL_INTERVAL_SECONDS = float(os.environ.get("POLL_INTERVAL_SECONDS", 2))