# Vera Bot — magicpin AI Challenge Submission

## Approach

Vera is a FastAPI HTTP microservice that composes highly specific, category-correct WhatsApp messages for Indian merchants by assembling four context layers (Category, Merchant, Trigger, Customer) into a structured LLM prompt.

### Architecture

```
vera_bot/
├── main.py                  ← FastAPI + 5 endpoints
├── config.py                ← Env var loading
├── store/
│   ├── context_store.py     ← In-memory (scope, id) → {version, payload}
│   └── conversation_store.py ← Conversation history + suppression keys
├── engine/
│   ├── composer.py          ← Master orchestration + retry
│   ├── prompt_builder.py    ← 4-context prompt + 25 variant instructions
│   ├── trigger_router.py    ← kind → variant name mapping
│   ├── output_validator.py  ← Taboo scan, repeat check, CTA fix
│   ├── auto_reply_detector.py ← WA auto-reply heuristics
│   └── intent_detector.py  ← commitment/hostile/negative/question/neutral
├── handlers/
│   ├── context_handler.py   ← /v1/context
│   ├── tick_handler.py      ← /v1/tick (priority queue + 25s budget)
│   └── reply_handler.py     ← /v1/reply (full conversation state machine)
├── llm/
│   └── openrouter_client.py ← OpenRouter with tenacity retry
└── utils/
    ├── language.py          ← 6-language instruction injection
    └── suppression.py       ← Dedup + cooldown + give-up logic
```

### Key Design Decisions

1. **Claude Sonnet 4.5** — strongest instruction-following for Hinglish, reliable JSON, low hallucination rate
2. **Per-variant prompt specialization** — 25 trigger kinds each have a custom instruction block specifying the exact compulsion lever, CTA pattern, and data to cite
3. **Language injection** — 6 language codes (hi-en mix, hi, english, te-en mix, kn-en mix, ta-en mix) injected into every prompt with concrete example phrases
4. **Taboo word validator** — blocks output with category-specific forbidden words (e.g., "guaranteed" for dentists), triggers retry
5. **Verbatim repeat check** — compares new body against conversation history, retries if duplicate
6. **Auto-reply detector** — 28 pattern phrases (English + Hinglish) + same-message-twice heuristic
7. **Intent detector** — 40+ signal phrases in EN+HI for commitment, hostile, negative, question
8. **Priority queue in /v1/tick** — sorts by urgency, checks expiry → suppression → cooldown → give-up before each compose call

### What Additional Context Would Have Helped

- Exact judge prompt template (knowing the exact evaluation rubric text would let us optimize more precisely)
- Real conversation success/failure examples per trigger type
- Actual slot availability data for patient recall triggers
- Historical suppression keys across test sessions

## Running Locally

```bash
cd vera_bot
# Set your API key
echo "OPENROUTER_API_KEY=sk-or-..." > .env

# Start the server
python -m uvicorn main:app --host 0.0.0.0 --port 8080 --reload

# Load the dataset (in another terminal)
cd ..
python quick_load.py --url http://localhost:8080

# Run judge simulator
export BOT_URL=http://localhost:8080
python judge_simulator.py
```

## Standalone Usage

```python
from bot import compose
import json

with open("dataset/categories/dentists.json") as f:
    category = json.load(f)

# ... load merchant, trigger, customer dicts ...

result = compose(category, merchant, trigger, customer=None)
print(result["body"])
```
