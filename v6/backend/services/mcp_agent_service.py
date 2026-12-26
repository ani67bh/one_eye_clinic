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
    from mcp import StdioServerParameters
    python = sys.executable
    one_eye = str(BASE / "mcp_servers" / "one_eye_server.py")
    city_care = str(BASE / "mcp_servers" / "city_care_lab_server.py")
    return {
        "one-eye-clinic": StdioServerParameters(command=python, args=[one_eye]),
        "city-care-lab":  StdioServerParameters(command=python, args=[city_care]),
    }


async def _run_agent(message: str, session_id: str) -> dict:
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langgraph.prebuilt import create_react_agent
    from langchain_core.messages import HumanMessage, AIMessage

    history = _history.get(session_id, [])
    tool_log = _tool_calls.get(session_id, [])

    server_params = _get_server_params()

    async with MultiServerMCPClient(server_params) as client:
        tools = client.get_tools()

        llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0,
        )

        agent = create_react_agent(llm, tools)

        # Build message history for context
        lc_messages = []
        for m in history[-6:]:
            if m["role"] == "user":
                lc_messages.append(HumanMessage(content=m["text"]))
            else:
                lc_messages.append(AIMessage(content=m["text"]))
        lc_messages.append(HumanMessage(content=message))

        result = await agent.ainvoke({"messages": lc_messages})

        # Extract final reply
        reply = ""
        new_tool_calls = []
        for msg in result["messages"]:
            if hasattr(msg, "tool_calls") and msg.tool_calls:
                for tc in msg.tool_calls:
                    new_tool_calls.append({
                        "server":  _resolve_server(tc["name"], tools),
                        "tool":    tc["name"],
                        "args":    tc["args"],
                        "result":  None,
                    })
            elif hasattr(msg, "content") and isinstance(msg.content, str) and msg.content:
                # Tool result messages
                if hasattr(msg, "name") and msg.name:
                    for tc in reversed(new_tool_calls):
                        if tc["tool"] == msg.name and tc["result"] is None:
                            tc["result"] = msg.content
                            break
                else:
                    reply = msg.content

        # Update history
        history.append({"role": "user", "text": message})
        if reply:
            history.append({"role": "assistant", "text": reply})
        _history[session_id] = history

        tool_log.extend(new_tool_calls)
        _tool_calls[session_id] = tool_log[-50:]  # keep last 50

        return {
            "reply":      reply,
            "tool_calls": new_tool_calls,
        }


def _resolve_server(tool_name: str, tools) -> str:
    for t in tools:
        if hasattr(t, "name") and t.name == tool_name:
            # langchain-mcp-adapters stores server name in metadata
            meta = getattr(t, "metadata", {}) or {}
            return meta.get("server", "unknown")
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
