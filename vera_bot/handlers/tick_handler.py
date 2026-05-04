"""handlers/tick_handler.py — /v1/tick endpoint logic (proactive message composition)."""
import asyncio
import time
from datetime import datetime, timezone
from loguru import logger

from store.context_store import ContextStore
from store.conversation_store import ConversationStore
from utils.suppression import SuppressionManager
from engine import trigger_router
from engine.composer import compose


# Maximum number of triggers to process per tick
MAX_TRIGGERS_PER_TICK = 20


def _is_expired(trigger: dict, now: datetime) -> bool:
    """True if the trigger's expires_at is in the past relative to 'now'."""
    expires_at = trigger.get("expires_at")
    if not expires_at:
        return False
    try:
        exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        return exp < now
    except Exception:
        return False


def _priority_score(trigger: dict) -> float:
    """Compute a priority score for sorting (higher = process first)."""
    urgency = trigger.get("urgency", 2)
    # Boost by recency if created_at is available
    return float(urgency)


async def handle_tick(body: dict, ctx_store: ContextStore,
                      conv_store: ConversationStore,
                      suppression: SuppressionManager) -> dict:
    """
    Process a /v1/tick call.
    
    Expected body:
    {
        "now": "2026-04-26T10:35:00Z",
        "available_triggers": ["trigger_id_1", "trigger_id_2", ...]
    }
    
    Returns: {"actions": []}
    """
    t_start = time.perf_counter()
    available_trigger_ids: list[str] = body.get("available_triggers", [])
    
    # Parse 'now' from body or use current UTC time
    now_str = body.get("now")
    if now_str:
        try:
            now_dt = datetime.fromisoformat(now_str.replace("Z", "+00:00"))
        except ValueError:
            now_dt = datetime.now(timezone.utc)
    else:
        now_dt = datetime.now(timezone.utc)

    if not available_trigger_ids:
        logger.info("Tick called with no available triggers")
        return {"actions": []}

    logger.info(f"Tick: {len(available_trigger_ids)} triggers to evaluate | now={now_dt.isoformat()}")

    # ── 1. Collect and sort triggers ────────────────────────────────────────
    triggers_to_process: list[dict] = []
    for trigger_id in available_trigger_ids[:MAX_TRIGGERS_PER_TICK * 2]:
        trigger = ctx_store.get("trigger", trigger_id)
        if not trigger:
            logger.warning(f"Trigger not found: {trigger_id}")
            continue
        trigger["_id"] = trigger_id
        triggers_to_process.append(trigger)

    triggers_to_process.sort(key=_priority_score, reverse=True)

    # ── 2. Prepare tasks (respecting cooldowns + dedup per tick) ───────────
    tasks = []
    task_metadata = []
    merchants_this_tick = set()

    for trigger in triggers_to_process:
        if len(tasks) >= MAX_TRIGGERS_PER_TICK:
            break

        trigger_id = trigger.get("_id") or trigger.get("id", "unknown")
        suppression_key = trigger.get("suppression_key", trigger_id)
        merchant_id = trigger.get("payload", {}).get("merchant_id") or trigger.get("merchant_id")
        urgency = trigger.get("urgency", 2)
        kind = trigger.get("kind", "generic")

        if _is_expired(trigger, now_dt):
            continue
        if suppression.is_suppressed(suppression_key):
            continue
        if not merchant_id:
            continue
        
        # Don't send multiple messages to the same merchant in one tick
        if merchant_id in merchants_this_tick:
            continue
        if suppression.in_cooldown(merchant_id, urgency=urgency, kind=kind):
            continue

        merchant = ctx_store.get("merchant", merchant_id)
        if not merchant:
            continue

        conv_id = f"{merchant_id}:main"
        if suppression.should_give_up(conv_id):
            continue

        # Load contexts
        category_slug = merchant.get("category_slug", "")
        category = ctx_store.get("category", category_slug)
        if not category:
            continue

        customer = None
        customer_id = trigger.get("payload", {}).get("customer_id") or trigger.get("customer_id")
        if customer_id:
            customer = ctx_store.get("customer", customer_id)

        conversation_history = conv_store.get_history(conv_id)

        # Prepare task
        merchants_this_tick.add(merchant_id)
        tasks.append(
            asyncio.to_thread(
                compose,
                category=category,
                merchant=merchant,
                trigger=trigger,
                customer=customer,
                conversation_history=conversation_history,
            )
        )
        task_metadata.append({
            "trigger_id": trigger_id,
            "merchant_id": merchant_id,
            "suppression_key": suppression_key,
            "customer_id": customer_id,
            "conv_id": conv_id,
            "kind": kind,
        })

    if not tasks:
        return {"actions": []}

    # ── 3. Execute in parallel ───────────────────────────────────────────
    logger.info(f"Executing {len(tasks)} composition tasks in parallel")
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # ── 4. Collect actions ───────────────────────────────────────────────
    actions: list[dict] = []
    for i, result in enumerate(results):
        meta = task_metadata[i]
        
        if isinstance(result, Exception):
            logger.error(f"Task failed for trigger {meta['trigger_id']}: {result}")
            continue
        if not result:
            continue

        # Record success
        conv_store.add_turn(meta["conv_id"], "bot", result["body"], {
            "trigger_id": meta["trigger_id"],
            "cta": result.get("cta"),
        })
        suppression.suppress(meta["suppression_key"])
        suppression.record_send(meta["merchant_id"], kind=meta.get("kind"))
        suppression.increment_unanswered(meta["conv_id"])

        action = {
            "trigger_id": meta["trigger_id"],
            "merchant_id": meta["merchant_id"],
            "action": "send",
            "body": result["body"],
            "cta": result.get("cta", "open_ended"),
            "send_as": result.get("send_as", "vera"),
            "rationale": result.get("rationale", ""),
            "suppression_key": meta["suppression_key"],
            "template_params": result.get("template_params", []),
        }
        if meta["customer_id"]:
            action["customer_id"] = meta["customer_id"]
        
        actions.append(action)

    elapsed_total = time.perf_counter() - t_start
    logger.info(f"Tick completed: {len(actions)} actions in {elapsed_total:.2f}s")
    return {"actions": actions}
