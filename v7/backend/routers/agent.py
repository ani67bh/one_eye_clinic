"""MCP Agent router — /agent/chat and /agent/tools"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from dependencies import get_current_user, require_role
from models.user import User
from services import mcp_agent_service

router = APIRouter()


class ChatRequest(BaseModel):
    message:    str
    session_id: str


class ChatResponse(BaseModel):
    reply:      str
    tool_calls: list[dict]


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),  # staff + doctor allowed
):
    result = mcp_agent_service.chat(payload.message, payload.session_id)
    return ChatResponse(**result)


@router.get("/tools/{session_id}")
def get_tools(
    session_id: str,
    current_user: User = Depends(get_current_user),
):
    return mcp_agent_service.get_tool_calls(session_id)


@router.delete("/session/{session_id}")
def clear_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
):
    mcp_agent_service.clear_session(session_id)
    return {"status": "cleared"}
