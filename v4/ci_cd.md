# CI/CD Pipeline — One Eye Clinic v4

Reference document covering what is needed to set up a full CI/CD
pipeline for the v4 stack (FastAPI + React + LangGraph + Gemini).

> Currently not implemented — stored here for future reference.

---

## What is CI/CD?

**CI — Continuous Integration**
Automatically build and test every code change on push.

**CD — Continuous Delivery/Deployment**
Automatically deliver tested code to a hosting environment.

```
Without CI/CD:
  Dev writes code → manually runs tests → manually deploys → hope it works

With CI/CD:
  Dev pushes code → pipeline triggers:
    → install deps → run tests → build → deploy → monitor
```

---

## Pipeline Flow for v4

```
Push to GitHub (master)
        │
        ▼
  GitHub Actions
        │
        ├── Job 1: backend-tests   → pytest (192 tests)
        ├── Job 2: frontend-tests  → vitest (38 tests)
        └── Job 3: e2e-tests       → playwright (22 tests)
                   └── only runs if Job 1 + Job 2 pass
        │
        ▼ (all pass)
  Build Docker images
        │
        ├── Backend image  → push to container registry
        └── Frontend build → push to static host
        │
        ▼
  Deploy to Staging → smoke tests
        │
        ▼ (manual approval or auto)
  Deploy to Production
```

---

## Files That Need to Be Created

```
one_eye_clinic/
├── .github/
│   └── workflows/
│       └── ci.yml              ← CI pipeline (run on every push)
├── v4/
│   ├── backend/
│   │   └── Dockerfile          ← containerise FastAPI backend
│   ├── frontend/
│   │   └── Dockerfile          ← containerise React frontend
│   └── docker-compose.yml      ← run full stack locally with one command
```

---

## CI Workflow (GitHub Actions)

File: `.github/workflows/ci.yml`

```yaml
name: CI

on:
  push:
    branches: [master]
  pull_request:
    branches: [master]

jobs:

  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python 3.12
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        run: |
          cd v4/backend
          pip install -r requirements.txt
          pip install pytest pytest-json-report

      - name: Seed database
        run: |
          cd v4/backend
          python seed.py
        env:
          GOOGLE_API_KEY: ${{ secrets.GOOGLE_API_KEY }}

      - name: Run pytest
        run: |
          cd v4/backend
          pytest tests/ -v
        env:
          GOOGLE_API_KEY: ${{ secrets.GOOGLE_API_KEY }}

  frontend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Node.js
        uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: "npm"
          cache-dependency-path: v4/frontend/package-lock.json

      - name: Install dependencies
        run: |
          cd v4/frontend
          npm install

      - name: Run vitest
        run: |
          cd v4/frontend
          npm test

  e2e-tests:
    runs-on: ubuntu-latest
    needs: [backend-tests, frontend-tests]
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python + Node
        uses: actions/setup-python@v5
        with: { python-version: "3.12" }

      - uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: "npm"
          cache-dependency-path: v4/frontend/package-lock.json

      - name: Install backend deps + seed
        run: |
          cd v4/backend
          pip install -r requirements.txt
          python seed.py
        env:
          GOOGLE_API_KEY: ${{ secrets.GOOGLE_API_KEY }}

      - name: Install frontend deps + Playwright browser
        run: |
          cd v4/frontend
          npm install
          npx playwright install --with-deps chromium

      - name: Start backend (background)
        run: |
          cd v4/backend
          uvicorn main:app --port 8000 &
        env:
          GOOGLE_API_KEY: ${{ secrets.GOOGLE_API_KEY }}

      - name: Start frontend (background)
        run: |
          cd v4/frontend
          npm run dev &

      - name: Wait for both servers to be ready
        run: npx wait-on http://localhost:8000/docs http://localhost:3000 --timeout 30000

      - name: Run Playwright E2E tests
        run: |
          cd v4/frontend
          npx playwright test
```

---

## GitHub Secret Required

```
GitHub repo → Settings → Secrets and variables → Actions
→ New repository secret
   Name:  GOOGLE_API_KEY
   Value: <your Gemini API key>
```

Referenced in the workflow as: `${{ secrets.GOOGLE_API_KEY }}`

---

## Gaps to Fix Before CI Works

| Gap | Fix |
|---|---|
| E2E needs both servers running | Add `wait-on` + background start (shown above) |
| `GOOGLE_API_KEY` not in CI | Add GitHub secret |
| `venv` not needed in CI | Use `pip install` directly (CI has clean environment) |
| `seed.py` must run before backend tests | Add `python seed.py` step |
| Playwright browser not installed in CI | `npx playwright install --with-deps chromium` |
| SQLite path must be absolute in containers | Update `database.py` to use `Path(__file__)` base |

---

## CD — Deployment Options

### App Constraints

| Factor | Detail |
|---|---|
| Backend | FastAPI (Python) — needs Python runtime |
| Frontend | React (Vite) — static files |
| Database | SQLite (file-based) — needs persistent disk, not serverless |
| AI | Gemini API — just needs `GOOGLE_API_KEY` env var |
| Agent state | LangGraph in-memory — lost on restart (fine for demo) |
| Traffic | Low (clinic demo) — no auto-scaling needed |

---

### Option 1 — Railway + Vercel ⭐ Recommended

```
Frontend  →  Vercel   (free, global CDN, auto-deploys from GitHub)
Backend   →  Railway  (~$5/month, persistent disk, auto-deploys from GitHub)
Database  →  SQLite on Railway persistent disk
```

**How it works:**
- Both connect to GitHub repo
- Auto-deploy on every push to master — CD done with no extra config
- Railway needs a `Dockerfile` for the backend
- Vercel builds React automatically from source

**Cost:** ~$5/month (Railway) + $0 (Vercel free tier)

**Pros:** Minimal setup, persistent disk for SQLite, auto SSL
**Cons:** Small cost, Railway free tier spins down after inactivity

---

### Option 2 — Render

```
Backend   →  Render Web Service  (Python)
Frontend  →  Render Static Site  (React build)
```

**Cost:** Free tier available (spins down after inactivity, 30s cold start)
         Paid tier ~$7/month for always-on

**Pros:** Free tier, simple setup
**Cons:** Cold starts on free tier, persistent disk only on paid plan

---

### Option 3 — AWS EC2 (Virtual Machine)

```
GitHub Actions → SSH into EC2 → git pull → restart uvicorn + nginx
```

**Cost:** ~$10-15/month (t3.micro)

**Pros:** Full control, closest to real production, good for learning DevOps
**Cons:** You manage server, Python, Nginx, SSL certificates manually

**GitHub Actions deploy step:**
```yaml
- name: Deploy to EC2
  uses: appleboy/ssh-action@master
  with:
    host: ${{ secrets.EC2_HOST }}
    username: ubuntu
    key: ${{ secrets.EC2_SSH_KEY }}
    script: |
      cd /app/one_eye_clinic/v4/backend
      git pull origin master
      venv/bin/pip install -r requirements.txt
      sudo systemctl restart clinic-backend
```

---

### Option 4 — AWS ECS + Docker (Containers)

```
GitHub Actions → build Docker image → push to ECR → ECS deploys new container
```

**Cost:** ~$30-50/month

**Pros:** Fully containerised, scalable, production-grade
**Cons:** Complex setup (ECR, ECS, ALB, VPC), overkill for demo,
         SQLite needs EFS or migration to RDS

---

### Split Deployment Architecture (Recommended)

```
                    ┌─────────────────┐
                    │    GitHub       │
                    │   (master)      │
                    └────────┬────────┘
                             │ push
              ┌──────────────┼──────────────┐
              ▼                              ▼
     ┌─────────────────┐          ┌──────────────────┐
     │     Vercel      │          │    Railway       │
     │   (Frontend)    │          │   (Backend)      │
     │  React + Vite   │          │  FastAPI + SQLite │
     │  Free tier      │          │  ~$5/month       │
     │  Global CDN     │          │  Persistent disk  │
     └────────┬────────┘          └────────┬─────────┘
              │                            │
              │  API calls                 │
              └────────────────────────────┘
                   CORS: allow Vercel domain
```

---

## Changes Needed for Deployment

| Change | Why |
|---|---|
| Add `Dockerfile` for backend | Railway/Render/EC2 needs containerisation |
| `vite build` for frontend | Vercel serves the built static files |
| Update CORS in `main.py` | Allow Vercel URL (not just localhost) |
| Add `GOOGLE_API_KEY` to hosting env vars | Can't use `.env` file in cloud |
| Run `seed.py` on first deploy | Initial data needed |
| Use absolute SQLite path | Relative paths break in containers |

---

### Backend Dockerfile (when needed)

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python seed.py

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

### CORS update needed (main.py)

```python
# Current (localhost only):
origins = ["http://localhost:3000", "http://localhost:5173"]

# After deployment:
origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "https://one-eye-clinic.vercel.app",   ← add Vercel domain
]
```

---

## npm Package to Add

```bash
# For E2E CI — waits for servers before running Playwright
cd v4/frontend
npm install --save-dev wait-on
```

---

## Summary

| Component | Status | Next step |
|---|---|---|
| CI — pytest (192 tests) | Ready | Add `ci.yml` + GitHub secret |
| CI — vitest (38 tests) | Ready | Add `ci.yml` |
| CI — Playwright (22 tests) | Ready | Add `wait-on`, background server start |
| CD — deployment | On hold (cost) | Railway + Vercel recommended when ready |
| Dockerfile — backend | Not created | Needed for Railway/EC2 deploy |
| Dockerfile — frontend | Not created | Needed for containerised deploy |
| docker-compose.yml | Not created | Useful for local full-stack dev |
