"""
One Eye Clinic — MCP Server

Exposes clinic operations as MCP tools (skills):
  - get_available_slots
  - book_appointment
  - cancel_appointment
  - reschedule_appointment
  - get_patient_appointments
  - get_patient_info

Run standalone:  python mcp_servers/one_eye_server.py
Consumed by:     services/mcp_agent_service.py via stdio transport
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from mcp.server.fastmcp import FastMCP
from database import SessionLocal
from models.timeslot import TimeSlot
from models.appointment import Appointment
from models.patient import Patient
from models.doctor import Doctor

mcp = FastMCP("one-eye-clinic")


def _db():
    return SessionLocal()


# ── Skill: get_available_slots ────────────────────────────────────────────────

@mcp.tool()
def get_available_slots(slot_date: str) -> str:
    """
    Get available appointment slots for a given date.

    Args:
        slot_date: Date in YYYY-MM-DD format (e.g. '2026-12-28')

    Returns:
        List of available time slots with their IDs.
    """
    db = _db()
    try:
        doctor = db.query(Doctor).first()
        if not doctor:
            return "No doctors found in the system."
        slots = db.query(TimeSlot).filter_by(
            doctor_id=doctor.id, slot_date=slot_date, is_available=True
        ).order_by(TimeSlot.start_time).all()
        if not slots:
            return f"No available slots on {slot_date}."
        lines = [f"Available slots on {slot_date} with Dr. {doctor.full_name}:"]
        for s in slots:
            lines.append(f"  - {s.start_time} (slot_id={s.id})")
        return "\n".join(lines)
    finally:
        db.close()


# ── Skill: book_appointment ───────────────────────────────────────────────────

@mcp.tool()
def book_appointment(patient_name: str, slot_date: str, slot_time: str) -> str:
    """
    Book an appointment for a patient at a specific date and time.

    Args:
        patient_name: Full or partial patient name (e.g. 'Priya Sharma')
        slot_date:    Date in YYYY-MM-DD format
        slot_time:    Time in HH:MM 24h format (e.g. '10:00', '14:30')

    Returns:
        Confirmation message with appointment ID, or error if slot unavailable.
    """
    db = _db()
    try:
        patient = db.query(Patient).filter(Patient.full_name.ilike(f"%{patient_name}%")).first()
        if not patient:
            return f"Patient '{patient_name}' not found."
        doctor = db.query(Doctor).first()
        if not doctor:
            return "No doctor found."
        slot = db.query(TimeSlot).filter_by(
            doctor_id=doctor.id, slot_date=slot_date,
            start_time=slot_time, is_available=True
        ).first()
        if not slot:
            return f"No available slot on {slot_date} at {slot_time}."
        appt = Appointment(
            patient_id=patient.id, doctor_id=doctor.id,
            timeslot_id=slot.id, status="scheduled"
        )
        slot.is_available = False
        db.add(appt)
        db.commit()
        db.refresh(appt)
        return (f"✅ Appointment booked! ID={appt.id} — "
                f"{patient.full_name} with Dr. {doctor.full_name} "
                f"on {slot_date} at {slot_time}.")
    finally:
        db.close()


# ── Skill: cancel_appointment ─────────────────────────────────────────────────

@mcp.tool()
def cancel_appointment(patient_name: str) -> str:
    """
    Cancel the most recent active appointment for a patient.

    Args:
        patient_name: Full or partial patient name

    Returns:
        Confirmation message or error.
    """
    db = _db()
    try:
        patient = db.query(Patient).filter(Patient.full_name.ilike(f"%{patient_name}%")).first()
        if not patient:
            return f"Patient '{patient_name}' not found."
        appt = db.query(Appointment).filter(
            Appointment.patient_id == patient.id,
            Appointment.status.in_(["scheduled", "rescheduled"])
        ).first()
        if not appt:
            return f"No active appointment found for {patient.full_name}."
        slot = db.get(TimeSlot, appt.timeslot_id)
        appt.status = "cancelled"
        if slot:
            slot.is_available = True
        db.commit()
        return f"✅ Appointment {appt.id} for {patient.full_name} cancelled. Slot is now free."
    finally:
        db.close()


# ── Skill: reschedule_appointment ─────────────────────────────────────────────

@mcp.tool()
def reschedule_appointment(patient_name: str, new_slot_date: str, new_slot_time: str) -> str:
    """
    Reschedule a patient's appointment to a new date and time.

    Args:
        patient_name:   Full or partial patient name
        new_slot_date:  New date in YYYY-MM-DD format
        new_slot_time:  New time in HH:MM 24h format

    Returns:
        Confirmation message or error.
    """
    db = _db()
    try:
        patient = db.query(Patient).filter(Patient.full_name.ilike(f"%{patient_name}%")).first()
        if not patient:
            return f"Patient '{patient_name}' not found."
        appt = db.query(Appointment).filter(
            Appointment.patient_id == patient.id,
            Appointment.status.in_(["scheduled", "rescheduled"])
        ).first()
        if not appt:
            return f"No active appointment found for {patient.full_name}."
        doctor = db.query(Doctor).first()
        new_slot = db.query(TimeSlot).filter_by(
            doctor_id=doctor.id, slot_date=new_slot_date,
            start_time=new_slot_time, is_available=True
        ).first()
        if not new_slot:
            return f"No available slot on {new_slot_date} at {new_slot_time}."
        old_slot = db.get(TimeSlot, appt.timeslot_id)
        if old_slot:
            old_slot.is_available = True
        new_slot.is_available = False
        appt.timeslot_id = new_slot.id
        appt.status = "rescheduled"
        db.commit()
        return (f"✅ Rescheduled appointment {appt.id} for {patient.full_name} "
                f"to {new_slot_date} at {new_slot_time}.")
    finally:
        db.close()


# ── Skill: get_patient_appointments ───────────────────────────────────────────

@mcp.tool()
def get_patient_appointments(patient_name: str) -> str:
    """
    Get all appointments for a patient.

    Args:
        patient_name: Full or partial patient name

    Returns:
        List of appointments with dates, times, doctor, and status.
    """
    db = _db()
    try:
        patient = db.query(Patient).filter(Patient.full_name.ilike(f"%{patient_name}%")).first()
        if not patient:
            return f"Patient '{patient_name}' not found."
        appts = db.query(Appointment).filter_by(patient_id=patient.id).all()
        if not appts:
            return f"No appointments found for {patient.full_name}."
        lines = [f"Appointments for {patient.full_name}:"]
        for a in appts:
            slot = db.get(TimeSlot, a.timeslot_id)
            doctor = db.get(Doctor, a.doctor_id)
            lines.append(
                f"  - ID={a.id} | {slot.slot_date if slot else 'N/A'} "
                f"{slot.start_time if slot else ''} | "
                f"Dr. {doctor.full_name if doctor else 'N/A'} | {a.status.upper()}"
            )
        return "\n".join(lines)
    finally:
        db.close()


# ── Skill: get_patient_info ────────────────────────────────────────────────────

@mcp.tool()
def get_patient_info(patient_name: str) -> str:
    """
    Get clinical information for a patient (medical notes, conditions, allergies).

    Args:
        patient_name: Full or partial patient name

    Returns:
        Patient's medical profile.
    """
    db = _db()
    try:
        patient = db.query(Patient).filter(Patient.full_name.ilike(f"%{patient_name}%")).first()
        if not patient:
            return f"Patient '{patient_name}' not found."
        return (
            f"Patient: {patient.full_name}\n"
            f"DOB: {patient.date_of_birth}\n"
            f"Contact: {patient.contact_number}\n"
            f"Medical Notes: {patient.medical_notes or 'None recorded'}"
        )
    finally:
        db.close()


# ── Skill: save_visit_summary ─────────────────────────────────────────────────

@mcp.tool()
def save_visit_summary(appointment_id: int, summary: str) -> str:
    """
    Save a doctor's visit summary for an appointment.

    Args:
        appointment_id: The appointment ID to attach the summary to
        summary:        The visit summary text written by the doctor

    Returns:
        Confirmation with patient name and appointment details.
    """
    db = _db()
    try:
        appt = db.get(Appointment, appointment_id)
        if not appt:
            return f"Appointment {appointment_id} not found."
        appt.ai_summary = summary
        db.commit()
        patient = db.get(Patient, appt.patient_id)
        slot    = db.get(TimeSlot, appt.timeslot_id)
        return (
            f"✅ Visit summary saved for {patient.full_name if patient else 'patient'} "
            f"(appointment {appointment_id}, {slot.slot_date if slot else 'N/A'})."
        )
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run(transport="stdio")
