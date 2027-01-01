One Eye Clinic — Version 7 (v7)
================================================================================

[![v7 Backend Tests](https://github.com/ani67bh/one_eye_clinic/actions/workflows/v7-backend-tests.yml/badge.svg)](https://github.com/ani67bh/one_eye_clinic/actions/workflows/v7-backend-tests.yml)
[![v7 Frontend Tests](https://github.com/ani67bh/one_eye_clinic/actions/workflows/v7-frontend-tests.yml/badge.svg)](https://github.com/ani67bh/one_eye_clinic/actions/workflows/v7-frontend-tests.yml)

================================================================================

WHAT THIS IS
------------
Builds on v6 (MCP architecture) by replacing SQLite with PostgreSQL, enabling
the backend to run as multiple replicas in Kubernetes. All state lives in a
single shared Postgres pod; backend containers are completely stateless and
scale horizontally to any number of replicas.

This folder is standalone — its own backend, frontend, k8s manifests, and CI.
Backend runs on port 8001. Frontend runs on port 3001.

================================================================================
WHAT'S NEW IN V7 — PostgreSQL + Multi-Replica
================================================================================

THE PROBLEM (v6)
----------------
SQLite is a file on disk inside each container. With replicas: 1 everything
works, but scaling causes data to split across pods:

  Pod 1 → /app/clinic.db  (its own file)
  Pod 2 → /app/clinic.db  (different file — no shared state)
  Pod 3 → /app/clinic.db  (yet another file)

Data written to Pod 1 is invisible to Pod 2. Every pod is its own database.

THE FIX (v7)
------------
  Pod 1 ──┐
  Pod 2 ──┼──► postgres-svc:5432 ──► PostgreSQL pod ──► PersistentVolumeClaim
  Pod 3 ──┘

All backend pods share one central database. The PVC ensures data survives
pod restarts. Backend replicas can be scaled freely.

CHANGES FROM V6
---------------
  File                          Change
  ────────────────────────────  ──────────────────────────────────────────────
  backend/database.py           Default DATABASE_URL → PostgreSQL (postgres-svc)
                                connect_args applied conditionally (SQLite only)
  backend/requirements.txt      Added psycopg2-binary>=2.9.0 (Postgres driver)
  backend/main.py               Version string updated to v7
  backend/Dockerfile            DATABASE_URL ENV default → postgres-svc
  k8s/ (6 new manifests)        See below
  backend/tests/conftest.py     Unchanged — tests still use in-memory SQLite

Everything else (MCP servers, LangGraph ReAct agent, frontend, API) is
identical to v6.

================================================================================
KUBERNETES MANIFESTS (v7/k8s/)
================================================================================

  File                       Kind                   Purpose
  ─────────────────────────  ─────────────────────  ──────────────────────────
  postgres-pvc.yaml          PersistentVolumeClaim  1 Gi durable storage
  postgres-deployment.yaml   Deployment             Postgres 16-alpine, 1 replica
  postgres-service.yaml      Service (ClusterIP)    postgres-svc:5432 (internal)
  deployment.yaml            Deployment             Backend — replicas: 2
  service.yaml               Service (NodePort)     localhost:30001 (load-balanced)
  frontend-deployment.yaml   Deployment             nginx React SPA
  frontend-service.yaml      Service (NodePort)     localhost:30002

Architecture:

  Browser (Mac)
    │
    ├── http://localhost:30002 ──► NodePort ──► nginx pod (frontend)
    │                                           serves compiled React SPA
    │
    └── http://localhost:30001 ──► NodePort ──► Pod 1 (backend) ──┐
                                    (load-balanced)                ├──► postgres-svc:5432
                                               ──► Pod 2 (backend) ──┘        │
                                                                               ▼
                                                                     PostgreSQL pod
                                                                           │
                                                                     PersistentVolumeClaim
                                                                     (1 Gi — survives restarts)

================================================================================
HOW TO RUN (Kubernetes)
================================================================================

STEP 1 — Build Docker images
  docker build -t one-eye-clinic-backend:v7 v7/backend
  docker build \
    --build-arg VITE_API_BASE_URL=http://localhost:30001 \
    -t one-eye-clinic-frontend:v7 v7/frontend

STEP 2 — Create Kubernetes Secret
  kubectl create secret generic one-eye-backend-secrets \
    --from-literal=JWT_SECRET_KEY=your-secret-key \
    --from-literal=GOOGLE_API_KEY=your-google-api-key \
    --from-literal=POSTGRES_PASSWORD=postgres

STEP 3 — Apply all manifests
  kubectl apply -f v7/k8s/

STEP 4 — Wait for all pods to be Ready
  kubectl get pods -w
  # Expected: postgres/1, one-eye-backend/2, one-eye-frontend/1

STEP 5 — Seed the database (run once)
  kubectl exec -it deploy/one-eye-backend -- python seed.py

STEP 6 — Open the app
  Frontend:   http://localhost:30002
  API docs:   http://localhost:30001/docs

================================================================================
HOW TO RUN (local dev — without Kubernetes)
================================================================================

FIRST TIME SETUP
  cd v7/backend
  python3 -m venv venv
  venv/bin/pip install bcrypt --only-binary=:all:
  venv/bin/pip install -r requirements.txt

  # Set environment (copy from v6 — same variables)
  cp v6/backend/.env v7/backend/.env
  # GOOGLE_API_KEY must be set

START BACKEND (port 8001)
  cd v7/backend
  DATABASE_URL=sqlite:///./clinic.db \
    venv/bin/uvicorn main:app --host 0.0.0.0 --port 8001

  Note: For local dev without Kubernetes, pass DATABASE_URL=sqlite:///./clinic.db
  to fall back to SQLite. The database.py code handles both engines.

  First run: venv/bin/python seed.py   (creates staff, doctor, 4 patients, slots)

START FRONTEND (port 3001)
  cd v7/frontend
  npm install        # first time only
  npm run dev -- --port 3001
  Open: http://localhost:3001

================================================================================
SCALING
================================================================================

  # Scale up — no other changes needed
  kubectl scale deployment one-eye-backend --replicas=5

  # Scale back down
  kubectl scale deployment one-eye-backend --replicas=2

  # Verify both pods share the same data
  kubectl exec deploy/one-eye-backend -- python -c \
    "from database import SessionLocal; from models.appointment import Appointment; \
     db=SessionLocal(); print(db.query(Appointment).count(), 'appointments')"

The only bottleneck at high scale is the single Postgres pod. For production HA,
replace it with a managed database (AWS RDS, GCP Cloud SQL, Azure PostgreSQL)
and remove the in-cluster Postgres deployment entirely.

================================================================================
CI / CD (GitHub Actions)
================================================================================

  Workflow                   Trigger            Jobs
  ─────────────────────────  ─────────────────  ──────────────────────────────
  v7-backend-tests.yml       v7/backend/**      pytest (DATABASE_URL=sqlite)
  v7-frontend-tests.yml      v7/frontend/**     Vitest + Playwright (real Postgres)

Backend tests use DATABASE_URL=sqlite for speed — unit tests don't need Postgres.
The E2E job spins up a real postgres:16-alpine service container in GitHub Actions,
seeding it with seed.py and running the full Playwright suite against it.

Note on DATABASE_URL in CI:
  main.py calls Base.metadata.create_all() at import time. Without DATABASE_URL
  set to SQLite in the pytest step, the engine tries to reach postgres-svc (a
  Kubernetes DNS name that doesn't exist in GitHub Actions) and the whole test
  run crashes before a single test executes.

================================================================================
DEMO CREDENTIALS
================================================================================

  Staff:     staff@clinic.com    / staffpass123
  Doctor:    doctor@clinic.com   / doctorpass123
  Patient 1: patient1@clinic.com / patient123  — Priya Sharma
  Patient 2: patient2@clinic.com / patient123  — Arjun Mehta
  Patient 3: patient3@clinic.com / patient123  — Sunita Verma
  Patient 4: patient4@clinic.com / patient123  — Rahul Nair

================================================================================
TEST THE MCP AGENT
================================================================================

  Login as staff → click "MCP Agent"

  Single-server (One Eye Clinic):
    "Book Priya Sharma for tomorrow at 10am"
    "Show Rahul Nair's appointments"
    "Cancel Sunita Verma's appointment"

  Single-server (City Care Lab):
    "What lab tests are available?"
    "Order an HbA1c test for Arjun Mehta for tomorrow"
    "Get lab results for Priya Sharma"

  Multi-server (both MCP servers in one message):
    "Book Priya Sharma for tomorrow at 10am and order an HbA1c test"
    "Show Arjun Mehta's appointments and get his lab results"

  Watch the right panel — blue = One Eye server, green = City Care Lab.

================================================================================
TEST RESULTS (2027-01-01 — Kubernetes + local pytest)
================================================================================

  ✅ 133 tests · 0 failures (CI + Kubernetes)

  Suite                     Tool                         Tests   Result
  ────────────────────────  ───────────────────────────  ──────  ──────
  Backend                   pytest (GitHub Actions CI)   90      ✅ 90/90
  Frontend Unit             Vitest (GitHub Actions CI)   21      ✅ 21/21
  End-to-End (Chromium)     Playwright (GitHub Actions)  22      ✅ 22/22
  ────────────────────────  ───────────────────────────  ──────  ──────
  Total                                                  133     ✅ 133/133

  Kubernetes validation:
    API load balancing (6 requests to NodePort 30001)    ✅ All HTTP 200
    Multi-replica data consistency (Pod 1 vs Pod 2)      ✅ Both pods report 6 users

  Kubernetes pod state at test time:
    one-eye-backend × 2    Running  (replicas: 2, shared Postgres)
    one-eye-frontend × 1   Running
    postgres × 1           Running  (PVC-backed, data survives restarts)

================================================================================
PORTS
================================================================================

  Local dev    Backend: http://localhost:8001   Frontend: http://localhost:3001
  Kubernetes   Backend: http://localhost:30001  Frontend: http://localhost:30002

================================================================================
TECH STACK
================================================================================

  Backend      FastAPI, SQLAlchemy, Python 3.11
  Database     PostgreSQL 16-alpine (Kubernetes) / SQLite (local dev + CI tests)
  Driver       psycopg2-binary
  Frontend     React (TypeScript), Vite, nginx
  Auth         JWT (python-jose), Passlib
  MCP          mcp Python SDK (Anthropic) — server + client
  Adapters     langchain-mcp-adapters (MultiServerMCPClient)
  Agent        LangGraph ReAct agent
  LLM          Google Gemini (gemini-2.0-flash) via langchain-google-genai
  Container    Docker (multi-stage for frontend, non-root for backend)
  Orchestration Kubernetes — Deployments, Services, PVC (Docker Desktop)
  CI/CD        GitHub Actions (pytest + Vitest + Playwright with real Postgres)

================================================================================
KEY DIFFERENCES FROM V6
================================================================================

  v6                               v7
  ──────────────────────────────   ──────────────────────────────────────────
  SQLite (file per pod)            PostgreSQL (shared central database)
  replicas: 1 (scaling breaks)     replicas: 2 (scales to any number)
  No PVC (data lost on restart)    PersistentVolumeClaim (data survives)
  k8s/ at repo root                v7/k8s/ (self-contained)
  CI E2E uses inline SQLite seed   CI E2E uses real Postgres service container
  DATABASE_URL hardcoded SQLite    DATABASE_URL env var (SQLite or Postgres)
