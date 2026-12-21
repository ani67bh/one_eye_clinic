"""
Reads patient + appointment data from clinic.db, formats each patient as a
document, embeds them, and saves to a ChromaDB vector store.

Run this once after setup, and again whenever patient records are updated.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../backend/.env"))

# Point SQLAlchemy to the correct clinic.db before importing backend modules
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend/clinic.db"))
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from database import SessionLocal
from models.patient import Patient
from models.appointment import Appointment
from models.doctor import Doctor
from models.timeslot import TimeSlot
from models.user import User

DB_DIR = os.path.join(os.path.dirname(__file__), "chroma_db")


def build_patient_document(patient: Patient, db) -> str:
    """Format one patient's full record (notes + appointments) as plain text."""
    user = db.get(User, patient.user_id)
    lines = [
        f"Patient: {patient.full_name}",
        f"Email: {user.email if user else 'N/A'}",
        f"Date of Birth: {patient.date_of_birth}",
        f"Contact: {patient.contact_number or 'N/A'}",
        "",
        "Medical Notes:",
        patient.medical_notes if patient.medical_notes else "No medical notes recorded.",
        "",
        "Appointment History:",
    ]

    appointments = db.query(Appointment).filter_by(patient_id=patient.id).all()
    if not appointments:
        lines.append("  No appointments on record.")
    else:
        for appt in appointments:
            slot = db.get(TimeSlot, appt.timeslot_id)
            doctor = db.get(Doctor, appt.doctor_id)
            slot_date = str(slot.slot_date) if slot else "N/A"
            start_time = slot.start_time if slot else "N/A"
            doctor_name = doctor.full_name if doctor else "N/A"
            lines.append(f"  - {slot_date} {start_time} with Dr. {doctor_name} [{appt.status.upper()}]")
            if appt.ai_summary:
                lines.append(f"    Visit Summary: {appt.ai_summary}")

    return "\n".join(lines)


def run():
    db = SessionLocal()
    try:
        patients = db.query(Patient).all()
        if not patients:
            print("No patients found in clinic.db. Register some patients first.")
            return

        print(f"Found {len(patients)} patient(s) in clinic.db.")

        docs = []
        for p in patients:
            content = build_patient_document(p, db)
            docs.append(Document(
                page_content=content,
                metadata={"source": f"patient_{p.id}", "patient_name": p.full_name, "patient_id": p.id}
            ))
            print(f"  Built document for: {p.full_name}")

        # Add all supplementary documents from rag/documents/
        docs_dir = os.path.join(os.path.dirname(__file__), "../rag/documents")
        if os.path.exists(docs_dir):
            for fname in sorted(os.listdir(docs_dir)):
                if fname.endswith(".txt"):
                    fpath = os.path.join(docs_dir, fname)
                    with open(fpath) as f:
                        docs.append(Document(
                            page_content=f.read(),
                            metadata={"source": fname.replace(".txt", "")}
                        ))
                    print(f"  Added {fname}")

        print("\nSplitting into chunks...")
        splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)
        chunks = splitter.split_documents(docs)
        print(f"  {len(chunks)} chunks created.")

        print("Embedding and saving to vector store...")
        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-2",
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )

        # Clear existing DB and rebuild fresh
        import shutil
        if os.path.exists(DB_DIR):
            shutil.rmtree(DB_DIR)

        vectorstore = Chroma.from_documents(chunks, embeddings, persist_directory=DB_DIR)
        print(f"  Vector store saved to: {DB_DIR}")
        print("\nDone. Run chat.py to query the database.")

    finally:
        db.close()


if __name__ == "__main__":
    run()
