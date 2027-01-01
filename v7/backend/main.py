from dotenv import load_dotenv
load_dotenv()

# v7 — PostgreSQL + multi-replica Kubernetes deployment

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import Base, engine
from routers import auth, appointments, doctors, patients, slots, agent

Base.metadata.create_all(bind=engine)

app = FastAPI(title="One Eye Clinic v7 — PostgreSQL + Multi-Replica", version="7.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,         prefix="/auth",         tags=["auth"])
app.include_router(appointments.router, prefix="/appointments",  tags=["appointments"])
app.include_router(doctors.router,      prefix="/doctors",       tags=["doctors"])
app.include_router(patients.router,     prefix="/patients",      tags=["patients"])
app.include_router(slots.router,        prefix="/doctors",       tags=["slots"])
app.include_router(agent.router,        prefix="/agent",         tags=["agent"])


@app.get("/")
def root():
    return {"version": "v7", "description": "One Eye Clinic — PostgreSQL + Multi-Replica"}
