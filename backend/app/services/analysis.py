"""Normalize Gemini ticker and report responses before persistence."""

import json
import re


def response_text(content: object) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""

    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
            continue
        if isinstance(block, dict):
            text = block.get("text") if block.get("type", "text") == "text" else None
        else:
            text = getattr(block, "text", None)
        if isinstance(text, str):
            parts.append(text)
    return "".join(parts).strip()


def parse_report(content: object) -> tuple[str, int]:
    text = response_text(content)
    if not text:
        raise ValueError("Empty model response")

    start, end = text.find("{"), text.rfind("}")
    if start < 0 or (start > 0 and '"markdown"' not in text and '"score"' not in text):
        if text.lower().startswith("```json") or text in {"null", "[]", '""', "true", "false"}:
            raise ValueError("Missing report object")
        return text, 50

    if end <= start:
        raise ValueError("Incomplete report object")
    payload = text[start:end + 1]
    try:
        # The model sometimes emits literal line breaks inside its Markdown field.
        parsed = json.loads(payload, strict=False)
    except json.JSONDecodeError:
        # Preserve the existing fallback for unescaped quotes in the final field.
        match = re.search(r'"markdown"\s*:\s*"(.*)"\s*\}$', payload, re.DOTALL)
        if not match:
            raise ValueError("Malformed report object") from None
        score_match = re.search(r'"score"\s*:\s*(\d{1,3})\s*,', payload[:match.start()])
        parsed = {
            "markdown": match.group(1).replace(r'\"', '"'),
            "score": int(score_match.group(1)) if score_match else 50,
        }

    markdown = parsed.get("markdown")
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("Missing report text")

    score = parsed.get("score")
    if isinstance(score, str) and re.fullmatch(r"[0-9]{1,3}", score.strip()):
        score = int(score)
    if type(score) is not int or not 0 <= score <= 100:
        score = 50
    return markdown, score
