"""Test the RAG pipeline with sample questions."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../backend/.env"))

from rag_service import ask

questions = [
    "Which patient reported sudden vision loss?",
    "What is the cancellation policy?",
    "Who had cataract surgery and what was the outcome?",
    "Which patients have a family history of glaucoma?",
    "What should be done for a patient with floaters and flashes?",
    "How often should diabetic patients be screened?",
]

for q in questions:
    result = ask(q)
    print(f"Q: {q}")
    print(f"A: {result['answer']}")
    print(f"Sources: {', '.join(result['sources'])}")
    print("-" * 60)
