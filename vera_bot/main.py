"""main.py — FastAPI application for Vera bot."""
import sys
from contextlib import asynccontextmanager
from loguru import logger
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

import config
from store.context_store import ContextStore
from store.conversation_store import ConversationStore
from utils.suppression import SuppressionManager
from handlers.context_handler import handle_context
from handlers.tick_handler import handle_tick
from handlers.reply_handler import handle_reply

# ── Logging setup ────────────────────────────────────────────────────────────
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <7}</level> | {message}",
    level="INFO",
    colorize=True,
)

# ── Global state (in-memory, per-process) ────────────────────────────────────
ctx_store = ContextStore()
conv_store = ConversationStore()
suppression = SuppressionManager(
    cooldown_minutes=config.MERCHANT_COOLDOWN_MINUTES,
    max_unanswered=config.MAX_UNANSWERED_TURNS,
)

# ── Helper ──────────────────────────────────────────────────────────────────

def _is_llm_ready() -> bool:
    if config.LLM_PROVIDER == "anthropic":
        return bool(config.ANTHROPIC_API_KEY)
    if config.LLM_PROVIDER == "gemini":
        return bool(config.GEMINI_API_KEY)
    return bool(config.OPENROUTER_API_KEY)

# ── App lifecycle ────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Vera bot starting | provider={config.LLM_PROVIDER} model={config.LLM_MODEL} port={config.PORT}")
    if not _is_llm_ready():
        logger.warning(f"API key for {config.LLM_PROVIDER} is not set — LLM calls will fail!")
    yield
    logger.info("Vera bot shutting down")


app = FastAPI(
    title="Vera — magicpin Merchant AI Assistant",
    version=config.BOT_VERSION,
    description="WhatsApp-based merchant AI assistant for magicpin.",
    lifespan=lifespan,
)

# ── Exception handlers ───────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.url}: {exc}")
    return JSONResponse(status_code=500, content={"error": str(exc)})


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/v1/healthz", tags=["system"])
async def healthz():
    """Health check with context store counts."""
    counts = ctx_store.count_by_scope()
    total = len(ctx_store)
    return {
        "status": "ok",
        "version": config.BOT_VERSION,
        "provider": config.LLM_PROVIDER,
        "model": config.LLM_MODEL,
        "contexts_loaded": counts,
        "total_contexts": total,
        "llm_ready": _is_llm_ready(),
    }


@app.get("/v1/metadata", tags=["system"])
async def metadata():
    """Bot capability metadata."""
    return {
        "team_name": config.TEAM_NAME,
        "model": config.LLM_MODEL,
        "name": config.BOT_NAME,
        "version": config.BOT_VERSION,
        "vendor": config.BOT_VENDOR,
        "capabilities": [
            "proactive_messaging",
            "reply_handling",
            "auto_reply_detection",
            "intent_classification",
            "multi_category_support",
            "hindi_english_code_mix",
            "customer_facing_messages",
            "suppression_dedup",
            "multi_llm_support",
        ],
        "supported_providers": ["openrouter", "anthropic", "gemini"],
        "supported_trigger_kinds": [
            "research_digest", "regulation_change", "festival_upcoming",
            "ipl_match_today", "competitor_opened", "category_seasonal",
            "cde_opportunity", "supply_alert", "perf_dip", "perf_spike",
            "seasonal_perf_dip", "milestone_reached", "dormant_with_vera",
            "review_theme_emerged", "renewal_due", "winback_eligible",
            "curious_ask_due", "gbp_unverified", "active_planning_intent",
            "recall_due", "customer_lapsed_hard", "customer_lapsed_soft",
            "trial_followup", "chronic_refill_due", "appointment_tomorrow",
            "wedding_package_followup",
        ],
        "supported_categories": [
            "dentists", "salons", "restaurants", "gyms", "pharmacies"
        ],
        "supported_languages": [
            "english", "hi-en mix", "hi", "te-en mix", "kn-en mix", "ta-en mix"
        ],
        "max_tick_latency_seconds": config.MAX_TICK_LATENCY_SECONDS,
    }


@app.post("/v1/context", tags=["data"])
async def context_push(request: Request):
    """
    Receive a context push (category, merchant, customer, or trigger).
    
    Body: {scope, context_id, version, payload, delivered_at?}
    """
    body = await request.json()
    result = handle_context(body, ctx_store)
    
    if result.get("accepted"):
        status_code = 200
    elif "required" in result.get("reason", "") or "Invalid scope" in result.get("reason", ""):
        status_code = 400
    else:
        status_code = 409 # Stale version
        
    return JSONResponse(status_code=status_code, content=result)


@app.post("/v1/tick", tags=["core"])
async def tick(request: Request):
    """
    Proactive message composition tick.
    
    Body: {available_triggers: ["trigger_id_1", ...]}
    Returns: {actions: [{trigger_id, merchant_id, action, body, cta, ...}]}
    """
    body = await request.json()
    result = await handle_tick(body, ctx_store, conv_store, suppression)
    return result


@app.post("/v1/reply", tags=["core"])
async def reply(request: Request):
    """
    Handle a merchant reply.
    
    Body: {conversation_id, merchant_id, message, customer_id?}
    Returns: {action: send|wait|end, body?, cta?, wait_seconds?, rationale}
    """
    body = await request.json()
    result = await handle_reply(body, ctx_store, conv_store, suppression)
    return result


# ── Dev entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.HOST,
        port=config.PORT,
        reload=True,
        log_level="info",
    )
