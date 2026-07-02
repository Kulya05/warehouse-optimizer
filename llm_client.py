"""Local Ollama integration for generating the final manager briefing."""

from __future__ import annotations

import json
from typing import Any

try:
    import httpx
except ImportError:
    httpx = None

from config import OLLAMA_MODEL, OLLAMA_URL


SYSTEM_PROMPT = """You are an Operations Analyst for a logistics operation.
Your job is to generate a concise daily briefing for the warehouse manager.

Rules:
- Be factual and data-driven. No filler phrases.
- Use clear sections with emoji indicators.
- Always highlight critical issues first.
- Recommend 2-3 specific actions at the end.
- If something is unclear or missing from data, say so explicitly.
- Keep the briefing under 300 words.
- Use numbers, not vague descriptions.
- Do not invent facts that are not present in the processed summary.
- When mentioning a specific issue, include source file and row if provided.
"""


def check_ollama_status(model: str = OLLAMA_MODEL) -> bool:
    """Return True when the local Ollama endpoint can answer a tiny request."""
    if httpx is None:
        return False

    try:
        response = httpx.post(
            OLLAMA_URL,
            json={"model": model, "prompt": "ok", "stream": False},
            timeout=10.0,
        )
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def generate_briefing_with_ollama(
    summary: dict[str, Any],
    model: str = OLLAMA_MODEL,
) -> str | None:
    """Generate a briefing locally with Ollama, returning None on failure."""
    if httpx is None:
        return None

    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        "Generate today's daily operations briefing from this processed "
        "operational summary only:\n"
        f"{json.dumps(summary, indent=2, default=str)}"
    )

    try:
        response = httpx.post(
            OLLAMA_URL,
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=120.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        print(f"Ollama unavailable, using local briefing fallback: {exc}")
        return None

    data = response.json()
    return str(data.get("response", "")).strip() or None
