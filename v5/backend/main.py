from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from pydantic import BaseModel
from database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE appointments ADD COLUMN ai_summary TEXT"))
            conn.commit()
        except Exception:
            pass
    yield


app = FastAPI(title="One Eye Clinic API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    return JSONResponse(status_code=500, content={"detail": "A database error occurred."})


from routers import auth, patients, doctors, slots, appointments  # noqa: E402
from routers import ai  # noqa: E402
from routers import booking_agent  # noqa: E402
from routers import evals  # noqa: E402
from dependencies import get_current_user  # noqa: E402
from models.user import User  # noqa: E402
from services.rag_service import ask as rag_ask  # noqa: E402

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(patients.router, prefix="/patients", tags=["patients"])
app.include_router(doctors.router, prefix="/doctors", tags=["doctors"])
app.include_router(slots.router, prefix="/doctors", tags=["slots"])
app.include_router(appointments.router, prefix="/appointments", tags=["appointments"])
app.include_router(ai.router, prefix="/ai", tags=["ai"])
app.include_router(booking_agent.router, prefix="/booking-agent", tags=["booking-agent"])
app.include_router(evals.router, prefix="/evals", tags=["evals"])


class RAGRequest(BaseModel):
    question: str


@app.post("/rag/ask", tags=["rag"])
def rag_endpoint(req: RAGRequest, current_user: User = Depends(get_current_user)):
    if current_user.role not in ("doctor", "staff"):
        raise HTTPException(status_code=403, detail="Access denied.")
    return rag_ask(req.question)
