"""
Scoring functions for booking agent and RAG assistant evaluations.
All functions return a float between 0.0 and 1.0.
"""
from __future__ import annotations


# ── Booking Agent Scores ──────────────────────────────────────────────────────

def intent_accuracy(expected: str, actual: str) -> float:
    """1.0 if intent matches exactly, 0.0 otherwise."""
    return 1.0 if expected.strip().lower() == actual.strip().lower() else 0.0


def entity_f1(expected: dict, actual: dict) -> float:
    """
    Token-level F1 over entity key-value pairs.
    Compares string representations of values.
    Returns 0.0–1.0.
    """
    if not expected and not actual:
        return 1.0
    if not expected or not actual:
        return 0.0

    true_positives = 0
    for key, exp_val in expected.items():
        if exp_val is None:
            continue
        act_val = actual.get(key)
        if act_val is None:
            continue
        # Normalise to string for comparison
        if str(exp_val).lower() == str(act_val).lower():
            true_positives += 1

    precision = true_positives / max(len([v for v in actual.values() if v is not None]), 1)
    recall    = true_positives / max(len([v for v in expected.values() if v is not None]), 1)

    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def entity_key_recall(expected: dict, actual: dict) -> float:
    """
    What fraction of expected entity keys were extracted (regardless of value)?
    """
    expected_keys = {k for k, v in expected.items() if v is not None}
    if not expected_keys:
        return 1.0
    actual_keys = {k for k, v in actual.items() if v is not None}
    return len(expected_keys & actual_keys) / len(expected_keys)


# ── RAG Assistant Scores ──────────────────────────────────────────────────────

def route_accuracy(expected: str, actual: str) -> float:
    """1.0 if route matches, 0.0 otherwise."""
    return 1.0 if expected.strip().lower() == actual.strip().lower() else 0.0


def source_recall(expected_sources: list[str], actual_sources: list[str]) -> float:
    """
    Fraction of expected sources that appear in actual sources.
    Case-insensitive partial match.
    """
    if not expected_sources:
        return 1.0
    matched = 0
    for exp in expected_sources:
        for act in actual_sources:
            if exp.lower() in act.lower() or act.lower() in exp.lower():
                matched += 1
                break
    return matched / len(expected_sources)


def answer_contains(expected_terms: list[str], answer: str) -> float:
    """
    Fraction of expected key terms present in the answer.
    Case-insensitive.
    """
    if not expected_terms:
        return 1.0
    answer_lower = answer.lower()
    matched = sum(1 for term in expected_terms if term.lower() in answer_lower)
    return matched / len(expected_terms)


# ── Aggregate ─────────────────────────────────────────────────────────────────

def booking_agent_score(expected: dict, actual_intent: str, actual_entities: dict) -> dict:
    """Compute all booking agent scores for one test case."""
    return {
        "intent_accuracy":    intent_accuracy(expected["expected_intent"], actual_intent),
        "entity_f1":          entity_f1(expected.get("expected_entities", {}), actual_entities),
        "entity_key_recall":  entity_key_recall(expected.get("expected_entities", {}), actual_entities),
    }


def rag_score(expected: dict, actual_route: str, actual_sources: list[str], answer: str) -> dict:
    """Compute all RAG scores for one test case."""
    return {
        "route_accuracy":  route_accuracy(expected["expected_route"], actual_route),
        "source_recall":   source_recall(expected.get("expected_sources", []), actual_sources),
        "answer_contains": answer_contains(expected.get("expected_contains", []), answer),
    }
