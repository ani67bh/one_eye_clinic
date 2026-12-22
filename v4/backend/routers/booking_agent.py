from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from dependencies import get_current_user, require_role
from models.user import User
from services.booking_agent_service import chat, confirm

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: str


class ConfirmRequest(BaseModel):
    session_id: str
    confirmed: bool


@router.post("/chat")
def booking_chat(
    req: ChatRequest,
    current_user: User = Depends(require_role("staff")),
):
    try:
        return chat(req.message, req.session_id)
    except Exception as e:
        import traceback; traceback.print_exc()
        msg = str(e)
        if "503" in msg or "UNAVAILABLE" in msg or "unavailable" in msg.lower():
            return {"reply": "Gemini is temporarily busy. Please try again in a moment.", "interrupted": False, "interrupt_data": None}
        raise HTTPException(status_code=500, detail=msg)


@router.post("/confirm")
def booking_confirm(
    req: ConfirmRequest,
    current_user: User = Depends(require_role("staff")),
):
    try:
        return confirm(req.confirmed, req.session_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
