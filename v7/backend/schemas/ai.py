from typing import Literal
from pydantic import BaseModel


class EyeFactResponse(BaseModel):
    fact: str


class VisitSummaryRequest(BaseModel):
    appointment_id: int


class VisitSummaryResponse(BaseModel):
    summary: str


class RedFlag(BaseModel):
    issue: str
    severity: Literal["low", "medium", "high"]


class VisitSummaryUpdateRequest(BaseModel):
    appointment_id: int
    summary: str


class RedFlagRequest(BaseModel):
    patient_id: int


class RedFlagResponse(BaseModel):
    flags: list[RedFlag]
    has_flags: bool
