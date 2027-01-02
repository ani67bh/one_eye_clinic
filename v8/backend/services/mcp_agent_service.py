"""
MCP Agent Service — v8 (four MCP servers + HiTL + Opik + Safety)

Connects to four MCP servers:
  1. booking        (custom, stdio) — write tools, return HiTL pending tokens
  2. health-record  (custom, stdio) — lab + red_flag_check + visit_summary
  3. postgres-reader (official npx) — read-only SQL access to clinic DB
  4. brave-search   (official npx, optional) — live medical knowledge search

Human-in-the-Loop:
  Write tools return PENDING_CONFIRMATION: tokens. This service detects them,
  stores the pending action, and returns interrupted=True to the frontend.
  confirm() executes or discards the pending write directly via SQLAlchemy.

Observability:
  All LLM calls traced via trace_service (Opik if configured).
  Input/output safety checks via safety_service.
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

BASE = Path(__file__).parent.parent

_history:    dict[str, list[dict]] = {}
_tool_calls: dict[str, list[dict]] = {}
_pending:    dict[str, dict | None] = {}   # one pending HiTL action per session

_PENDING_PREFIX = "PENDING_CONFIRMATION:"


# ── Server config ─────────────────────────────────────────────────────────────

def _get_server_params() -> dict:
    python  = sys.executable
    booking = str(BASE / "mcp_servers" / "booking_server.py")
    health  = str(BASE / "mcp_servers" / "health_record_server.py")

    # Official Postgres MCP uses Node's pg driver — needs plain postgresql://
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@postgres-svc:5432/clinic")
    postgres_url = db_url.replace("postgresql+psycopg2://", "postgresql://")

    # Pass DATABASE_URL explicitly — subprocess may not inherit it from the parent.
    subprocess_env = {**os.environ, "DATABASE_URL": db_url}

    params = {
        "booking": {
            "transport": "stdio",
            "command":   python,
            "args":      [booking],
            "env":       subprocess_env,
        },
        "health-record": {
            "transport": "stdio",
            "command":   python,
            "args":      [health],
            "env":       subprocess_env,
        },
    }

    # Only add Postgres MCP reader when connected to a real PostgreSQL database.
    # sqlite:// URLs are used in local dev and CI — the npx server doesn't support them.
    if db_url.startswith("postgresql"):
        params["postgres-reader"] = {
            "transport": "stdio",
            "command":   "npx",
            "args":      ["-y", "@modelcontextprotocol/server-postgres", postgres_url],
        }

    brave_key = os.getenv("BRAVE_API_KEY", "").strip()
    if brave_key:
        params["brave-search"] = {
            "transport": "stdio",
            "command":   "npx",
            "args":      ["-y", "@modelcontextprotocol/server-brave-search"],
            "env":       {**os.environ, "BRAVE_API_KEY": brave_key},
        }

    return params


# ── HiTL helpers ──────────────────────────────────────────────────────────────

def _extract_pending(tool_calls: list[dict]) -> dict | None:
    """Find the first PENDING_CONFIRMATION token in tool call results."""
    for tc in tool_calls:
        result = tc.get("result", "")
        if isinstance(result, str) and result.startswith(_PENDING_PREFIX):
            try:
                return json.loads(result[len(_PENDING_PREFIX):])
            except json.JSONDecodeError:
                pass
    return None


def _execute_pending(pending: dict) -> str:
    """Execute a confirmed booking write directly via SQLAlchemy."""
    from database import SessionLocal
    from models.timeslot import TimeSlot
    from models.appointment import Appointment

    action  = pending.get("action")
    details = pending.get("details", {})
    db = SessionLocal()
    try:
        if action == "book":
            slot = db.get(TimeSlot, details["slot_id"])
            if not slot or not slot.is_available:
                return "❌ Slot is no longer available. Please choose another time."
            from models.appointment import Appointment
            appt = Appointment(
                patient_id=details["patient_id"],
                doctor_id=details["doctor_id"],
                timeslot_id=details["slot_id"],
                status="scheduled",
            )
            slot.is_available = False
            db.add(appt)
            db.commit()
            db.refresh(appt)
            return (f"✅ Appointment booked! ID={appt.id} — "
                    f"{details['patient_name']} with Dr. {details['doctor_name']} "
                    f"on {details['slot_date']} at {details['slot_time']}.")

        elif action == "cancel":
            appt = db.get(Appointment, details["appointment_id"])
            if not appt:
                return "❌ Appointment not found."
            slot = db.get(TimeSlot, details["slot_id"])
            appt.status = "cancelled"
            if slot:
                slot.is_available = True
            db.commit()
            return f"✅ Appointment {appt.id} for {details['patient_name']} cancelled."

        elif action == "reschedule":
            appt = db.get(Appointment, details["appointment_id"])
            if not appt:
                return "❌ Appointment not found."
            new_slot = db.get(TimeSlot, details["new_slot_id"])
            if not new_slot or not new_slot.is_available:
                return "❌ New slot is no longer available."
            old_slot = db.get(TimeSlot, details["old_slot_id"])
            if old_slot:
                old_slot.is_available = True
            new_slot.is_available = False
            appt.timeslot_id = new_slot.id
            appt.status = "rescheduled"
            db.commit()
            return (f"✅ Appointment {appt.id} for {details['patient_name']} rescheduled "
                    f"to {details['new_slot_date']} at {details['new_slot_time']}.")

        return f"❌ Unknown action: {action}"
    finally:
        db.close()


def _execute_order_test(details: dict) -> str:
    """Execute a confirmed lab test order (mirrors health_record_server logic)."""
    import random
    from datetime import datetime, timezone

    data_file = BASE / "city_care_lab_data.json"
    try:
        results = json.loads(data_file.read_text()) if data_file.exists() else {}
    except Exception:
        results = {}

    ref_num    = f"LAB-{random.randint(1000, 9999)}"
    patient    = details["patient_name"]
    test       = details["test_name"]
    date       = details["preferred_date"]
    results_dt = details["results_date"]

    results[f"{patient}|{test} (Ordered)"] = {
        "value":     f"Ordered — results expected by {results_dt}",
        "status":    "Pending",
        "reference": f"Ref: {ref_num}",
    }
    data_file.write_text(json.dumps(results, indent=2))

    return (
        f"✅ Lab test ordered!\n"
        f"   Reference No : {ref_num}\n"
        f"   Patient      : {patient}\n"
        f"   Test         : {test}\n"
        f"   Scheduled    : {date}\n"
        f"   Results by   : {results_dt}\n"
        f"   Cost         : {details.get('cost', 'N/A')}"
    )


# ── Server label resolver ─────────────────────────────────────────────────────

def _resolve_server(tool_name: str, server_params: dict) -> str:
    booking_tools = {
        "book_appointment", "cancel_appointment", "reschedule_appointment",
        "get_available_slots", "get_patient_appointments", "get_patient_info",
        "save_visit_summary",
    }
    health_tools  = {
        "get_test_types", "check_lab_availability", "order_test",
        "get_lab_results", "red_flag_check", "generate_visit_summary",
    }
    if tool_name in booking_tools:
        return "booking"
    if tool_name in health_tools:
        return "health-record"
    if "brave" in tool_name.lower() or "search" in tool_name.lower():
        return "brave-search"
    return "postgres-reader"


# ── Main agent ────────────────────────────────────────────────────────────────

async def _run_agent(message: str, session_id: str) -> dict:
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langgraph.prebuilt import create_react_agent
    from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
    from services import trace_service, safety_service
    from datetime import date as _date, timedelta as _td

    history   = _history.get(session_id, [])
    tool_log  = _tool_calls.get(session_id, [])
    today     = _date.today()
    tomorrow  = today + _td(days=1)

    system_prompt = (
        f"You are a clinic assistant for One Eye Clinic. "
        f"Today is {today.isoformat()}. Tomorrow is {tomorrow.isoformat()}. "
        f"Always resolve relative dates to YYYY-MM-DD. Time slots use HH:MM 24h format. "
        f"You have four MCP servers:\n"
        f"  • booking — book/cancel/reschedule appointments (writes need confirmation)\n"
        f"  • health-record — lab tests, results, red flag checks, visit summaries\n"
        f"  • postgres-reader — query the clinic database for slots, patients, appointments\n"
        f"  • brave-search — search live medical knowledge (if available)\n"
        f"When a tool returns text starting with PENDING_CONFIRMATION, tell the user "
        f"what action is pending and that their confirmation is required. "
        f"Do NOT say the action is done until it is confirmed. "
        f"After completing any action, summarise what was done in a friendly message."
    )

    messages = [SystemMessage(content=system_prompt)]
    for m in history[-6:]:
        if m["role"] == "user":
            messages.append(HumanMessage(content=m["text"]))
        else:
            messages.append(AIMessage(content=m["text"]))
    messages.append(HumanMessage(content=message))

    server_params   = _get_server_params()
    new_tool_calls: list[dict] = []
    reply = "I encountered an error processing your request."
    start_ms = int(time.time() * 1000)

    client = MultiServerMCPClient(server_params)
    tools  = await client.get_tools()
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        temperature=0,
    )
    agent  = create_react_agent(llm, tools)
    result = await agent.ainvoke({"messages": messages})

    for msg in result.get("messages", []):
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                new_tool_calls.append({
                    "server": _resolve_server(tc.get("name", ""), server_params),
                    "tool":   tc.get("name", ""),
                    "args":   tc.get("args", {}),
                    "result": None,
                })
        if hasattr(msg, "content") and msg.content:
            msg_type = getattr(msg, "type", "")
            if msg_type == "tool":
                if new_tool_calls:
                    # Extract plain text from content blocks so PENDING_CONFIRMATION
                    # prefix survives the conversion.
                    content = msg.content
                    if isinstance(content, list):
                        parts = [c.get("text", "") if isinstance(c, dict) else str(c) for c in content]
                        result_text = "".join(parts).strip()
                    else:
                        result_text = str(content)
                    new_tool_calls[-1]["result"] = result_text[:500]
            elif msg_type == "ai" and not (hasattr(msg, "tool_calls") and msg.tool_calls):
                content = msg.content
                if content:
                    if isinstance(content, str):
                        reply = content
                    elif isinstance(content, list):
                        # Gemini returns list of content blocks: [{'type':'text','text':'...'}]
                        parts = [c.get("text", "") if isinstance(c, dict) else str(c) for c in content]
                        reply = "".join(parts).strip() or str(content)
                    else:
                        reply = str(content)

    latency = int(time.time() * 1000) - start_ms

    # Opik trace
    trace_service.trace_mcp_agent(
        prompt=message, response=reply,
        latency_ms=latency, session_id=session_id,
    )
    trace_service.add_session_cost(session_id, latency / 1000 * 0.000075)

    # Output safety
    safety_out = safety_service.check_output(reply)
    if not safety_out.safe and safety_out.severity == "high":
        reply += "\n\n⚠️ Safety note: this response may contain sensitive information."

    # Persist history
    history.append({"role": "user",      "text": message})
    history.append({"role": "assistant", "text": reply})
    _history[session_id]    = history
    tool_log.extend(new_tool_calls)
    _tool_calls[session_id] = tool_log[-50:]

    # HiTL detection
    pending = _extract_pending(new_tool_calls)
    if pending:
        _pending[session_id] = pending
        return {
            "reply":          reply,
            "tool_calls":     new_tool_calls,
            "interrupted":    True,
            "interrupt_data": pending,
        }

    _pending[session_id] = None
    return {
        "reply":          reply,
        "tool_calls":     new_tool_calls,
        "interrupted":    False,
        "interrupt_data": None,
    }


# ── Public API ────────────────────────────────────────────────────────────────

def chat(message: str, session_id: str) -> dict:
    from services import safety_service

    safety_in = safety_service.check_input(message)
    if safety_in.action == "block":
        return {
            "reply":          "⚠️ Your message was blocked by the safety filter. Please rephrase.",
            "tool_calls":     [],
            "interrupted":    False,
            "interrupt_data": None,
        }

    try:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, _run_agent(message, session_id)).result()
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(f"[agent error] {type(e).__name__}: {e}\n{tb}", flush=True)
        return {
            "reply":          f"Agent error: {type(e).__name__}: {e}",
            "tool_calls":     [],
            "interrupted":    False,
            "interrupt_data": None,
        }


def confirm(confirmed: bool, session_id: str) -> dict:
    """Execute or discard the pending HiTL write for this session."""
    pending = _pending.pop(session_id, None)

    if not confirmed:
        msg = "Action cancelled."
        _history.setdefault(session_id, []).append({"role": "assistant", "text": msg})
        return {"reply": msg, "tool_calls": [], "interrupted": False, "interrupt_data": None}

    if not pending:
        return {"reply": "No pending action found.", "tool_calls": [], "interrupted": False, "interrupt_data": None}

    if pending.get("action") == "order_test":
        result_msg = _execute_order_test(pending["details"])
    else:
        result_msg = _execute_pending(pending)

    _history.setdefault(session_id, []).append({"role": "assistant", "text": result_msg})
    return {"reply": result_msg, "tool_calls": [], "interrupted": False, "interrupt_data": None}


def get_tool_calls(session_id: str) -> list[dict]:
    return _tool_calls.get(session_id, [])[-50:]


def clear_session(session_id: str) -> None:
    _history.pop(session_id, None)
    _tool_calls.pop(session_id, None)
    _pending.pop(session_id, None)
