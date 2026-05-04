"""store/context_store.py — In-memory context store for all 4 context types."""
from threading import RLock
from loguru import logger


class ContextStore:
    """Thread-safe in-memory store keyed by (scope, context_id).
    
    Supports version-gated updates — a put() with a stale version is ignored.
    """

    def __init__(self):
        self._store: dict[tuple[str, str], dict] = {}
        self._lock = RLock()

    def put(self, scope: str, context_id: str, version: int, payload: dict) -> bool:
        """Store a context payload.  Returns True if stored/idempotent, False if stale."""
        key = (scope, context_id)
        with self._lock:
            current = self._store.get(key)
            if current and current["version"] > version:
                logger.debug(f"Stale context ignored: {scope}/{context_id} v{version} < current v{current['version']}")
                return False
            
            # If version is the same, it's a no-op but still "accepted" (idempotent)
            if current and current["version"] == version:
                logger.debug(f"Idempotent context push: {scope}/{context_id} v{version} already exists")
                return True

            self._store[key] = {"version": version, "payload": payload}
            logger.info(f"Context stored: {scope}/{context_id} v{version}")
            return True

    def get(self, scope: str, context_id: str) -> dict | None:
        """Retrieve the payload for (scope, context_id). None if not found."""
        key = (scope, context_id)
        with self._lock:
            entry = self._store.get(key)
            return entry["payload"] if entry else None

    def get_version(self, scope: str, context_id: str) -> int:
        """Return current version number, 0 if not present."""
        key = (scope, context_id)
        with self._lock:
            entry = self._store.get(key)
            return entry["version"] if entry else 0

    def count_by_scope(self) -> dict[str, int]:
        """Return count of stored contexts per scope."""
        counts: dict[str, int] = {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}
        with self._lock:
            for (scope, _) in self._store:
                counts[scope] = counts.get(scope, 0) + 1
        return counts

    def list_ids(self, scope: str) -> list[str]:
        """Return all context_ids for a given scope."""
        with self._lock:
            return [ctx_id for (s, ctx_id) in self._store if s == scope]

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)
