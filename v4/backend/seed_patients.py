"""
Seeds 4 sample patients with completed appointments into clinic.db.
Run after seed.py (which creates the doctor account).
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from datetime import datetime, date, timezone, timedelta
from database import Base, SessionLocal, engine
from models.user import User
from models.patient import Patient
from models.doctor import Doctor
from models.timeslot import TimeSlot
from models.appointment import Appointment
from services.auth_service import hash_password

Base.metadata.create_all(bind=engine)

PATIENTS = [
    {
        "email": "amit.sharma@example.com",
        "password": "patient123",
        "full_name": "Amit Sharma",
        "dob": "1980-05-12",
        "contact": "9876543210",
        "notes": (
            "Patient complains of sudden vision loss in left eye since yesterday morning. "
            "History of Type 2 diabetes for 5 years, currently on Metformin. "
            "Reports seeing floaters and flashes of light in both eyes. "
            "Blood pressure elevated at 145/92 at last visit. "
            "Referred for urgent retinal examination."
        ),
        "slot_date": date.today() - timedelta(days=10),
        "start_time": "09:00",
    },
    {
        "email": "priya.nair@example.com",
        "password": "patient123",
        "full_name": "Priya Nair",
        "dob": "1975-09-23",
        "contact": "9845012345",
        "notes": (
            "Routine annual check-up. Mild difficulty reading fine print. "
            "Mild myopia diagnosed: -1.5 diopters in both eyes. "
            "Strong family history of glaucoma — father and paternal uncle both affected. "
            "Intraocular pressure (IOP): 16 mmHg. Glasses prescribed. "
            "Annual tonometry recommended as preventive measure."
        ),
        "slot_date": date.today() - timedelta(days=30),
        "start_time": "10:00",
    },
    {
        "email": "suresh.menon@example.com",
        "password": "patient123",
        "full_name": "Suresh Menon",
        "dob": "1965-03-08",
        "contact": "9731456789",
        "notes": (
            "61-year-old male presenting with gradual blurring of vision in both eyes over 6 months. "
            "Difficulty driving at night. Bilateral cataracts — right eye more advanced (grade 3). "
            "No diabetes. No hypertension. Right eye cataract surgery (phacoemulsification) performed. "
            "IOL implanted. Vision improved to 6/6 at 7-day post-op review. "
            "Left eye cataract surgery scheduled for January 2027."
        ),
        "slot_date": date.today() - timedelta(days=15),
        "start_time": "11:00",
    },
    {
        "email": "meera.pillai@example.com",
        "password": "patient123",
        "full_name": "Meera Pillai",
        "dob": "1990-07-15",
        "contact": "9600112233",
        "notes": (
            "Patient presents with redness, itching, and watery discharge in both eyes for 3 days. "
            "No vision loss. No pain. Diagnosed with allergic conjunctivitis, likely seasonal pollen. "
            "No prior eye conditions. Prescribed antihistamine eye drops (Olopatadine) twice daily. "
            "Review in 2 weeks."
        ),
        "slot_date": date.today() - timedelta(days=8),
        "start_time": "14:00",
    },
]


def run():
    db = SessionLocal()
    try:
        doctor = db.query(Doctor).first()
        if not doctor:
            print("No doctor found. Run seed.py first.")
            return

        for p in PATIENTS:
            if db.query(User).filter_by(email=p["email"]).first():
                print(f"  Skipping {p['full_name']} — already exists.")
                continue

            # Create user
            user = User(
                email=p["email"],
                password_hash=hash_password(p["password"]),
                role="patient",
            )
            db.add(user)
            db.flush()

            # Create patient profile
            patient = Patient(
                user_id=user.id,
                full_name=p["full_name"],
                date_of_birth=p["dob"],
                contact_number=p["contact"],
                medical_notes=p["notes"],
            )
            db.add(patient)
            db.flush()

            # Create time slot
            slot = TimeSlot(
                doctor_id=doctor.id,
                slot_date=p["slot_date"],
                start_time=p["start_time"],
                is_available=False,
            )
            db.add(slot)
            db.flush()

            # Create completed appointment
            appt = Appointment(
                patient_id=patient.id,
                doctor_id=doctor.id,
                timeslot_id=slot.id,
                status="completed",
                booked_at=datetime.now(timezone.utc) - timedelta(days=int(p["slot_date"].strftime("%j")) % 20 + 1),
                completed_at=datetime.now(timezone.utc),
            )
            db.add(appt)
            print(f"  Created patient + completed appointment: {p['full_name']}")

        db.commit()
        print("\nDone. 4 patients seeded with completed appointments.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
