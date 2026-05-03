"""engine/intent_detector.py — Classifies merchant reply intent."""

COMMITMENT_SIGNALS_EN: list[str] = [
    "yes", "ok", "okay", "go ahead", "do it", "proceed",
    "sure", "please", "sounds good", "let's do it", "let me do it",
    "i want to join", "i want to", "sign me up", "go for it",
    "absolutely", "definitely", "of course", "agreed", "done",
    "please do", "please help", "please send", "please share",
]

COMMITMENT_SIGNALS_HI: list[str] = [
    "haan", "ha", "kar do", "theek hai", "bilkul", "judrna hai",
    "chalo", "sahi hai", "karo", "kijiye", "ji", "zaroor",
    "send karo", "bhejo", "share karo", "draft karo", "post karo",
    "chalega", "thik hai", "ho jayega", "batch do",
]

HOSTILE_SIGNALS: list[str] = [
    "stop", "unsubscribe", "spam", "don't message", "do not message",
    "mat bhejo", "band karo", "nahi chahiye", "remove me", "block",
    "harass", "disturb mat", "koi message mat", "stop karo",
    "mute", "report", "scam", "fraud", "fake",
]

NEGATIVE_SIGNALS: list[str] = [
    "no", "nahi", "nope", "not now", "later", "baad mein",
    "not interested", "abhi nahi", "think about it", "sochenge",
    "busy", "talk later", "will check", "not relevant",
]

QUESTION_INDICATORS: list[str] = [
    "?", "kya", "how", "what", "when", "where", "which", "why",
    "kaise", "kyun", "kab", "kitna", "kaun",
]


def classify_reply(message: str) -> str:
    """
    Classify a merchant reply message.
    Returns: 'commitment' | 'hostile' | 'negative' | 'question' | 'neutral'
    """
    if not message:
        return "neutral"

    msg_lower = message.lower().strip()

    # Hostile check first — highest priority
    if any(s in msg_lower for s in HOSTILE_SIGNALS):
        return "hostile"

    # Commitment check — with anti-negation guard
    has_commitment = any(s in msg_lower for s in COMMITMENT_SIGNALS_EN + COMMITMENT_SIGNALS_HI)
    has_negation = any(n in msg_lower for n in ["no", "nahi", "not", "mat", "nope"])
    if has_commitment and not has_negation:
        return "commitment"

    # Negative check
    if any(s in msg_lower for s in NEGATIVE_SIGNALS):
        return "negative"

    # Question check
    if "?" in message or any(q in msg_lower.split() for q in QUESTION_INDICATORS):
        return "question"

    return "neutral"
