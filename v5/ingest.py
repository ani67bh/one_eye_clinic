"""
Reads patient + appointment data from clinic.db, formats each patient as a
document, embeds them, and saves to rag_full/chroma_db/.

Run once at setup and again whenever patient records are updated.
"""
import sys, os, shutil

BASE = os.path.dirname(os.path.abspath(__file__))

# .env lives in rag_full/
from dotenv import load_dotenv
load_dotenv(os.path.join(BASE, "backend", ".env"))

# Point SQLAlchemy to rag_full/backend/clinic.db
V2_BACKEND = os.path.abspath(os.path.join(BASE, "backend"))
DB_PATH    = os.path.join(V2_BACKEND, "clinic.db")
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"

# Add rag_full/backend to path so SQLAlchemy models are importable
sys.path.insert(0, V2_BACKEND)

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

CHROMA_DIR = os.path.join(BASE, "chroma_db")
DOCS_DIR   = os.path.abspath(os.path.join(BASE, "documents"))


def build_patient_doc(patient, db) -> str:
    user = db.get(User, patient.user_id)
    lines = [
        f"Patient: {patient.full_name}",
        f"Email: {user.email if user else 'N/A'}",
        f"Date of Birth: {patient.date_of_birth}",
        f"Contact: {patient.contact_number or 'N/A'}",
        "",
        "Medical Notes:",
        patient.medical_notes or "No medical notes recorded.",
        "",
        "Appointment History:",
    ]
    appointments = db.query(Appointment).filter_by(patient_id=patient.id).all()
    if not appointments:
        lines.append("  No appointments on record.")
    else:
        for appt in appointments:
            slot   = db.get(TimeSlot, appt.timeslot_id)
            doctor = db.get(Doctor, appt.doctor_id)
            lines.append(
                f"  - {slot.slot_date if slot else 'N/A'} {slot.start_time if slot else ''} "
                f"with Dr. {doctor.full_name if doctor else 'N/A'} [{appt.status.upper()}]"
            )
            if appt.ai_summary:
                lines.append(f"    Visit Summary: {appt.ai_summary}")
    return "\n".join(lines)


def run():
    db = SessionLocal()
    try:
        patients = db.query(Patient).all()
        docs = []

        if patients:
            print(f"Found {len(patients)} patient(s) in clinic.db.")
            for p in patients:
                docs.append(Document(
                    page_content=build_patient_doc(p, db),
                    metadata={"source": f"patient_{p.id}", "patient_name": p.full_name, "patient_id": p.id}
                ))
                print(f"  Built document for: {p.full_name}")
        else:
            print("No patients in clinic.db — only loading reference documents.")

        # Load all .txt files from rag/documents/
        if os.path.exists(DOCS_DIR):
            for fname in sorted(os.listdir(DOCS_DIR)):
                if fname.endswith(".txt"):
                    with open(os.path.join(DOCS_DIR, fname)) as f:
                        docs.append(Document(
                            page_content=f.read(),
                            metadata={"source": fname.replace(".txt", "")}
                        ))
                    print(f"  Added {fname}")

        if not docs:
            print("No documents found. Nothing to ingest.")
            return

        print(f"\nSplitting {len(docs)} documents into chunks...")
        splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)
        chunks = splitter.split_documents(docs)
        print(f"  {len(chunks)} chunks created.")

        print("Embedding and saving to vector store...")
        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-2",
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )

        if os.path.exists(CHROMA_DIR):
            shutil.rmtree(CHROMA_DIR)

        Chroma.from_documents(chunks, embeddings, persist_directory=CHROMA_DIR)
        print(f"  Saved to: {CHROMA_DIR}")
        print("\nDone. Start the backend and open http://localhost:8001")

    finally:
        db.close()


if __name__ == "__main__":
    run()
