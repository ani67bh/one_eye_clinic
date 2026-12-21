One Eye Clinic — Version 2

Phase 2 builds on the core clinic management system (v1) with AI-powered features
using LangChain and the Google Gemini API (gemini-3.8-flash / gemini-3.5-flash-lite).

================================================================================
NEW FEATURES IN V2
================================================================================

1. Eye Fact Banner
   - Shown on Patient and Doctor dashboards.
   - Displays a local fallback fact instantly on page load (no delay).
   - Silently fetches a fresh AI-generated fact in the background and swaps it in.
   - "New fact" button lets users request another fact on demand.

2. Visit Summary
   - Doctor can generate an AI-written clinical summary per appointment via Gemini.
   - Doctor can also manually write or edit the summary in a textarea at any time
     (not limited to AI generation — "Write Summary" button always visible).
   - Summary is saved to the database (ai_summary field on Appointment).
   - On save, the summary is automatically appended to the patient's Medical Notes
     with a date stamp and doctor name, building a running visit history.
   - Patient: can view the saved summary (read-only) from their appointments list.
   - Staff: can view the saved summary (read-only) from the appointments list.

3. Red Flag Check
   - Available to Doctors and Staff.
   - Analyses the patient's Medical Notes for concerning symptoms or conditions.
   - Returns a list of flagged issues with severity: low / medium / high.
   - Shows "No red flags detected" if notes are clean.
   - Doctor: button in the Patient Record tab (always visible, greyed out until a
     patient is selected). Result appears above the patient form.
   - Staff: button in the patient detail view under the Patients tab.
   - Uses gemini-3.5-flash-lite via direct Google GenAI SDK for fast response (~2s).

================================================================================
TECH ADDITIONS
================================================================================

Backend:
  - langchain-google-genai>=2.0.0  (LangChain wrapper for Gemini)
  - google-genai 3.9.0             (direct SDK used for red flag check)
  - backend/services/ai_service.py — all AI logic (eye fact, visit summary, red flags)
  - backend/schemas/ai.py          — Pydantic request/response models for AI endpoints
  - backend/routers/ai.py          — /ai prefix routes:
      GET  /ai/eye-fact
      POST /ai/visit-summary   (doctor only — generates + saves)
      PUT  /ai/visit-summary   (doctor only — saves manual edit)
      POST /ai/red-flag-check  (doctor + staff)
  - backend/models/appointment.py  — added ai_summary (Text, nullable) column
  - backend/routers/appointments.py — ai_summary included in serialized response
  - backend/main.py                — registers AI router + inline SQLite migration
                                     for ai_summary column + loads .env via dotenv

Frontend:
  - frontend/src/components/EyeFactBanner.tsx  — new component
  - frontend/src/pages/PatientDashboard.tsx    — EyeFactBanner + View Summary
  - frontend/src/pages/DoctorDashboard.tsx     — EyeFactBanner + Generate/Write/Edit
                                                 Summary + Check Red Flags
                                                 + Patient Record tab always clickable;
                                                 search any patient by name directly
                                                 (no appointment required)
  - frontend/src/pages/StaffDashboard.tsx      — View Summary + Check Red Flags
                                                 + error handling for patient search

Environment:
  - Add GOOGLE_API_KEY to backend/.env (get free key from aistudio.google.com)

================================================================================
HOW TO RUN V2
================================================================================

Backend:
  cd v2/backend
  python3.12 -m venv venv          # only needed once
  venv/bin/pip install -r requirements.txt  # only needed once
  venv/bin/python seed.py          # only needed once (creates staff + doctor accounts)
  venv/bin/uvicorn main:app --reload --port 8000

Frontend:
  cd v2/frontend
  npm install                      # only needed once
  npm run dev

================================================================================
DEFAULT LOGIN CREDENTIALS
================================================================================

  Staff:   staff@clinic.com   / staffpass123
  Doctor:  doctor@clinic.com  / doctorpass123

  Patients self-register via the /register page.

  Seeded patient accounts (created via seed.py in rag_full):

  patient1@clinic.com / patient123  — Priya Sharma       (DOB: 1990-04-15)
    Notes: Myopia (−3.5 D), dry eyes, follow-up every 6 months.

  patient2@clinic.com / patient123  — Arjun Mehta        (DOB: 1975-11-02)
    Notes: Diabetic retinopathy (non-proliferative), HbA1c 9.2%, OCT scan.

  patient3@clinic.com / patient123  — Sunita Verma       (DOB: 1958-07-28)
    Notes: Cataract right eye (grade 2), penicillin allergy, surgery needed.

  patient4@clinic.com / patient123  — Rahul Nair         (DOB: 2005-03-10)
    Notes: Allergic conjunctivitis, hyperopia +2.0 D, astigmatism.

================================================================================
BUILD ON TOP OF (V1)
================================================================================

  - FastAPI + React (TypeScript) clinic management platform
  - Role-based auth: Patient, Doctor, Staff
  - Appointment booking, slot scheduling, patient records
  - JWT authentication, SQLite database (clinic.db)
