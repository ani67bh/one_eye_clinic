# Booking Assistant — Call Sequence

End-to-end trace of a request through every layer of the v4 stack.
Example: **"Cancel Arjun Mehta's appointment"**

---

## Overview

```
Browser (React)
   │  HTTP POST + JWT
   ▼
FastAPI (Python)
   │
   ▼
LangGraph Graph
   │
   ├── classify_intent_node ──► Gemini API  (intent + entities JSON)
   │
   └── prepare_write_node ────► SQLite      (look up patient + appointment)
                                             store pending in memory
   │
   ▼
React shows confirmation card
   │  HTTP POST (confirm)
   ▼
FastAPI confirm()
   │
   └── _execute_cancel() ─────► SQLite      (update appointment + free slot)
   │
   ▼
React shows ✅ result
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
