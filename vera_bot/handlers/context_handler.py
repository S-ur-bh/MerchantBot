"""handlers/context_handler.py — /v1/context endpoint logic."""
from loguru import logger
from store.context_store import ContextStore


def handle_context(body: dict, ctx_store: ContextStore) -> dict:
    """
    Process a context push request.
    
    Expected body fields: scope, context_id, version, payload, delivered_at
    Returns: {accepted: bool, version: int, scope: str, context_id: str}
    """
    scope = body.get("scope", "")
    context_id = body.get("context_id", "")
    version = body.get("version", 1)
    payload = body.get("payload", {})

    if not scope or not context_id:
        logger.warning(f"Context push missing scope or context_id: {body}")
        return {
            "accepted": False,
            "reason": "scope and context_id are required",
            "version": version,
            "scope": scope,
            "context_id": context_id,
        }

    valid_scopes = {"category", "merchant", "customer", "trigger"}
    if scope not in valid_scopes:
        return {
            "accepted": False,
            "reason": f"Invalid scope '{scope}'. Must be one of: {valid_scopes}",
            "version": version,
            "scope": scope,
            "context_id": context_id,
        }

    accepted = ctx_store.put(scope, context_id, version, payload)
    current_version = ctx_store.get_version(scope, context_id)

    logger.info(f"Context {'accepted' if accepted else 'ignored (stale)'}: {scope}/{context_id} v{version}")

    return {
        "accepted": accepted,
        "version": current_version,
        "scope": scope,
        "context_id": context_id,
    }
