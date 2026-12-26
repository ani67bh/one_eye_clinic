"""Run once after first startup to create initial staff, doctor, and patient accounts."""
import sys
import os
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(__file__))

from database import Base, SessionLocal, engine
from models.user import User
from models.doctor import Doctor
from models.staff import Staff
from models.patient import Patient
from models.timeslot import TimeSlot
from services.auth_service import hash_password

Base.metadata.create_all(bind=engine)

SAMPLE_PATIENTS = [
    {
        "email": "patient1@clinic.com",
        "password": "patient123",
        "full_name": "Priya Sharma",
        "date_of_birth": date(1990, 4, 15),
        "contact_number": "9876543210",
        "medical_notes": (
            "Diagnosed with myopia (−3.5 D both eyes). Prescribed corrective lenses. "
            "Follow-up every 6 months. No family history of glaucoma. "
            "Mild dry eye symptoms — advised lubricating drops twice daily."
        ),
    },
    {
        "email": "patient2@clinic.com",
        "password": "patient123",
        "full_name": "Arjun Mehta",
        "date_of_birth": date(1975, 11, 2),
        "contact_number": "9123456780",
        "medical_notes": (
            "Diabetic retinopathy — early stage (non-proliferative). "
            "Blood sugar levels poorly controlled (HbA1c 9.2%). "
            "Referred to endocrinologist. Fundus photography scheduled quarterly. "
            "No macular oedema detected on last OCT scan (2026-11-10)."
        ),
    },
    {
        "email": "patient3@clinic.com",
        "password": "patient123",
        "full_name": "Sunita Verma",
        "date_of_birth": date(1958, 7, 28),
        "contact_number": "9988776655",
        "medical_notes": (
            "Cataract — posterior subcapsular, right eye (grade 2). "
            "Surgery recommended within 3 months. "
            "Left eye: mild nuclear sclerosis, vision 6/9. "
            "Allergic to penicillin — documented for pre-op planning."
        ),
    },
    {
        "email": "patient4@clinic.com",
        "password": "patient123",
        "full_name": "Rahul Nair",
        "date_of_birth": date(2005, 3, 10),
        "contact_number": "9001122334",
        "medical_notes": (
            "Allergic conjunctivitis — seasonal. Prescribed antihistamine eye drops. "
            "Hyperopia (+2.0 D) with astigmatism (−0.75 D axis 180°). "
            "Glasses prescribed; compliance review due. No amblyopia detected."
        ),
    },
]


def seed():
    db = SessionLocal()
    try:
        if not db.query(User).filter_by(email="staff@clinic.com").first():
            user = User(email="staff@clinic.com", password_hash=hash_password("staffpass123"), role="staff")
            db.add(user)
            db.flush()
            db.add(Staff(user_id=user.id, full_name="Clinic Staff"))
            print("Created staff account: staff@clinic.com / staffpass123")

        if not db.query(User).filter_by(email="doctor@clinic.com").first():
            user = User(email="doctor@clinic.com", password_hash=hash_password("doctorpass123"), role="doctor")
            db.add(user)
            db.flush()
            db.add(Doctor(user_id=user.id, full_name="Dr. Rajan Kumar", specialization="Ophthalmologist"))
            print("Created doctor account: doctor@clinic.com / doctorpass123")

        for p in SAMPLE_PATIENTS:
            if not db.query(User).filter_by(email=p["email"]).first():
                user = User(email=p["email"], password_hash=hash_password(p["password"]), role="patient")
                db.add(user)
                db.flush()
                db.add(Patient(
                    user_id=user.id,
                    full_name=p["full_name"],
                    date_of_birth=p["date_of_birth"],
                    contact_number=p["contact_number"],
                    medical_notes=p["medical_notes"],
                ))
                print(f"Created patient account: {p['email']} / {p['password']}  ({p['full_name']})")

        # Seed slots for the next 14 days (all days including weekends)
        doctor = db.query(Doctor).first()
        if doctor:
            slot_times = ["09:00", "09:30", "10:00", "10:30", "11:00",
                          "14:00", "14:30", "15:00", "15:30", "16:00"]
            today = date.today()
            slots_created = 0
            for offset in range(0, 15):
                day = today + timedelta(days=offset)
                for t in slot_times:
                    exists = db.query(TimeSlot).filter_by(
                        doctor_id=doctor.id, slot_date=day, start_time=t
                    ).first()
                    if not exists:
                        db.add(TimeSlot(doctor_id=doctor.id, slot_date=day, start_time=t, is_available=True))
                        slots_created += 1
            if slots_created:
                print(f"Created {slots_created} time slots over the next 14 days.")

        db.commit()
        print("Seeding complete.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
