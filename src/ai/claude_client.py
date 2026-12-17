"""Small Anthropic Messages API client with a safe failure mode.

Every caller in this repo has a deterministic fallback, so this helper
returns ``None`` on any network, HTTP, or response-shape problem instead
of raising. A data pipeline should degrade to its fallback path when the
LLM is unavailable, not crash.
"""

import logging
import os

import requests

logger = logging.getLogger(__name__)

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-sonnet-4-20250514"
TIMEOUT_SECONDS = 30


def get_api_key() -> str:
    return os.environ.get("ANTHROPIC_API_KEY", "")


def call_claude(prompt: str, max_tokens: int, api_key: str | None = None) -> str | None:
    """Return Claude's reply text, or None if the call fails for any reason."""
    key = get_api_key() if api_key is None else api_key
    if not key:
        return None
    try:
        resp = requests.post(
            API_URL,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json={
                "model": MODEL,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        blocks = resp.json().get("content", [])
        text = "".join(
            block.get("text", "") for block in blocks if block.get("type") == "text"
        ).strip()
        return text or None
    except (requests.RequestException, ValueError, AttributeError) as exc:
        logger.warning("Claude API call failed (%s); using fallback", exc)
        return None
