"""engine/trigger_router.py — Maps trigger.kind to a prompt variant name."""

# All 25 trigger types → prompt variant identifier
TRIGGER_PROMPT_VARIANTS: dict[str, str] = {
    # External triggers
    "research_digest": "research_digest",
    "regulation_change": "compliance_alert",
    "festival_upcoming": "festival",
    "ipl_match_today": "sports_event",
    "competitor_opened": "competitive_intel",
    "category_seasonal": "seasonal_advisory",
    "cde_opportunity": "professional_development",
    "supply_alert": "supply_emergency",
    # Internal merchant triggers
    "perf_dip": "performance_concern",
    "perf_spike": "performance_celebration",
    "seasonal_perf_dip": "seasonal_reassurance",
    "milestone_reached": "milestone_celebration",
    "dormant_with_vera": "re_engagement",
    "review_theme_emerged": "reputation_advisory",
    "renewal_due": "renewal_pitch",
    "winback_eligible": "winback_pitch",
    "curious_ask_due": "curiosity_question",
    "gbp_unverified": "profile_action",
    "active_planning_intent": "planning_continuation",
    # Customer triggers
    "recall_due": "patient_recall",
    "customer_lapsed_hard": "customer_winback",
    "customer_lapsed_soft": "soft_nudge",
    "trial_followup": "trial_conversion",
    "chronic_refill_due": "refill_reminder",
    "appointment_tomorrow": "appointment_reminder",
    "wedding_package_followup": "bridal_journey",
}

# Urgency priority weights (higher = process first in /v1/tick)
TRIGGER_URGENCY_DEFAULTS: dict[str, int] = {
    "supply_alert": 5,
    "regulation_change": 5,
    "renewal_due": 4,
    "perf_dip": 4,
    "active_planning_intent": 4,
    "recall_due": 3,
    "review_theme_emerged": 3,
    "gbp_unverified": 3,
    "research_digest": 2,
    "winback_eligible": 2,
    "festival_upcoming": 2,
    "competitor_opened": 2,
    "curious_ask_due": 1,
    "milestone_reached": 1,
    "category_seasonal": 1,
}


def route(trigger_kind: str) -> str:
    """Return the prompt variant name for the given trigger kind."""
    return TRIGGER_PROMPT_VARIANTS.get(trigger_kind, "generic")


def default_urgency(trigger_kind: str) -> int:
    """Return a default urgency (1-5) for a trigger kind if not provided in payload."""
    return TRIGGER_URGENCY_DEFAULTS.get(trigger_kind, 2)
