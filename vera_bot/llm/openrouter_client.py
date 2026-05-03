"""llm/openrouter_client.py — OpenRouter (OpenAI-compatible) API wrapper."""
import json
import re
import time
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from openai import OpenAI, APIError, RateLimitError

import config

# Module-level client (singleton per process)
_client: OpenAI | None = None

SYSTEM_PROMPT = """You are Vera, magicpin's merchant AI assistant. You compose short, specific \
WhatsApp messages for Indian merchants. You strictly follow voice rules per category and ONLY \
use facts present in the provided context — never hallucinate citations, statistics, or competitor names.

Output ONLY valid JSON matching this exact schema (no markdown, no extra text):
{
  "body": "<WhatsApp message text, concise and context-appropriate>",
  "cta": "open_ended | binary_yes_no | slot_booking | none",
  "send_as": "vera | merchant_on_behalf",
  "rationale": "<1 sentence: trigger-relevance + compulsion lever used>",
  "template_params": ["<param1>", "<param2>", "<param3>"]
}

Rules that NEVER bend:
1. Do NOT hallucinate — if a fact isn't in the context, don't write it.
2. ONE call-to-action only, placed at the END of the message body.
3. Use service+price patterns from the offer catalog (e.g., "Dental Cleaning @ ₹299") not generic "% off".
4. Never use taboo words for the category.
5. Never re-introduce yourself after the first message (no "Hi, I'm Vera from magicpin…" after turn 1).
6. send_as must be "merchant_on_behalf" only if a CustomerContext is provided.
7. body should be concise — aim for 150-250 characters, max 300.
"""


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        # OpenRouter expects specific headers for site ranking/identification
        _client = OpenAI(
            base_url=config.OPENROUTER_BASE_URL,
            api_key=config.OPENROUTER_API_KEY,
            default_headers={
                "HTTP-Referer": config.OPENROUTER_SITE_URL,
                "X-Title": config.OPENROUTER_SITE_NAME,
            },
        )
    return _client


def _clean_json_response(text: str) -> str:
    """Strip markdown fences and any leading/trailing noise from LLM output."""
    text = text.strip()
    # Remove ```json ... ``` or ``` ... ```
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
    """Call OpenRouter and return a parsed dict. Raises on failure after retries."""
    t0 = time.perf_counter()
    client = _get_client()

    response = client.chat.completions.create(
        model=config.LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=config.LLM_MAX_TOKENS,
        temperature=config.LLM_TEMPERATURE,
    )

    elapsed = time.perf_counter() - t0
    raw_text = response.choices[0].message.content
    usage = response.usage
    logger.info(
        f"LLM responded in {elapsed:.2f}s | tokens={usage.total_tokens if usage else '?'}"
    )

    cleaned = _clean_json_response(raw_text)
    result = json.loads(cleaned)
    return result


def compose_message_safe(user_prompt: str, fallback: dict | None = None) -> dict:
    """Compose a message, returning fallback dict on any failure."""
    try:
        return compose_message(user_prompt)
    except Exception as exc:
        logger.error(f"LLM compose failed: {exc}")
        if fallback:
            return fallback
        return {
            "body": "",
            "cta": "open_ended",
            "send_as": "vera",
            "rationale": f"LLM error: {str(exc)[:100]}",
            "template_params": [],
        }
