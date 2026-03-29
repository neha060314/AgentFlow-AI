import json
import re

def extract_json(text: str):
    """
    Robust JSON extractor for LLM outputs.
    Handles arrays and objects safely.
    """

    if not text:
        raise ValueError("Empty LLM response")

    # Remove markdown code blocks
    if "```" in text:
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else parts[0]
        if text.strip().startswith("json"):
            text = text.strip()[4:]

    # Normalize quotes and clean text
    text = text.replace("'", '"').replace('\r', '').strip()

    # Try JSON ARRAY first
    match = re.search(r'\[\s*{.*?}\s*\]', text, re.DOTALL)
    if match:
        return json.loads(match.group())

    # Try JSON OBJECT fallback
    match = re.search(r'\{\s*".*?"\s*:\s*.*?\}', text, re.DOTALL)
    if match:
        return json.loads(match.group())

    raise ValueError("No valid JSON found")