"""store/conversation_store.py — In-memory conversation history and suppression keys."""
from datetime import datetime, timezone
from threading import RLock
from loguru import logger


class ConversationStore:
    """Stores conversation turns and suppression keys in memory."""

    def __init__(self):
        self._convs: dict[str, list[dict]] = {}
        self._suppression: set[str] = set()
        self._lock = RLock()

    # ── Conversation history ──────────────────────────────────────────────

    def add_turn(self, conv_id: str, role: str, body: str, metadata: dict | None = None) -> None:
        """Append a turn (role='bot'|'merchant'|'vera') to conversation history."""
        turn = {
            "role": role,
            "body": body,
            "ts": datetime.now(timezone.utc).isoformat(),
            **(metadata or {}),
        }
        with self._lock:
            self._convs.setdefault(conv_id, []).append(turn)
        logger.debug(f"Turn added [{conv_id}] role={role} len={len(body)}")

    def get_history(self, conv_id: str) -> list[dict]:
        """Return full conversation history for conv_id (empty list if not found)."""
        with self._lock:
            return list(self._convs.get(conv_id, []))

    def get_last_bot_body(self, conv_id: str) -> str | None:
        """Return the most recent bot message body, or None."""
        with self._lock:
            turns = self._convs.get(conv_id, [])
            for turn in reversed(turns):
                if turn["role"] == "bot":
                    return turn["body"]
        return None

    def has_sent_body(self, conv_id: str, body: str) -> bool:
        """True if this exact body was already sent by the bot in this conversation."""
        with self._lock:
            return any(
                t["body"] == body
                for t in self._convs.get(conv_id, [])
                if t.get("role") == "bot"
            )

    def turn_count(self, conv_id: str) -> int:
        """Total number of turns in conversation."""
        with self._lock:
            return len(self._convs.get(conv_id, []))

    def bot_turn_count(self, conv_id: str) -> int:
        """Number of bot turns in conversation."""
        with self._lock:
            return sum(1 for t in self._convs.get(conv_id, []) if t.get("role") == "bot")

    # ── Suppression keys ─────────────────────────────────────────────────

    def is_suppressed(self, key: str) -> bool:
        with self._lock:
            return key in self._suppression

    def suppress(self, key: str) -> None:
        with self._lock:
            self._suppression.add(key)
        logger.debug(f"Suppression key added: {key}")

    def get_all_suppression_keys(self) -> set[str]:
        with self._lock:
            return set(self._suppression)
