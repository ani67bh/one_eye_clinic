from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_user, require_role
from models.appointment import Appointment
from models.doctor import Doctor
from models.patient import Patient
from models.timeslot import TimeSlot
from models.user import User
from schemas.ai import (
    EyeFactResponse,
    RedFlag,
    RedFlagRequest,
    RedFlagResponse,
    VisitSummaryRequest,
    VisitSummaryResponse,
    VisitSummaryUpdateRequest,
)
from services import ai_service

router = APIRouter()


def _append_to_medical_notes(patient: Patient, summary: str, slot_date: str, doctor_name: str) -> None:
    entry = f"\n\n--- Visit Summary ({slot_date}, Dr. {doctor_name}) ---\n{summary}"
    patient.medical_notes = (patient.medical_notes or "") + entry


@router.get("/eye-fact", response_model=EyeFactResponse)
def eye_fact(current_user: User = Depends(get_current_user)):
    try:
        return EyeFactResponse(fact=ai_service.get_eye_fact())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI service error: {exc}")


@router.post("/visit-summary", response_model=VisitSummaryResponse)
def generate_visit_summary(
    req: VisitSummaryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("doctor")),
):
    appt = db.get(Appointment, req.appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    doctor = db.query(Doctor).filter_by(user_id=current_user.id).first()
    if not doctor or appt.doctor_id != doctor.id:
        raise HTTPException(status_code=403, detail="Not your appointment.")

    slot = db.get(TimeSlot, appt.timeslot_id)
    try:
        summary = ai_service.generate_visit_summary(
            patient_name=appt.patient.full_name,
            doctor_name=appt.doctor.full_name,
            slot_date=str(slot.slot_date) if slot else "N/A",
            start_time=slot.start_time if slot else "N/A",
            medical_notes=appt.patient.medical_notes,
        )
        appt.ai_summary = summary
        _append_to_medical_notes(
            appt.patient, summary,
            str(slot.slot_date) if slot else "N/A",
            appt.doctor.full_name,
        )
        db.commit()
        return VisitSummaryResponse(summary=summary)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI service error: {exc}")


@router.put("/visit-summary", response_model=VisitSummaryResponse)
def update_visit_summary(
    req: VisitSummaryUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("doctor")),
):
    appt = db.get(Appointment, req.appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    doctor = db.query(Doctor).filter_by(user_id=current_user.id).first()
    if not doctor or appt.doctor_id != doctor.id:
        raise HTTPException(status_code=403, detail="Not your appointment.")

    slot = db.get(TimeSlot, appt.timeslot_id)
    appt.ai_summary = req.summary
    _append_to_medical_notes(
        appt.patient, req.summary,
        str(slot.slot_date) if slot else str(date.today()),
        appt.doctor.full_name,
    )
    db.commit()
    return VisitSummaryResponse(summary=req.summary)


@router.post("/red-flag-check", response_model=RedFlagResponse)
def red_flag_check(
    req: RedFlagRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("doctor", "staff"):
        raise HTTPException(status_code=403, detail="Access denied.")

    patient = db.get(Patient, req.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    try:
        raw = ai_service.check_red_flags(patient.full_name, patient.medical_notes)
        flags = [RedFlag(**f) for f in raw]
        return RedFlagResponse(flags=flags, has_flags=bool(flags))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI service error: {exc}")
