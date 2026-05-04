"""engine/prompt_builder.py — Assembles the 4-context LLM prompt."""
import json
from utils.language import get_language_instruction, get_language_code

# ── Per-variant instruction blocks ────────────────────────────────────────────

VARIANT_INSTRUCTIONS: dict[str, str] = {
    "research_digest": """
VARIANT: Research Digest
- Lead with the source citation in the FIRST sentence (e.g., "JIDA Oct 2026 p.14")
- Include the specific trial_n, effect_size, and patient_segment from the digest item
- Connect it to THIS merchant's specific patient cohort from customer_aggregate
- The ask: "want me to pull the abstract + draft a patient-ed WhatsApp?"
- Compulsion lever: SPECIFICITY + RECIPROCITY
- ONLY cite digest items that are literally present in the context provided
""",
    "compliance_alert": """
VARIANT: Compliance Alert
- State the regulation name, the deadline, and the exact action required
- Use clinical/professional tone — no hype
- Compliance risk is the hook; offer to help them prepare the documentation
- Urgency should match trigger.urgency (4-5 = high tone)
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "performance_concern": """
VARIANT: Performance Dip
- Lead with the specific metric and delta (e.g., "calls down 50% this week — 4 vs baseline of 8")
- Compare to peer median from peer_stats
- Don't catastrophize — frame as "worth a look"
- Offer one concrete action (new offer, GBP post, respond to reviews)
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "performance_celebration": """
VARIANT: Performance Spike
- Celebrate the specific metric that spiked (name the number)
- Pivot quickly to "let's capitalize on this" — what action can lock in the gains?
- Offer to create content, a post, or an offer while momentum is high
- Compulsion lever: SOCIAL PROOF + CURIOSITY
""",
    "patient_recall": """
VARIANT: Patient Recall (send_as = "merchant_on_behalf")
- Address the customer by their first name
- State the specific service that is due and the months since last visit
- Offer exactly 2 time slots if available in trigger.payload
- Include the price from offer_catalog for that service
- Language MUST match customer.identity.language_pref
- Compulsion lever: SPECIFICITY + SINGLE BINARY COMMITMENT
""",
    "renewal_pitch": """
VARIANT: Renewal Due
- State exact days remaining (from trigger.payload or subscription.days_remaining)
- Show what they'd lose (profile maintenance, campaign support, lead flow)
- Mention their best recent performance metric as proof of value
- Offer a simple renewal action ("Reply YES to renew")
- Compulsion lever: LOSS AVERSION + SINGLE BINARY COMMITMENT
""",
    "re_engagement": """
VARIANT: Dormant Re-engagement
- Acknowledge the silence briefly without guilt-tripping
- Lead with something NEW — a digest item, a seasonal opportunity, or a question
- Ask one genuine question about their business ("what's new this month?")
- Do NOT pitch anything heavy in this message — just re-open the door
- Compulsion lever: CURIOSITY + ASKING THE MERCHANT
""",
    "competitive_intel": """
VARIANT: Competitor Opened
- Don't alarm — frame as "thought you'd want to know"
- Name the competitor + their offer exactly as stated in trigger.payload
- Suggest a counter-offer using the merchant's own offer catalog
- One clear action: "Want me to push your offer as a GBP post this week?"
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "milestone_celebration": """
VARIANT: Milestone Reached
- Celebrate briefly but not effusively (clinical/peer categories: stay measured)
- Name the exact milestone number hit
- Immediately pivot to "what's next" — the next milestone or best action
- Compulsion lever: SOCIAL PROOF + CURIOSITY
""",
    "seasonal_advisory": """
VARIANT: Seasonal Advisory
- Name the specific seasonal trend and its magnitude (from digest/trend_signals)
- Connect to the merchant's current offer state — are they already running one?
- Suggest a specific offer from offer_catalog appropriate for this season
- Compulsion lever: SPECIFICITY + LOSS AVERSION (missing the window)
""",
    "customer_winback": """
VARIANT: Lapsed Customer Winback (send_as = "merchant_on_behalf")
- Acknowledge the time gap warmly ("it's been a while")
- Reference the last service they received (from relationship.services_received)
- Include a specific reactivation offer from offer_catalog
- One soft ask: "Would you like to come back this month?"
- Compulsion lever: RECIPROCITY + SINGLE BINARY COMMITMENT
""",
    "refill_reminder": """
VARIANT: Chronic Refill Reminder (send_as = "merchant_on_behalf")
- List the specific molecule(s) from trigger.payload.molecule_list if available
- State the stock/refill timing clearly
- If delivery is available, mention it as convenience
- Strict medical tone — no hype, no exclamation marks
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION (home delivery)
""",
    "appointment_reminder": """
VARIANT: Appointment Reminder (send_as = "merchant_on_behalf")
- Confirm the appointment day, time, and service
- Include address or landmark if useful
- Keep it brief — this is a confirmation, not a pitch
- One soft ask: "Reply to confirm or reschedule"
- Compulsion lever: SINGLE BINARY COMMITMENT
""",
    "winback_pitch": """
VARIANT: Merchant Winback (expired subscription)
- Acknowledge they've been away without blame
- Lead with what they've been missing (profile stats, leads)
- Offer to reactivate with a specific action
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "curiosity_question": """
VARIANT: Curiosity Question
- Ask one genuine, specific question about their business
- The question should be based on something in their context (recent reviews, seasonal trends, customer data)
- Don't pitch anything — just create dialogue
- Compulsion lever: CURIOSITY + ASKING THE MERCHANT
""",
    "profile_action": """
VARIANT: GBP Profile Unverified/Incomplete
- State the specific gap (unverified, missing hours, no photos, stale posts)
- Quantify the impact if possible (missed impressions, lost calls)
- Offer to take the action for them ("I can draft the post — just say go")
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "planning_continuation": """
VARIANT: Active Planning Intent
- The merchant has signaled planning intent — do NOT re-qualify
- Move immediately to the next concrete step
- Reference what was discussed/planned previously
- Offer a specific, ready-to-execute action
- Compulsion lever: EFFORT EXTERNALIZATION + SINGLE BINARY COMMITMENT
""",
    "festival": """
VARIANT: Festival Upcoming
- Name the festival and the exact number of days until it
- Connect to a relevant offer from the catalog or suggest one
- Frame the urgency: "window is X days — let me draft the post now"
- Compulsion lever: LOSS AVERSION (time window) + EFFORT EXTERNALIZATION
""",
    "sports_event": """
VARIANT: IPL / Sports Event
- Name the match, the teams, and tonight's timing
- Connect to the merchant's category — restaurant (footfall), salon (pre-match grooming), gym (cool-down)
- Suggest a specific offer or post timed to the event
- Compulsion lever: SPECIFICITY + LOSS AVERSION (window closes tonight)
""",
    "professional_development": """
VARIANT: CDE / Professional Development Opportunity
- Name the event, the organizer, and the date/time exactly as in the digest
- State the credits offered if applicable
- Note the cost and whether it's free for members
- Ask: "Want the registration link?"
- Compulsion lever: RECIPROCITY + SPECIFICITY
""",
    "supply_emergency": """
VARIANT: Supply Alert
- State the alert type (recall, shortage, compliance) precisely
- Name the product/molecule exactly as in trigger.payload
- Offer to help with the customer impact (list, outreach)
- Use measured, urgent tone — no panic, no minimizing
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "seasonal_reassurance": """
VARIANT: Seasonal Performance Dip
- Acknowledge the dip with context — "this is normal for [month] in [category]"
- Show peer data to normalize
- Pivot to what they CAN do now to prepare for recovery
- Compulsion lever: SOCIAL PROOF + EFFORT EXTERNALIZATION
""",
    "reputation_advisory": """
VARIANT: Review Theme Emerged
- Name the theme that emerged (e.g., "3 reviews this week mention wait time")
- Offer one concrete action: a GBP response template or operational fix
- Don't dramatize — frame as "good to address proactively"
- Compulsion lever: LOSS AVERSION + EFFORT EXTERNALIZATION
""",
    "soft_nudge": """
VARIANT: Soft Customer Lapse Nudge (send_as = "merchant_on_behalf")
- Gentle tone — the customer is only lapsing, not churned
- Reference the last service warmly
- Offer a low-friction way back (easy booking, a helpful tip)
- Compulsion lever: RECIPROCITY + SINGLE BINARY COMMITMENT
""",
    "trial_conversion": """
VARIANT: Trial Followup
- Reference the specific trial service the customer experienced
- Ask how it went — genuine curiosity, not a hard pitch
- Offer the paid version with a specific price from offer_catalog
- Compulsion lever: CURIOSITY + SINGLE BINARY COMMITMENT
""",
    "bridal_journey": """
VARIANT: Wedding Package Followup (send_as = "merchant_on_behalf")
- Acknowledge the occasion warmly
- Reference the specific package/service discussed
- Offer the next step (booking, trial, consultation)
- Warm tone — this is a milestone moment for the customer
- Compulsion lever: RECIPROCITY + SINGLE BINARY COMMITMENT
""",
    "generic": """
VARIANT: Generic
- Pick the most relevant compulsion lever from: specificity, loss_aversion, social_proof, effort_externalization, curiosity
- Anchor on one specific fact from the merchant or category data
- End with a single clear CTA
""",
}

# ── Helper formatters ─────────────────────────────────────────────────────────

def _format_offers(offers: list[dict]) -> str:
    if not offers:
        return "None"
    active = [o for o in offers if o.get("status") == "active"]
    if not active:
        return f"None active (last: {offers[-1].get('title', 'unknown')} — {offers[-1].get('status')})"
    return " | ".join(f"{o['title']} (since {o.get('started','?')})" for o in active[:3])


def _format_offer_catalog(catalog: list[dict]) -> str:
    if not catalog:
        return "None"
    return " | ".join(f"{o['title']}" for o in catalog[:6])


def _format_digest_for_trigger(digest: list[dict], trigger: dict) -> str:
    """Select the most relevant digest items for this trigger."""
    if not digest:
        return "None"
    
    payload = trigger.get("payload", {})
    
    # 1. Check for explicit item ID in payload (from testing brief)
    top_item_id = payload.get("top_item_id")
    if top_item_id:
        match = next((d for d in digest if d.get("id") == top_item_id), None)
        if match:
            return _format_digest_items([match])
            
    # 2. Check for explicit item object in payload (from challenge brief example)
    top_item = payload.get("top_item")
    if isinstance(top_item, dict):
        return _format_digest_items([top_item])

    # 3. Fallback to kind-based filtering
    kind = trigger.get("kind", "")
    kind_map = {
        "research_digest": "research",
        "regulation_change": "compliance",
        "cde_opportunity": "cde",
        "category_seasonal": "trend",
    }
    preferred_kind = kind_map.get(kind)
    if preferred_kind:
        relevant = [d for d in digest if d.get("kind") == preferred_kind]
        if relevant:
            return _format_digest_items(relevant[:2])
            
    # 4. Global fallback: return top 2
    return _format_digest_items(digest[:2])


def _format_digest_items(items: list[dict]) -> str:
    parts = []
    for d in items:
        part = f"[{d.get('source', '?')}] {d.get('title', '')}"
        if d.get("trial_n"):
            part += f" (n={d['trial_n']})"
        if d.get("summary"):
            part += f" — {d['summary'][:120]}"
        parts.append(part)
    return "\n".join(parts)


def _format_seasonal(beats: list[dict]) -> str:
    if not beats:
        return "None"
    return " | ".join(f"{b.get('month_range','?')}: {b.get('note','')}" for b in beats[:3])


def _format_conversation(history: list[dict]) -> str:
    if not history:
        return "None — this is the first message"
    lines = []
    for turn in history[-4:]:  # Last 4 turns max
        role = turn.get("from") or turn.get("role") or "unknown"
        body = turn.get("body", "")[:120]
        lines.append(f"  [{role.upper()}] {body}")
    return "\n".join(lines)


def _format_conv_history_for_reply(history: list[dict]) -> str:
    """Format conversation for reply prompt."""
    if not history:
        return "None"
    lines = []
    for turn in history[-6:]:
        role = turn.get("role") or turn.get("from") or "?"
        body = turn.get("body", "")[:200]
        lines.append(f"  [{role.upper()}]: {body}")
    return "\n".join(lines)


def _format_review_themes(themes: list[dict]) -> str:
    if not themes:
        return "None"
    return " | ".join(
        f"{t['theme']} ({t['sentiment']}, {t.get('occurrences_30d', '?')}x)"
        for t in themes[:3]
    )


# ── Main prompt builders ──────────────────────────────────────────────────────

def build_proactive_prompt(
    category: dict,
    merchant: dict,
    trigger: dict,
    customer: dict | None = None,
    conversation_history: list[dict] | None = None,
    variant: str = "generic",
) -> str:
    """Build the complete prompt for a proactive (tick) message."""

    lang_instruction = get_language_instruction(merchant, customer)
    lang_code = get_language_code(merchant, customer)
    is_first_message = not (conversation_history or merchant.get("conversation_history"))

    prompt = f"""## TRIGGER (why you're messaging NOW)
Kind: {trigger.get('kind', 'unknown')}
Urgency: {trigger.get('urgency', 2)}/5
Payload: {json.dumps(trigger.get('payload', {}), ensure_ascii=False)}
Expires at: {trigger.get('expires_at', 'N/A')}
Suppression key: {trigger.get('suppression_key', 'N/A')}

## MERCHANT
ID: {merchant.get('merchant_id', 'unknown')}
Business name: {merchant.get('identity', {}).get('name', 'Unknown')}
Owner first name: {merchant.get('identity', {}).get('owner_first_name', 'there')}
City / Locality: {merchant.get('identity', {}).get('city', '?')}, {merchant.get('identity', {}).get('locality', '?')}
GBP verified: {merchant.get('identity', {}).get('verified', False)}
Subscription: {merchant.get('subscription', {}).get('status', '?')}, plan={merchant.get('subscription', {}).get('plan', '?')}, days_remaining={merchant.get('subscription', {}).get('days_remaining', 'N/A')}
Performance (30d): views={merchant.get('performance', {}).get('views', '?')}, calls={merchant.get('performance', {}).get('calls', '?')}, CTR={merchant.get('performance', {}).get('ctr', '?')}, leads={merchant.get('performance', {}).get('leads', '?')}
7d deltas: views {merchant.get('performance', {}).get('delta_7d', {}).get('views_pct', 0):+.0%}, calls {merchant.get('performance', {}).get('delta_7d', {}).get('calls_pct', 0):+.0%}
Active offers: {_format_offers(merchant.get('offers', []))}
Signals: {', '.join(merchant.get('signals', []))}
Customer aggregate: {json.dumps(merchant.get('customer_aggregate', {}), ensure_ascii=False)}
Review themes: {_format_review_themes(merchant.get('review_themes', []))}
Recent conversation with Vera: {_format_conversation(merchant.get('conversation_history', []))}

## CATEGORY: {category.get('display_name', category.get('slug', '?'))}
Voice tone: {category.get('voice', {}).get('tone', '?')} / {category.get('voice', {}).get('register', '?')}
ALLOWED vocab examples: {', '.join(category.get('voice', {}).get('vocab_allowed', [])[:10])}
TABOO words (NEVER use): {', '.join(category.get('voice', {}).get('vocab_taboo', []))}
Offer catalog (use these exact service+price patterns): {_format_offer_catalog(category.get('offer_catalog', []))}
Peer stats: avg_CTR={category.get('peer_stats', {}).get('avg_ctr', '?')}, avg_calls_30d={category.get('peer_stats', {}).get('avg_calls_30d', '?')}, avg_views_30d={category.get('peer_stats', {}).get('avg_views_30d', '?')}
Relevant digest items: {_format_digest_for_trigger(category.get('digest', []), trigger)}
Seasonal context: {_format_seasonal(category.get('seasonal_beats', []))}
"""

    if customer:
        prompt += f"""
## CUSTOMER (message goes FROM merchant TO this customer — send_as = "merchant_on_behalf")
Name: {customer.get('identity', {}).get('name', '?')}
State: {customer.get('state', '?')}
Language pref: {customer.get('identity', {}).get('language_pref', 'english')}
Last visit: {customer.get('relationship', {}).get('last_visit', '?')}
Services received (last 4): {', '.join(customer.get('relationship', {}).get('services_received', [])[-4:])}
Preferences: {json.dumps(customer.get('preferences', {}), ensure_ascii=False)}
Consent scope: {', '.join(customer.get('consent', {}).get('scope', []))}
"""

    if conversation_history:
        prior_bot_bodies = [t["body"] for t in conversation_history if t.get("role") == "bot"]
        prompt += f"""
## CONVERSATION HISTORY (do NOT repeat anything already said verbatim)
{_format_conv_history_for_reply(conversation_history)}
Messages already sent by bot: {json.dumps(prior_bot_bodies[-3:], ensure_ascii=False)}
"""

    variant_block = VARIANT_INSTRUCTIONS.get(variant, VARIANT_INSTRUCTIONS["generic"])

    prompt += f"""
## VARIANT INSTRUCTIONS
{variant_block}

## TASK
Compose a WhatsApp message for the above TRIGGER using variant: **{variant}**

Critical Scoring Rules (FOLLOW STRICTLY):
1. DECISION QUALITY: Do not just list facts. Pick the ONE most important signal from the trigger or merchant state to drive the message. Combine trigger + merchant state + category fit into a sharp hook.
2. SPECIFICITY: You MUST anchor the message on at least one concrete number (%, count, price) or specific source citation from the context. NEVER use vague terms like "increase sales" or "get more customers" without a supporting number.
3. CATEGORY FIT: Keep tone true to the business type:
   - Dentists: clinical, peer-to-peer, use "Dr." prefix for owner. (In Hindi/Hinglish, use "Dr. [Name] ji").
   - Salons: warm, friendly, practical.
   - Restaurants: operator-to-operator.
   - Gyms: coaching, motivational.
   - Pharmacies: trustworthy, precise.
4. MERCHANT FIT: Use owner first name "{merchant.get('identity', {}).get('owner_first_name', 'there')}" (with Dr. prefix for dentists, and 'ji' suffix in Hindi/Hinglish). Reference their actual performance data.
5. ENGAGEMENT COMPULSION: Use sharp hooks like social proof, loss aversion, or curiosity. End with ONE clear, low-friction, binary (yes/no) call-to-action.
6. LANGUAGE: {lang_code} → {lang_instruction}
7. Max 300 characters for body; aim for 150-250. No hype, no fake claims.
8. NEVER use taboo words: {', '.join(category.get('voice', {}).get('vocab_taboo', [])[:5])}
9. RATIONALE: Explain your decision logic in the "rationale" field (e.g., "Used social proof lever because views spiked 20%").
10. SEND_AS: Must be "merchant_on_behalf" if customer context is provided, else "vera".
11. Output JSON only — no markdown, no preamble.

Output JSON only.
"""
    return prompt


def build_reply_prompt(
    category: dict,
    merchant: dict,
    customer: dict | None,
    conversation_history: list[dict],
    intent: str,
    action_mode: bool = False,
) -> str:
    """Build the prompt for a reactive reply message."""

    merchant_last_msg = ""
    for turn in reversed(conversation_history):
        if turn.get("role") == "merchant":
            merchant_last_msg = turn["body"]
            break

    lang_instruction = get_language_instruction(merchant, customer, latest_message=merchant_last_msg)
    lang_code = get_language_code(merchant, customer)

    mode_instruction = ""
    if action_mode:
        mode_instruction = (
            "\n⚡ ACTION MODE: The merchant has COMMITTED (said yes/go ahead/etc.). "
            "Do NOT ask any more qualifying questions. "
            "Move immediately to concrete next steps — what action to take, what you'll do, what they need to provide. "
            "IMPORTANT: You MUST include at least one of these English 'action' words in your response to signal progress: "
            "['done', 'sending', 'draft', 'here', 'confirm', 'proceed', 'next']."
        )
    elif intent == "negative":
        mode_instruction = (
            "\nMerchant has replied negatively. Do NOT push harder. "
            "Acknowledge gracefully and either offer a different angle or ask what would work better. "
            "If this is the 3rd negative, just acknowledge and exit politely."
        )
    elif intent == "question":
        mode_instruction = (
            "\nMerchant asked a question. Answer it directly and specifically. "
            "Do not pad — answer the question, then give a single next-step CTA."
        )
    elif intent == "neutral":
        mode_instruction = (
            "\nMerchant sent a neutral/informational message. Acknowledge briefly, "
            "then pivot to the most valuable next step you can offer."
        )

    prompt = f"""## REPLY CONTEXT
You are replying to a merchant's WhatsApp message. You are Vera, magicpin's merchant assistant.

Merchant's latest message: "{merchant_last_msg}"
Detected intent: {intent}{mode_instruction}

## CONVERSATION HISTORY (last 6 turns)
{_format_conv_history_for_reply(conversation_history)}

## MERCHANT
Name: {merchant.get('identity', {}).get('name', '?')}
Owner: {merchant.get('identity', {}).get('owner_first_name', '?')}
City: {merchant.get('identity', {}).get('city', '?')}, {merchant.get('identity', {}).get('locality', '?')}
Subscription: {merchant.get('subscription', {}).get('status', '?')}, days_remaining={merchant.get('subscription', {}).get('days_remaining', 'N/A')}
Performance: views={merchant.get('performance', {}).get('views', '?')}, calls={merchant.get('performance', {}).get('calls', '?')}
Active offers: {_format_offers(merchant.get('offers', []))}
Signals: {', '.join(merchant.get('signals', []))}

## CATEGORY: {category.get('display_name', '?')}
Voice: {category.get('voice', {}).get('tone', '?')} / {category.get('voice', {}).get('register', '?')}
TABOO words: {', '.join(category.get('voice', {}).get('vocab_taboo', []))}
Offer catalog: {_format_offer_catalog(category.get('offer_catalog', []))}

## REPLY RULES
1. LANGUAGE: {lang_code} → {lang_instruction}
2. Do NOT re-introduce yourself (you're mid-conversation)
3. Do NOT repeat any message already sent (check history above)
4. ONE CTA at the END of the message
5. Be concise — reply messages should be 80-200 characters
6. send_as = "vera" (unless customer context is present)
7. TABOO: {', '.join(category.get('voice', {}).get('vocab_taboo', [])[:4])}
8. Output JSON only — no markdown, no preamble

Output JSON only.
"""
    return prompt
