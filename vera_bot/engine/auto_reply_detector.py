"""engine/auto_reply_detector.py — Detects WhatsApp Business auto-replies."""

AUTO_REPLY_PATTERNS: list[str] = [
    "thank you for contacting",
    "thanks for reaching out",
    "we will get back to you",
    "we'll get back to you",
    "this is an automated",
    "automated message",
    "automated response",
    "dhanyavaad aapke message ke liye",
    "aapka message mil gaya",
    "please leave a message",
    "out of office",
    "currently unavailable",
    "not available right now",
    "unable to respond",
    "main ek automated",
    "main automated assistant",
    "team tak pahuncha",
    "hamari team tak pahuncha",
    "shukriya aapke message",
    "hum jald hi",
    "our team will respond",
    "will contact you shortly",
    "we have received your message",
    "aapki jaankari ke liye",
]


def is_auto_reply(message: str, conversation_history: list[dict] | None = None) -> bool:
    """
    Detect if a merchant message is a WhatsApp Business auto-reply.
    
    Detection heuristics:
    1. Pattern-match against known auto-reply phrases (English + Hinglish)
    2. Verbatim repeat of the same message ≥2 times in conversation history
    """
    if not message:
        return False

    msg_lower = message.lower().strip()

    # Heuristic 1: Pattern match
    if any(pattern in msg_lower for pattern in AUTO_REPLY_PATTERNS):
        return True

    # Heuristic 2: Same message appeared before in merchant turns
    if conversation_history:
        prior_merchant_msgs = [
            t["body"].strip()
            for t in conversation_history
            if t.get("role") == "merchant"
        ]
        if prior_merchant_msgs.count(message.strip()) >= 2:
            # If they've sent the exact same message 2 times before (total 3 times) → auto-reply
            return True

    return False
