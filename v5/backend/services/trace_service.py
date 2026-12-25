"""
Trace Service — wraps every Gemini call with Opik tracing.

Logs per call:
  - input prompt (truncated for dashboard readability)
  - output text
  - latency (ms)
  - estimated token count
  - estimated cost (USD)
  - metadata: session_id, intent, route, model

Opik is optional — if not configured, tracing is a no-op.
"""
import os
import time
from functools import wraps
from typing import Any, Callable

# ── Cost constants (Gemini 3.5 Flash Lite, as of 2026) ───────────────────────
# Update these if Gemini pricing changes
_COST_PER_1K_INPUT_TOKENS  = 0.000075   # $0.075 per 1M input tokens
_COST_PER_1K_OUTPUT_TOKENS = 0.0003     # $0.30  per 1M output tokens
_CHARS_PER_TOKEN = 4                     # rough approximation


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // _CHARS_PER_TOKEN)


def _estimate_cost(input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens  / 1000 * _COST_PER_1K_INPUT_TOKENS +
        output_tokens / 1000 * _COST_PER_1K_OUTPUT_TOKENS
    )


# ── Opik client (lazy init) ───────────────────────────────────────────────────

_opik_client = None


def _get_opik():
    global _opik_client
    if _opik_client is not None:
        return _opik_client
    try:
        import opik
        project = os.getenv("OPIK_PROJECT_NAME", "one-eye-clinic-v5")
        _opik_client = opik.Opik(project_name=project)
        return _opik_client
    except Exception:
        return None


# ── Core trace function ───────────────────────────────────────────────────────

def trace_llm_call(
    name:       str,
    prompt:     str,
    response:   str,
    latency_ms: int,
    metadata:   dict | None = None,
) -> dict:
    """
    Log a single LLM call. Returns the trace dict (useful for tests/logging).
    Sends to Opik if configured; otherwise is a no-op.
    """
    input_tokens  = _estimate_tokens(prompt)
    output_tokens = _estimate_tokens(response)
    cost_usd      = _estimate_cost(input_tokens, output_tokens)

    trace_data = {
        "name":          name,
        "input":         prompt[:500],       # truncate for dashboard
        "output":        response[:500],
        "latency_ms":    latency_ms,
        "input_tokens":  input_tokens,
        "output_tokens": output_tokens,
        "total_tokens":  input_tokens + output_tokens,
        "cost_usd":      round(cost_usd, 8),
        "model":         "gemini-3.5-flash-lite",
        **(metadata or {}),
    }

    _all_traces.append(trace_data)

    client = _get_opik()
    if client:
        try:
            from datetime import datetime, timezone, timedelta
            end_time   = datetime.now(timezone.utc)
            start_time = end_time - timedelta(milliseconds=latency_ms)
            tags = [t for t in [
                metadata.get("component", "llm"),
                metadata.get("intent") or metadata.get("route"),
            ] if t]
            # Create trace and span with all data upfront — no end()/update() calls
            # (calling end() shortly after creation triggers Opik batching warnings)
            # flush() finalises and sends all open objects.
            trace = client.trace(
                name=name,
                input={"prompt": prompt[:2000]},
                output={"response": response[:2000]},
                start_time=start_time,
                end_time=end_time,
                tags=tags,
                metadata={k: v for k, v in (metadata or {}).items()},
            )
            trace.span(
                name=name,
                type="llm",
                model="gemini-3.5-flash-lite",
                provider="google",
                input={"prompt": prompt[:2000]},
                output={"response": response[:2000]},
                start_time=start_time,
                end_time=end_time,
                usage={
                    "prompt_tokens":     input_tokens,
                    "completion_tokens": output_tokens,
                    "total_tokens":      input_tokens + output_tokens,
                },
                total_cost=round(cost_usd, 8),
            )
            client.flush()
        except Exception:
            pass  # tracing must never break the main flow

    return trace_data


# ── Convenience wrappers ──────────────────────────────────────────────────────

def trace_booking_agent(
    prompt:     str,
    response:   str,
    latency_ms: int,
    session_id: str,
    intent:     str,
) -> dict:
    return trace_llm_call(
        name="booking_agent.classify_intent",
        prompt=prompt,
        response=response,
        latency_ms=latency_ms,
        metadata={"session_id": session_id, "intent": intent, "component": "booking_agent"},
    )


def trace_rag(
    prompt:     str,
    response:   str,
    latency_ms: int,
    route:      str,
    question:   str,
) -> dict:
    return trace_llm_call(
        name="rag_assistant.generate_answer",
        prompt=prompt,
        response=response,
        latency_ms=latency_ms,
        metadata={"route": route, "question": question[:100], "component": "rag"},
    )


def trace_llm_judge(
    prompt:     str,
    response:   str,
    latency_ms: int,
    target_name: str,
) -> dict:
    return trace_llm_call(
        name=f"llm_judge.{target_name}",
        prompt=prompt,
        response=response,
        latency_ms=latency_ms,
        metadata={"component": "llm_judge", "evaluating": target_name},
    )


# ── Session cost aggregator ───────────────────────────────────────────────────

_session_costs: dict[str, float] = {}
_all_traces:    list[dict]       = []


def add_session_cost(session_id: str, cost_usd: float) -> None:
    _session_costs[session_id] = _session_costs.get(session_id, 0.0) + cost_usd


def get_session_cost(session_id: str) -> float:
    return _session_costs.get(session_id, 0.0)


def get_all_costs() -> dict:
    return dict(_session_costs)


def get_all_traces() -> list[dict]:
    return list(_all_traces[-200:])
