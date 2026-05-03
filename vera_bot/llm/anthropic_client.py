"""llm/anthropic_client.py — Direct Anthropic API wrapper."""
import json
import re
import time
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from anthropic import Anthropic, APIError, RateLimitError

import config

# Module-level client (singleton per process)
_client: Anthropic | None = None

# Re-use the same system prompt for consistency
from llm.openrouter_client import SYSTEM_PROMPT


def _get_client() -> Anthropic:
    global _client
    if _client is None:
        _client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


def _clean_json_response(text: str) -> str:
    """Strip markdown fences and any leading/trailing noise from LLM output."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


@retry(
    stop=stop_after_attempt(config.LLM_MAX_RETRIES),
    wait=wait_exponential(min=config.LLM_RETRY_MIN_WAIT, max=config.LLM_RETRY_MAX_WAIT),
    retry=retry_if_exception_type((APIError, RateLimitError, json.JSONDecodeError)),
    reraise=True,
)
def compose_message(user_prompt: str) -> dict:
    """Call Anthropic and return a parsed dict. Raises on failure after retries."""
    t0 = time.perf_counter()
    client = _get_client()

    response = client.messages.create(
        model=config.LLM_MODEL,
        max_tokens=config.LLM_MAX_TOKENS,
        temperature=config.LLM_TEMPERATURE,
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": user_prompt},
        ],
    )

    elapsed = time.perf_counter() - t0
    raw_text = response.content[0].text
    usage = response.usage
    logger.info(
        f"Anthropic responded in {elapsed:.2f}s | tokens={usage.input_tokens + usage.output_tokens if usage else '?'}"
    )

    cleaned = _clean_json_response(raw_text)
    result = json.loads(cleaned)
    return result


def compose_message_safe(user_prompt: str, fallback: dict | None = None) -> dict:
    """Compose a message, returning fallback dict on any failure."""
    try:
        return compose_message(user_prompt)
    except Exception as exc:
        logger.error(f"Anthropic compose failed: {exc}")
        if fallback:
            return fallback
        return {
            "body": "",
            "cta": "open_ended",
            "send_as": "vera",
            "rationale": f"Anthropic error: {str(exc)[:100]}",
            "template_params": [],
        }
