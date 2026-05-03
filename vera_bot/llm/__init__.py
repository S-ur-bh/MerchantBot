"""llm/__init__.py — LLM client factory."""
from loguru import logger
import config

def get_llm_client():
    """
    Returns the appropriate LLM client module based on config.LLM_PROVIDER.
    Each returned module is expected to have a 'compose_message_safe' function.
    """
    provider = config.LLM_PROVIDER
    
    if provider == "anthropic":
        from llm import anthropic_client
        return anthropic_client
    elif provider == "gemini":
        from llm import gemini_client
        return gemini_client
    elif provider == "openrouter":
        from llm import openrouter_client
        return openrouter_client
    else:
        logger.warning(f"Unknown LLM_PROVIDER '{provider}', falling back to OpenRouter")
        from llm import openrouter_client
        return openrouter_client

def compose_message_safe(user_prompt: str, fallback: dict | None = None) -> dict:
    """Convenience wrapper that routes to the configured provider."""
    client = get_llm_client()
    return client.compose_message_safe(user_prompt, fallback=fallback)
