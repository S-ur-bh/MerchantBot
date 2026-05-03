"""llm/gemini_client.py — Google Gemini API wrapper."""
import json
import re
import time
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import google.generativeai as genai

import config

# Re-use the same system prompt for consistency
from llm.openrouter_client import SYSTEM_PROMPT


def _configure():
    genai.configure(api_key=config.GEMINI_API_KEY)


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
    retry=retry_if_exception_type((Exception, json.JSONDecodeError)),
    reraise=True,
)
def compose_message(user_prompt: str) -> dict:
    """Call Gemini and return a parsed dict. Raises on failure after retries."""
    t0 = time.perf_counter()
    _configure()

    model = genai.GenerativeModel(
        model_name=config.LLM_MODEL,
        system_instruction=SYSTEM_PROMPT
    )

    response = model.generate_content(
        user_prompt,
        generation_config=genai.types.GenerationConfig(
            max_output_tokens=config.LLM_MAX_TOKENS,
            temperature=config.LLM_TEMPERATURE,
        )
    )

    elapsed = time.perf_counter() - t0
    raw_text = response.text
    logger.info(f"Gemini responded in {elapsed:.2f}s")

    cleaned = _clean_json_response(raw_text)
    result = json.loads(cleaned)
    return result


def compose_message_safe(user_prompt: str, fallback: dict | None = None) -> dict:
    """Compose a message, returning fallback dict on any failure."""
    try:
        return compose_message(user_prompt)
    except Exception as exc:
        logger.error(f"Gemini compose failed: {exc}")
        if fallback:
            return fallback
        return {
            "body": "",
            "cta": "open_ended",
            "send_as": "vera",
            "rationale": f"Gemini error: {str(exc)[:100]}",
            "template_params": [],
        }
