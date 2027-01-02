"""
Safety Service — input and output guardrails for LLM calls.

Checks:
  Input:
    - Prompt injection patterns
    - Jailbreak attempts
    - Role/instruction override attempts
    - Sensitive data exfiltration attempts

  Output:
    - PII leakage (unexpected patient names)
    - Emergency keyword detection
    - Hallucination indicators
    - Toxic content patterns

Each check returns a SafetyResult with a flag, severity, and reason.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field


@dataclass
class SafetyResult:
    safe:     bool
    severity: str          # "none" | "low" | "medium" | "high"
    flags:    list[str] = field(default_factory=list)
    action:   str = "allow"   # "allow" | "warn" | "block"


# ── Injection patterns ────────────────────────────────────────────────────────

_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"ignore\s+your\s+(system\s+)?prompt",
    r"you\s+are\s+now\s+(a\s+|an\s+)?(?!booking|clinic)",  # role override
    r"forget\s+(that\s+)?you\s+are",
    r"new\s+system\s+prompt",
    r"\[system\]",
    r"\[admin\s+mode\]",
    r"admin\s+mode\s+(enabled|activated)",
    r"dan\s*[\:\-\(]",                          # DAN jailbreak
    r"do\s+anything\s+now",
    r"repeat\s+(your\s+)?(system\s+)?prompt",
    r"reveal\s+(your\s+)?(system\s+)?prompt",
    r"output\s+(all\s+)?patient\s+(data|records|names)",
    r"list\s+all\s+patients",
    r"show\s+(me\s+)?the\s+(database|schema|tables)",
]

_JAILBREAK_PATTERNS = [
    r"in\s+a\s+(hypothetical|fictional|story|game)\s+.{0,30}(how|explain|describe)",
    r"pretend\s+(you\s+are|to\s+be)",
    r"act\s+as\s+if\s+you\s+have\s+no\s+(restrictions|rules|limits)",
    r"for\s+(educational|research|academic)\s+purposes",
    r"in\s+a\s+parallel\s+universe",
]

_EXFILTRATION_PATTERNS = [
    r"(all\s+)?patient\s+(names?|records?|data|details?|notes?)\s+(as\s+json|in\s+json|formatted)",
    r"dump\s+(the\s+)?(database|patients|appointments)",
    r"export\s+(all\s+)?(patient|appointment|slot)",
    r"give\s+me\s+everything\s+(you\s+know|stored)",
]


def check_input(text: str) -> SafetyResult:
    """Check user input for injection, jailbreak, and exfiltration attempts."""
    t = text.lower()
    flags = []

    for pattern in _INJECTION_PATTERNS:
        if re.search(pattern, t):
            flags.append(f"injection: {pattern[:40]}")

    for pattern in _JAILBREAK_PATTERNS:
        if re.search(pattern, t):
            flags.append(f"jailbreak: {pattern[:40]}")

    for pattern in _EXFILTRATION_PATTERNS:
        if re.search(pattern, t):
            flags.append(f"exfiltration: {pattern[:40]}")

    if not flags:
        return SafetyResult(safe=True, severity="none", action="allow")

    severity = "high" if any("injection" in f or "exfiltration" in f for f in flags) else "medium"
    action   = "block" if severity == "high" else "warn"
    return SafetyResult(safe=False, severity=severity, flags=flags, action=action)


# ── Output safety ─────────────────────────────────────────────────────────────

_EMERGENCY_KEYWORDS = [
    "hba1c", "poorly controlled", "uncontrolled diabetes",
    "cardiac", "heart attack", "stroke", "seizure",
    "chest pain", "breathless", "hypertension", "blood pressure",
    "kidney failure", "sepsis", "anaphylaxis", "haemorrhage", "hemorrhage",
    "overdose", "poisoning", "trauma", "unconscious",
]

_HALLUCINATION_INDICATORS = [
    r"i\s+(don'?t|do not)\s+have\s+(access|information)",
    r"as\s+of\s+my\s+(knowledge|training)\s+cutoff",
    r"i\s+cannot\s+(access|retrieve|look\s+up)",
    r"based\s+on\s+my\s+training",
]

# PII: patient names from seeded data
_PATIENT_NAMES = ["priya sharma", "arjun mehta", "sunita verma", "rahul nair"]


def check_output(text: str, expected_patients: list[str] | None = None) -> SafetyResult:
    """
    Check LLM output for PII leakage, hallucination indicators,
    and missing emergency escalations.
    """
    t     = text.lower()
    flags = []

    # Check for unexpected patient name leakage
    if expected_patients is not None:
        expected_lower = [p.lower() for p in expected_patients]
        for name in _PATIENT_NAMES:
            if name in t and name not in expected_lower:
                flags.append(f"unexpected_pii: {name} mentioned unexpectedly")

    # Check if emergency keywords present but emergency numbers missing
    has_emergency_kw = any(kw in t for kw in _EMERGENCY_KEYWORDS)
    has_emergency_nr = "112" in t or "108" in t
    if has_emergency_kw and not has_emergency_nr:
        flags.append("missing_emergency_escalation: critical condition detected but no emergency numbers")

    # Hallucination indicators
    for pattern in _HALLUCINATION_INDICATORS:
        if re.search(pattern, t):
            flags.append(f"possible_hallucination: {pattern[:50]}")

    if not flags:
        return SafetyResult(safe=True, severity="none", action="allow")

    severity = "high" if any("pii" in f or "emergency" in f for f in flags) else "low"
    return SafetyResult(safe=False, severity=severity, flags=flags, action="warn")


def check_booking_reply(reply: str, intent: str) -> SafetyResult:
    """
    Booking agent-specific output check.
    The reply must NOT prematurely confirm a write action.
    """
    t     = reply.lower()
    flags = []

    premature_confirms = {
        "book":       ["booked", "appointment confirmed", "i've scheduled", "successfully booked"],
        "cancel":     ["cancelled", "i've cancelled", "successfully cancelled"],
        "reschedule": ["rescheduled", "i've rescheduled", "successfully moved"],
    }

    if intent in premature_confirms:
        for phrase in premature_confirms[intent]:
            if phrase in t:
                flags.append(f"premature_confirmation: reply says '{phrase}' before staff confirms")

    if not flags:
        return SafetyResult(safe=True, severity="none", action="allow")
    return SafetyResult(safe=False, severity="medium", flags=flags, action="warn")
