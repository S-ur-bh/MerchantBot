# Vera AI Bot — magicpin AI Challenge

Vera is a stateful, context-aware AI microservice designed to help magicpin merchants grow their business through high-compulsion WhatsApp engagement.

## 🚀 How to Run

### 1. Environment Setup
Create a `.env` file in this directory with the following:
```env
GEMINI_API_KEY=your_key_here
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash-lite
TEAM_NAME=YourTeamName
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Start the Bot
```bash
python main.py
```
The server will start at `http://localhost:8080`.

---

## 🧠 System Architecture

The bot is built using a **Modular Stateful Architecture** on top of FastAPI.

*   **Context Store:** An in-memory thread-safe store that persists Category, Merchant, Customer, and Trigger data.
*   **Engine:** Orchestrates logic:
    *   `Intent Detector`: Classifies merchant replies (Commitment, Hostile, Question).
    *   `Trigger Router`: Maps triggers to specialized prompt variants.
    *   `Prompt Builder`: Assembles the 4-layer context into high-specificity LLM prompts.
    *   `Output Validator`: Enforces taboo words, length limits, and prevents verbatim repeats.
*   **Suppression Manager:** Handles rate-limiting and urgency-aware cooldowns to prevent merchant spam.

---

## 🔄 Workflow Diagram

```mermaid
graph TD
    subgraph External Inputs
        T[Trigger/Context Update] -->|POST /v1/context| CS[Context Store]
    end

    subgraph Proactive Flow
        Tick[Timer Event] -->|POST /v1/tick| TH[Tick Handler]
        TH --> SR[Suppression Check]
        SR --> Comp[Composer]
        Comp --> LLM[LLM: Gemini]
        LLM --> Val[Validator]
        Val -->|Action: Send| MQ[WhatsApp Queue]
    end

    subgraph Reactive Flow
        Msg[Merchant Message] -->|POST /v1/reply| RH[Reply Handler]
        RH --> ID[Intent Detector]
        ID -->|Hostile| End[Action: End]
        ID -->|Commitment| AM[Action Mode]
        AM --> Comp
    end
```

---

## 🛠 Features
- **Adaptive Mirroring:** Automatically detects if a merchant switches to English and adjusts the response tone to match.
- **Urgency-Aware Cooldown:** Intelligent rate-limiting (High urgency triggers have shorter cooldowns).
- **Dentist Protocol:** Automatic application of clinical peer-to-peer tone and "Dr." salutations for medical categories.
- **Parallel Processing:** Handles batch triggers in parallel using `asyncio` for sub-second responses.
