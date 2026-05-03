"""engine/composer.py — Master compose function orchestrating all engine modules."""
from loguru import logger

from engine import trigger_router, prompt_builder, output_validator
from llm import compose_message_safe


MAX_COMPOSE_RETRIES = 2


def compose(
    category: dict,
    merchant: dict,
    trigger: dict,
    customer: dict | None = None,
    conversation_history: list[dict] | None = None,
) -> dict | None:
    """
    Master compose function.
    Routes trigger → variant → builds prompt → calls OpenRouter → validates.
    Returns a validated message dict, or None on failure.
    """
    conv_history = conversation_history or []
    variant = trigger_router.route(trigger.get("kind", "generic"))

    logger.info(
        f"Composing | merchant={merchant.get('merchant_id')} "
        f"trigger={trigger.get('kind')} variant={variant}"
    )

    for attempt in range(1, MAX_COMPOSE_RETRIES + 1):
        # Build the prompt
        anti_repeat_note = ""
        if attempt > 1:
            anti_repeat_note = (
                "\n\nIMPORTANT: The previous attempt produced an invalid message (taboo word or repeat). "
                "Avoid ALL taboo words. Make the body distinctly different from any prior messages."
            )

        prompt = prompt_builder.build_proactive_prompt(
            category=category,
            merchant=merchant,
            trigger=trigger,
            customer=customer,
            conversation_history=conv_history,
            variant=variant,
        )

        if anti_repeat_note:
            prompt += anti_repeat_note

        # Call LLM
        composed = compose_message_safe(prompt)
        if not composed.get("body"):
            logger.warning(f"Compose attempt {attempt}: empty body from LLM")
            continue

        # Validate
        validated = output_validator.validate_and_fix(
            composed, merchant, category, conv_history
        )
        if validated:
            logger.info(f"Compose succeeded on attempt {attempt}")
            return validated

        logger.warning(f"Compose attempt {attempt}: validation failed, retrying…")

    logger.error(f"Compose failed after {MAX_COMPOSE_RETRIES} attempts")
    return None


def compose_reply(
    category: dict,
    merchant: dict,
    customer: dict | None,
    conversation_history: list[dict],
    intent: str,
    action_mode: bool = False,
) -> dict | None:
    """
    Compose a reply to a merchant message.
    """
    logger.info(
        f"Composing reply | merchant={merchant.get('merchant_id')} intent={intent} action_mode={action_mode}"
    )

    for attempt in range(1, MAX_COMPOSE_RETRIES + 1):
        prompt = prompt_builder.build_reply_prompt(
            category=category,
            merchant=merchant,
            customer=customer,
            conversation_history=conversation_history,
            intent=intent,
            action_mode=action_mode,
        )

        composed = compose_message_safe(prompt)
        if not composed.get("body"):
            continue

        validated = output_validator.validate_and_fix(
            composed, merchant, category, conversation_history
        )
        if validated:
            return validated

        logger.warning(f"Reply compose attempt {attempt}: validation failed")

    return None
