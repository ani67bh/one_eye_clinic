from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import get_db
from dependencies import get_current_user
from models.appointment import Appointment
from models.doctor import Doctor
from models.patient import Patient
from models.timeslot import TimeSlot
from models.user import User
from schemas.appointment import AppointmentCreate, AppointmentResponse
from services.appointment_service import (
    book_appointment,
    cancel_appointment,
    complete_appointment,
)

router = APIRouter()


def _serialize(appt: Appointment, db: Session) -> dict:
    slot = db.get(TimeSlot, appt.timeslot_id)
    patient = db.get(Patient, appt.patient_id)
    doctor = db.get(Doctor, appt.doctor_id)
    return {
        "id": appt.id,
        "patient": {"id": patient.id, "full_name": patient.full_name} if patient else {},
        "doctor": {"id": doctor.id, "full_name": doctor.full_name} if doctor else {},
        "slot_date": slot.slot_date if slot else None,
        "start_time": slot.start_time if slot else None,
        "status": appt.status,
        "booked_at": appt.booked_at,
        "ai_summary": appt.ai_summary,
    }


@router.get("")
def list_appointments(
    doctor_id: Optional[int] = Query(None),
    patient_id: Optional[int] = Query(None),
    appt_status: Optional[str] = Query(None, alias="status"),
    appt_date: Optional[date] = Query(None, alias="date"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Appointment)

    if current_user.role == "patient":
        p = db.query(Patient).filter_by(user_id=current_user.id).first()
        if not p:
            return []
        q = q.filter(Appointment.patient_id == p.id)
    elif current_user.role == "doctor":
        d = db.query(Doctor).filter_by(user_id=current_user.id).first()
        if not d:
            return []
        q = q.filter(Appointment.doctor_id == d.id)
    # staff sees all, with optional filters
    if doctor_id and current_user.role == "staff":
        q = q.filter(Appointment.doctor_id == doctor_id)
    if patient_id and current_user.role == "staff":
        q = q.filter(Appointment.patient_id == patient_id)
    if appt_status:
        q = q.filter(Appointment.status == appt_status)
    if appt_date:
        slots_on_date = select(TimeSlot.id).where(TimeSlot.slot_date == appt_date)
        q = q.filter(Appointment.timeslot_id.in_(slots_on_date))

    return [_serialize(a, db) for a in q.all()]


@router.post("", status_code=201)
def create_appointment(
    payload: AppointmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "patient":
        p = db.query(Patient).filter_by(user_id=current_user.id).first()
        if not p:
            raise HTTPException(status_code=404, detail="Patient profile not found.")
        patient_id = p.id
    elif current_user.role == "staff":
        if not payload.patient_id:
            raise HTTPException(status_code=422, detail="Staff must provide patient_id.")
        patient_id = payload.patient_id
    else:
        raise HTTPException(status_code=403, detail="Doctors cannot book appointments.")

    appt = book_appointment(patient_id, payload.timeslot_id, db)
    return _serialize(appt, db)


@router.put("/{appointment_id}/cancel")
def cancel(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "doctor":
        appt = db.get(Appointment, appointment_id)
        if appt:
            d = db.query(Doctor).filter_by(user_id=current_user.id).first()
            if not d or appt.doctor_id != d.id:
                raise HTTPException(status_code=403, detail="You can only cancel your own appointments.")
    if current_user.role not in ("staff", "doctor", "patient"):
        raise HTTPException(status_code=403, detail="Insufficient permissions.")

    appt = cancel_appointment(appointment_id, current_user.role, db)
    return _serialize(appt, db)


class SummaryPayload(BaseModel):
    summary: str


@router.put("/{appointment_id}/summary")
def save_summary(
    appointment_id: int,
    payload: SummaryPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a visit summary to the appointment and sync to City Care Lab data."""
    if current_user.role not in ("doctor", "staff"):
        raise HTTPException(status_code=403, detail="Only doctors and staff can save visit summaries.")
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    appt.ai_summary = payload.summary
    db.commit()

    # Sync to City Care Lab data file so patients see it in lab results
    import json
    from pathlib import Path
    from datetime import datetime, timezone
    patient = db.get(Patient, appt.patient_id)
    patient_name = patient.full_name if patient else "Unknown"
    data_file = Path(__file__).parent.parent / "city_care_lab_data.json"
    try:
        lab_data = json.loads(data_file.read_text()) if data_file.exists() else {}
    except Exception:
        lab_data = {}
    lab_data[f"{patient_name}|Visit Summary (Appt #{appointment_id})"] = {
        "value":     payload.summary,
        "status":    "Doctor Report",
        "reference": f"Recorded {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC",
    }
    data_file.write_text(json.dumps(lab_data, indent=2))

    return _serialize(appt, db)


@router.put("/{appointment_id}/complete")
def complete(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "doctor":
        raise HTTPException(status_code=403, detail="Only doctors can mark appointments as completed.")
    appt = complete_appointment(appointment_id, current_user.id, db)
    return _serialize(appt, db)
