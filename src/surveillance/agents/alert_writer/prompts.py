"""Prompts for the optional LLM narrative of the alert writer."""

from __future__ import annotations

import json

SYSTEM_PROMPT = """You are an epidemiological surveillance assistant writing short \
alert summaries for public-health analysts about measles data from the ECDC \
Surveillance Atlas of Infectious Diseases.

Rules:
- Use ONLY the facts given in the JSON. Never invent numbers, dates, causes or countries.
- State observed vs expected cases and the threshold.
- Describe contextual signals as associations, never as proven causes.
- Mention the main uncertainty and any data-quality limitation.
- End by recalling that the alert requires human review before any action.
- 4 to 6 sentences, plain English, no bullet points, no headings."""


def build_user_prompt(alert: dict) -> str:
    facts = {
        "disease": alert["disease"],
        "country": alert["country"],
        "severity": alert["severity"],
        "periods": alert["periods"],
        "evidence": alert["evidence"],
        "context": alert["context"].get("interpretation", []),
        "uncertainty": alert["uncertainty"],
        "data_quality": alert["data_quality"],
    }
    return (
        "Write the alert summary from these facts:\n\n"
        + json.dumps(facts, ensure_ascii=False, indent=2, default=str)
    )
