"""Groq API integration for generating the final manager briefing."""

from __future__ import annotations

import json
import os
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:  # Allows the local fallback to work before dependencies are installed.
    load_dotenv = None

try:
    from groq import Groq
except ImportError:
    Groq = None

from config import GROQ_MODEL


SYSTEM_PROMPT = """You are an Operations Analyst for a logistics operation.
Your job is to generate a concise daily briefing for the warehouse manager.

Rules:
- Be factual and data-driven. No filler phrases.
- Use clear sections with emoji indicators
- Always highlight critical issues FIRST
- Recommend 2-3 specific actions at the end
- If something is unclear or missing from data, say so explicitly
- Keep the briefing under 300 words
- Use numbers, not vague descriptions
"""


def generate_briefing_with_groq(summary: dict[str, Any]) -> str | None:
    """Generate a briefing with Groq, returning None when API use is unavailable."""
    if load_dotenv is not None:
        load_dotenv()

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or Groq is None:
        return None

    client = Groq(api_key=api_key)
    prompt = (
        "Generate today's daily operations briefing from this processed operational "
        f"summary only:\n{json.dumps(summary, indent=2, default=str)}"
    )

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            max_completion_tokens=700,
            temperature=0.2,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
    except Exception as exc:
        print(f"Groq API unavailable, using local briefing fallback: {exc}")
        return None

    if not response.choices:
        return None

    return (response.choices[0].message.content or "").strip()
