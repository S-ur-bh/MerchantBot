"""utils/suppression.py — Suppression key dedup and merchant rate-control."""
from datetime import datetime, timezone, timedelta
from threading import RLock
from loguru import logger


class SuppressionManager:
    """Manages deduplication keys, per-merchant cooldowns, and unanswered-turn tracking."""

    def __init__(self, cooldown_minutes: int = 60, max_unanswered: int = 3):
        self._keys: set[str] = set()
        self._merchant_cooldown: dict[str, datetime] = {}  # merchant_id → last_sent
        self._merchant_kind_cooldown: dict[str, dict[str, datetime]] = {} # merchant_id → {kind → last_sent}
        self._unanswered_turns: dict[str, int] = {}        # conv_id → count
        self._lock = RLock()
        self._cooldown_minutes = cooldown_minutes
        self._max_unanswered = max_unanswered

    # ── Suppression keys ─────────────────────────────────────────────────

    def is_suppressed(self, key: str) -> bool:
        with self._lock:
            return key in self._keys

    def suppress(self, key: str) -> None:
        with self._lock:
            self._keys.add(key)
        logger.debug(f"Suppressed: {key}")

    # ── Merchant cooldown ─────────────────────────────────────────────────

    def in_cooldown(self, merchant_id: str, urgency: int = 2, kind: str | None = None) -> bool:
        """
        True if a message was sent recently. 
        Urgency-aware: higher urgency (4-5) has shorter cooldown.
        Kind-aware: prevent sending same kind of content too frequently.
        """
        with self._lock:
            # 1. Global merchant cooldown
            last_global = self._merchant_cooldown.get(merchant_id)
            if last_global:
                # High urgency (4-5) reduced cooldown: 10 mins
                # Medium urgency (3) reduced cooldown: 30 mins
                # Low urgency (1-2) default cooldown: 60 mins
                cooldown_map = {5: 10, 4: 10, 3: 30, 2: 60, 1: 120}
                mins = cooldown_map.get(urgency, self._cooldown_minutes)
                
                elapsed = (datetime.now(timezone.utc) - last_global).total_seconds()
                if elapsed < mins * 60:
                    return True

            # 2. Kind-specific cooldown (prevent same trigger type spam)
            if kind:
                last_kind = self._merchant_kind_cooldown.get(merchant_id, {}).get(kind)
                if last_kind:
                    # Don't send the same KIND of message more than once every 24 hours
                    # unless it's extremely urgent (urgency 5)
                    kind_cooldown_mins = 1440 if urgency < 5 else 60
                    elapsed_kind = (datetime.now(timezone.utc) - last_kind).total_seconds()
                    if elapsed_kind < kind_cooldown_mins * 60:
                        return True

            return False

    def record_send(self, merchant_id: str, kind: str | None = None) -> None:
        """Record that a message was just sent to this merchant."""
        now = datetime.now(timezone.utc)
        with self._lock:
            self._merchant_cooldown[merchant_id] = now
            if kind:
                if merchant_id not in self._merchant_kind_cooldown:
                    self._merchant_kind_cooldown[merchant_id] = {}
                self._merchant_kind_cooldown[merchant_id][kind] = now

    # ── Unanswered turn tracking ──────────────────────────────────────────

    def increment_unanswered(self, conv_id: str) -> int:
        """Increment unanswered counter and return new count."""
        with self._lock:
            self._unanswered_turns[conv_id] = self._unanswered_turns.get(conv_id, 0) + 1
            return self._unanswered_turns[conv_id]

    def reset_unanswered(self, conv_id: str) -> None:
        """Reset counter (merchant replied)."""
        with self._lock:
            self._unanswered_turns[conv_id] = 0

    def should_give_up(self, conv_id: str) -> bool:
        """True if we've sent ≥ max_unanswered messages with no merchant reply."""
        with self._lock:
            return self._unanswered_turns.get(conv_id, 0) >= self._max_unanswered
