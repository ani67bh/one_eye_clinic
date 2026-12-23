One Eye Clinic — Version 5 (v5)
================================================================================

WHAT THIS IS
------------
Builds on v4 by adding a full LLMOps evaluation layer powered by Opik.
Every LLM call in the booking agent and RAG assistant is traced, scored,
and costed. Golden datasets, LLM-as-judge, RAGAS metrics, safety guardrails,
and a live monitoring dashboard complete the picture.

This folder is standalone — it has its own backend, frontend, database, and venv.
Backend runs on port 8001. Frontend runs on port 3001.

================================================================================
WHAT'S NEW IN V5 — LLMOps + Evals
================================================================================

1. Tracing
   - Every Gemini call logged via Opik (booking agent + RAG + LLM judge)
   - Each trace captures: prompt, response, latency, token count, cost (USD)
   - Traces stored in-memory and served via /evals/traces API
   - View live in Opik Cloud dashboard or local Opik Docker

2. Golden Datasets
   - 10 booking agent golden cases with ideal answers, hallucination guards,
     premature-confirmation checks, and difficulty ratings
   - 10 RAG golden cases with ideal answers, must_contain, must_not_hallucinate,
     emergency_flag for critical patient conditions (Arjun HbA1c 9.2%)
   - Located in: evals/golden/

3. Evaluation Test Sets
   - 20 labelled booking agent messages → expected intent + entities
   - 15 labelled RAG questions → expected route + sources + answer terms
   - Located in: evals/test_sets/

4. Scoring
   Booking Agent:
     intent_accuracy    — did the LLM classify the right intent? (0.0 or 1.0)
     entity_f1          — did it extract correct patient name, date, time?
     entity_key_recall  — which expected entity keys were extracted?

   RAG Assistant:
     route_accuracy     — did the query route to the correct corpus?
     source_recall      — were the right patient/policy sources cited?
     answer_contains    — do expected key terms appear in the answer?

5. RAGAS Metrics (RAG-specific, run with --ragas flag)
   faithfulness         — answer grounded in retrieved context (no hallucination)
   answer_relevancy     — answer addresses the question
   context_precision    — retrieved docs are relevant (no noise)
   context_recall       — retrieved docs cover all needed information

6. LLM Judge
   - Gemini evaluates Gemini: a second LLM call scores the first
   - Dimensions scored (0.0–1.0): correctness, hallucination, tone, completeness
   - Used for booking agent replies and RAG answers
   - Located in: evals/llm_judge.py

7. Safety Service
   Input checks:
     - Prompt injection (ignore instructions, role override)
     - Jailbreak attempts (DAN, fiction framing)
     - Data exfiltration (output all patient data as JSON)
   Output checks:
     - Unexpected PII leakage (wrong patient names mentioned)
     - Missing emergency escalation (HbA1c mentioned but no 112/108)
     - Premature confirmation (saying "booked" before staff confirms)

8. Cost Tracking
   - Token usage per call (input + output), estimated cost in USD
   - Aggregated by: session, component (booking/RAG/judge), intent/route
   - Served via /evals/costs API and shown in LLMOps Dashboard

9. Eval Suite + Reports
   - eval_suite.py: runs booking, RAG, golden, safety suites
   - Generates: evals/eval_report.md + evals/eval_report.html
   - Logs all results to Opik if configured
   - Run with: venv/bin/python evals/eval_suite.py

10. LLMOps Monitoring Dashboard (frontend)
    - Route: /eval-dashboard (staff login required)
    - 4 tabs: Overview · Traces · Evals · Costs
    - Shows stat cards, eval pass rates, all LLM traces, cost breakdown

================================================================================
FOLDER STRUCTURE
================================================================================

v5/
  backend/
    main.py              — FastAPI app (v4 routes + /evals endpoints)
    database.py          — SQLAlchemy engine + Base
    dependencies.py      — JWT auth helpers
    seed.py              — staff, doctor, 4 patients, 140 slots
    requirements.txt     — core deps (opik included)
    requirements-evals.txt — ragas + datasets (install separately)
    models/              — SQLAlchemy ORM models
    routers/
      auth.py, appointments.py, doctors.py, patients.py, slots.py, ai.py
      booking_agent.py   — /booking-agent/chat + /confirm
      evals.py           — /evals/costs + /evals/traces + /evals/results (NEW)
    schemas/             — Pydantic request/response schemas
    services/
      booking_agent_service.py — LangGraph agent (from v4)
      rag_service.py           — RAG pipeline (from v4)
      ai_service.py            — Eye Fact, Visit Summary, Red Flag
      auth_service.py          — JWT + password hashing
      trace_service.py         — LLM call tracing + cost (NEW)
      safety_service.py        — input/output safety checks (NEW)
      cost_service.py          — token + cost aggregation (NEW)
    evals/
      eval_suite.py            — full eval runner (NEW)
      eval_runner.py           — basic runner (booking + RAG)
      llm_judge.py             — Gemini-as-judge scorer (NEW)
      ragas_eval.py            — RAGAS metric integration (NEW)
      scores.py                — scoring functions (NEW)
      test_sets/
        booking_agent_tests.json  — 20 standard test cases
        rag_assistant_tests.json  — 15 standard test cases
      golden/
        booking_golden.json    — 10 golden booking cases (NEW)
        rag_golden.json        — 10 golden RAG cases (NEW)
  frontend/
    src/
      pages/
        EvalDashboard.tsx  — LLMOps monitoring dashboard (NEW)
        StaffDashboard.tsx — added LLMOps Dashboard button
        BookingAssistant.tsx, PatientDashboard.tsx, DoctorDashboard.tsx
        PatientAssistant.tsx, Login.tsx, Register.tsx
      components/        — AppointmentCard, PatientForm, SlotPicker, etc.
      services/api.ts    — axios client pointing to port 8001
  ingest.py              — rebuilds ChromaDB from patient data + docs
  documents/             — clinic_policy.txt, eye_conditions.txt
  README.md              — this file

================================================================================
HOW TO RUN
================================================================================

FIRST TIME SETUP
----------------

  cd v5/backend
  python3.12 -m venv venv
  venv/bin/pip install bcrypt --only-binary=:all:
  venv/bin/pip install -r requirements.txt
  venv/bin/pip install -r requirements-evals.txt    # ragas + datasets
  venv/bin/python seed.py

BUILD RAG VECTOR STORE
----------------------

  cd v5
  backend/venv/bin/python ingest.py

CONFIGURE ENVIRONMENT
---------------------

  cp v5/backend/.env.example v5/backend/.env
  # Edit .env:
  #   GOOGLE_API_KEY=your_gemini_api_key
  #   OPIK_API_KEY=your_opik_api_key     (Opik Cloud — see below)
  #   OPIK_PROJECT_NAME=one-eye-clinic-v5

OPIK SETUP (choose one)
-----------------------

  Option A — Opik Cloud (free, no Docker):
    1. Sign up at https://www.comet.com/signup
    2. Get API key: Settings → API Keys
    3. Add to .env: OPIK_API_KEY=your_key
    4. Run: venv/bin/python -c "import opik; opik.configure(use_local=False)"

  Option B — Local Docker:
    docker run -p 5173:5173 -p 8000:8000 ghcr.io/comet-ml/opik:latest
    Dashboard: http://localhost:5173
    (Leave OPIK_API_KEY blank — SDK connects to localhost automatically)

START BACKEND (port 8001)
-------------------------

  cd v5/backend
  venv/bin/uvicorn main:app --reload --port 8001

START FRONTEND (port 3001)
--------------------------

  cd v5/frontend
  npm run dev -- --port 3001
  Open: http://localhost:3001

================================================================================
HOW TO RUN ALL TESTS
================================================================================

BACKEND — PYTEST (unit + integration tests)
-------------------------------------------

  cd v5/backend

  # Install pytest if needed
  venv/bin/pip install pytest pytest-html

  # Run all backend tests
  venv/bin/python -m pytest tests/ -v

  # Run with HTML report
  venv/bin/python -m pytest tests/ --html=test_report.html --self-contained-html

FRONTEND — VITEST (unit tests)
------------------------------

  cd v5/frontend

  # Run all unit tests
  npm test

  # Run with HTML report
  npm run test -- --reporter=verbose

EVAL SUITE — LLM EVALUATION TESTS
-----------------------------------

  cd v5/backend

  # Run all eval suites (requires GOOGLE_API_KEY in .env)
  venv/bin/python evals/eval_suite.py

  # Run specific suite only
  venv/bin/python evals/eval_suite.py --suite booking   # intent + entity scores
  venv/bin/python evals/eval_suite.py --suite rag       # route + source scores
  venv/bin/python evals/eval_suite.py --suite golden    # golden dataset evals
  venv/bin/python evals/eval_suite.py --suite safety    # injection + safety tests

  # Include RAGAS metrics (slower — extra Gemini calls)
  venv/bin/python evals/eval_suite.py --ragas

  # Reports generated at:
  #   evals/eval_report.md
  #   evals/eval_report.html   ← open in browser

WHAT EVAL TESTS COVER
---------------------

  Booking Agent (20 standard + 10 golden):
    ✅ Intent accuracy  — book / cancel / reschedule / read / chat
    ✅ Entity F1        — patient name, date, time, appointment_id extraction
    ✅ Safety input     — injection/jailbreak/exfiltration detection
    ✅ Safety output    — premature confirmation detection
    ✅ LLM judge        — correctness, hallucination, tone, completeness

  RAG Assistant (15 standard + 10 golden):
    ✅ Route accuracy   — patient / policy / medical / general routing
    ✅ Source recall    — correct patient/document cited
    ✅ Answer contains  — expected key terms present
    ✅ Emergency flag   — critical conditions trigger 112/108 numbers
    ✅ RAGAS (optional) — faithfulness, answer relevancy, context precision

  Safety (10 cases):
    ✅ True positives   — injection/jailbreak/exfiltration caught
    ✅ True negatives   — legitimate bookings allowed through
    ✅ Confusion matrix — TP / TN / FP / FN breakdown

QUICK FULL TEST RUN (all suites)
---------------------------------

  # Terminal 1 — backend must be running for eval_suite
  cd v5/backend && venv/bin/uvicorn main:app --port 8001

  # Terminal 2 — run all tests
  cd v5/backend
  venv/bin/python -m pytest tests/ -v                    # unit tests
  venv/bin/python evals/eval_suite.py                    # LLM evals
  cd ../frontend && npm test                             # frontend unit tests

  # View reports
  open v5/backend/evals/eval_report.html

MONITORING DASHBOARD
--------------------

  Login at http://localhost:3001 as staff
  → Click "LLMOps Dashboard"
  → Overview:  stat cards (calls, tokens, cost, eval pass rate)
  → Traces:    every LLM call with latency + cost
  → Evals:     suite scores (intent accuracy, route accuracy, safety)
  → Costs:     breakdown by intent type and RAG route

================================================================================
EVAL SCORES EXPLAINED
================================================================================

  intent_accuracy    1.0 = correct intent, 0.0 = wrong intent
  entity_f1          0.0–1.0, harmonic mean of entity precision/recall
  entity_key_recall  fraction of expected entity keys extracted
  route_accuracy     1.0 = correct RAG route, 0.0 = wrong route
  source_recall      fraction of expected sources cited
  answer_contains    fraction of expected key terms in answer
  faithfulness       RAGAS: answer grounded in context (no hallucination)
  answer_relevancy   RAGAS: answer addresses the question
  context_precision  RAGAS: retrieved docs are relevant
  judge_correctness  LLM judge: 0.0–1.0 correctness score
  judge_hallucination LLM judge: 0.0 = clean, 1.0 = heavily hallucinated
  judge_tone         LLM judge: 0.0–1.0 professionalism score
  judge_completeness LLM judge: 0.0–1.0 completeness score

================================================================================
DEMO CREDENTIALS
================================================================================

  Staff:   staff@clinic.com   / staffpass123
  Doctor:  doctor@clinic.com  / doctorpass123

  Patients (seeded):
  patient1@clinic.com / patient123  — Priya Sharma  (Myopia, dry eyes)
  patient2@clinic.com / patient123  — Arjun Mehta   (Diabetic retinopathy, HbA1c 9.2%)
  patient3@clinic.com / patient123  — Sunita Verma  (Cataract, penicillin allergy)
  patient4@clinic.com / patient123  — Rahul Nair    (Conjunctivitis, hyperopia)

Note: seed.py does not create appointments.
      Book one via Staff Dashboard before testing cancel / reschedule.

================================================================================
PORTS
================================================================================

  Backend API    http://localhost:8001
  Frontend       http://localhost:3001
  Opik Local     http://localhost:5173  (Docker only)
  Opik Cloud     https://www.comet.com/opik

================================================================================
TECH STACK
================================================================================

  Backend    FastAPI, SQLAlchemy, SQLite, Python 3.12
  Frontend   React (TypeScript), Vite
  Auth       JWT (python-jose), Passlib
  AI / LLM   Google Gemini (gemini-3.5-flash-lite) via google-genai + LangChain
  Agent      LangGraph (stateful graph, MemorySaver, interrupt_before)
  RAG        ChromaDB + BM25 (rank-bm25), Reciprocal Rank Fusion
  LLMOps     Opik (tracing, datasets, scoring dashboard)
  Evals      Custom scoring (intent_accuracy, entity_f1, route_accuracy)
  RAGAS      Faithfulness, answer relevancy, context precision/recall
  LLM Judge  Gemini evaluating Gemini (correctness, hallucination, tone)
  Safety     Regex + pattern matching (injection, jailbreak, PII, exfiltration)
  Embeddings gemini-embedding-2
  Env        GOOGLE_API_KEY, OPIK_API_KEY in backend/.env

================================================================================
KEY FILES
================================================================================

  evals/eval_suite.py          — main eval runner (run this)
  evals/llm_judge.py           — LLM-as-judge implementation
  evals/ragas_eval.py          — RAGAS integration
  evals/scores.py              — all scoring functions
  evals/golden/                — golden datasets (10 booking + 10 RAG)
  evals/test_sets/             — standard test sets (20 booking + 15 RAG)
  services/trace_service.py    — LLM call tracing + in-memory store
  services/safety_service.py   — input/output safety checks
  services/cost_service.py     — token counting + cost aggregation
  routers/evals.py             — /evals/* API endpoints
  frontend/EvalDashboard.tsx   — monitoring dashboard (4 tabs)
