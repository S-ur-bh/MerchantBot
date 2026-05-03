"""config.py — Central configuration for Vera bot."""
import os
from dotenv import load_dotenv

load_dotenv()

# LLM Provider selection: "openrouter" | "anthropic" | "gemini"
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "openrouter").lower()

# OpenRouter settings
OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
OPENROUTER_SITE_URL: str = os.getenv("OPENROUTER_SITE_URL", "http://localhost:8080")
OPENROUTER_SITE_NAME: str = os.getenv("OPENROUTER_SITE_NAME", "Vera-MagicPin-Bot")

# Anthropic settings
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")

# Google Gemini settings
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# Shared LLM settings
LLM_MODEL: str = os.getenv("LLM_MODEL", "anthropic/claude-3.5-sonnet")
LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "600"))
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))

# Server
HOST: str = os.getenv("HOST", "0.0.0.0")
PORT: int = int(os.getenv("PORT", "8080"))

# Bot identity
BOT_NAME: str = "Vera"
TEAM_NAME: str = os.getenv("TEAM_NAME", "Vera Team")
BOT_VERSION: str = "1.0.0"
BOT_VENDOR: str = "magicpin"

# Suppression + rate control
MERCHANT_COOLDOWN_MINUTES: int = int(os.getenv("MERCHANT_COOLDOWN_MINUTES", "60"))
MAX_UNANSWERED_TURNS: int = int(os.getenv("MAX_UNANSWERED_TURNS", "3"))
MAX_TICK_LATENCY_SECONDS: int = 25  # hard limit per brief

# LLM retry
LLM_MAX_RETRIES: int = 2
LLM_RETRY_MIN_WAIT: int = 1
LLM_RETRY_MAX_WAIT: int = 5
