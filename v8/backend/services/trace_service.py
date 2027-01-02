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
from typing import Any, Callable

_COST_PER_1K_INPUT_TOKENS  = 0.000075
_COST_PER_1K_OUTPUT_TOKENS = 0.0003
_CHARS_PER_TOKEN = 4


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // _CHARS_PER_TOKEN)


def _estimate_cost(input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens  / 1000 * _COST_PER_1K_INPUT_TOKENS +
        output_tokens / 1000 * _COST_PER_1K_OUTPUT_TOKENS
    )


_opik_client = None


def _get_opik():
    global _opik_client
    if _opik_client is not None:
        return _opik_client
    try:
        import opik
        project = os.getenv("OPIK_PROJECT_NAME", "one-eye-clinic-v8")
        _opik_client = opik.Opik(project_name=project)
        return _opik_client
    except Exception:
        return None


_session_costs: dict[str, float] = {}
_all_traces:    list[dict]       = []


def trace_llm_call(
    name:       str,
    prompt:     str,
    response:   str,
    latency_ms: int,
    metadata:   dict | None = None,
) -> dict:
    """Log a single LLM call. Sends to Opik if configured; otherwise no-op."""
    input_tokens  = _estimate_tokens(prompt)
    output_tokens = _estimate_tokens(response)
    cost_usd      = _estimate_cost(input_tokens, output_tokens)

    trace_data = {
        "name":          name,
        "input":         prompt[:500],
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
                metadata.get("component", "llm") if metadata else "llm",
                (metadata or {}).get("intent") or (metadata or {}).get("route"),
            ] if t]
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
            pass

    return trace_data


def trace_mcp_agent(
    prompt:     str,
    response:   str,
    latency_ms: int,
    session_id: str,
) -> dict:
    return trace_llm_call(
        name="mcp_agent.react",
        prompt=prompt,
        response=response,
        latency_ms=latency_ms,
        metadata={"session_id": session_id, "component": "mcp_agent"},
    )


def add_session_cost(session_id: str, cost_usd: float) -> None:
    _session_costs[session_id] = _session_costs.get(session_id, 0.0) + cost_usd


def get_session_cost(session_id: str) -> float:
    return _session_costs.get(session_id, 0.0)


def get_all_costs() -> dict:
    return dict(_session_costs)


def get_all_traces() -> list[dict]:
    return list(_all_traces[-200:])
