# Booking Assistant — Call Sequence

End-to-end trace of all three write operations through every layer of the v4 stack.

| Operation | Example message |
|---|---|
| **Book** | "Book an appointment for Priya Sharma tomorrow at 11am" |
| **Cancel** | "Cancel Arjun Mehta's appointment" |
| **Reschedule** | "Reschedule Sunita Verma's appointment to December 25 at 2pm" |

---

## Overview — all three operations

All three write operations share the same 2-call pattern:
**Call 1** → chat (classify + prepare) → confirmation card
**Call 2** → confirm → execute write → result

```
                    BOOK                  CANCEL               RESCHEDULE
User message  "Book Priya tomorrow    "Cancel Arjun's       "Reschedule Sunita to
               at 11am"                appointment"          Dec 25 at 2pm"
                    │                      │                      │
                    ▼                      ▼                      ▼
              [React + Axios + JWT]──────────────────────────────────►[FastAPI]
                                                                         │
                                                                    [LangGraph]
                                                                         │
                                                              [Gemini]◄──┤ classify_intent
                                                                         │  intent = book/cancel/reschedule
                                                                         │  entities extracted
                                                              [SQLite]◄──┤ prepare_write_node
                    │                      │                      │
              resolve slot           lookup patient          lookup patient
              by date+time           & appointment           old appt + new slot
                    │                      │                      │
              pending stored         pending stored          pending stored
                    │                      │                      │
              ◄─────────── interrupted=true, interrupt_data ──────────────
                    │                      │                      │
              Green card             Red card              Orange card
              "Book for..."          "Cancel for..."       "Reschedule from...→..."
                    │                      │                      │
              Staff confirms         Staff confirms         Staff confirms
                    │                      │                      │
              [React + Axios + JWT]──────────────────────────────────►[FastAPI confirm()]
                                                                         │
                              _execute_book()           _execute_cancel()    _execute_reschedule()
                                    │                        │                      │
                              [SQLite]◄────────────────────────────────────────►[SQLite]
              create Appointment    │   appt.status=cancelled  │   old slot freed
              slot.available=False  │   slot.available=True    │   new slot booked
                                    │                          │   appt.timeslot_id updated
              ◄─────────── ✅ result ─────────────────────────────────────────────
```

---

## Step-by-Step

### 1. User types in BookingAssistant.tsx (React)

```
User types "Cancel Arjun Mehta's appointment"
→ input state updates
→ User hits Enter → send() called
→ sessionId loaded from sessionStorage (persists across navigation)
→ messages state updated with user bubble
→ api.post('/booking-agent/chat', { message, session_id })
```

**Files:** `frontend/src/pages/BookingAssistant.tsx`
           `frontend/src/services/api.ts`

---

### 2. Axios → FastAPI (port 8000)

```
Axios interceptor attaches JWT token to Authorization header
→ POST http://localhost:8000/booking-agent/chat
   Body: { "message": "Cancel Arjun Mehta's appointment",
           "session_id": "session_1703234..." }
```

**Files:** `frontend/src/services/api.ts`

---

### 3. FastAPI Router

```
POST /booking-agent/chat
→ require_role("staff") — decodes JWT, checks role = "staff"
   └── 403 if not staff
→ calls chat(message, session_id) in booking_agent_service
```

**Files:** `backend/routers/booking_agent.py`
           `backend/dependencies.py`

---

### 4. LangGraph Graph — entry

```
chat() builds initial BookingState:
  {
    session_id, user_message, history (last 6 turns),
    intent: "", entities: {}, pending_action: None,
    reply: "", interrupted: False
  }
→ graph.invoke(state, config={ thread_id: session_id })
→ Graph enters: classify_intent_node
```

**Files:** `backend/services/booking_agent_service.py`

---

### 5. classify_intent_node → Gemini API

```
Builds CLASSIFY_PROMPT:
  - Today's date + tomorrow's date (for relative date resolution)
  - Last 6 messages of conversation history
  - User's message

→ google.genai.Client.models.generate_content(
     model="gemini-3.5-flash-lite",
     contents=prompt
   )

Gemini returns JSON:
  {
    "intent": "cancel",
    "entities": {
      "patient_name": "Arjun Mehta",
      "appointment_id": null,
      ...
    },
    "reply": "I'll arrange the cancellation."
  }

→ State updated: intent="cancel", entities={...}
→ route_intent() returns "prepare_write"
```

**Files:** `backend/services/booking_agent_service.py` → `classify_intent_node`
**External:** Google Gemini API (gemini-3.5-flash-lite)

> This is the **only Gemini call** per chat message.

---

### 6. prepare_write_node → SQLite

```
intent = "cancel"
patient_name = "Arjun Mehta"
appointment_id = None (not provided by user)

→ DB: SELECT * FROM patients WHERE full_name ILIKE '%Arjun Mehta%'
   └── found: Patient(id=2, full_name="Arjun Mehta")

→ DB: SELECT * FROM appointments
      WHERE patient_id=2 AND status='scheduled' LIMIT 1
   └── found: Appointment(id=3, timeslot_id=5, doctor_id=1)

→ DB: SELECT * FROM time_slots WHERE id=5
   └── slot: TimeSlot(slot_date="2026-12-28", start_time="09:00")

→ DB: SELECT * FROM doctors WHERE id=1
   └── doctor: Doctor(full_name="Dr. Rajan Kumar")

Builds pending action:
  _pending[session_id] = {
    "action": "cancel",
    "summary": "Cancel appointment for Arjun Mehta with
                Dr. Rajan Kumar on 2026-12-28 at 09:00?",
    "details": { "appointment_id": 3 }
  }

Returns:
  interrupted = True
  interrupt_data = { action, summary, details }
  reply = "Please review and confirm the cancel below."
```

**Files:** `backend/services/booking_agent_service.py` → `prepare_write_node`
**DB:** SQLite via SQLAlchemy ORM

---

### 7. FastAPI Response → React

```
FastAPI returns:
  {
    "reply": "Please review and confirm the cancel below.",
    "interrupted": true,
    "interrupt_data": {
      "action": "cancel",
      "summary": "Cancel appointment for Arjun Mehta...",
      "details": { "appointment_id": 3 }
    }
  }

React:
  → Adds bot message bubble with reply text
  → Detects interrupted=true → renders confirmation card
     (red badge, action summary, Confirm / Cancel buttons)
  → Saves messages to sessionStorage
```

**Files:** `frontend/src/pages/BookingAssistant.tsx`

---

### 8. Staff clicks Confirm → second API call

```
handleConfirm(true)
→ api.post('/booking-agent/confirm', { session_id, confirmed: true })
→ FastAPI: require_role("staff") check
→ calls confirm(True, session_id)
```

**Files:** `frontend/src/pages/BookingAssistant.tsx`
           `backend/routers/booking_agent.py`

---

### 9. confirm() → _execute_cancel() → SQLite

```
confirm() retrieves _pending[session_id]:
  action = "cancel", details = { appointment_id: 3 }

Calls _execute_cancel({ appointment_id: 3 }):

→ DB: SELECT * FROM appointments WHERE id=3
   └── Appointment(id=3, status="scheduled", timeslot_id=5)

→ DB: SELECT * FROM time_slots WHERE id=5
   └── TimeSlot(id=5, is_available=False)

→ appt.status = "cancelled"
   slot.is_available = True
   db.commit()

Returns:
  "✅ Appointment 3 cancelled. Slot is now free."

Appends to _history[session_id]
Clears _pending[session_id] = None
```

**Files:** `backend/services/booking_agent_service.py` → `confirm`, `_execute_cancel`
**DB:** SQLite via SQLAlchemy ORM

---

### 10. Final response → React

```
FastAPI returns:
  {
    "reply": "✅ Appointment 3 cancelled. Slot is now free.",
    "interrupted": false,
    "interrupt_data": null
  }

React:
  → Removes confirmation card (interrupted=false)
  → Adds ✅ bot message bubble
  → Saves updated messages to sessionStorage
```

---

---

---

# BOOK Flow

Example: **"Book an appointment for Priya Sharma tomorrow at 11am"**

---

### 1–5. Same as Cancel (React → Axios → FastAPI → LangGraph → Gemini)

```
Gemini returns:
  {
    "intent": "book",
    "entities": {
      "patient_name": "Priya Sharma",
      "slot_date": "2026-12-23",      ← tomorrow resolved by LLM
      "slot_time": "11:00",           ← "11am" converted to 24h
      "timeslot_id": null             ← no explicit ID, resolve by date+time
    },
    "reply": "I'll arrange the booking."
  }

→ route_intent() returns "prepare_write"
```

---

### 6. prepare_write_node → SQLite (Book)

```
intent = "book"
patient_name = "Priya Sharma"
slot_date = "2026-12-23", slot_time = "11:00"

Step A — Resolve patient:
→ DB: SELECT * FROM patients WHERE full_name ILIKE '%Priya Sharma%'
   └── Patient(id=1, full_name="Priya Sharma")

Step B — Resolve slot by date + time (no explicit timeslot_id given):
→ Normalise time: "11:00" → "11:00" (already 24h)
→ DB: SELECT * FROM doctors LIMIT 1
   └── Doctor(id=1, full_name="Dr. Rajan Kumar")
→ DB: SELECT * FROM time_slots
      WHERE doctor_id=1 AND slot_date="2026-12-23"
        AND start_time="11:00" AND is_available=True
   └── TimeSlot(id=12, slot_date="2026-12-23", start_time="11:00")

Step C — Build pending action:
  _pending[session_id] = {
    "action": "book",
    "summary": "Book appointment for Priya Sharma with
                Dr. Rajan Kumar on 2026-12-23 at 11:00?",
    "details": {
      "patient_id":   1,
      "patient_name": "Priya Sharma",
      "timeslot_id":  12,
      "date":         "2026-12-23",
      "time":         "11:00",
      "doctor":       "Dr. Rajan Kumar"
    }
  }

Returns:
  interrupted = True
  reply = "Ready to book for Priya Sharma. Please confirm below."
```

**Files:** `backend/services/booking_agent_service.py` → `prepare_write_node`
**DB:** SQLite via SQLAlchemy ORM

---

### 7. React shows green confirmation card

```
React receives interrupted=true, action="book"
→ Renders green confirmation card:
     ┌─────────────────────────────────────┐
     │  BOOK   Confirmation Required       │
     │  Book appointment for Priya Sharma  │
     │  with Dr. Rajan Kumar on 2026-12-23 │
     │  at 11:00?                          │
     │  [ ✓ Confirm ]   [ ✗ Cancel ]       │
     └─────────────────────────────────────┘
```

---

### 8–9. Staff confirms → _execute_book() → SQLite

```
confirm() retrieves _pending[session_id]:
  action = "book"
  details = { patient_id: 1, timeslot_id: 12 }

Calls _execute_book({ patient_id: 1, timeslot_id: 12 }):

→ DB: SELECT * FROM time_slots WHERE id=12
   └── TimeSlot(id=12, is_available=True)  ← double-check still available

→ INSERT INTO appointments
     (patient_id=1, doctor_id=1, timeslot_id=12, status="scheduled")
   └── Appointment(id=5)

→ UPDATE time_slots SET is_available=False WHERE id=12

→ db.commit()

Returns:
  "✅ Appointment booked! ID: 5 — Priya Sharma with
   Dr. Rajan Kumar on 2026-12-23 at 11:00."

Appends to _history[session_id]
Clears _pending[session_id] = None
```

**Files:** `backend/services/booking_agent_service.py` → `confirm`, `_execute_book`
**DB:** SQLite via SQLAlchemy ORM

---

### Data flow summary (Book)

```
"Book Priya Sharma tomorrow at 11am"
         │
         ▼
   [React + Axios]  ──── JWT ────►  [FastAPI]
                                        │
                                   [LangGraph]
                                        │
                              [Gemini] ◄─┤ classify_intent
                                        │  intent=book
                                        │  slot_date=tomorrow, slot_time=11:00
                              [SQLite] ◄─┤ prepare_write
                                        │  resolve patient → Patient(id=1)
                                        │  resolve slot by date+time → Slot(id=12)
                                        │  pending stored
                    ◄── interrupted=true, green card ───
         │
   Staff confirms
         │
         ▼
   [React + Axios]  ──── JWT ────►  [FastAPI]
                                        │
                                   [confirm()]
                                        │
                              [SQLite] ◄─┤ _execute_book
                                        │  INSERT appointment
                                        │  slot.is_available = False
                    ◄── ✅ Booked ───────
         │
   React shows result
```

---

---

# RESCHEDULE Flow

Example: **"Reschedule Sunita Verma's appointment to December 25 at 2pm"**

---

### 1–5. Same as Cancel (React → Axios → FastAPI → LangGraph → Gemini)

```
Gemini returns:
  {
    "intent": "reschedule",
    "entities": {
      "patient_name":    "Sunita Verma",
      "slot_date":       "2026-12-25",    ← NEW target date (not old date)
      "slot_time":       "14:00",         ← "2pm" converted to 24h
      "appointment_id":  null,            ← no explicit ID, resolve by name
      "new_timeslot_id": null             ← no explicit ID, resolve by date+time
    },
    "reply": "I'll arrange the reschedule."
  }

→ route_intent() returns "prepare_write"
```

> The classifier prompt explicitly instructs Gemini: `slot_date` = NEW target date, not the existing appointment's date.

---

### 6a. prepare_write_node — missing date/time guard

```
If slot_date or slot_time is missing (e.g. user just said
"Reschedule Sunita's appointment" with no new date/time):

→ DB: Look up Sunita's existing appointment
   └── Appointment(id=4, timeslot_id=7)
→ DB: SELECT * FROM time_slots WHERE id=7
   └── TimeSlot(slot_date="2026-12-23", start_time="09:00")

Returns WITHOUT building a pending action:
  interrupted = False
  reply = "I found Sunita Verma's scheduled appointment
           (currently on 2026-12-23 at 09:00).
           What date and time would you like to reschedule to?"

→ No confirmation card shown; agent asks for clarification instead.
```

---

### 6b. prepare_write_node → SQLite (full reschedule)

```
intent = "reschedule"
patient_name = "Sunita Verma"
slot_date = "2026-12-25", slot_time = "14:00"

Step A — Normalise new time:
  t = "14:00", no AM/PM
  → parts = ["14", "00"] → new_time = "14:00"

Step B — Resolve new slot by date + time:
→ DB: SELECT * FROM doctors LIMIT 1
   └── Doctor(id=1)
→ DB: SELECT * FROM time_slots
      WHERE doctor_id=1 AND slot_date="2026-12-25"
        AND start_time="14:00" AND is_available=True
   └── TimeSlot(id=22, slot_date="2026-12-25", start_time="14:00")
  → new_slot_id = 22

Step C — Resolve existing appointment by patient name:
→ DB: SELECT * FROM patients WHERE full_name ILIKE '%Sunita Verma%'
   └── Patient(id=3)
→ DB: SELECT * FROM appointments
      WHERE patient_id=3 AND status='scheduled' LIMIT 1
   └── Appointment(id=4, timeslot_id=7, doctor_id=1)
  → appt_id = 4

Step D — Fetch old slot for summary:
→ DB: SELECT * FROM time_slots WHERE id=7
   └── TimeSlot(slot_date="2026-12-23", start_time="09:00")  ← old slot

Step E — Build pending action:
  _pending[session_id] = {
    "action": "reschedule",
    "summary": "Reschedule Sunita Verma from
                2026-12-23 09:00 → 2026-12-25 at 14:00
                with Dr. Rajan Kumar?",
    "details": {
      "appointment_id":  4,
      "new_timeslot_id": 22
    }
  }

Returns:
  interrupted = True
  reply = "Ready to reschedule. Please confirm below."
```

**Files:** `backend/services/booking_agent_service.py` → `prepare_write_node`
**DB:** SQLite via SQLAlchemy ORM

---

### 7. React shows orange confirmation card

```
React receives interrupted=true, action="reschedule"
→ Renders orange confirmation card:
     ┌──────────────────────────────────────────────┐
     │  RESCHEDULE   Confirmation Required          │
     │  Reschedule Sunita Verma from                │
     │  2026-12-23 09:00 → 2026-12-25 at 14:00     │
     │  with Dr. Rajan Kumar?                       │
     │  [ ✓ Confirm ]   [ ✗ Cancel ]                │
     └──────────────────────────────────────────────┘
```

---

### 8–9. Staff confirms → _execute_reschedule() → SQLite

```
confirm() retrieves _pending[session_id]:
  action = "reschedule"
  details = { appointment_id: 4, new_timeslot_id: 22 }

Calls _execute_reschedule({ appointment_id: 4, new_timeslot_id: 22 }):

→ DB: SELECT * FROM appointments WHERE id=4
   └── Appointment(id=4, timeslot_id=7, status="scheduled")

→ DB: SELECT * FROM time_slots WHERE id=22
   └── TimeSlot(id=22, is_available=True)  ← double-check new slot free

→ DB: SELECT * FROM time_slots WHERE id=7  (old slot)
   └── TimeSlot(id=7, is_available=False)

→ old_slot.is_available = True             ← free old slot
   new_slot.is_available = False           ← reserve new slot
   appt.timeslot_id = 22                  ← update appointment
   appt.doctor_id   = new_slot.doctor_id  ← update doctor (same here)

→ db.commit()

Returns:
  "✅ Rescheduled to 2026-12-25 at 14:00
   with Dr. Rajan Kumar."

Appends to _history[session_id]
Clears _pending[session_id] = None
```

**Files:** `backend/services/booking_agent_service.py` → `confirm`, `_execute_reschedule`
**DB:** SQLite via SQLAlchemy ORM

---

### Data flow summary (Reschedule)

```
"Reschedule Sunita Verma to December 25 at 2pm"
         │
         ▼
   [React + Axios]  ──── JWT ────►  [FastAPI]
                                        │
                                   [LangGraph]
                                        │
                              [Gemini] ◄─┤ classify_intent
                                        │  intent=reschedule
                                        │  slot_date=2026-12-25 (NEW date)
                                        │  slot_time=14:00
                              [SQLite] ◄─┤ prepare_write
                                        │  resolve new slot → Slot(id=22)
                                        │  resolve patient → Patient(id=3)
                                        │  resolve old appt → Appt(id=4, slot=7)
                                        │  pending stored
                    ◄── interrupted=true, orange card ───
         │
   Staff confirms
         │
         ▼
   [React + Axios]  ──── JWT ────►  [FastAPI]
                                        │
                                   [confirm()]
                                        │
                              [SQLite] ◄─┤ _execute_reschedule
                                        │  old slot(id=7).is_available = True
                                        │  new slot(id=22).is_available = False
                                        │  appt.timeslot_id = 22
                    ◄── ✅ Rescheduled ──
         │
   React shows result
```

---

## Read-only flow (no confirmation needed)

For queries like **"Show Arjun Mehta's appointments"**:

```
classify_intent_node  →  intent = "read"
route_intent()        →  "execute_read"
execute_read_node     →  SQLite queries only
                      →  Returns text result directly
                      →  interrupted = False (no confirmation card)
```

No pending action, no confirm step, no Gemini second call.

---

## Technology responsibilities

| Layer | Technology | Role |
|---|---|---|
| Chat UI | React (TypeScript) | Renders messages, confirmation card, sessionStorage persistence |
| HTTP client | Axios | Attaches JWT, routes to FastAPI |
| API server | FastAPI (Python) | Auth middleware, request routing |
| Agent graph | LangGraph | Stateful intent graph, session memory via MemorySaver |
| Intent classification | Google Gemini (gemini-3.5-flash-lite) | Extracts intent + entities from natural language |
| Data access | SQLAlchemy ORM | Patient/appointment lookups and writes |
| Database | SQLite | Persistent storage for all clinic data |
| Session state | Python dicts (`_pending`, `_history`) | In-memory per-session pending actions and history |

---

## Data flow summary

```
"Cancel Arjun Mehta's appointment"
         │
         ▼
   [React + Axios]  ──── JWT ────►  [FastAPI]
                                        │
                                   [LangGraph]
                                        │
                              [Gemini] ◄─┤ classify_intent
                                        │  intent=cancel
                              [SQLite] ◄─┤ prepare_write
                                        │  pending stored
                                        │
                    ◄── interrupted=true, interrupt_data ───
         │
   Staff sees confirmation card
         │
   Staff clicks Confirm
         │
         ▼
   [React + Axios]  ──── JWT ────►  [FastAPI]
                                        │
                                   [confirm()]
                                        │
                              [SQLite] ◄─┤ _execute_cancel
                                        │  appt cancelled
                                        │  slot freed
                    ◄── ✅ Cancelled ────
         │
   React shows result
```
