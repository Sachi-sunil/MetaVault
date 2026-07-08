import json
import anthropic

import config

_client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

SYSTEM_PROMPT = (
    "You extract bibliographic metadata from a document excerpt. "
    "Respond with ONLY a JSON object, no markdown fences, no commentary. "
    'Schema: {"title": string|null, "author": string|null, "publication_year": integer|null}. '
    "Use null for any field you cannot determine with reasonable confidence. "
    "Do not guess a plausible-sounding value -- null is better than a wrong guess."
)


def extract_missing_fields(text_excerpt: str, missing_fields: list[str]) -> dict:
    """Ask Claude to fill in only the fields we couldn't get any other way.
    `text_excerpt` should already be trimmed (first page or two) by the caller
    to keep token usage -- and cost -- minimal."""
    user_prompt = (
        f"Fields needed: {', '.join(missing_fields)}\n\n"
        f"Document excerpt:\n---\n{text_excerpt[:6000]}\n---"
    )

    response = _client.messages.create(
        model=config.AI_MODEL,
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw = response.content[0].text.strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {}

    return {
        "title": parsed.get("title"),
        "author": parsed.get("author"),
        "publication_year": parsed.get("publication_year"),
    }