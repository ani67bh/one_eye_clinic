One Eye Clinic — Version 6 (v6)
================================================================================

WHAT THIS IS
------------
Builds on v5 by replacing the LangGraph booking agent with a full MCP
(Model Context Protocol) architecture. Two MCP servers expose clinic and
lab operations as callable skills. A LangGraph ReAct agent connects to both
servers via langchain-mcp-adapters and handles multi-domain requests in a
single message — e.g. "Book Priya for tomorrow AND order an HbA1c test".

This folder is standalone — its own backend, frontend, database, and venv.
Backend runs on port 8001. Frontend runs on port 3001.

No ingest.py or ChromaDB required — patient data is queried directly via
MCP tools, not via vector search.

================================================================================
WHAT'S NEW IN V6 — MCP Architecture
================================================================================

1. One Eye Clinic MCP Server  (mcp_servers/one_eye_server.py)
   - MCP server built with the official Anthropic MCP Python SDK
   - Transport: stdio (subprocess)
   - Skills (tools) exposed:
       get_available_slots      — list open slots for a date
       book_appointment         — book a slot for a patient
       cancel_appointment       — cancel a patient's active appointment
       reschedule_appointment   — move appointment to new date/time
       get_patient_appointments — list all appointments for a patient
       get_patient_info         — fetch patient medical profile

2. City Care Lab MCP Server  (mcp_servers/city_care_lab_server.py)
   - Simulated partner lab MCP server (no real lab backend)
   - Transport: stdio (subprocess)
   - Skills (tools) exposed:
       get_test_types           — catalogue of available lab tests
       check_lab_availability   — check if a test is available on a date
       order_test               — place a lab test order for a patient
       get_lab_results          — retrieve results for a patient

3. MCP Client Agent  (services/mcp_agent_service.py)
   - Uses langchain-mcp-adapters (MultiServerMCPClient) to connect to
     both MCP servers simultaneously via stdio
   - Loads all 10 tools from both servers into a single tool list
   - LangGraph ReAct agent (Gemini gemini-2.0-flash) reasons over tools
   - Single message can call tools from both servers in one turn

4. Live MCP Tool Trace Panel  (frontend: MCPAgent.tsx)
   - Right-side panel shows every MCP tool call in real time
   - Blue  = One Eye Clinic server call
   - Green = City Care Lab server call
   - Shows tool name, arguments, and result for each call

5. Lab Results Page  (frontend: LabResults.tsx)
   - Dedicated UI to fetch City Care Lab results per patient
   - Calls the MCP agent with a structured query

================================================================================
MCP ARCHITECTURE
================================================================================

  One Eye Clinic MCP Server         City Care Lab MCP Server
  (mcp_servers/one_eye_server.py)   (mcp_servers/city_care_lab_server.py)
   - 6 skills (clinic operations)    - 4 skills (lab operations)
         │                                   │
         └───────────────┬───────────────────┘
                         ↓
            MultiServerMCPClient
            (langchain-mcp-adapters)
                         ↓
            LangGraph ReAct Agent
            (Gemini gemini-2.0-flash)
                         ↓
            FastAPI  /agent/chat
                         ↓
            React Frontend (port 3001)
            ├── MCP Agent page (chat + live tool trace panel)
            └── Lab Results page

No ingest.py / ChromaDB needed — MCP tools query SQLite directly.

================================================================================
FOLDER STRUCTURE
================================================================================

v6/
  backend/
    main.py                   — FastAPI app (auth + appointments + /agent)
    database.py               — SQLAlchemy engine + Base
    dependencies.py           — JWT auth helpers
    seed.py                   — staff, doctor, 4 patients, 150 slots
    requirements.txt          — deps including mcp + langchain-mcp-adapters
    mcp_servers/
      one_eye_server.py       — One Eye Clinic MCP server (6 tools)
      city_care_lab_server.py — City Care Lab MCP server (4 tools)
    services/
      mcp_agent_service.py    — MCP client + LangGraph ReAct agent
      auth_service.py         — JWT + password hashing
      appointment_service.py  — booking logic
      slot_service.py         — slot management
    routers/
      agent.py                — /agent/chat, /agent/tools, /agent/session
      auth.py, appointments.py, doctors.py, patients.py, slots.py
    models/                   — SQLAlchemy ORM models
    schemas/                  — Pydantic request/response schemas
  frontend/
    src/
      pages/
        StaffDashboard.tsx    — v6 dashboard with MCP agent + lab cards
        MCPAgent.tsx          — unified MCP chat + live tool trace panel
        LabResults.tsx        — City Care Lab results viewer
        Login.tsx, Register.tsx
      components/             — shared components from v5
      context/                — AuthContext
      services/api.ts         — axios client pointing to port 8001
  README.md                   — this file

================================================================================
HOW TO RUN
================================================================================

FIRST TIME SETUP
----------------

  cd v6/backend
  python3 -m venv venv
  venv/bin/pip install bcrypt --only-binary=:all:
  venv/bin/pip install -r requirements.txt
  venv/bin/python seed.py        # creates clinic.db + 150 slots

  Note: No ingest.py needed — v6 does not use ChromaDB or RAG.

CONFIGURE ENVIRONMENT
---------------------

  # .env is copied from v5 — verify these are set:
  GOOGLE_API_KEY=your_gemini_api_key    # required for the ReAct agent

START BACKEND (port 8001)
-------------------------

  cd v6/backend
  venv/bin/uvicorn main:app --host 0.0.0.0 --port 8001

  The MCP servers (one_eye_server.py + city_care_lab_server.py) are
  launched automatically as subprocesses when the first agent call is made.

START FRONTEND (port 3001)
--------------------------

  cd v6/frontend
  npm install        # first time only
  npm run dev -- --port 3001
  Open: http://localhost:3001

================================================================================
DEMO CREDENTIALS
================================================================================

  Staff:    staff@clinic.com    / staffpass123
  Doctor:   doctor@clinic.com   / doctorpass123
  Patient 1: patient1@clinic.com / patient123  — Priya Sharma
  Patient 2: patient2@clinic.com / patient123  — Arjun Mehta
  Patient 3: patient3@clinic.com / patient123  — Sunita Verma
  Patient 4: patient4@clinic.com / patient123  — Rahul Nair

================================================================================
TEST THE MCP AGENT
================================================================================

  Login as staff → click "MCP Agent"

  Try these messages to see multi-server tool calls:

  Single-server (One Eye):
    "Book Priya Sharma for tomorrow at 10am"
    "Show Rahul Nair's appointments"
    "Cancel Sunita Verma's appointment"
    "What slots are available on 2026-12-28?"

  Single-server (City Care Lab):
    "What lab tests are available?"
    "Order an HbA1c test for Arjun Mehta for tomorrow"
    "Get lab results for Priya Sharma"
    "Check if Eye Pressure test is available on 2026-12-28"

  Multi-server (both MCP servers called in one message):
    "Book Priya Sharma for tomorrow at 10am and order an HbA1c test"
    "Show Arjun Mehta's appointments and get his lab results"
    "Book Sunita Verma for 2026-12-28 at 14:00 and order Eye Pressure test"

  Watch the right panel — blue cards = One Eye server, green = City Care Lab.

================================================================================
TEST RESULTS SUMMARY (manual — 2026-12-26)
================================================================================

  ✅ All tests passed — 44/44

  Auth & Navigation                                         5/5
  ─────────────────────────────────────────────────────────
  ✅  Staff login → Staff Dashboard
  ✅  Doctor login → Doctor Dashboard
  ✅  Patient login → Patient Dashboard
  ✅  Logout works for all roles
  ✅  Wrong password shows error

  Staff — MCP Agent                                         11/11
  ─────────────────────────────────────────────────────────
  ✅  One Eye server (blue) visible in tool trace panel
  ✅  City Care Lab server (green) visible in tool trace panel
  ✅  Book appointment via MCP → confirmation reply
  ✅  Show patient appointments → blue tool card
  ✅  List lab tests → green tool card
  ✅  Order lab test → green tool card + pending in patient dashboard
  ✅  Get lab results → green tool card
  ✅  Multi-server: book + order lab in one message → blue + green cards
  ✅  Chat persists after navigating away and back
  ✅  Suggestion chips visible above input
  ✅  Right panel auto-scrolls to latest tool call

  Staff — Dashboard & Lab Results                           3/3
  ─────────────────────────────────────────────────────────
  ✅  Recent appointments shown with doctor name, date, status
  ✅  Visit summary shown inside appointment card
  ✅  Lab Results page — results display with line gaps between entries

  Doctor Dashboard                                          5/5
  ─────────────────────────────────────────────────────────
  ✅  Appointments listed with status colours
  ✅  Mark Complete works
  ✅  View Medical Record shows patient notes
  ✅  Write Summary → saves to clinic DB + syncs to City Care Lab
  ✅  Date filter works

  Patient Dashboard                                         5/5
  ─────────────────────────────────────────────────────────
  ✅  Medical record shown at top
  ✅  Lab results auto-fetched from City Care Lab with line gaps between entries
  ✅  Doctor visit summary appears in patient lab results
  ✅  Appointments listed with status colours
  ✅  Cancel appointment works

  Cross-Role & Data Flow                                    5/5
  ─────────────────────────────────────────────────────────
  ✅  Staff books → doctor sees appointment
  ✅  Doctor writes summary → staff sees it in dashboard
  ✅  Doctor writes summary → patient sees it in lab results
  ✅  City Care Lab data persists across subprocess calls (JSON file)
  ✅  Backend restart → City Care Lab data still intact

  Edge Cases                                                5/5
  ─────────────────────────────────────────────────────────
  ✅  Book same slot twice → agent reports slot unavailable
  ✅  Cancel already-cancelled appointment → agent gives clear error
  ✅  Ask agent outside its tools → responds gracefully, no tool calls
  ✅  Long visit summary → wraps properly in all dashboards
  ✅  Concurrent sessions (two windows) → histories isolated, no bleed-over

  MCP Tool Trace Panel                                      5/5
  ─────────────────────────────────────────────────────────
  ✅  Blue cards for One Eye Clinic tools
  ✅  Green cards for City Care Lab tools
  ✅  Tool name + args visible
  ✅  Result preview shown after tool completes
  ✅  Both server dots in status bar

================================================================================
PORTS
================================================================================

  Backend API    http://localhost:8001
  Frontend       http://localhost:3001

================================================================================
TECH STACK
================================================================================

  Backend    FastAPI, SQLAlchemy, SQLite, Python 3.12+
  Frontend   React (TypeScript), Vite
  Auth       JWT (python-jose), Passlib
  MCP        mcp Python SDK (Anthropic) — server + client
  Adapters   langchain-mcp-adapters (MultiServerMCPClient)
  Agent      LangGraph ReAct agent
  LLM        Google Gemini (gemini-2.0-flash) via langchain-google-genai

================================================================================
KEY DIFFERENCES FROM V5
================================================================================

  v5                                   v6
  ─────────────────────────────────    ────────────────────────────────────
  LangGraph classify_intent agent      LangGraph ReAct agent
  Direct DB queries in agent           MCP tools query DB (server/client)
  Single booking domain                Two domains: clinic + lab partner
  RAG (ChromaDB) for patient info      MCP tool get_patient_info
  ingest.py required                   No ingest.py needed
  Booking Assistant page               MCP Agent page + Lab Results page
  No live tool trace UI                Live MCP tool trace panel

================================================================================
WHAT V6 EXCLUDES (AND WHY)
================================================================================

  Feature               Present in    v6    Reason excluded
  ────────────────────  ──────────    ───   ──────────────────────────────────
  RAG (ChromaDB)        v3, v4, v5    ❌    get_patient_info MCP tool queries
                                            SQLite directly — more precise than
                                            semantic vector search for structured
                                            clinic data. No ingest.py needed.

  LangGraph             v4, v5        ❌    Replaced by LangGraph ReAct agent.
  classify_intent                           ReAct reasons freely over all 10 MCP
  booking agent                             tools — no explicit intent classifier
                                            needed.

  Patient Assistant     v4, v5        ❌    RAG-powered chat for policy/medical
  (RAG chat)                                questions not carried forward. MCP
                                            get_patient_info covers patient data.

  Opik tracing          v5            ❌    LLMOps layer is v5-specific. Can be
  + eval suite                              added to v6 by wrapping the ReAct
                                            agent with trace_service.

  Note: Each version is standalone in its own folder.
  v3, v4, v5 still run independently — v6 is a new architectural direction,
  not a replacement. All prior versions remain fully functional.

  To add RAG back to v6, a search_knowledge MCP tool could wrap ChromaDB
  and expose it as a skill — making retrieval-augmented generation itself
  callable via the MCP protocol.
