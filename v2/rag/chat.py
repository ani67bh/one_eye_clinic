"""Interactive RAG chat — type a question and get an answer. Type 'exit' to quit."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../backend/.env"))

from rag_service import ask

print("One Eye Clinic — RAG Assistant")
print("Type your question and press Enter. Type 'exit' to quit.")
print("-" * 50)

while True:
    try:
        question = input("\nYou: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")
        break

    if not question:
        continue
    if question.lower() in ("exit", "quit", "bye"):
        print("Goodbye.")
        break

    result = ask(question)
    print(f"\nAnswer: {result['answer']}")
    print(f"Sources: {', '.join(result['sources'])}")
