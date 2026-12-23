One Eye Clinic — Version 5 (v5)
================================================================================

WHAT THIS IS
------------
Builds on v4 by adding a full LLMOps evaluation layer powered by Opik.
Every LLM call in the booking agent and RAG assistant is now traced,
scored, and costed. Evaluation test sets measure intent accuracy, answer
quality, and hallucination rates. An LLM-as-judge scores outputs automatically.

This folder is standalone — it has its own backend, frontend, database, and venv.

================================================================================
WHAT'S NEW IN V5 — LLMOps + Evals
================================================================================

1. Tracing
   - Every Gemini call (booking agent + RAG) logged via Opik
   - Each trace captures: input prompt, output, latency, token count, cost
   - Traces linked to session_id for end-to-end conversation tracing

2. Evaluation Test Sets
   - Booking Agent: 20 labelled messages → expected intent + entities
   - RAG Assistant: 15 question-answer pairs with expected route + sources
   - Run as automated evals: actual vs expected, scored per dimension

3. Scores
   Booking Agent:
     - Intent accuracy    — did the LLM classify the right intent?
     - Entity F1          — did it extract the right patient name, date, time?
   RAG Assistant:
     - Faithfulness       — does the answer stay grounded in retrieved context?
     - Answer relevance   — does the answer address the question?
     - Context precision  — was the retrieved context relevant?

4. LLM Judge
   - A second Gemini call evaluates the first Gemini call's output
   - Scores: correctness, hallucination (0–1), tone appropriateness
   - Used for RAG answer quality and booking agent reply quality

5. Cost Tracking
   - Token usage logged per call (input tokens + output tokens)
   - Cost estimated using Gemini pricing
   - Aggregated by session, by intent, by route (patient/policy/medical)
   - Visible in Opik dashboard

6. Opik Integration
   - Open-source LLMOps platform by Comet ML
   - Local Opik server via Docker OR Opik Cloud (free tier)
   - Dashboard: traces, scores, cost breakdown, prompt versions

================================================================================
FOLDER STRUCTURE
================================================================================

v5/
  backend/
    main.py              — FastAPI app (all v4 routes + /evals endpoints)
    database.py          — SQLAlchemy setup
    dependencies.py      — JWT auth helpers
    seed.py              — creates staff, doctor, 4 patients + 140 slots
    requirements.txt     — includes opik, ragas
    models/              — SQLAlchemy models (same as v4)
    routers/             — v4 routers + evals router (NEW)
    schemas/             — Pydantic schemas
    services/
      booking_agent_service.py  — v4 agent + Opik tracing added (UPDATED)
      rag_service.py            — v4 RAG + Opik tracing added (UPDATED)
      eval_service.py           — eval runner, LLM judge, scoring (NEW)
      ai_service.py             — Eye Fact, Visit Summary, Red Flag
      auth_service.py
    evals/
      test_sets/
        booking_agent_tests.json  — 20 labelled booking agent test cases (NEW)
        rag_assistant_tests.json  — 15 labelled RAG test cases (NEW)
      eval_runner.py              — run evals against live LLM (NEW)
      llm_judge.py                — LLM-as-judge scorer (NEW)
      scores.py                   — scoring functions (intent accuracy, F1) (NEW)
  frontend/
    src/
      pages/
        EvalDashboard.tsx   — view eval results, scores, traces (NEW)
        BookingAssistant.tsx — same as v4
        ... (all v4 pages)
  documents/              — clinic_policy.txt, eye_conditions.txt
  ingest.py               — rebuilds ChromaDB (same as v4)
  README.md               — this file

================================================================================
NEW IN V5 — ARCHITECTURE
================================================================================

Tracing flow:

  Staff chat
     │
     ▼
  classify_intent_node
     │
     ├── Gemini call ──► opik.trace(
     │                     name="classify_intent",
     │                     input=prompt,
     │                     output=response,
     │                     metadata={ tokens, cost, session_id, intent }
     │                   )
     ▼
  prepare_write_node / execute_read_node
     │
     ▼
  Response + trace_id returned to frontend

Eval flow:

  eval_runner.py
     │
     ├── Load test_sets/booking_agent_tests.json
     ├── For each test case:
     │     → call classify_intent_node with test message
     │     → compare actual intent/entities vs expected
     │     → score: intent_accuracy, entity_f1
     │     → call llm_judge for reply quality
     │     → log all scores to Opik
     └── Print summary report

LLM Judge flow:

  actual_reply = "I'll arrange the cancellation."
     │
     ▼
  llm_judge.score(
    question = original user message,
    answer   = actual_reply,
    criteria = ["correctness", "hallucination", "tone"]
  )
     │
     ▼
  Gemini returns: { correctness: 0.9, hallucination: 0.0, tone: 1.0 }
     │
     ▼
  Logged to Opik as evaluation scores

================================================================================
HOW TO RUN
================================================================================

First time setup:
  cd v5/backend
  python3.12 -m venv venv
  venv/bin/pip install bcrypt --only-binary=:all:
  venv/bin/pip install -r requirements.txt
  venv/bin/python seed.py

Build RAG vector store:
  cd v5
  backend/venv/bin/python ingest.py

Start Opik (local — requires Docker):
  docker run -p 5173:5173 -p 8000:8000 ghcr.io/comet-ml/opik:latest
  Open: http://localhost:5173

  OR use Opik Cloud (free):
  Set OPIK_API_KEY in v5/backend/.env

Start backend (port 8001 to avoid clash with Opik):
  cd v5/backend
  venv/bin/uvicorn main:app --reload --port 8001

Start frontend (port 3001):
  cd v5/frontend
  npm install
  npm run dev -- --port 3001

Open: http://localhost:3001

Required env vars in v5/backend/.env:
  GOOGLE_API_KEY=...
  OPIK_API_KEY=...          (if using Opik Cloud)
  OPIK_PROJECT_NAME=one-eye-clinic-v5

Run evaluations:
  cd v5/backend
  venv/bin/python evals/eval_runner.py

================================================================================
KEY DEPENDENCIES (additions over v4)
================================================================================

  opik              — LLMOps platform (tracing, evals, dashboard)
  ragas             — RAG evaluation metrics (faithfulness, relevance)
  tiktoken          — Token counting for cost estimation

================================================================================
DEMO CREDENTIALS
================================================================================

  Staff:   staff@clinic.com   / staffpass123
  Doctor:  doctor@clinic.com  / doctorpass123

  Patient accounts:
  patient1@clinic.com / patient123  — Priya Sharma       (Myopia, dry eyes)
  patient2@clinic.com / patient123  — Arjun Mehta        (Diabetic retinopathy)
  patient3@clinic.com / patient123  — Sunita Verma       (Cataract)
  patient4@clinic.com / patient123  — Rahul Nair         (Conjunctivitis)

================================================================================
TECH STACK
================================================================================

  Backend    FastAPI, SQLAlchemy, SQLite, Python 3.12
  Frontend   React (TypeScript), Vite
  Auth       JWT (python-jose), Passlib
  AI / LLM   Google Gemini (gemini-3.5-flash-lite) via LangChain
  Agent      LangGraph (stateful graph, MemorySaver)
  RAG        ChromaDB + BM25, Reciprocal Rank Fusion
  Evals      Opik (tracing + scoring), Ragas (RAG metrics)
  LLM Judge  Gemini evaluating Gemini outputs
  Embeddings gemini-embedding-2
  Env        GOOGLE_API_KEY, OPIK_API_KEY in backend/.env
