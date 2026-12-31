"""
MCP Agent Service — connects to both MCP servers via stdio,
loads their tools, and runs a LangGraph ReAct agent.

Architecture:
  One Eye MCP Server  ──┐
                         ├──► MCP Client (langchain-mcp-adapters)
  City Care Lab MCP  ───┘       │
                               LangGraph ReAct Agent (Gemini)
                                 │
                              FastAPI /agent/chat
"""
import asyncio
import os
import sys
from pathlib import Path

BASE = Path(__file__).parent.parent

_history: dict[str, list[dict]] = {}
_tool_calls: dict[str, list[dict]] = {}


def _get_server_params():
    python   = sys.executable
    one_eye  = str(BASE / "mcp_servers" / "one_eye_server.py")
    city_care = str(BASE / "mcp_servers" / "city_care_lab_server.py")
    return {
        "one-eye-clinic": {
            "transport": "stdio",
            "command":   python,
            "args":      [one_eye],
        },
        "city-care-lab": {
            "transport": "stdio",
            "command":   python,
            "args":      [city_care],
        },
    }


async def _run_agent(message: str, session_id: str) -> dict:
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langgraph.prebuilt import create_react_agent
    from langchain_core.messages import HumanMessage, AIMessage

    history = _history.get(session_id, [])
    tool_log = _tool_calls.get(session_id, [])

    server_params = _get_server_params()

    client = MultiServerMCPClient(server_params)
    tools = await client.get_tools()

    from datetime import date as _date, timedelta as _td
    from langchain_core.messages import SystemMessage
    today    = _date.today()
    tomorrow = today + _td(days=1)

    system_prompt = (
        f"You are a clinic assistant for One Eye Clinic. "
        f"Today's date is {today.isoformat()}. Tomorrow is {tomorrow.isoformat()}. "
        f"Always resolve relative dates like 'today', 'tomorrow', 'next Monday' to YYYY-MM-DD before calling tools. "
        f"Time slots are in HH:MM 24h format (e.g. '10:00', '14:00'). "
        f"Convert '2 pm' → '14:00', '10 am' → '10:00'. "
        f"After completing any action, always summarise what was done in a friendly message."
    )

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        temperature=0,
    )

    agent = create_react_agent(llm, tools)

    # Build message history with system prompt
    lc_messages = [SystemMessage(content=system_prompt)]
    for m in history[-6:]:
        if m["role"] == "user":
            lc_messages.append(HumanMessage(content=m["text"]))
        else:
            lc_messages.append(AIMessage(content=m["text"]))
    lc_messages.append(HumanMessage(content=message))

    result = await agent.ainvoke({"messages": lc_messages})

    # Extract tool calls and final reply from agent messages
    reply = ""
    new_tool_calls = []

    def _text(content) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(
                c.get("text", "") if isinstance(c, dict) else str(c)
                for c in content
            )
        return str(content) if content else ""

    for msg in result["messages"]:
        msg_type = type(msg).__name__

        # AI message with tool calls — record pending tool calls
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                new_tool_calls.append({
                    "server": _resolve_server(tc["name"], tools),
                    "tool":   tc["name"],
                    "args":   tc["args"],
                    "result": None,
                })

        # Tool result message — match to pending tool call
        elif msg_type == "ToolMessage":
            tool_name = getattr(msg, "name", None)
            content   = _text(msg.content)
            for tc in reversed(new_tool_calls):
                if (not tool_name or tc["tool"] == tool_name) and tc["result"] is None:
                    tc["result"] = content
                    break

        # Final AI message (no tool calls) — this is the reply
        elif msg_type == "AIMessage":
            text = _text(msg.content)
            if text:
                reply = text

    # Update history
    history.append({"role": "user", "text": message})
    if reply:
        history.append({"role": "assistant", "text": reply})
    _history[session_id] = history

    tool_log.extend(new_tool_calls)
    _tool_calls[session_id] = tool_log[-50:]

    return {
        "reply":      reply,
        "tool_calls": new_tool_calls,
    }


_ONE_EYE_TOOLS = {
    "get_available_slots", "book_appointment", "cancel_appointment",
    "reschedule_appointment", "get_patient_appointments", "get_patient_info",
    "save_visit_summary",
}
_CITY_CARE_TOOLS = {
    "get_test_types", "check_lab_availability", "order_test", "get_lab_results",
    "add_visit_report",
}

def _resolve_server(tool_name: str, tools=None) -> str:
    if tool_name in _ONE_EYE_TOOLS:
        return "one-eye-clinic"
    if tool_name in _CITY_CARE_TOOLS:
        return "city-care-lab"
    return "unknown"


def chat(message: str, session_id: str) -> dict:
    """Synchronous wrapper — called by FastAPI endpoint."""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(_run_agent(message, session_id))
    except Exception as e:
        return {"reply": f"Agent error: {e}", "tool_calls": []}
    finally:
        loop.close()


def get_tool_calls(session_id: str) -> list[dict]:
    return _tool_calls.get(session_id, [])


def clear_session(session_id: str) -> None:
    _history.pop(session_id, None)
    _tool_calls.pop(session_id, None)
