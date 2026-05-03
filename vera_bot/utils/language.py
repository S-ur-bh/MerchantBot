"""utils/language.py — Language preference instructions for LLM prompt injection."""

# Instructions injected into the prompt based on language preference
LANGUAGE_INSTRUCTIONS: dict[str, str] = {
    "hi-en mix": (
        "Use natural Hindi-English code-mix (Hinglish). "
        "Example: \"Dr. Meera ji, JIDA ka naya research aaya hai — aapke high-risk patients ke liye relevant hai. Kya hum draft karein?\"\n"
        "Mix naturally — use English for nouns/technical terms and Hindi for connectors/verbs.\n"
        "Hindi words that work well: \"aapke\", \"abhi\", \"kya\", \"kar sakte\", \"batao\", \"theek hai\", \"zaroor\", \"chalein\", \"dekhein\", \"samajh gaya\".\n"
        "If you are replying to a 'yes', use 'Done' or 'Draft ready hai' to show progress."
    ),
    "hi": (
        "Use primarily Hindi with technical terms in English (as they appear in clinical usage). "
        "Example: \"Dr. Meera ji, JIDA ki nayi research aai hai — high-risk patients ke liye fluoride recall 3 mahine mein karna zyada better hai. Kya main details bhejoon?\"\n"
        "Maintain professional respect using 'Ji' and formal pronouns like 'Aap'."
    ),
    "english": (
        "Use clean, professional Indian English. No Hindi unless the merchant's name is Hindi-derived. "
        "Example: \"Dr. Meera, JIDA released a new research item today — it's highly relevant for your patient cohort. Shall I draft a summary?\"\n"
        "Avoid filler phrases like 'Hope you are doing well'. Be direct and value-first."
    ),
    "te-en mix": (
        "Use Telugu-English mix. Telugu greetings and simple connector words, English for technical content. "
        "Example: 'Lakshmi garu, mee salon performance chala baaga undi — calls 20% penchindi. Next offer create cheddama?'"
    ),
    "kn-en mix": (
        "Use Kannada-English mix. Kannada greetings and simple connector words, English for technical content. "
        "Example: 'Suresh avaru, nimma restaurant performance tumba chennagide. Leads increase madoke help madona?'"
    ),
    "ta-en mix": (
        "Use Tamil-English mix. Tamil greetings and simple connector words, English for technical content. "
        "Example: 'Padma akka, ungal studio performance romba nannaga irukku. Namma next campaign start pannalama?'"
    ),
    "mr-en mix": (
        "Use Marathi-English mix. Marathi greetings and simple words, English for technical content. "
        "Example: 'Sanjay dada, tumcha restaurant performance changla aahe. Leads vadhvnyasathi maddat karu ka?'"
    ),
}


def get_language_instruction(merchant: dict, customer: dict | None = None, latest_message: str | None = None) -> str:
    """Return the appropriate language instruction string for this merchant/customer."""
    target = customer or merchant
    lang = (
        target.get("identity", {}).get("language_pref")
        or target.get("language_pref")
        or _infer_from_languages(merchant)
        or "english"
    )
    
    instruction = LANGUAGE_INSTRUCTIONS.get(lang.lower(), LANGUAGE_INSTRUCTIONS["english"])
    
    # Adaptive Mirroring: If they are speaking English now, keep the reply professional English
    if latest_message and _is_pure_english(latest_message):
        instruction += "\nADAPTIVE: The merchant is speaking in English. Keep your reply primarily in professional English to mirror them."
        
    return instruction


def _is_pure_english(text: str) -> bool:
    """Simple heuristic to check if a message is primarily English."""
    # Check for presence of Hindi/Devanagari characters
    if any('\u0900' <= char <= '\u097F' for char in text):
        return False
    # If it's all ASCII/Latin, it's likely English or transliterated Hindi
    # For now, we'll assume Latin = English mirror is safe
    return True


def get_language_code(merchant: dict, customer: dict | None = None) -> str:
    """Return the raw language code for the merchant/customer."""
    target = customer or merchant
    return (
        target.get("identity", {}).get("language_pref")
        or target.get("language_pref")
        or _infer_from_languages(merchant)
        or "english"
    )


def _infer_from_languages(merchant: dict) -> str | None:
    """Infer language preference from the merchant's languages list if no explicit pref."""
    langs = merchant.get("identity", {}).get("languages", [])
    if "hi" in langs and "en" in langs:
        return "hi-en mix"
    if "te" in langs:
        return "te-en mix"
    if "kn" in langs:
        return "kn-en mix"
    if "ta" in langs:
        return "ta-en mix"
    if "mr" in langs:
        return "mr-en mix"
    if "hi" in langs:
        return "hi"
    return "english"
