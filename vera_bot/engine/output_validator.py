"""engine/output_validator.py — Post-LLM validation and quality checks."""
from loguru import logger


def validate_and_fix(
    composed: dict,
    merchant: dict,
    category: dict,
    conversation_history: list[dict],
) -> dict | None:
    """
    Validate the LLM output against quality rules.
    Returns the (possibly fixed) dict, or None if fatally invalid.
    """
    body = composed.get("body", "")

    # ── Fatal checks ──────────────────────────────────────────────────────
    if not body or len(body.strip()) < 10:
        logger.warning("Validation failed: empty or very short body")
        return None

    # ── Verbatim repeat check ─────────────────────────────────────────────
    prior_bot_bodies = [t["body"] for t in conversation_history if t.get("role") == "bot"]
    if body.strip() in [b.strip() for b in prior_bot_bodies]:
        logger.warning("Validation failed: verbatim repeat of prior bot message")
        return None

    # ── Taboo word check ──────────────────────────────────────────────────
    taboos = category.get("voice", {}).get("vocab_taboo", [])
    body_lower = body.lower()
    for taboo in taboos:
        if taboo.lower() in body_lower:
            logger.warning(f"Taboo word found in output: '{taboo}' — flagging for retry")
            # Return None to trigger retry at caller level
            return None

    # ── Soft fixes ────────────────────────────────────────────────────────
    if "cta" not in composed or not composed["cta"]:
        composed["cta"] = "open_ended"

    if "send_as" not in composed or composed["send_as"] not in ("vera", "merchant_on_behalf"):
        composed["send_as"] = "vera"

    if not composed.get("rationale"):
        composed["rationale"] = "Responding to merchant trigger"

    if "template_params" not in composed:
        composed["template_params"] = []

    # ── Length check (soft — log only) ────────────────────────────────────
    if len(body) > 350:
        logger.warning(f"Body too long ({len(body)} chars) — consider trimming")
        # Trim rather than reject
        composed["body"] = body[:350].rsplit(" ", 1)[0] + "…"

    logger.debug(f"Validation passed | body_len={len(composed['body'])} cta={composed['cta']}")
    return composed


def is_fatal_failure(composed: dict | None) -> bool:
    """True if compose result is unusable."""
    if not composed:
        return True
    return not composed.get("body") or len(composed["body"].strip()) < 10
