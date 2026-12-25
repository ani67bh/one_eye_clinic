"""
LangGraph Booking Agent — Option A: Intent nodes (no tool-calling loop).

Graph:
  START → classify_intent → route:
    read   → execute_read  → END
    write  → prepare_write → [INTERRUPT before execute_write]
                           → execute_write → END
    chat   → END

Human-in-the-loop via interrupt_before=["execute_write"].
State persisted per session via MemorySaver.
"""
import json
import os
import re
import time
from datetime import date as DateType
from typing import Annotated, Literal, TypedDict

from google import genai
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, END
from langgraph.types import Command

from database import SessionLocal
from models.appointment import Appointment
from models.doctor import Doctor
from models.patient import Patient
from models.timeslot import TimeSlot
from models.user import User

# ── Checkpointer ──────────────────────────────────────────────────────────────
_checkpointer = MemorySaver()

# ── Separate history + pending stores (outside LangGraph state) ──────────────
_history: dict[str, list[dict]] = {}
_pending: dict[str, dict | None] = {}   # pending write action per session

# ── State ─────────────────────────────────────────────────────────────────────

class BookingState(TypedDict):
    # Conversation
    session_id:     str
    history:        list[dict]          # [{role, text}]
    user_message:   str
    # Classification
    intent:         str                 # book | cancel | reschedule | read | chat
    entities:       dict
    # Write flow
    pending_action: dict | None
    # Output
    reply:          str
    interrupted:    bool
    interrupt_data: dict | None


# ── DB helper ─────────────────────────────────────────────────────────────────

def _db():
    return SessionLocal()


# ── Gemini helper ─────────────────────────────────────────────────────────────

def _gemini_generate(prompt: str, retries: int = 3) -> str:
    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    for attempt in range(retries):
        try:
            response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            return response.text.strip()
        except Exception as e:
            if "503" in str(e) or "UNAVAILABLE" in str(e):
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)  # exponential backoff: 1s, 2s
                    continue
            raise
    raise RuntimeError("Gemini is temporarily unavailable. Please try again in a moment.")


def _traced_gemini_generate(prompt: str, session_id: str, intent: str = "") -> str:
    """Calls _gemini_generate and logs the trace + cost to Opik and cost_service."""
    from services.trace_service import trace_booking_agent
    from services import cost_service
    t0       = time.time()
    response = _gemini_generate(prompt)
    latency  = int((time.time() - t0) * 1000)
    trace    = trace_booking_agent(prompt, response, latency, session_id, intent)
    cost_service.record("booking_agent", session_id, intent or "classify",
                        prompt, response)
    return response


# ── Node: classify_intent ─────────────────────────────────────────────────────

CLASSIFY_PROMPT = """\
You are a booking assistant for One Eye Clinic. Classify the user's message.

Today's date is {today}. Use this to resolve relative dates:
- "tomorrow" = {tomorrow}
- "today" = {today}
- "Monday", "next Tuesday" etc. = calculate from today
- "day after tomorrow" = {day_after_tomorrow}
- "day after [date]" e.g. "day after 27 dec" = add 1 day to that date = {year}-12-28 for "day after 27 dec"
- "day before [date]" = subtract 1 day from that date
- "in 2 days", "in 3 days" etc. = add N days to today
IMPORTANT: Always compute the final absolute YYYY-MM-DD date — never return relative expressions.

Respond with ONLY valid JSON (no markdown, no extra text):
{{
  "intent": "book" | "cancel" | "reschedule" | "read" | "chat",
  "entities": {{
    "patient_name":    "full name string or null",
    "doctor_id":       number or null,
    "slot_date":       "YYYY-MM-DD — for 'book': the desired appointment date; for 'reschedule': the NEW target date to move TO (NOT the existing appointment's date). Resolve all relative dates to absolute dates. null if not mentioned.",
    "slot_time":       "HH:MM in 24h format — for 'reschedule': the NEW time to move TO. null if not mentioned. Convert '11 AM'→'11:00', '2:30 PM'→'14:30', '3 pm'→'15:00', '3pm'→'15:00'",
    "appointment_id":  number or null,
    "timeslot_id":     number or null,
    "new_timeslot_id": number or null
  }},
  "reply": "one-line conversational response"
}}

Use "read" for: show/check slots, show appointments, list doctors, search patients.
Use "chat" for: greetings, general questions.
IMPORTANT: For book/cancel/reschedule, reply must NOT say the action is done. Say "I'll arrange..." never "I've booked...".
IMPORTANT: For reschedule, slot_date and slot_time must be the NEW date/time to reschedule TO, not the current appointment date.

Conversation history:
{history}

User: {message}
"""


def classify_intent_node(state: BookingState) -> dict:
    history_text = "\n".join(
        f"{'User' if m['role'] == 'user' else 'Bot'}: {m['text']}"
        for m in state["history"][-6:]
    )
    from datetime import timedelta
    today             = DateType.today()
    tomorrow          = today + timedelta(days=1)
    day_after_tomorrow = today + timedelta(days=2)
    prompt = CLASSIFY_PROMPT.format(
        today=today.isoformat(),
        tomorrow=tomorrow.isoformat(),
        day_after_tomorrow=day_after_tomorrow.isoformat(),
        year=today.year,
        history=history_text or "(none)",
        message=state["user_message"],
    )
    text   = _traced_gemini_generate(prompt, state.get("session_id", ""), "classify")
    match  = re.search(r"\{.*\}", text, re.DOTALL)
    parsed = {}
    if match:
        try:
            parsed = json.loads(match.group())
        except json.JSONDecodeError:
            pass

    intent = parsed.get("intent", "chat")
    return {
        "intent":   intent,
        "entities": parsed.get("entities", {}),
        "reply":    parsed.get("reply", ""),
    }


# ── Router ────────────────────────────────────────────────────────────────────

def route_intent(state: BookingState) -> Literal["execute_read", "prepare_write", "__end__"]:  # noqa
    intent = state.get("intent", "chat")
    if intent in ("book", "cancel", "reschedule"):
        return "prepare_write"
    if intent == "read":
        return "execute_read"
    return "__end__"


# ── Node: execute_read ────────────────────────────────────────────────────────

def _resolve_date(slot_date: str | None, state: BookingState) -> str | None:
    """Resolve 'today'/'tomorrow' from history if classifier missed the date."""
    if slot_date:
        return slot_date
    from datetime import timedelta as _td
    _today    = DateType.today()
    _all_text = " ".join(m["text"] for m in state.get("history", [])).lower()
    if "tomorrow" in _all_text:
        return (_today + _td(days=1)).isoformat()
    if "today" in _all_text:
        return _today.isoformat()
    return None


def execute_read_node(state: BookingState) -> dict:
    entities  = state.get("entities", {})
    doctor_id = entities.get("doctor_id")
    pat_name  = entities.get("patient_name")
    appt_id   = entities.get("appointment_id")
    # Only resolve date from history when no patient name is present — otherwise
    # stale date words in history ("tomorrow", "today") corrupt patient lookups.
    slot_date = _resolve_date(entities.get("slot_date"), state) if not pat_name else entities.get("slot_date")
    db = _db()
    try:
        # 1. If we have a patient name → show their appointments
        if pat_name:
            patient = db.query(Patient).filter(Patient.full_name.ilike(f"%{pat_name}%")).first()
            if not patient:
                result = f"No patient found matching '{pat_name}'."
            else:
                appts = db.query(Appointment).filter_by(patient_id=patient.id).all()
                if not appts:
                    result = f"No appointments found for {patient.full_name}."
                else:
                    lines = []
                    for a in appts:
                        slot   = db.get(TimeSlot, a.timeslot_id)
                        doctor = db.get(Doctor, a.doctor_id)
                        lines.append(
                            f"- appt_id={a.id} | {slot.slot_date if slot else 'N/A'} "
                            f"{slot.start_time if slot else ''} with Dr. "
                            f"{doctor.full_name if doctor else 'N/A'} [{a.status.upper()}]"
                        )
                    result = f"Appointments for {patient.full_name}:\n" + "\n".join(lines)

        # 2. If we have a date → show available slots
        elif slot_date:
            if not doctor_id:
                doctors = db.query(Doctor).all()
                if len(doctors) == 1:
                    doctor_id = doctors[0].id
            if doctor_id:
                slots = db.query(TimeSlot).filter_by(
                    doctor_id=doctor_id, slot_date=slot_date, is_available=True
                ).order_by(TimeSlot.start_time).all()
                doctor = db.get(Doctor, doctor_id)
                if not slots:
                    result = f"No available slots on {slot_date} for Dr. {doctor.full_name if doctor else doctor_id}."
                else:
                    lines  = [f"- {s.start_time} (slot_id={s.id})" for s in slots]
                    result = f"Available slots on {slot_date} with {doctor.full_name if doctor else f'doctor {doctor_id}'}:\n" + "\n".join(lines)
            else:
                doctors = db.query(Doctor).all()
                doc_list = "\n".join([f"- Dr. {d.full_name} (id={d.id})" for d in doctors])
                result = f"Which doctor? Available doctors:\n{doc_list}"

        # 3. If only doctor_id → list their upcoming slots
        elif doctor_id:
            doctors = db.query(Doctor).all()
            result  = "Available doctors:\n" + "\n".join(
                [f"- Dr. {d.full_name} (id={d.id}, {d.specialization})" for d in doctors]
            )

        # 4. Fallback — list doctors and ask for clarification
        else:
            doctors  = db.query(Doctor).all()
            doc_list = "\n".join([f"- Dr. {d.full_name} (id={d.id})" for d in doctors])
            result   = f"I can show available slots or appointments. Please provide a date and/or patient name.\nDoctors:\n{doc_list}"

    finally:
        db.close()

    return {"reply": result, "interrupted": False, "interrupt_data": None}


# ── Node: prepare_write ───────────────────────────────────────────────────────

def prepare_write_node(state: BookingState) -> dict:
    intent   = state["intent"]
    entities = state.get("entities", {})
    db = _db()
    try:
        if intent == "book":
            name      = entities.get("patient_name")
            slot_id   = entities.get("timeslot_id")
            slot_date = _resolve_date(entities.get("slot_date"), state)
            slot_time = entities.get("slot_time") or entities.get("start_time")

            # Fallback: extract time like "11:00", "11 am", "11am" from history
            if not slot_time:
                import re as _re
                _all_text = " ".join(m["text"] for m in state.get("history", [])).lower()
                _m = _re.search(r'\b(\d{1,2}):?(\d{2})?\s*(am|pm)\b', _all_text)
                if _m:
                    _h, _mn, _period = int(_m.group(1)), int(_m.group(2) or 0), _m.group(3)
                    if _period == "pm" and _h != 12: _h += 12
                    if _period == "am" and _h == 12: _h = 0
                    slot_time = f"{_h:02d}:{_mn:02d}"
                else:
                    _m2 = _re.search(r'\b(\d{1,2}):(\d{2})\b', _all_text)
                    if _m2:
                        slot_time = f"{int(_m2.group(1)):02d}:{_m2.group(2)}"
            patient   = db.query(Patient).filter(Patient.full_name.ilike(f"%{name}%")).first() if name else None
            slot      = db.get(TimeSlot, slot_id) if slot_id else None

            # Resolve slot by time + date if no explicit slot_id given
            if not slot and slot_date and slot_time:
                # Normalise time: "11:00 AM" → "11:00", "9:00" → "09:00"
                t = slot_time.strip().upper().replace(" ", "")
                if "AM" in t or "PM" in t:
                    import datetime
                    try:
                        fmt = "%I:%M%p" if ":" in t else "%I%p"
                        parsed = datetime.datetime.strptime(t, fmt)
                        slot_time = parsed.strftime("%H:%M")
                    except Exception:
                        pass
                else:
                    parts = slot_time.split(":")
                    slot_time = f"{int(parts[0]):02d}:{parts[1] if len(parts)>1 else '00'}"

                # Find the first available doctor (clinic has one doctor)
                doctor_obj = db.query(Doctor).first()
                if doctor_obj:
                    slot = db.query(TimeSlot).filter_by(
                        doctor_id=doctor_obj.id,
                        slot_date=slot_date,
                        start_time=slot_time,
                        is_available=True,
                    ).first()

            if not patient or not slot or not slot.is_available:
                missing = []
                if not patient: missing.append("patient name")
                if not slot:    missing.append(f"available slot (date={slot_date}, time={slot_time})")
                reply   = f"I couldn't find the {' and '.join(missing)}. Please check and try again."
                pending = None
            else:
                doctor  = db.get(Doctor, slot.doctor_id)
                pending = {
                    "action":  "book",
                    "summary": (
                        f"Book appointment for {patient.full_name} with "
                        f"Dr. {doctor.full_name if doctor else 'Unknown'} on "
                        f"{slot.slot_date} at {slot.start_time}?"
                    ),
                    "details": {
                        "patient_id":   patient.id,
                        "patient_name": patient.full_name,
                        "timeslot_id":  slot.id,
                        "date":         str(slot.slot_date),
                        "time":         slot.start_time,
                        "doctor":       doctor.full_name if doctor else "Unknown",
                    },
                }
                reply = f"Ready to book for {patient.full_name}. Please confirm below."

        elif intent == "cancel":
            appt_id  = entities.get("appointment_id")
            pat_name = entities.get("patient_name")

            # Look up by patient name if no explicit appointment_id
            if not appt_id and pat_name:
                patient_obj = db.query(Patient).filter(Patient.full_name.ilike(f"%{pat_name}%")).first()
                if patient_obj:
                    existing_appt = db.query(Appointment).filter(
                        Appointment.patient_id == patient_obj.id,
                        Appointment.status.in_(["scheduled", "rescheduled"]),
                    ).first()
                    if existing_appt:
                        appt_id = existing_appt.id

            appt = db.get(Appointment, appt_id) if appt_id else None
            if not appt or appt.status not in ("scheduled", "rescheduled"):
                if pat_name and not appt:
                    reply = (
                        f"I couldn't find an active appointment for '{pat_name}'. "
                        f"Try 'show appointments for {pat_name}' to check what's booked."
                    )
                else:
                    reply = "Please provide the patient name or appointment ID to cancel."
                pending = None
            else:
                slot    = db.get(TimeSlot, appt.timeslot_id)
                patient = db.get(Patient, appt.patient_id)
                doctor  = db.get(Doctor, appt.doctor_id)
                pending = {
                    "action":  "cancel",
                    "summary": (
                        f"Cancel appointment for {patient.full_name if patient else 'Unknown'} "
                        f"with Dr. {doctor.full_name if doctor else 'Unknown'} on "
                        f"{slot.slot_date if slot else 'N/A'} at {slot.start_time if slot else 'N/A'}?"
                    ),
                    "details": {"appointment_id": appt_id},
                }
                reply = "Ready to cancel. Please confirm below."

        elif intent == "reschedule":
            appt_id     = entities.get("appointment_id")
            new_slot_id = entities.get("new_timeslot_id")
            pat_name    = entities.get("patient_name")
            new_date    = _resolve_date(entities.get("slot_date"), state)
            new_time    = entities.get("slot_time") or entities.get("start_time")

            # If new date/time is missing, look up existing appointment and ask for it
            if not new_slot_id and (not new_date or not new_time):
                # Try to surface the existing appointment so the user has context
                existing_info = ""
                if not appt_id and pat_name:
                    patient_obj = db.query(Patient).filter(Patient.full_name.ilike(f"%{pat_name}%")).first()
                    if patient_obj:
                        existing_appt = db.query(Appointment).filter(
                            Appointment.patient_id == patient_obj.id,
                            Appointment.status.in_(["scheduled", "rescheduled"]),
                        ).first()
                        if existing_appt:
                            old_slot = db.get(TimeSlot, existing_appt.timeslot_id)
                            if old_slot:
                                existing_info = f" (currently on {old_slot.slot_date} at {old_slot.start_time})"
                            reply = (
                                f"I found {patient_obj.full_name}'s scheduled appointment{existing_info}. "
                                f"What date and time would you like to reschedule to?"
                            )
                        else:
                            reply = (
                                f"I couldn't find any scheduled appointments for {patient_obj.full_name}. "
                                f"Please book an appointment first, then you can reschedule it."
                            )
                    else:
                        reply = f"I couldn't find a patient named '{pat_name}'. Please check the name and try again."
                elif appt_id:
                    reply = "What date and time would you like to reschedule this appointment to?"
                else:
                    reply = "Who would you like to reschedule, and what is the new date and time?"
                return {
                    "pending_action": None,
                    "reply":          reply,
                    "interrupted":    False,
                    "interrupt_data": None,
                }

            # Normalize new_time format
            import re as _re, datetime as _dt
            t = new_time.strip().upper().replace(" ", "")
            if "AM" in t or "PM" in t:
                try:
                    fmt = "%I:%M%p" if ":" in t else "%I%p"
                    new_time = _dt.datetime.strptime(t, fmt).strftime("%H:%M")
                except Exception:
                    pass
            else:
                parts = new_time.split(":")
                new_time = f"{int(parts[0]):02d}:{parts[1] if len(parts)>1 else '00'}"

            # Resolve new_slot by time+date if no explicit slot_id
            if not new_slot_id:
                doc_obj = db.query(Doctor).first()
                if doc_obj:
                    ns = db.query(TimeSlot).filter_by(
                        doctor_id=doc_obj.id, slot_date=new_date,
                        start_time=new_time, is_available=True
                    ).first()
                    if ns:
                        new_slot_id = ns.id

            # Resolve existing appointment by patient name if no appt_id
            if not appt_id and pat_name:
                patient_obj = db.query(Patient).filter(Patient.full_name.ilike(f"%{pat_name}%")).first()
                if patient_obj:
                    existing_appt = db.query(Appointment).filter(
                        Appointment.patient_id == patient_obj.id,
                        Appointment.status.in_(["scheduled", "rescheduled"]),
                    ).first()
                    if existing_appt:
                        appt_id = existing_appt.id

            appt     = db.get(Appointment, appt_id) if appt_id else None
            new_slot = db.get(TimeSlot, new_slot_id) if new_slot_id else None

            if not appt or appt.status not in ("scheduled", "rescheduled") or not new_slot or not new_slot.is_available:
                if not appt:
                    name_hint = f" for '{pat_name}'" if pat_name else ""
                    reply = (
                        f"I couldn't find a scheduled appointment{name_hint}. "
                        f"Try asking 'show appointments for [patient name]' to check what's booked."
                    )
                else:
                    reply = (
                        f"I couldn't find an available slot on {new_date} at {new_time}. "
                        f"Try 'what slots are available on {new_date}?' to see open times."
                    )
                pending = None
            else:
                old_slot = db.get(TimeSlot, appt.timeslot_id)
                patient  = db.get(Patient, appt.patient_id)
                doctor   = db.get(Doctor, new_slot.doctor_id)
                pending  = {
                    "action":  "reschedule",
                    "summary": (
                        f"Reschedule {patient.full_name if patient else 'Unknown'} from "
                        f"{old_slot.slot_date if old_slot else 'N/A'} {old_slot.start_time if old_slot else ''} → "
                        f"{new_slot.slot_date} at {new_slot.start_time} "
                        f"with Dr. {doctor.full_name if doctor else 'Unknown'}?"
                    ),
                    "details": {
                        "appointment_id":  appt_id,
                        "new_timeslot_id": new_slot_id,
                    },
                }
                reply = "Ready to reschedule. Please confirm below."
        else:
            reply   = state.get("reply") or "How can I help?"
            pending = None

    finally:
        db.close()

    # Store pending in module-level dict (keyed by session_id via state)
    session_id = state.get("session_id", "")
    if pending:
        _pending[session_id] = pending
        return {
            "pending_action": None,
            "reply":          reply,
            "interrupted":    True,
            "interrupt_data": pending,
        }
    _pending[session_id] = None
    return {
        "pending_action": None,
        "reply":          reply,
        "interrupted":    False,
        "interrupt_data": None,
    }


# ── Node: execute_write ───────────────────────────────────────────────────────

def execute_write_node(state: BookingState) -> dict:
    pending = state.get("pending_action")
    if not pending:
        return {"reply": "No pending action.", "interrupted": False, "interrupt_data": None}

    action  = pending["action"]
    details = pending["details"]
    db = _db()
    try:
        if action == "book":
            slot = db.get(TimeSlot, details["timeslot_id"])
            if not slot or not slot.is_available:
                reply = "❌ Slot is no longer available."
            else:
                appt = Appointment(
                    patient_id=details["patient_id"],
                    doctor_id=slot.doctor_id,
                    timeslot_id=slot.id,
                    status="scheduled",
                )
                slot.is_available = False
                db.add(appt)
                db.commit()
                db.refresh(appt)
                doctor  = db.get(Doctor, slot.doctor_id)
                patient = db.get(Patient, details["patient_id"])
                reply = (
                    f"✅ Appointment booked! ID: {appt.id} — "
                    f"{patient.full_name if patient else 'Patient'} with "
                    f"Dr. {doctor.full_name if doctor else 'N/A'} on {slot.slot_date} at {slot.start_time}."
                )

        elif action == "cancel":
            appt = db.get(Appointment, details["appointment_id"])
            if not appt or appt.status not in ("scheduled", "rescheduled"):
                reply = "❌ Appointment not found or already cancelled."
            else:
                slot = db.get(TimeSlot, appt.timeslot_id)
                appt.status = "cancelled"
                if slot:
                    slot.is_available = True
                db.commit()
                reply = f"✅ Appointment {appt.id} cancelled. Slot is now free."

        elif action == "reschedule":
            appt     = db.get(Appointment, details["appointment_id"])
            new_slot = db.get(TimeSlot, details["new_timeslot_id"])
            if not appt or not new_slot or not new_slot.is_available:
                reply = "❌ Could not reschedule — slot no longer available."
            else:
                old_slot = db.get(TimeSlot, appt.timeslot_id)
                if old_slot:
                    old_slot.is_available = True
                new_slot.is_available = False
                appt.timeslot_id = new_slot.id
                appt.doctor_id   = new_slot.doctor_id
                appt.status      = "rescheduled"
                db.commit()
                doctor = db.get(Doctor, new_slot.doctor_id)
                reply  = (
                    f"✅ Rescheduled to {new_slot.slot_date} at {new_slot.start_time} "
                    f"with Dr. {doctor.full_name if doctor else 'N/A'}."
                )
        else:
            reply = "Unknown action."
    finally:
        db.close()

    return {
        "pending_action": None,
        "reply":          reply,
        "interrupted":    False,
        "interrupt_data": None,
    }


# ── Write executors (called directly by confirm()) ───────────────────────────

def _execute_book(details: dict) -> str:
    db = _db()
    try:
        slot = db.get(TimeSlot, details["timeslot_id"])
        if not slot or not slot.is_available:
            return "❌ Slot is no longer available."
        appt = Appointment(
            patient_id=details["patient_id"],
            doctor_id=slot.doctor_id,
            timeslot_id=slot.id,
            status="scheduled",
        )
        slot.is_available = False
        db.add(appt)
        db.commit()
        db.refresh(appt)
        doctor  = db.get(Doctor, slot.doctor_id)
        patient = db.get(Patient, details["patient_id"])
        return (
            f"✅ Appointment booked! ID: {appt.id} — "
            f"{patient.full_name if patient else 'Patient'} with "
            f"Dr. {doctor.full_name if doctor else 'N/A'} on {slot.slot_date} at {slot.start_time}."
        )
    finally:
        db.close()


def _execute_cancel(details: dict) -> str:
    db = _db()
    try:
        appt = db.get(Appointment, details["appointment_id"])
        if not appt or appt.status not in ("scheduled", "rescheduled"):
            return "❌ Appointment not found or already cancelled."
        slot = db.get(TimeSlot, appt.timeslot_id)
        appt.status = "cancelled"
        if slot:
            slot.is_available = True
        db.commit()
        return f"✅ Appointment {appt.id} cancelled. Slot is now free."
    finally:
        db.close()


def _execute_reschedule(details: dict) -> str:
    db = _db()
    try:
        appt     = db.get(Appointment, details["appointment_id"])
        new_slot = db.get(TimeSlot, details["new_timeslot_id"])
        if not appt or not new_slot or not new_slot.is_available:
            return "❌ Could not reschedule — slot no longer available."
        old_slot = db.get(TimeSlot, appt.timeslot_id)
        if old_slot:
            old_slot.is_available = True
        new_slot.is_available = False
        appt.timeslot_id = new_slot.id
        appt.doctor_id   = new_slot.doctor_id
        appt.status      = "rescheduled"
        db.commit()
        doctor = db.get(Doctor, new_slot.doctor_id)
        return (
            f"✅ Rescheduled to {new_slot.slot_date} at {new_slot.start_time} "
            f"with Dr. {doctor.full_name if doctor else 'N/A'}."
        )
    finally:
        db.close()


# ── Graph builder ─────────────────────────────────────────────────────────────

def _should_write(state: BookingState) -> Literal["prepare_write", "__end__"]:
    return "prepare_write" if state.get("pending_action") else "__end__"


def build_graph():
    g = StateGraph(BookingState)
    g.add_node("classify_intent", classify_intent_node)
    g.add_node("execute_read",    execute_read_node)
    g.add_node("prepare_write",   prepare_write_node)

    g.set_entry_point("classify_intent")
    g.add_conditional_edges("classify_intent", route_intent)
    g.add_edge("execute_read",  END)
    g.add_edge("prepare_write", END)

    return g.compile(checkpointer=_checkpointer)


_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


# ── Public API ────────────────────────────────────────────────────────────────

def chat(message: str, session_id: str) -> dict:
    graph  = get_graph()
    config = {"configurable": {"thread_id": session_id}}

    # History tracked in plain dict — no LangGraph update_state() calls
    history = _history.get(session_id, [])
    history.append({"role": "user", "text": message})

    result = graph.invoke(
        {
            "session_id":     session_id,
            "user_message":   message,
            "history":        history,
            "intent":         "",
            "entities":       {},
            "pending_action": None,
            "reply":          "",
            "interrupted":    False,
            "interrupt_data": None,
        },
        config,
    )

    interrupted    = result.get("interrupted", False)
    interrupt_data = result.get("interrupt_data")

    # When interrupted, don't show the LLM's premature "I've booked..." reply.
    # Let the confirmation card carry the details — just show a neutral prompt.
    if interrupted and interrupt_data:
        action = interrupt_data.get("action", "action")
        reply = f"Please review and confirm the {action} below."
    else:
        reply = result.get("reply", "")

    if reply:
        history.append({"role": "assistant", "text": reply})
    _history[session_id] = history

    return {
        "reply":          reply,
        "interrupted":    interrupted,
        "interrupt_data": interrupt_data,
    }


def confirm(confirmed: bool, session_id: str) -> dict:
    history = _history.get(session_id, [])
    pending = _pending.get(session_id)

    if not confirmed:
        _pending[session_id] = None
        reply = "Action cancelled. What else can I help you with?"
        history.append({"role": "assistant", "text": reply})
        _history[session_id] = history
        return {"reply": reply, "interrupted": False, "interrupt_data": None}

    if not pending:
        return {"reply": "No pending action found.", "interrupted": False, "interrupt_data": None}

    # Execute the write action directly — no LangGraph resume needed
    action  = pending["action"]
    details = pending["details"]
    _pending[session_id] = None

    if action == "book":
        reply = _execute_book(details)
    elif action == "cancel":
        reply = _execute_cancel(details)
    elif action == "reschedule":
        reply = _execute_reschedule(details)
    else:
        reply = "Unknown action."

    history.append({"role": "assistant", "text": reply})
    _history[session_id] = history
    return {"reply": reply, "interrupted": False, "interrupt_data": None}
