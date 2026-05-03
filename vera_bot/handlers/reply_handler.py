"""handlers/reply_handler.py — /v1/reply endpoint logic (reactive conversation)."""
from loguru import logger

from store.context_store import ContextStore
from store.conversation_store import ConversationStore
from utils.suppression import SuppressionManager
from engine.auto_reply_detector import is_auto_reply
from engine.intent_detector import classify_reply
from engine.composer import compose_reply


async def handle_reply(body: dict, ctx_store: ContextStore,
                       conv_store: ConversationStore,
                       suppression: SuppressionManager) -> dict:
    """
    Process a /v1/reply call.

    Expected body:
    {
        "conversation_id": "...",
        "merchant_id": "...",
        "message": "...",
        "customer_id": null  (optional)
    }
    
    Returns: {action, body?, cta?, wait_seconds?, rationale}
    """
    conversation_id: str = body.get("conversation_id", "")
    merchant_id: str = body.get("merchant_id", "")
    message: str = body.get("message", "")
    customer_id: str | None = body.get("customer_id")

    if not message or not merchant_id:
        return {
            "action": "wait",
            "wait_seconds": 300,
            "rationale": "Missing message or merchant_id",
        }

    history = conv_store.get_history(conversation_id)

    # ── 1. Auto-reply detection ──────────────────────────────────────────
    if is_auto_reply(message, history):
        logger.info(f"Auto-reply detected in conv {conversation_id}")
        conv_store.add_turn(conversation_id, "merchant", message, {"auto_reply": True})
        return {
            "action": "end",
            "rationale": "Auto-reply pattern detected; exiting gracefully to avoid automated loops",
        }

    # ── 2. Intent classification ─────────────────────────────────────────
    intent = classify_reply(message)
    logger.info(f"Reply intent: {intent} | conv={conversation_id}")

    # ── 3. Hostile / unsubscribe ─────────────────────────────────────────
    if intent == "hostile":
        conv_store.add_turn(conversation_id, "merchant", message, {"intent": "hostile"})
        return {
            "action": "end",
            "rationale": "Merchant signaled disinterest/hostility; gracefully exiting conversation",
        }

    # ── 4. Negative handling ─────────────────────────────────────────────
    conv_store.add_turn(conversation_id, "merchant", message, {"intent": intent})

    if intent == "negative":
        bot_turn_count = conv_store.bot_turn_count(conversation_id)
        if bot_turn_count >= 3:
            return {
                "action": "end",
                "rationale": "Three turns without positive engagement; exiting gracefully",
            }
        # Allow one more attempt with a different angle — fall through to compose

    # ── 5. Reset unanswered counter (merchant replied) ───────────────────
    suppression.reset_unanswered(conversation_id)

    # ── 6. Load contexts ─────────────────────────────────────────────────
    merchant = ctx_store.get("merchant", merchant_id)
    if not merchant:
        logger.warning(f"Merchant context not found for {merchant_id}")
        return {
            "action": "wait",
            "wait_seconds": 60,
            "rationale": f"Merchant context not loaded for {merchant_id}",
        }

    category_slug = merchant.get("category_slug", "")
    category = ctx_store.get("category", category_slug)
    if not category:
        logger.warning(f"Category context not found for {category_slug}")
        return {
            "action": "wait",
            "wait_seconds": 60,
            "rationale": f"Category context not loaded for {category_slug}",
        }

    customer = ctx_store.get("customer", customer_id) if customer_id else None

    # ── 7. Compose reply ─────────────────────────────────────────────────
    import asyncio
    action_mode = (intent == "commitment")
    full_history = conv_store.get_history(conversation_id)

    try:
        result = await asyncio.to_thread(
            compose_reply,
            category=category,
            merchant=merchant,
            customer=customer,
            conversation_history=full_history,
            intent=intent,
            action_mode=action_mode,
        )
    except Exception as exc:
        logger.error(f"Reply compose error: {exc}")
        result = None

    if not result:
        return {
            "action": "wait",
            "wait_seconds": 300,
            "rationale": "Validation failed; waiting before retry",
        }

    # ── 8. Record bot turn ───────────────────────────────────────────────
    conv_store.add_turn(conversation_id, "bot", result["body"], {
        "intent_responded_to": intent,
        "cta": result.get("cta"),
    })

    return {
        "action": "send",
        "body": result["body"],
        "cta": result.get("cta", "open_ended"),
        "send_as": result.get("send_as", "vera"),
        "rationale": result.get("rationale", ""),
    }
