"""
Cost Service — tracks token usage and estimated API costs per session,
intent, RAG route, and globally.

Gemini pricing (gemini-3.5-flash-lite, 2026):
  Input:  $0.075  per 1M tokens  = $0.000075  per 1K tokens
  Output: $0.30   per 1M tokens  = $0.0003    per 1K tokens

All costs in USD. Token counts are estimates (chars / 4).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from collections import defaultdict


# ── Pricing ───────────────────────────────────────────────────────────────────

PRICING = {
    "gemini-3.5-flash-lite": {
        "input_per_1k":  0.000075,
        "output_per_1k": 0.0003,
    },
    "gemini-2.0-flash": {
        "input_per_1k":  0.000075,
        "output_per_1k": 0.0003,
    },
}

CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // CHARS_PER_TOKEN)


def estimate_cost(input_tokens: int, output_tokens: int,
                  model: str = "gemini-3.5-flash-lite") -> float:
    p = PRICING.get(model, PRICING["gemini-3.5-flash-lite"])
    return (input_tokens  / 1000 * p["input_per_1k"] +
            output_tokens / 1000 * p["output_per_1k"])


# ── Cost record ───────────────────────────────────────────────────────────────

@dataclass
class CostRecord:
    component:     str         # "booking_agent" | "rag" | "llm_judge"
    session_id:    str
    label:         str         # intent or route (e.g. "book", "patient")
    model:         str
    input_tokens:  int
    output_tokens: int
    cost_usd:      float
    timestamp:     str = ""


# ── In-memory store ───────────────────────────────────────────────────────────

_records: list[CostRecord] = []


def record(
    component:  str,
    session_id: str,
    label:      str,
    input_text: str,
    output_text: str,
    model:      str = "gemini-3.5-flash-lite",
) -> CostRecord:
    from datetime import datetime
    input_tokens  = estimate_tokens(input_text)
    output_tokens = estimate_tokens(output_text)
    cost_usd      = estimate_cost(input_tokens, output_tokens, model)
    rec = CostRecord(
        component=component, session_id=session_id, label=label,
        model=model, input_tokens=input_tokens, output_tokens=output_tokens,
        cost_usd=round(cost_usd, 8),
        timestamp=datetime.utcnow().isoformat(),
    )
    _records.append(rec)
    return rec


# ── Aggregation queries ───────────────────────────────────────────────────────

def total_cost() -> float:
    return sum(r.cost_usd for r in _records)


def cost_by_session(session_id: str) -> dict:
    recs = [r for r in _records if r.session_id == session_id]
    return {
        "session_id":    session_id,
        "total_cost":    round(sum(r.cost_usd for r in recs), 8),
        "total_tokens":  sum(r.input_tokens + r.output_tokens for r in recs),
        "call_count":    len(recs),
        "breakdown":     [
            {"component": r.component, "label": r.label,
             "tokens": r.input_tokens + r.output_tokens,
             "cost": r.cost_usd, "ts": r.timestamp}
            for r in recs
        ],
    }


def cost_by_component() -> dict:
    agg: dict[str, dict] = defaultdict(lambda: {"cost": 0.0, "tokens": 0, "calls": 0})
    for r in _records:
        agg[r.component]["cost"]   += r.cost_usd
        agg[r.component]["tokens"] += r.input_tokens + r.output_tokens
        agg[r.component]["calls"]  += 1
    return {k: {**v, "cost": round(v["cost"], 8)} for k, v in agg.items()}


def cost_by_label() -> dict:
    agg: dict[str, dict] = defaultdict(lambda: {"cost": 0.0, "tokens": 0, "calls": 0})
    for r in _records:
        agg[r.label]["cost"]   += r.cost_usd
        agg[r.label]["tokens"] += r.input_tokens + r.output_tokens
        agg[r.label]["calls"]  += 1
    return {k: {**v, "cost": round(v["cost"], 8)} for k, v in agg.items()}


def cost_summary() -> dict:
    return {
        "total_cost_usd":    round(total_cost(), 8),
        "total_calls":       len(_records),
        "total_tokens":      sum(r.input_tokens + r.output_tokens for r in _records),
        "by_component":      cost_by_component(),
        "by_label":          cost_by_label(),
        "recent":            [
            {"ts": r.timestamp, "component": r.component,
             "label": r.label, "tokens": r.input_tokens + r.output_tokens,
             "cost": r.cost_usd}
            for r in _records[-20:]
        ],
    }


def reset() -> None:
    _records.clear()
